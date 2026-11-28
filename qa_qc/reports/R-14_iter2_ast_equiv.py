"""
R-14 iteration-2 QAQC — RIGOROUS behaviour-equivalence proof (AST level).

The token-diff in R-14_iter2_recon_tokens.py aligns positionally inside
difflib 'replace' ranges, which can under-count.  This script proves the
point structurally instead:

  1. Reconstruct the iter-1 module (HEAD + the iter-1 diff artifact).
  2. Parse BOTH modules.
  3. Strip every docstring (module / class / function) from both trees and
     compare `ast.dump()`.  IDENTICAL dumps  =>  the executable semantics
     are bit-for-bit the same (every remaining string constant, every
     call, every operator, every default value).
  4. List the docstrings that DIFFER (with their line numbers) so the
     changed surfaces can be mapped to the F2 sites.
  5. Report the changed LINE REGIONS (difflib on lines) so the delta can be
     attributed to specific sites.
"""

import ast
import difflib
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ITER1_DIFF = REPO / "qa_qc" / "reports" / "R-14_iter1_module.diff"
MODULE = "gemma_dataset_harvester.py"


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=str(REPO), capture_output=True).stdout


def strip_docstrings(tree: ast.AST) -> ast.AST:
    """Remove the docstring of every module/class/function node."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return tree


def docstrings(tree: ast.AST):
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                out.append((type(node).__name__,
                            getattr(node, "name", "<module>"),
                            node.body[0].value.value))
    return out


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r14i2ast_"))
    head = git("cat-file", "-p", f"HEAD:{MODULE}")
    (tmp / MODULE).write_bytes(head)
    p = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"],
                       input=ITER1_DIFF.read_bytes(), cwd=str(tmp), capture_output=True)
    if p.returncode != 0:
        print("git apply failed:", p.stderr.decode("utf-8", "replace")[:1500])
        return 2
    iter1 = (tmp / MODULE).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    cur = (REPO / MODULE).read_bytes().decode("utf-8")

    print("== 1. AST equivalence (docstrings stripped) ==")
    t1 = strip_docstrings(ast.parse(iter1))
    t2 = strip_docstrings(ast.parse(cur))
    d1 = ast.dump(t1, annotate_fields=True, include_attributes=False)
    d2 = ast.dump(t2, annotate_fields=True, include_attributes=False)
    print(f"   iter-1 ast.dump (docstrings stripped) sha1={__import__('hashlib').sha1(d1.encode()).hexdigest()}")
    print(f"   iter-2 ast.dump (docstrings stripped) sha1={__import__('hashlib').sha1(d2.encode()).hexdigest()}")
    print(f"   IDENTICAL: {d1 == d2}")
    if d1 != d2:
        # locate the first divergence for the report
        for i, (a, b) in enumerate(zip(d1, d2)):
            if a != b:
                print(f"   first divergence at char {i}:")
                print("     iter-1:", d1[max(0, i - 200):i + 200])
                print("     iter-2:", d2[max(0, i - 200):i + 200])
                break
        print(f"   length iter-1={len(d1)} iter-2={len(d2)}")

    print("")
    print("== 2. docstrings that DIFFER ==")
    ds1 = docstrings(ast.parse(iter1))
    ds2 = docstrings(ast.parse(cur))
    m1 = {(k, n): v for k, n, v in ds1}
    m2 = {(k, n): v for k, n, v in ds2}
    changed = [k for k in m1 if k in m2 and m1[k] != m2[k]]
    only1 = [k for k in m1 if k not in m2]
    only2 = [k for k in m2 if k not in m1]
    for k in changed:
        print(f"   CHANGED docstring: {k[0]} {k[1]}")
    for k in only1:
        print(f"   REMOVED docstring: {k}")
    for k in only2:
        print(f"   ADDED   docstring: {k}")
    print(f"   docstrings total: iter-1={len(ds1)} iter-2={len(ds2)}  changed={len(changed)}")

    print("")
    print("== 3. changed LINE REGIONS (iter-1 -> iter-2) ==")
    l1 = iter1.splitlines()
    l2 = cur.splitlines()
    sm = difflib.SequenceMatcher(a=l1, b=l2, autojunk=False)
    regions = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            regions.append((tag, i1 + 1, i2, j1 + 1, j2))
    for tag, i1, i2, j1, j2 in regions:
        print(f"   {tag:<8} iter-1 lines {i1}-{i2}  ->  iter-2 lines {j1}-{j2}")
    print(f"   total changed regions: {len(regions)}")
    print(f"   iter-1 lines={len(l1)}  iter-2 lines={len(l2)}  delta={len(l2) - len(l1):+d}")

    print("")
    print("== 4. every changed iter-2 line classified (comment vs code) ==")
    code_changed = 0
    for tag, i1, i2, j1, j2 in regions:
        for ln in l2[j1 - 1:j2]:
            s = ln.strip()
            if not s:
                continue
            if s.startswith("#"):
                continue
            code_changed += 1
            print(f"   NON-COMMENT changed line (iter-2 :{j1}): {s[:160]}")
    print(f"   non-comment changed lines: {code_changed} "
          f"(expected 0 outside docstrings; docstring interiors are re-counted here)")
    print("")
    print("RESULT:", "BEHAVIOUR-IDENTICAL (AST equal with docstrings stripped)"
          if d1 == d2 else "*** AST DIFFERS — BEHAVIOUR CHANGE ***")
    return 0 if d1 == d2 else 1


if __name__ == "__main__":
    raise SystemExit(main())
