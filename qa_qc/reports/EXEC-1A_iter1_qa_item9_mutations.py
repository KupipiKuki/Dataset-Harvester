"""EXEC-1A QAQC item 9 — MUTATION PROOF harness (on COPIES).

Every mutant is built in its own sandbox under
qa_qc/reports/EXEC-1A_iter1_qa_mutants/<name>/ containing
  - gemma_dataset_harvester.py   (a COPY of the working module, mutated)
  - tests/conftest.py            (copy)
  - tests/test_exec1a_payload_census.py (copy)

The repository's own module and tests are NEVER touched.

Mutants:
  M1  invert the io_pairs / executable_code precedence
  M2  drop the explicit-zero fill (only non-zero counts are written)
  M3  add a builtin exec() call      -> proves test_module_has_no_execution_surface is LIVE
  M4  add a new record field         -> proves test_record_surface_sha_invariance_and_field_set is LIVE
  M5  always write the census key    -> proves test_census_key_absent_when_no_record_normalized is LIVE
  C0  control (unmutated copy)       -> must be GREEN (honest green)

Every mutation asserts that its anchor string was found EXACTLY once, so a
silent no-op mutation cannot masquerade as a proof.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "qa_qc" / "reports"
SANDBOX_ROOT = REPORTS / "EXEC-1A_iter1_qa_mutants"

MODULE_SRC = ROOT / "gemma_dataset_harvester.py"
TEST_SRC = ROOT / "tests" / "test_exec1a_payload_census.py"
CONFTEST_SRC = ROOT / "tests" / "conftest.py"

# (name, description, [(old, new, expected_count)])
MUTANTS = [
    (
        "M1_invert_io_code_precedence",
        "swap the io_pairs / executable_code precedence",
        [(
            '    if all_io_pairs:\n        return "io_pairs"\n'
            '    if any_executable:\n        return "executable_code"\n',
            '    if any_executable:\n        return "executable_code"\n'
            '    if all_io_pairs:\n        return "io_pairs"\n',
            1,
        )],
    ),
    (
        "M2_drop_explicit_zero_fill",
        "write only the NON-ZERO census counts (no explicit zeros)",
        [(
            '            final_payload["test_payload_census"] = dict(payload_census)\n',
            '            final_payload["test_payload_census"] = {\n'
            '                k: v for k, v in payload_census.items() if v\n'
            '            }\n',
            1,
        )],
    ),
    (
        "M3_add_exec_surface",
        "add a builtin exec() call to the module",
        [(
            'def classify_test_payload(unit_tests: List[str]) -> str:\n',
            'def _mutant_exec_probe(src: str) -> None:\n'
            '    exec(src)\n\n\n'
            'def classify_test_payload(unit_tests: List[str]) -> str:\n',
            1,
        )],
    ),
    (
        "M4_add_record_field",
        "add a new record field to normalize_row's output",
        [(
            '    return [\n        {\n            "domain": category,\n'
            '            "header": header,\n            "full_code": raw_target,\n'
            '            "unit_tests": tests,\n            "source_dataset": dataset_id,\n        }\n    ]\n',
            '    return [\n        {\n            "domain": category,\n'
            '            "header": header,\n            "full_code": raw_target,\n'
            '            "unit_tests": tests,\n            "source_dataset": dataset_id,\n'
            '            "mutant_field": "x",\n        }\n    ]\n',
            1,
        )],
    ),
    (
        "M5_always_write_census_key",
        "drop the sparse guard: always write the census key",
        [(
            '        if sum(payload_census.values()) > 0:\n',
            '        if True:\n',
            1,
        )],
    ),
]


def build(name: str, edits) -> Path:
    box = SANDBOX_ROOT / name
    if box.exists():
        shutil.rmtree(box)
    (box / "tests").mkdir(parents=True)
    text = MODULE_SRC.read_text(encoding="utf-8")
    for old, new, count in edits:
        found = text.count(old)
        if found != count:
            raise SystemExit(
                f"ANCHOR ERROR in {name}: expected {count} occurrence(s), found {found}\n"
                f"--- anchor ---\n{old}"
            )
        text = text.replace(old, new)
    (box / "gemma_dataset_harvester.py").write_text(text, encoding="utf-8", newline="")
    shutil.copy2(TEST_SRC, box / "tests" / TEST_SRC.name)
    shutil.copy2(CONFTEST_SRC, box / "tests" / "conftest.py")
    return box


def run_pytest(box: Path) -> tuple:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_exec1a_payload_census.py", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=str(box), capture_output=True, text=True,
    )
    tail = [l for l in proc.stdout.splitlines() if l.strip()][-1:]
    return proc.returncode, (tail[0] if tail else ""), proc.stdout


def main() -> int:
    SANDBOX_ROOT.mkdir(parents=True, exist_ok=True)
    print("=" * 78)
    print("ITEM 9 — MUTATION PROOF (mutants built on COPIES under qa_qc/reports/)")
    print("=" * 78)

    results = []

    # control: an unmutated copy of the same sandbox shape must be GREEN
    ctrl = build("C0_control_unmutated", [])
    rc, tail, _ = run_pytest(ctrl)
    print(f"\n[CONTROL] C0_control_unmutated -> exit {rc}: {tail}")
    results.append(("C0_control_unmutated", "control must be GREEN", rc == 0, tail, "MUST BE GREEN"))

    for name, desc, edits in MUTANTS:
        box = build(name, edits)
        rc, tail, out = run_pytest(box)
        print(f"\n[{name}] {desc}")
        print(f"   exit {rc}: {tail}")
        failed = [l for l in out.splitlines() if l.startswith("FAILED")]
        for l in failed[:8]:
            print("   ", l)
        if len(failed) > 8:
            print(f"    ... and {len(failed) - 8} more failures")
        # M1 is PROVEN (see EXEC-1A_iter1_qa_item9b_m1_equivalence.py) to be an
        # EQUIVALENT mutant: ast.literal_eval succeeds only for literal-only
        # text, whose parse tree can hold no Assert/FunctionDef/Import node, so
        # E1 rule 2 (io_pairs) and rule 3 (executable_code) are mutually
        # exclusive and the two orderings are observationally identical. The
        # green suite on M1 is therefore CORRECT, not a coverage gap.
        expect_fail = not name.startswith("M1")
        results.append((name, desc, (rc != 0) if expect_fail else (rc == 0), tail,
                        "MUST FAIL" if expect_fail else "EQUIVALENT (proved by item9b) — must stay GREEN"))

    print("\n" + "=" * 78)
    print("VERDICT TABLE")
    print("=" * 78)
    all_ok = True
    for name, desc, ok, tail, expect in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name:34s} expect={expect:52s} {tail}")
        all_ok = all_ok and ok
    print("\nOVERALL:", "PASS — every semantic mutant is detected, the control is green,"
          " and the one non-detecting mutant is a proved equivalent mutant"
          if all_ok else "FAIL — a mutant escaped detection")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
