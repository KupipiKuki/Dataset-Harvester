"""R-15 iter1 QAQC: AST-level comparison of the three edited test modules
(HEAD 0c3b654 vs worktree), docstring-normalized.

- r9 / r10  : EXPECT zero AST differences (comment/docstring-only edits).
- r11       : EXPECT differences confined to (a) the one sanctioned
               assertion-site edit and (b) NEW top-level definitions.
"""
import ast
import subprocess
import sys
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
DOC = "<DOCSTR>"


def git_show(rev, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{path}"],
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout


def strip_docstrings(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                body[0].value = ast.Constant(value=DOC, kind=None)
    return tree


def top_level_map(src):
    tree = strip_docstrings(ast.parse(src))
    out = {}
    for node in tree.body:
        key = (type(node).__name__, getattr(node, "name", None))
        out[key] = ast.dump(node)
    return out


def compare(rel, expect_same):
    head = git_show("HEAD", rel)
    work = (REPO / rel).read_text(encoding="utf-8")
    h, w = top_level_map(head), top_level_map(work)
    added = [k for k in w if k not in h]
    removed = [k for k in h if k not in w]
    changed = [k for k in h if k in w and h[k] != w[k]]
    print(f"\n=== {rel} ===")
    print(f"  HEAD top-level defs: {len(h)}  WORK: {len(w)}")
    print(f"  ADDED   : {added}")
    print(f"  REMOVED : {removed}")
    print(f"  CHANGED : {changed}")
    ok = True
    if removed:
        print("  !! REMOVED top-level definitions")
        ok = False
    if expect_same and (added or changed):
        print("  !! expected prose-only (no AST change)")
        ok = False
    print(f"  verdict: {'OK' if ok else 'FAIL'}")
    return ok, changed, added, removed


def main():
    allok = True
    for rel in ("tests/test_remediation_r9.py", "tests/test_remediation_r10.py"):
        ok, *_ = compare(rel, expect_same=True)
        allok &= ok
    ok, changed, added, removed = compare("tests/test_remediation_r11.py", expect_same=False)
    allok &= ok
    print("\n-- r11 changed functions (expected: exactly the sanctioned assertion-site edit) --")
    for k in changed:
        print("   ", k)
    print("-- r11 added functions (expected: the disclosure-prose test + the G3 scan + self-test) --")
    for k in added:
        print("   ", k)

    # also compare the MODULE-level (non-function) statements of r11
    head = git_show("HEAD", "tests/test_remediation_r11.py")
    work = (REPO / "tests/test_remediation_r11.py").read_text(encoding="utf-8")
    hs = [ast.dump(n) for n in strip_docstrings(ast.parse(head)).body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    ws = [ast.dump(n) for n in strip_docstrings(ast.parse(work)).body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    print("\n-- r11 module-level statements --")
    print("   HEAD:", len(hs), "WORK:", len(ws))
    for stmt in ws:
        if stmt not in hs:
            print("   NEW module-level stmt:", stmt[:160])
    for stmt in hs:
        if stmt not in ws:
            print("   GONE module-level stmt:", stmt[:160])
    print("\nOVERALL prose-only checks:", "OK" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
