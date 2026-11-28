"""R-11 iteration-3: prove iteration-3 changed PROSE ONLY (AST identity)."""
import ast, io, sys, subprocess, difflib
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "qa_qc" / "reports"

cur = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")

# reconstruct iteration-2 from base + the iteration-2 artifact (same routine as verify.py)
base_b = subprocess.run(["git", "show", "053c96b:gemma_dataset_harvester.py"],
                         capture_output=True).stdout
raw = (REPORTS / "R-11_iter2_module_u0.diff").read_bytes()
txt = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8")
for codec in ("cp437", "cp1252", "latin-1"):
    try:
        cand = txt.encode(codec).decode("utf-8")
    except Exception:
        continue
    if "\ufffd" not in cand and "\u0393" not in cand:
        txt = cand
        break
lines = [l.rstrip("\r") for l in txt.split("\n")]
if lines and lines[-1] == "":
    lines.pop()

import re
base_lines = base_b.decode("utf-8").split("\n")
out, old_pos, i, n = [], 0, 0, len(lines)
while i < n:
    if not lines[i].startswith("@@"):
        i += 1
        continue
    m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", lines[i])
    o_start, o_len = int(m.group(1)), int(m.group(2) or 1)
    i += 1
    body, consumed = [], 0
    while i < n and not lines[i].startswith("@@"):
        l = lines[i]
        if l.startswith("\\"):
            i += 1
            continue
        if l.startswith("-"):
            consumed += 1; body.append(l)
        elif l.startswith("+"):
            body.append(l)
        elif l.startswith(" ") or l == "":
            consumed += 1; body.append(l)
        else:
            break
        i += 1
    idx = o_start - 1 if o_len > 0 else o_start
    expect = [l[1:] for l in body if l.startswith("-") or l.startswith(" ")]
    assert base_lines[idx:idx + len(expect)] == expect, "ctx mismatch"
    out.extend(base_lines[old_pos:idx])
    for l in body:
        if l.startswith("-"):
            continue
        out.append(l[1:] if l[:1] in "+ " else l)
    old_pos = idx + len(expect)
out.extend(base_lines[old_pos:])
iter2 = "\n".join(out)

print("iteration-2 module reconstructed:", len(iter2), "bytes")
print("current module                  :", len(cur), "bytes")

a = ast.dump(ast.parse(iter2), include_attributes=False)
b = ast.dump(ast.parse(cur), include_attributes=False)
print("AST IDENTICAL (iteration-2 vs iteration-3):", a == b)
if a != b:
    for l in list(difflib.unified_diff(a.split(", "), b.split(", "), lineterm="", n=2))[:80]:
        print("   ", l)

# docstring deltas (the three RC1 regions) + any other docstring changes
ai = ast.parse(iter2); bi = ast.parse(cur)


def docstrings(tree):
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            d = ast.get_docstring(node, clean=False)
            if d:
                out[(type(node).__name__, getattr(node, "name", "<module>"),
                     getattr(node, "lineno", 0))] = d
    return out


da, db = docstrings(ai), docstrings(bi)
print()
print("docstring nodes: iter2 =", len(da), " iter3 =", len(db))
changed = []
for k in da:
    if k in db and da[k] != db[k]:
        changed.append((k, da[k], db[k]))
print("changed docstrings:", len(changed))
for k, x, y in changed:
    print(f"   {k[0]} {k[1]!r} @old-line {k[2]}")
    print("     OLD:", x.replace("\n", " | ")[:300])
    print("     NEW:", y.replace("\n", " | ")[:300])
missing = [k for k in da if k not in db]
added = [k for k in db if k not in da]
print("docstring nodes removed:", missing)
print("docstring nodes added  :", added)

# REPO_YAML definition
t = (REPO / "tests" / "test_remediation_r11.py").read_text(encoding="utf-8")
for line in t.split("\n"):
    if "REPO_YAML" in line and "=" in line:
        print("  ", line)
