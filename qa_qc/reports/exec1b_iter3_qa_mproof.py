"""EXEC-1B iteration 3 - QAQC evidence: the M-proof (handoff iter3 §5 item 3).

QAQC's OWN mutation proof, on QAQC's OWN copy (the honest checkout is never
mutated).  Four variants of the module copy are exercised against the REAL
iteration-3 test file:

  V0  UNMUTATED copy                      -> the RC5 tests must PASS
  V1  arm RC5(a) excised (bare Name)     -> the bare-Name alias tests must FAIL
  V2  arm RC5(b) excised (any attribute) -> the attribute-alias tests must FAIL
  V3  BOTH arms excised  (= the iter-2 gate)
                                          -> every RC5 test must FAIL
  V4  honest tree                        -> the RC5 tests must PASS

The failure MODE is recorded verbatim (the coder reported a degradation to
"pair 0 output mismatch"; QAQC verifies that independently).

The working dir is deleted at the end; no orphan process/temp dir survives.

Usage: python exec1b_iter3_qa_mproof.py [repo_root]
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
WORK = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\exec1b_iter3_qa_mproof")
SRC = REPO / "gemma_dataset_harvester.py"
TST = REPO / "tests" / "test_exec1b_io_exec.py"

ARM_A_START = "            if node.id in _IO_EXEC_FORBIDDEN_CALLS:"
ARM_B_START = "            if node.attr in _IO_EXEC_FORBIDDEN_CALLS:"


def excise(src, start_marker, must_contain, expect_lines):
    """Remove the arm block starting at start_marker (exact-text, asserted)."""
    lines = src.splitlines(keepends=True)
    idx = [i for i, ln in enumerate(lines) if ln.rstrip("\n") == start_marker]
    assert len(idx) == 1, "marker %r found %d times" % (start_marker, len(idx))
    i = idx[0]
    block = "".join(lines[i:i + expect_lines])
    assert must_contain in block, "block does not contain %r:\n%s" % (must_contain, block)
    return "".join(lines[:i] + lines[i + expect_lines:]), block


def run_pytest(cwd, kexpr):
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_exec1b_io_exec.py", "-q", "-k", kexpr],
        cwd=str(cwd), capture_output=True, text=True, timeout=600,
    )
    return proc.returncode, proc.stdout + proc.stderr


def main():
    module_src = SRC.read_text(encoding="utf-8")
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "tests").mkdir(parents=True)

    variants = {}
    no_a, block_a = excise(module_src, ARM_A_START, "RC5(a)", 12)
    no_b, block_b = excise(module_src, ARM_B_START, "RC5(b)", 9)
    no_ab, _ = excise(no_a, ARM_B_START, "RC5(b)", 9)
    variants["V0_unmutated"] = module_src
    variants["V1_no_arm_a"] = no_a
    variants["V2_no_arm_b"] = no_b
    variants["V3_no_arm_a_no_arm_b"] = no_ab

    print("=" * 100)
    print("EXEC-1B iter3 QAQC - M-PROOF (arm excision on MY copy)")
    print("=" * 100)
    print("--- arm RC5(a) block excised (%d lines) ---" % len(block_a.splitlines()))
    print(block_a)
    print("--- arm RC5(b) block excised (%d lines) ---" % len(block_b.splitlines()))
    print(block_b)

    results = []
    plan = [
        ("V0_unmutated", "rc5", True, "all 16 RC5 tests pass"),
        ("V1_no_arm_a", "rc5_gate_rejects_bare_name_alias", False,
         "the bare-Name alias tests must FAIL (arm (a) is load-bearing)"),
        ("V2_no_arm_b", "attribute_alias or dict_map", False,
         "the attribute-alias tests must FAIL (arm (b) is load-bearing)"),
        ("V3_no_arm_a_no_arm_b", "rc5", False, "every RC5 test must FAIL (= the iter-2 gate)"),
    ]
    for name, kexpr, expect_pass, note in plan:
        (WORK / "gemma_dataset_harvester.py").write_text(
            variants[name], encoding="utf-8", newline="\n")
        shutil.copyfile(TST, WORK / "tests" / "test_exec1b_io_exec.py")
        rc, out = run_pytest(WORK, kexpr)
        passed = (rc == 0)
        ok = (passed == expect_pass)
        results.append({"variant": name, "kexpr": kexpr, "exit": rc, "expect_pass": expect_pass,
                        "ok": ok, "note": note, "output": out})
        print("\n=== %s  (-k %r) -> %s ===" % (name, kexpr, "PASS" if ok else "FAIL"))
        print(out[-3000:])
        print("--- %s (expected %s) ---" % (note, "pass" if expect_pass else "fail"))

    # honest tree
    rc, out = run_pytest(REPO, "rc5")
    ok = (rc == 0)
    results.append({"variant": "V4_honest_tree", "kexpr": "rc5", "exit": rc,
                    "expect_pass": True, "ok": ok, "note": "honest tree green",
                    "output": out})
    print("\n=== V4_honest_tree (-k rc5) -> %s ===" % ("PASS" if ok else "FAIL"))
    print(out[-1500:])

    shutil.rmtree(WORK, ignore_errors=True)
    print("\nworking dir removed: %s (exists=%s)" % (WORK, WORK.exists()))

    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_mproof.json"
    outp.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote %s" % outp)
    bad = [r["variant"] for r in results if not r["ok"]]
    print("\nM-PROOF variants NOT meeting the expectation: %s" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
