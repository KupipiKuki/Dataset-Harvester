"""R-14 iter-3 QAQC: RC1 fixture mutation-proof harness.

Variants (each = a scratch copy of tests/test_remediation_r14.py):
  V0  CONTROL      : verbatim copy of the shipped test file
  V1  NOFIX        : autouse fixture DISABLED (autouse marker removed)
  V2  NOFIX+NOPRE  : autouse fixture disabled AND the RC1 self-diagnosing
                     precondition assert removed -> the auditor's ORIGINAL
                     failure signature (assert constructed == []) must fire
  V3  FIX-NOASSERT : fixture ENABLED but the precondition assert removed
                     -> proves the precondition assert is not what makes
                        the pair green (the fixture is)

Each variant runs the auditor's exact repro pair:
  test_full_seven_category_run_parallel_speedup   (run(--workers 4))
  test_default_path_constructs_no_pool            (direct call, no workers)
in that ORDER (pytest honours the command-line node order).

The scratch dir also carries a copy of tests/conftest.py so the
HAS_FRESHNESS_AUDITOR per-test pin applies exactly as in the repo.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
SRC = REPO / "tests" / "test_remediation_r14.py"
CONFTEST = REPO / "tests" / "conftest.py"

SPEEDUP = "test_full_seven_category_run_parallel_speedup"
DEFAULT_PATH = "test_default_path_constructs_no_pool"

PRECOND = '    assert gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}\n'


def make_variant(name: str, drop_autouse: bool, drop_precond: bool) -> Path:
    d = Path(tempfile.mkdtemp(prefix=f"r14rc1_{name}_"))
    (d / "tests").mkdir()
    text = SRC.read_text(encoding="utf-8")
    if drop_autouse:
        text = text.replace(
            "@pytest.fixture(autouse=True)\ndef _hermetic_run_owned_seams():",
            "@pytest.fixture\ndef _hermetic_run_owned_seams():",
            1,
        )
    if drop_precond:
        # BOTH occurrences of the seam-value pin are removed (one in
        # test_shipped_defaults_are_the_serial_baseline, one in
        # test_default_path_constructs_no_pool) so that the ORIGINAL
        # failure signature can surface.
        assert PRECOND in text, "precondition assert anchor not found"
        text = text.replace(PRECOND, "")
    (d / "tests" / "test_remediation_r14.py").write_text(text, encoding="utf-8")
    shutil.copy2(CONFTEST, d / "tests" / "conftest.py")
    return d


def run_pair(d: Path) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO)
    cmd = [
        sys.executable, "-m", "pytest",
        f"tests/test_remediation_r14.py::{SPEEDUP}",
        f"tests/test_remediation_r14.py::{DEFAULT_PATH}",
        "-v", "--no-header", "-p", "no:cacheprovider",
    ]
    p = subprocess.run(cmd, cwd=str(d), env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def summarise(label: str, rc: int, out: str) -> None:
    tail = [ln for ln in out.splitlines() if ln.strip()][-1:]
    passed = out.count(" PASSED")
    failed = out.count(" FAILED")
    print(f"\n---- {label} ----")
    print(f"  rc={rc}  passed={passed} failed={failed}")
    for ln in out.splitlines():
        if "assert" in ln and ("==" in ln or "constructed" in ln):
            print("   |", ln.strip()[:200])
    if tail:
        print("   >", tail[0][:200])


def main() -> None:
    print("== RC1 fixture mutation-proof ==")
    results = {}

    for label, drop_autouse, drop_precond in (
        ("V0 CONTROL (verbatim copy)", False, False),
        ("V1 NOFIX (autouse fixture disabled)", True, False),
        ("V2 NOFIX+NOPRE (fixture disabled + precondition assert removed)", True, True),
        ("V3 FIX-NOASSERT (fixture on, precondition assert removed)", False, True),
    ):
        d = make_variant(label.split()[0], drop_autouse, drop_precond)
        rc, out = run_pair(d)
        summarise(label, rc, out)
        results[label] = (rc, out)
        # keep the scratch dir for inspection
        print(f"   scratch: {d}")

    print("\n== VERDICT MATRIX ==")
    ok = True
    rc0, out0 = results["V0 CONTROL (verbatim copy)"]
    rc1, out1 = results["V1 NOFIX (autouse fixture disabled)"]
    rc2, out2 = results["V2 NOFIX+NOPRE (fixture disabled + precondition assert removed)"]
    rc3, out3 = results["V3 FIX-NOASSERT (fixture on, precondition assert removed)"]

    c1 = "2 passed" in out0 and rc0 == 0
    print(f"V0 CONTROL green (2 passed, rc=0)                : {c1}")
    ok &= c1

    c2 = rc1 != 0 and " FAILED" in out1
    print(f"V1 NOFIX the repro pair FAILS (fixture is the cause): {c2}")
    ok &= c2

    sig = re.search(r"assert \[\] == \[\]|constructed == \[\]", out2)
    leak = re.search(r"assert \[[0-9, ]+\] == \[\]", out2)
    c3 = rc2 != 0 and bool(leak)
    print(f"V2 NOFIX+NOPRE fails with the ORIGINAL [3,4,4]==[] signature: {c3}")
    if leak:
        print(f"   leak signature: {leak.group(0)}")
    ok &= c3

    c4 = rc3 == 0 and "2 passed" in out3
    print(f"V3 FIX-NOASSERT green (precondition assert is NOT the cause): {c4}")
    ok &= c4

    print(f"\nRC1 MUTATION-PROOF: {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
