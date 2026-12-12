"""EXEC-1B QAQC evidence: RC1 + RC4 mutation proofs on MY OWN copies.

Nothing in the honest checkout is touched: the module is COPIED under
qa_qc/reports/exec1b_qa_mut/, mutated there, and the REAL repository test
functions are executed against the copy (the copy is injected into
sys.modules BEFORE the test module is imported, so `gh.__file__` and
`gh.<symbol>` resolve to the copy).

  M-PIN  : a second `subprocess.run` call site outside _io_exec_run_record
           -> the amended exec1a pin MUST fail.
  M-GATE : the RC4(a) `.modules` arm removed -> the RC4 sys.modules test
           MUST fail while the other RC4 tests stay green.
  ALIAS  : three import-aliasing shapes (from-import / aliased / nested)
           -> each MUST fail an arm of the amended pin.

Usage: python exec1b_qa_mutations.py [repo_root]
"""

import importlib.util
import json
import os
import shutil
import sys
import traceback
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
MUT = REPO / "qa_qc" / "reports" / "exec1b_qa_mut"
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("[%s] %-64s %s" % ("PASS" if ok else "FAIL", name, detail))


def load_copy(name, mutate=None):
    """Copy the module, optionally mutate it, import it as
    gemma_dataset_harvester, and return (module, copy_path)."""
    d = MUT / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    if mutate:
        src = mutate(src)
    dst = d / "gemma_dataset_harvester.py"
    dst.write_text(src, encoding="utf-8", newline="\n")
    spec = importlib.util.spec_from_file_location("gemma_dataset_harvester", dst)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gemma_dataset_harvester"] = mod
    spec.loader.exec_module(mod)
    return mod, dst


def fresh_tests():
    """Re-import the real test modules against the currently installed
    gemma_dataset_harvester (the copy)."""
    for name in ("tests.test_exec1a_payload_census", "tests.test_exec1b_io_exec"):
        sys.modules.pop(name, None)
    import tests.test_exec1a_payload_census as census
    import tests.test_exec1b_io_exec as b
    return census, b


def run_one(fn, *args, **kwargs):
    """Run a test function; return (passed, message)."""
    try:
        fn(*args, **kwargs)
        return True, "PASSED"
    except AssertionError as exc:
        return False, "AssertionError: %s" % exc
    except Exception as exc:  # pragma: no cover
        return False, "%s: %s" % (type(exc).__name__, exc)


MUT_PIN = '''
# --- QAQC M-PIN mutation: a second subprocess.run site, outside
# --- _io_exec_run_record. The amended EXEC-1A pin must catch it.
def _qaqc_mutation_probe_second_run(argv):
    return subprocess.run(argv, capture_output=True)
'''

MUT_GATE = None  # built below by exact-line excision


def mut_pin(src):
    return src + MUT_PIN


def mut_gate(src):
    """Remove ONLY the RC4(a) `.modules` arm (exact-text excision)."""
    arm = '''            if node.attr == "modules":
                # RC4(a): the sys.modules[...] subscript escape to nt / any
                # loaded module — conservative over ANY receiver's .modules.
                return "pre-gate: attribute access '.modules' is forbidden (module registry reach)"
'''
    if arm not in src:
        raise SystemExit("M-GATE arm text not found verbatim — aborting")
    return src.replace(arm, "")


ALIAS_SHAPES = {
    "from subprocess import run": "from subprocess import run\n",
    "import subprocess as sp": "import subprocess as sp\n",
    "nested import inside a function": "def _qaqc_alias_probe():\n    import subprocess\n    return subprocess\n",
}


def main():
    MUT.mkdir(parents=True, exist_ok=True)
    print("=" * 104)
    print("EXEC-1B QAQC — RC1 M-PIN / RC4 M-GATE / ALIAS-SHAPE proofs on copies")
    print("=" * 104)

    # ---------------- honest baseline (the real checkout)
    import gemma_dataset_harvester  # noqa: F401  (the honest module)
    census, b = fresh_tests()
    ok, msg = run_one(census.test_module_has_no_execution_surface)
    check("RC1 honest tree: the amended exec1a pin is GREEN", ok, msg)

    # ---------------- M-PIN
    mod, path = load_copy("mut_pin", mut_pin)
    census, b = fresh_tests()
    ok, msg = run_one(census.test_module_has_no_execution_surface)
    check("RC1 M-PIN: a second subprocess.run site makes the pin FAIL", (not ok)
          and "expected exactly one subprocess.run call site" in msg, msg[:220])

    # ---------------- aliasing shapes
    for label, snippet in ALIAS_SHAPES.items():
        def _m(src, snippet=snippet):
            return src + "\n\n" + snippet
        mod2, path2 = load_copy("mut_alias", _m)
        census2, _b2 = fresh_tests()
        ok2, msg2 = run_one(census2.test_module_has_no_execution_surface)
        check("RC1 alias shape (%s) fails an arm of the pin" % label, not ok2, msg2[:200])

    # ---------------- M-GATE
    mod3, path3 = load_copy("mut_gate", mut_gate)
    census3, b3 = fresh_tests()
    import pytest as _pytest
    mp3 = _pytest.MonkeyPatch()
    ok3, msg3 = run_one(b3.test_rc4_gate_rejects_sys_modules_reach, mp3)
    check("RC4 M-GATE: removing the .modules arm makes the sys.modules test FAIL "
          "(and it fails on the ASSERTION, not on a setup error)",
          (not ok3) and msg3.startswith("AssertionError"), msg3[:220])
    mp3.undo()
    mp4 = _pytest.MonkeyPatch()
    ok4, msg4 = run_one(b3.test_rc4_gate_rejects_attribute_form_forbidden_call, mp4)
    check("RC4 M-GATE: the attribute-form test stays GREEN (arm (b) intact)", ok4, msg4[:160])
    mp4.undo()
    mp5 = _pytest.MonkeyPatch()
    ok5, msg5 = run_one(b3.test_rc4_hardening_does_not_over_reject_legitimate_program, mp5)
    check("RC4 M-GATE: the legitimate-program control stays GREEN", ok5, msg5[:160])
    mp5.undo()
    # the mangled gate's own verdict for the RC4(a) payload
    verdict = mod3._io_exec_gate_reason("import sys\nnt = sys.modules['nt']\nnt.abort()\n")
    check("RC4 M-GATE: the mangled gate no longer rejects the .modules payload", verdict is None, repr(verdict))
    verdict_b = mod3._io_exec_gate_reason("class H:\n    def eval(self, t):\n        return t\nh = H()\nprint(h.eval('x'))\n")
    check("RC4 M-GATE: the mangled gate still rejects the attribute-form payload",
          verdict_b is not None and ".eval()" in (verdict_b or ""), repr(verdict_b))

    # cleanup: the honest checkout is restored as the installed module
    import gemma_dataset_harvester as honest
    sys.modules["gemma_dataset_harvester"] = honest
    shutil.rmtree(MUT, ignore_errors=True)
    print("mutation copies removed: %s (exists=%s)" % (MUT, MUT.exists()))

    print("\n================ SUMMARY ================")
    bad = [r for r in RESULTS if not r[1]]
    print("%d checks, %d PASS, %d FAIL" % (len(RESULTS), len(RESULTS) - len(bad), len(bad)))
    for n, _o, d in bad:
        print("  FAIL:", n, "|", d)
    outp = REPO / "qa_qc" / "reports" / "exec1b_qa_mutations.json"
    outp.write_text(json.dumps([{"name": n, "pass": o, "detail": d} for n, o, d in RESULTS],
                                indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("wrote %s" % outp)


if __name__ == "__main__":
    main()
