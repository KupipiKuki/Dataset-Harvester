"""QAQC R-2 iter1 focused reproduction: staging-filename sanitization collision.

Two VALID HuggingFace dataset ids that differ only in where the '_' sits:
    "org_a/model"  -> sanitized "org_a_model"
    "org/a_model"  -> sanitized "org_a_model"
Per-(dataset, sha) staging is therefore not per-dataset: the superseded-staging
purge of one dataset deletes the other dataset's current staging file.
"""
import hashlib
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh

QA = {"accept": True, "reason": "r", "header_col": "prompt", "target_col": "solution",
      "test_col": None, "is_raw_code_file": False}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
ID_A = "org_a/model"   # valid HF id: namespace org_a, name model
ID_B = "org/a_model"   # valid HF id: namespace org, name a_model


@dataclass
class DS:
    id: str
    sha: Optional[str]
    last_modified: str = "2026-01-01"
    gated: bool = False


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


def files(out_dir):
    base = Path(out_dir) / "staging"
    return sorted(p.name for p in base.glob("*.jsonl")) if base.exists() else []


def corpus(out_dir):
    recs = []
    for side in ("train", "eval"):
        p = Path(out_dir) / f"{side}.jsonl"
        if p.exists():
            recs += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return recs


def show(tag, out_dir, db):
    rows = db.conn.execute("SELECT dataset_id, sha, status, records_saved FROM harvested_datasets ORDER BY dataset_id").fetchall()
    print(f"  {tag}: staging={files(out_dir)} corpus={[r['full_code'][:12] for r in corpus(out_dir)]} db={rows}")


tmp = Path(tempfile.mkdtemp(prefix="r2coll_", dir=str(Path(tempfile.gettempdir()))))
cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.0,
       "output_dir": str(tmp / "out"), "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"}}
gh.ask_gemma_schema_map = lambda **kw: dict(QA)
db = gh.HarvesterStateDB(str(tmp / "s.db"))
out = tmp / "out" / "python"

print(f"sanitize({ID_A!r}) = {gh._sanitize_dataset_id(ID_A)!r}")
print(f"sanitize({ID_B!r}) = {gh._sanitize_dataset_id(ID_B)!r}")
print(f"collision = {gh._sanitize_dataset_id(ID_A) == gh._sanitize_dataset_id(ID_B)}")
print(f"staging_path(A) == staging_path(B) = {gh._corpus_staging_path(out, ID_A, 'shaA') == gh._corpus_staging_path(out, ID_B, 'shaB').with_name(gh._sanitize_dataset_id(ID_B) + '@shaA.jsonl')}")

streams = {ID_A: [{"prompt": "p", "solution": CODE_A}], ID_B: [{"prompt": "p", "solution": CODE_B}]}
items = [DS(ID_A, "shaA"), DS(ID_B, "shaB")]

# Run 1: both datasets harvested in one category pass (A first, then B)
gh.harvest_category("python", {"search_query": "q", "modality": "text"}, cfg, API(items), db,
                    dataset_loader=lambda i, split="train", streaming=True: iter(list(streams[i])))
print("\nAfter run 1 (A then B):")
show("run1", out, db)

# Run 1b: re-harvest A at a NEW sha (normal upstream update)
streams[ID_A] = [{"prompt": "p", "solution": CODE_A + "\n# v2"}]
gh.harvest_category("python", {"search_query": "q", "modality": "text"}, cfg,
                    API([DS(ID_A, "shaA2"), DS(ID_B, "shaB")]), db,
                    dataset_loader=lambda i, split="train", streaming=True: iter(list(streams[i])))
print("\nAfter run 2 (A sha-bumped; B unchanged and skipped by needs_harvest):")
show("run2", out, db)

codes = {hashlib.sha256(r["full_code"].encode()).hexdigest() for r in corpus(out)}
print(f"\nB's content still materialized: {hashlib.sha256(CODE_B.encode()).hexdigest() in codes}")
print(f"B needs_harvest (unchanged sha): {db.needs_harvest(ID_B, 'python', 'shaB', '2026-01-01')}")
row_b = db.dataset_row(ID_B, "python")
print(f"B DB row: status={row_b['status']} sha={row_b['sha']} records_saved={row_b['records_saved']}")
db.close()