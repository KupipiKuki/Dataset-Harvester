"""Regression tests for the P0/P1 iteration-4 remediations — the coder
return for audit qa_qc/reports/P0P1-2026-12-02_iter3_audit.md (REJECT,
F2a + F2b):

- **F2a Stale materialized views pass under a new staging binding**: the
  gate now verifies the EXPORT SURFACE itself — every materialized
  train/eval record's content must be a member of the sidecar-bound
  staging for its contributor. An interrupted final compaction (the DB,
  staging and sidecar all advanced, the views stale) therefore blocks
  ``BLOCKED/EXPORT_ROW_UNSOURCED`` (exit 3, offending view+line in the
  report) until a completed compaction republishes the replacement; a
  deduplicated export (staging holding rows the views omit) still passes.
- **F2b Revision gives unpinned quarantine rows an existing pinned
  binding**: quarantine staging now carries its OWN acquisition evidence
  (a quarantine provenance sidecar: pins, stream shape, content binding),
  ``--revise`` merges a queued record only when that evidence proves the
  record's own source input was pinned and its stream identity matches
  the corpus contribution's, and the corpus binding is validated BEFORE
  it is refreshed (a stale/interrupted staging update is never certified
  fresh). Withheld records keep their queue slot with a bounded
  ``revision_withheld`` marker and count in ``withheld_unqualified``.

Every acceptance case of the audit runs through the CLI boundary
(``gh.run(["--config", ..., "--export-check"])`` for the verdicts,
``--recover`` / ``--revise`` for the lifecycle steps) and asserts the
exit code plus the report/queue evidence. Mirrors the suite's doubles
conventions (mirrored-not-imported); no network access.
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

QA_MAP = {
    "accept": True, "reason": "code column", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": False,
}
FRESH_CODE = 'def add(a, b):\n    """Add two numbers."""\n    return a + b'
STALE_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return np.bool(x)"
REVISED_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return bool(x)"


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


def _view_codes(cat_dir: Path) -> List[str]:
    codes: List[str] = []
    for name in ("train.jsonl", "eval.jsonl"):
        path = cat_dir / name
        if path.exists():
            codes += [json.loads(line)["full_code"]
                      for line in path.read_text(encoding="utf-8").splitlines()
                      if line.strip()]
    return codes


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


# ================================================== F2a: export-surface binding


def test_f2a_interrupted_final_compaction_blocks_stale_view_then_approves_replacement(
    tmp_path, monkeypatch
):
    """The audit's exact sequence: an unpinned first harvest, scoped
    recovery, a pinned same-SHA retry emitting a DIFFERENT row with the
    final compaction interrupted. The DB, staging and sidecar all advance
    (equal row counts) while the view keeps the old unpinned row — the
    gate must BLOCK the stale publication, and a completed compaction must
    then approve only the replacement."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2a"
    db_path = tmp_path / "state-f2a.db"
    db = HarvesterStateDB(str(db_path))
    cfgp = _yaml(tmp_path, out_root, db_path, "physics", "text")
    cat_dir = out_root / "physics"

    def compat_loader(ds_id, split="train", streaming=True):
        return iter([{"content": "old unpinned row"}])

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     _hcfg(out_root), _API([_DS("org/s", "sha1", "2026-01-01")]),
                     db, dataset_loader=compat_loader)
    rc, report = _gate(out_root)
    assert rc == 3
    assert _entry(report, "physics", "org/s")["reason"] == "REVISION_UNPINNED"

    # scoped recovery, then the pinned retry with a DIFFERENT row; the
    # FINAL compaction is interrupted (the startup one succeeded)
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
        return iter([{"content": "pinned replacement"}])

    with pytest.raises(OSError, match="injected"):
        harvest_category("physics", {"search_query": "q", "modality": "text"},
                         _hcfg(out_root), _API([_DS("org/s", "sha1", "2026-01-01")]),
                         db, dataset_loader=pinned_loader)
    monkeypatch.setattr(gh, "_compact_category", real_compact)

    # the evidence is impeccable but the VIEW is stale: blocked, and the
    # offending view+line are named in the report
    assert _view_codes(cat_dir) == ["old unpinned row"]
    sidecar = json.loads(gh._provenance_path(cat_dir, "org/s", "sha1")
                         .read_text(encoding="utf-8"))
    assert sidecar["revision_pinned_bulk"] is True
    assert sidecar["staging_sha256"] == gh._file_sha256(
        gh._corpus_staging_path(cat_dir, "org/s", "sha1"))
    rc, report = _gate(out_root)
    assert rc == gh.RUN_EXIT_EXPORT_BLOCKED == 3
    entry = _entry(report, "physics", "org/s")
    assert entry["verdict"] == "BLOCKED"
    assert entry["reason"] == "EXPORT_ROW_UNSOURCED"
    assert entry["unsourced_rows"] == [{"view": "train.jsonl", "line": 1}]

    # a completed compaction republishes the replacement -> approved
    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     _hcfg(out_root), _API([_DS("org/s", "sha1", "2026-01-01")]),
                     db, dataset_loader=pinned_loader)
    assert _view_codes(cat_dir) == ["pinned replacement"]
    rc, report = _gate(out_root)
    assert rc == 0
    assert _entry(report, "physics", "org/s")["reason"] == "POLICY_RESOLVED"
    db.close()


def test_f2a_deduplicated_export_control(tmp_path):
    """A deduplicated export stays valid: staging may legitimately hold
    MORE records than the views materialize (global first-seen dedup), so
    the surface check is membership, never equality."""
    out_root = tmp_path / "out-dedup"
    db_path = tmp_path / "state-dedup.db"
    db = HarvesterStateDB(str(db_path))
    cat_dir = out_root / "python"
    (cat_dir / "staging").mkdir(parents=True)
    _yaml(tmp_path, out_root, db_path, "python", "code")

    kept = _record("org/x", "sha1", "kept")
    omitted = _record("org/x", "sha1", "omitted")  # duplicate-owned elsewhere
    (cat_dir / "train.jsonl").write_text(json.dumps(kept) + "\n", encoding="utf-8")
    (cat_dir / "eval.jsonl").write_text("", encoding="utf-8")
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(cat_dir, "org/x", "sha1"), [kept, omitted])
    payload = {
        "schema": gh.PROVENANCE_SCHEMA_VERSION,
        "dataset_id": "org/x", "revision": "sha1", "split": "train",
        "split_role": "train", "config": None,
        "source_row_locator": gh._SOURCE_ROW_LOCATOR,
        "rows_scanned": 2, "records_staged": 2, "quarantined_staged": 0,
        "scan_truncated": False, "transform_version": gh.HARVESTER_VERSION,
        "revision_pinned_preview": True, "revision_pinned_bulk": True,
        "staging_sha256": gh._file_sha256(
            gh._corpus_staging_path(cat_dir, "org/x", "sha1")),
        "written_at": "2026-12-02T00:00:00+00:00",
    }
    gh._atomic_write_json(gh._provenance_path(cat_dir, "org/x", "sha1"), payload)
    db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01",
                     "HARVESTED", records_saved=1,
                     schema_map={"split": "train"}, license="mit")
    try:
        rc, report = _gate(out_root)
        assert rc == 0
        assert _entry(report, "python", "org/x")["reason"] == "POLICY_RESOLVED"
    finally:
        db.close()


# ============================== F2b: quarantine acquisition evidence


def _pinned_clean_harvest(db: HarvesterStateDB, out_root: Path) -> None:
    def loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"prompt": "add", "content": FRESH_CODE}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS("org/q", "sha1", "2026-01-01")]),
                     db, dataset_loader=loader)


def test_f2b_unpinned_quarantine_row_withheld_prior_row_exported(
    tmp_path, monkeypatch
):
    """The audit's exact sequence: pinned clean harvest (export 0) ->
    recovery -> UNPINNED same-SHA retry quarantining one record ->
    --revise. The revised row must NOT inherit the pinned binding: it is
    withheld (queue slot kept, bounded marker), the prior qualified row
    stays exported, and the revised row stays out of the views."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b"
    db_path = tmp_path / "state-f2b.db"
    db = HarvesterStateDB(str(db_path))
    cfgp = _yaml(tmp_path, out_root, db_path, "python", "code")
    cat_dir = out_root / "python"

    _pinned_clean_harvest(db, out_root)
    rc, report = _gate(out_root)
    assert rc == 0
    assert _entry(report, "python", "org/q")["reason"] == "POLICY_RESOLVED"

    assert gh.run(["--config", str(cfgp), "--recover", "org/q",
                   "--category", "python"]) == 0

    def compat_stale(ds_id, split="train", streaming=True):
        return iter([{"prompt": "flag", "content": STALE_NPBOOL}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS("org/q", "sha1", "2026-01-01")]),
                     db, dataset_loader=compat_stale)

    # the unpinned attempt's quarantine evidence is recorded truthfully
    quar_sidecar = json.loads(
        gh._quarantine_provenance_path(cat_dir, "org/q", "sha1")
        .read_text(encoding="utf-8"))
    assert quar_sidecar["staging_class"] == gh.QUARANTINE_STAGING_CLASS
    assert quar_sidecar["revision_pinned_preview"] is False
    assert quar_sidecar["revision_pinned_bulk"] is False
    assert quar_sidecar["records_staged"] == 1

    summary = gh.run(["--config", str(cfgp), "--revise", "--category", "python"])
    assert summary == 0
    manifest = json.loads(
        (out_root / "harvest_manifest.json").read_text(encoding="utf-8"))
    assert manifest["categories"][0]["withheld_unqualified"] == 1
    assert manifest["categories"][0]["revised_records"] == 0

    # withheld: still queued, marker names the reason, nothing staged
    queued = _quarantine_records(out_root / "python")
    assert len(queued) == 1
    assert queued[0]["revision_withheld"]["reason"] == "acquisition_unpinned"
    staged = [r["full_code"] for r in
              gh._read_jsonl(gh._corpus_staging_path(cat_dir, "org/q", "sha1"))]
    assert staged == [FRESH_CODE]

    # the gate exports the prior qualified row only
    rc, report = _gate(out_root)
    assert rc == 0
    entry = _entry(report, "python", "org/q")
    assert entry["verdict"] == "ALLOWED" and entry["rows"] == 1
    codes = _view_codes(cat_dir)
    assert FRESH_CODE in codes and REVISED_NPBOOL not in codes
    db.close()


def test_f2b_pinned_quarantine_row_revised_and_exported(tmp_path, monkeypatch):
    """Positive control: a quarantine row whose OWN acquisition was pinned
    (same pinned attempt as the clean row, same stream) is revised and
    enters the exportable corpus; the refreshed binding describes the
    merged bytes and the gate approves both rows."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b-pos"
    db_path = tmp_path / "state-f2b-pos.db"
    db = HarvesterStateDB(str(db_path))
    cfgp = _yaml(tmp_path, out_root, db_path, "python", "code")
    cat_dir = out_root / "python"

    def loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"prompt": "add", "content": FRESH_CODE},
                     {"prompt": "flag", "content": STALE_NPBOOL}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS("org/pp", "sha1", "2026-01-01")]),
                     db, dataset_loader=loader)
    quar_sidecar = json.loads(
        gh._quarantine_provenance_path(cat_dir, "org/pp", "sha1")
        .read_text(encoding="utf-8"))
    assert quar_sidecar["revision_pinned_bulk"] is True
    rc, report = _gate(out_root)
    assert rc == 0 and _entry(report, "python", "org/pp")["rows"] == 1

    assert gh.run(["--config", str(cfgp), "--revise", "--category", "python"]) == 0
    manifest = json.loads(
        (out_root / "harvest_manifest.json").read_text(encoding="utf-8"))
    assert manifest["categories"][0]["revised_records"] == 1
    assert manifest["categories"][0]["withheld_unqualified"] == 0

    sidecar = json.loads(gh._provenance_path(cat_dir, "org/pp", "sha1")
                         .read_text(encoding="utf-8"))
    assert sidecar["records_staged"] == 2
    assert sidecar["staging_sha256"] == gh._file_sha256(
        gh._corpus_staging_path(cat_dir, "org/pp", "sha1"))
    assert sidecar["revision_pinned_bulk"] is True  # preserved acquisition
    rc, report = _gate(out_root)
    assert rc == 0
    entry = _entry(report, "python", "org/pp")
    assert entry["verdict"] == "ALLOWED" and entry["rows"] == 2
    codes = _view_codes(cat_dir)
    assert FRESH_CODE in codes and REVISED_NPBOOL in codes
    assert _quarantine_records(out_root / "python") == []  # queue drained
    db.close()


def _craft_quarantine_payload(
    cat_dir: Path, ds_id: str, sha: str, *, split: str, pinned: bool = True,
    code: str = STALE_NPBOOL,
) -> None:
    """Write a queued record plus its quarantine sidecar by hand (the
    shapes a harvest would produce), for evidence-mismatch cases."""
    rec = {"full_code": code, "source_dataset": ds_id, "sha": sha,
           "header": "", "unit_tests": [], "audit_failures": ["deprecated"]}
    path = gh._quarantine_staging_path(cat_dir, ds_id, sha)
    gh._atomic_write_jsonl(path, [rec])
    gh._atomic_write_json(
        gh._quarantine_provenance_path(cat_dir, ds_id, sha),
        {
            "schema": gh.PROVENANCE_SCHEMA_VERSION,
            "staging_class": gh.QUARANTINE_STAGING_CLASS,
            "dataset_id": ds_id, "revision": sha, "split": split,
            "split_role": gh._source_split_role(split), "config": None,
            "source_row_locator": gh._SOURCE_ROW_LOCATOR,
            "records_staged": 1, "transform_version": gh.HARVESTER_VERSION,
            "revision_pinned_preview": pinned, "revision_pinned_bulk": pinned,
            "staging_sha256": gh._file_sha256(path),
            "written_at": "2026-12-02T00:00:00+00:00",
        },
    )


def test_f2b_stream_identity_mismatch_withheld(tmp_path, monkeypatch):
    """Pinned quarantine evidence is not enough: a record from a
    DIFFERENT stream than the corpus contribution cannot enter its
    export (stream identity mismatch -> withheld)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b-stream"
    db = HarvesterStateDB(str(tmp_path / "state-f2b-stream.db"))
    cfgp = _yaml(tmp_path, out_root, tmp_path / "state-f2b-stream.db",
                 "python", "code")
    cat_dir = out_root / "python"
    _pinned_clean_harvest(db, out_root)
    _craft_quarantine_payload(cat_dir, "org/q", "sha1", split="filedata")
    assert gh.run(["--config", str(cfgp), "--revise", "--category", "python"]) == 0
    queued = _quarantine_records(out_root / "python")
    assert len(queued) == 1
    assert queued[0]["revision_withheld"]["reason"] == "stream_identity_mismatch"
    staged = [r["full_code"] for r in
              gh._read_jsonl(gh._corpus_staging_path(cat_dir, "org/q", "sha1"))]
    assert staged == [FRESH_CODE]
    rc, report = _gate(out_root)
    assert rc == 0 and _entry(report, "python", "org/q")["rows"] == 1
    db.close()


def test_f2b_revise_cannot_certify_stale_binding(tmp_path, monkeypatch):
    """A prior staging/sidecar mismatch must not become exportable by
    running --revise: the corpus binding is validated BEFORE it is
    refreshed, the queued row is withheld as corpus_binding_stale, and
    the gate keeps blocking the mismatched pair."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b-stale"
    db = HarvesterStateDB(str(tmp_path / "state-f2b-stale.db"))
    cfgp = _yaml(tmp_path, out_root, tmp_path / "state-f2b-stale.db",
                 "python", "code")
    cat_dir = out_root / "python"
    _pinned_clean_harvest(db, out_root)

    # interrupted staging update: the bytes no longer match the sidecar
    staging_path = gh._corpus_staging_path(cat_dir, "org/q", "sha1")
    gh._atomic_write_jsonl(staging_path, [_record("org/q", "sha1", "tampered")])
    rc, report = _gate(out_root)
    assert rc == 3
    assert _entry(report, "python", "org/q")["reason"] == "STAGING_EVIDENCE_MISMATCH"
    sidecar_before = gh._provenance_path(cat_dir, "org/q", "sha1").read_text(
        encoding="utf-8")

    # a pinned, stream-matching queued row exists: only the corpus-binding
    # guard stops the pass from certifying the stale bytes
    _craft_quarantine_payload(cat_dir, "org/q", "sha1", split="train")
    assert gh.run(["--config", str(cfgp), "--revise", "--category", "python"]) == 0
    queued = _quarantine_records(out_root / "python")
    assert len(queued) == 1
    assert queued[0]["revision_withheld"]["reason"] == "corpus_binding_stale"
    # the sidecar was NOT re-bound: the mismatch survives to the gate
    assert gh._provenance_path(cat_dir, "org/q", "sha1").read_text(
        encoding="utf-8") == sidecar_before
    assert [r["full_code"] for r in gh._read_jsonl(staging_path)] == [
        _record("org/q", "sha1", "tampered")["full_code"]]
    rc, report = _gate(out_root)
    assert rc == 3
    assert _entry(report, "python", "org/q")["reason"] == "STAGING_EVIDENCE_MISMATCH"
    db.close()


def test_f2b_quarantine_sidecar_rides_superseded_purge(tmp_path, monkeypatch):
    """The quarantine evidence is per (dataset, revision): a version bump
    purges the superseded quarantine sidecar with its staging."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(QA_MAP))
    out_root = tmp_path / "out-f2b-purge"
    db = HarvesterStateDB(str(tmp_path / "state-f2b-purge.db"))
    cat_dir = out_root / "python"

    def stale_loader(ds_id, split="train", streaming=True, revision=None):
        return iter([{"prompt": "flag", "content": STALE_NPBOOL}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS("org/pz", "sha1", "2026-01-01")]),
                     db, dataset_loader=stale_loader)
    old_sidecar = gh._quarantine_provenance_path(cat_dir, "org/pz", "sha1")
    assert old_sidecar.exists()

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root), _API([_DS("org/pz", "sha2", "2026-02-01")]),
                     db, dataset_loader=stale_loader)
    assert not old_sidecar.exists()
    assert gh._quarantine_provenance_path(cat_dir, "org/pz", "sha2").exists()
    db.close()
