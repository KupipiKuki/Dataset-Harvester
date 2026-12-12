"""AUDITOR probe 2 — stale-census drop: second scan normalizes ZERO records.

Does the sparse key DROP on the second scan, or does a stale census persist
via the revise/provenance spread?  Read-only; tmp paths only.
"""
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh  # noqa: E402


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


CODE_A = 'def add(a, b):\n    """Add."""\n    return a + b\n'
PLAIN = "value = 1\nprint(value)\nprint(value)\nprint(value)\n"
TEST_MAP = {"accept": True, "reason": "x", "header_col": None,
            "target_col": "content", "test_col": "tests", "is_raw_code_file": False}
RAW_MAP = {"accept": True, "reason": "x", "header_col": None,
           "target_col": "content", "test_col": None, "is_raw_code_file": True}


def _cfg(tmp, tag):
    return {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / f"out-{tag}"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}


def main(tmp):
    import pytest  # only for monkeypatch fixture machinery offline
    # hand-roll monkeypatch
    orig_schema = gh.ask_gemma_schema_map
    orig_hfapi = getattr(gh, "HfApi", None)
    try:
        db = gh.HarvesterStateDB(str(tmp / "state.db"))
        # scan 1: test_col map, one io_pairs record
        gh.ask_gemma_schema_map = lambda **k: dict(TEST_MAP)
        gh.HfApi = lambda: _API([_DS("org/x", "sha1", "2026-01-01")])
        gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(
            [{"content": CODE_A, "tests": "{'input': '1', 'output': '1'}"}])
        gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                            _cfg(tmp, "x"), gh.HfApi(), db,
                            dataset_loader=gh.hf_load_dataset)
        p1 = json.loads(db.dataset_row("org/x", "python")["schema_json"])
        print("scan1 census:", p1.get("test_payload_census"))

        # scan 2: version bump, RAW map, PLAIN rows -> normalize ZERO records
        gh.ask_gemma_schema_map = lambda **k: dict(RAW_MAP)
        gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(
            [{"content": PLAIN}, {"content": PLAIN}])
        gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                            _cfg(tmp, "x"), _API([_DS("org/x", "sha2", "2026-02-01")]), db,
                            dataset_loader=gh.hf_load_dataset)
        p2 = json.loads(db.dataset_row("org/x", "python")["schema_json"])
        print("scan2 status:", db.dataset_row("org/x", "python")["status"])
        print("scan2 rows_scanned:", p2.get("rows_scanned"))
        print("scan2 census PRESENT:", "test_payload_census" in p2)
        print("scan2 census:", p2.get("test_payload_census"))
        ent = [e for e in gh._category_manifest_entries(db, "python")
               if e["dataset_id"] == "org/x"][0]
        print("scan2 manifest census PRESENT:", "test_payload_census" in ent)
        db.close()
    finally:
        gh.ask_gemma_schema_map = orig_schema
        if orig_hfapi is not None:
            gh.HfApi = orig_hfapi


if __name__ == "__main__":
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="audit_stale_"))
    main(tmp)
