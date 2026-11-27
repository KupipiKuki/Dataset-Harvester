"""QAQC R-4 iter1 side probe: fate of an all-duplicate (healthy) dataset under R-3's zero-yield guard."""
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh


@dataclass
class DS:
    id: str
    sha: str = "sa"
    last_modified: str = "2026-01-01"
    gated: bool = False


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


QA = {"accept": True, "reason": "r", "header_col": "prompt", "target_col": "solution",
      "test_col": None, "is_raw_code_file": False}
C = "def add(a,b):\n    return a+b"

tmp = Path(tempfile.mkdtemp(prefix="r4i_"))
db = gh.HarvesterStateDB(str(tmp / "s.db"))
cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
       "output_dir": str(tmp / "out"), "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"}}
gh.ask_gemma_schema_map = lambda **kw: dict(QA)
items = [DS("org/owner"), DS("org/mirror")]
streams = {"org/owner": [{"prompt": "p", "solution": C}], "org/mirror": [{"prompt": "p", "solution": C}]}

for n in range(1, 5):
    r = gh.harvest_category(
        "python", {"search_query": "q", "modality": "text"}, cfg, API(items), db,
        dataset_loader=lambda i, split="train", streaming=True: iter(list(streams[i])),
    )
    rows = db.conn.execute(
        "SELECT dataset_id, status, records_saved, attempts FROM harvested_datasets ORDER BY dataset_id"
    ).fetchall()
    print(
        f"run {n}: rows={rows} mirror_needs_harvest={db.needs_harvest('org/mirror', 'python', 'sa', '2026-01-01')} "
        f"duplicates_skipped={r['duplicates_skipped']}"
    )
db.close()