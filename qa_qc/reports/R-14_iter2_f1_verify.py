"""
R-14 iteration-2 QAQC — INDEPENDENT re-verification of F1 (the freshness
thread-pin must be load-bearing) and of the coder's "note 1" honesty claim.

Scenarios (each: copy the CURRENT repo module + tests into a scratch tree,
apply a mutation, run the pinning test, and record rc):

  CTRL        unmutated                                   -> must PASS
  M3          check_freshness called INSIDE the phase-2 pool job
              (the iter-1 mutation, byte-identical anchor)   -> must FAIL (DETECTED)
  M3-NEUT     M3 module mutation + the pinning test's
              `assert off_thread == []` line NEUTRALISED
              (so only the OUTCOME pins remain)               -> tells us whether
              the outcome pins alone detect M3 (coder's note 1)
  M3b         check_freshness called inside the PREVIEW worker body
              (a different pool job)                          -> must FAIL (DETECTED)
  M3c         M3 + the coordinator's own row-loop consult REMOVED
              (so `calls` is non-empty ONLY from the worker)   -> must FAIL (DETECTED)
  M3d         worker consults FRESHNESS_STRATEGY_REGISTRY directly
              (bypasses check_freshness entirely)             -> residual limitation
                                                              (reported, not a gate)

Nothing in the repo is modified: every scenario lives in a temp scratch tree.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PIN = "tests/test_remediation_r14.py::test_check_freshness_runs_on_coordinator_and_table_frozen"

# --- module-side mutations ------------------------------------------------
MOD_M3 = [(
    '    try:\n        schema_map = ask_gemma_schema_map(\n',
    '    try:\n        check_freshness({}, category)\n'
    '        schema_map = ask_gemma_schema_map(\n',
)]
MOD_M3b = [(
    '    try:\n        schema_map = ask_gemma_schema_map(\n',
    '    try:\n        check_freshness({}, category)\n'
    '        schema_map = ask_gemma_schema_map(\n',
)]
MOD_M3c = [
    MOD_M3[0],
    (
        '                is_fresh, reasons = check_freshness(rec, category)\n',
        '                is_fresh, reasons = True, []\n',
    ),
]
MOD_M3d = [(
    '    try:\n        schema_map = ask_gemma_schema_map(\n',
    '    try:\n        FRESHNESS_STRATEGY_REGISTRY["python_ast"]({})\n'
    '        schema_map = ask_gemma_schema_map(\n',
)]

# --- test-side mutations --------------------------------------------------
# neutralise ONLY the off-thread record assertion (keep the outcome pins)
TEST_NEUT = [(
    '    assert off_thread == [], f"check_freshness ran off the coordinator thread: {off_thread}"\n',
    '    _neutralised_off_thread_assert = off_thread  # QAQC iter-2 neutralised\n',
)]


def make_scratch(tmp: Path, tag: str) -> Path:
    dst = tmp / tag
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / "gemma_dataset_harvester.py", dst / "gemma_dataset_harvester.py")
    shutil.copy2(REPO / "categories.yaml", dst / "categories.yaml")
    shutil.copy2(REPO / "requirements.txt", dst / "requirements.txt")
    shutil.copytree(REPO / "tests", dst / "tests",
                    ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def apply(tree: Path, mod_subs, test_subs=()):
    ok = True
    mp = tree / "gemma_dataset_harvester.py"
    src = mp.read_text(encoding="utf-8")
    for old, new in mod_subs:
        n = src.count(old)
        if n != 1:
            print(f"    !! module anchor matched {n}x (expected 1): {old[:50]!r}")
            ok = False
        else:
            src = src.replace(old, new)
    if ok:
        mp.write_text(src, encoding="utf-8")
    tp = tree / "tests" / "test_remediation_r14.py"
    tsrc = tp.read_text(encoding="utf-8")
    for old, new in test_subs:
        n = tsrc.count(old)
        if n != 1:
            print(f"    !! test anchor matched {n}x (expected 1): {old[:50]!r}")
            ok = False
        else:
            tsrc = tsrc.replace(old, new)
    if ok:
        tp.write_text(tsrc, encoding="utf-8")
    return ok


def run(tree: Path, target: str):
    return subprocess.run(
        [sys.executable, "-m", "pytest", target, "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=str(tree), capture_output=True, text=True,
    )


def report(tag: str, r, expect_fail: bool):
    detected = r.returncode != 0
    verdict = "DETECTED" if detected else "NOT DETECTED"
    ok = (detected == expect_fail)
    print(f"{tag:<10} rc={r.returncode} -> {verdict:<13} "
          f"{'OK (as expected)' if ok else '*** UNEXPECTED ***'}")
    tail = [ln for ln in (r.stdout or "").splitlines()
            if "assert" in ln.lower() or "Error" in ln or "passed" in ln or "failed" in ln]
    for ln in tail[:5]:
        print("     " + ln.strip()[:150])
    return ok


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r14i2f1_"))
    print(f"scratch: {tmp}")
    all_ok = True

    # ---- CTRL ----------------------------------------------------------
    tree = make_scratch(tmp, "CTRL")
    r = run(tree, PIN)
    all_ok &= report("CTRL", r, expect_fail=False)

    # ---- M3 (iter-1 mutation, verbatim) -------------------------------
    tree = make_scratch(tmp, "M3")
    if apply(tree, MOD_M3):
        r = run(tree, PIN)
        all_ok &= report("M3", r, expect_fail=True)

    # ---- M3-NEUT (outcome pins only) ----------------------------------
    tree = make_scratch(tmp, "M3NEUT")
    if apply(tree, MOD_M3, TEST_NEUT):
        r = run(tree, PIN)
        # NOTE: we do NOT gate on this one; we RECORD it (coder's note 1).
        report("M3-NEUT", r, expect_fail=True)

    # ---- M3b ----------------------------------------------------------
    tree = make_scratch(tmp, "M3b")
    if apply(tree, MOD_M3b):
        r = run(tree, PIN)
        all_ok &= report("M3b", r, expect_fail=True)

    # ---- M3c ----------------------------------------------------------
    tree = make_scratch(tmp, "M3c")
    if apply(tree, MOD_M3c):
        r = run(tree, PIN)
        all_ok &= report("M3c", r, expect_fail=True)

    # ---- M3d (residual limitation, recorded only) ---------------------
    tree = make_scratch(tmp, "M3d")
    if apply(tree, MOD_M3d):
        r = run(tree, PIN)
        report("M3d", r, expect_fail=True)

    print("")
    print("F1 RE-VERIFICATION:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
