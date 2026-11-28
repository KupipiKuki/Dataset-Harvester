"""R-11 iteration-3: AST identity after normalising docstrings away."""
import ast, io, sys, subprocess, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "qa_qc" / "reports"

cur = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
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
    assert base_lines[idx:idx + len(expect)] == expect
    out.extend(base_lines[old_pos:idx])
    for l in body:
        if l.startswith("-"):
            continue
        out.append(l[1:] if l[:1] in "+ " else l)
    old_pos = idx + len(expect)
out.extend(base_lines[old_pos:])
iter2 = "\n".join(out)


class Strip(ast.NodeTransformer):
    def _strip(self, node):
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            node.body[0].value.value = "<DOCSTRING>"
        return self.generic_visit(node)

    visit_Module = _strip
    visit_FunctionDef = _strip
    visit_AsyncFunctionDef = _strip
    visit_ClassDef = _strip


def norm(src):
    tree = Strip().visit(ast.parse(src))
    return ast.dump(tree, include_attributes=False)


a, b = norm(iter2), norm(cur)
print("AST (docstrings normalised) IDENTICAL iter2 vs iter3:", a == b)
if a != b:
    import difflib
    for l in list(difflib.unified_diff(a.split(", "), b.split(", "), lineterm="", n=2))[:60]:
        print("  ", l)

# also: AST of the CURRENT module vs the BASE (053c96b) -> what code changed in R-11 overall
base_txt = base_b.decode("utf-8")
c, d = norm(base_txt), norm(cur)
print("AST (docstrings normalised) identical 053c96b vs current:", c == d)
if c != d:
    import difflib
    diff = list(difflib.unified_diff(c.split(", "), d.split(", "), lineterm="", n=0))
    print("   (differing AST fragments:", len([l for l in diff if l[:1] in "+-"]), ")")

# R-11 code surface: the module's executable statements that mention seq_len / verifier
hits = []
for node in ast.walk(ast.parse(cur)):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in ("derive_max_chars", "_apply_verifier_strategies"):
            hits.append((node.func.id, node.lineno))
print("R-11 live call sites:", hits)
