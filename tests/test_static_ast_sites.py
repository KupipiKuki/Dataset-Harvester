"""LEVER-GUARD-1 iteration 2 — zero-leak at the two residual static ast
sites + the "every static ast site is suppressed" claim pin.

QAQC iteration-1 FAILURES 1 (upheld): the module has SIX static
ast.parse / ast.literal_eval call sites — slice_python_functions (5),
classify_test_payload's literal_eval and parse pair (1/2),
_python_deprecation_reasons (6), _io_exec_gate_reason (3) and
_io_exec_parse_pairs (4). Iteration 1 wrapped only sites 1-4; the two
PRODUCTION sites (raw-code slicing; python freshness) each leaked a
<unknown>:N SyntaxWarning on invalid-escape input. Under the owner
adjudication option (a) iteration 2 wraps both in the same local
warnings.catch_warnings() + simplefilter("ignore", SyntaxWarning) idiom
(suppression only — zero behavior change), and this file PINS the claim
so a future unsuppressed site fails the suite (the QAQC mutation M3
class):

- direct zero-leak tests reaching BOTH wrapped sites, each with a
  non-vacuity probe (the raw ast primitive DOES warn here) and a
  behavior-unchanged proof (records/reasons identical under an
  "error" SyntaxWarning filter — an unwrapped site would raise there —
  plus the detection and SyntaxError branches pinned);
- a module-AST scan asserting every static ast site sits inside a
  warnings.catch_warnings() context, with the exact expected site
  census (5 functions / 6 calls);
- a six-site functional matrix: invalid-escape input through every
  site records ZERO total SyntaxWarnings.

Crafted fixtures only; nothing here opens the state DB, the network or
the corpus.
"""

import ast
import sys
import warnings
from collections import Counter
from pathlib import Path
from typing import Any, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh

# Sources carrying INVALID escape sequences in string constants: CPython
# 3.14 emits <unknown>:N SyntaxWarning while folding them (measured —
# every non-vacuity probe below). The escape text is deliberately in
# BOTH a module-level constant line and inside the sliced function body.
BAD_SOURCE = (
    "x = 'a\\*'\n"
    "def greet(name):\n"
    "    greeting = 'b\\s'\n"
    "    padded = greeting.lstrip()\n"
    "    return padded + name\n"
)
BAD_IO_ELEM = "{'input': 'a\\*', 'output': 'b\\s'}"  # literal_eval site input
BAD_FN_ELEM = "def t():\n    assert 'a\\*'\n"        # parse site input

# The site census the module must keep (function -> number of static
# ast.parse / ast.literal_eval call sites inside it).
EXPECTED_SITES = {
    "slice_python_functions": 1,
    "classify_test_payload": 2,
    "_python_deprecation_reasons": 1,
    "_io_exec_gate_reason": 1,
    "_io_exec_parse_pairs": 1,
}


def _syntax_warnings(caught: List[Any]) -> List[Any]:
    return [w for w in caught if issubclass(w.category, SyntaxWarning)]


def _raw_primitive_warns() -> None:
    """Non-vacuity: THIS interpreter really warns on the invalid-escape
    source through the raw primitive (the suppression pins live
    behavior, not a theoretical silence)."""
    with warnings.catch_warnings(record=True) as raw:
        warnings.simplefilter("always")
        try:
            ast.parse(BAD_SOURCE)
        except SyntaxError:  # pragma: no cover - source parses
            pass
    assert len(_syntax_warnings(raw)) >= 1


# ======================= site 5: slice_python_functions =======================


def test_iter2_slice_python_functions_zero_leak():
    """F2 site 5: an invalid-escape source through the PRODUCTION
    raw-code slicing path records ZERO SyntaxWarnings, and the slicing
    behavior is unchanged: the same records come back under an "error"
    SyntaxWarning filter (an unwrapped site would raise there — the
    M3-class mutation fails here), the sliced text still carries the
    original bytes, and the empty/no-record branches keep working."""
    _raw_primitive_warns()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        recs = gh.slice_python_functions(BAD_SOURCE)
    assert _syntax_warnings(caught) == [], (
        f"slice_python_functions leaked {len(_syntax_warnings(caught))}"
        " SyntaxWarnings")
    # behavior unchanged: exactly the one top-level def, sliced verbatim
    assert len(recs) == 1, recs
    header, code = recs[0]
    assert header.startswith("def greet(name):")
    assert "greeting = 'b\\s'" in header + code  # source text intact
    with warnings.catch_warnings():
        warnings.simplefilter("error", SyntaxWarning)
        assert gh.slice_python_functions(BAD_SOURCE) == recs
    # unparseable source still slices to nothing (except branch intact)
    assert gh.slice_python_functions("def broken(:\n") == []


# ==================== site 6: _python_deprecation_reasons ====================


def test_iter2_python_deprecation_reasons_zero_leak():
    """F2 site 6: an invalid-escape full_code through the python
    freshness deprecation checker records ZERO SyntaxWarnings with
    behavior unchanged: the clean source still yields NO reasons, the
    deprecated-symbol detection still fires, the SyntaxError branch
    still returns its single reason, and an "error" SyntaxWarning
    filter changes nothing (an unwrapped site would raise there — the
    M3-class mutation fails here)."""
    _raw_primitive_warns()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reasons = gh._python_deprecation_reasons(BAD_SOURCE)
    assert _syntax_warnings(caught) == [], (
        f"_python_deprecation_reasons leaked"
        f" {len(_syntax_warnings(caught))} SyntaxWarnings")
    assert reasons == []  # no deprecated symbols in the crafted source
    with warnings.catch_warnings():
        warnings.simplefilter("error", SyntaxWarning)
        assert gh._python_deprecation_reasons(BAD_SOURCE) == reasons
    # the detection path and the SyntaxError branch are untouched
    hit = gh._python_deprecation_reasons(
        "import numpy as np\nv = np.bool(1)\n"
    )
    assert hit == ["Deprecated API pattern: np.bool at line 2"]
    err = gh._python_deprecation_reasons("def broken(:\n")
    assert len(err) == 1 and err[0].startswith("SyntaxError")


# ===================== the claim pin (structural + total) =====================


def _module_tree() -> ast.Module:
    src = Path(gh.__file__).read_text(encoding="utf-8")
    with warnings.catch_warnings():  # belt: the module text parses clean
        warnings.simplefilter("ignore", SyntaxWarning)
        return ast.parse(src)


def _static_ast_calls(tree: ast.Module) -> List[ast.AST]:
    """Every ast.parse / ast.literal_eval CALL expression in the module."""
    sites = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "ast"
            and node.func.attr in ("parse", "literal_eval")
        ):
            sites.append(node)
    return sites


def _enclosing_function(tree: ast.Module, node: ast.AST) -> str:
    best = None
    for cand in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        if cand.lineno <= node.lineno <= (cand.end_lineno or cand.lineno):
            if best is None or cand.lineno > best.lineno:
                best = cand
    return best.name if best is not None else "<module>"


def _catch_warnings_spans(tree: ast.Module) -> List[tuple]:
    """(lineno, end_lineno) of every `with warnings.catch_warnings()...`
    statement in the module."""
    spans = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.With):
            continue
        for item in node.items:
            ce = item.context_expr
            if (
                isinstance(ce, ast.Call)
                and isinstance(ce.func, ast.Attribute)
                and ce.func.attr == "catch_warnings"
                and isinstance(ce.func.value, ast.Name)
                and ce.func.value.id == "warnings"
            ):
                spans.append((node.lineno, node.end_lineno or node.lineno))
    return spans


def test_every_static_ast_site_is_locally_suppressed():
    """The CLAIM, pinned structurally: the module's static ast site
    census is exactly EXPECTED_SITES (6 calls) and EVERY call sits
    inside a warnings.catch_warnings() context. A future unsuppressed
    static site — or an unwrap of an existing one (mutation M3) —
    fails here."""
    tree = _module_tree()
    sites = _static_ast_calls(tree)
    census = Counter(_enclosing_function(tree, s) for s in sites)
    assert dict(census) == EXPECTED_SITES, dict(census)
    assert len(sites) == 6
    spans = _catch_warnings_spans(tree)
    unsuppressed = [
        f"{_enclosing_function(tree, s)}@module:{s.lineno}"
        for s in sites
        if not any(lo <= s.lineno <= hi for lo, hi in spans)
    ]
    assert unsuppressed == [], f"UNSUPPRESSED static ast sites: {unsuppressed}"


def test_all_six_static_sites_zero_total_leaks():
    """The CLAIM, pinned behaviorally: invalid-escape input through
    ALL SIX static sites (both slice/freshness production paths, the
    two classifier primitives, the io_exec gate and the io_exec pair
    re-parse) records ZERO SyntaxWarnings in total — the QAQC probe's
    TOTAL_WARNINGS=2 class is closed (M3 mutation fails here: any
    unwrapped site leaks >= 1)."""
    _raw_primitive_warns()
    calls = [
        lambda: gh.slice_python_functions(BAD_SOURCE),
        lambda: gh.classify_test_payload([BAD_IO_ELEM]),   # literal_eval + parse
        lambda: gh._python_deprecation_reasons(BAD_SOURCE),
        lambda: gh._io_exec_gate_reason(BAD_SOURCE),
        lambda: gh._io_exec_parse_pairs([BAD_IO_ELEM]),
        lambda: gh.classify_test_payload([BAD_FN_ELEM]),
    ]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        results = [fn() for fn in calls]
    assert _syntax_warnings(caught) == [], (
        f"TOTAL_WARNINGS={len(_syntax_warnings(caught))} across the six"
        " static ast sites")
    # behavior unchanged at every site (values, not just silence)
    assert results[1] == "io_pairs"            # literal_eval shape intact
    assert results[5] == "executable_code"     # def-source classification intact
    assert results[4] == [("a\\*", "b\\s")]    # pair values (backslash kept)
    assert isinstance(results[0], list) and isinstance(results[2], list)
