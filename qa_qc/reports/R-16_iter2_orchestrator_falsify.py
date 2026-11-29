#!/usr/bin/env python3
"""Orchestrator re-check of R-16 falsification, stricter than the QAQC method.

The QAQC copied the R-16 ``tests/conftest.py`` into the base worktree as the
handoff suggested. That conftest's autouse seam fixture reads
``gh.SCHEMA_CACHE_READS_ENABLED``, which does not exist at the base commit, so
every test errored at *setup* — one root cause repeated 30 times. That proves the
attribute is absent, but not that each test detects its own feature.

This script copies **only** ``tests/test_remediation_r16.py`` and runs it against
the unmodified base module with the base conftest. Import and collection succeed;
each test now fails (or passes) on its own merits.

Exit 0 when at least 6 tests fail at the base commit; 1 otherwise.
"""

from __future__ import annotations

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
    wt = Path(tempfile.gettempdir()) / (
        f"r16-orch-falsify-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}")
    add = git("worktree", "add", "--detach", str(wt), BASE)
    if add.returncode != 0:
        print(f"STRICT_FALSIFY: FAIL - worktree add failed: {add.stderr.strip()}")
        return 1
    print(f"# worktree: {wt} at {BASE}")
    try:
        (wt / "tests").mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "tests" / "test_remediation_r16.py",
                     wt / "tests" / "test_remediation_r16.py")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(
            [PY, "-m", "pytest", "tests/test_remediation_r16.py",
             "-q", "-rA", "--tb=no"],
            cwd=str(wt), capture_output=True, text=True, env=env)
        out = proc.stdout + (("\n--- stderr ---\n" + proc.stderr)
                             if proc.stderr.strip() else "")
        print(out)

        m = re.search(r"(\d+) failed(?:, (\d+) passed)?", out)
        failed = int(m.group(1)) if m else 0
        passed = int(m.group(2)) if m and m.group(2) else 0
        passes = re.findall(r"^PASSED (\S+)", out, re.M)

        print("\n# passing-at-base test ids (regression guards, not feature detectors):")
        for test_id in passes:
            print("  " + test_id)
        print(f"# counts: {passed} passed / {failed} failed")
        print(f"STRICT_FALSIFY: {'PASS' if failed >= 6 else 'FAIL'} — "
              f"{failed} failing test(s) at {BASE} (>= 6 required)")
        return 0 if failed >= 6 else 1
    finally:
        remove = git("worktree", "remove", "--force", str(wt))
        if remove.returncode != 0:
            shutil.rmtree(wt, ignore_errors=True)
            git("worktree", "prune")
            admin = ROOT / ".git" / "worktrees" / wt.name
            for _ in range(8):
                if not admin.exists():
                    break
                shutil.rmtree(admin, ignore_errors=True)
                time.sleep(0.5)
        print(f"# worktree removed: {not wt.exists()}")


if __name__ == "__main__":
    raise SystemExit(main())
