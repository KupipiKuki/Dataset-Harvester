"""
R-14 iteration-1 QAQC — is the state-DB ROW ORDER identical between the
serial and parallel legs?  (The repo's determinism test compares the DB with
`sorted(repr(row) ...)`, i.e. ORDER-INSENSITIVE; the coder's report claims
"fully byte-identical incl. ordering".)

This probe prints the RAW (rowid) order of harvested_datasets for a serial
and a parallel run of the same mixed catalog.
"""
import contextlib
import io
import sqlite3
import sys
import tempfile
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402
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
        return [DS(0), DS(1), DS(2)]


def llm(**kw):
    ds = kw.get("dataset_id")
    if ds == "org/x1":
        return {"accept": False, "reason": "no", "header_col": None, "target_col": None,
                "test_col": None, "is_raw_code_file": False}
    if ds == "org/x2":
        raise RuntimeError("gemma down")
    return {"accept": True, "reason": "ok", "header_col": "question",
            "target_col": "answer", "test_col": None, "is_raw_code_file": False}


def run(tag, workers):
    tmp = Path(tempfile.mkdtemp())
    cfg = {"harvester": {"top_k": 3, "max_samples_per_dataset": 50,
                         "eval_holdout_ratio": 0.25, "output_dir": str(tmp / "out"),
                         "state_db": str(tmp / "s.db"),
                         "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1",
                                       "api_key": "k"}},
           "categories": {"python": {"search_query": "q", "modality": "code", "seq_len": 256,
                                     "verifier": "python_ast_exec"}}}
    p = tmp / "c.yaml"
    p.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    gh.HfApi = lambda: Cat()
    gh.hf_load_dataset = lambda ds_id, split="train", streaming=True: iter(
        [{"question": "q", "answer": "def f(a,b):\n    \"\"\"D.\"\"\"\n    return a+b\n"}])
    gh.ask_gemma_schema_map = llm
    with contextlib.redirect_stdout(io.StringIO()):
        gh.run(["--config", str(p), "--workers", str(workers)])
    conn = sqlite3.connect(str(tmp / "s.db"))
    rows = conn.execute("SELECT dataset_id, status FROM harvested_datasets").fetchall()
    conn.close()
    return rows


print("serial   (workers=1) raw DB row order:", run("s", 1))
print("parallel (workers=4) raw DB row order:", run("p", 4))
