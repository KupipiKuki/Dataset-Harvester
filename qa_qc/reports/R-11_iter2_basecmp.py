"""
R-11 iter-2 QAQC: is the ADJACENT surface (a non-string CATEGORY NAME) a
regression introduced by R-11, or is it pre-existing at 053c96b?

Runs the SAME config against the BASE module (053c96b) and the CURRENT
module in two isolated scratch trees and compares the outcome.

Read-only w.r.t. the repository: the base module is written to a temp dir.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRATCH = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter2_basecmp")

CFG = """harvester:
  top_k: 20
  max_samples_per_dataset: 50
  eval_holdout_ratio: 0.25
  output_dir: {out}
  state_db: {db}
  license_missing_policy: allow
  license_allowlist: [mit]
  local_llm:
    model: m
    base_url: http://127.0.0.1:1/v1
    api_key: k
categories:
  42:
    search_query: q
    modality: code
"""

RUNNER = r'''
import sys, json, traceback
sys.path.insert(0, r"__DIR__")
import gemma_dataset_harvester as gh
out = {}
try:
    gh.validate_config(__import__("yaml").safe_load(open(r"__CFG__", encoding="utf-8").read()))
    out["validate"] = "ACCEPTED"
except Exception as exc:
    out["validate"] = type(exc).__name__ + ": " + str(exc)
try:
    gh.run(["--config", r"__CFG__", "--category", "nope"])
    out["run_unknown_cat"] = "no error"
except Exception as exc:
    out["run_unknown_cat"] = type(exc).__name__ + ": " + str(exc)
print(json.dumps(out, indent=2))
'''


def run_tree(module_src: Path, tag: str) -> dict:
    d = SCRATCH / tag
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(module_src, d / "gemma_dataset_harvester.py")
    cfgp = d / "cfg.yaml"
    cfgp.write_text(CFG.format(out=d / "out", db=d / "s.db"), encoding="utf-8")
    code = RUNNER.replace("__DIR__", str(d)).replace("__CFG__", str(cfgp))
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, "-c", code], cwd=d, capture_output=True,
                       text=True, env=env)
    try:
        return json.loads(p.stdout.strip())
    except Exception:
        return {"raw_stdout": p.stdout[-800:], "stderr": p.stderr[-800:]}


def main():
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH, ignore_errors=True)
    base_mod = SCRATCH / "_base.py"
    base_mod.parent.mkdir(parents=True, exist_ok=True)
    base = subprocess.run(["git", "show", "053c96b:gemma_dataset_harvester.py"],
                          cwd=REPO, capture_output=True, check=True).stdout
    base_mod.write_bytes(base)

    cur = run_tree(REPO / "gemma_dataset_harvester.py", "current")
    old = run_tree(base_mod, "base")

    print("=" * 72)
    print("BASE 053c96b:")
    print(json.dumps(old, indent=2))
    print("=" * 72)
    print("CURRENT (iter-2):")
    print(json.dumps(cur, indent=2))
    print("=" * 72)
    same = (old.get("run_unknown_cat") == cur.get("run_unknown_cat"))
    print("IDENTICAL OUTCOME (base == current)?", same)
    print("=> the adjacent surface is %s" % (
        "PRE-EXISTING at 053c96b (backlog, not an R-11 regression)" if same
        else "CHANGED by R-11 (in scope)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
