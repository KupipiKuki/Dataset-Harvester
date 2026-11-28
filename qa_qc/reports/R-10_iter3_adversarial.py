"""QAQC R-10 iter-3 ADVERSARIAL matrix (verifier-authored, independent of the coder).

Covers:
  * tokenizer line-model fidelity of the new row split (re.split(r"\\r\\n|\\r|\\n"))
  * the four F1 bare-CR shapes (post-fix behaviour)
  * CR / CRLF / LF twin byte-identity + content-hash stability
  * RC2 carry-forward: LF and CRLF output byte-identical to the ORIGINAL
    splitlines-based slicer at 1fc57b5 (existing corpus semantics)
  * tokenizer-exotic separators (\\f, \\v, \\x85, U+2028) inside/outside literals
  * edge safety (empty, no trailing newline, syntax error)
  * header/full_code contract coherence (decorator prefix, top-level policy)

Run:  python qa_qc/reports/R-10_iter3_adversarial.py
"""

import ast as _ast
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

fails = []
notes = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        fails.append(name)


def note(text):
    notes.append(text)
    print(f"[NOTE] {text}")


# ---------------------------------------------------------------- base slicer
def load_base_slicer():
    """Exec the 1fc57b5 slice_python_functions (splitlines-based) in isolation."""
    src = subprocess.check_output(
        ["git", "show", "1fc57b5:gemma_dataset_harvester.py"], cwd=str(REPO), text=True
    )
    mod = _ast.parse(src)
    fn = next(
        n
        for n in mod.body
        if isinstance(n, _ast.FunctionDef) and n.name == "slice_python_functions"
    )
    seg = _ast.get_source_segment(src, fn)
    ns = {"ast": _ast, "List": List, "Tuple": Tuple}
    exec(compile(seg, "<base-1fc57b5>", "exec"), ns)  # noqa: S102
    return ns["slice_python_functions"]


base_slice = load_base_slicer()

# =========================================================== 1. F1 four shapes
F1_SHAPES = {
    "(a) decorated CR-only": (
        "@deco(x)\rdef f(y):\r    z = y\r    w = z\r    return w\r",
        1,
        "@deco(x)\ndef f(y):\n    z = y\n    w = z\n    return w",
        "def f(y):",
    ),
    "(b) undecorated CR-only": (
        "def g(v):\r    a = v\r    b = a\r    return b\r",
        1,
        "def g(v):\n    a = v\n    b = a\n    return b",
        "def g(v):",
    ),
}
for label, (src, n_expected, full_expected, hdr_expected) in F1_SHAPES.items():
    got = gh.slice_python_functions(src)
    ok = (
        len(got) == n_expected
        and got[0][1] == full_expected
        and got[0][0] == hdr_expected
        and "\r" not in got[0][0]
        and "\r" not in got[0][1]
    )
    check(f"F1 shape {label}: {n_expected} clean slice, header anchored at def", ok,
          f"got={got!r}")

# (c) two CR-only functions -> 2 slices
src_c = ("def a():\r    x = 1\r    x2 = 2\r    return x\r"
         "def b():\r    y = 1\r    y2 = 2\r    return y\r")
got_c = gh.slice_python_functions(src_c)
check("F1 shape (c) two CR-only functions -> 2 slices, no swallowing",
      len(got_c) == 2
      and [h for h, _ in got_c] == ["def a():", "def b():"]
      and got_c[0][1] == "def a():\n    x = 1\n    x2 = 2\n    return x"
      and got_c[1][1] == "def b():\n    y = 1\n    y2 = 2\n    return y",
      f"got={got_c!r}")

# (d) mixed CRLF + CR
src_d = 'def s(t):\r    """Doc."""\r\n    a = t\r\n    b = a\r\n    return b\r\n'
got_d = gh.slice_python_functions(src_d)
check("F1 shape (d) mixed CRLF+CR -> clean header, no body lines, no stray \\r",
      len(got_d) == 1
      and got_d[0][0] == 'def s(t):\n    """Doc."""'
      and got_d[0][1] == 'def s(t):\n    """Doc."""\n    a = t\n    b = a\n    return b'
      and "\r" not in got_d[0][0] and "\r" not in got_d[0][1],
      f"got={got_d!r}")

# =============================================== 2. tokenizer line-model fidelity
# For every source shape, the row index must line up with ast linenos:
# rows[node.lineno-1] must be the 'def' line, and the slice must cover exactly
# the node's line span.
MODEL_CASES = {
    "LF": "def f():\n    a = 1\n    b = 2\n    return a + b\n",
    "CRLF": "def f():\r\n    a = 1\r\n    b = 2\r\n    return a + b\r\n",
    "CR": "def f():\r    a = 1\r    b = 2\r    return a + b\r",
    "mixed CRLF+CR+LF": "def f():\r\n    a = 1\r    b = 2\n    return a + b\n",
    "form feed page break": "def f():\n    a = 1\n    b = 2\n    return a + b\n\x0c\ndef g():\n    c = 1\n    d = 2\n    return c + d\n",
    "ff inside docstring": 'def f():\n    """Doc.\x0c\n    more"""\n    a = 1\n    return a\n',
    "vt inside string": 'def f():\n    s = "a\x0bb"\n    a = 1\n    return a\n',
    "NEL inside string": 'def f():\n    s = "a\x85b"\n    a = 1\n    return a\n',
    "U+2028 inside string": 'def f():\n    s = "a\u2028b"\n    a = 1\n    return a\n',
    "bare CR inside triple-quoted string": 'def f():\n    """Doc\rwith CR"""\n    a = 1\n    return a\n',
}
for label, src in MODEL_CASES.items():
    rows = re.split(r"\r\n|\r|\n", src)
    try:
        tree = _ast.parse(src)
        parsed = True
    except SyntaxError as exc:
        tree = None
        parsed = f"SyntaxError: {exc}"
    if tree is None:
        check(f"line model [{label}]: unparseable -> safe []", gh.slice_python_functions(src) == [])
        continue
    fns = [n for n in tree.body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))]
    align = all(
        rows[n.lineno - 1].lstrip().startswith(("def ", "async def "))
        and n.end_lineno <= len(rows)
        for n in fns
    )
    check(f"line model [{label}]: ast linenos align with the row split", align,
          f"rows={len(rows)} fns={[(n.lineno, n.end_lineno) for n in fns]}")
    # every top-level function must be harvested (bodies intact, no mangling)
    got = gh.slice_python_functions(src)
    ok = len(got) == len(fns)
    for (hdr, full), n in zip(got, fns):
        ok = ok and full.splitlines()[-1].strip() == rows[n.end_lineno - 1].strip()
    check(f"line model [{label}]: all {len(fns)} top-level function(s) sliced, last body line intact", ok,
          f"got={len(got)} headers={[h for h, _ in got]}")

# ======================================= 3. CR / CRLF / LF twins: byte identity
TWIN_SRC = (
    "@deco(a=1)\n"
    "def f(x: int) -> int:\n"
    '    """Doc."""\n'
    "    return x\n"
)
twin_out = {}
for label, term in (("LF", "\n"), ("CRLF", "\r\n"), ("CR", "\r")):
    twin_out[label] = gh.slice_python_functions(TWIN_SRC.replace("\n", term))
hashes = {
    k: [hashlib.sha256(c.encode()).hexdigest() for _, c in v] for k, v in twin_out.items()
}
check("twins LF/CRLF/CR -> byte-identical (header, full_code)",
      twin_out["LF"] == twin_out["CRLF"] == twin_out["CR"],
      f"lf={twin_out['LF']!r}")
check("twins LF/CRLF/CR -> identical content hashes",
      hashes["LF"] == hashes["CRLF"] == hashes["CR"],
      f"hashes={ {k: v[0][:16] for k, v in hashes.items()} }")
check("twins: decorator retained in full_code, excluded from header",
      twin_out["CR"][0][0] == 'def f(x: int) -> int:\n    """Doc."""'
      and twin_out["CR"][0][1].startswith("@deco(a=1)\ndef f"),
      f"header={twin_out['CR'][0][0]!r}")

# ============ 4. RC2 carry-forward: LF/CRLF output == ORIGINAL splitlines slicer
# (existing corpus semantics; undecorated sync functions must not shift)
PARITY_CASES = [
    "def calc(v, i):\n    \"\"\"Doc.\"\"\"\n    if v < 0:\n        raise ValueError('x')\n    return v * i\n",
    "def a():\n    x = 1\n    y = 2\n    return x + y\n",
    "def b(x):\n    return x\n",
]
parity_ok = True
for src in PARITY_CASES:
    for term in ("\n", "\r\n"):
        variant = src.replace("\n", term)
        if gh.slice_python_functions(variant) != base_slice(variant):
            parity_ok = False
            note(f"PARITY DRIFT for {src!r} term={term!r}: "
                 f"new={gh.slice_python_functions(variant)!r} base={base_slice(variant)!r}")
check("RC2 carry-forward: LF and CRLF output byte-identical to the 1fc57b5 splitlines slicer",
      parity_ok)

# the comment's literal claim, measured two ways:
#   (i)  ROW LIST  : re.split(r"\r\n|\r|\n", src) vs src.splitlines()
#   (ii) SLICER OUT: gh.slice_python_functions(src) vs base_slice(src)
plain_lf = "def f():\n    return 1\n"
plain_crlf = plain_lf.replace("\n", "\r\n")
ff_lf = "def f():\n    return 1\n\x0c\ndef g():\n    return 2\n"
row_plain_lf = re.split(r"\r\n|\r|\n", plain_lf)
row_plain_crlf = re.split(r"\r\n|\r|\n", plain_crlf)
rows_equal_lf = row_plain_lf == plain_lf.splitlines()
rows_equal_crlf = row_plain_crlf == plain_crlf.splitlines()
rows_equal_ff = re.split(r"\r\n|\r|\n", ff_lf) == ff_lf.splitlines()
note(
    "comment claim 'byte-identical output to the original splitlines for LF and CRLF sources' "
    f"measured: ROW LIST equal for separator-free LF = {rows_equal_lf}, "
    f"for separator-free CRLF = {rows_equal_crlf} "
    f"(row lists differ ONLY by the trailing empty element: "
    f"re.split={row_plain_lf!r} vs splitlines={plain_lf.splitlines()!r}); "
    f"ROW LIST equal for an LF source containing \\f = {rows_equal_ff} "
    f"(splitlines over-splits on \\f — the intended fix); "
    f"SLICER OUTPUT identical to the 1fc57b5 splitlines slicer for LF/CRLF = {parity_ok} "
    "(see RC2 carry-forward check above)"
)
check(
    "comment claim scope: slicer OUTPUT is byte-identical to splitlines for LF/CRLF "
    "(row lists differ only by the trailing empty element, which never reaches the output)",
    parity_ok,
)
check(
    "comment claim scope (precise): re.split rows == splitlines rows for separator-free "
    "LF/CRLF up to the trailing empty element",
    row_plain_lf[:-1] == plain_lf.splitlines()
    and row_plain_crlf[:-1] == plain_crlf.splitlines(),
    f"re.split={row_plain_lf!r} splitlines={plain_lf.splitlines()!r}",
)

# =============================================== 5. edge safety (no IndexError)
EDGE = {
    "empty string": "",
    "whitespace only": "   \n\t\n",
    "no trailing newline": "def f():\n    a = 1\n    b = 2\n    return a + b",
    "trailing newline": "def f():\n    a = 1\n    b = 2\n    return a + b\n",
    "syntax error": "def f(:\n    pass\n",
    "decorator only, no def": "@deco\n",
    "single line": "x = 1\n",
}
for label, src in EDGE.items():
    try:
        got = gh.slice_python_functions(src)
        ok = isinstance(got, list)
        check(f"edge [{label}]: no exception, list result", ok, f"got={got!r}")
    except Exception as exc:  # noqa: BLE001
        check(f"edge [{label}]: no exception, list result", False, f"raised {exc!r}")

# =============================================== 6. contract coherence
src = "@deco(a=1)\ndef f(x: int) -> int:\n    \"\"\"Doc.\"\"\"\n    return x\n"
hdr, full = gh.slice_python_functions(src)[0]
check("contract: full_code starts with decorators + header (strict-prefix coherence)",
      full.startswith("@deco(a=1)\n" + hdr) and not full.startswith(hdr),
      f"header={hdr!r}")
exotic = "@(\n    staticmethod\n)\ndef norm(v):\n    \"\"\"Normalize.\"\"\"\n    return v\n"
got = gh.slice_python_functions(exotic)
check("contract: exotic '@(' decorator spelling still yields a coherent pair",
      len(got) == 1
      and got[0][1].startswith("@(\n    staticmethod\n)\n" + got[0][0])
      and got[0][0] == 'def norm(v):\n    """Normalize."""',
      f"got={got!r}")
cls = (
    "class C:\n"
    "    @staticmethod\n"
    "    def m(self):\n"
    '        """Method."""\n'
    "        return 1\n\n"
    "def outer():\n"
    "    async def inner():\n"
    "        return 2\n"
    "    return inner\n"
)
got = gh.slice_python_functions(cls)
check("policy: top-level only (methods and nested defs not separately sliced)",
      len(got) == 1 and got[0][0] == "def outer():", f"got={got!r}")

# window bound counts decorator lines (38 def lines + 2 decorator lines = span 40)
def _decorated_src(num_def_lines, decorators):
    out = list(decorators)
    out.append("def f():")
    for i in range(num_def_lines - 1):
        out.append(f"    x{i} = {i}")
    return "\n".join(out) + "\n"


span40 = _decorated_src(38, ("@dec_a", "@dec_b"))
span41 = _decorated_src(39, ("@dec_a", "@dec_b"))
check(
    "window: 2 decorator lines + 38 def lines (span 40) included; span 41 excluded",
    len(span40.splitlines()) == 40
    and len(gh.slice_python_functions(span40)) == 1
    and gh.slice_python_functions(span40)[0][1].splitlines()[0] == "@dec_a"
    and len(span41.splitlines()) == 41
    and len(gh.slice_python_functions(span41)) == 0,
    f"span40_lines={len(span40.splitlines())} span41_lines={len(span41.splitlines())}",
)

print(f"\nNOTES: {len(notes)}")
print(f"FAILURES: {len(fails)}")
if fails:
    for f in fails:
        print(f"  - {f}")
sys.exit(1 if fails else 0)
