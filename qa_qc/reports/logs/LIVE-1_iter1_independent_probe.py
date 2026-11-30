"""QAQC independent adversarial probe of LIVE-1's fence-stripping helper.

Read-only: imports the module, exercises gh._strip_code_fence / gh.normalize_row
directly. Writes nothing into the repo except this file's own log.
"""

import hashlib
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS = []


def check(label, condition, detail=""):
    RESULTS.append((label, bool(condition), detail))
    print(f"[{'PASS' if condition else 'FAIL'}] {label}" + (f" :: {detail}" if detail else ""))


print("=" * 78)
print("(a) NO wrapping pair -> BYTE-IDENTICAL (incl. trailing bare fence, CRLF, CRLF no pair)")
print("=" * 78)

cases = {
    "plain": "print(1)",
    "trailing bare fence, no opener": 'print("```")\nx = 1\n```',
    "opener only, no closer": "```python\nprint(1)",
    "closer only, no opener (plain body first)": "x = 1\n```",
    "unfenced CRLF": "print(1)\r\nprint(2)",
    "unfenced CRLF + trailing fence": "x = 1\r\n```",
    "internal fence mid-body": "a = 1\n```\nb = 2",
    "fence-looking text not on its own line": 'x = "```python"',
    "four backticks": "````python\nprint(1)\n````",
    "trailing prose after fence": "```python\nprint(1)\n```\nsome prose",
    "empty string": "",
    "whitespace only": "   \n  ",
}
for label, text in cases.items():
    out = gh._strip_code_fence(text)
    check(f"byte-identical: {label}", out == text, f"in={text!r} out={out!r}")

# 4-backtick fence: is it a wrapping pair? opening regex requires exactly 3
# backticks followed by [A-Za-z0-9_+.#-]*; "````python" -> after ``` comes
# "`python" which is not in the charset -> NOT an opening fence. Document.
print("  note: 4-backtick fence left unchanged (out=%r)" % gh._strip_code_fence("````python\nprint(1)\n````"))

print()
print("=" * 78)
print("(b) NESTED fences -> exactly ONE pair stripped")
print("=" * 78)
nested = "```python\n```\nprint(1)\n```\n```"
out = gh._strip_code_fence(nested)
check("nested: one pair stripped", out == "```\nprint(1)\n```", f"out={out!r}")
check("nested: idempotent second pass removes nothing more", gh._strip_code_fence(out) == out, f"out2={gh._strip_code_fence(out)!r}")

print()
print("=" * 78)
print("(c) LONE single-line ``` -> ''")
print("=" * 78)
check("lone '```' -> ''", gh._strip_code_fence("```") == "", repr(gh._strip_code_fence("```")))
check("lone '```python' unchanged (open tag only)", gh._strip_code_fence("```python") == "```python", repr(gh._strip_code_fence("```python")))
check("'```\\n```' -> ''", gh._strip_code_fence("```\n```") == "", repr(gh._strip_code_fence("```\n```")))

print()
print("=" * 78)
print("(d) WHITESPACE-ONLY body -> ? (criterion 7 adjudication)")
print("=" * 78)
ws = "```python\n   \n```"
out = gh._strip_code_fence(ws)
check("whitespace-only body strips to whitespace (truthy!)", out == "   ", f"out={out!r}")
recs = gh.normalize_row({"content": ws}, "python", "org/ws", {"accept": True, "header_col": None, "target_col": "content", "test_col": None})
print(f"  normalize_row(whitespace-only fenced) -> {len(recs)} record(s): {recs}")
try:
    fresh, reasons = gh.check_freshness(recs[0], "python") if recs else (None, [])
    print(f"  check_freshness(whitespace record) -> fresh={fresh} reasons={reasons}")
except Exception as exc:  # noqa: BLE001
    print(f"  check_freshness raised: {exc!r}")
unfenced_ws = gh.normalize_row({"content": "   "}, "python", "org/ws", {"accept": True, "header_col": None, "target_col": "content", "test_col": None})
print(f"  normalize_row(unfenced whitespace-only) -> {len(unfenced_ws)} record(s)  [pre-change symmetry check]")

print()
print("=" * 78)
print("(e) CRLF: no pair -> NO normalization; pair -> LF")
print("=" * 78)
crlf_unfenced = "print(1)\r\nprint(2)"
check("CRLF unfenced byte-identical", gh._strip_code_fence(crlf_unfenced) == crlf_unfenced, repr(gh._strip_code_fence(crlf_unfenced)))
crlf_fenced = "```python\r\nprint(1)\r\n```"
check("CRLF fenced -> LF", gh._strip_code_fence(crlf_fenced) == "print(1)", repr(gh._strip_code_fence(crlf_fenced)))
cr_bare = "```python\rprint(1)\r```"
check("bare-CR fenced -> LF", gh._strip_code_fence(cr_bare) == "print(1)", repr(gh._strip_code_fence(cr_bare)))

print()
print("=" * 78)
print("(f) singular vs plural helper: distinct, plural untouched")
print("=" * 78)
check("both helpers exist", hasattr(gh, "_strip_code_fence") and hasattr(gh, "_strip_code_fences"))
check("distinct functions", gh._strip_code_fence is not gh._strip_code_fences)
check("plural is the schema-JSON helper (line ~344)", inspect.getsourcelines(gh._strip_code_fences)[1] < 400, f"line {inspect.getsourcelines(gh._strip_code_fences)[1]}")
check("plural helper still works on a json fence", gh._strip_code_fences('```json\n{"a": 1}\n```').strip() == '{"a": 1}', repr(gh._strip_code_fences('```json\n{"a": 1}\n```')))

print()
print("=" * 78)
print("CHOKE POINT / SINGLE-CALL-SITE CHECK")
print("=" * 78)
src = Path(gh.__file__).read_text(encoding="utf-8")
call_sites = [
    (i + 1, line)
    for i, line in enumerate(src.splitlines())
    if "_strip_code_fence(" in line and "_strip_code_fences" not in line
]
print(f"  _strip_code_fence( occurrences (excluding def): {call_sites}")
norm_src = inspect.getsource(gh.normalize_row)
check("normalize_row calls _strip_code_fence exactly once", norm_src.count("_strip_code_fence(") == 1, f"count={norm_src.count('_strip_code_fence(')}")
check(
    "strip call precedes the raw-code-file slice branch",
    norm_src.index("_strip_code_fence(") < norm_src.index("slice_python_functions("),
)
check(
    "strip call precedes record construction ('full_code')",
    norm_src.index("_strip_code_fence(") < norm_src.index('"full_code"'),
)
check("no fence-stripping logic inside check_freshness", "_strip_code_fence" not in inspect.getsource(gh.check_freshness))
check("no fence-stripping logic inside slice_python_functions", "_strip_code_fence" not in inspect.getsource(gh.slice_python_functions))

print()
print("=" * 78)
print("VERSION PINS")
print("=" * 78)
check("HARVESTER_VERSION == '0.9.0-live1'", gh.HARVESTER_VERSION == "0.9.0-live1", gh.HARVESTER_VERSION)

print()
print("=" * 78)
print("HASH-ON-CLEAN-CODE (criterion 9)")
print("=" * 78)
schema = {"accept": True, "header_col": None, "target_col": "content", "test_col": None}
out = gh.normalize_row({"content": "```python\nprint(1)\n```"}, "python", "org/x", schema)
check("record full_code clean", out and out[0]["full_code"] == "print(1)", repr(out[0]["full_code"] if out else None))
check("hash == sha256('print(1)')", gh._content_sha256(out[0]["full_code"]) == hashlib.sha256(b"print(1)").hexdigest())
check("hash != sha256(fenced text)", gh._content_sha256(out[0]["full_code"]) != gh._content_sha256("```python\nprint(1)\n```"))

print()
print("=" * 78)
print("FRESHNESS (python_ast_exec) ON A FENCED RECORD")
print("=" * 78)
fresh, reasons = gh.check_freshness(out[0], "python")
check("fenced record is fresh", fresh is True and reasons == [], f"fresh={fresh} reasons={reasons}")

print()
print("=" * 78)
failed = [r for r in RESULTS if not r[1]]
print(f"SUMMARY: {len(RESULTS) - len(failed)}/{len(RESULTS)} local checks passed; {len(failed)} failed")
for label, _, detail in failed:
    print(f"  FAILED: {label} :: {detail}")
