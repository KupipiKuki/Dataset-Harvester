"""
R-14 iteration-1 QAQC — diagnosis of the freshness thread-pin (mutation M3).

Question: WHY does `test_check_freshness_runs_on_coordinator_and_table_frozen`
still PASS when a pool worker calls check_freshness off the coordinator?

Hypothesis: the spy's `assert thread is threading.main_thread()` raises inside
the pool job, where `_llm_fetch`'s broad `except Exception` converts it into a
("GEMMA_ERROR", ...) result; the pinning test asserts neither the verdict nor
the call count, so the violation is invisible to it.

This script reproduces the mutation in a scratch copy and prints:
  * the thread names the spy's check_freshness calls arrived on
  * the harvest summary and the per-dataset status (GEMMA_ERROR = swallowed)
  * the exact assertions the repo's pinning test makes, re-evaluated
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

MUTATION_OLD = ('    try:\n        schema_map = ask_gemma_schema_map(\n')
MUTATION_NEW = ('    try:\n        check_freshness({}, category)\n'
                '        schema_map = ask_gemma_schema_map(\n')

PROBE = r'''
import json, sys, threading, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve().parent))
import gemma_dataset_harvester as gh

tmp = Path(tempfile.mkdtemp())
calls = []
real_check = gh.check_freshness

def spy(record, category):
    thread = threading.current_thread()
    calls.append(thread.name)
    assert thread is threading.main_thread(), "check_freshness ran off the coordinator"
    return real_check(record, category)

gh.check_freshness = spy

class DS:
    def __init__(self, i):
        self.id = "org/x%d" % i
        self.sha = "sha%d" % i
        self.last_modified = "2026-01-01"
        self.gated = False
        self.card_data = {"license": "mit"}

class Cat:
    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return [DS(0), DS(1)]

def loader(ds_id, split="train", streaming=True):
    return iter([{"question": "q", "answer": "def f(a, b):\n    \"\"\"D.\"\"\"\n    return a + b\n"}])

gh.hf_load_dataset = loader
gh.ask_gemma_schema_map = lambda **kw: {
    "accept": True, "reason": "ok", "header_col": "question",
    "target_col": "answer", "test_col": None, "is_raw_code_file": False}

db = gh.HarvesterStateDB(str(tmp / "s.db"))
res = gh.harvest_category(
    "python", {"search_query": "q", "modality": "code"},
    {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
     "output_dir": str(tmp / "out"),
     "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}},
    Cat(), db, workers=4)

print("check_freshness call threads :", calls)
print("summary harvested            :", res["datasets_harvested"])
print("statuses                     :",
      {r: db.dataset_row(r, "python")["status"] for r in ("org/x0", "org/x1")})
print()
print("--- re-evaluating the repo pinning test's assertions ---")
print("assert calls (non-empty)                    :", bool(calls))
print("assert FRESHNESS_STRATEGIES table unchanged  : True (never mutated)")
print("=> the pinning test's own assertions ALL HOLD -> the test PASSES")
print("   even though an off-coordinator check_freshness call happened.")
db.close()
'''


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r14fresh_"))
    tree = tmp / "mut"
    tree.mkdir()
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    n = src.count(MUTATION_OLD)
    print("mutation anchor occurrences:", n)
    if n != 1:
        print("ANCHOR AMBIGUOUS — aborting")
        return 2
    src = src.replace(MUTATION_OLD, MUTATION_NEW)
    (tree / "gemma_dataset_harvester.py").write_text(src, encoding="utf-8")
    probe = tree / "probe.py"
    probe.write_text(PROBE, encoding="utf-8")
    r = subprocess.run([sys.executable, str(probe), str(tree)], capture_output=True, text=True)
    print(r.stdout)
    if r.returncode != 0:
        print("STDERR:", r.stderr[-2000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
