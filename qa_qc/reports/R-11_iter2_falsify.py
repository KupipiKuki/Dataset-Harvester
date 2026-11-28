"""
R-11 iter-2 QAQC: falsification of the iter-2 test file against the
reconstructed ITER-1 module tree.

Builds a scratch tree OUTSIDE the repository:
  <scratch>/gemma_dataset_harvester.py   <- reconstructed iter-1 module
  <scratch>/tests/test_remediation_r11.py<- the CURRENT (iter-2) test file
and runs pytest there.

Expectation (reconciled arithmetic):
  84 iter-1 tests + 16 iter-2 new tests = 100
  20 failures on the iter-1 tree:
      12  F1 non-string key  (4 levels x {42, False, None})
       1  F1 run()-level escape
       3  F2 (apply-drops-stale / verifierless-snapshot / run-level removed-category)
       4  the 4 iter-1 unknown-key tests whose `match=` pattern was
          re-formatted for the repr'd key (must fail with
          "Regex pattern did not match", proving the repr format is pinned)
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRATCH = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter2_falsify")


def main():
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH, ignore_errors=True)
    (SCRATCH / "tests").mkdir(parents=True, exist_ok=True)

    iter1_mod = REPO / "qa_qc" / "reports" / "R-11_iter2_iter1_module.py.txt"
    shutil.copy2(iter1_mod, SCRATCH / "gemma_dataset_harvester.py")
    shutil.copy2(REPO / "tests" / "test_remediation_r11.py", SCRATCH / "tests" / "test_remediation_r11.py")
    # the shipped yaml is needed by the shipped-yaml pins (it is a
    # READ-ONLY copy of the repo file; the repo file is never modified)
    shutil.copy2(REPO / "categories.yaml", SCRATCH / "categories.yaml")

    # sanity: the reconstructed iter-1 module must compile and must carry
    # the ITER-1 (defective) code at both F1 and F2 sites.
    src = (SCRATCH / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    compile(src, "iter1_module", "exec")
    checks = {
        "F1 defect present (raw join)": 'listed = ", ".join(sorted(extra, key=repr))' in src,
        "F1 signature is the iter-1 one": "extra: Iterable[str]" in src,
        "F2 defect present (pop/restore)": "FRESHNESS_STRATEGIES.pop(cat, None)" in src,
        "F2 reset absent": "FRESHNESS_STRATEGIES.clear()" not in src,
    }
    print("RECONSTRUCTION SANITY")
    for k, v in checks.items():
        print("  [%s] %s" % ("OK " if v else "BAD", k))
    if not all(checks.values()):
        print("ABORT: reconstructed iter-1 module is not the iter-1 module")
        return 2

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r11.py", "-q", "--tb=line", "-p", "no:cacheprovider"],
        cwd=SCRATCH, capture_output=True, text=True, env=env,
    )
    out = proc.stdout + proc.stderr
    (REPO / "qa_qc" / "reports" / "R-11_iter2_falsify_out.txt").write_text(out, encoding="utf-8")
    print("=" * 72)
    print(out[-8000:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
