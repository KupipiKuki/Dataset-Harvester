"""
R-14 iteration-1 QAQC — RUN_PARALLEL_SETTINGS seam behaviour (gate 4-iv).

Questions
  Q1  Is the seam a SINGLE writer?  (run() must be the only writer.)
  Q2  What is the seam's value for a DIRECT library caller of
      harvest_category/fetch_top_datasets that omits `workers`?
      - before any run() in the process
      - AFTER a run(--workers 4) in the same process
  Q3  Is the seam sticky across run() invocations?
  Q4  Can two concurrent run() calls in one process race on the seam?
"""

import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402


class DS:
    def __init__(self, i):
        self.id = "org/x%d" % i
        self.sha = "sha%d" % i
        self.last_modified = "2026-01-01"
        self.gated = False
        self.card_data = {"license": "mit"}


class Cat:
    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return [DS(0)]


def main() -> int:
    print("Q2a seam before any run():", dict(gh.RUN_PARALLEL_SETTINGS))
    pools = []
    real_pool = gh.ThreadPoolExecutor

    class Counting(real_pool):
        def __init__(self, max_workers=1, *a, **kw):
            pools.append(max_workers)
            super().__init__(max_workers, *a, **kw)

    gh.ThreadPoolExecutor = Counting
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(
        [{"question": "q", "answer": "def f(a,b):\n    \"\"\"D.\"\"\"\n    return a+b\n"}])
    gh.ask_gemma_schema_map = lambda **kw: {
        "accept": True, "reason": "ok", "header_col": "question",
        "target_col": "answer", "test_col": None, "is_raw_code_file": False}
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
           "output_dir": str(tmp / "out"),
           "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}

    pools.clear()
    gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg, Cat(), db)
    print("Q2b direct harvest_category(workers omitted) BEFORE any run(): "
          f"pools created = {len(pools)}  (seam workers="
          f"{gh.RUN_PARALLEL_SETTINGS['workers']})")

    # now simulate what run() does (the module's own writer)
    gh.RUN_PARALLEL_SETTINGS["workers"] = 4
    gh.RUN_PARALLEL_SETTINGS["llm_timeout"] = 12.5
    pools.clear()
    db2 = gh.HarvesterStateDB(str(tmp / "s2.db"))
    gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg, Cat(), db2)
    print("Q2c direct harvest_category(workers omitted) AFTER a run(--workers 4): "
          f"pools created = {len(pools)}  (seam workers="
          f"{gh.RUN_PARALLEL_SETTINGS['workers']})")

    # Q4: concurrent run() calls race on the process-global seam
    import yaml
    conf = {"harvester": {"top_k": 5, "max_samples_per_dataset": 50,
                           "eval_holdout_ratio": 0.25, "output_dir": str(tmp / "o1"),
                           "state_db": str(tmp / "s3.db"),
                           "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1",
                                         "api_key": "k"}},
            "categories": {"python": {"search_query": "q", "modality": "code",
                                       "seq_len": 256, "verifier": "python_ast_exec"}}}
    p1 = tmp / "c1.yaml"
    p1.write_text(yaml.safe_dump(conf), encoding="utf-8")
    conf2 = dict(conf)
    conf2["harvester"] = dict(conf["harvester"])
    conf2["harvester"]["output_dir"] = str(tmp / "o2")
    conf2["harvester"]["state_db"] = str(tmp / "s4.db")
    p2 = tmp / "c2.yaml"
    p2.write_text(yaml.safe_dump(conf2), encoding="utf-8")
    gh.HfApi = lambda: Cat()
    seen = []
    orig = gh.harvest_category

    def spy(*a, **kw):
        seen.append(gh.RUN_PARALLEL_SETTINGS["workers"])
        time.sleep(0.05)
        return orig(*a, **kw)

    gh.harvest_category = spy
    res = []
    t1 = threading.Thread(target=lambda: res.append(gh.run(["--config", str(p1), "--workers", "2"])))
    t2 = threading.Thread(target=lambda: res.append(gh.run(["--config", str(p2), "--workers", "8"])))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    gh.harvest_category = orig
    print(f"Q4 two concurrent run() calls: workers observed by harvest_category = {seen} "
          f"(last-writer-wins on the process-global seam)")
    print("   seam value now:", dict(gh.RUN_PARALLEL_SETTINGS))
    gh.ThreadPoolExecutor = real_pool
    db.close()
    db2.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
