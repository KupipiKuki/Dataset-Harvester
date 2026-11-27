"""QAQC R-2 iter1 addendum probe: purge-policy edges + sha sentinel.

  (p1) pre-row-loop failure (LOAD_ERROR) on a re-harvest must NOT purge the
       last good version (v1 content survives a failed v2 attempt)
  (p2) an all-stale version bump DOES purge (documented policy) -> v1 corpus rows
       disappear even though the dataset recorded HARVESTED_EMPTY
  (p3) upstream sha None -> sentinel staging key + non-empty record sha
"""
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
STALE = "def legacy(df):\n    return list(df.iteritems())"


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


def run(cfg, db, streams, items, loader=None):
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(QA)
    try:
        def default_loader(ds_id, split="train", streaming=True):
            return iter(list(streams[ds_id]))

        return gh.harvest_category(
            "python", {"search_query": "q", "modality": "text"}, cfg, API(items), db,
            dataset_loader=loader or default_loader,
        )
    finally:
        gh.ask_gemma_schema_map = orig


def materialized(out):
    recs = []
    for side in ("train", "eval"):
        p = Path(out) / f"{side}.jsonl"
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    recs.append(__import__("json").loads(line))
    return recs


def staging(out):
    base = Path(out) / "staging"
    return sorted(p.name for p in base.glob("*.jsonl")) if base.exists() else []


tmp = Path(tempfile.mkdtemp(prefix="r2edge_", dir=str(Path(tempfile.gettempdir()))))
cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.0,
       "output_dir": str(tmp / "out"), "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"}}
out = tmp / "out" / "python"
db = gh.HarvesterStateDB(str(tmp / "s.db"))

# ---- p1: v1 good, v2 loader raises
run(cfg, db, {"org/p": [{"prompt": "p", "solution": CODE_A}]}, [DS("org/p", "sha1")])
v1_corpus = [r["full_code"] for r in materialized(out)]


def boom(ds_id, split="train", streaming=True):
    raise RuntimeError("gated 401")


run(cfg, db, {"org/p": []}, [DS("org/p", "sha2", "2026-02-01")], loader=boom)
print(f"p1 after failed v2: staging={staging(out)} corpus_v1_survives={[r['full_code'][:14] for r in materialized(out)]}")
print(f"p1 db status={db.dataset_row('org/p', 'python')['status']} sha={db.dataset_row('org/p', 'python')['sha']}")

# ---- p2: v2 with only stale rows -> purge fires
run(cfg, db, {"org/p": [{"prompt": "p", "solution": STALE}]}, [DS("org/p", "sha3", "2026-03-01")])
row = db.dataset_row("org/p", "python")
print(f"p2 all-stale v3: status={row['status']} saved={row['records_saved']} staging={staging(out)} "
      f"corpus={[r['full_code'][:14] for r in materialized(out)]}")

# ---- p3: sha None sentinel
db2 = gh.HarvesterStateDB(str(tmp / "s2.db"))
cfg2 = dict(cfg, output_dir=str(tmp / "out2"))
run(cfg2, db2, {"org/n": [{"prompt": "p", "solution": CODE_B}]}, [DS("org/n", None)])
recs = materialized(tmp / "out2" / "python")
print(f"p3 sha=None: staging={staging(tmp / 'out2' / 'python')} record_sha={[r.get('sha') for r in recs]}")
# then a real sha arrives -> sentinel purged
run(cfg2, db2, {"org/n": [{"prompt": "p", "solution": CODE_B}]}, [DS("org/n", "realSha", "2026-02-01")])
print(f"p3 after real sha: staging={staging(tmp / 'out2' / 'python')} record_sha={[r.get('sha') for r in materialized(tmp / 'out2' / 'python')]}")
db2.close()
db.close()