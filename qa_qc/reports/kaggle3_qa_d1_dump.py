"""KAGGLE-3 QAQC evidence script (read-only w.r.t. the repo under test).

D1 firsthand fixture: an HF-ONLY harvest with a cross-dataset duplicate
plus a cross-category claim hit, run against an arbitrary checkout root
(`--root`), with the wall clock frozen so every artefact is byte-comparable.

Dumps to JSON:
  - both category summaries (full dicts, incl. the new duplicate_sources),
  - sha256 of every file produced under output_dir (staging + views + sidecars),
  - every row of every state-DB table (schema_json payloads included),
  - the category manifest entries,
  - the strict export-gate report,
  - the skip-only invariant per category: sum(duplicate_sources) ==
    duplicates_skipped.

Usage:
  python qa_qc/reports/kaggle3_qa_d1_dump.py --root <repo-root> --out <json>
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime as _real_dt
from datetime import timezone as _tz
from pathlib import Path
from typing import Any, Dict, List


def _freeze_clock(gh) -> None:
    class _FrozenDt(_real_dt):
        @classmethod
        def now(cls, tz=None):
            return _real_dt(2026, 1, 1, 12, 0, 0, tzinfo=(tz or _tz.utc))

    gh.datetime = _FrozenDt


QA_MAP: Dict[str, Any] = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}

CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'


def _rows(*codes: str) -> List[Dict[str, Any]]:
    return [{"prompt": f"implement {i}", "solution": code} for i, code in enumerate(codes)]


class _DS:
    def __init__(self, id: str) -> None:
        self.id = id
        self.sha = "sha1"
        self.last_modified = "2026-01-01"
        self.gated = False


class _API:
    def __init__(self, items: List[_DS]) -> None:
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


def _jsonable(value: Any) -> Any:
    if isinstance(value, bytes):
        return "hex:" + value.hex()
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(args.root).resolve()
    sys.path.insert(0, str(root))
    import gemma_dataset_harvester as gh  # noqa: E402  (import from --root)

    assert Path(gh.__file__).resolve().is_relative_to(root), gh.__file__

    _freeze_clock(gh)
    gh.ask_gemma_schema_map = lambda **kwargs: dict(QA_MAP)

    import tempfile

    work = Path(tempfile.mkdtemp(prefix="k3qa_d1_"))
    out_dir = work / "out"
    db_path = work / "state.db"
    cfg: Dict[str, Any] = {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(out_dir),
        "state_db": str(db_path),
        "license_allowlist": ["cc0-*", "mit"],
        "license_missing_policy": "allow",
        "local_llm": {
            "model": "gemma3:12b",
            "base_url": "http://127.0.0.1:9/v1",
            "api_key": "local",
        },
    }

    db = gh.HarvesterStateDB(str(db_path))
    streams = {
        "org/one": _rows(CODE_A, CODE_B),          # owner of CODE_A + CODE_B
        "org/second": _rows(CODE_A, CODE_C),       # CODE_A = cross-dataset duplicate
    }
    api = _API([_DS(ds_id) for ds_id in streams])

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    cat_cfg = {"search_query": "q", "modality": "code"}
    s_python = gh.harvest_category("python", cat_cfg, cfg, api, db, dataset_loader=loader)

    # Second category: CODE_A again -> global-claim branch (cross-category) fires.
    streams2 = {"org/three": _rows(CODE_A)}

    def loader2(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams2[ds_id]))

    api2 = _API([_DS(ds_id) for ds_id in streams2])
    s_physics = gh.harvest_category("physics", cat_cfg, cfg, api2, db, dataset_loader=loader2)

    summaries = {"python": s_python, "physics": s_physics}

    files: Dict[str, Any] = {}
    for path in sorted(out_dir.rglob("*")):
        if path.is_file():
            files[str(path.relative_to(out_dir))] = {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "size": path.stat().st_size,
            }

    tables: Dict[str, Any] = {}
    conn = db.conn
    names = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    ]
    for name in names:
        cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{name}")').fetchall()]
        rows = [
            {c: _jsonable(v) for c, v in zip(cols, row)}
            for row in conn.execute(f'SELECT * FROM "{name}"').fetchall()
        ]
        rows.sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
        tables[name] = rows

    manifests = {
        cat: _jsonable(gh._category_manifest_entries(db, cat))
        for cat in ("python", "physics")
    }

    gate_report, gate_ok = gh.build_export_gate_report(
        out_dir, db, ["python", "physics"], ["cc0-*", "mit"]
    )

    invariant = {}
    for cat, summary in summaries.items():
        ds = summary.get("duplicate_sources")
        invariant[cat] = {
            "duplicate_sources": ds,
            "duplicates_skipped": summary["duplicates_skipped"],
            "sum_equals_skipped": (sum(ds.values()) == summary["duplicates_skipped"])
            if isinstance(ds, dict)
            else "duplicate_sources ABSENT",
            "cross_category_duplicates": summary["cross_category_duplicates"],
        }

    dump = {
        "root": str(root),
        "module_file": gh.__file__,
        "summaries": _jsonable(summaries),
        "files": files,
        "db_tables": tables,
        "manifests": manifests,
        "gate_ok": gate_ok,
        "gate_report": _jsonable(gate_report),
        "invariant": invariant,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(
        json.dumps(dump, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"dump written: {args.out}")
    for cat, inv in invariant.items():
        print(f"  {cat}: {inv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
