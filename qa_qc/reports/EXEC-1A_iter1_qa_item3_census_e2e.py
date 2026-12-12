"""EXEC-1A QAQC item 3 — INDEPENDENT CENSUS-WIRING END-TO-END.

My own fake harvest (NOT the shipped test's fixtures), asserting E2/E3/E4:

  * classification happens at NORMALIZATION time, BEFORE dedup: a record
    that is duplicate-skipped and a record that is QUARANTINED are BOTH
    counted, and the census total equals the number of normalized records
    (rows_scanned), not the number of records_saved;
  * the schema_json key is SPARSE (absent when a scan normalized zero
    records; present otherwise) and carries ALL FIVE keys with explicit
    zeros;
  * the manifest entry surfaces the census at the pinned position and
    exactly when the schema_json carries it;
  * the census is REWRITTEN each scan (not accumulated) — a second scan
    with a different payload mix replaces the counts entirely.

Everything under a tmp dir; the repo's harvested_datasets/ and
harvester_state.db are never written.
"""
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

CODE_A = "def a(x):\n    \"\"\"A.\"\"\"\n    return x + 1\n"
CODE_B = "def b(x):\n    \"\"\"B.\"\"\"\n    return x + 2\n"
CODE_C = "def c(x):\n    \"\"\"C.\"\"\"\n    return x + 3\n"
CODE_D = "def d(x):\n    \"\"\"D.\"\"\"\n    return x + 4\n"
CODE_E = "def e(x):\n    \"\"\"E.\"\"\"\n    return x + 5\n"
STALE = "def legacy(df):\n    return list(df.iteritems())"

IO = "{'input': '3', 'output': '5'}"
SPEC = '{"tolerance": 1e-06, "answer": 9.8}'
CODE_PAYLOAD = "def test_x():\n    assert 1 == 1\n"
BROKEN = "def broken(:"

TEST_MAP = {
    "accept": True, "reason": "code column with tests column",
    "header_col": None, "target_col": "content", "test_col": "tests",
    "is_raw_code_file": False,
}
RAW_MAP = dict(TEST_MAP, test_col=None, is_raw_code_file=True)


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


def write_cfg(tmp: Path, tag: str) -> str:
    cfg = {
        "harvester": {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / f"out-{tag}"), "state_db": str(tmp / f"state-{tag}.db"),
            "license_missing_policy": "allow", "license_allowlist": ["mit"],
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
        },
        "categories": {"python": {"search_query": "python code", "modality": "code"}},
    }
    p = tmp / f"cfg-{tag}.yaml"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


checks = []


def chk(name, ok, detail=""):
    checks.append((bool(ok), name, detail))


def main() -> int:
    print("=" * 78)
    print("ITEM 3 — INDEPENDENT CENSUS-WIRING END-TO-END (E2/E3/E4)")
    print("=" * 78)

    with tempfile.TemporaryDirectory(prefix="exec1a-item3-") as td:
        tmp = Path(td)

        # ---------------------------------------------------------- E2/E3
        # 7 source rows:
        #   r1 io_pairs (staged)  r2 executable_code (staged)
        #   r3 spec (staged)      r4 other (staged)
        #   r5 io_pairs DUPLICATE of r1 (same full_code)  -> dedup-skipped
        #   r6 absent (staged)    r7 executable_code QUARANTINED (stale code)
        rows = [
            {"content": CODE_A, "tests": IO},
            {"content": CODE_B, "tests": CODE_PAYLOAD},
            {"content": CODE_C, "tests": SPEC},
            {"content": CODE_D, "tests": BROKEN},
            {"content": CODE_A, "tests": "{'input': '9', 'output': '9'}"},
            {"content": CODE_E, "tests": []},
            {"content": STALE, "tests": "import pytest"},
        ]
        db = HarvesterStateDB(str(tmp / "s1.db"))
        gh.ask_gemma_schema_map = lambda **kw: dict(TEST_MAP)
        res = gh.harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
             "output_dir": str(tmp / "out1"),
             "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"}},
            _API([_DS("org/w", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
        )
        row = db.dataset_row("org/w", "python")
        payload = json.loads(row["schema_json"])
        census = payload.get("test_payload_census")
        print(f"\n[E2/E3] harvest result: {res['datasets_harvested']} harvested, "
              f"records_saved={row['records_saved']}, quarantined={row['quarantined']}")
        print(f"        rows_scanned={payload.get('rows_scanned')}")
        print(f"        census={census}")
        chk("E2 census counts EVERY normalized record (7), not just the saved 5",
            census == {"absent": 1, "io_pairs": 2, "executable_code": 2, "spec": 1, "other": 1},
            str(census))
        chk("E2 the duplicate-skipped record IS counted (io_pairs=2)",
            census.get("io_pairs") == 2, str(census.get("io_pairs")))
        chk("E2 the QUARANTINED record IS counted (executable_code=2)",
            census.get("executable_code") == 2, str(census.get("executable_code")))
        chk("E2 census total == rows_scanned == 7",
            sum(census.values()) == payload["rows_scanned"] == 7,
            f"{sum(census.values())} vs {payload['rows_scanned']}")
        chk("E2 records_saved is 5 (7 - 1 dup - 1 quarantine) — census != records_saved",
            row["records_saved"] == 5, str(row["records_saved"]))
        chk("E3 all FIVE keys present with explicit zeros",
            list(census.keys()) == list(gh.TEST_PAYLOAD_CLASSES) and
            sorted(census) == ["absent", "executable_code", "io_pairs", "other", "spec"],
            str(list(census.keys())))
        chk("E3 the key order is the TEST_PAYLOAD_CLASSES precedence order",
            list(census.keys()) == ["absent", "io_pairs", "executable_code", "spec", "other"],
            str(list(census.keys())))
        db.close()

        # ---------------------------------------------------------- E3 sparse
        db = HarvesterStateDB(str(tmp / "s2.db"))
        gh.ask_gemma_schema_map = lambda **kw: dict(RAW_MAP)
        gh.harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
             "output_dir": str(tmp / "out2"),
             "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"}},
            _API([_DS("org/sparse", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(
                [{"content": "value = 1\nprint(value)\n"}]),
        )
        p2 = json.loads(db.dataset_row("org/sparse", "python")["schema_json"])
        entries = gh._category_manifest_entries(db, "python")
        print(f"\n[E3 sparse] schema_json keys: {sorted(p2.keys())}")
        chk("E3 sparse: NO census key when the scan normalized zero records",
            "test_payload_census" not in p2, str(sorted(p2.keys())))
        chk("E3 sparse: no census on the manifest entry either",
            all("test_payload_census" not in e for e in entries), str(entries))
        db.close()

        # ---------------------------------------------- E4 + rewritten-each-scan
        items = [_DS("org/rw", "sha1", "2026-01-01", card_data=_Card("mit"))]
        streams = {"org/rw": [{"content": CODE_A, "tests": IO}]}
        gh.HfApi = lambda: _API(items)
        gh.hf_load_dataset = (
            lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id]))
        )
        gh.ask_gemma_schema_map = lambda **kw: dict(TEST_MAP)
        cfg = write_cfg(tmp, "rw")
        assert gh.run(["--config", cfg]) == 0
        man = json.loads((tmp / "out-rw" / "harvest_manifest.json").read_text(encoding="utf-8"))
        e1 = man["datasets"][0]
        print(f"\n[E4] manifest entry keys: {list(e1.keys())}")
        print(f"     census on entry: {e1.get('test_payload_census')}")
        chk("E4 manifest entry carries the census",
            e1.get("test_payload_census") == {"absent": 0, "io_pairs": 1,
                                              "executable_code": 0, "spec": 0, "other": 0},
            str(e1.get("test_payload_census")))
        chk("E4 the census rides at the FIXED END position after the 12 stable keys",
            list(e1.keys())[-1] == "test_payload_census" and list(e1.keys())[:12] == [
                "dataset_id", "category", "rank_source", "sha", "last_modified",
                "status", "records_saved", "quarantined", "duplicates_skipped",
                "rows_scanned", "license", "updated_at"],
            str(list(e1.keys())))
        chk("E4 the entry gains NOTHING else (13 keys exactly)",
            len(e1) == 13, str(len(e1)))

        # second scan: a version bump with a DIFFERENT payload mix
        items[0] = _DS("org/rw", "sha2", "2026-02-01", card_data=_Card("mit"))
        streams = {"org/rw": [{"content": CODE_E, "tests": []},
                              {"content": CODE_B, "tests": CODE_PAYLOAD}]}
        assert gh.run(["--config", cfg]) == 0
        man2 = json.loads((tmp / "out-rw" / "harvest_manifest.json").read_text(encoding="utf-8"))
        e2 = man2["datasets"][0]
        print(f"\n[R-12] second-scan census: {e2.get('test_payload_census')}")
        chk("R-12 the census is REWRITTEN each scan (the old io_pairs=1 is gone)",
            e2.get("test_payload_census") == {"absent": 1, "io_pairs": 0,
                                              "executable_code": 1, "spec": 0, "other": 0},
            str(e2.get("test_payload_census")))

        # a third scan that normalizes ZERO records must DROP the key (sparse)
        items[0] = _DS("org/rw", "sha3", "2026-03-01", card_data=_Card("mit"))
        gh.ask_gemma_schema_map = lambda **kw: dict(RAW_MAP)
        streams = {"org/rw": [{"content": "x = 1\nprint(x)\n"}]}
        assert gh.run(["--config", cfg]) == 0
        man3 = json.loads((tmp / "out-rw" / "harvest_manifest.json").read_text(encoding="utf-8"))
        e3 = man3["datasets"][0]
        print(f"[R-12] third-scan (zero normalized) census: {e3.get('test_payload_census')}")
        chk("R-12/E3 a zero-normalized scan leaves NO census key (sparse, not stale)",
            "test_payload_census" not in e3, str(e3.get("test_payload_census")))

    print("\n" + "=" * 78)
    fails = 0
    for ok, name, detail in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
        if not ok:
            fails += 1
            print(f"        detail: {detail}")
    print(f"\n{len(checks) - fails}/{len(checks)} checks passed")
    print("E2/E3/E4:", "PROVEN" if fails == 0 else "VIOLATION")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
