"""QAQC debug: why did build_export_gate_report return all_resolved=False on a
real pinned Kaggle harvest? Prints the full gate report."""
import csv
import io
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(r"C:\Git\Dataset Harvester")
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, KaggleSource

HANDLE = "acme/code-pins"
QID = "kaggle:" + HANDLE
QA = {"accept": True, "reason": "pairs", "header_col": "prompt",
      "target_col": "solution", "test_col": None, "is_raw_code_file": False}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'


def csvb(*codes):
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(["prompt", "solution"])
    for i, c in enumerate(codes):
        w.writerow([f"implement {i}", c])
    return b.getvalue()


class Hub:
    def __init__(s, root, files):
        s.root = Path(root)
        s.files = files
        s.calls = []

    def __call__(s, h, f):
        s.calls.append((h, f))
        o, sl, _, v = h.split("/")
        k = (f"{o}/{sl}", int(v), f)
        p = s.root / f"{o}__{sl}" / f"v{v}" / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(s.files[k], encoding="utf-8", newline="")
        return p


root = Path(tempfile.mkdtemp(prefix="k2gatedbg_", dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))
gh.ask_gemma_schema_map = lambda **kw: dict(QA)
db = HarvesterStateDB(str(root / "st.db"))
c = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
     "output_dir": str(root / "out"), "state_db": str(root / "st.db"),
     "license_allowlist": ["cc0-*", "mit"], "license_missing_policy": "allow",
     "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"}}
hub = Hub(root / "hub", {(HANDLE, 3, "data.csv"): csvb(CODE_A, CODE_B)})
src = KaggleSource([{"dataset": HANDLE, "version": 3, "file": "data.csv", "license": "CC0-1.0"}],
                   cache_dir=str(root / "cache"), downloader=hub)
summary = gh.harvest_category("python", {"search_query": "x", "modality": "code"}, c,
                              object(), db, dataset_loader=lambda *a, **k: iter(()), source=src)
out = Path(c["output_dir"]) / "python"
rep, ok = gh.build_export_gate_report(out, db, ["python"], ["cc0-*"])
print("summary:", json.dumps(summary)[:300])
print("all_resolved:", ok)
print(json.dumps(rep, indent=1, default=str)[:4000])
