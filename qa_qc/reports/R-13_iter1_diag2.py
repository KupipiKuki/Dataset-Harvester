"""QAQC diag: why did the pre-fix harvest record HARVESTED_EMPTY?"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, r"C:\Users\jmc53\AppData\Local\Temp\opencode\R13_scratch")
import gemma_dataset_harvester as gh

TMP = Path(tempfile.mkdtemp())
CODE = 'def f(x):\n    """Doc."""\n    return x + 1\n'


class _DS:
    def __init__(self, i, sh, m):
        self.id, self.sha, self.last_modified, self.gated, self.card_data = i, sh, m, False, None


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


cfg = {"top_k": 5, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
       "output_dir": str(TMP / "out"),
       "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
db = gh.HarvesterStateDB(str(TMP / "s.db"))
gh.ask_gemma_schema_map = lambda **kw: {
    "accept": True, "reason": "ok", "header_col": None, "target_col": "content",
    "test_col": None, "is_raw_code_file": True}
res = gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                          _API([_DS("org/legacy", "shaL", "2026-01-01")]), db,
                          dataset_loader=lambda ds_id, split="train", streaming=True:
                          iter([{"content": CODE}]))
print(json.dumps(res, indent=1, default=str))
print("SLICE:", gh.slice_python_functions(CODE))
print("ROW:", db.dataset_row("org/legacy", "python"))
