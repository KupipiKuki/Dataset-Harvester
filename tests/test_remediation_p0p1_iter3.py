"""Regression tests for the P0/P1 iteration-3 remediations — the coder
return for audit qa_qc/reports/P0P1-2026-12-02_iter2_audit.md (REJECT,
two P0 findings on the strict export gate):

- **F2 A zero-yield retry can approve older unpinned rows**: a pinned
  same-SHA retry that stages ZERO replacement rows no longer rewrites
  the provenance sidecar — retained records stay under their ORIGINAL
  evidence (the original sidecar, with its own truthful pin flags), so
  new attempt metadata can never qualify old bytes it does not describe.
  The sidecar additionally carries a CONTENT BINDING (`staging_sha256` /
  `records_staged`) that the gate re-verifies against the physical
  staging file: a partial staging/sidecar update is a blocked mismatched
  pair. The state row must itself record the stream shape; missing
  stream identity blocks on its own (STREAM_IDENTITY_MISSING), and the
  config comparison uses the unambiguous default representation
  (absent == None == default; a recorded nondefault config must match
  exactly).
- **F1 Some invalid or unparseable records evade structured view
  validation**: the strict view scanner rejects the nonstandard numeric
  literals NaN / Infinity / -Infinity (NONSTANDARD_NUMBER) and converts
  expected parser failures and resource limits — a plain ValueError from
  the int/str conversion limit on a huge integer literal, a
  RecursionError from deep nesting — into categorized view failures
  (PARSER_LIMIT) carrying the 1-based line number, instead of letting
  them escape the report builder. Exit `3` and report-writing behavior
  are preserved.

Structure mirrors the suite's conventions (mirrored-not-imported); every
negative case isolates ONE condition on an otherwise-valid fixture, goes
through the CLI boundary (`gh.run(["--config", ..., "--export-check"])`)
for the gate verdicts, and asserts BOTH the exit code
(RUN_EXIT_EXPORT_BLOCKED = 3) and the report reason. No network access —
the LLM seam is monkeypatched and the loaders are in-memory iterables.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

# ---------------------------------------------------------------- doubles

VALID_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _EnrichedAPI:
    """hub-1.x-shaped double: accepts expand, serves every sort."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None,
                      limit: Any = None, expand: Optional[List[str]] = None) -> List[_DS]:
        return list(self.items)


# ------------------------------------------------------------- fixtures


def _record(ds_id: str, sha_key: str, tag: str) -> Dict[str, Any]:
    return {
        "full_code": f"def fn_{tag}():\n    return {tag!r}\n",
        "source_dataset": ds_id,
        "sha": sha_key,
        "header": f"# {tag}",
    }


def _sidecar_payload(
    ds_id: str,
    sha_key: str,
    *,
    split: str = "train",
    config: Optional[str] = None,
    schema: Any = None,
    pinned: bool = True,
) -> Dict[str, Any]:
    """A VALID provenance sidecar; kwargs mutate one field at a time.
    The content binding (`staging_sha256`) is bound by the fixture when
    the staging file is written."""
    return {
        "schema": gh.PROVENANCE_SCHEMA_VERSION if schema is None else schema,
        "dataset_id": ds_id,
        "revision": sha_key,
        "split": split,
        "split_role": gh._source_split_role(split),
        "config": config,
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


def _harvest_cfg(out_root: Path) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(out_root),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


def _gate_cfg_path(
    tmp_path: Path, tag: str, out_root: Path, db_path: Path,
    cat: str = "physics", modality: str = "text",
) -> Path:
    cfg_path = tmp_path / f"gate_cfg_{tag}.yaml"
    cfg_path.write_text(
        "harvester:\n"
        "  top_k: 5\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        "  local_llm:\n"
        '    model: "m"\n'
        '    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n'
        "  license_allowlist:\n"
        '    - "mit"\n'
        "categories:\n"
        f"  {cat}:\n"
        f'    search_query: "{cat} code"\n'
        f'    modality: "{modality}"\n',
        encoding="utf-8",
    )
    return cfg_path


class _Corpus:
    """A hand-built VALID export fixture: both views exist, one clean
    contributor (org/x @ sha1, mit license, pinned sidecar, train
    split). Every test isolates ONE mutation on a deep copy of this."""

    def __init__(self, tmp_path: Path, tag: str) -> None:
        self.out_root = tmp_path / f"gate-{tag}"
        self.cat = "python"
        self.cat_dir = self.out_root / self.cat
        (self.cat_dir / "staging").mkdir(parents=True)
        self.db_path = tmp_path / f"state-{tag}.db"
        self.db = HarvesterStateDB(str(self.db_path))
        self.sha_key = "sha1"
        self.train_records: List[Dict[str, Any]] = [_record("org/x", self.sha_key, "a")]
        self.eval_records: List[Dict[str, Any]] = []
        self.sidecar: Optional[Dict[str, Any]] = _sidecar_payload("org/x", self.sha_key)
        # the state row's recorded stream shape (the LIVE-5 schema_json
        # signals): by default it truthfully matches the sidecar
        self.state_schema: Optional[Dict[str, Any]] = {"split": "train"}

    # -- mutation surface ---------------------------------------------------

    def replace_sidecar(self, payload: Dict[str, Any]) -> None:
        self.sidecar = payload

    def drop_sidecar(self) -> None:
        self.sidecar = None

    def set_state_schema(self, schema: Optional[Dict[str, Any]]) -> None:
        """The state row's recorded stream shape (the LIVE-5 schema_json
        signals recorded by record_result)."""
        self.state_schema = schema

    def add_license_decision(self, decision: str) -> None:
        self.db.set_license_decision(
            "org/x", self.cat, self.sha_key, decision,
            decided_by="reviewer", note="test",
        )

    # -- materialization ------------------------------------------------------

    def materialize(self) -> None:
        (self.cat_dir / "train.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in self.train_records),
            encoding="utf-8",
        )
        # eval.jsonl is always CREATED (possibly empty) — an intentionally
        # empty, readable view is valid (F1 acceptance).
        (self.cat_dir / "eval.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in self.eval_records),
            encoding="utf-8",
        )
        if self.sidecar is not None:
            # bind the sidecar to the staging bytes it claims
            gh._atomic_write_jsonl(
                gh._corpus_staging_path(self.cat_dir, "org/x", self.sha_key),
                [self.train_records[0]],
            )
            self.sidecar = dict(self.sidecar)
            self.sidecar["staging_sha256"] = gh._file_sha256(
                gh._corpus_staging_path(self.cat_dir, "org/x", self.sha_key)
            )
            gh._atomic_write_json(
                gh._provenance_path(self.cat_dir, "org/x", self.sha_key),
                self.sidecar,
            )
        if self.state_schema is not None:
            self.db.record_result(
                "org/x", self.cat, "downloads", self.sha_key,
                "2026-01-01", "HARVESTED", records_saved=1,
                schema_map=self.state_schema, license="mit",
            )

    # -- CLI boundary ----------------------------------------------------------

    def export_check(self) -> Tuple[int, Dict[str, Any]]:
        cfg_path = _gate_cfg_path(
            self.out_root.parent, self.out_root.name, self.out_root, self.db_path,
            cat=self.cat, modality="code",
        )
        exit_code = gh.run(["--config", str(cfg_path), "--export-check"])
        report_path = self.out_root / "export_gate_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        return exit_code, report

    def contributor(self, report: Dict[str, Any]) -> Dict[str, Any]:
        entries = [
            e for e in report["categories"][self.cat]["contributors"]
            if e["dataset_id"] == "org/x"
        ]
        assert len(entries) == 1
        return entries[0]

    def close(self) -> None:
        self.db.close()


@pytest.fixture()
def valid_corpus(tmp_path):
    """The F2 'valid fixture' baseline: a pinned, fully-bound contributor
    under an allowlisted license; export passes with exit 0."""
    corpus = _Corpus(tmp_path, "valid")
    return corpus


def _report_for(out_root: Path, cat: str) -> Dict[str, Any]:
    return json.loads(
        (out_root / "export_gate_report.json").read_text(encoding="utf-8")
    )


def _entry_for(report: Dict[str, Any], cat: str, ds_id: str) -> Dict[str, Any]:
    entries = [
        e for e in report["categories"][cat]["contributors"]
        if e["dataset_id"] == ds_id
    ]
    assert len(entries) == 1
    return entries[0]


# ============ F2: the zero-yield retry can no longer approve old rows


def test_f2_unpinned_then_pinned_zero_yield_retry_keeps_row_blocked(
    tmp_path, monkeypatch
):
    """The audit's exact mechanism: attempt 1 is an UNPINNED harvest that
    stages one row (REVISION_UNPINNED, exit 3); the operator recovers and
    retries PINNED at the same SHA — but the retry stages ZERO rows (the
    normalization budget drops the replacement row). The retained row
    must stay governed by its ORIGINAL (unpinned) evidence: still blocked,
    never qualified by the retry's new pin metadata."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))
    out_root = tmp_path / "out-zero"
    db = HarvesterStateDB(str(tmp_path / "state-zero.db"))
    cat_dir = out_root / "physics"
    cfg_path = _gate_cfg_path(tmp_path, "zero", out_root, tmp_path / "state-zero.db")
    sidecar_path = gh._provenance_path(cat_dir, "org/zx", "sha1")

    # ---- attempt 1: the compatibility loader (no revision kwarg) ----
    def compat_loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "unpinned row"}])

    res1 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _harvest_cfg(out_root),
        _EnrichedAPI([_DS("org/zx", "sha1", "2026-01-01", license="mit")]),
        db, dataset_loader=compat_loader,
    )
    assert res1["datasets_harvested"] == 1
    sidecar1 = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar1["revision_pinned_preview"] is False
    assert sidecar1["revision_pinned_bulk"] is False
    assert sidecar1["records_staged"] == 1

    # the gate blocks the unpinned acquisition (exit 3)
    assert gh.run(["--config", str(cfg_path), "--export-check"]) == gh.RUN_EXIT_EXPORT_BLOCKED
    entry1 = _entry_for(_report_for(out_root, "physics"), "physics", "org/zx")
    assert entry1["verdict"] == "BLOCKED" and entry1["reason"] == "REVISION_UNPINNED"

    # ---- scoped recovery, then the PINNED zero-yield retry ----
    assert gh.run([
        "--config", str(cfg_path), "--recover", "org/zx", "--category", "physics",
    ]) == 0
    assert db.dataset_row("org/zx", "physics") is None

    def pinned_loader(ds_id: str, split: str = "train", streaming: bool = True,
                      revision: Optional[str] = None) -> Any:
        # the pinned retry DOES receive the revision — but its only row
        # exceeds the normalization budget and stages nothing
        return iter([{"content": "x" * 9000}])

    harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _harvest_cfg(out_root),
        _EnrichedAPI([_DS("org/zx", "sha1", "2026-01-01", license="mit")]),
        db, dataset_loader=pinned_loader,
    )
    row = db.dataset_row("org/zx", "physics")
    assert row["status"] == "HARVESTED_EMPTY" and row["records_saved"] == 0

    # the retry left the retained evidence UNTOUCHED: the sidecar is
    # still attempt 1's (records_staged=1, unpinned) and the staging
    # still holds the original row
    sidecar2 = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar2 == sidecar1
    staging_path = gh._corpus_staging_path(cat_dir, "org/zx", "sha1")
    staged = [
        json.loads(line) for line in
        staging_path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    assert len(staged) == 1 and staged[0]["source_dataset"] == "org/zx"

    # the gate still BLOCKS the retained row — the retry's pin metadata
    # cannot qualify bytes it did not stage
    assert gh.run(["--config", str(cfg_path), "--export-check"]) == gh.RUN_EXIT_EXPORT_BLOCKED
    entry2 = _entry_for(_report_for(out_root, "physics"), "physics", "org/zx")
    assert entry2["verdict"] == "BLOCKED"
    assert entry2["reason"] == "REVISION_UNPINNED"
    # the retained row is still materialized (blocked, not deleted)
    train_lines = [
        json.loads(line) for line in
        (cat_dir / "train.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(train_lines) == 1
    db.close()


def test_f2_pinned_same_sha_retry_stages_replacement_and_gate_approves(
    tmp_path, monkeypatch
):
    """Positive control: a pinned same-SHA retry that DOES stage a
    replacement row rewrites the staging, rewrites the sidecar with the
    matching new binding, and the gate approves the REPLACEMENT rows
    (not the originals) with their matching evidence."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))
    out_root = tmp_path / "out-repl"
    db = HarvesterStateDB(str(tmp_path / "state-repl.db"))
    cat_dir = out_root / "physics"
    cfg_path = _gate_cfg_path(tmp_path, "repl", out_root, tmp_path / "state-repl.db")
    sidecar_path = gh._provenance_path(cat_dir, "org/rr", "sha1")
    staging_path = gh._corpus_staging_path(cat_dir, "org/rr", "sha1")

    def pinned_loader(ds_id: str, split: str = "train", streaming: bool = True,
                      revision: Optional[str] = None) -> Any:
        return iter([{"content": "original row"}])

    # attempt 1: pinned, stages the original row
    res1 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _harvest_cfg(out_root),
        _EnrichedAPI([_DS("org/rr", "sha1", "2026-01-01", license="mit")]),
        db, dataset_loader=pinned_loader,
    )
    assert res1["datasets_harvested"] == 1
    sidecar1 = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar1["revision_pinned_preview"] is True
    assert sidecar1["revision_pinned_bulk"] is True
    assert sidecar1["records_staged"] == 1
    assert sidecar1["staging_sha256"] == gh._file_sha256(staging_path)
    assert "original row" in staging_path.read_text(encoding="utf-8")

    # scoped recovery, then the pinned same-SHA retry
    assert gh.run([
        "--config", str(cfg_path), "--recover", "org/rr", "--category", "physics",
    ]) == 0

    def pinned_retry_loader(ds_id: str, split: str = "train", streaming: bool = True,
                            revision: Optional[str] = None) -> Any:
        return iter([{"content": "replacement row"}])

    res2 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _harvest_cfg(out_root),
        _EnrichedAPI([_DS("org/rr", "sha1", "2026-01-01", license="mit")]),
        db, dataset_loader=pinned_retry_loader,
    )
    assert res2["datasets_harvested"] == 1

    # the replacement STAGED: staging rewritten, sidecar re-bound
    staging_text = staging_path.read_text(encoding="utf-8")
    assert "replacement row" in staging_text
    assert "original row" not in staging_text
    sidecar2 = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar2["records_staged"] == 1
    assert sidecar2["staging_sha256"] == gh._file_sha256(staging_path)
    assert sidecar2["staging_sha256"] != sidecar1["staging_sha256"]

    # the gate approves the REPLACEMENT rows under their matching evidence
    assert gh.run(["--config", str(cfg_path), "--export-check"]) == 0
    report = _report_for(out_root, "physics")
    entry = _entry_for(report, "physics", "org/rr")
    assert entry["verdict"] == "ALLOWED" and entry["reason"] == "POLICY_RESOLVED"
    assert report["contributors_blocked"] == 0
    # the exported views hold the replacement row (its train/eval
    # placement is content-hashed, so assert over BOTH materialized views)
    views_text = "\n".join(
        p.read_text(encoding="utf-8") for p in
        (cat_dir / "train.jsonl", cat_dir / "eval.jsonl")
    )
    assert "replacement row" in views_text
    assert "original row" not in views_text
    db.close()


def test_f2_partial_update_staging_without_provenance_blocks_pair(
    tmp_path, monkeypatch
):
    """A failure injected BETWEEN the corpus staging update and the
    provenance write (the stage-then-claim sequence) must leave a pair
    the next export check CANNOT approve: the sidecar still binds the
    OLD bytes while staging holds NEW ones -> STAGING_EVIDENCE_MISMATCH."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))
    out_root = tmp_path / "out-pair"
    db = HarvesterStateDB(str(tmp_path / "state-pair.db"))
    cat_dir = out_root / "physics"
    cfg_path = _gate_cfg_path(tmp_path, "pair", out_root, tmp_path / "state-pair.db")
    sidecar_path = gh._provenance_path(cat_dir, "org/pp", "sha1")
    staging_path = gh._corpus_staging_path(cat_dir, "org/pp", "sha1")

    def pinned_loader(ds_id: str, split: str = "train", streaming: bool = True,
                      revision: Optional[str] = None) -> Any:
        return iter([{"content": "first row"}])

    # attempt 1: pinned, stages + provenances + materializes cleanly
    res1 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _harvest_cfg(out_root),
        _EnrichedAPI([_DS("org/pp", "sha1", "2026-01-01", license="mit")]),
        db, dataset_loader=pinned_loader,
    )
    assert res1["datasets_harvested"] == 1
    sidecar1 = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar1["staging_sha256"] == gh._file_sha256(staging_path)

    # scoped recovery; the retry stages DIFFERENT bytes but the
    # provenance write fails (injected crash between the two updates)
    assert gh.run([
        "--config", str(cfg_path), "--recover", "org/pp", "--category", "physics",
    ]) == 0

    real_write = gh._write_staging_provenance

    def failing_write(*args: Any, **kwargs: Any) -> None:
        raise OSError("injected: crash between staging and provenance")

    monkeypatch.setattr(gh, "_write_staging_provenance", failing_write)

    def pinned_retry_loader(ds_id: str, split: str = "train", streaming: bool = True,
                            revision: Optional[str] = None) -> Any:
        return iter([{"content": "second row"}])

    with pytest.raises(OSError, match="injected"):
        harvest_category(
            "physics", {"search_query": "q", "modality": "text"},
            _harvest_cfg(out_root),
            _EnrichedAPI([_DS("org/pp", "sha1", "2026-01-01", license="mit")]),
            db, dataset_loader=pinned_retry_loader,
        )
    monkeypatch.setattr(gh, "_write_staging_provenance", real_write)

    # staging now holds the SECOND attempt's bytes; the sidecar still
    # describes the FIRST attempt's bytes
    staging_text = staging_path.read_text(encoding="utf-8")
    assert "second row" in staging_text
    sidecar_after = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar_after == sidecar1

    # the crashed attempt never committed a state row; a follow-up
    # zero-yield pinned retry re-records the row (HARVESTED_EMPTY) while
    # staging/sidecar stay the mismatched pair they were left as
    def zero_yield_loader(ds_id: str, split: str = "train", streaming: bool = True,
                          revision: Optional[str] = None) -> Any:
        return iter([{"content": "x" * 9000}])

    harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _harvest_cfg(out_root),
        _EnrichedAPI([_DS("org/pp", "sha1", "2026-01-01", license="mit")]),
        db, dataset_loader=zero_yield_loader,
    )
    row = db.dataset_row("org/pp", "physics")
    assert row["status"] == "HARVESTED_EMPTY"
    assert json.loads(sidecar_path.read_text(encoding="utf-8")) == sidecar1

    # the next export check cannot approve the mismatched pair
    assert gh.run(["--config", str(cfg_path), "--export-check"]) == gh.RUN_EXIT_EXPORT_BLOCKED
    entry = _entry_for(_report_for(out_root, "physics"), "physics", "org/pp")
    assert entry["verdict"] == "BLOCKED"
    assert entry["reason"] == "STAGING_EVIDENCE_MISMATCH"
    db.close()


# ================ F2: trusted stream identity, split+config together


def test_f2_missing_stream_identity_blocks_despite_explicit_license_allow(
    valid_corpus,
):
    """A state row that recorded NO stream shape (no split signal in its
    schema_json) cannot corroborate the sidecar: STREAM_IDENTITY_MISSING
    blocks — an explicit license 'allow' does not rescue it."""
    corpus = valid_corpus
    corpus.set_state_schema({})  # the ONLY condition: no split signal
    corpus.materialize()
    corpus.add_license_decision("allow")
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == gh.RUN_EXIT_EXPORT_BLOCKED == 3
        entry = corpus.contributor(report)
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "STREAM_IDENTITY_MISSING"
    finally:
        corpus.close()


def test_f2_absent_state_config_rejects_nondefault_sidecar_config(valid_corpus):
    """The unambiguous default representation: an ABSENT state config
    means default (None). A sidecar claiming a NONDEFAULT config against
    it is a mismatch — with an explicit license allow, still blocked."""
    corpus = valid_corpus
    corpus.replace_sidecar(
        _sidecar_payload("org/x", corpus.sha_key, config="advanced")
    )
    corpus.materialize()
    corpus.add_license_decision("allow")
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        entry = corpus.contributor(report)
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "PROVENANCE_MISMATCH"
    finally:
        corpus.close()


def test_f2_matching_nondefault_config_resolves(valid_corpus):
    """Positive control for the config representation: a RECORDED
    nondefault state config matching the sidecar's config resolves
    cleanly (no bypass in either direction)."""
    corpus = valid_corpus
    corpus.replace_sidecar(
        _sidecar_payload("org/x", corpus.sha_key, config="advanced")
    )
    corpus.set_state_schema({"split": "train", "config": "advanced"})
    corpus.materialize()
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 0
        entry = corpus.contributor(report)
        assert entry["verdict"] == "ALLOWED" and entry["reason"] == "POLICY_RESOLVED"
    finally:
        corpus.close()


def test_f2_default_config_agreement_resolves(valid_corpus):
    """Control: absent state config + sidecar default (None) agree — the
    default representation is unambiguous on both sides."""
    corpus = valid_corpus
    corpus.set_state_schema({"split": "train"})  # no config key at all
    corpus.materialize()
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 0
        assert corpus.contributor(report)["reason"] == "POLICY_RESOLVED"
    finally:
        corpus.close()


def test_f2_content_binding_enforced_against_staging_bytes(valid_corpus):
    """The gate re-verifies the sidecar's content binding against the
    physical staging file: tampered staging bytes (same record count)
    are a mismatched pair."""
    corpus = valid_corpus
    corpus.materialize()
    # rewrite the staging file with DIFFERENT content (same record count)
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(corpus.cat_dir, "org/x", corpus.sha_key),
        [_record("org/x", corpus.sha_key, "tampered")],
    )
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        entry = corpus.contributor(report)
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "STAGING_EVIDENCE_MISMATCH"
    finally:
        corpus.close()


def test_f2_sidecar_missing_binding_field_is_invalid(valid_corpus):
    """A sidecar without the content binding field cannot prove it
    describes the staged bytes: PROVENANCE_INVALID."""
    corpus = valid_corpus
    corpus.materialize()
    # strip the binding from the ON-DISK sidecar (materialize re-binds a
    # sidecar that lacks the field, so mutate the published file)
    sidecar_path = gh._provenance_path(corpus.cat_dir, "org/x", corpus.sha_key)
    payload = json.loads(sidecar_path.read_text(encoding="utf-8"))
    del payload["staging_sha256"]
    gh._atomic_write_json(sidecar_path, payload)
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        assert corpus.contributor(report)["reason"] == "PROVENANCE_INVALID"
    finally:
        corpus.close()


# ================ F1: invalid JSON literals and parser limits


def test_f1_nan_literal_blocks_with_line_number(valid_corpus):
    corpus = valid_corpus
    corpus.materialize()
    path = corpus.cat_dir / "train.jsonl"
    good = path.read_text(encoding="utf-8")
    path.write_text(good + '{"note": NaN, "extra": 1}\n', encoding="utf-8")  # line 2
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == gh.RUN_EXIT_EXPORT_BLOCKED == 3
        failures = report["categories"][corpus.cat]["view_failures"]
        assert failures == [
            {"view": "train.jsonl", "line": 2, "reason": "NONSTANDARD_NUMBER"}
        ]
    finally:
        corpus.close()


@pytest.mark.parametrize("literal", ["Infinity", "-Infinity"])
def test_f1_infinity_literals_block(valid_corpus, literal):
    corpus = valid_corpus
    corpus.materialize()
    path = corpus.cat_dir / "train.jsonl"
    good = path.read_text(encoding="utf-8")
    path.write_text(good + '{"score": ' + literal + "}\n", encoding="utf-8")  # line 2
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 3
        failures = report["categories"][corpus.cat]["view_failures"]
        assert failures == [
            {"view": "train.jsonl", "line": 2, "reason": "NONSTANDARD_NUMBER"}
        ]
    finally:
        corpus.close()


def test_f1_parser_limit_integer_blocks_and_replaces_prior_report(valid_corpus):
    """A record the configured parser cannot consume — a 5,000-digit
    integer literal beyond CPython's int/str conversion limit — raises a
    plain ValueError out of json.loads; the scanner converts it into a
    PARSER_LIMIT view failure with the affected line. The previously
    SUCCESSFUL report is replaced by the new blocking report."""
    corpus = valid_corpus
    corpus.materialize()
    # first: a successful check publishes a clean report
    exit_code, report = corpus.export_check()
    assert exit_code == 0
    assert report["view_failures_total"] == 0
    prior_generated_at = report["generated_at"]

    path = corpus.cat_dir / "train.jsonl"
    good = path.read_text(encoding="utf-8")
    # line 2: a 5,000-digit integer (CPython's default limit is 4,300)
    path.write_text(good + '{"n": ' + "9" * 5000 + "}\n", encoding="utf-8")
    exit_code2, report2 = corpus.export_check()
    assert exit_code2 == 3
    assert report2["generated_at"] != prior_generated_at  # the report was REPLACED
    failures = report2["categories"][corpus.cat]["view_failures"]
    assert failures == [{"view": "train.jsonl", "line": 2, "reason": "PARSER_LIMIT"}]
    assert report2["view_failures_total"] == 1
    # the still-parseable line-1 contributor is intact; the VIEW blocks
    entry = corpus.contributor(report2)
    assert entry["reason"] == "POLICY_RESOLVED"
    corpus.close()


def test_f1_deeply_nested_record_blocks(valid_corpus):
    """A record beyond the parser's recursion budget (deep nesting) is a
    BLOCKING view failure with its line — never a report-builder escape.
    The decoder's recursion budget is platform/stack-dependent: on the
    Windows 3.14 runner the 20,000-level array raises RecursionError
    (PARSER_LIMIT), while on the Linux 3.14 CI runner the C scanner
    parses it and the non-object record surfaces as NON_OBJECT_RECORD
    (audit iter5 CI-1). Either way the export must block with the
    affected view and line named; the deterministic PARSER_LIMIT leg is
    test_f1_recursion_limit_blocks_parser_limit_and_replaces_prior_report
    below."""
    corpus = valid_corpus
    corpus.materialize()
    path = corpus.cat_dir / "train.jsonl"
    good = path.read_text(encoding="utf-8")
    path.write_text(good + "[" * 20000 + "]" * 20000 + "\n", encoding="utf-8")  # line 2
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == gh.RUN_EXIT_EXPORT_BLOCKED == 3
        failures = report["categories"][corpus.cat]["view_failures"]
        assert len(failures) == 1
        assert failures[0]["view"] == "train.jsonl"
        assert failures[0]["line"] == 2
        assert failures[0]["reason"] in ("PARSER_LIMIT", "NON_OBJECT_RECORD")
    finally:
        corpus.close()


def test_f1_recursion_limit_blocks_parser_limit_and_replaces_prior_report(
    valid_corpus, monkeypatch
):
    """Deterministic RecursionError leg (audit iter5 CI-1). The C
    scanner's recursion budget is platform/stack-dependent, so this leg
    pins the PURE-PYTHON scanner for the view scan — whose recursion is
    governed by sys.setrecursionlimit on every platform — and lowers the
    limit, making a moderately nested record raise RecursionError
    deterministically. The gate converts it into a PARSER_LIMIT view
    failure with the affected line, and the previously SUCCESSFUL report
    is replaced by the new blocking report."""
    import json.scanner

    corpus = valid_corpus
    corpus.materialize()
    # first: a successful check publishes a clean report
    exit_code, report = corpus.export_check()
    assert exit_code == 0
    assert report["view_failures_total"] == 0
    prior_generated_at = report["generated_at"]

    # json.loads(..., parse_constant=...) builds a FRESH decoder per call,
    # and JSONDecoder.__init__ resolves scanner.make_scanner at call time —
    # so patching json.scanner.make_scanner pins the pure-Python scanner
    # exactly for the gate's strict view scan (sidecar/staging reads use
    # the import-time default decoder and are unaffected).
    monkeypatch.setattr(json.scanner, "make_scanner", json.scanner.py_make_scanner)
    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(400)
    try:
        path = corpus.cat_dir / "train.jsonl"
        good = path.read_text(encoding="utf-8")
        # line 2: nesting far beyond the lowered limit -> RecursionError
        path.write_text(good + "[" * 5000 + "]" * 5000 + "\n", encoding="utf-8")
        exit_code2, report2 = corpus.export_check()
    finally:
        sys.setrecursionlimit(old_limit)
    assert exit_code2 == 3
    assert report2["generated_at"] != prior_generated_at  # the report was REPLACED
    failures = report2["categories"][corpus.cat]["view_failures"]
    assert failures == [{"view": "train.jsonl", "line": 2, "reason": "PARSER_LIMIT"}]
    assert report2["view_failures_total"] == 1
    # the still-parseable line-1 contributor is intact; the VIEW blocks
    entry = corpus.contributor(report2)
    assert entry["reason"] == "POLICY_RESOLVED"
    corpus.close()


def test_f1_valid_jsonl_and_empty_eval_still_pass(valid_corpus):
    """Controls (unchanged iter-1 behavior): valid JSONL records and an
    intentionally empty but readable eval view pass with exit 0 — the
    hardening never rejects a conforming export."""
    corpus = valid_corpus
    corpus.eval_records = []  # empty readable eval
    corpus.materialize()
    try:
        exit_code, report = corpus.export_check()
        assert exit_code == 0
        assert report["view_failures_total"] == 0
        assert corpus.contributor(report)["reason"] == "POLICY_RESOLVED"
    finally:
        corpus.close()
