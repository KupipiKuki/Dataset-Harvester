"""R-3 side-effect observation: all-rows-quarantined dataset behaviour + manifest usage.

Run: python qa_qc/reports/R-3_iter1_observe.py
"""
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402


class DS:
    def __init__(self, id, sha, lm):
        self.id, self.sha, self.last_modified, self.gated = id, sha, lm, False


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


DEPRECATED = "def g():\n    \"\"\"np.bool mention only.\"\"\"\n    return 1\n"
# genuine deprecated code that check_freshness quarantines
BAD = "import numpy as np\n\ndef g(x):\n    return np.bool(x)\n"

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    cfg = {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(Path(tmp) / "out"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }
    gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                            "target_col": "content", "test_col": None,
                                            "is_raw_code_file": False}
    db = gh.HarvesterStateDB(str(Path(tmp) / "s.db"))
    ds = DS("org/q", "shaA", "2026-01-01")
    for i in range(3):
        res = gh.harvest_category("python", {"search_query": "p", "modality": "code"}, cfg,
                                  API([ds]), db,
                                  dataset_loader=lambda *a, **k: iter([{"content": BAD}]))
        print(f"run{i+1}:", db.conn.execute(
            "SELECT status, records_saved, quarantined, attempts FROM harvested_datasets").fetchone(),
            "summary_quarantined=", res["quarantined"], "harvested=", res["datasets_harvested"])
    qp = Path(cfg["output_dir"]) / "python" / "quarantine.jsonl"
    n = len([l for l in qp.read_text(encoding="utf-8").splitlines() if l])
    print("quarantine.jsonl lines after 3 zero-yield all-quarantined runs:", n)
    print("needs_harvest:", db.needs_harvest("org/q", "python", "shaA", "2026-01-01"))
    db.close()