"""LEVER-GUARD-1 iter-2 — falsification + mutation proof driver (read-only
on the repo; mutated module COPIES are generated in the OS temp dir and
removed; nothing here edits the checkout).

Scenario A  FALSIFICATION at the iteration-1 state: the iter-1 delivery was
            never committed, so its module state is reproduced exactly by
            reverting BOTH iter-2 wraps (sites 5+6 unwrapped) on a copy.
            Expect: ALL FOUR new tests in tests/test_static_ast_sites.py
            fail, each for the right reason (leaked SyntaxWarning under the
            "error"-filter proof / census shows unsuppressed sites /
            nonzero total leaks).
Scenario B  MUTATION M3-mirror: unwrap ONLY site 5 (slice_python_functions)
            on a copy of the HONEST (iter-2) module. Expect: the site-5
            zero-leak test, the structural census pin and the six-site
            total pin FAIL; the site-6 test PASSES (per-site sensitivity).
Scenario C  HONEST control: the mutated-copy machinery run against the
            unmutated module copy — all four tests must PASS.

Usage: python qa_qc/reports/lg1_iter2_mutation_proof.py   (exit 0 only if
every scenario matches its expectation; prints the observed verdicts.)
"""

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"C:\Git\Dataset Harvester")
MODULE = REPO / "gemma_dataset_harvester.py"
TESTS = REPO / "tests" / "test_static_ast_sites.py"

SITE5_WRAPPED = """\
        # F2 site 5 (LEVER-GUARD-1 iter-2, owner option (a)): the same
        # local suppression idiom as the payload-analysis sites \u2014 an
        # invalid-escape source must not leak a <unknown>:N SyntaxWarning
        # from this STATIC parse on the production slicing path. The
        # except SyntaxError outcome is byte-identical (the warning never
        # altered the parse result; suppression, zero behavior change).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(source_code)
"""
SITE5_UNWRAPPED = "        tree = ast.parse(source_code)\n"

SITE6_WRAPPED = """\
        # F2 site 6 (LEVER-GUARD-1 iter-2, owner option (a)): as site 5 \u2014
        # the local SyntaxWarning ignore on the python-freshness parse.
        # Zero behavior change: unparseable code keeps returning its
        # single SyntaxError reason, and a valid parse is identical with
        # or without the warning (the constant keeps its backslash).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(full_code)
"""
SITE6_UNWRAPPED = "        tree = ast.parse(full_code)\n"

RUNNER = """
import importlib.util, sys, traceback
from pathlib import Path

mod_path = Path(sys.argv[1]); tests_path = Path(sys.argv[2])
sys.path.insert(0, str(tests_path.parents[1]))
spec = importlib.util.spec_from_file_location("gemma_dataset_harvester", mod_path)
G = importlib.util.module_from_spec(spec)
sys.modules["gemma_dataset_harvester"] = G
spec.loader.exec_module(G)
tspec = importlib.util.spec_from_file_location("static_ast_sites", tests_path)
T = importlib.util.module_from_spec(tspec)
tspec.loader.exec_module(T)
names = [n for n in dir(T) if n.startswith("test_")]
fails = 0
for n in names:
    try:
        getattr(T, n)()
        print(f"{n}: PASS")
    except Exception as exc:
        fails += 1
        tb = traceback.format_exc().splitlines()
        why = [l[4:].strip() for l in tb if l.startswith("E ")] or [repr(exc)]
        print(f"{n}: FAIL " + (" | ".join(why)[:200]))
print("TOTAL_FAILS", fails)
"""


def _mutate(tmp: Path, name: str, unwrap_site5: bool, unwrap_site6: bool) -> Path:
    src = MODULE.read_text(encoding="utf-8")
    for unwrapped, wrapped, do in (
        (SITE5_UNWRAPPED, SITE5_WRAPPED, unwrap_site5),
        (SITE6_UNWRAPPED, SITE6_WRAPPED, unwrap_site6),
    ):
        if do:
            assert src.count(wrapped) == 1, "wrap block drift"
            src = src.replace(wrapped, unwrapped)
    out = tmp / name
    out.write_text(src, encoding="utf-8", newline="\n")
    return out


def _run(mod_path: Path) -> str:
    runner = mod_path.parent / "_runner.py"
    runner.write_text(RUNNER, encoding="utf-8", newline="\n")
    proc = subprocess.run(
        [sys.executable, str(runner), str(mod_path), str(TESTS)],
        capture_output=True, text=True, encoding="utf-8",
    )
    return proc.stdout + proc.stderr


def main() -> int:
    ok = True
    with tempfile.TemporaryDirectory(prefix="lg1iter2-mut-") as td:
        tmp = Path(td)
        scenarios = [
            ("A falsification (iter-1 state: both unwrapped)", True, True,
             {"expect_all": "FAIL"}),
            ("B mutation (site 5 unwrapped only)", True, False,
             {"test_iter2_slice_python_functions_zero_leak": "FAIL",
              "test_iter2_python_deprecation_reasons_zero_leak": "PASS",
              "test_every_static_ast_site_is_locally_suppressed": "FAIL",
              "test_all_six_static_sites_zero_total_leaks": "FAIL"}),
            ("C honest control (no mutation)", False, False,
             {"expect_all": "PASS"}),
        ]
        for i, (label, u5, u6, expect) in enumerate(scenarios, 1):
            copy = _mutate(tmp, f"module_scenario{i}.py", u5, u6)
            out = _run(copy)
            lines = [l for l in out.splitlines() if ": PASS" in l or ": FAIL" in l]
            print(f"== Scenario {i}: {label}")
            print("\n".join(lines))
            for line in lines:
                name, verdict = line.split(": ", 1)
                verdict = verdict.split()[0]  # "FAIL AssertionError" -> "FAIL"
                want = expect.get(name, expect.get("expect_all"))
                if want and want != verdict:
                    print(f"  !! {name}: expected {want}, observed {verdict}")
                    ok = False
            print()
    print("MUTATION_PROOF:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
