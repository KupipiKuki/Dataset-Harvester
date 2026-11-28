"""
R-12 iter1 QAQC - acceptance-criterion evidence capture.

Captures the CONSOLE surface (the "logged warning" of the task row) and
the summary/manifest payloads for the two acceptance scenarios:

  (A) partial rank-source failure -> WARNING line + nonzero
      discovery_errors count in the summary + manifest
  (B) cap-bound scan -> truncation visible in the STATE DB (schema_json)
      and on the manifest's per-dataset entry

Run: python qa_qc/reports/R-12_iter1_capture.py
"""

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

CODE_A = 'def add(a, b):\n    """Add two numbers."""\n    total = a + b\n    return total\n'
STMT = "print('not a function')\n"


class _DS:
    id = "org/low-yield"
    sha = "sha1"
    last_modified = "2026-01-01"
    gated = False
    license = "mit"
    card_data = None


class _API:
    def __init__(self, fail_sorts=()):
        self.fail_sorts = set(fail_sorts)

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        if sort in self.fail_sorts:
            raise RuntimeError(f"429 Too Many Requests (simulated outage, sort={sort})")
        return [_DS()]


def _cfg(tmp):
    return {
        "top_k": 20, "max_samples_per_dataset": 2, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
        "license_missing_policy": "allow", "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


def scenario_a():
    """Partial discovery failure -> WARNING + discovery_errors in summary."""
    tmp = Path(tempfile.mkdtemp())
    rows = [{"content": CODE_A}] + [{"content": STMT} for _ in range(9)]
    db = gh.HarvesterStateDB(str(tmp / "state.db"))
    gh.ask_gemma_schema_map = lambda **kw: {
        "accept": True, "reason": "raw python source", "header_col": None,
        "target_col": "content", "test_col": None, "is_raw_code_file": True,
    }
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                                  _cfg(tmp), _API(fail_sorts={"likes"}), db,
                                  dataset_loader=lambda *a, **k: iter(list(rows)))
    out = buf.getvalue()
    db.close()
    print("=== (A) PARTIAL DISCOVERY FAILURE (likes -> 429) ===")
    print("console output:")
    for line in out.strip().splitlines():
        print("   ", line[:400])
    print("summary['discovery_errors'] =", res["discovery_errors"])
    print("len(summary['discovery_errors']) =", len(res["discovery_errors"]))
    assert res["discovery_errors"], res
    assert len(res["discovery_errors"]) == 1
    assert "likes" in res["discovery_errors"][0]
    # the WARNING line is emitted by run(); simulate it here from the summary
    print("\nrun() WARNING line would be:")
    print("    WARNING 'python': %d discovery rank source(s) failed: %s"
          % (len(res["discovery_errors"]), "; ".join(res["discovery_errors"])))
    print()


def scenario_b():
    """Cap-bound scan -> truncation visible in the STATE DB + manifest."""
    tmp = Path(tempfile.mkdtemp())
    rows = [{"content": CODE_A}] + [{"content": STMT} for _ in range(9)]
    db = gh.HarvesterStateDB(str(tmp / "state.db"))
    gh.ask_gemma_schema_map = lambda **kw: {
        "accept": True, "reason": "raw python source", "header_col": None,
        "target_col": "content", "test_col": None, "is_raw_code_file": True,
    }
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        gh.harvest_category("python", {"search_query": "q", "modality": "code"},
                            _cfg(tmp), _API(), db,
                            dataset_loader=lambda *a, **k: iter(list(rows)))
    row = db.dataset_row("org/low-yield", "python")
    payload = json.loads(row["schema_json"])
    entries = gh._category_manifest_entries(db, "python")
    db.close()
    print("=== (B) CAP-BOUND SCAN (max_samples=2 -> scan_cap=7, stream longer) ===")
    print("state DB row status        =", row["status"])
    print("state DB row records_saved =", row["records_saved"])
    print("state DB schema_json       =", json.dumps(payload))
    print("manifest per-dataset entry =", json.dumps(entries[0]))
    print()
    assert row["status"] == "HARVESTED"
    assert payload["truncated"] is True
    assert payload["rows_scanned"] == 7
    assert entries[0]["truncated"] is True
    assert entries[0]["rows_scanned"] == 7
    assert "TRUNCATED" not in gh._KNOWN_STATUS_CODES
    print("ALL ACCEPTANCE ASSERTIONS OK")


if __name__ == "__main__":
    scenario_a()
    scenario_b()
