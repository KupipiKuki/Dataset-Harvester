"""LEVER-GUARD-1 iter-2 QAQC — BEHAVIOR-EQUALITY probe.

The two new wraps are claimed to be SUPPRESSION ONLY ("zero behavior
change": the slicing output and the deprecation reasons must be identical
for every input, with and without the suppression). This probe proves
that claim by comparing the CURRENT module against a RECONSTRUCTED
iteration-1 module (the iteration-1 delivery was never committed, so the
iter-1 state is reconstructed by reverting the two iter-2 wrap blocks —
the same reconstruction the coder's driver uses, re-derived here).

Both module versions are loaded in separate subprocesses and their results
are compared value-for-value. The checkout is never modified.

Usage: python qa_qc/reports/lg1_iter2_qa_behavior.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULE = REPO / "gemma_dataset_harvester.py"

SITE5_BLOCK = """\
        # F2 site 5 (LEVER-GUARD-1 iter-2, owner option (a)): the same
        # local suppression idiom as the payload-analysis sites — an
        # invalid-escape source must not leak a <unknown>:N SyntaxWarning
        # from this STATIC parse on the production slicing path. The
        # except SyntaxError outcome is byte-identical (the warning never
        # altered the parse result; suppression, zero behavior change).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(source_code)
"""
SITE6_BLOCK = """\
        # F2 site 6 (LEVER-GUARD-1 iter-2, owner option (a)): as site 5 —
        # the local SyntaxWarning ignore on the python-freshness parse.
        # Zero behavior change: unparseable code keeps returning its
        # single SyntaxError reason, and a valid parse is identical with
        # or without the warning (the constant keeps its backslash).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(full_code)
"""

BAD = "x = 'a\\*'\ndef greet(name):\n    greeting = 'b\\s'\n    return greeting + name\n"
GOOD = "import functools\n@functools.lru_cache(maxsize=32)\ndef f(a):\n    return a + 1\n"
BROKEN = "def broken(:\n"
ASYNC = "async def f():\n    await g()\n"
NP = "import numpy as np\nv = np.bool(1)\nw = np.float64(2)\n"

RUNNER = r'''
import importlib.util, sys, warnings
from pathlib import Path
spec = importlib.util.spec_from_file_location("gemma_dataset_harvester", Path(sys.argv[1]))
G = importlib.util.module_from_spec(spec)
sys.modules["gemma_dataset_harvester"] = G
spec.loader.exec_module(G)
BAD = "x = 'a\\*'\ndef greet(name):\n    greeting = 'b\\s'\n    return greeting + name\n"
GOOD = "import functools\n@functools.lru_cache(maxsize=32)\ndef f(a):\n    return a + 1\n"
BROKEN = "def broken(:\n"
ASYNC = "async def f():\n    await g()\n"
NP = "import numpy as np\nv = np.bool(1)\nw = np.float64(2)\n"

def cap(fn, *a):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            value = repr(fn(*a))
        except BaseException as exc:
            value = "EXC:" + type(exc).__name__ + ":" + str(exc)
        n = len([x for x in w if issubclass(x.category, SyntaxWarning)])
    return value + " | syntaxwarnings=" + str(n)

cases = [
    ("slice/invalid-escape", lambda: cap(G.slice_python_functions, BAD)),
    ("slice/valid+decorator", lambda: cap(G.slice_python_functions, GOOD)),
    ("slice/syntax-error", lambda: cap(G.slice_python_functions, BROKEN)),
    ("slice/async-def", lambda: cap(G.slice_python_functions, ASYNC)),
    ("slice/empty", lambda: cap(G.slice_python_functions, "")),
    ("deprec/invalid-escape", lambda: cap(G._python_deprecation_reasons, BAD)),
    ("deprec/np-bool", lambda: cap(G._python_deprecation_reasons, NP)),
    ("deprec/syntax-error", lambda: cap(G._python_deprecation_reasons, BROKEN)),
    ("deprec/clean", lambda: cap(G._python_deprecation_reasons, "x = 1\n")),
    ("classify/invalid-escape", lambda: cap(G.classify_test_payload, ["{'input': 'a\\\\*'}"])),
    ("gate/invalid-escape", lambda: cap(G._io_exec_gate_reason, BAD)),
    ("pairs/invalid-escape", lambda: cap(G._io_exec_parse_pairs, ["{'input': 'a\\\\*', 'output': 'b\\\\s'}"])),
]
for label, fn in cases:
    print(label + " => " + fn())
'''


def main() -> int:
    text = MODULE.read_text(encoding="utf-8")
    for block in (SITE5_BLOCK, SITE6_BLOCK):
        assert text.count(block) == 1, "wrap block drift (reconstruction guard)"
    recon = text.replace(SITE5_BLOCK, "        tree = ast.parse(source_code)\n").replace(
        SITE6_BLOCK, "        tree = ast.parse(full_code)\n")

    with tempfile.TemporaryDirectory(prefix="lg1iter2-beh-") as td:
        tmp = Path(td)
        cur = tmp / "cur.py"
        cur.write_text(text, encoding="utf-8", newline="\n")
        old = tmp / "iter1.py"
        old.write_text(recon, encoding="utf-8", newline="\n")
        runner = tmp / "runner.py"
        runner.write_text(RUNNER, encoding="utf-8", newline="\n")

        def run(mod):
            p = subprocess.run([sys.executable, str(runner), str(mod)],
                               capture_output=True, text=True, encoding="utf-8")
            if p.returncode != 0:
                print("RUNNER FAILED:", p.stderr[-500:])
                return None
            out = {}
            for line in p.stdout.splitlines():
                if " => " in line:
                    label, value = line.split(" => ", 1)
                    out[label] = value
            return out

        a, b = run(cur), run(old)
        if a is None or b is None:
            return 1
        print("=" * 78)
        print("BEHAVIOR EQUALITY: current (suppressed) vs reconstructed iter-1")
        print("=" * 78)
        bad = 0
        for label in a:
            same_value = a[label].split(" | ")[0] == b[label].split(" | ")[0]
            warn_cur = a[label].split("syntaxwarnings=")[-1]
            warn_old = b[label].split("syntaxwarnings=")[-1]
            print(f"  {label:<24} value_equal={same_value}  "
                  f"warnings cur={warn_cur} iter1={warn_old}")
            if not same_value:
                bad += 1
                print(f"     CUR : {a[label]}")
                print(f"     ITER1: {b[label]}")
        print()
        print("RESULT:", "PASS — every return value is identical" if bad == 0
              else f"FAIL — {bad} value(s) differ")
        return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
