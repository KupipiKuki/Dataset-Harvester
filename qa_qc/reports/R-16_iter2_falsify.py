"""R-16 iteration 2 — QAQC falsification (handoff §5.2).

The R-16 test file is untracked, so a base worktree does not contain it.
Copy tests/test_remediation_r16.py AND tests/conftest.py into a worktree at
the base commit c652532 and run them against the UNMODIFIED pre-R-16 module.

Demonstrated falsification = pytest exit 1 (tests ran and failed/errored)
with >= 6 granular failed/errored test ids traceable to missing R-16
behaviour (unknown CLI flag, missing status, AttributeError/KeyError).
A module-import failure or a whole-file COLLECTION error (pytest exit 2/5,
zero tests ran) is NOT falsification -> this script exits 1 (check FAIL).

Uses git worktree (never git stash on a dirty tree). Cleans up fully,
including the Windows .git/worktrees admin dir retry. UTF-8 / LF.
Run: python qa_qc/reports/R-16_iter2_falsify.py
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "c652532"
PY = sys.executable


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


def main() -> int:
    wt = Path(tempfile.gettempdir()) / f"r16-iter2-falsify-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    add = git("worktree", "add", "--detach", str(wt), BASE)
    if add.returncode != 0:
        print(f"FALSIFY: FAIL — worktree add failed: {add.stderr.strip()}")
        return 1
    print(f"# worktree: {wt} at {BASE}")
    try:
        tests_dir = wt / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "tests" / "test_remediation_r16.py", tests_dir / "test_remediation_r16.py")
        shutil.copyfile(ROOT / "tests" / "conftest.py", tests_dir / "conftest.py")

        proc = subprocess.run(
            [PY, "-m", "pytest", "tests/test_remediation_r16.py", "-q", "-rA", "--import-mode=importlib",
             "-p", "no:cacheprovider"],
            cwd=str(wt), capture_output=True, text=True, timeout=600,
        )
        out = proc.stdout + "\n--- stderr ---\n" + proc.stderr
        print(out)
        rc = proc.returncode

        # Granular result ids from the -rA short summary.
        failed_ids = re.findall(r"^FAILED (tests/\S+)", out, re.MULTILINE)
        error_ids = re.findall(r"^ERROR (tests/\S+)", out, re.MULTILINE)
        # Summary counts, e.g. "12 failed, 3 passed, 15 errors in 4.2s"
        m_failed = re.search(r"(\d+) failed", out)
        m_passed = re.search(r"(\d+) passed", out)
        m_error = re.search(r"(\d+) error", out)
        n_failed = int(m_failed.group(1)) if m_failed else len(failed_ids)
        n_passed = int(m_passed.group(1)) if m_passed else 0
        n_error = int(m_error.group(1)) if m_error else len(error_ids)
        granular = n_failed + n_error

        collection_failure = rc in (2, 3, 4, 5) or (granular == 0 and n_passed == 0)
        import_failure = bool(re.search(r"(ModuleNotFoundError|ImportError).*gemma_dataset_harvester", out))

        print("\n# ---- falsification verdict ----")
        print(f"# pytest exit: {rc}")
        print(f"# counts: {n_passed} passed / {n_failed} failed / {n_error} error")
        print(f"# granular failed+error ids: {granular}")
        for tid in (failed_ids + error_ids)[:12]:
            print(f"#   {tid}")

        if collection_failure or import_failure:
            print("FALSIFY: FAIL — module import / whole-file collection error, NOT granular falsification")
            return 1
        if rc != 0 and granular >= 6:
            print(f"FALSIFY: PASS — {granular} granular failures/errors at {BASE} (>= 6 required)")
            return 0
        print(f"FALSIFY: FAIL — expected non-zero exit with >= 6 granular failures; got exit {rc}, {granular}")
        return 1
    finally:
        rem = git("worktree", "remove", "--force", str(wt))
        if rem.returncode != 0:
            shutil.rmtree(wt, ignore_errors=True)
            git("worktree", "prune")
            admin = ROOT / ".git" / "worktrees" / wt.name
            for _ in range(6):
                if not admin.exists():
                    break
                shutil.rmtree(admin, ignore_errors=True)
                time.sleep(0.4)
        print(f"# worktree removed: {not wt.exists()}")


if __name__ == "__main__":
    raise SystemExit(main())
