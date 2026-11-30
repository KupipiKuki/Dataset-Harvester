"""Regression tests for LIVE-1 (markdown code-fence stripping).

Task row (LIVE_WORK_PLAN.md section LIVE-1, verbatim): "Strip one wrapping
markdown code fence before AST/exec verification and record construction".

Live evidence (live/LIVE_RUN_NOTES.md finding 2, 2026-11-29 smoke): 130
records quarantined, 103 from flytech/python-codes-25k, all with
"SyntaxError: invalid syntax (<unknown>, line 1)" — the pipeline executed
the markdown fence text itself, so every fenced instruction record died in
the python_ast freshness check and the dataset ended HARVESTED_EMPTY.

The fix is a single choke point: normalize_row runs its raw target through
the pure helper gh._strip_code_fence BEFORE both the raw-code-file slicing
path and the record construction, so the stored full_code, the freshness
verifier, and sha256(full_code) (split ownership, dedup, presence) all see
the same clean text. Items pinned here:

- A fenced ```python snippet is stripped and harvests (criterion 1) and the
  record passes the python_ast_exec freshness check (the python_ast
  strategy: built-in AST detector in this suite's pinned world).
- A bare ``` fence behaves identically (criterion 2); CRLF fences strip to
  LF (criterion 3); blank lines around/inside the fence strip (criterion 4).
- Unfenced targets are byte-identical to the pre-LIVE-1 output — same
  record, same content hash (criterion 5).
- Internal triple backticks are never over-stripped: `print("```")` as the
  first line is not a fence line, and a triple-backtick line inside a
  fenced body survives (criterion 6).
- An empty fenced block strips to "" and yields no record, the same as an
  empty target (criterion 7).
- is_raw_code_file=True with a fenced full file slices the inner function
  byte-identically to the unfenced clean file (criterion 8).
- The content hash is computed on the stripped code (criterion 9).
- The helper is pure and idempotent: clean text is a no-op and stripping
  twice never double-strips (criterion 10).

No network access; the `datasets` package is never imported.
"""

import hashlib
import sys
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh


# ------------------------------------------------------------ local fixtures

# QA-style schema (the r10/r15 normalize_row pattern): no header, no tests.
QA_SCHEMA: Dict[str, Any] = {
    "accept": True,
    "header_col": None,
    "target_col": "content",
    "test_col": None,
}

RAW_CODE_SCHEMA: Dict[str, Any] = {
    "accept": True,
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}

# A 4-line top-level function: exactly at the slicer's 4 <= span window
# floor (def line through the final return), with a docstring so the
# header is non-empty.
RAW_FILE_SRC = (
    "def add(a, b):\n"
    '    """Return the sum of a and b."""\n'
    "    total = a + b\n"
    "    return total"
)

FENCED_PY = "```python\nprint(1)\n```"


def _qa_record(full_code: str, dataset_id: str = "org/fenced") -> Dict[str, Any]:
    """The exact record the pre-LIVE-1 generic path built for a clean
    target — constructed independently of normalize_row so the
    byte-identity pins in criterion 5 do not borrow the code under test."""
    return {
        "domain": "python",
        "header": "",
        "full_code": full_code,
        "unit_tests": [],
        "source_dataset": dataset_id,
    }


# ----------------------------------------------------------------- criteria


def test_fenced_python_snippet_is_stripped_and_harvestable():
    """C1: ```python\\nprint(1)\\n``` yields ONE record whose full_code is
    the clean body, and the record passes the python_ast_exec freshness
    check (the python_ast strategy; built-in AST world per conftest)."""
    out = gh.normalize_row({"content": FENCED_PY}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    assert out[0] == _qa_record("print(1)")
    assert "```" not in out[0]["full_code"]
    fresh, reasons = gh.check_freshness(out[0], "python")
    assert fresh is True
    assert reasons == []


def test_bare_fence_is_stripped():
    """C2: a bare ``` fence (no language tag) behaves identically to the
    tagged one — same single clean record."""
    bare = "```\nprint(1)\n```"
    out = gh.normalize_row({"content": bare}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    # identical to the tagged-fence record modulo nothing: same record
    assert out[0] == _qa_record("print(1)")
    # the helper itself agrees
    assert gh._strip_code_fence(bare) == "print(1)"


def test_crlf_fence_strips_to_lf():
    """C3: CRLF fences strip to LF — the newline normalization happens only
    when a pair is stripped, and the record carries no \\r at all."""
    crlf = "```python\r\nprint(1)\r\n```"
    out = gh.normalize_row({"content": crlf}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    assert "\r" not in out[0]["full_code"]
    # helper-level: the stripped result is the LF form, byte-equal to the
    # LF-fenced stripped result
    assert gh._strip_code_fence(crlf) == gh._strip_code_fence(FENCED_PY) == "print(1)"
    # an interior bare-\r line break normalizes too (R-10 tokenizer split)
    assert gh._strip_code_fence("```python\r\nx = 1\ry = 2\r\n```") == "x = 1\ny = 2"


def test_fence_with_surrounding_blank_lines():
    """C4: blank lines before the opening fence, after the closing fence,
    and just inside the pair all strip; internal indentation is preserved."""
    padded = "\n\n```python\nprint(1)\n```\n\n"
    out = gh.normalize_row({"content": padded}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    # helper-level: surrounding blanks OUTSIDE the pair are ignored even
    # when the caller has not pre-stripped
    assert gh._strip_code_fence("\n\n" + FENCED_PY + "\n\n\n") == "print(1)"
    # blank lines just INSIDE the pair go with the .strip("\\n") rule...
    assert gh._strip_code_fence("```python\n\n\nprint(1)\n\n\n```") == "print(1)"
    # ...while INTERNAL INDENTATION of body lines is preserved
    assert gh._strip_code_fence("```python\n    x = 1\n    y = 2\n```") == "    x = 1\n    y = 2"


def test_unfenced_text_is_byte_identical():
    """C5: an unfenced target passes through byte-identical — the record
    equals the pre-LIVE-1 construction and the content hash is unchanged."""
    clean = "print(1)"
    out = gh.normalize_row({"content": clean}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0] == _qa_record("print(1)")
    # helper: byte-identical (no normalization, no trimming) — including a
    # whitespace-padded unfenced body (the CALLER owns the outer .strip())
    padded_clean = "  print(1)  \n\n"
    assert gh._strip_code_fence(padded_clean) == padded_clean
    # hash unchanged: sha256(full_code) over the untouched text
    assert gh._content_sha256(out[0]["full_code"]) == hashlib.sha256(b"print(1)").hexdigest()


def test_internal_triple_backticks_are_not_stripped():
    """C6: internal fences are never over-stripped. `print("```")` as the
    first line is NOT a fence line (code precedes the backticks); a bare
    triple-backtick line inside a fenced body survives."""
    # no leading fence -> byte-identical even though the text ENDS with a
    # bare fence line (never strip a trailing fence alone)
    tricky = 'print("```")\nx = 1\n```'
    assert gh._strip_code_fence(tricky) == tricky
    out = gh.normalize_row({"content": tricky}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == tricky
    # a triple-backtick line INSIDE a fenced body survives the strip
    fenced_internal = "```python\ns = '```\nprint(s)\n```"
    assert gh._strip_code_fence(fenced_internal) == "s = '```\nprint(s)"
    out2 = gh.normalize_row({"content": fenced_internal}, "python", "org/fenced", dict(QA_SCHEMA))
    assert len(out2) == 1
    assert out2[0]["full_code"] == "s = '```\nprint(s)"
    assert "```" in out2[0]["full_code"]


def test_empty_fenced_block_yields_no_record():
    """C7: an empty fenced block strips to "" and yields no record — the
    same behavior as an empty (pre-LIVE-1: whitespace-only) target."""
    out = gh.normalize_row({"content": "```python\n\n```"}, "python", "org/fenced", dict(QA_SCHEMA))
    assert out == []
    # helper: empty body -> ""
    assert gh._strip_code_fence("```python\n\n```") == ""
    assert gh._strip_code_fence("```python\n```") == ""
    # an open-tag-only line is NOT a pair and stays byte-identical
    assert gh._strip_code_fence("```python") == "```python"


def test_fenced_raw_code_file_slices_inner_function():
    """C8: is_raw_code_file=True with a fenced full file slices the inner
    function — the fence is removed BEFORE slice_python_functions, and the
    sliced records are identical to the unfenced clean file's records."""
    fenced_file = "```python\n" + RAW_FILE_SRC + "\n```"
    out = gh.normalize_row({"content": fenced_file}, "python", "org/raw", dict(RAW_CODE_SCHEMA))
    clean_out = gh.normalize_row({"content": RAW_FILE_SRC}, "python", "org/raw", dict(RAW_CODE_SCHEMA))
    assert len(out) == 1
    # byte-identical to slicing the clean (unfenced) file
    assert out == clean_out
    rec = out[0]
    assert rec["full_code"].startswith("def add(")
    assert rec["header"].startswith("def add(")
    assert rec["header"] in rec["full_code"]
    assert "```" not in rec["full_code"]
    assert rec["unit_tests"] == []
    # and the sliced code is fresh through the python_ast strategy
    fresh, reasons = gh.check_freshness(rec, "python")
    assert fresh is True
    assert reasons == []


def test_content_hash_uses_clean_code():
    """C9: the content hash is computed on the stripped code — for the
    simple case it equals sha256("print(1)") and differs from the hash of
    the fenced text, so split ownership follows the clean text."""
    out = gh.normalize_row({"content": FENCED_PY}, "python", "org/fenced", dict(QA_SCHEMA))
    clean_sha = gh._content_sha256(out[0]["full_code"])
    assert out[0]["full_code"] == "print(1)"
    assert clean_sha == hashlib.sha256("print(1)".encode("utf-8")).hexdigest()
    assert clean_sha != gh._content_sha256(FENCED_PY)
    # the same holds through the raw-code-file slicing path: the hash is
    # taken over the fence-free slice
    fenced_file = "```python\n" + RAW_FILE_SRC + "\n```"
    out_raw = gh.normalize_row({"content": fenced_file}, "python", "org/raw", dict(RAW_CODE_SCHEMA))
    assert gh._content_sha256(out_raw[0]["full_code"]) == gh._content_sha256(RAW_FILE_SRC)


def test_strip_helper_is_pure_and_idempotent():
    """C10: the helper is pure and idempotent — stripping clean (unfenced)
    code is a byte-identical no-op, stripping twice never double-strips,
    and repeated calls on the same input are deterministic."""
    # no-op on clean text, including indented multi-line bodies
    for clean in ("print(1)", "    x = 1\n    y = 2", "def f():\n    return 1", ""):
        assert gh._strip_code_fence(clean) == clean
    # stripping twice == stripping once for the standard fenced shape
    once = gh._strip_code_fence(FENCED_PY)
    twice = gh._strip_code_fence(once)
    assert once == "print(1)"
    assert twice == once
    # deterministic across repeated calls on the same input
    assert gh._strip_code_fence(FENCED_PY) == gh._strip_code_fence(FENCED_PY) == once
    # idempotent across the CRLF and padded variants too
    for fenced in ("```python\r\nprint(1)\r\n```", "\n\n" + FENCED_PY + "\n\n"):
        assert gh._strip_code_fence(gh._strip_code_fence(fenced)) == gh._strip_code_fence(fenced)
