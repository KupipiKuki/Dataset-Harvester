"""
R-14 iteration-1 QAQC — FALSIFICATION: the new tests/test_remediation_r14.py
must FAIL against the pre-R-14 source (HEAD 2ce1cf4).

Method (worktree, never `git stash` on a dirty tree):
  git worktree add <scratch> 2ce1cf4
  copy tests/test_remediation_r14.py into it
  pytest tests/test_remediation_r14.py -q
  git worktree remove <scratch>

Expected: the non-fence tests FAIL (API absence / behaviour absence) and the
two declared FENCE tests may pass on both sides.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BASE = "2ce1cf4"


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r14fals_"))
    wt = tmp / "wt"
    print(f"scratch: {tmp}")
    r = subprocess.run(["git", "worktree", "add", "--detach", str(wt), BASE],
                       cwd=str(REPO), capture_output=True, text=True)
    print("worktree add rc=", r.returncode, r.stdout.strip(), r.stderr.strip())
    if r.returncode != 0:
        return 2
    try:
        shutil.copy2(REPO / "tests" / "test_remediation_r14.py", wt / "tests" / "test_remediation_r14.py")
        # the frozen HEAD tree has no __pycache__ of the new module
        p = subprocess.run([sys.executable, "-m", "pytest", "tests/test_remediation_r14.py",
                            "-q", "--no-header", "-p", "no:cacheprovider", "-rf"],
                           cwd=str(wt), capture_output=True, text=True)
        out = p.stdout
        print(out[-8000:])
        print("PYTEST RC:", p.returncode)
        # summarise
        passed = [ln for ln in out.splitlines() if ln.startswith("PASSED")]
        failed = [ln for ln in out.splitlines() if ln.startswith("FAILED")]
        short = out.splitlines()[-1] if out.splitlines() else ""
        print("SUMMARY LINE:", short)
        for ln in failed:
            print("FAILED:", ln)
        # which tests PASSED (expected: the 2 declared fences)
        print("")
        print("--- collected/passed detail ---")
        p2 = subprocess.run([sys.executable, "-m", "pytest", "tests/test_remediation_r14.py",
                             "-v", "--no-header", "-p", "no:cacheprovider"],
                            cwd=str(wt), capture_output=True, text=True)
        for ln in p2.stdout.splitlines():
            if " PASSED" in ln or " FAILED" in ln or " ERROR" in ln:
                print(ln.strip())
        ok = p.returncode != 0
        print("")
        print("FALSIFICATION:", "PASS (the new tests fail on the pre-R-14 source)"
              if ok else "FAIL (the new tests PASS on the pre-R-14 source)")
        return 0 if ok else 1
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)],
                       cwd=str(REPO), capture_output=True, text=True)
        subprocess.run(["git", "worktree", "prune"], cwd=str(REPO), capture_output=True, text=True)


if __name__ == "__main__":
    raise SystemExit(main())
