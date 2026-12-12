"""EXEC-1A QAQC item 4 — E5/E6 invariance probe (runs in ANY tree).

Runs an identical fake harvest and dumps, as JSON:
  - every staged record's exact field set and byte content
  - the quarantine staging bytes
  - the dataset row's status / records_saved / quarantined / duplicates
  - the dedup content key for each record (target-only proof)
  - the schema_json MINUS the census key (so the base tree and the
    EXEC-1A tree can be compared key-by-key)
  - the taxonomy length and SCHEMA_VERSION
  - the materialised train/eval view bytes

Running this in the BASE tree (d39612a) and in the WORKING tree and
diffing the JSON proves E5 (record/staging bytes unchanged) and E6
(no routing) INDEPENDENTLY of the coder's own pins.

Usage:  python EXEC-1A_iter1_qa_item4_invariance.py <out.json>
"""
import hashlib
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402
from gemma_dataset_harvester import HarvesterStateDB  # noqa: E402

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    total = a + b\n    return total\n"
CODE_B = "def mul(a, b):\n    \"\"\"Multiply two numbers.\"\"\"\n    total = a * b\n    return total\n"
CODE_C = "def sub(a, b):\n    \"\"\"Subtract two numbers.\"\"\"\n    total = a - b\n    return total\n"
CODE_D = "def neg(a):\n    \"\"\"Negate a number.\"\"\"\n    total = -a\n    return total\n"
DEPRECATED = "def old_bitmask(values):\n    \"\"\"Legacy bitmask helper.\"\"\"\n    import numpy as np\n    return np.int(1)\n"
CODE_E = "def inc(a):\n    \"\"\"Increment a number.\"\"\"\n    total = a + 1\n    return total\n"
IO_PAIR = "{'input': 'ApPLe', 'output': 'ApPLe'}"
SPEC = '{"tolerance": 1e-06, "answer": 9.8, "unit": "m/s^2"}'

TEST_MAP = {
    "accept": True, "reason": "code column with tests column",
    "header_col": None, "target_col": "content", "test_col": "tests",
    "is_raw_code_file": False,
}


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
        return list(self.items)


def _records(path: Path):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    dest = Path(sys.argv[1])
    result: Dict[str, Any] = {"tree_root": str(ROOT)}

    rows = [
        {"content": CODE_A, "tests": IO_PAIR},
        {"content": CODE_B, "tests": "def test_mul():\n    assert mul(2, 3) == 6"},
        {"content": CODE_C, "tests": SPEC},
        {"content": CODE_D, "tests": "def broken(:"},
        {"content": CODE_A, "tests": "{'input': '9', 'output': '9'}"},      # dup
        {"content": CODE_E, "tests": []},
        {"content": DEPRECATED, "tests": "import pytest"},                 # quarantined
    ]

    with tempfile.TemporaryDirectory(prefix="exec1a-item4-") as td:
        tmp = Path(td)
        gh.HfApi = lambda: _API([_DS("org/inv", "sha1", "2026-01-01", card_data=_Card("mit"))])
        gh.hf_load_dataset = (
            lambda ds_id, split="train", streaming=True: iter(list(rows))
        )
        gh.ask_gemma_schema_map = lambda **kw: dict(TEST_MAP)

        cfg = {
            "harvester": {
                "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
                "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
                "license_missing_policy": "allow", "license_allowlist": ["mit"],
                "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
            },
            "categories": {"python": {"search_query": "python code", "modality": "code"}},
        }
        cfg_path = tmp / "categories.yaml"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        assert gh.run(["--config", str(cfg_path)]) == 0

        out_dir = tmp / "out" / "python"
        staging = sorted((out_dir / "staging").glob("*.jsonl"))
        qdir = out_dir / "staging" / "quarantine"
        qfiles = sorted(qdir.glob("*.jsonl")) if qdir.exists() else []

        staged_records = []
        for p in staging:
            for rec in _records(p):
                staged_records.append(rec)
        staged_records.sort(key=lambda r: r["full_code"])

        result["staged_record_field_sets"] = sorted(
            {tuple(sorted(r.keys())) for r in staged_records}
        )
        result["staged_records"] = [
            {
                "full_code": r["full_code"],
                "field_set": sorted(r.keys()),
                "record_json": json.dumps(r, sort_keys=True),
                "surface_sha": gh._record_surface_sha(r),
                "content_sha": gh._record_content_sha(r),
                "content_sha_is_target_only": gh._record_content_sha(r)
                == gh._content_sha256(r["full_code"]),
                "surface_sha_rebuilt_matches": gh._record_surface_sha(r)
                == gh._record_surface_sha({
                    "domain": r["domain"], "header": r["header"],
                    "full_code": r["full_code"], "unit_tests": r["unit_tests"],
                    "source_dataset": r["source_dataset"], "sha": r["sha"],
                    "harvested_at": r["harvested_at"],
                }),
            }
            for r in staged_records
        ]
        result["staged_bytes_sha256"] = hashlib.sha256(
            b"".join(p.read_bytes() for p in staging)
        ).hexdigest()
        result["quarantine_bytes_sha256"] = hashlib.sha256(
            b"".join(p.read_bytes() for p in qfiles)
        ).hexdigest()
        result["quarantine_records"] = [
            {"field_set": sorted(r.keys()), "record_json": json.dumps(r, sort_keys=True)}
            for r in (rec for p in qfiles for rec in _records(p))
        ]
        for view in ("train.jsonl", "eval.jsonl", "quarantine.jsonl"):
            p = out_dir / view
            result[f"view_{view}_sha256"] = (
                hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
            )

        db = HarvesterStateDB(str(tmp / "state.db"))
        try:
            row = db.dataset_row("org/inv", "python")
            payload = json.loads(row["schema_json"])
            result["db_row"] = {
                "status": row["status"],
                "records_saved": row["records_saved"],
                "quarantined": row["quarantined"],
                "duplicates_skipped": row.get("duplicates_skipped"),
            }
            result["schema_json_keys"] = sorted(payload.keys())
            result["schema_json_without_census"] = {
                k: v for k, v in payload.items() if k != "test_payload_census"
            }
            result["census_present"] = "test_payload_census" in payload
            result["census"] = payload.get("test_payload_census")
        finally:
            db.close()

        manifest = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
        entry = manifest["datasets"][0]
        result["manifest_entry_keys"] = list(entry.keys())
        result["manifest_entry_without_census"] = {
            k: v for k, v in entry.items() if k != "test_payload_census"
        }

    result["taxonomy_len"] = len(gh._KNOWN_STATUS_CODES)
    result["taxonomy"] = list(gh._KNOWN_STATUS_CODES)
    result["schema_version"] = gh.SCHEMA_VERSION
    result["harvester_version"] = gh.HARVESTER_VERSION
    result["has_classifier"] = hasattr(gh, "classify_test_payload")

    dest.write_text(json.dumps(result, indent=1, sort_keys=True), encoding="utf-8")
    print("wrote", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
