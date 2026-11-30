"""Diagnostic for the two probe checks that failed in LIVE-4_iter1_shape_probe.py:
  (a) the ZERO-candidates console line (my probe never installed the console
      handler -> the message went to my capture handler only), and
  (b) the harvested_empty counter difference between the NEW module and the
      BASE module on the non-empty path (the base module was NOT given the
      canned LLM double -> it called the real ask_gemma_schema_map).
Prints the FULL summaries of both runs plus the recorded dataset statuses.
"""
import importlib.util
import io
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _ItemsAPI:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


VALID_MAP = {
    "accept": True, "reason": "raw python source", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": True,
}
CODE = "def add(a, b):\n    \"\"\"Add.\"\"\"\n    return a + b\n"


def _cfg(tmp: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1",
                      "api_key": "local"},
    }


def _load_base_module(tmp: Path):
    blob = subprocess.run(["git", "show", "5412a79:gemma_dataset_harvester.py"],
                          cwd=ROOT, capture_output=True, check=True).stdout
    path = tmp / "base_gemma_dataset_harvester.py"
    path.write_bytes(blob)
    spec = importlib.util.spec_from_file_location("base_gh_live4", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["base_gh_live4"] = mod
    spec.loader.exec_module(mod)
    return mod


print("HAS_FRESHNESS_AUDITOR (new module):", gh.HAS_FRESHNESS_AUDITOR)

with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    base = _load_base_module(tmp)
    print("HAS_FRESHNESS_AUDITOR (base module):", base.HAS_FRESHNESS_AUDITOR)

    # BOTH modules get the canned LLM double this time.
    for mod in (gh, base):
        mod.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)

    def _run(mod, tag):
        db = mod.HarvesterStateDB(str(tmp / f"state-{tag}.db"))
        try:
            with redirect_stdout(io.StringIO()):
                res = mod.harvest_category(
                    "python", {"search_query": "q", "modality": "code"},
                    _cfg(tmp, tag), _ItemsAPI([_DS("org/a", "sha1", "2026-01-01")]), db,
                    dataset_loader=lambda ds_id, split="train", streaming=True:
                    iter([{"content": CODE}]),
                )
            rows = db.conn.execute(
                "SELECT * FROM harvested_datasets").fetchall()
            return res, rows
        finally:
            db.close()

    res_new, rows_new = _run(gh, "x-new")
    res_base, rows_base = _run(base, "x-base")

    print("\nNEW summary:")
    for k in sorted(res_new):
        print(f"   {k} = {res_new[k]!r}")
    print("NEW rows:", rows_new)
    print("\nBASE summary:")
    for k in sorted(res_base):
        print(f"   {k} = {res_base[k]!r}")
    print("BASE rows:", rows_base)

    print("\nkey sets equal:", set(res_new) == set(res_base))
    print("new-only keys:", sorted(set(res_new) - set(res_base)))
    print("base-only keys:", sorted(set(res_base) - set(res_new)))
    diff = {k: (res_base.get(k), res_new.get(k)) for k in res_base
            if res_base.get(k) != res_new.get(k)}
    print("VALUE DIFFS (base -> new):", diff)

    # --- console-line check, done correctly: install the console handler
    # INSIDE the redirected stdout so it binds to the capture buffer.
    gh._configure_console_logging()
    buf = io.StringIO()
    db = gh.HarvesterStateDB(str(tmp / "state-y.db"))
    with redirect_stdout(buf):
        gh._configure_console_logging()   # rebinds to the redirected buffer
        gh.harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            _cfg(tmp, "y"), _ItemsAPI([_DS("org/a", "sha1", "2026-01-01")]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True:
            iter([{"content": CODE}]),
        )
    db.close()
    print("\nconsole output of a NON-empty run:", repr(buf.getvalue()))

    buf2 = io.StringIO()
    db2 = gh.HarvesterStateDB(str(tmp / "state-z.db"))

    class _Zero:
        def list_datasets(self, search=None, sort=None, limit=None, expand=None):
            return []

    with redirect_stdout(buf2):
        gh._configure_console_logging()
        gh.harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            _cfg(tmp, "z"), _Zero(), db2,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
        )
    db2.close()
    lines = buf2.getvalue().splitlines()
    zero_lines = [l for l in lines if "ZERO candidates" in l]
    print("console output of the ZERO run, all lines:")
    for l in lines:
        print("   ", repr(l))
    print("ZERO-candidates lines:", len(zero_lines), zero_lines)
