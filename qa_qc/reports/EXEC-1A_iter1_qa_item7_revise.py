"""EXEC-1A QAQC item 7 — --REVISE PERSISTENCE of test_payload_census.

The coder ASSERTED (UNVERIFIED in the coder report) that the census persists
through a --revise reintegration via the R-15 payload spread, "like
rows_scanned/truncated". This probe verifies the claim FIRSTHAND:

  1. reads the reintegration spread code path (module ~5202-5229);
  2. runs a tmp-fixture revise END-TO-END:
       harvest  -> a dataset that SAVED one record (so schema_json carries
                    test_payload_census) and quarantined one stale record
                    (so the revise pass has a queue to drain);
       revise   -> the stale record is revised, re-audited and reintegrated,
                    which RE-RECORDS the dataset row;
     then asserts the re-recorded row's schema_json STILL carries
     test_payload_census, side by side with rows_scanned/truncated.

Everything is written under a pytest tmp_path; the repo's
harvested_datasets/ and harvester_state.db are NEVER touched.
"""
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402
from gemma_dataset_harvester import HarvesterStateDB  # noqa: E402

STALE_ITERITEMS = "def legacy(df):\n    return list(df.iteritems())"
REVISED_ITERITEMS = "def legacy(df):\n    return list(df.items())"
FRESH_CODE = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b"
IO_PAIR = "{'input': '3', 'output': '5'}"


@dataclass
class _Card:
    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items) if sort == "downloads" else []


QA_MAP = {
    "accept": True,
    "reason": "code column",
    "header_col": None,
    "target_col": "content",
    "test_col": "tests",
    "is_raw_code_file": False,
}


def _records(path: Path):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def run_probe(tmp: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {}

    # --- fixture: 1 fresh record WITH an io_pairs test payload (saved),
    #     1 stale record that quarantines (revise queue).
    items = [_DS("org/rev", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {
        "org/rev": [
            {"content": FRESH_CODE, "tests": IO_PAIR},
            {"content": STALE_ITERITEMS, "tests": IO_PAIR},
        ]
    }
    gh.HfApi = lambda: _API(items)          # type: ignore[assignment]
    gh.hf_load_dataset = (                    # type: ignore[assignment]
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id]))
    )
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)  # type: ignore[assignment]

    cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"),
            "state_db": str(tmp / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        },
        "categories": {"python": {"search_query": "python code", "modality": "code"}},
    }
    cfg_path = tmp / "categories.yaml"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

    assert gh.run(["--config", str(cfg_path)]) == 0

    db = HarvesterStateDB(str(tmp / "state.db"))
    try:
        row = db.dataset_row("org/rev", "python")
        payload_before = json.loads(row["schema_json"])
        out["harvest"] = {
            "status": row["status"],
            "records_saved": row["records_saved"],
            "quarantined": row["quarantined"],
            "census": payload_before.get("test_payload_census"),
            "rows_scanned": payload_before.get("rows_scanned"),
            "truncated": payload_before.get("truncated"),
        }
    finally:
        db.close()

    # --- the revise pass
    assert gh.run(["--config", str(cfg_path), "--revise"]) == 0

    db = HarvesterStateDB(str(tmp / "state.db"))
    try:
        row = db.dataset_row("org/rev", "python")
        payload_after = json.loads(row["schema_json"])
        out["revise"] = {
            "status": row["status"],
            "records_saved": row["records_saved"],
            "quarantined": row["quarantined"],
            "census": payload_after.get("test_payload_census"),
            "rows_scanned": payload_after.get("rows_scanned"),
            "truncated": payload_after.get("truncated"),
            "revised_records": payload_after.get("revised_records"),
        }
    finally:
        db.close()

    manifest = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    out["manifest_entry"] = manifest["datasets"][0]
    out["manifest_mode"] = manifest["run"]["mode"]
    out["revised_view"] = [r["full_code"] for r in _records(tmp / "out" / "python" / "revised.jsonl")]
    return out


def main() -> int:
    print("=" * 78)
    print("ITEM 7 — --REVISE PERSISTENCE OF test_payload_census")
    print("=" * 78)
    # --- 1. the spread code path, read firsthand
    src = (ROOT / "gemma_dataset_harvester.py").read_text(encoding="utf-8").splitlines()
    print("\n[1] reintegration spread code path (module 5200-5230):")
    for i in range(5199, 5230):
        print(f"  {i+1:5d}: {src[i]}")
    print()
    with tempfile.TemporaryDirectory(prefix="exec1a-revise-") as td:
        res = run_probe(Path(td))
    print("\n[2] tmp-fixture revise END-TO-END result:")
    print(json.dumps(res, indent=2, default=str))

    ok = True
    checks = []
    checks.append(("harvest recorded a census",
                   res["harvest"]["census"] is not None,
                   res["harvest"]["census"]))
    checks.append(("harvest saved >=1 record",
                   res["harvest"]["records_saved"] >= 1,
                   res["harvest"]["records_saved"]))
    checks.append(("revise re-recorded the row (revised_records > 0)",
                   (res["revise"]["revised_records"] or 0) > 0,
                   res["revise"]["revised_records"]))
    checks.append(("CENSUS PERSISTS through the revise re-recording",
                   res["revise"]["census"] == res["harvest"]["census"],
                   f"before={res['harvest']['census']} after={res['revise']['census']}"))
    checks.append(("rows_scanned persists (the precedent)",
                   res["revise"]["rows_scanned"] == res["harvest"]["rows_scanned"],
                   f"before={res['harvest']['rows_scanned']} after={res['revise']['rows_scanned']}"))
    checks.append(("manifest entry surfaces the census after revise",
                   res["manifest_entry"].get("test_payload_census") == res["harvest"]["census"],
                   res["manifest_entry"].get("test_payload_census")))
    print("\n[3] checks:")
    for name, passed, detail in checks:
        print(f"  {'PASS' if passed else 'FAIL'}  {name}   -> {detail}")
        ok = ok and passed
    print("\nRESULT:", "PASS — the coder's revise-persistence claim is TRUE"
          if ok else "FAIL — the claim is false")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
