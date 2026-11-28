"""R-14 iter-3 QAQC: INDEPENDENT behaviour-change proof (gate 4).

Inputs:
  CUR  = the shipped module (working tree)
  ITER2= the coder's iter-2 snapshot (temp dir)
         -- AUTHENTICATED FIRST against the blob hash I recorded in my
            own iter-2 report (qa_qc/reports/R-14_iter2_qa.md §1.6:
            gemma_dataset_harvester.py blob == 7330fa41...), and against
            the iter-2 byte size (244771) / CR=0 / LF=5024 I recorded
            there.  Only then is it used as the iter-2 baseline.

Layers:
  1. authentication of the iter-2 snapshot (blob / size / EOL)
  2. line-level diff -> the changed regions (claimed: 4 prose regions)
  3. token-stream diff (own implementation, COMMENT/format excluded):
     every differing token must be a STRING at a docstring position
  4. ast.dump with docstrings neutralized -> byte-identical, and the
     digest must ALSO equal the digest I measured in iter-2
     (d88e6c0497d7db8951279357a1ab2c8638a6defd) -> the R-14 behaviour
     set is unchanged since iter-1 (which I audited end to end)
"""

import ast
import difflib
import hashlib
import subprocess
import sys
import tokenize
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
CUR = REPO / "gemma_dataset_harvester.py"
ITER2 = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\r14_iter3\iter2_final_module.py")

MY_ITER2_BLOB = "7330fa410d4bae034d839699a46d0ef944738ad2"
MY_ITER2_BYTES = 244771
MY_ITER2_AST_SHA1 = "d88e6c0497d7db8951279357a1ab2c8638a6defd"

SKIP = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
        tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER}
DOC_NODES = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def blob(p: Path) -> str:
    return subprocess.run(["git", "hash-object", str(p)], capture_output=True,
                           text=True).stdout.strip()


def toks(p: Path):
    with open(p, "rb") as fh:
        raw = [(t.type, t.string, t.start[0]) for t in tokenize.tokenize(fh.readline)]
    filtered = [(ty, s) for ty, s, _ in raw if ty not in SKIP]
    lines = [ln for _, _, ln in raw if _ not in SKIP] if False else \
            [ln for ty, s, ln in raw if ty not in SKIP]
    return filtered, lines


def doc_map(p: Path):
    out = {}
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, DOC_NODES):
            b = node.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                    and isinstance(b[0].value.value, str):
                out[b[0].lineno] = getattr(node, "name", "<module>")
    return out


def neutral(p: Path) -> str:
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, DOC_NODES):
            b = node.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                    and isinstance(b[0].value.value, str):
                b[0].value.value = ""
    return ast.dump(tree)


def strip_docstrings(tree: ast.AST) -> ast.AST:
    """EXACTLY my iter-2 method (qa_qc/reports/R-14_iter2_ast_equiv.py:36):
    remove the docstring Expr node entirely -> node.body = body[1:] or [Pass]."""
    for node in ast.walk(tree):
        if isinstance(node, DOC_NODES):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return tree


def strip_digest(p: Path) -> str:
    d = ast.dump(strip_docstrings(ast.parse(p.read_text(encoding="utf-8"))),
                 annotate_fields=True, include_attributes=False)
    return hashlib.sha1(d.encode()).hexdigest()


def main() -> None:
    print("== 1. authenticate the iter-2 snapshot against MY iter-2 record ==")
    b = blob(ITER2)
    data = ITER2.read_bytes()
    print(f"   blob            = {b}")
    print(f"   my iter-2 blob  = {MY_ITER2_BLOB}   match={b == MY_ITER2_BLOB}")
    print(f"   bytes           = {len(data)} (my iter-2 record {MY_ITER2_BYTES}) "
          f"match={len(data) == MY_ITER2_BYTES}")
    print(f"   CR count        = {data.count(chr(13).encode())}  LF count = "
          f"{data.count(chr(10).encode())}")
    cur = CUR.read_bytes()
    print(f"   current module  = {len(cur)} bytes, CR={cur.count(chr(13).encode())}, "
          f"LF={cur.count(chr(10).encode())}, blob={blob(CUR)}")

    print("\n== 2. line-level diff: which regions changed? ==")
    old_lines = ITER2.read_text(encoding="utf-8").splitlines()
    new_lines = CUR.read_text(encoding="utf-8").splitlines()
    sm = difflib.SequenceMatcher(a=old_lines, b=new_lines, autojunk=False)
    ins = dele = 0
    regions = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        regions.append((tag, i1 + 1, i2, j1 + 1, j2))
        ins += j2 - j1
        dele += i2 - i1
    print(f"   numstat iter-2 -> iter-3 : +{ins} / -{dele}   (coder claims +22/0)")
    print(f"   changed regions: {len(regions)}")
    for tag, i1, i2, j1, j2 in regions:
        print(f"     {tag:7s} iter2 {i1}-{i2}  ->  iter3 {j1}-{j2}")
        for ln in new_lines[j1 - 1:j2]:
            print(f"        + {ln}")
    # classify: are any of the changed lines CODE (non-comment, non-docstring)?
    print("\n== 3. token-stream diff (own implementation) ==")
    old_keys, old_ln = toks(ITER2)
    new_keys, new_ln = toks(CUR)
    print(f"   filtered tokens: iter-2={len(old_keys)} iter-3={len(new_keys)}")
    odoc, ndoc = doc_map(ITER2), doc_map(CUR)
    m = difflib.SequenceMatcher(a=old_keys, b=new_keys, autojunk=False)
    code_deltas = 0
    str_deltas = []
    for tag, i1, i2, j1, j2 in m.get_opcodes():
        if tag == "equal":
            continue
        for (ty, s), ln in list(zip(old_keys[i1:i2], old_ln[i1:i2])) + \
                list(zip(new_keys[j1:j2], new_ln[j1:j2])):
            if ty == tokenize.STRING:
                str_deltas.append((ln, ln in odoc or ln in ndoc, s[:70]))
            else:
                code_deltas += 1
                print(f"   !! CODE token delta: {ty} line {ln} {s[:60]!r}")
    nondoc = [d for d in str_deltas if not d[1]]
    print(f"   differing STRING tokens = {len(str_deltas)}; at docstring positions = "
          f"{len(str_deltas) - len(nondoc)}; NOT at docstring positions = {len(nondoc)}")
    for ln, ind, s in str_deltas:
        owner = ndoc.get(ln, odoc.get(ln, "?"))
        print(f"      {'docstring' if ind else 'NON-DOC!!'} line {ln} ({owner})")
    print(f"   CODE-token deltas = {code_deltas}")

    print("\n== 4. ast.dump with docstrings neutralized ==")
    od, nd = neutral(ITER2), neutral(CUR)
    print(f"   iter-2 sha1 = {hashlib.sha1(od.encode()).hexdigest()}")
    print(f"   iter-3 sha1 = {hashlib.sha1(nd.encode()).hexdigest()}")
    print(f"   IDENTICAL   = {od == nd}")
    print(f"   my iter-2 recorded AST sha1 (iter-1 vs iter-2) = {MY_ITER2_AST_SHA1}")
    print(f"   iter-3 digest == my iter-2 digest = "
          f"{hashlib.sha1(nd.encode()).hexdigest() == MY_ITER2_AST_SHA1}")
    # the COMPARABLE digest: my own iter-2 method (docstring Expr node REMOVED)
    s2 = strip_digest(ITER2)
    s3 = strip_digest(CUR)
    print(f"   [my iter-2 method] iter-2 sha1 = {s2}")
    print(f"   [my iter-2 method] iter-3 sha1 = {s3}")
    print(f"   [my iter-2 method] IDENTICAL    = {s2 == s3}")
    print(f"   [my iter-2 method] iter-3 == MY_ITER2_AST_SHA1 (d88e6c04...) = "
          f"{s3 == MY_ITER2_AST_SHA1}")
    print(f"   => the R-14 behaviour set is unchanged since iter-1 (which I audited) = "
          f"{s3 == MY_ITER2_AST_SHA1}")

    ok = (code_deltas == 0 and not nondoc and od == nd
          and s2 == s3
          and s3 == MY_ITER2_AST_SHA1
          and b == MY_ITER2_BLOB)
    print("\nRESULT: " + ("BEHAVIOUR-IDENTICAL (iter-3 == iter-2 == iter-1, prose-only delta)"
                           if ok else "PROBLEM"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
