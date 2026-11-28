"""QAQC R-10 iter-3 fuzz: terminator-mix invariance of the slicer output.

For a random program (N top-level functions, optional decorators, optional
async, optional docstring) rendered with an arbitrary per-newline mix of
\\n / \\r\\n / \\r, the slicer output must be IDENTICAL to the LF twin
(header and full_code), because the row split mirrors the tokenizer's
universal-newline model and the output is re-joined with "\\n".

Also checks exotic terminator sequences ("\\r\\r\\n", "\\n\\r", "\\r\\n\\r").

Run:  python qa_qc/reports/R-10_iter3_fuzz.py
"""

import ast
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

TERMS = ["\n", "\r\n", "\r"]
random.seed(20261127)
fails = []

# ---------------------------------------------------------- exotic sequences
# Invariant (not a hardcoded string): the slice's lines must correspond 1:1
# to the TOKENIZER's view of the node's lines. CPython's translate_newlines
# turns "\r\r\n" / "\n\r" into TWO line breaks, so the tokenizer really does
# see an empty line there - the slicer must reproduce it, not swallow it.
EXOTIC = {
    "\\r\\r\\n": "def f():\r\r\n    a = 1\r\n    b = 2\r\n    return a + b\r\n",
    "\\n\\r": "def f():\n\r    a = 1\r    b = 2\r    return a + b\r",
    "\\r\\n\\r": "def f():\r\n\r    a = 1\r    b = 2\r    return a + b\r",
}
import re  # noqa: E402

for label, src in EXOTIC.items():
    rows = gh.slice_python_functions(src)
    tree = ast.parse(src)
    fn = tree.body[0]
    tok_rows = re.split(r"\r\n|\r|\n", src)
    expect_lines = tok_rows[fn.lineno - 1: fn.end_lineno]
    ok = (
        len(rows) == 1
        and rows[0][0] == "def f():"
        and rows[0][1].splitlines() == expect_lines
        and len(rows[0][1].splitlines()) == fn.end_lineno - fn.lineno + 1
    )
    print(f"[{'PASS' if ok else 'FAIL'}] exotic terminator {label}: ast span="
          f"({fn.lineno},{fn.end_lineno}) slicer lines={rows[0][1].splitlines() if rows else None} "
          f"tokenizer lines={expect_lines}" if rows else
          f"[FAIL] exotic terminator {label}: no slice")
    if not ok:
        fails.append(f"exotic {label}")

# ------------------------------------------------------------ random programs
for case in range(300):
    n_fns = random.randint(1, 3)
    lines = []
    for i in range(n_fns):
        if random.random() < 0.5:
            lines.append(random.choice(["@deco", "@deco(a=1)", "@functools.lru_cache(maxsize=4)"]))
        if random.random() < 0.4:
            lines.append("async def f%d(x):" % i)
        else:
            lines.append("def f%d(x):" % i)
        if random.random() < 0.6:
            lines.append('    """Doc %d."""' % i)
        n_body = random.randint(1, 3)
        for j in range(n_body):
            lines.append("    v%d = %d" % (j, j))
        lines.append("    return x")
    lf = "\n".join(lines) + "\n"

    # random terminator mix
    mixed = []
    for ch in lf:
        if ch == "\n":
            mixed.append(random.choice(TERMS))
        else:
            mixed.append(ch)
    mixed_src = "".join(mixed)

    got_lf = gh.slice_python_functions(lf)
    got_mix = gh.slice_python_functions(mixed_src)
    if got_lf != got_mix:
        fails.append(f"case {case}")
        print(f"[FAIL] case {case}: mix output != LF output\n  lf={got_lf!r}\n  mix={got_mix!r}")
        if len(fails) > 5:
            break
    # the AST must accept the mixed source with the same line model
    try:
        t_lf, t_mix = ast.parse(lf), ast.parse(mixed_src)
    except SyntaxError as exc:
        fails.append(f"case {case} parse")
        print(f"[FAIL] case {case}: mixed source unparseable: {exc}")
        break
    lin_lf = [(n.lineno, n.end_lineno) for n in t_lf.body if isinstance(n, ast.FunctionDef)]
    lin_mix = [(n.lineno, n.end_lineno) for n in t_mix.body if isinstance(n, ast.FunctionDef)]
    if lin_lf != lin_mix:
        fails.append(f"case {case} linenos")
        print(f"[FAIL] case {case}: ast linenos differ: {lin_lf} vs {lin_mix}")
        break

print(f"\nFAILURES: {len(fails)}")
sys.exit(1 if fails else 0)
