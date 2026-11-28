"""R-14 iteration-3 — behavior-change proof for the MODULE (RC2 gate).

The auditor's gate: RC2 is prose-only, so the module delta vs the
iter-2 final bytes must be comments/docstrings ONLY — 0 CODE-token
deltas.  (The r14 TEST file changed for RC1/RC3; that is not behavior
of the shipped module and is diffed separately by the auditor.)

Proof, three layers:
  1. blob/byte delta vs the iter-2 snapshot (expected: nonzero),
  2. token-stream diff with COMMENT/formatting tokens excluded — every
     differing token must be a STRING, and every differing STRING must
     sit at a docstring position (verified against the ast docstring
     line map),
  3. ast.dump with all docstrings neutralized — byte-identical, the
     decisive behavior-identity line (same method as the iter-2 QAQC
     gate 3, d88e6c04... both sides).
"""
import ast
import difflib
import hashlib
import subprocess
import sys
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CUR = REPO / "gemma_dataset_harvester.py"
ITER2 = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\r14_iter3\iter2_final_module.py")

SKIP_TOKENS = {
    tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE,
    tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER,
}
DOCSTRING_NODES = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def filtered_tokens(path: Path):
    """Code-token stream with formatting tokens excluded.

    The comparison KEY is (type, string) only — line numbers are carried
    as metadata for docstring classification, never compared (prose
    edits shift lines; that is not a token delta)."""
    with open(path, "rb") as fh:
        toks = [
            (tok.type, tok.string, tok.start[0])
            for tok in tokenize.tokenize(fh.readline)
            if tok.type not in SKIP_TOKENS
        ]
    keys = [(typ, txt) for typ, txt, _ in toks]
    lines = [line for _, _, line in toks]
    return keys, lines


def docstring_lines(tree: ast.AST):
    """Line numbers of every docstring's first line, with owner names."""
    owners = {}
    for node in ast.walk(tree):
        if isinstance(node, DOCSTRING_NODES):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                name = getattr(node, "name", "<module>")
                owners[body[0].lineno] = name
    return owners


def neutralized_dump(path: Path) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, DOCSTRING_NODES):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                body[0].value.value = ""
    return ast.dump(tree)


def blob(path: Path) -> str:
    return subprocess.run(
        ["git", "hash-object", str(path)], capture_output=True, text=True
    ).stdout.strip()


print("== 1. blob/byte delta vs iter-2 final ==")
cur_bytes = CUR.read_bytes()
old_bytes = ITER2.read_bytes()
print(f"iter-2 final: {len(old_bytes)} bytes  blob={blob(ITER2)}")
print(f"iter-3     : {len(cur_bytes)} bytes  blob={blob(CUR)}")
print(f"byte delta : {len(cur_bytes) - len(old_bytes):+d}")

print()
print("== 2. token-stream diff (COMMENT/formatting excluded; key = (type, string)) ==")
old_keys, old_lines = filtered_tokens(ITER2)
cur_keys, cur_lines = filtered_tokens(CUR)
print(f"filtered tokens: iter-2={len(old_keys)}  iter-3={len(cur_keys)}")

cur_doc_lines = docstring_lines(ast.parse(CUR.read_text(encoding="utf-8")))
old_doc_lines = docstring_lines(ast.parse(ITER2.read_text(encoding="utf-8")))

matcher = difflib.SequenceMatcher(a=old_keys, b=cur_keys, autojunk=False)
code_token_deltas = 0
string_deltas = []
for tag, i1, i2, j1, j2 in matcher.get_opcodes():
    if tag == "equal":
        continue
    for (typ, txt), line in list(zip(old_keys[i1:i2], old_lines[i1:i2])) + \
            list(zip(cur_keys[j1:j2], cur_lines[j1:j2])):
        if typ == tokenize.STRING:
            in_doc = line in old_doc_lines or line in cur_doc_lines
            string_deltas.append((line, in_doc, txt[:60]))
        else:
            code_token_deltas += 1
            print(f"  !! CODE token delta: type={tokenize.tok_name[typ]} line={line} {txt[:60]!r}")

non_doc = [d for d in string_deltas if not d[1]]
print(f"differing STRING tokens: {len(string_deltas)}  "
      f"at docstring positions: {len(string_deltas) - len(non_doc)}  "
      f"NOT at docstring positions: {len(non_doc)}")
for line, in_doc, txt in string_deltas:
    owner = cur_doc_lines.get(line, old_doc_lines.get(line, "?"))
    print(f"   {'docstring' if in_doc else 'NON-DOC!!'} line {line:5d} ({owner}): {txt!r}")
print(f"CODE-token deltas (non-STRING, non-COMMENT): {code_token_deltas}")

print()
print("== 3. ast.dump with docstrings neutralized ==")
old_dump = neutralized_dump(ITER2)
cur_dump = neutralized_dump(CUR)
print(f"iter-2 sha1 = {hashlib.sha1(old_dump.encode()).hexdigest()}")
print(f"iter-3 sha1 = {hashlib.sha1(cur_dump.encode()).hexdigest()}")
identical = old_dump == cur_dump
print(f"IDENTICAL (docstrings stripped): {identical}")

print()
ok = code_token_deltas == 0 and not non_doc and identical
print("RESULT: " + ("BEHAVIOUR-IDENTICAL — module delta is comments/docstrings only"
      if ok else "BEHAVIOUR CHANGED — REJECT"))
sys.exit(0 if ok else 1)
