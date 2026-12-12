"""AUDITOR probe for EXEC-1A iter1 — independent classifier + census checks.

Read-only.  Probes the shipped classify_test_payload against an independent
reference read from the handoff text (E1) plus edge cases the audit cares
about.  No writes outside this file's process; never touches
harvested_datasets/ or harvester_state.db.
"""
import ast
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gemma_dataset_harvester as gh  # noqa: E402


# --------- independent reference implementation (E1, read from handoff) ----
def _ref_marker(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            return True
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in ("unittest", "pytest"):
                    return True
        if isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if not node.level and root in ("unittest", "pytest"):
                return True
    return False


def _lit(text):
    try:
        return ast.literal_eval(text), True
    except Exception:
        return None, False


def _parse(text):
    try:
        return ast.parse(text), True
    except Exception:
        return None, False


def ref_classify(payload):
    if payload is None:
        els = []
    elif isinstance(payload, str):
        els = [payload]
    else:
        try:
            els = list(payload)
        except Exception:
            els = [payload]
    if not els:
        return "absent"
    all_io = True
    all_cont = True
    any_exec = False
    for e in els:
        t = (e if isinstance(e, str) else str(e)).strip()
        lit, ok = _lit(t)
        if not (ok and isinstance(lit, dict) and "input" in lit and "output" in lit):
            all_io = False
        if not (ok and isinstance(lit, (dict, list))):
            all_cont = False
        tree, pok = _parse(t)
        if pok and _ref_marker(tree):
            any_exec = True
    if all_io:
        return "io_pairs"
    if any_exec:
        return "executable_code"
    if all_cont:
        return "spec"
    return "other"


CASES = [
    [],
    None,
    (),
    ["{'input': 'ApPLe', 'output': 'ApPLe'}"],
    ["{'input': 'import pytest', 'output': 'def test_x(): assert 1'}"],
    ["{'input':'a','output':'b'}", "def test_x():\n    assert 1"],
    ["{'input':'a','output':'b'}", "not code ((("],
    ["{'input': 'a'}"],
    ["{'output': 'a'}"],
    ["{'input':'a','output':'b','extra':1}"],
    ["[1,2,3]"],
    ["{'tolerance': 1e-06}"],
    ['{"tolerance": 1e-06, "unit": null}'],   # JSON null -> literal_eval fails
    ["1"],
    ["1", "2"],
    ["   "],
    ["def test_y():\n    pass"],
    ["def helper():\n    return 1"],
    ["async def test_z():\n    await f()"],     # adjudicated: NOT a marker
    ["async def test_z():\n    assert f()"],    # Assert child -> executable
    ["import pytest"],
    ["import unittest.mock"],
    ["from unittest import TestCase"],
    ["from . import unittest"],                 # relative -> not a marker
    ["from ..pytest import x"],                 # relative -> not a marker
    ["import numpy"],
    ["assert 1"],
    ["x = 1"],
    ["\x00"],
    ["(" * 20000 + "1" + ")" * 20000],
    ["9" * 100000],
    [b"import pytest"],
    [42],
    [None],
    [{"input": "a", "output": "b"}],
    [{}, {}],
    ["{'input':'a','output':'b'}", "   "],
    ["class T:\n    def test_m(self):\n        assert 1"],
    ["class T:\n    def helper(self):\n        return 1"],
    ["import os\nos.system('echo')"],           # no marker
]


def main():
    fails = 0
    for i, c in enumerate(CASES):
        try:
            got = gh.classify_test_payload(c)
        except Exception as exc:  # totality: must never reach here
            print(f"RAISED case {i}: {exc!r}")
            fails += 1
            continue
        try:
            want = ref_classify(c)
        except Exception:
            want = "<ref-raised>"
        ok = got == want and got in gh.TEST_PAYLOAD_CLASSES
        if not ok:
            fails += 1
            print(f"MISMATCH case {i}: got={got!r} ref={want!r} input={c!r:.80}")
    print(f"CLASSIFIER: {len(CASES)} cases, failures={fails}")

    # determinism + purity
    p = ["{'input':'a','output':'b'}", "def test_x():\n    assert 1", "\x00"]
    snap = list(p)
    outs = {gh.classify_test_payload(p) for _ in range(50)}
    print(f"PURE/DET: classes={outs} untouched={p == snap}")

    # timing guard: 2000-element hostile payload
    t0 = time.time()
    big = [("{'input':'a','output':'b'}") for _ in range(2000)]
    gh.classify_test_payload(big)
    print(f"TIMING 2000 io elements: {time.time()-t0:.4f}s")

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
