"""Regression tests for remediation R-10 (AST slicer: decorators + async).

Covers AUDIT_REPORT finding M-1 (probes P2a/P2b) and the R-10 brief:

- Decorator lines are included in full_code: single, stacked, and
  multi-line decorator expressions are never clipped (probe P2a).
- ast.AsyncFunctionDef is harvested identically to ast.FunctionDef,
  including await / async-with bodies (probe P2b).
- Documented header decision: the header is the def line through the
  docstring and EXCLUDES decorator lines (the DECORATORS + HEADER stay
  a strict prefix of full_code; undecorated functions are byte-identical
  to pre-R-10 on LF/CRLF sources — the RC2 row-split corrections
  excepted: sources carrying \f/\v/\x1c-class page terminators now slice
  per the tokenizer instead of splitlines' over-split).
- Window bounds (4 <= span <= max_lines) count decorator lines, matching
  full_code semantics: 2 decorator lines + 39 def lines = 41 excluded;
  the 40-line boundary is included.
- Top-level-only policy pin: class methods and nested functions stay
  intentionally excluded.
- Interaction fences: R-6's token codemod never rewrites decorator
  ATTRIBUTES (@np.bool_validator survives while a genuine body np.bool is
  rewritten); R-7's freshness checker accepts decorated + async code and
  still catches deprecated symbols in the body; normalize_row's
  raw-code-file path consumes the new (header, full_code) shapes
  unchanged; the slice_python_functions signature is frozen (probes call
  it directly).

No network access; the `datasets` package is never imported.
"""

import inspect
import ast
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh


# ------------------------------------------------------ probe P2a / P2b
# Fixtures verbatim from qa_qc/probe_findings.py (Probe 2).

P2A_SRC = (
    "import functools\n\n"
    "@functools.lru_cache(maxsize=32)\n"
    "def fib(n: int) -> int:\n"
    '    """Cached fibonacci."""\n'
    "    if n < 2:\n"
    "        return n\n"
    "    return fib(n-1) + fib(n-2)\n"
)

P2B_SRC = (
    "async def fetch(session, url):\n"
    '    """Fetch a URL."""\n'
    "    async with session.get(url) as resp:\n"
    "        return await resp.text()\n"
)


def test_probe_p2a_decorator_present_in_full_code():
    """Probe P2a fails-to-reproduce: the @functools.lru_cache line is
    part of the harvested slice (semantics preserved end to end)."""
    sliced = gh.slice_python_functions(P2A_SRC)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert full_code.splitlines()[0] == "@functools.lru_cache(maxsize=32)"
    assert "@functools" in full_code
    # The probe's confirm-condition, inverted:
    assert not (sliced and "@functools" not in full_code)
    # Header (documented decision): def line through docstring, no decorator.
    assert header == 'def fib(n: int) -> int:\n    """Cached fibonacci."""'
    assert full_code.startswith("@functools.lru_cache(maxsize=32)\ndef fib")


def test_probe_p2b_async_harvested():
    """Probe P2b fails-to-reproduce: async def is harvested, with its
    await / async-with body intact."""
    assert gh.slice_python_functions(P2B_SRC) != []
    sliced = gh.slice_python_functions(P2B_SRC)
    header, full_code = sliced[0]
    assert full_code.startswith("async def fetch(session, url):")
    assert "async with session.get(url) as resp:" in full_code
    assert "await resp.text()" in full_code
    assert header == 'async def fetch(session, url):\n    """Fetch a URL."""'


# ------------------------------------------------------------- decorators


def test_single_decorator_in_full_code():
    src = (
        "@staticmethod\n"
        "def build(cfg):\n"
        '    """Build from cfg."""\n'
        "    return object()\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert full_code.splitlines()[0] == "@staticmethod"
    assert "@staticmethod" not in header
    assert full_code == (
        "@staticmethod\ndef build(cfg):\n"
        '    """Build from cfg."""\n'
        "    return object()"
    )


def test_stacked_decorators_in_full_code_in_source_order():
    src = (
        "@app.route('/x')\n"
        "@functools.lru_cache(maxsize=8)\n"
        "@requires_auth\n"
        "def handler():\n"
        '    """Handle."""\n'
        "    return 'ok'\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    got = full_code.splitlines()[:3]
    assert got == ["@app.route('/x')", "@functools.lru_cache(maxsize=8)", "@requires_auth"]
    # Stack order is preserved: the outermost decorator is the first line.
    assert full_code.index("@app.route('/x')") < full_code.index("@functools.lru_cache")
    assert header == 'def handler():\n    """Handle."""'


def test_decorated_header_excludes_decorators_but_stays_prefix():
    """Documented header decision (flagged for audit): header = def line
    through docstring; decorators live in full_code only. The DECORATORS
    + HEADER stay a strict prefix of full_code so the NCM pair stays
    coherent."""
    src = (
        "@deco(a=1)\n"
        "def f(x: int) -> int:\n"
        '    """Doc."""\n'
        "    return x\n"
    )
    header, full_code = gh.slice_python_functions(src)[0]
    assert header == 'def f(x: int) -> int:\n    """Doc."""'
    assert "@deco" not in header
    # Strict-prefix coherence: full_code = decorators + header + rest.
    assert full_code.startswith("@deco(a=1)\n" + header)


def test_decorated_without_docstring_header_is_signature_only():
    src = (
        "@retry(times=3)\n"
        "def call(url):\n"
        "    timeout = 30\n"
        "    return url\n"
    )
    header, full_code = gh.slice_python_functions(src)[0]
    assert header == "def call(url):"
    assert full_code == "@retry(times=3)\ndef call(url):\n    timeout = 30\n    return url"


# ------------------------------------------------------------------ async


def test_async_decorated_harvested():
    src = (
        "@aio.timeout(10)\n"
        "async def worker(q):\n"
        '    """Drain the queue."""\n'
        "    while q:\n"
        "        item = await q.get()\n"
        "        await handle(item)\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert full_code.splitlines()[0] == "@aio.timeout(10)"
    assert "async def worker(q):" in full_code
    assert "await handle(item)" in full_code
    assert header == 'async def worker(q):\n    """Drain the queue."""'


@pytest.mark.parametrize(
    "src,first_line",
    [
        # Standard multi-line decorator: the expression's first token sits on
        # the '@' line (verified on CPython 3.14) — no clipping.
        (
            "import functools\n\n"
            "def _base(fn):\n"
            "    return fn\n\n"
            "@functools.wraps(\n"
            "    _base\n"
            ")\n"
            "def greet(name: str) -> str:\n"
            '    """Greet."""\n'
            '    return f"hi {name}"\n',
            "@functools.wraps(",
        ),
        # Exotic spelling: '@' followed by a line-broken parenthesized
        # expression — the AST anchors BELOW the '@' line; the slicer must
        # still pull the start back to the '@'.
        (
            "@(\n"
            "    staticmethod\n"
            ")\n"
            "def norm(v):\n"
            '    """Normalize."""\n'
            "    return v\n",
            "@(",
        ),
    ],
)
def test_multiline_decorator_expression_not_clipped(src, first_line):
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert full_code.splitlines()[0] == first_line
    # The whole decorator expression survives to its closing line.
    assert "staticmethod\n)" in full_code or "_base\n)" in full_code
    # The slice must remain parseable Python (no torn fragment).
    ast.parse(full_code)


# --------------------------------------------------------- window bounds
# The 4 <= span <= max_lines window counts DECORATOR lines because
# full_code includes them (consistent semantics, per the R-10 brief).


def _decorated_func_src(num_def_lines: int, decorator_lines: Tuple[str, ...]) -> str:
    """A `def f():` spanning exactly num_def_lines source lines (def line
    + num_def_lines-1 one-line body statements) under the given decorators."""
    lines = list(decorator_lines)
    lines.append("def f():")
    for i in range(num_def_lines - 1):
        lines.append(f"    x{i} = {i}")
    return "\n".join(lines) + "\n"


DECORATORS_2 = ("@dec_a", "@dec_b")


def test_window_excludes_41_span_two_decorators_plus_39_def_lines():
    """39 def lines + 2 decorator lines = span 41 > max_lines=40: excluded."""
    src = _decorated_func_src(39, DECORATORS_2)
    assert len(src.splitlines()) == 41
    assert gh.slice_python_functions(src) == []


def test_window_includes_exact_40_line_boundary_with_decorators():
    """Boundary pin: 38 def lines + 2 decorator lines = span 40 == max_lines."""
    src = _decorated_func_src(38, DECORATORS_2)
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert len(full_code.splitlines()) == 40
    assert full_code.splitlines()[0] == "@dec_a"


def test_window_exclusion_is_caused_by_decorator_counting():
    """Control: the same 39-line def WITHOUT decorators (span 39) fits —
    proving the exclusion above comes from decorators counting toward span."""
    src = _decorated_func_src(39, ())
    assert len(gh.slice_python_functions(src)) == 1


def test_window_lower_bound_counts_decorators():
    """4-line span now reachable via decorators: 2 decorator lines + def +
    one body line. Pre-R-10 the same source was a 2-line span (excluded)."""
    src = _decorated_func_src(2, DECORATORS_2)
    assert len(gh.slice_python_functions(src)) == 1


def test_window_custom_max_lines_applies_to_decorated_spans():
    src = _decorated_func_src(30, DECORATORS_2)  # span 32
    assert len(gh.slice_python_functions(src, max_lines=31)) == 0
    assert len(gh.slice_python_functions(src, max_lines=32)) == 1


# ---------------------------------------------------- top-level-only policy


def test_class_methods_and_nested_functions_excluded():
    """Explicit policy pin (audit M-1): only module-level defs are sliced;
    methods and nested functions are intentionally skipped."""
    src = (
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
    sliced = gh.slice_python_functions(src)
    # ONLY the top-level `outer` is harvested; the method and the nested
    # async function are policy-excluded.
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert header == "def outer():"
    assert full_code.startswith("def outer():")


# ------------------------------------------- pre-R-10 parity (fence)


def test_undecorated_sync_functions_byte_identical_to_pre_r10():
    """The existing test_python_ast_slicer fixture must yield exactly the
    pre-R-10 (header, full_code) pair — decorators/async change nothing
    for undecorated sync defs."""
    src = (
        "def calc_power(v: float, i: float) -> float:\n"
        '    """Computes apparent power."""\n'
        "    if v < 0:\n"
        "        raise ValueError('Voltage must be non-negative')\n"
        "    return v * i\n"
    )
    expected_header = (
        'def calc_power(v: float, i: float) -> float:\n    """Computes apparent power."""'
    )
    expected_full_code = (
        "def calc_power(v: float, i: float) -> float:\n"
        '    """Computes apparent power."""\n'
        "    if v < 0:\n"
        "        raise ValueError('Voltage must be non-negative')\n"
        "    return v * i"
    )
    assert gh.slice_python_functions(src) == [(expected_header, expected_full_code)]


def test_slice_python_functions_signature_unchanged():
    """Fence: qa_qc/probe_findings.py calls slice_python_functions
    directly, so the public signature (and the max_lines=40 default) is
    frozen."""
    sig = inspect.signature(gh.slice_python_functions)
    params = list(sig.parameters.values())
    assert [p.name for p in params] == ["source_code", "max_lines"]
    assert params[0].annotation is str
    assert params[1].default == 40


# ----------------------------------------------- interaction fence: R-6


def test_codemod_immune_to_decorator_attributes():
    """R-6 fence: a decorator line containing a deprecated-adjacent
    ATTRIBUTE (@np.bool_validator) is never rewritten — token/attribute
    equality protects it — while a genuine np.bool usage in the body IS
    rewritten by the same pass."""
    src = (
        "import numpy as np\n\n"
        "@np.bool_validator(strict=True)\n"
        "def cast(x):\n"
        '    """Cast using the removed numpy bool."""\n'
        "    flag = np.bool(x)\n"
        "    return bool(x) and flag\n"
    )
    # The detector likewise never flags the decorator attribute itself.
    reasons = gh._python_deprecation_reasons(src)
    assert len(reasons) == 1
    assert "np.bool" in reasons[0]
    assert "validator" not in reasons[0]

    rewritten, rules = gh._rewrite_deprecated_code(src)
    assert rules == ["np.bool->bool"]
    assert "@np.bool_validator(strict=True)" in rewritten  # decorator untouched
    assert "flag = bool(x)" in rewritten  # the genuine usage was rewritten
    # Everything outside the rewritten span survives byte-for-byte.
    assert rewritten.count("@np.bool_validator") == 1


def test_codemod_noop_when_only_decorator_attribute_mentions_symbol():
    src = (
        "import numpy as np\n\n"
        "@np.int_check\n"
        "def parse(v):\n"
        "    return int(v)\n"
    )
    assert gh._rewrite_deprecated_code(src) == (src, [])
    assert gh._python_deprecation_reasons(src) == []


# ----------------------------------------------- interaction fence: R-7


def test_check_freshness_accepts_decorated_and_async_records():
    """R-7 fence: ast.parse handles decorated + async slices — no
    quarantine regression for the newly harvested shapes."""
    for code in (
        gh.slice_python_functions(P2A_SRC)[0][1],
        gh.slice_python_functions(P2B_SRC)[0][1],
    ):
        rec = {"full_code": code}
        fresh, reasons = gh.check_freshness(rec, "python")
        assert fresh is True
        assert reasons == []


def test_check_freshness_still_catches_body_symbols_in_decorated_code():
    """The checker sees THROUGH the decorator lines: a deprecated symbol in
    the body of a decorated/async function still quarantines."""
    src = (
        "@deco\n"
        "async def legacy(df):\n"
        "    return list(df.iteritems())\n"
    )
    rec = {"full_code": src}
    fresh, reasons = gh.check_freshness(rec, "python")
    assert fresh is False
    assert any("iteritems" in r for r in reasons)


# --------------------------------------- interaction fence: normalize_row


def test_normalize_row_raw_code_file_path_harvests_decorated_and_async():
    """Consumer fence: normalize_row's raw-code-file path consumes the new
    (header, full_code) pairs unchanged — record shape identical to the
    existing contract, decorators/async flow through."""
    row = {"content": P2A_SRC + "\n" + P2B_SRC}
    schema: Dict[str, Any] = {
        "accept": True,
        "header_col": None,
        "target_col": "content",
        "test_col": None,
        "is_raw_code_file": True,
    }
    out = gh.normalize_row(row, "python", "org/deco-async", schema)
    assert len(out) == 2
    codes = [r["full_code"] for r in out]
    assert any(c.startswith("@functools.lru_cache") for c in codes)
    assert any(c.startswith("async def fetch") for c in codes)
    for rec in out:
        assert set(rec.keys()) == {"domain", "header", "full_code", "unit_tests", "source_dataset"}
        assert rec["domain"] == "python"
        assert rec["source_dataset"] == "org/deco-async"
        assert rec["unit_tests"] == []
        assert rec["header"]  # non-empty per the header policy
        assert rec["header"] in rec["full_code"]  # prefix coherence
        assert rec["full_code"].startswith(("@", "async def"))


def test_normalize_row_max_chars_still_bounds_decorated_slices():
    """max_chars applies to the decorator-inclusive full_code (consistent
    window semantics): a decorated slice over the cap is dropped."""
    long_body = "\n".join(f"    x{i} = {i}" for i in range(60))
    src = f"@dec_a\ndef big():\n{long_body}\n    return 0\n"
    schema: Dict[str, Any] = {
        "accept": True,
        "header_col": None,
        "target_col": "content",
        "test_col": None,
        "is_raw_code_file": True,
    }
    out = gh.normalize_row({"content": src}, "python", "org/big", schema, max_chars=50)
    assert out == []


# --------------------------------------------------------------- helpers


def test_slice_results_type_is_list_of_pairs() -> None:
    sliced: List[Tuple[str, str]] = gh.slice_python_functions(P2A_SRC)
    assert isinstance(sliced, list)
    assert all(isinstance(t, tuple) and len(t) == 2 for t in sliced)


# --------------------- auditor RC2 + QAQC F1: tokenizer-exact rows
#
# str.splitlines() breaks lines on \f / \v / \x1c… terminators the Python
# tokenizer does NOT treat as line breaks, desynchronizing the row list
# from ast linenos (silent record loss, auditor RC2). The SHIPPED row
# model is re.split(r"\r\n|\r|\n") — the C tokenizer behind ast.parse
# exactly: \f never splits (the ff fix), bare \r splits (the F1
# regression fixed), and \r\n is consumed as ONE terminator. (The
# interim iter-2 split("\n") + rstrip("\r") variant was REJECTED by
# QAQC F1 — it under-split bare-\r sources — and must not return.)


def test_form_feed_page_break_between_functions_yields_both_slices():
    """RC2 acceptance (a), mirroring qa_qc/reports/R-10_iter1_ff_probe.py
    verbatim: pre-fix, the ff page break desynced the rows so function b's
    header resolved to the empty ff line and the record was silently
    dropped (1 slice). Now BOTH slices return, headers and bodies intact."""
    src = (
        "def a():\n"
        "    x = 1\n"
        "    y = 2\n"
        "    return x + y\n"
        "\x0c\n"
        "def b():\n"
        "    y = 2\n"
        "    z = 3\n"
        "    return y + z\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 2
    assert [h for h, _ in sliced] == ["def a():", "def b():"]
    assert sliced[0][1] == "def a():\n    x = 1\n    y = 2\n    return x + y"
    assert sliced[1][1] == "def b():\n    y = 2\n    z = 3\n    return y + z"
    # The ff page-break line itself belongs to neither slice.
    assert "\x0c" not in sliced[0][1] and "\x0c" not in sliced[1][1]


def test_form_feed_inside_docstring_keeps_body_line():
    """RC2 acceptance (b): a form feed inside a docstring is NOT a line
    break to the tokenizer — the docstring line stays whole (ff preserved
    in the header text) and the body line after it is kept intact."""
    src = (
        "def paginated(x):\n"
        '    """Intro.\x0c\n'
        "    More text.\n"
        '    """\n'
        "    return x\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert '"""Intro.\x0c' in header  # docstring line kept whole, ff preserved
    assert "More text." in header
    assert header.count('"""') == 2  # opening + closing survive
    assert "    return x" in full_code  # body line intact
    ast.parse(full_code)  # the slice remains parseable Python


def test_crlf_source_slices_byte_identical_to_lf_source():
    """Parity pin: the row split consumes \r\n as ONE terminator, so
    CRLF-source output is byte-identical to the LF twin — record content
    hashes (split ownership, dedup, presence) do not shift."""
    lf = (
        "@deco(a=1)\n"
        "def f(x: int) -> int:\n"
        '    """Doc."""\n'
        "    return x\n"
    )
    crlf = lf.replace("\n", "\r\n")
    assert "\r" not in crlf.replace("\r\n", "")  # sanity: pure CRLF source
    assert gh.slice_python_functions(crlf) == gh.slice_python_functions(lf)
    header, full_code = gh.slice_python_functions(crlf)[0]
    assert "\r" not in header and "\r" not in full_code
    assert header == 'def f(x: int) -> int:\n    """Doc."""'
    assert full_code == (
        "@deco(a=1)\ndef f(x: int) -> int:\n    \"\"\"Doc.\"\"\"\n    return x"
    )


# ------------------------------------- iter-3 (QAQC F1): the four \r shapes
#
# CPython's tokenizer breaks source lines on \r\n, bare \r, AND \n (ast
# linenos increment on all three) but NOT on \f. The row split in
# slice_python_functions mirrors that model exactly (re.split of
# "\r\n|\r|\n"), so CR-only sources slice as cleanly as LF/CRLF ones —
# the iter-2 split("\n") patch regressed all four shapes below to the
# silent-loss class (qa_qc/reports/R-10_iter2_qa.md, finding F1).


def test_cr_only_decorated_function_harvested_with_decorator():
    """F1 shape (a): a CR-only decorated function yields ONE slice —
    iter-2 returned 0 (silent record loss); the decorator is in
    full_code and excluded from the header (documented decision)."""
    src = "@deco(x)\rdef f(y):\r    z = y\r    w = z\r    return w\r"
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert full_code == "@deco(x)\ndef f(y):\n    z = y\n    w = z\n    return w"
    assert header == "def f(y):"
    assert "@deco" not in header
    ast.parse(full_code)


def test_cr_only_undecorated_function_clean_header():
    """F1 shape (b): a CR-only undecorated function yields ONE CLEAN
    slice — iter-2 returned a degenerate record whose header == full_code
    == the whole source; the header is the def line, not the source."""
    src = "def g(v):\r    a = v\r    b = a\r    return b\r"
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert header == "def g(v):"
    assert header != full_code
    assert full_code == "def g(v):\n    a = v\n    b = a\n    return b"
    assert "\r" not in header and "\r" not in full_code


def test_cr_only_two_functions_both_sliced_no_swallowing():
    """F1 shape (c): two CR-only functions yield TWO slices — iter-2
    returned ONE record swallowing both functions whole."""
    src = (
        "def a():\r    x = 1\r    x2 = 2\r    return x\r"
        "def b():\r    y = 1\r    y2 = 2\r    return y\r"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 2
    assert [h for h, _ in sliced] == ["def a():", "def b():"]
    assert sliced[0][1] == "def a():\n    x = 1\n    x2 = 2\n    return x"
    assert sliced[1][1] == "def b():\n    y = 1\n    y2 = 2\n    return y"


def test_mixed_crlf_cr_source_headers_contain_no_body_lines():
    """F1 shape (d): a mixed CRLF+CR source slices with the header
    stopping at the docstring — iter-2's desync let body lines (and a
    raw \\r) leak into the header."""
    src = 'def s(t):\r    """Doc."""\r\n    a = t\r\n    b = a\r\n    return b\r\n'
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert header == 'def s(t):\n    """Doc."""'
    assert "    a = t" not in header  # no body lines in the header
    assert "\r" not in header
    assert full_code == 'def s(t):\n    """Doc."""\n    a = t\n    b = a\n    return b'
    ast.parse(full_code)


def test_cr_only_output_byte_identical_to_lf_and_crlf_twins():
    """Hash-stability pin: the same logical source in CR-only, CRLF, and
    LF terminator styles yields byte-identical (header, full_code) pairs
    — record content hashes (split ownership, dedup, presence) are stable
    across all three terminator spellings."""
    lf = (
        "@deco(a=1)\n"
        "def f(x: int) -> int:\n"
        '    """Doc."""\n'
        "    return x\n"
    )
    cr = lf.replace("\n", "\r")
    crlf = lf.replace("\n", "\r\n")
    expected = [
        (
            'def f(x: int) -> int:\n    """Doc."""',
            '@deco(a=1)\ndef f(x: int) -> int:\n    """Doc."""\n    return x',
        )
    ]
    assert gh.slice_python_functions(cr) == expected
    assert gh.slice_python_functions(crlf) == expected
    assert gh.slice_python_functions(lf) == expected
    for header, full_code in gh.slice_python_functions(cr):
        assert "\r" not in header and "\r" not in full_code


