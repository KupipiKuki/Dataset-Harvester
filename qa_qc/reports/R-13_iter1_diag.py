"""QAQC probe: diff the schema_json recorded via the LLM path vs the cache path."""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"O:\Data\Programming\Github\Dataset Harvester")
import gemma_dataset_harvester as gh

TMP = Path(r"C:\Users\jmc53\AppData\Local\Temp\r13qaqc_diag")
TMP.mkdir(parents=True, exist_ok=True)

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    total = a + b\n    return total\n"
ACCEPT_MAP = {"accept": True, "reason": "raw python source", "header_col": None,
              "target_col": "content", "test_col": None, "is_raw_code_file": True}


class _DS:
    def __init__(self, i, s, m):
        self.id, self.sha, self.last_modified, self.gated, self.card_data = i, s, m, False, None


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


def run(tag, use_cache):
    db = gh.HarvesterStateDB(str(TMP / f"{tag}.db"))
    items = [_DS("org/a", "sha1", "2026-01-01")]
    gh.ask_gemma_schema_map = lambda **kw: dict(ACCEPT_MAP)
    cfg = {"top_k": 5, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
           "output_dir": str(TMP / f"out-{tag}"),
           "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
    gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                        _API(items), db,
                        dataset_loader=lambda ds_id, split="train", streaming=True:
                        iter([{"content": CODE_A}]))
    if use_cache:
        items[0] = _DS("org/a", "sha2", "2026-02-01")
        gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                            _API(items), db,
                            dataset_loader=lambda ds_id, split="train", streaming=True:
                            iter([{"content": CODE_A}]))
    row = db.dataset_row("org/a", "python")
    payload = json.loads(row["schema_json"])
    db.close()
    return row["status"], payload


s1, p1 = run("llm", False)
s2, p2 = run("cache", True)
print("LLM  status:", s1)
print("LLM  payload:", json.dumps(p1, indent=1, sort_keys=True))
print("CACHE status:", s2)
print("CACHE payload:", json.dumps(p2, indent=1, sort_keys=True))
keys = set(p1) | set(p2)
print("DIFF:")
for k in sorted(keys):
    if p1.get(k, "<absent>") != p2.get(k, "<absent>"):
        print(f"   {k}: llm={p1.get(k,'<absent>')!r}  cache={p2.get(k,'<absent>')!r}")
