"""Regression tests for LIVE-3 (first-fenced-block extraction).

Task row (LIVE_WORK_PLAN.md section LIVE-3, verbatim): "Extract the
**first** fenced markdown block when prose precedes it (499 of 2,712 python
quarantine events)".

Live evidence (live/LIVE_RUN_NOTES.md finding 1, 2026-11-30 LIVE-2
production run): 2,712 python records quarantined. 0 still carry a wrapping
fence (LIVE-1 works); 499 contain a fenced block PRECEDED BY PROSE ("To
solve this, define a function:\\n```python\\n...\\n```") — recoverable by
extracting the first block; 2,213 have no fence at all and must stay
quarantined.

The fix extends the existing LIVE-1 helper `_strip_code_fence` (still the
single normalize_row choke point): when the pure wrapping-pair rule finds
no pair, the lines are scanned in order for the FIRST _FENCE_OPEN_RE line
and the NEXT _FENCE_CLOSE_RE line after it; the body between them is
returned. No opener, or opener with no closing line, -> the input is
returned byte-identical. The wrapping-pair rule still wins when both
apply (LIVE-1 behavior unchanged). Items pinned here:

- Prose + fenced ```python block -> one clean record that passes the
  python_ast freshness check (criterion 1); bare ``` fence too (criterion
  2); CRLF prose blocks normalize to LF (criterion 3).
- Two fenced blocks after prose -> the FIRST body only (criterion 4).
- Prose-only text stays byte-identical, and normalize_row's record shape
  is unchanged from pre-change (criterion 5); unbalanced fence
  byte-identical (criterion 6); fence text inside string literals never
  opens or closes a block (criterion 7).
- Empty extracted block -> "" -> no record (criterion 8).
- is_raw_code_file=True with prose + fenced file slices the inner
  function (criterion 9); the content hash is computed on the extracted
  code (criterion 10).
- The pure wrapping pair still strips (LIVE-1 regression, criterion 11);
  the helper is pure and idempotent (criterion 12).

No network access; the `datasets` package is never imported.
"""

import hashlib
import sys
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh


# ------------------------------------------------------------ local fixtures

# QA-style schema (the r10/r15 normalize_row pattern), mirroring
# tests/test_remediation_live1.py's module-level shape helper (no shared
# conftest fixture exists for it; mirrored, not imported, per the task
# note): no header, no tests.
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
# floor, with a docstring so the header is non-empty.
RAW_FILE_SRC = (
    "def add(a, b):\n"
    '    """Return the sum of a and b."""\n'
    "    total = a + b\n"
    "    return total"
)

PROSE_PREFIX = "To solve this, define a function:"


def _qa_record(full_code: str, dataset_id: str = "org/prose") -> Dict[str, Any]:
    """The exact record the pre-change generic path built for a clean
    target — constructed independently of normalize_row so the
    byte-identity pins do not borrow the code under test (mirrors
    tests/test_remediation_live1.py::_qa_record)."""
    return {
        "domain": "python",
        "header": "",
        "full_code": full_code,
        "unit_tests": [],
        "source_dataset": dataset_id,
    }


# ----------------------------------------------------------------- criteria


def test_prose_then_fenced_python_is_extracted():
    """C1: prose + ```python block -> ONE record whose full_code is the
    clean body, and it passes the python_ast freshness check (built-in AST
    world per conftest)."""
    row_text = PROSE_PREFIX + "\n```python\nprint(1)\n```"
    out = gh.normalize_row({"content": row_text}, "python", "org/prose", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    assert out[0] == _qa_record("print(1)")
    assert "```" not in out[0]["full_code"]
    fresh, reasons = gh.check_freshness(out[0], "python")
    assert fresh is True
    assert reasons == []


def test_prose_then_bare_fence_is_extracted():
    """C2: prose + a bare ``` fence behaves identically to the tagged one —
    the first bare ``` opens, the next bare ``` closes."""
    row_text = PROSE_PREFIX + "\n```\nprint(1)\n```"
    out = gh.normalize_row({"content": row_text}, "python", "org/prose", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    assert out[0] == _qa_record("print(1)")
    # helper-level agreement
    assert gh._strip_code_fence(row_text) == "print(1)"


def test_extracted_crlf_block_normalizes_to_lf():
    """C3: a CRLF-prose CRLF-fenced block extracts to LF — the split/join
    normalizes \\r\\n and bare \\r, and the record carries no \\r at all."""
    row_text = "Prose line.\r\n```python\r\nprint(1)\r\n```"
    out = gh.normalize_row({"content": row_text}, "python", "org/prose", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    assert "\r" not in out[0]["full_code"]
    # helper-level: LF and CRLF variants of the same prose block extract to
    # byte-equal bodies, and an interior bare-\r break normalizes too
    assert (
        gh._strip_code_fence(row_text)
        == gh._strip_code_fence(PROSE_PREFIX + "\n```python\nprint(1)\n```")
        == "print(1)"
    )
    assert gh._strip_code_fence("prose\r```python\r\nx = 1\ry = 2\r\n```") == "x = 1\ny = 2"


def test_first_block_wins_when_two_blocks():
    """C4: two fenced blocks after prose -> the FIRST body only. (Prose
    before the blocks is what defeats the wrapping-pair rule here: with
    back-to-back blocks and no prose, LIVE-1's wrapping pair wins per the
    mandated rule order.)"""
    row_text = (
        PROSE_PREFIX + "\n```python\nprint(1)\n```\nAlso this:\n```python\nx = 2\n```"
    )
    out = gh.normalize_row({"content": row_text}, "python", "org/prose", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0]["full_code"] == "print(1)"
    # helper-level: the second block and the prose tail are dropped
    assert gh._strip_code_fence(row_text) == "print(1)"


def test_no_fence_prose_is_byte_identical():
    """C5: prose-only text passes through byte-identical (2,213 of the
    2,712 LIVE-2 quarantine events stay quarantined), and normalize_row's
    record shape is unchanged from pre-change: compared against the
    independently built record, not the code under test."""
    prose = "This problem cannot be expressed as code.\nSecond prose line."
    assert gh._strip_code_fence(prose) == prose
    out = gh.normalize_row({"content": prose}, "python", "org/prose", dict(QA_SCHEMA))
    assert len(out) == 1
    assert out[0] == _qa_record(prose)
    # whitespace-padded prose is also untouched by the helper (the CALLER
    # owns the outer .strip())
    padded = "  prose  \n\n"
    assert gh._strip_code_fence(padded) == padded
    # the content hash follows the untouched prose
    assert gh._content_sha256(prose) == hashlib.sha256(prose.encode("utf-8")).hexdigest()
    # byte-identity is about the ABSENCE of an opener+closer pair, not
    # about backtick presence: the same prose with a fenced block appended
    # extracts the block (and stays identical when the block is unbalanced)
    assert (
        gh._strip_code_fence(prose + "\n```python\nprint(1)\n```") == "print(1)"
    )
    assert gh._strip_code_fence(prose + "\n```python\nprint(1)") == prose + "\n```python\nprint(1)"


def test_unbalanced_fence_is_byte_identical():
    """C6: an opener with no closing line after it is NOT extracted — the
    input stays byte-identical (no normalization, no trimming)."""
    cases = [
        "prose\n```python\nx = 1",  # opener, body, no closer
        "prose\n```python",  # opener only
        "```\nx = 1",  # bare opener, no closer
        'x = 1\n```',  # closer-only tail: the bare ``` matches the OPEN
        # regex but no closing line follows it -> untouched
    ]
    for text in cases:
        assert gh._strip_code_fence(text) == text
        out = gh.normalize_row({"content": text}, "python", "org/prose", dict(QA_SCHEMA))
        assert len(out) == 1
        assert out[0]["full_code"] == text
    # contrast: balancing the same shapes DOES extract — byte-identity is
    # about the unbalanced shape, not about backtick presence
    assert gh._strip_code_fence("prose\n```python\nx = 1\n```") == "x = 1"
    assert gh._strip_code_fence("x = 1\n```\nprint(1)\n```") == "print(1)"


def test_fence_inside_string_literal_is_not_an_opener():
    """C7: a line with anything besides optional whitespace and the
    fence/tag never matches either regex — `print("```")` and
    `s = "```"` never open or close a block."""
    tricky = 'print("```")\nx = 1'
    assert gh._strip_code_fence(tricky) == tricky
    assert gh._strip_code_fence('s = "```"\nx = 1') == 's = "```"\nx = 1'
    # a bare-``` STRING literal line is also not a fence line (a quote
    # precedes the backticks)
    quoted = '"```"\nx = 1'
    assert gh._strip_code_fence(quoted) == quoted
    # and a trailing bare fence after code (no opener line anywhere) stays
    # untouched, exactly as in LIVE-1
    tail = 'print("```")\nx = 1\n```'
    assert gh._strip_code_fence(tail) == tail
    # string-literal fence lines inside an extracted block survive
    fenced = 'prose:\n```python\ns = "```\nprint(s)\n```'
    assert gh._strip_code_fence(fenced) == 's = "```\nprint(s)'
    # contrast: the same shapes with REAL fence lines (nothing before the
    # backticks) in the same prose position DO extract
    assert gh._strip_code_fence('s = "x"\n```python\nprint(1)\n```') == "print(1)"
    assert gh._strip_code_fence('"y"\n```python\nprint(1)\n```') == "print(1)"


def test_empty_extracted_block_yields_no_record():
    """C8: prose + an empty fenced block strips to "" and yields NO record —
    the same behavior as an empty target."""
    row_text = PROSE_PREFIX + "\n```python\n\n```"
    out = gh.normalize_row({"content": row_text}, "python", "org/prose", dict(QA_SCHEMA))
    assert out == []
    # helper-level: empty body -> ""
    assert gh._strip_code_fence(row_text) == ""
    assert gh._strip_code_fence(PROSE_PREFIX + "\n```python\n```") == ""


def test_fenced_raw_code_file_with_prose_slices_inner_function():
    """C9: is_raw_code_file=True with prose + a fenced full file slices the
    inner function — the block is extracted BEFORE slice_python_functions,
    and the sliced records are identical to the unfenced clean file's."""
    fenced_file = PROSE_PREFIX + "\n```python\n" + RAW_FILE_SRC + "\n```"
    out = gh.normalize_row({"content": fenced_file}, "python", "org/raw", dict(RAW_CODE_SCHEMA))
    clean_out = gh.normalize_row(
        {"content": RAW_FILE_SRC}, "python", "org/raw", dict(RAW_CODE_SCHEMA)
    )
    assert len(out) == 1
    # byte-identical to slicing the clean (unfenced) file
    assert out == clean_out
    rec = out[0]
    assert rec["full_code"].startswith("def add(")
    assert rec["header"].startswith("def add(")
    assert rec["header"] in rec["full_code"]
    assert "```" not in rec["full_code"]
    assert PROSE_PREFIX not in rec["full_code"]
    assert rec["unit_tests"] == []
    fresh, reasons = gh.check_freshness(rec, "python")
    assert fresh is True
    assert reasons == []


def test_content_hash_uses_extracted_code():
    """C10: the content hash is computed on the EXTRACTED code — it equals
    sha256("print(1)") and differs from the hash of the full prose+text, so
    split ownership follows the clean text."""
    row_text = PROSE_PREFIX + "\n```python\nprint(1)\n```"
    out = gh.normalize_row({"content": row_text}, "python", "org/prose", dict(QA_SCHEMA))
    assert out[0]["full_code"] == "print(1)"
    clean_sha = gh._content_sha256(out[0]["full_code"])
    assert clean_sha == hashlib.sha256("print(1)".encode("utf-8")).hexdigest()
    assert clean_sha != gh._content_sha256(row_text)
    # prose-only: the hash is over the untouched text (byte-identity class)
    prose = "prose only, no code"
    assert gh._content_sha256(prose) == hashlib.sha256(prose.encode("utf-8")).hexdigest()


def test_pure_wrapping_pair_still_behaves():
    """C11 (LIVE-1 regression): a pure wrapping pair still strips exactly as
    before — the wrapping rule WINS even when the first-block rule could
    also apply, and surrounding blank lines / CRLF behave unchanged."""
    for fenced in (
        "```python\nprint(1)\n```",
        "```\nprint(1)\n```",
        "```python\r\nprint(1)\r\n```",
        "\n\n```python\nprint(1)\n```\n\n",
    ):
        out = gh.normalize_row({"content": fenced}, "python", "org/prose", dict(QA_SCHEMA))
        assert len(out) == 1
        assert out[0] == _qa_record("print(1)")
    # contrast: the same body PRECEDED BY PROSE goes through the new
    # first-block rule and lands on the IDENTICAL record
    out_prose = gh.normalize_row(
        {"content": "prose:\n```python\nprint(1)\n```"}, "python", "org/prose", dict(QA_SCHEMA)
    )
    assert out_prose == [_qa_record("print(1)")]
    # wrapping pair wins over the first-block rule: back-to-back blocks
    # keep the LIVE-1 wrapping semantics (one pair, first-to-last)
    back_to_back = "```python\nprint(1)\n```\n```python\nx = 2\n```"
    assert (
        gh._strip_code_fence(back_to_back)
        == "print(1)\n```\n```python\nx = 2"
    )
    # LIVE-1 C6/C7 edges: internal triple backticks and the degenerate
    # single-line bare fence are unchanged
    assert (
        gh._strip_code_fence("```python\ns = '```\nprint(s)\n```")
        == "s = '```\nprint(s)"
    )
    assert gh._strip_code_fence("```") == ""


def test_helper_is_pure_and_idempotent():
    """C12: the helper is pure and idempotent — repeated calls on the same
    input are deterministic, clean text is a no-op, and extracting twice
    equals extracting once for every prose-block shape."""
    prose_block = PROSE_PREFIX + "\n```python\nprint(1)\n```"
    bare_block = "prose\n```\nprint(1)\n```"
    two_blocks = PROSE_PREFIX + "\n```python\nprint(1)\n```\ntail\n```python\nx = 2\n```"
    crlf_block = "prose\r\n```python\r\nprint(1)\r\n```"
    once = gh._strip_code_fence(prose_block)
    assert once == "print(1)"
    # extracting twice equals once — for every shape
    for text in (prose_block, bare_block, two_blocks, crlf_block):
        assert gh._strip_code_fence(gh._strip_code_fence(text)) == gh._strip_code_fence(text)
    # the extracted body itself re-enters as a no-op (no opener+closer)
    assert gh._strip_code_fence(once) == once
    # deterministic across repeated calls on the same input
    assert gh._strip_code_fence(prose_block) == gh._strip_code_fence(prose_block) == once
    # no-op on clean text
    for clean in ("print(1)", "    x = 1\n    y = 2", "def f():\n    return 1", ""):
        assert gh._strip_code_fence(clean) == clean
