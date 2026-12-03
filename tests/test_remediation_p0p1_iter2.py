"""Regression tests for the P0/P1 iteration-2 remediations — the coder
return for audit qa_qc/reports/P0P1-2026-12-02_iter1_audit.md (REJECT,
three P0 findings on the strict export gate):

- **F1 Incomplete exports can pass the check**: the gate now scans the
  requested views STRICTLY. A missing, unreadable, undecodable or
  malformed view — and a record without usable source/revision fields —
  is a blocking view failure INDEPENDENT of contributor verdicts, named
  by category, view and line number in the report. An intentionally
  empty but readable view is valid.
- **F2 Revision and provenance evidence can be invalid**: a contributor
  needs a resolved immutable revision and validated sidecar evidence
  (schema tag, dataset/revision/stream match, transformation fields,
  truthful preview+bulk pin flags) BEFORE license resolution. A
  compatibility loader that cannot accept `revision` yields truthful
  unpinned provenance and is BLOCKED from export even with an explicit
  license allow.
- **F3 Unknown or conflicting split roles can pass the check**: holdout
  precedence is absolute (a name in both role lists is holdout
  everywhere — it can neither acquire nor export); an unknown-role
  split (e.g. `filedata`) needs a reviewed training-role decision
  scoped to (dataset, split) in the separate `split_role_decisions`
  ledger, and approval does not leak across splits.

Every negative case isolates ONE condition on an otherwise-valid fixture
(so an unrelated blocker cannot mask it), goes through the CLI boundary
(`gh.run(["--config", ..., "--export-check"])`), and asserts BOTH the
exit code (RUN_EXIT_EXPORT_BLOCKED = 3) and the report reason.

Mirrors the suite's doubles conventions (mirrored-not-imported); no
network access.
"""

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

# ---------------------------------------------------------------- fixtures


def _sidecar_payload(
    ds_id: str,
    sha_key: str,
    *,
    split: str = "train",
    schema: Any = None,
    pinned: bool = True,
) -> Dict[str, Any]:
    """A VALID provenance sidecar; kwargs mutate one field at a time.
    The content binding (`staging_sha256`) is injected by materialize(),
    which also stages the records the sidecar claims."""
    return {
        "schema": gh.PROVENANCE_SCHEMA_VERSION if schema is None else schema,
        "dataset_id": ds_id,
        "revision": sha_key,
        "split": split,
        "split_role": gh._source_split_role(split),
        "config": None,
        "source_row_locator": gh._SOURCE_ROW_LOCATOR,
        "rows_scanned": 1,
        "records_staged": 1,
        "quarantined_staged": 0,
        "scan_truncated": False,
        "transform_version": gh.HARVESTER_VERSION,
        "revision_pinned_preview": pinned,
        "revision_pinned_bulk": pinned,
        "written_at": "2026-12-02T00:00:00+00:00",
    }


def _record(ds_id: str, sha_key: str, tag: str) -> Dict[str, Any]:
    return {
        "full_code": f"def fn_{tag}():\n    return {tag!r}\n",
        "source_dataset": ds_id,
        "sha": sha_key,
        "header": f"# {tag}",
    }


class _GateCorpus:
    """A hand-built VALID export fixture: both views exist, one clean
    contributor (org/clean @ sha1, mit license, pinned sidecar, train
    split). Every test isolates ONE mutation on a deep copy of this."""

    def __init__(self, tmp_path: Path, tag: str) -> None:
        self.out_root = tmp_path / f"gate-{tag}"
        self.cat = "python"
        self.cat_dir = self.out_root / self.cat
        (self.cat_dir / "staging").mkdir(parents=True)
        self.db_path = tmp_path / f"state-{tag}.db"
        self.db = HarvesterStateDB(str(self.db_path))
        self.state_row: Dict[str, Any] = {
            "ds": "org/clean", "sha": "sha1", "license": "mit",
        }
        self.train_records: List[Dict[str, Any]] = [_record("org/clean", "sha1", "a")]
        self.eval_records: List[Dict[str, Any]] = []
        self.sidecars: List[Tuple[str, str, Dict[str, Any]]] = []
        self.state_schema_split: Optional[str] = None
        self.materialized = False

    # -- mutation surface -------------------------------------------------

    def add_sidecar(self, ds_id: str, sha_key: str, payload: Dict[str, Any]) -> None:
        self.sidecars.append((ds_id, sha_key, payload))

    def drop_sidecar(self, ds_id: str, sha_key: str) -> None:
        self.sidecars = [
            (d, s, p) for (d, s, p) in self.sidecars if not (d == ds_id and s == sha_key)
        ]

    def add_license_decision(self, ds_id: str, sha_key: str, decision: str) -> None:
        self.db.set_license_decision(
            ds_id, self.cat, sha_key, decision, decided_by="reviewer", note="test"
        )

    # -- materialization ---------------------------------------------------

    def materialize(self) -> None:
        cat_dir = self.cat_dir
        (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
        with open(cat_dir / "train.jsonl", "w", encoding="utf-8") as fh:
            for rec in self.train_records:
                fh.write(json.dumps(rec) + "\n")
        # eval.jsonl is always CREATED (possibly empty) — an intentionally
        # empty, readable view is valid (F1 acceptance).
        with open(cat_dir / "eval.jsonl", "w", encoding="utf-8") as fh:
            for rec in self.eval_records:
                fh.write(json.dumps(rec) + "\n")
        for ds_id, sha_key, payload in self.sidecars:
            # iter-2 audit (F2, content binding): a truthful fixture
            # stages the records the sidecar claims and binds the
            # sidecar to those bytes (injected only when absent, so a
            # REAL transplanted sidecar keeps its original binding and
            # must be backed by the real staging file instead).
            if "staging_sha256" not in payload:
                # iter-3 audit (F2a): the staged set is the contributor's
                # OWN view records — the exported rows must be members of
                # the staging the sidecar binds.
                matching = [
                    r for r in (self.train_records + self.eval_records)
                    if str(r.get("source_dataset")) == ds_id
                    and str(r.get("sha")) == sha_key
                ]
                if not matching:
                    matching = [_record(ds_id, sha_key, "s0")]
                payload = dict(payload)
                payload["records_staged"] = len(matching)
                self.sidecars = [
                    (d, s, payload if (d, s) == (ds_id, sha_key) else p)
                    for (d, s, p) in self.sidecars
                ]
                gh._atomic_write_jsonl(
                    gh._corpus_staging_path(cat_dir, ds_id, sha_key), matching
                )
                payload["staging_sha256"] = gh._file_sha256(
                    gh._corpus_staging_path(cat_dir, ds_id, sha_key)
                )
            gh._atomic_write_json(
                gh._provenance_path(cat_dir, ds_id, sha_key), payload
            )
        if self.state_row is not None:
            # schema_map mirrors the real harvest recording's LIVE-5
            # signals (split/config ride schema_json); the sidecar's
            # stream shape is validated against this in the gate (F2).
            # Default: the recorded split follows the contributor's own
            # sidecar (they agree in a truthful corpus); tests override
            # via state_schema_split to force a disagreement.
            sidecars_by_key = {(d, s): p for d, s, p in self.sidecars}
            payload = sidecars_by_key.get(
                (self.state_row["ds"], self.state_row["sha"]), {}
            )
            recorded_split = (
                self.state_schema_split
                if self.state_schema_split is not None
                else payload.get("split", "train")
            )
            self.db.record_result(
                self.state_row["ds"], self.cat, "downloads", self.state_row["sha"],
                "2026-01-01", "HARVESTED", records_saved=1,
                schema_map={"split": recorded_split},
                license=self.state_row["license"],
            )
        self.materialized = True

    # -- CLI boundary ------------------------------------------------------

    def export_check(self) -> Tuple[int, Dict[str, Any]]:
        assert self.materialized
        cfg_path = self.out_root.parent / f"gate_cfg_{self.out_root.name}.yaml"
        cfg_path.write_text(
            "harvester:\n"
            "  top_k: 5\n"
            "  max_samples_per_dataset: 50\n"
            "  eval_holdout_ratio: 0.1\n"
            f'  output_dir: "{self.out_root.as_posix()}"\n'
            f'  state_db: "{self.db_path.as_posix()}"\n'
            "  local_llm:\n"
            '    model: "m"\n'
            '    base_url: "http://127.0.0.1:1/v1"\n'
            '    api_key: "k"\n'
            "  license_allowlist:\n"
            '    - "mit"\n'
            "categories:\n"
            f"  {self.cat}:\n"
            f'    search_query: "{self.cat} code"\n'
            '    modality: "code"\n',
            encoding="utf-8",
        )
        exit_code = gh.run(["--config", str(cfg_path), "--export-check"])
        report_path = self.out_root / "export_gate_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        return exit_code, report

    def contributor(self, report: Dict[str, Any], ds_id: str) -> Dict[str, Any]:
        entries = [
            e for e in report["categories"][self.cat]["contributors"]
            if e["dataset_id"] == ds_id
        ]
        assert len(entries) == 1
        return entries[0]

    def close(self) -> None:
        self.db.close()


@pytest.fixture()
def valid_corpus(tmp_path):
    """The F2 'valid fixture' baseline: pinned revision reaches preview
    and bulk (proven here in-process), export passes with exit 0."""
    corpus = _GateCorpus(tmp_path, "valid")
    corpus.add_sidecar("org/clean", "sha1", _sidecar_payload("org/clean", "sha1"))
    return corpus


# ============================================================ F2: valid pin


def test_valid_fixture_pinned_revision_reaches_preview_and_bulk_and_passes(
    tmp_path, monkeypatch
):
    """F2 acceptance (positive): a loader that RECORDS the revision it
    receives proves the pinned revision reaches BOTH opens; the export of
    that contributor passes with exit 0."""
    seen: List[Optional[str]] = []

    def pinned_loader(ds_id: str, split: str = "train", streaming: bool = True,
                      revision: Optional[str] = None) -> Any:
        seen.append(revision)
        return iter([{"content": "pinned row"}])

    monkeypatch.setattr(
        gh, "ask_gemma_schema_map", lambda **kwargs: {
            "accept": True, "reason": "text", "header_col": None,
            "target_col": "content", "test_col": None, "is_raw_code_file": False,
        }
    )
    out_root = tmp_path / "out-pin"
    db = HarvesterStateDB(str(tmp_path / "state-pin.db"))
    res = gh.harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(out_root),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        type("_API", (), {
            "list_datasets": lambda self, search=None, sort=None, limit=None, expand=None: [
                type("_D", (), {"id": "org/pin", "sha": "sha1", "last_modified": "2026-01-01",
                                "gated": False, "license": "mit", "card_data": None})()
            ],
        })(),
        db,
        dataset_loader=pinned_loader,
    )
    assert res["datasets_harvested"] == 1
    # preview open + bulk open, BOTH pinned to the discovery sha
    assert len(seen) == 2 and seen == ["sha1", "sha1"]
    sidecar = json.loads(
        gh._provenance_path(out_root / "physics", "org/pin", "sha1").read_text(encoding="utf-8")
    )
    assert sidecar["revision_pinned_preview"] is True
    assert sidecar["revision_pinned_bulk"] is True
    db.close()

    corpus = _GateCorpus(tmp_path, "pin-e2e")
    # transplant the harvested corpus into the fixture lists (materialize
    # writes the views from these): real staging-produced records
    corpus.train_records = [
        json.loads(line)
        for line in (out_root / "physics" / "train.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    eval_path = out_root / "physics" / "eval.jsonl"
    if eval_path.exists():
        corpus.eval_records = [
            json.loads(line) for line in eval_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    corpus.sidecars.append((
        "org/pin", "sha1",
        json.loads(gh._provenance_path(out_root / "physics", "org/pin", "sha1").read_text(encoding="utf-8")),
    ))
    # the transplanted sidecar keeps its REAL content binding: back it
    # with the real staging bytes (iter-2 audit F2).
    shutil.copytree(out_root / "physics" / "staging", corpus.cat_dir / "staging", dirs_exist_ok=True)
    corpus.state_row = {"ds": "org/pin", "sha": "sha1", "license": "mit"}
    corpus.materialize()
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 0
        entry = corpus.contributor(report, "org/pin")
        assert entry["verdict"] == "ALLOWED" and entry["reason"] == "POLICY_RESOLVED"
        assert report["view_failures_total"] == 0
    finally:
        corpus.close()


# ================================================== F1: incomplete exports


def test_f1_both_views_absent_blocks(valid_corpus):
    valid_corpus.train_records = []
    valid_corpus.cat_dir  # the category dir exists but no view files
    valid_corpus.materialize()
    # remove both views: an export from nothing must not pass
    (valid_corpus.cat_dir / "train.jsonl").unlink()
    (valid_corpus.cat_dir / "eval.jsonl").unlink()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == gh.RUN_EXIT_EXPORT_BLOCKED == 3
        failures = report["categories"][valid_corpus.cat]["view_failures"]
        reasons = {(f["view"], f["reason"]) for f in failures}
        assert ("train.jsonl", "VIEW_MISSING") in reasons
        assert ("eval.jsonl", "VIEW_MISSING") in reasons
        assert report["view_failures_total"] >= 2
    finally:
        valid_corpus.close()


def test_f1_eval_absent_alongside_allowed_contributor_blocks(valid_corpus):
    valid_corpus.materialize()
    (valid_corpus.cat_dir / "eval.jsonl").unlink()  # the ONLY condition
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        # the contributor itself resolved cleanly — the VIEW blocks
        assert report["categories"][valid_corpus.cat]["contributors"][0]["reason"] == "POLICY_RESOLVED"
        failures = report["categories"][valid_corpus.cat]["view_failures"]
        assert failures == [{"view": "eval.jsonl", "line": None, "reason": "VIEW_MISSING"}]
    finally:
        valid_corpus.close()


def test_f1_undecodable_bytes_block(valid_corpus):
    valid_corpus.materialize()
    (valid_corpus.cat_dir / "train.jsonl").write_bytes(b"\xff\xfe\x81 not utf-8\n")
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        failures = report["categories"][valid_corpus.cat]["view_failures"]
        assert any(f["view"] == "train.jsonl" and f["reason"] == "VIEW_UNDECODABLE" for f in failures)
    finally:
        valid_corpus.close()


def test_f1_malformed_line_named_with_line_number(valid_corpus):
    valid_corpus.materialize()
    path = valid_corpus.cat_dir / "train.jsonl"
    good = path.read_text(encoding="utf-8")
    path.write_text(good + '{"torn": true\n', encoding="utf-8")  # line 2 malformed
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        failures = report["categories"][valid_corpus.cat]["view_failures"]
        assert failures == [
            {"view": "train.jsonl", "line": 2, "reason": "MALFORMED_JSONL"}
        ]
    finally:
        valid_corpus.close()


def test_f1_non_object_record_blocks(valid_corpus):
    valid_corpus.materialize()
    path = valid_corpus.cat_dir / "train.jsonl"
    path.write_text(json.dumps(valid_corpus.train_records[0]) + "\n[1, 2]\n", encoding="utf-8")
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        failures = report["categories"][valid_corpus.cat]["view_failures"]
        assert failures == [
            {"view": "train.jsonl", "line": 2, "reason": "NON_OBJECT_RECORD"}
        ]
    finally:
        valid_corpus.close()


def test_f1_unusable_source_or_revision_fields_block(valid_corpus):
    valid_corpus.materialize()
    path = valid_corpus.cat_dir / "train.jsonl"
    rec_no_source = _record("org/clean", "sha1", "b")
    del rec_no_source["source_dataset"]
    rec_blank_source = _record("org/clean", "sha1", "c")
    rec_blank_source["source_dataset"] = "  "
    rec_no_sha = _record("org/clean", "sha1", "d")
    rec_no_sha["sha"] = None
    rec_sentinel_sha = _record("org/clean", "sha1", "e")
    rec_sentinel_sha["sha"] = "unknown"
    path.write_text(
        json.dumps(valid_corpus.train_records[0]) + "\n"
        + json.dumps(rec_no_source) + "\n"
        + json.dumps(rec_blank_source) + "\n"
        + json.dumps(rec_no_sha) + "\n"
        + json.dumps(rec_sentinel_sha) + "\n",
        encoding="utf-8",
    )
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        failures = report["categories"][valid_corpus.cat]["view_failures"]
        assert [(f["line"], f["reason"]) for f in failures] == [
            (2, "UNUSABLE_SOURCE_FIELD"),
            (3, "UNUSABLE_SOURCE_FIELD"),
            (4, "UNUSABLE_REVISION_FIELD"),
            (5, "UNUSABLE_REVISION_FIELD"),  # the "unknown" sentinel is unusable too (F2)
        ]
    finally:
        valid_corpus.close()


def test_f1_empty_readable_eval_is_valid(valid_corpus):
    # the baseline fixture already ships an empty (0-record) eval.jsonl
    valid_corpus.materialize()
    assert (valid_corpus.cat_dir / "eval.jsonl").read_bytes() == b""
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 0
        assert report["view_failures_total"] == 0
    finally:
        valid_corpus.close()


# ============================== F2: revision + provenance evidence


def test_f2_empty_sidecar_is_invalid_not_legacy(valid_corpus):
    valid_corpus.materialize()
    # replace the valid sidecar with an EMPTY object
    valid_corpus.drop_sidecar("org/clean", "sha1")
    valid_corpus.add_sidecar("org/clean", "sha1", {})
    valid_corpus.materialize()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        entry = valid_corpus.contributor(report, "org/clean")
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "PROVENANCE_INVALID"
    finally:
        valid_corpus.close()


def test_f2_sidecar_missing_transformation_fields_is_invalid(valid_corpus):
    valid_corpus.materialize()
    valid_corpus.drop_sidecar("org/clean", "sha1")
    payload = _sidecar_payload("org/clean", "sha1")
    del payload["transform_version"]
    valid_corpus.add_sidecar("org/clean", "sha1", payload)
    valid_corpus.materialize()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        assert valid_corpus.contributor(report, "org/clean")["reason"] == "PROVENANCE_INVALID"
    finally:
        valid_corpus.close()


def test_f2_sidecar_wrong_schema_tag_is_invalid(valid_corpus):
    valid_corpus.materialize()
    valid_corpus.drop_sidecar("org/clean", "sha1")
    valid_corpus.add_sidecar(
        "org/clean", "sha1", _sidecar_payload("org/clean", "sha1", schema="provenance.v0")
    )
    valid_corpus.materialize()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        assert valid_corpus.contributor(report, "org/clean")["reason"] == "PROVENANCE_INVALID"
    finally:
        valid_corpus.close()


def test_f2_sidecar_dataset_mismatch_blocks(valid_corpus):
    valid_corpus.materialize()
    valid_corpus.drop_sidecar("org/clean", "sha1")
    valid_corpus.add_sidecar(
        "org/clean", "sha1", _sidecar_payload("org/OTHER", "sha1")
    )
    valid_corpus.materialize()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        assert valid_corpus.contributor(report, "org/clean")["reason"] == "PROVENANCE_MISMATCH"
    finally:
        valid_corpus.close()


def test_f2_sidecar_revision_mismatch_blocks(valid_corpus):
    valid_corpus.materialize()
    valid_corpus.drop_sidecar("org/clean", "sha1")
    valid_corpus.add_sidecar(
        "org/clean", "sha1", _sidecar_payload("org/clean", "shaOTHER")
    )
    valid_corpus.materialize()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        assert valid_corpus.contributor(report, "org/clean")["reason"] == "PROVENANCE_MISMATCH"
    finally:
        valid_corpus.close()


def test_f2_unpinned_compatibility_loader_blocked_despite_license_allow(
    tmp_path, monkeypatch
):
    """F2 acceptance (negative): a harvest whose loader CANNOT accept the
    revision writes truthful unpinned provenance; the contributor is
    BLOCKED from export even with an explicit license 'allow' recorded."""
    def compat_loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "unpinned row"}])

    monkeypatch.setattr(
        gh, "ask_gemma_schema_map", lambda **kwargs: {
            "accept": True, "reason": "text", "header_col": None,
            "target_col": "content", "test_col": None, "is_raw_code_file": False,
        }
    )
    out_root = tmp_path / "out-unpinned"
    db = HarvesterStateDB(str(tmp_path / "state-unpinned.db"))
    res = gh.harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(out_root),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        type("_API", (), {
            "list_datasets": lambda self, search=None, sort=None, limit=None, expand=None: [
                type("_D", (), {"id": "org/compat", "sha": "sha1", "last_modified": "2026-01-01",
                                "gated": False, "license": "mit", "card_data": None})()
            ],
        })(),
        db,
        dataset_loader=compat_loader,
    )
    assert res["datasets_harvested"] == 1
    sidecar = json.loads(
        gh._provenance_path(out_root / "physics", "org/compat", "sha1").read_text(encoding="utf-8")
    )
    assert sidecar["revision_pinned_preview"] is False
    assert sidecar["revision_pinned_bulk"] is False
    db.close()

    corpus = _GateCorpus(tmp_path, "unpinned-e2e")
    corpus.train_records = [
        json.loads(line)
        for line in (out_root / "physics" / "train.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    eval_path = out_root / "physics" / "eval.jsonl"
    if eval_path.exists():
        corpus.eval_records = [
            json.loads(line) for line in eval_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    corpus.sidecars.append((
        "org/compat", "sha1",
        json.loads(gh._provenance_path(out_root / "physics", "org/compat", "sha1").read_text(encoding="utf-8")),
    ))
    # the transplanted sidecar keeps its REAL content binding: back it
    # with the real staging bytes (iter-2 audit F2).
    shutil.copytree(out_root / "physics" / "staging", corpus.cat_dir / "staging", dirs_exist_ok=True)
    corpus.state_row = {"ds": "org/compat", "sha": "sha1", "license": "mit"}
    corpus.materialize()
    # the EXPLICIT license allow does NOT rescue an unpinned acquisition
    corpus.add_license_decision("org/compat", "sha1", "allow")
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        entry = corpus.contributor(report, "org/compat")
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "REVISION_UNPINNED"
    finally:
        corpus.close()


def test_f2_sentinel_revision_in_state_blocks(valid_corpus):
    """A state row whose sha is the 'unknown' sentinel can never satisfy
    a contributor's revision (F2: reject sentinel revisions)."""
    valid_corpus.materialize()
    # state row re-recorded with the sentinel sha -> REVISION_STALE vs sha1
    valid_corpus.db.record_result(
        "org/clean", valid_corpus.cat, "downloads", None,
        "2026-01-01", "HARVESTED", records_saved=1, license="mit",
    )
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        assert valid_corpus.contributor(report, "org/clean")["reason"] == "REVISION_STALE"
    finally:
        valid_corpus.close()


def test_f2_stream_mismatch_between_sidecar_and_state_blocks(valid_corpus):
    """The sidecar's recorded stream shape must match the state row's
    LIVE-5 split/config signals (F2: match the source stream)."""
    valid_corpus.materialize()
    valid_corpus.drop_sidecar("org/clean", "sha1")
    valid_corpus.add_sidecar(
        "org/clean", "sha1", _sidecar_payload("org/clean", "sha1", split="filedata")
    )
    # the state row records split=train (as a real harvest of the pinned
    # train split did); the sidecar claims filedata -> disagreement
    valid_corpus.state_schema_split = "train"
    valid_corpus.materialize()
    try:
        exit_code, report = valid_corpus.export_check()
        assert exit_code == 3
        assert valid_corpus.contributor(report, "org/clean")["reason"] == "PROVENANCE_MISMATCH"
    finally:
        valid_corpus.close()


# ================================= F3: split roles, holdout precedence


def test_f3_unreviewed_filedata_blocked_with_allowlisted_license(valid_corpus):
    """An unknown-role split blocks BEFORE license resolution even when
    the license would resolve by policy."""
    corpus = valid_corpus
    corpus.drop_sidecar("org/clean", "sha1")
    corpus.add_sidecar("org/clean", "sha1", _sidecar_payload("org/clean", "sha1", split="filedata"))
    corpus.materialize()
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        entry = corpus.contributor(report, "org/clean")
        assert entry["verdict"] == "REVIEW"
        assert entry["reason"] == "SPLIT_ROLE_UNREVIEWED"
    finally:
        corpus.close()


def test_f3_unreviewed_filedata_blocked_despite_explicit_license_allow(valid_corpus):
    corpus = valid_corpus
    corpus.drop_sidecar("org/clean", "sha1")
    corpus.add_sidecar("org/clean", "sha1", _sidecar_payload("org/clean", "sha1", split="filedata"))
    corpus.materialize()
    corpus.add_license_decision("org/clean", "sha1", "allow")
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        entry = corpus.contributor(report, "org/clean")
        assert entry["verdict"] == "REVIEW"
        assert entry["reason"] == "SPLIT_ROLE_UNREVIEWED"
    finally:
        corpus.close()


def test_f3_approved_split_passes_only_within_scope(tmp_path):
    """The split-role allow decision is scoped to (dataset, split): the
    approved contributor resolves; a DIFFERENT split of ANOTHER dataset
    stays unreviewed; a block decision keeps its contributor out."""
    corpus = _GateCorpus(tmp_path, "scope")
    corpus.train_records = [_record("org/fd", "shaFD", "fd"), _record("org/od", "shaOD", "od")]
    corpus.add_sidecar("org/fd", "shaFD", _sidecar_payload("org/fd", "shaFD", split="filedata"))
    corpus.add_sidecar("org/od", "shaOD", _sidecar_payload("org/od", "shaOD", split="otherdata"))
    corpus.state_row = {"ds": "org/fd", "sha": "shaFD", "license": "mit"}
    corpus.materialize()
    corpus.db.record_result("org/od", "python", "downloads", "shaOD",
                            "2026-01-01", "HARVESTED", records_saved=1,
                            schema_map={"split": "otherdata"}, license="mit")
    corpus.db.set_split_role_decision("org/fd", "filedata", "allow", decided_by="reviewer")
    corpus.db.set_split_role_decision("org/od", "otherdata", "block", decided_by="reviewer")
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        fd = corpus.contributor(report, "org/fd")
        assert fd["verdict"] == "ALLOWED" and fd["reason"] == "POLICY_RESOLVED"
        od = corpus.contributor(report, "org/od")
        assert od["verdict"] == "BLOCKED" and od["reason"] == "SPLIT_ROLE_BLOCKED"
    finally:
        corpus.close()


def test_f3_holdout_blocked_even_after_license_and_role_approval(valid_corpus):
    corpus = valid_corpus
    corpus.drop_sidecar("org/clean", "sha1")
    corpus.add_sidecar("org/clean", "sha1", _sidecar_payload("org/clean", "sha1", split="test"))
    corpus.materialize()
    corpus.add_license_decision("org/clean", "sha1", "allow")
    with pytest.raises(ValueError, match="not decidable"):
        corpus.db.set_split_role_decision("org/clean", "test", "allow")
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        entry = corpus.contributor(report, "org/clean")
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "HOLDOUT_SPLIT"
    finally:
        corpus.close()


def test_f3_conflicting_role_lists_cannot_acquire_or_export():
    """A split name present in BOTH role lists resolves to HOLDOUT
    everywhere: the fallback chooser refuses it (cannot acquire) and the
    gate blocks it (cannot export) — holdout precedence, F3."""
    try:
        gh.SPLIT_ROLE_POLICY["train_aliases"] = ("train", "mystery")
        gh.SPLIT_ROLE_POLICY["holdout_splits"] = ("test", "mystery")
        assert gh._source_split_role("mystery") == "holdout"
        assert gh._choose_fallback_split(["mystery"]) is None
        assert gh._choose_fallback_split(["mystery", "filedata"]) == "filedata"
    finally:
        gh._apply_split_role_policy({})
    assert gh._source_split_role("mystery") == "other"


# ==================================== CLI surface: --decide-split-role


def test_decide_split_role_cli_records_and_resolves(valid_corpus):
    corpus = valid_corpus
    corpus.drop_sidecar("org/clean", "sha1")
    corpus.add_sidecar("org/clean", "sha1", _sidecar_payload("org/clean", "sha1", split="filedata"))
    corpus.materialize()
    cfg_path = corpus.out_root.parent / f"gate_cfg_{corpus.out_root.name}.yaml"
    cfg_path.write_text(
        "harvester:\n"
        "  top_k: 5\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{corpus.out_root.as_posix()}"\n'
        f'  state_db: "{corpus.db_path.as_posix()}"\n'
        "  local_llm:\n"
        '    model: "m"\n'
        '    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n'
        "  license_allowlist:\n"
        '    - "mit"\n'
        "categories:\n"
        f"  {corpus.cat}:\n"
        f'    search_query: "{corpus.cat} code"\n'
        '    modality: "code"\n',
        encoding="utf-8",
    )
    try:
        assert corpus.export_check()[0] == 3  # unreviewed
        assert gh.run([
            "--config", str(cfg_path), "--decide-split-role", "org/clean",
            "--decision-split", "filedata", "--decision", "allow",
            "--decided-by", "reviewer-9", "--decision-note",
            "upstream filedata = raw training rows, reviewed",
        ]) == 0
        decision = corpus.db.get_split_role_decision("org/clean", "filedata")
        assert decision["decision"] == "allow" and decision["decided_by"] == "reviewer-9"
        exit_code, report = corpus.export_check()
        assert exit_code == 0
        assert corpus.contributor(report, "org/clean")["reason"] == "POLICY_RESOLVED"
        # a holdout split is not decidable through the CLI either
        assert gh.run([
            "--config", str(cfg_path), "--decide-split-role", "org/clean",
            "--decision-split", "test", "--decision", "allow",
        ]) == 1
    finally:
        corpus.close()


def test_decide_split_role_requires_split_and_decision(valid_corpus):
    corpus = valid_corpus
    corpus.materialize()
    cfg_path = corpus.out_root.parent / f"gate_cfg_{corpus.out_root.name}.yaml"
    cfg_path.write_text(
        "harvester:\n"
        "  top_k: 5\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{corpus.out_root.as_posix()}"\n'
        f'  state_db: "{corpus.db_path.as_posix()}"\n'
        "  local_llm:\n"
        '    model: "m"\n'
        '    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n'
        "categories:\n"
        f"  {corpus.cat}:\n"
        f'    search_query: "{corpus.cat} code"\n'
        '    modality: "code"\n',
        encoding="utf-8",
    )
    try:
        with pytest.raises(ValueError, match="--decision"):
            gh.run(["--config", str(cfg_path), "--decide-split-role", "org/clean"])
        with pytest.raises(ValueError, match="--decision-split"):
            gh.run([
                "--config", str(cfg_path), "--decide-split-role", "org/clean",
                "--decision", "allow",
            ])
    finally:
        corpus.close()
