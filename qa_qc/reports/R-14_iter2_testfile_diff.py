"""
R-14 iteration-2 QAQC — EXACT iter-1 -> iter-2 diff of the task's new test
file, reconstructed from the ITER-1 mutation scratch tree (the CTRL copy,
which is the unmodified iter-1 file: 52046 bytes, CR=0, matching the
iter-1 EOL artifact's record of the file at 52046 bytes).

Reports:
  * the changed line regions,
  * every changed line, classified (docstring prose / assertion / other),
  * a check that NO assertion was DELETED or WEAKENED,
  * the test-count delta.
"""

import ast
import difflib
import hashlib
from pathlib import Path

ITER1 = Path(r"C:\Users\jmc53\AppData\Local\Temp\r14mut_wlmqq4w3\CTRL\tests\test_remediation_r14.py")
ITER2 = Path(__file__).resolve().parents[2] / "tests" / "test_remediation_r14.py"


def tests_of(src: str):
    tree = ast.parse(src)
    out = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            out[node.name] = ast.dump(node, annotate_fields=True, include_attributes=False)
    return out


def asserts_of(src: str):
    tree = ast.parse(src)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            out.append(ast.dump(node.test, annotate_fields=True, include_attributes=False))
    return out


def main() -> int:
    a = ITER1.read_bytes()
    b = ITER2.read_bytes()
    print(f"iter-1 test file: {len(a)} bytes  CR={a.count(b'\r')}  sha1={hashlib.sha1(a).hexdigest()}")
    print(f"iter-2 test file: {len(b)} bytes  CR={b.count(b'\r')}  sha1={hashlib.sha1(b).hexdigest()}")
    print(f"byte delta: {len(b) - len(a):+d}")
    sa = a.decode("utf-8")
    sb = b.decode("utf-8")

    la, lb = sa.splitlines(), sb.splitlines()
    print("")
    print("== changed line regions ==")
    sm = difflib.SequenceMatcher(a=la, b=lb, autojunk=False)
    regions = [(t, i1 + 1, i2, j1 + 1, j2) for t, i1, i2, j1, j2 in sm.get_opcodes() if t != "equal"]
    for t, i1, i2, j1, j2 in regions:
        print(f"   {t:<8} iter-1 lines {i1}-{i2}  ->  iter-2 lines {j1}-{j2}")
    print(f"   regions: {len(regions)}   line delta: {len(lb) - len(la):+d}")

    print("")
    print("== every changed iter-2 line (old -> new) ==")
    for t, i1, i2, j1, j2 in regions:
        print(f"  --- region iter-1 {i1}-{i2} -> iter-2 {j1}-{j2} ---")
        for ln in la[i1 - 1:i2]:
            print(f"    - {ln}")
        for ln in lb[j1 - 1:j2]:
            print(f"    + {ln}")

    print("")
    print("== test inventory ==")
    ta, tb = tests_of(sa), tests_of(sb)
    print(f"   iter-1 tests: {len(ta)}   iter-2 tests: {len(tb)}")
    print(f"   removed: {sorted(set(ta) - set(tb)) or '(none)'}")
    print(f"   added  : {sorted(set(tb) - set(ta)) or '(none)'}")
    changed = [k for k in ta if k in tb and ta[k] != tb[k]]
    print(f"   changed test bodies: {changed}")
    for k in changed:
        print(f"      {k}: body differs")

    print("")
    print("== assertion inventory (no weakening) ==")
    aa, ab = asserts_of(sa), asserts_of(sb)
    print(f"   iter-1 asserts: {len(aa)}   iter-2 asserts: {len(ab)}")
    removed = [x for x in aa if x not in ab]
    added = [x for x in ab if x not in aa]
    print(f"   assertions REMOVED (weakening?): {len(removed)}")
    for x in removed:
        print(f"      - {x[:200]}")
    print(f"   assertions ADDED: {len(added)}")
    for x in added:
        print(f"      + {x[:200]}")
    ok = not removed
    print("")
    print("RESULT:", "PASS (no assertion removed; only additions)"
          if ok else "*** AN ASSERTION WAS REMOVED ***")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
