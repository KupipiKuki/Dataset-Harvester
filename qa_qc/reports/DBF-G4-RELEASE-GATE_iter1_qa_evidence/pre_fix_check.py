#!/usr/bin/env python
"""Pre-fix regression falsification for DBF-G4-RELEASE-GATE.

Run from the Harvester repo root:
    python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/pre_fix_check.py

Creates disposable git worktrees at the task base commit 82b2e1b:

  * CONTROL: overlay the final working-tree solution (gemma_dataset_harvester.py
    + the new/updated test files) into a worktree at 82b2e1b and run the
    selected regression tests -> all green.
  * PRE-FIX: a second worktree at 82b2e1b overlaid with ONLY the new/updated
    test files (base module unchanged — the pre-fix implementation) -> the
    selected regression tests FAIL behaviorally (SystemExit/AssertionError on
    the missing release levers / pinned action set), not by ImportError,
    SyntaxError or collection error.

Worktrees are removed in a finally; prints PASS/FAIL per check; exits 0 only
if all expectations hold.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "82b2e1b"

RELEASE_SELECTORS = [
    "test_help_documents_both_levers",
    "test_spec_destination_scope_public_refused",
    "test_build_happy_path",
    "test_gate_blocks_split_leak",
    "test_build_filters_unapproved_rows",
]
LEVER_SELECTOR = "test_action_set_pinned"
FORBIDDEN = ("ImportError", "ModuleNotFoundError", "SyntaxError", "IndentationError",
             "collection error", "errors during collection")


def run(argv, cwd=None):
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True)


def run_test(cwd: Path, test_file: str, selector: str) -> tuple[int, str]:
    p = run([sys.executable, "-m", "pytest", test_file, "-q", "-k", selector], cwd=cwd)
    return p.returncode, (p.stdout + p.stderr)


def first_failure_line(out: str) -> str:
    for ln in out.splitlines():
        s = ln.strip()
        if s.startswith("FAILED ") or "SystemExit" in s or "AssertionError" in s or s.startswith("E "):
            return s[:160]
    tail = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return tail[-1][:160] if tail else ""


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))
        print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))

    tmp = Path(tempfile.mkdtemp(prefix="g4_prefix_check_"))
    control_wt = tmp / "control_wt"
    pre_wt = tmp / "pre_wt"
    added: list[Path] = []
    try:
        for wt in (control_wt, pre_wt):
            p = run(["git", "worktree", "add", "--detach", str(wt), BASE])
            if p.returncode != 0:
                check(f"disposable git worktree created at base for {wt.name}", False,
                      (p.stderr or p.stdout).strip()[:120])
                return 1
            added.append(wt)
        check("disposable git worktrees created at base commit", True,
              f"2 worktrees at {BASE}")
        # CONTROL: overlay final solution (module + tests)
        shutil.copy2(REPO / "gemma_dataset_harvester.py", control_wt / "gemma_dataset_harvester.py")
        shutil.copy2(REPO / "tests/test_release_gate.py", control_wt / "tests/test_release_gate.py")
        shutil.copy2(REPO / "tests/test_lever_guard.py", control_wt / "tests/test_lever_guard.py")
        ctrl = []
        for sel in RELEASE_SELECTORS:
            rc, out = run_test(control_wt, "tests/test_release_gate.py", sel)
            ctrl.append(rc)
        rc_lever, _out = run_test(control_wt, "tests/test_lever_guard.py", LEVER_SELECTOR)
        check("CONTROL: final implementation passes all selected new tests + lever-set pin",
              all(rc == 0 for rc in ctrl) and rc_lever == 0,
              f"release exit codes={ctrl} lever_pin={rc_lever}")
        # PRE-FIX: base module, only the new/updated tests overlaid
        shutil.copy2(REPO / "tests/test_release_gate.py", pre_wt / "tests/test_release_gate.py")
        shutil.copy2(REPO / "tests/test_lever_guard.py", pre_wt / "tests/test_lever_guard.py")
        check("PRE-FIX worktree keeps the pre-fix module (base gemma_dataset_harvester.py unchanged)",
              (pre_wt / "gemma_dataset_harvester.py").read_bytes()
              == subprocess.run(["git", "show", f"{BASE}:gemma_dataset_harvester.py"], cwd=str(REPO),
                                capture_output=True).stdout)
        for sel in RELEASE_SELECTORS:
            rc, out = run_test(pre_wt, "tests/test_release_gate.py", sel)
            failed_named = "FAILED" in out and sel in out
            forbidden = any(tok in out for tok in FORBIDDEN)
            behavioral = ("SystemExit" in out) or ("AssertionError" in out) or ("DID NOT RAISE" in out)
            check(f"PRE-FIX red behaviorally: {sel}",
                  rc == 1 and failed_named and not forbidden and behavioral,
                  f"rc={rc} :: {first_failure_line(out)}")
        rc_lever, out_lever = run_test(pre_wt, "tests/test_lever_guard.py", LEVER_SELECTOR)
        check("PRE-FIX red behaviorally: test_action_set_pinned (missing release levers)",
              rc_lever == 1 and "AssertionError" in out_lever
              and not any(tok in out_lever for tok in FORBIDDEN),
              f"rc={rc_lever} :: {first_failure_line(out_lever)}")
    finally:
        for wt in added:
            run(["git", "worktree", "remove", "--force", str(wt)])
        shutil.rmtree(tmp, ignore_errors=True)
        listing = run(["git", "worktree", "list", "--porcelain"]).stdout.replace("\\", "/")
        leftover_paths = [str(wt).replace("\\", "/") for wt in added
                          if str(wt).replace("\\", "/") in listing]
        print(f"worktrees removed: {len(added) - len(leftover_paths)}/{len(added)}"
              f" (pre-existing unrelated registrations may remain in the repo)")
        if leftover_paths:
            print(f"WARNING: leftover created worktrees: {leftover_paths}")

    failed = [n for n, ok, _ in results if not ok]
    print(f"\nSUMMARY: {len(results) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
