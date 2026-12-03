"""Regression tests for the P0/P1 iteration-5 remediations — the coder
return for audit qa_qc/reports/P0P1-2026-12-02_iter4_audit.md (REJECT,
F2a + F2b):

- **F2a A matching target can hide a stale prompt**: the export-surface
  membership check now hashes the COMPLETE exported record
  (``_record_surface_sha`` — every field, not only ``full_code``), so a
  stale QA row whose answer matches the pinned replacement's answer (or
  whose ``unit_tests`` payload changed while ``full_code`` did not) no
  longer passes as the staged row. The target-only ``_record_content_sha``
  stays the deduplication rule, independent of the surface check. An
  interrupted final compaction still blocks
  ``BLOCKED/EXPORT_ROW_UNSOURCED`` (exit 3) until the replacement is
  published, and a deduplicated export still passes.
- **F2b Revision rebinds a mismatched quarantine queue**: the --revise
  drain now verifies the PRE-drain queue against its own sidecar BEFORE
  rewriting it, and only a verified binding is refreshed to describe the
  remainders. A mismatched queue keeps the prior sidecar unchanged, so
  replacement bytes can never re-acquire the prior attempt's pin
  evidence: the row stays withheld (``quarantine_binding_stale``) across
  repeated revision passes and the export keeps only the existing
  qualified rows. A verified pinned queue still drains and rebinds
  normally.

Every acceptance case of the audit runs through the CLI boundary
(``gh.run(["--config", ..., "--export-check"])`` for the verdicts,
``--recover`` / ``--revise`` for the lifecycle steps) and asserts the
exit code plus the report/queue/sidecar evidence. Mirrors the suite's
doubles conventions (mirrored-not-imported); no network access.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

QA_QMAP = {
    "accept": True, "reason": "qa pair", "header_col": "question",
    "target_col": "answer", "test_col": None, "is_raw_code_file": False,
}
QA_MAP = {
    "accept": True, "reason": "code column", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": False,
}
FRESH_CODE = 'def add(a, b):\n    """Add two numbers."""\n    return a + b'
STALE_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return np.bool(x)"
REVISED_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return bool(x)"
STALE_NPINT = "import numpy as np\n\n\ndef g(x):\n    return np.int(x)"
REVISED_NPINT = "import numpy as np\n\n\ndef g(x):\n    return int(x)"
NONDEP_CODE = "def other():\n    return 1"


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = "mit"
    card_data: Any = None


class _API:
    def __init__(self, items: List[_DS]) -> None:
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


# ------------------------------------------------------------- helpers


def _yaml(root: Path, out_root: Path, db_path: Path, cat: str,
          modality: str) -> Path:
    p = root / f"cfg_{out_root.name}.yaml"
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        f"categories:\n  {cat}:\n    search_query: \"{cat} code\"\n"
        f'    modality: "{modality}"\n', encoding="utf-8")
    return p


def _hcfg(out_root: Path) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.1,
        "output_dir": str(out_root),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


def _gate(out_root: Path) -> Tuple[int, Dict[str, Any]]:
    rc = gh.run(["--config", str(out_root.parent / f"cfg_{out_root.name}.yaml"),
                 "--export-check"])
    report = json.loads(
        (out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    return rc, report


def _entry(report: Dict[str, Any], cat: str, ds_id: str) -> Dict[str, Any]:
    entries = [e for e in report["categories"][cat]["contributors"]
               if e["dataset_id"] == ds_id]
    assert len(entries) == 1
    return entries[0]


def _view_rows(cat_dir: Path) -> List[Tuple[str, int, Dict[str, Any]]]:
    rows: List[Tuple[str, int, Dict[str, Any]]] = []
    for name in ("train.jsonl", "eval.jsonl"):
        path = cat_dir / name
        if path.exists():
            for line_no, line in enumerate(
                    path.read_text(encoding="utf-8").splitlines(), start=1):
                if line.strip():
                    rows.append((name, line_no, json.loads(line)))
    return rows


def _view_codes(cat_dir: Path) -> List[str]:
    return [rec["full_code"] for _name, _line, rec in _view_rows(cat_dir)]


def _quarantine_records(out_dir: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for path in sorted((out_dir / "staging" / "quarantine").glob("*.jsonl")):
        records += [json.loads(line) for line in
                    path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return records


def _record(ds_id: str, sha: str, tag: str) -> Dict[str, Any]:
    return {
        "full_code": f"def fn_{tag}():\n    return {tag!r}\n",
        "source_dataset": ds_id, "sha": sha, "header": f"# {tag}",
    }


def _stage_contributor(cat_dir: Path, db: HarvesterStateDB, ds_id: str,
                       sha: str, staged: List[Dict[str, Any]],
                       view_train: List[Dict[str, Any]],
                       view_eval: List[Dict[str, Any]]) -> None:
    """Hand-craft a fully consistent contributor: corpus staging +
    sidecar (count/hash bound to the staged bytes, pinned) + materialized
    views + state row. The shapes a completed pinned harvest produces."""
    (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
    staging_path = gh._corpus_staging_path(cat_dir, ds_id, sha)
    gh._atomic_write_jsonl(staging_path, staged)
    (cat_dir / "train.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in view_train), encoding="utf-8")
    (cat_dir / "eval.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in view_eval), encoding="utf-8")
    gh._atomic_write_json(
        gh._provenance_path(cat_dir, ds_id, sha),
        {
            "schema": gh.PROVENANCE_SCHEMA_VERSION,
            "dataset_id": ds_id, "revision": sha, "split": "train",
            "split_role": "train", "config": None,
            "source_row_locator": gh._SOURCE_ROW_LOCATOR,
            "rows_scanned": len(staged), "records_staged": len(staged),
            "quarantined_staged": 0, "scan_truncated": False,
            "transform_version": gh.HARVESTER_VERSION,
            "revision_pinned_preview": True, "revision_pinned_bulk": True,
            "staging_sha256": gh._file_sha256(staging_path),
            "written_at": "2026-12-02T00:00:00+00:00",
        },
    )
    db.record_result(ds_id, cat_dir.name, "downloads", sha, "2026-01-01",
                     "HARVESTED", records_saved=len(view_train) + len(view_eval),
                     schema_map={"split": "train"}, license="mit")


def _quarantine_row(ds_id: str, sha: str, code: str) -> Dict[str, Any]:
    return {"full_code": code, "source_dataset": ds_id, "sha": sha,
            "header": "", "unit_tests": [], "audit_failures": ["deprecated"]}


def _craft_quarantine_queue(cat_dir: Path, ds_id: str, sha: str,
                            rows: List[Dict[str, Any]], *, pinned: bool = True,
                            split: str = "train") -> Path:
    """Write queued records plus their quarantine sidecar by hand (the
    shapes a harvest would produce)."""
    path = gh._quarantine_staging_path(cat_dir, ds_id, sha)
    gh._atomic_write_jsonl(path, rows)
    gh._atomic_write_json(
        gh._quarantine_provenance_path(cat_dir, ds_id, sha),
        {
            "schema": gh.PROVENANCE_SCHEMA_VERSION,
            "staging_class": gh.QUARANTINE_STAGING_CLASS,
            "dataset_id": ds_id, "revision": sha, "split": split,
            "split_role": gh._source_split_role(split), "config": None,
            "source_row_locator": gh._SOURCE_ROW_LOCATOR,
            "records_staged": len(rows), "transform_version": gh.HARVESTER_VERSION,
            "revision_pinned_preview": pinned, "revision_pinned_bulk": pinned,
            "staging_sha256": gh._file_sha256(path),
            "written_at": "2026-12-02T00:00:00+00:00",
        },
    )
    return path


def _pinned_clean_harvest(db: HarvesterStateDB, out_root: Path,
                          ds_id: str = "org/q") -> None:
    def loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"prompt": "add", "content": FRESH_CODE}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS(ds_id, "sha1", "2026-01-01")]),
                     db, dataset_loader=loader)


def _manifest(out_root: Path) -> Dict[str, Any]:
    return json.loads(
        (out_root / "harvest_manifest.json").read_text(encoding="utf-8"))


# ================================== F2a: full-record export-surface membership


def test_f2a_same_answer_different_question_blocks_then_approves_replacement(
    tmp_path, monkeypatch
):
    """The audit's exact sequence: an unpinned QA harvest wrote the
    question 'Old question from unpinned stream?' with answer '42'. After
    scoped recovery, a pinned same-SHA retry staged 'Replacement question
    from pinned revision?' with the SAME answer '42', and an injected
    OSError at final compaction left the old question in the materialized
    view. Both pin flags are true and the staging checksum matches the
    replacement — yet the gate must BLOCK (exit 3, EXPORT_ROW_UNSOURCED),
    because the exported row's complete record (question included) is not
    the staged record. A normal rerun publishes the replacement and the
    gate approves (exit 0)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_QMAP))
    out_root = tmp_path / "out-f2a-sameans"
    db_path = tmp_path / "state-f2a-sameans.db"
    db = HarvesterStateDB(str(db_path))
    cfgp = _yaml(tmp_path, out_root, db_path, "physics", "text")
    cat_dir = out_root / "physics"

    def compat_loader(ds_id, split="train", streaming=True):
        return iter([{"question": "Old question from unpinned stream?",
                      "answer": "42"}])

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     _hcfg(out_root), _API([_DS("org/s", "sha1", "2026-01-01")]),
                     db, dataset_loader=compat_loader)
    rc, report = _gate(out_root)
    assert rc == 3
    assert _entry(report, "physics", "org/s")["reason"] == "REVISION_UNPINNED"

    assert gh.run(["--config", str(cfgp), "--recover", "org/s",
                   "--category", "physics"]) == 0
    real_compact = gh._compact_category
    calls = {"n": 0}

    def flaky_compact(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("injected: crash at final compaction")
        return real_compact(*args, **kwargs)

    monkeypatch.setattr(gh, "_compact_category", flaky_compact)

    def pinned_loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"question": "Replacement question from pinned revision?",
                      "answer": "42"}])

    with pytest.raises(OSError, match="injected"):
        harvest_category("physics", {"search_query": "q", "modality": "text"},
                         _hcfg(out_root), _API([_DS("org/s", "sha1", "2026-01-01")]),
                         db, dataset_loader=pinned_loader)
    monkeypatch.setattr(gh, "_compact_category", real_compact)

    # the VIEW still carries the old question; staging+sidecar describe
    # the pinned replacement (same answer, different question)
    rows = _view_rows(cat_dir)
    assert len(rows) == 1
    view_name, line_no, stale = rows[0]
    assert stale["full_code"] == "42"
    assert stale["header"] == "Old question from unpinned stream?"
    staged = gh._read_jsonl(gh._corpus_staging_path(cat_dir, "org/s", "sha1"))
    assert len(staged) == 1
    assert staged[0]["full_code"] == "42"
    assert staged[0]["header"] == "Replacement question from pinned revision?"
    sidecar = json.loads(gh._provenance_path(cat_dir, "org/s", "sha1")
                         .read_text(encoding="utf-8"))
    assert sidecar["revision_pinned_bulk"] is True
    assert sidecar["staging_sha256"] == gh._file_sha256(
        gh._corpus_staging_path(cat_dir, "org/s", "sha1"))

    # the evidence is impeccable but the exported SURFACE is stale:
    # blocked, and the offending view+line are named in the report
    rc, report = _gate(out_root)
    assert rc == 3
    entry = _entry(report, "physics", "org/s")
    assert entry["verdict"] == "BLOCKED"
    assert entry["reason"] == "EXPORT_ROW_UNSOURCED"
    assert entry["unsourced_rows"] == [{"view": view_name, "line": line_no}]
    # identical answers -> identical content sha, different surface sha
    assert gh._record_content_sha(stale) == gh._record_content_sha(staged[0])
    assert gh._record_surface_sha(stale) != gh._record_surface_sha(staged[0])

    # a completed compaction republishes the replacement -> approved
    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     _hcfg(out_root), _API([_DS("org/s", "sha1", "2026-01-01")]),
                     db, dataset_loader=pinned_loader)
    rows = _view_rows(cat_dir)
    assert len(rows) == 1
    assert rows[0][2]["header"] == "Replacement question from pinned revision?"
    assert rows[0][2]["full_code"] == "42"
    rc, report = _gate(out_root)
    assert rc == 0
    assert _entry(report, "physics", "org/s")["reason"] == "POLICY_RESOLVED"
    db.close()


def test_f2a_changed_unit_tests_unchanged_code_blocks(tmp_path):
    """A view row whose unit_tests payload differs from the staged row
    while full_code is unchanged must fail the surface membership (the
    old full_code-only check passed it). Fixing the view row back to the
    staged record approves the export."""
    out_root = tmp_path / "out-f2a-tests"
    db_path = tmp_path / "state-f2a-tests.db"
    db = HarvesterStateDB(str(db_path))
    cat_dir = out_root / "python"
    (cat_dir / "staging").mkdir(parents=True)
    _yaml(tmp_path, out_root, db_path, "python", "code")

    rec = _record("org/u", "sha1", "u")
    rec["unit_tests"] = ["assert fn_u() == 'u'"]
    tampered = dict(rec)
    tampered["unit_tests"] = ["assert fn_u() == 'tampered'"]
    _stage_contributor(cat_dir, db, "org/u", "sha1", [rec],
                       view_train=[tampered], view_eval=[])
    try:
        rc, report = _gate(out_root)
        assert rc == 3
        entry = _entry(report, "python", "org/u")
        assert entry["verdict"] == "BLOCKED"
        assert entry["reason"] == "EXPORT_ROW_UNSOURCED"
        assert entry["unsourced_rows"] == [{"view": "train.jsonl", "line": 1}]
        # unchanged code -> identical content sha, different surface sha
        assert gh._record_content_sha(rec) == gh._record_content_sha(tampered)
        assert gh._record_surface_sha(rec) != gh._record_surface_sha(tampered)

        # publish the staged record verbatim -> approved
        (cat_dir / "train.jsonl").write_text(
            json.dumps(rec) + "\n", encoding="utf-8")
        rc, report = _gate(out_root)
        assert rc == 0
        assert _entry(report, "python", "org/u")["reason"] == "POLICY_RESOLVED"
    finally:
        db.close()


def test_f2a_deduplicated_export_control(tmp_path):
    """A deduplicated export stays valid under full-record membership:
    staging may legitimately hold MORE records than the views
    materialize (global first-seen dedup), so the surface check is
    membership, never equality."""
    out_root = tmp_path / "out-f2a-dedup"
    db_path = tmp_path / "state-f2a-dedup.db"
    db = HarvesterStateDB(str(db_path))
    cat_dir = out_root / "python"
    (cat_dir / "staging").mkdir(parents=True)
    _yaml(tmp_path, out_root, db_path, "python", "code")

    kept = _record("org/x", "sha1", "kept")
    omitted = _record("org/x", "sha1", "omitted")  # duplicate-owned elsewhere
    _stage_contributor(cat_dir, db, "org/x", "sha1", [kept, omitted],
                       view_train=[kept], view_eval=[])
    try:
        rc, report = _gate(out_root)
        assert rc == 0
        assert _entry(report, "python", "org/x")["reason"] == "POLICY_RESOLVED"
    finally:
        db.close()


# ============================ F2b: verify-before-refresh on the quarantine drain


def _pinned_clean_plus_quarantine_harvest(db: HarvesterStateDB, out_root: Path,
                                          ds_id: str) -> Path:
    """A pinned harvest writing one clean corpus row and one
    deprecated-method quarantine row; returns the quarantine queue path."""
    def loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"prompt": "add", "content": FRESH_CODE},
                     {"prompt": "flag", "content": STALE_NPBOOL}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS(ds_id, "sha1", "2026-01-01")]),
                     db, dataset_loader=loader)
    return gh._quarantine_staging_path(out_root / "python", ds_id, "sha1")


def test_f2b_mismatched_queue_not_rebound_across_two_revise_passes(
    tmp_path, monkeypatch
):
    """The audit's exact sequence: a pinned harvest wrote one clean corpus
    row and one deprecated quarantine row. A same-SHA retry used an
    unpinned loader to REPLACE the queue, and an injected failure after
    the queue write and before its sidecar write preserved the old pinned
    sidecar. Two --revise passes must BOTH keep the unpinned row withheld
    (quarantine_binding_stale), must NOT let the queue acquire the prior
    pinned checksum (the sidecar bytes stay unchanged), and the export
    must keep only the existing qualified row."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b-rebind"
    db_path = tmp_path / "state-f2b-rebind.db"
    db = HarvesterStateDB(str(db_path))
    cfgp = _yaml(tmp_path, out_root, db_path, "python", "code")
    cat_dir = out_root / "python"

    quar_path = _pinned_clean_plus_quarantine_harvest(db, out_root, "org/m")
    sidecar_path = gh._quarantine_provenance_path(cat_dir, "org/m", "sha1")
    sidecar_before = sidecar_path.read_text(encoding="utf-8")
    pinned_sha = json.loads(sidecar_before)["staging_sha256"]
    assert gh._quarantine_binding_holds(cat_dir, "org/m", "sha1")
    rc, report = _gate(out_root)
    assert rc == 0 and _entry(report, "python", "org/m")["rows"] == 1

    # the unpinned same-SHA retry replaced the queue; its sidecar write
    # failed, so the old pinned sidecar survives against new bytes
    gh._atomic_write_jsonl(quar_path, [_quarantine_row("org/m", "sha1", STALE_NPINT)])
    assert not gh._quarantine_binding_holds(cat_dir, "org/m", "sha1")
    assert gh._file_sha256(quar_path) != pinned_sha

    for pass_no in (1, 2):
        assert gh.run(["--config", str(cfgp), "--revise",
                       "--category", "python"]) == 0
        manifest = _manifest(out_root)
        assert manifest["categories"][0]["withheld_unqualified"] == 1
        assert manifest["categories"][0]["revised_records"] == 0

        # the unpinned row stays queued with the stale-binding diagnostic
        queued = _quarantine_records(out_root / "python")
        assert len(queued) == 1
        assert queued[0]["full_code"] == STALE_NPINT
        assert queued[0]["revision_withheld"]["reason"] == "quarantine_binding_stale"

        # the queue did NOT acquire the prior pinned evidence: the sidecar
        # is byte-identical to before the drain, still pointing at the old
        # pinned checksum, which no longer matches the queue bytes
        assert sidecar_path.read_text(encoding="utf-8") == sidecar_before
        sidecar = json.loads(sidecar_before)
        assert sidecar["staging_sha256"] == pinned_sha
        assert gh._file_sha256(quar_path) != pinned_sha
        assert sidecar["revision_pinned_bulk"] is True  # preserved, but unbound

        # nothing entered the corpus; the export keeps the qualified row only
        staged = [r["full_code"] for r in
                  gh._read_jsonl(gh._corpus_staging_path(cat_dir, "org/m", "sha1"))]
        assert staged == [FRESH_CODE]
        rc, report = _gate(out_root)
        assert rc == 0
        entry = _entry(report, "python", "org/m")
        assert entry["verdict"] == "ALLOWED" and entry["rows"] == 1
        codes = _view_codes(cat_dir)
        assert FRESH_CODE in codes
        assert REVISED_NPINT not in codes and REVISED_NPBOOL not in codes
    db.close()


def test_f2b_verified_pinned_queue_remainder_still_rebinds(
    tmp_path, monkeypatch
):
    """Positive control for normal draining: when the PRE-drain queue
    matches its pinned sidecar, the drain DOES refresh the sidecar to
    describe the remainders (count/hash rebound, pin evidence preserved),
    so a later pass can still process a verified queue — the verify-first
    gate must not strand legitimately pinned remainders."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b-verified"
    db_path = tmp_path / "state-f2b-verified.db"
    db = HarvesterStateDB(str(db_path))
    cfgp = _yaml(tmp_path, out_root, db_path, "python", "code")
    cat_dir = out_root / "python"

    _pinned_clean_harvest(db, out_root)
    quar_path = _craft_quarantine_queue(
        cat_dir, "org/q", "sha1",
        [_quarantine_row("org/q", "sha1", STALE_NPBOOL),
         _quarantine_row("org/q", "sha1", NONDEP_CODE)],
    )
    sidecar_path = gh._quarantine_provenance_path(cat_dir, "org/q", "sha1")
    assert gh._quarantine_binding_holds(cat_dir, "org/q", "sha1")

    # pass 1: the deprecated row revises into the corpus; the
    # non-deprecated row stays as a (revision_attempted) remainder
    assert gh.run(["--config", str(cfgp), "--revise", "--category", "python"]) == 0
    manifest = _manifest(out_root)
    assert manifest["categories"][0]["revised_records"] == 1
    assert manifest["categories"][0]["withheld_unqualified"] == 0
    assert manifest["categories"][0]["revision_failed"] == 1

    queued = _quarantine_records(out_root / "python")
    assert len(queued) == 1
    assert queued[0]["full_code"] == NONDEP_CODE
    assert "revision_attempted" in queued[0]

    # the verified queue WAS rebound to the remainders
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar["records_staged"] == 1
    assert sidecar["staging_sha256"] == gh._file_sha256(quar_path)
    assert sidecar["revision_pinned_bulk"] is True
    assert gh._quarantine_binding_holds(cat_dir, "org/q", "sha1")

    rc, report = _gate(out_root)
    assert rc == 0
    entry = _entry(report, "python", "org/q")
    assert entry["verdict"] == "ALLOWED" and entry["rows"] == 2
    codes = _view_codes(cat_dir)
    assert FRESH_CODE in codes and REVISED_NPBOOL in codes

    # pass 2: the verified remainder is still processed (no rules ->
    # stays a remainder), and the sidecar stays truthful
    assert gh.run(["--config", str(cfgp), "--revise", "--category", "python"]) == 0
    manifest = _manifest(out_root)
    assert manifest["categories"][0]["revised_records"] == 0
    assert manifest["categories"][0]["withheld_unqualified"] == 0
    assert manifest["categories"][0]["revision_failed"] == 1
    assert len(_quarantine_records(out_root / "python")) == 1
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar["staging_sha256"] == gh._file_sha256(quar_path)
    rc, report = _gate(out_root)
    assert rc == 0 and _entry(report, "python", "org/q")["rows"] == 2
    db.close()
