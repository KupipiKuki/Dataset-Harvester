"""EXEC-1A QAQC item 1 — INDEPENDENT classifier probe.

Runs the SHIPPED classify_test_payload against hand-written cases of my own
construction (not the coder's table), with the E1 precedence re-derived from
handoffs/EXEC-1A_coder_handoff.md E1 verbatim:

  1 absent          - list empty (or None coerced to empty)
  2 io_pairs        - EVERY element, stripped, literal_evals to a dict
                      containing BOTH "input" and "output" keys
  3 executable_code - ANY element parses as Python AND contains a marker
                      (FunctionDef test_*, Assert, Import/ImportFrom of
                      unittest/pytest)
  4 spec            - EVERY element literal_evals to a dict or list
                      (but not all io_pairs)
  5 other           - everything else

READ-ONLY: imports the module, never writes to the repo.
"""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

C = gh.classify_test_payload
CLASSES = list(gh.TEST_PAYLOAD_CLASSES)

results = []


def check(name, got, want):
    ok = got == want
    results.append((ok, name, got, want))
    return ok


# ---------------------------------------------------------------- precedence
# rule 1: absent
check("empty list", C([]), "absent")
check("None", C(None), "absent")
check("empty tuple", C(()), "absent")

# rule 2: io_pairs
check(
    "single io pair repr",
    C(["{'input': '3', 'output': '5'}"]),
    "io_pairs",
)
check(
    "two io pair reprs",
    C(["{'input': '3', 'output': '5'}", "{'input': '7', 'output': '9'}"]),
    "io_pairs",
)
check(
    "io pair padded with whitespace",
    C(["\n\t {'input': 'x', 'output': 'y'}  \n"]),
    "io_pairs",
)
check(
    "io pair with EXTRA keys still io_pairs",
    C(["{'input': 'x', 'output': 'y', 'note': 'z'}"]),
    "io_pairs",
)
check(
    "io pair with NESTED dict values",
    C(["{'input': {'a': 1}, 'output': [1,2]}"]),
    "io_pairs",
)
check(
    "io pair double-quoted keys",
    C(['{"input": "x", "output": "y"}']),
    "io_pairs",
)

# CONFLICT A (E8-named): all elements are io_pairs BUT their VALUES carry
# code-marker TEXT -> io_pairs must win (markers are structural AST facts).
check(
    "CONFLICT-A all-io whose VALUES contain 'import pytest'",
    C(["{'input': 'import pytest', 'output': 'def test_x(): assert 1'}"]),
    "io_pairs",
)
check(
    "CONFLICT-A variant: value contains a bare assert",
    C(["{'input': 'assert 1', 'output': 'import unittest'}"]),
    "io_pairs",
)
check(
    "CONFLICT-A variant: value contains a test_ functiondef",
    C(["{'input': 'def test_q(): pass', 'output': 'x'}"]),
    "io_pairs",
)

# rule 3: executable_code
check("def test_ + assert", C(["def test_x():\n    assert 1\n"]), "executable_code")
check("import pytest", C(["import pytest\n"]), "executable_code")
check("from unittest import TestCase", C(["from unittest import TestCase\n"]), "executable_code")
check("import unittest.mock", C(["import unittest.mock\n"]), "executable_code")
check("from pytest import fixture", C(["from pytest import fixture\n"]), "executable_code")
check("bare assert", C(["assert 1 == 1\n"]), "executable_code")
check("assert inside a helper function", C(["def helper():\n    assert True\n"]), "executable_code")
check("class with test_ method", C(["class T:\n    def test_m(self):\n        assert 1\n"]), "executable_code")

# CONFLICT B (E8-named): mixed io + code -> executable_code.
check(
    "CONFLICT-B mixed io + code",
    C(["{'input': '1', 'output': '2'}", "def test_x():\n    assert 1"]),
    "executable_code",
)
check(
    "CONFLICT-B variant: code first then io",
    C(["import pytest", "{'input': '1', 'output': '2'}"]),
    "executable_code",
)
check(
    "CONFLICT-B variant: io + pytest import",
    C(["{'input': '1', 'output': '2'}", "import pytest"]),
    "executable_code",
)

# rule 4: spec
check("physics tolerance spec dict", C(['{"tolerance": 1e-06, "answer": 9.8}']), "spec")
check("list spec", C(["[1, 2, 3]"]), "spec")
check("two dict specs", C(["{'a': 1}", "{'b': 2}"]), "spec")
check("dict + list specs", C(["{'a': 1}", "[1]"]), "spec")
check("io-dict MISSING output -> spec", C(["{'input': 'x'}"]), "spec")
check("io-dict MISSING input -> spec", C(["{'output': 'x'}"]), "spec")

# CONFLICT C (E8-named): mixed dict + unparseable -> other.
check(
    "CONFLICT-C mixed dict + unparseable",
    C(["{'a': 1}", "not code ((("]),
    "other",
)
check(
    "CONFLICT-C variant: dict + unparseable + spec list",
    C(["{'a': 1}", "!!!", "[1]"]),
    "other",
)

# rule 5: other
check("plain assignment", C(["x = 1"]), "other")
check("helper function (no test_ prefix)", C(["def helper():\n    return 1\n"]), "other")
check("broken syntax", C(["def broken(:"]), "other")
check("bare scalar literal", C(["1"]), "other")
check("blank string element", C(["   "]), "other")
check("dict + scalar", C(["{'a': 1}", "5"]), "other")

# ---------------------------------------------------------- hostile / total
hostile = [
    ["(" * 20000 + "1" + ")" * 20000],
    ["[" * 5000 + "1" + "]" * 5000],
    ["\x00"],
    ["def test_x():\n    assert 1\x00"],
    ["9" * 100000],
    ["'" * 500],
    ["def test_x():" * 3],
    [b"import pytest"],
    [None],
    [42],
    [{"input": "a", "output": "b"}, 42, None],
    [object()],
    ["\ud800"],           # lone surrogate
    ["\\u0000"],
    ["\ufeffimport pytest"],
]
raised = []
for payload in hostile:
    try:
        got = C(payload)
    except BaseException as exc:            # noqa: BLE001
        raised.append((repr(payload)[:70], type(exc).__name__, str(exc)[:80]))
        continue
    if got not in CLASSES:
        raised.append((repr(payload)[:70], "BAD_CLASS", got))
check("hostile battery: no raise, always a class", raised, [])

# non-container inputs
check("bare str payload (code)", C("def test_x():\n    assert 1"), "executable_code")
check("int input", C(7), "other")
# Non-container inputs. NOTE (out of the List[str] contract, totality only):
# a dict argument is treated as ONE element and str-coerced, so it reads as
# an io_pairs literal. The independent reference re-implementation below
# agrees (both out-of-contract; E1 only requires "never raises").
check("dict input (not a list) -> str-coerced single element", C({"input": "a", "output": "b"}), "io_pairs")

# ---------------------------------------------------------------- purity
payload = ["{'input': 'a', 'output': 'b'}", "def test_x():\n    assert 1", "\x00"]
snapshot = list(payload)
first = C(payload)
check("input list not mutated", payload, snapshot)
check("determinism", first, C(list(payload)))
check("determinism (2)", first, C(payload))

# purity vs. a reference re-implementation of E1's stated rules
def reference(unit_tests):
    """E1 literal reading, written independently from the handoff text."""
    if unit_tests is None:
        return "absent"
    if isinstance(unit_tests, str):
        els = [unit_tests]
    elif isinstance(unit_tests, (list, tuple)):
        els = list(unit_tests)
    else:
        els = [unit_tests]
    if not els:
        return "absent"
    texts = []
    for e in els:
        try:
            texts.append((e if isinstance(e, str) else str(e)).strip())
        except Exception:
            texts.append(None)
    all_io = True
    all_spec = True
    any_exec = False
    for t in texts:
        lit = _UNSET = object()
        try:
            lit = ast.literal_eval(t)
        except (ValueError, SyntaxError, RecursionError, MemoryError, TypeError):
            lit = _UNSET
        if not (lit is not _UNSET and isinstance(lit, dict)
                and "input" in lit and "output" in lit):
            all_io = False
        if not (lit is not _UNSET and isinstance(lit, (dict, list))):
            all_spec = False
        try:
            tree = ast.parse(t)
        except (ValueError, SyntaxError, RecursionError, MemoryError, TypeError):
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if isinstance(node, ast.Assert):
                    any_exec = True
                    break
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    any_exec = True
                    break
                if isinstance(node, ast.Import):
                    if any(a.name.split(".")[0] in ("unittest", "pytest") for a in node.names):
                        any_exec = True
                        break
                if isinstance(node, ast.ImportFrom):
                    if node.module and node.module.split(".")[0] in ("unittest", "pytest"):
                        any_exec = True
                        break
    if all_io:
        return "io_pairs"
    if any_exec:
        return "executable_code"
    if all_spec:
        return "spec"
    return "other"


mismatch = []

ref_cases = [
    [], None, (), ["{'input': '3', 'output': '5'}"],
    ["{'input': 'import pytest', 'output': 'def test_x(): assert 1'}"],
    ["{'input': '1', 'output': '2'}", "def test_x():\n    assert 1"],
    ["{'a': 1}", "not code ((("],
    ["def test_x():\n    assert 1\n"], ["import pytest\n"],
    ["from unittest import TestCase\n"], ["import unittest.mock\n"],
    ["assert 1 == 1\n"], ['{"tolerance": 1e-06}'], ["[1,2,3]"],
    ["x = 1"], ["   "], ["1"], ["def broken(:"],
    [b"import pytest"], [None], [42], ["(" * 200 + "1" + ")" * 200],
    ["\x00"], ["9" * 1000], ["class T:\n    def test_m(self):\n        assert 1\n"],
    "def test_x():\n    assert 1", 7,
]
for case in ref_cases:
    got, want = C(case), reference(case)
    if got != want:
        mismatch.append((repr(case)[:60], got, want))
check("reference cross-check (independent E1 re-implementation)", mismatch, [])

# -------------------------------------------------------------- report
fails = [r for r in results if not r[0]]
print(f"CASES: {len(results)}  FAILURES: {len(fails)}")
for ok, name, got, want in results:
    if not ok:
        print(f"  FAIL {name}: got={got!r} want={want!r}")
print("CLASSES:", CLASSES)
print(json.dumps({"total": len(results), "failed": len(fails)}))
sys.exit(1 if fails else 0)
