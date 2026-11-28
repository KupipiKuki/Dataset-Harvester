"""R-15 iter1 QAQC: independent AST/prose-only verification of the module delta.

Checks:
  1. HEAD module vs worktree module: AST equality after docstring normalization.
  2. Token-level equality of the CODE (comments stripped, docstrings stripped).
  3. EOL audit: CR counts for every touched file.
  4. Byte-identity of the frozen files (git diff --exit-code per file).
"""
import ast
import io
import subprocess
import sys
import tokenize
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
MODULE = "gemma_dataset_harvester.py"

DOCSTR_PLACEHOLDER = "<DOCSTR>"


def git_show(rev, path):
    out = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{rev}:{path}"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return out.stdout


def strip_docstrings(tree):
    """Replace every docstring Constant with a placeholder (in place)."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                new = ast.Constant(value=DOCSTR_PLACEHOLDER, kind=None)
                body[0].value = new
    return tree


def docstring_spans(src):
    """(start, end) line/col spans of every docstring in the source."""
    spans = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                s = body[0].value
                spans.append(((s.lineno, s.col_offset), (s.end_lineno, s.end_col_offset)))
    return spans


def strip_comments_and_docstrings(src):
    """Return the code-only token stream (comments + docstrings removed)."""
    out = []
    spans = docstring_spans(src)

    def in_docstring(start, end):
        for (ds, de) in spans:
            if ds <= start and end <= de:
                return True
        return False

    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except tokenize.TokenError as exc:  # pragma: no cover
        return [f"TOKENIZE-ERROR {exc}"]
    for tok in toks:
        ttype, tstr, start, end, line = tok
        if ttype == tokenize.COMMENT:
            continue
        if ttype == tokenize.STRING and in_docstring(start, end):
            continue
        if ttype in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            continue
        out.append((ttype, tstr))
    return out


def main():
    head_src = git_show("HEAD", MODULE)
    work_src = (REPO / MODULE).read_text(encoding="utf-8")
    print(f"HEAD module bytes={len(head_src.encode('utf-8'))} worktree bytes={len(work_src.encode('utf-8'))}")

    head_norm = ast.dump(strip_docstrings(ast.parse(head_src)))
    work_norm = ast.dump(strip_docstrings(ast.parse(work_src)))
    print("AST-equal after docstring normalization:", head_norm == work_norm)
    if head_norm != work_norm:
        # show first difference region
        for i, (a, b) in enumerate(zip(head_norm, work_norm)):
            if a != b:
                print("  first AST divergence at char", i)
                print("  HEAD :", head_norm[max(0, i - 160):i + 160])
                print("  WORK :", work_norm[max(0, i - 160):i + 160])
                break
        print("  len head", len(head_norm), "len work", len(work_norm))

    head_code = strip_comments_and_docstrings(head_src)
    work_code = strip_comments_and_docstrings(work_src)
    print("CODE-token-stream identical (comments+docstrings stripped):", head_code == work_code)
    if head_code != work_code:
        for i, (a, b) in enumerate(zip(head_code, work_code)):
            if a != b:
                print("  first code divergence at token", i)
                print("  HEAD :", head_code[max(0, i - 6):i + 6])
                print("  WORK :", work_code[max(0, i - 6):i + 6])
                break
        print("  len head", len(head_code), "len work", len(work_code))

    # ---- EOL audit on every touched file ----
    touched = [
        "gemma_dataset_harvester.py",
        "tests/conftest.py",
        "tests/test_remediation_r15.py",
        "tests/test_remediation_r10.py",
        "tests/test_remediation_r11.py",
        "tests/test_remediation_r9.py",
    ]
    print("\n-- CR audit (CR count must be 0) --")
    for rel in touched:
        raw = (REPO / rel).read_bytes()
        cr = raw.count(b"\r")
        crlf = raw.count(b"\r\n")
        print(f"  {rel:34s} bytes={len(raw):8d} CR={cr:3d} CRLF={crlf:3d} LF={raw.count(chr(10).encode()):6d}")

    # ---- frozen-file byte identity ----
    frozen = [
        "tests/test_harvester.py",
        "tests/test_remediation_r1.py",
        "tests/test_remediation_r2.py",
        "tests/test_remediation_r3.py",
        "tests/test_remediation_r4.py",
        "tests/test_remediation_r5.py",
        "tests/test_remediation_r6.py",
        "tests/test_remediation_r7.py",
        "tests/test_remediation_r8.py",
        "tests/test_remediation_r12.py",
        "tests/test_remediation_r13.py",
        "categories.yaml",
        "requirements.txt",
        "qa_qc/probe_findings.py",
        "qa_qc/cycle_log.md",
        "README.md",
        "AUDIT_REPORT.md",
        "REMEDIATION_PLAN.md",
    ]
    print("\n-- frozen-file identity vs HEAD --")
    bad = []
    for rel in frozen:
        r = subprocess.run(["git", "-C", str(REPO), "diff", "--exit-code", "HEAD", "--", rel],
                           capture_output=True, text=True)
        head_blob = git_show("HEAD", rel).encode("utf-8")
        work_blob = (REPO / rel).read_bytes()
        same = head_blob == work_blob
        status = "IDENTICAL" if same else "DIFFERS"
        if not same:
            bad.append(rel)
        print(f"  {rel:34s} {status} (git-diff-exit={r.returncode})")
    print("frozen files differing:", bad)

    # ---- git status / untracked ----
    print("\n-- git status --")
    print(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"],
                         capture_output=True, text=True).stdout)
    print("-- numstat --")
    print(subprocess.run(["git", "-C", str(REPO), "diff", "--numstat"],
                         capture_output=True, text=True).stdout)


if __name__ == "__main__":
    sys.exit(main())
