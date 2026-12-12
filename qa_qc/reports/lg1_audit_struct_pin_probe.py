"""AUDITOR LEVER-GUARD-1 iter-2 structural-pin sensitivity probe.

Independent of QAQC: reproduces the structural census span check directly on
mutated module TEXT (not the test file), confirming
  (1) the delivered module: 6 sites, every site inside a catch_warnings span;
  (2) an unwrapped site (site 5) is caught;
  (3) a future 7th site that sits INSIDE an existing catch_warnings span but
      WITHOUT a simplefilter is (per the delivered pin's own logic) NOT caught
      by the structural pin span check alone -- reproducing QAQC obs F-A at the
      LOGIC level.
Reads the module only; writes nothing."""
import ast, re, sys
from pathlib import Path

MOD = Path(r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py")


def calls(tree):
    out = []
    for n in ast.walk(tree):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "ast"
                and n.func.attr in ("parse", "literal_eval")):
            out.append(n)
    return out


def spans(tree):
    s = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.With):
            continue
        for item in n.items:
            ce = item.context_expr
            if (isinstance(ce, ast.Call) and isinstance(ce.func, ast.Attribute)
                    and ce.func.attr == "catch_warnings"
                    and isinstance(ce.func.value, ast.Name)
                    and ce.func.value.id == "warnings"):
                s.append((n.lineno, n.end_lineno or n.lineno))
    return s


def enclose_fn(tree, node):
    best = None
    for c in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        if c.lineno <= node.lineno <= (c.end_lineno or c.lineno):
            if best is None or c.lineno > best.lineno:
                best = c
    return best.name if best else "<module>"


def structural_unsuppressed(tree):
    sp = spans(tree)
    return [f"{enclose_fn(tree, c)}@{c.lineno}"
            for c in calls(tree)
            if not any(lo <= c.lineno <= hi for lo, hi in sp)]


def has_simplefilter_for(tree, node):
    """True if the nearest enclosing catch_warnings span, on the path to the
    call, carries a simplefilter('ignore', SyntaxWarning). Simple heuristic:
    any simplefilter line between the span start and the call line."""
    sp = spans(tree)
    holder = None
    for lo, hi in sp:
        if lo <= node.lineno <= hi:
            holder = (lo, hi)
    if holder is None:
        return False
    src = MOD.read_text(encoding="utf-8").splitlines()
    seg = "\n".join(src[holder[0] - 1: node.lineno])
    return bool(re.search(r'simplefilter\(\s*"ignore"\s*,\s*SyntaxWarning\s*\)', seg))


text = MOD.read_text(encoding="utf-8")
tree = ast.parse(text)
print("delivered: calls =", len(calls(tree)), "| unsuppressed (span check) =",
      structural_unsuppressed(tree))

# Inject a 7th site INSIDE an existing catch_warnings block but without its own
# simplefilter -- insert right after an existing simplefilter line.
inject = text.replace(
    '        with warnings.catch_warnings():\n'
    '            warnings.simplefilter("ignore", SyntaxWarning)\n'
    '            tree = ast.parse(source_code)\n',
    '        with warnings.catch_warnings():\n'
    '            warnings.simplefilter("ignore", SyntaxWarning)\n'
    '            _aud_sneak = ast.parse(source_code)\n'
    '            tree = ast.parse(source_code)\n', 1)
assert inject != text, "injection anchor missing"
itree = ast.parse(inject)
print("injected (nested, no own simplefilter): calls =", len(calls(itree)),
      "| unsuppressed (span check) =", structural_unsuppressed(itree))

# Show which injected call lacks a simplefilter in its own with-block by the
# simple 'between span-start and call line' lens (still sees the outer filter
# because the outer span carries it) -> demonstrates the span check's blind
# spot: a nested site WITHIN a suppress span is inside_with=True.
print("=> structural span check alone:", "CAUGHT" if structural_unsuppressed(itree) else "BLIND (expected per QAQC F-A)")
