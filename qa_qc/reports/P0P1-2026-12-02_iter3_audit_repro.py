"""Reproduction probe for audit qa_qc/reports/P0P1-2026-12-02_iter3_audit.md
(REJECT, F2a/F2b) against implementation 5615525.

Diagnostic only: drives the documented CLI/entry-point sequences with
synthetic data in a temporary workspace and prints what each step
observes, so the exact mechanism and the minimal remedy are unambiguous.

Run: python qa_qc/reports/P0P1-2026-12-02_iter3_audit_repro.py
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

QA_MAP = {
    "accept": True, "reason": "code column", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": False,
}
FRESH_CODE = 'def add(a, b):\n    """Add two numbers."""\n    return a + b'
STALE_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return np.bool(x)"
REVISED_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return bool(x)"


class _DS:
    def __init__(self, id: str, sha: str, lm: str, lic: str = "mit") -> None:
        self.id, self.sha, self.last_modified = id, sha, lm
        self.gated, self.license, self.card_data = False, lic, None


class _API:
    def __init__(self, items: List[_DS]) -> None:
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


def _yaml(root: Path, out_root: Path, db_path: Path, cat: str, modality: str) -> Path:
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


def _hcfg(out_root: Path, modality: str) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.1,
        "output_dir": str(out_root),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


def _view_rows(cat_dir: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for name in ("train.jsonl", "eval.jsonl"):
        p = cat_dir / name
        if p.exists():
            rows += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows


def _gate(out_root: Path) -> Tuple[int, Dict[str, Any]]:
    report_path = out_root / "export_gate_report.json"
    rc = gh.run(["--config", str(out_root.parent / f"cfg_{out_root.name}.yaml"),
                 "--export-check"])
    return rc, json.loads(report_path.read_text(encoding="utf-8"))


def _entries(report: Dict[str, Any], cat: str) -> List[Dict[str, Any]]:
    return report["categories"][cat]["contributors"]


# --------------------------------------------------------------------- F2a

def repro_f2a(root: Path) -> None:
    print("\n=== F2a: stale materialized views under a new staging binding ===")
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    out_root = root / "f2a-out"
    db_path = root / "f2a-state.db"
    db = HarvesterStateDB(str(db_path))
    cat_dir = out_root / "physics"
    cfgp = _yaml(root, out_root, db_path, "physics", "text")

    def compat_loader(ds_id, split="train", streaming=True):
        return iter([{"content": "old unpinned row"}])

    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     _hcfg(out_root, "text"), _API([_DS("org/s", "sha1", "2026-01-01")]),
                     db, dataset_loader=compat_loader)
    sc = gh._provenance_path(cat_dir, "org/s", "sha1")
    st = gh._corpus_staging_path(cat_dir, "org/s", "sha1")
    print("attempt1 sidecar pins:", json.loads(sc.read_text())["revision_pinned_bulk"])
    rc, rep = _gate(out_root)
    print(f"attempt1 gate: exit={rc} reason={_entries(rep, 'physics')[0]['reason']}")
    assert rc == 3

    assert gh.run(["--config", str(cfgp), "--recover", "org/s",
                   "--category", "physics"]) == 0

    # pinned retry with a DIFFERENT row; final compaction interrupted
    real_compact = gh._compact_category
    calls = {"n": 0}

    def flaky_compact(*a, **kw):
        calls["n"] += 1
        if calls["n"] == 2:  # startup compaction succeeded; final one fails
            raise OSError("injected: crash at final compaction")
        return real_compact(*a, **kw)

    gh._compact_category = flaky_compact
    try:
        try:
            harvest_category("physics", {"search_query": "q", "modality": "text"},
                             _hcfg(out_root, "text"),
                             _API([_DS("org/s", "sha1", "2026-01-01")]),
                             db, dataset_loader=lambda ds, split="train",
                             streaming=True, revision=None: iter(
                                 [{"content": "pinned replacement"}]))
            print("retry harvest: completed (unexpected)")
        except OSError as exc:
            print(f"retry harvest: FAILED as injected -> {exc}")
    finally:
        gh._compact_category = real_compact

    sc2 = json.loads(sc.read_text())
    staged = [json.loads(l) for l in st.read_text(encoding="utf-8").splitlines() if l.strip()]
    view = _view_rows(cat_dir)
    row = db.dataset_row("org/s", "physics")
    print("after interrupted retry:")
    print("  state:", row["status"], "sha", row["sha"])
    print("  staging contents:", [r["full_code"] for r in staged])
    print("  sidecar: pins", (sc2["revision_pinned_preview"], sc2["revision_pinned_bulk"]),
          "records_staged", sc2["records_staged"],
          "hash_matches_staging", sc2["staging_sha256"] == gh._file_sha256(st))
    print("  VIEW contents:", [r["full_code"] for r in view])
    rc, rep = _gate(out_root)
    ent = _entries(rep, "physics")[0]
    print(f"  gate: exit={rc} verdict={ent['verdict']}/{ent['reason']}"
          f" rows={ent['rows']} unsourced={ent.get('unsourced_rows')}")
    # iter3-audit F2a acceptance: the stale publication must BLOCK while it
    # remains visible.
    print("  -> F2a CLOSED (stale view blocked)" if rc == 3
          and ent["reason"] == "EXPORT_ROW_UNSOURCED" else "  -> F2a STILL OPEN")

    # heal: a normal rerun's startup compaction rebinds the views
    harvest_category("physics", {"search_query": "q", "modality": "text"},
                     _hcfg(out_root, "text"), _API([_DS("org/s", "sha1", "2026-01-01")]),
                     db, dataset_loader=lambda ds, split="train", streaming=True,
                     revision=None: iter([{"content": "pinned replacement"}]))
    rc, rep = _gate(out_root)
    print("after normal rerun (startup compaction):")
    print("  VIEW contents:", [r["full_code"] for r in _view_rows(cat_dir)])
    print(f"  gate: exit={rc} reason={_entries(rep, 'physics')[0]['reason']}")
    db.close()


# --------------------------------------------------------------------- F2b

def repro_f2b(root: Path) -> None:
    print("\n=== F2b: unpinned quarantine row inherits a pinned binding via --revise ===")
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    out_root = root / "f2b-out"
    db_path = root / "f2b-state.db"
    db = HarvesterStateDB(str(db_path))
    cat_dir = out_root / "python"
    cfgp = _yaml(root, out_root, db_path, "python", "code")

    def pinned_clean(ds_id, split="train", streaming=True, revision=None):
        return iter([{"prompt": "add", "content": FRESH_CODE}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root, "code"), _API([_DS("org/q", "sha1", "2026-01-01")]),
                     db, dataset_loader=pinned_clean)
    sc = gh._provenance_path(cat_dir, "org/q", "sha1")
    st = gh._corpus_staging_path(cat_dir, "org/q", "sha1")
    sc1 = json.loads(sc.read_text())
    print("clean pinned harvest: pins", (sc1["revision_pinned_preview"],
                                        sc1["revision_pinned_bulk"]),
          "records_staged", sc1["records_staged"])
    rc, rep = _gate(out_root)
    print(f"  gate: exit={rc} reason={_entries(rep, 'python')[0]['reason']}")
    assert rc == 0

    assert gh.run(["--config", str(cfgp), "--recover", "org/q",
                   "--category", "python"]) == 0

    # UNPINNED retry at the same sha: quarantines one stale record only
    def compat_stale(ds_id, split="train", streaming=True):
        return iter([{"prompt": "flag", "content": STALE_NPBOOL}])

    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root, "code"), _API([_DS("org/q", "sha1", "2026-01-01")]),
                     db, dataset_loader=compat_stale)
    quar = sorted((cat_dir / "staging" / "quarantine").glob("*.jsonl"))
    row = db.dataset_row("org/q", "python")
    print("unpinned retry: status", row["status"], "quarantined", row["quarantined"],
          "quarantine files", [p.name for p in quar])
    sc_after = json.loads(sc.read_text())
    print("  sidecar after retry: pins", (sc_after["revision_pinned_preview"],
                                          sc_after["revision_pinned_bulk"]),
          "records_staged", sc_after["records_staged"],
          "(retained evidence, unchanged" if sc_after == sc1 else "(CHANGED?", ")")

    # --revise merges the revised quarantine row into the pinned corpus
    rc_rev = gh.run(["--config", str(cfgp), "--revise", "--category", "python"])
    sc2 = json.loads(sc.read_text())
    staged = [json.loads(l) for l in st.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f" --revise: exit={rc_rev}")
    print("  corpus staging contents:", [r["full_code"] for r in staged])
    print("  sidecar after revise: pins", (sc2["revision_pinned_preview"],
                                           sc2["revision_pinned_bulk"]),
          "records_staged", sc2["records_staged"],
          "hash_matches_staging", sc2["staging_sha256"] == gh._file_sha256(st))
    view = _view_rows(cat_dir)
    print("  VIEW contents:", [r["full_code"] for r in view])
    rc, rep = _gate(out_root)
    ent = _entries(rep, "python")[0]
    quar_after = sorted((cat_dir / "staging" / "quarantine").glob("*.jsonl"))
    withheld_marker = None
    if quar_after:
        recs = [json.loads(l) for l in quar_after[0].read_text(encoding="utf-8").splitlines() if l.strip()]
        withheld_marker = recs[0].get("revision_withheld")
    revised_present = any(r["full_code"] == REVISED_NPBOOL for r in view)
    print(f"  gate: exit={rc} verdict={ent['verdict']}/{ent['reason']} rows={ent['rows']}")
    print("  revised row in views:", revised_present,
          "| withheld marker:", withheld_marker)
    # iter3-audit F2b acceptance (withheld branch): the prior qualified row
    # is still exported, the revised row is absent, and the queued record
    # carries the bounded withheld marker.
    print("  -> F2b CLOSED (revised row withheld)" if rc == 0
          and not revised_present and ent["rows"] == 1
          and (withheld_marker or {}).get("reason") == "acquisition_unpinned"
          else "  -> F2b STILL OPEN")

    # sub-requirement: --revise must not certify a prior staging/sidecar mismatch
    print("\n--- F2b sub-case: --revise certifying a stale staging update ---")
    out_root2 = root / "f2b2-out"
    db2_path = root / "f2b2-state.db"
    db2 = HarvesterStateDB(str(db2_path))
    cat2 = out_root2 / "python"
    _yaml(root, out_root2, db2_path, "python", "code")
    harvest_category("python", {"search_query": "q", "modality": "code"},
                     _hcfg(out_root2, "code"),
                     _API([_DS("org/m", "sha1", "2026-01-01")]),
                     db2, dataset_loader=pinned_clean)
    st2 = gh._corpus_staging_path(cat2, "org/m", "sha1")
    # simulate an interrupted staging update: bytes differ from the sidecar
    gh._atomic_write_jsonl(st2, [{"full_code": "def tampered():\n    return 1",
                                 "source_dataset": "org/m", "sha": "sha1",
                                 "header": "", "unit_tests": []}])
    rc, rep = _gate(out_root2)
    print(f"tampered staging gate (pre-revise): exit={rc} "
          f"reason={_entries(rep, 'python')[0]['reason']}")
    # a queued quarantine row for the SAME dataset lets --revise refresh the binding
    (cat2 / "staging" / "quarantine").mkdir(parents=True, exist_ok=True)
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(cat2, "org/m", "sha1"),
        [{"full_code": "def tampered():\n    return 1", "source_dataset": "org/m",
          "sha": "sha1", "header": "", "unit_tests": []}])
    gh._atomic_write_jsonl(
        cat2 / "staging" / "quarantine" / f"{gh._staging_stem('org/m')}@sha1.jsonl",
        [{"full_code": STALE_NPBOOL, "source_dataset": "org/m", "sha": "sha1",
          "header": "", "unit_tests": []}])
    rc_rev = gh.run(["--config", str(root / "cfg_f2b2-out.yaml"),
                     "--revise", "--category", "python"])
    rc, rep = _gate(out_root2)
    sidecar2 = json.loads(gh._provenance_path(cat2, "org/m", "sha1").read_text())
    print(f"--revise exit={rc_rev}; gate after revise: exit={rc} "
          f"reason={_entries(rep, 'python')[0]['reason']}")
    print("  sidecar records_staged", sidecar2["records_staged"],
          "hash_matches_staging", sidecar2["staging_sha256"] == gh._file_sha256(st2),
          "pins", (sidecar2["revision_pinned_preview"], sidecar2["revision_pinned_bulk"]))
    print("  -> F2b sub-case CLOSED (mismatch preserved)"
          if rc == 3 else "  -> revise certified the tampered staging (OPEN)")
    db2.close()
    db.close()


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="p0p1-iter3-audit-"))
    print(f"workspace: {root}")
    try:
        repro_f2a(root)
        repro_f2b(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
