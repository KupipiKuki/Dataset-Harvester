"""QA/QC probe script: empirically demonstrates defects found in gemma_dataset_harvester.py.

Referenced by AUDIT_REPORT.md (findings P1-P8). Every probe prints
BUG-CONFIRMED when the defect reproduces. No network access required.

Run:
    python qa_qc/probe_findings.py            # from repo root
    python qa_qc/probe_findings.py <repo_dir> # explicit path

Exit codes (the DEFAULT mode is the original probe semantics, kept for
backwards compatibility with the audit-era reproduction workflow):
    default          exit 0 only while ALL defects reproduce (the
                     pre-remediation state); once a fix lands, a
                     nonzero exit is the EXPECTED state. CI must never
                     gate on this mode's exit code.
    --expect-fixed   R-16 regression sentinel (inverted assertion):
                     exit 0 only when ALL 13 probes print INFO — i.e.
                     every original defect stays fixed. Any
                     BUG-CONFIRMED line makes the run exit 1. This is
                     the mode CI gates on (R-16 brief: "asserting all
                     13 probes print INFO").
"""
import json
import sys
import tempfile
from pathlib import Path

_argv = [a for a in sys.argv[1:]]
EXPECT_FIXED = "--expect-fixed" in _argv
if EXPECT_FIXED:
    _argv.remove("--expect-fixed")
REPO = _argv[0] if _argv else str(Path(__file__).resolve().parents[1])
sys.path.insert(0, REPO)

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS = []


def report(tag, confirmed, detail):
    RESULTS.append((tag, confirmed, detail))
    print(f"[{'BUG-CONFIRMED' if confirmed else 'INFO'}] {tag}: {detail}")


# ---------------------------------------------------------------- Probe 1
# LLM returns string booleans / "null" strings -> wrong control flow
row = {
    "prompt": "def add(a, b):",
    "solution": "def add(a: int, b: int) -> int:\n    \"\"\"Add.\"\"\"\n    return a + b\n",
    "tests": ["assert add(2, 3) == 5"],
}
schema_bool = {"accept": True, "header_col": "prompt", "target_col": "solution",
               "test_col": "tests", "is_raw_code_file": False}
schema_str = dict(schema_bool, is_raw_code_file="false")  # what an LLM often emits
out_bool = gh.normalize_row(row, "python", "ds", schema_bool)
out_str = gh.normalize_row(row, "python", "ds", schema_str)
report("P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss",
       len(out_bool) == 1 and len(out_str) == 0,
       f"bool schema yields {len(out_bool)} record(s); string 'false' schema yields {len(out_str)}")

# accept as string "false" -> truthy -> dataset accepted despite rejection
# Re-anchored (R-1): the choke point parse_schema_map must coerce "false" to a
# literal False so the `accept is not True` gate rejects it.
schema_reject = {"accept": "false", "target_col": "solution"}
if hasattr(gh, "parse_schema_map"):
    try:
        parsed_reject = gh.parse_schema_map(schema_reject, ["solution"])
        p1b_bad = parsed_reject.get("accept") is not False
        p1b_detail = f"parsed accept={parsed_reject.get('accept')!r} (must be literal False to reject)"
    except Exception as exc:
        p1b_bad = True
        p1b_detail = f"parse_schema_map raised on accept='false': {exc}"
else:
    p1b_bad = bool(schema_reject.get("accept")) is True
    p1b_detail = f"bool('false')={bool(schema_reject.get('accept'))} -> rejection ignored (baseline: no parse_schema_map)"
report("P1b accept='false' (string) passes `if not schema_map.get('accept')` gate",
       p1b_bad, p1b_detail)

# header_col "null" string treated as a column name
# Re-anchored (R-1): the choke point must coerce "null" to None, and
# normalize_row must treat a "null" header_col like None (no row.get("null")).
schema_null = dict(schema_bool, header_col="null", is_raw_code_file=False)
if hasattr(gh, "parse_schema_map"):
    try:
        coerced_null = gh.parse_schema_map(schema_null, list(row.keys()))
        choke_ok = coerced_null.get("header_col") is None
    except Exception as exc:
        choke_ok = False
        coerced_null = {"error": str(exc)}
    row_with_null_key = dict(row, null="NOT A HEADER")
    schema_none = dict(schema_bool, header_col=None, is_raw_code_file=False)
    out_null2 = gh.normalize_row(row_with_null_key, "physics", "ds", schema_null)
    out_none2 = gh.normalize_row(row_with_null_key, "physics", "ds", schema_none)
    lenient_ok = out_null2 == out_none2 and bool(out_null2) and out_null2[0]["header"] == ""
    p1c_bad = not (choke_ok and lenient_ok)
    p1c_detail = (f"choke-point header_col={coerced_null.get('header_col')!r} (must be None); "
                  f"normalize_row treats 'null' like None: {lenient_ok}")
else:
    out_null = gh.normalize_row(row, "physics", "ds", schema_null)
    p1c_bad = out_null and out_null[0]["header"] == ""
    p1c_detail = f"header={out_null[0]['header']!r}" if out_null else "no record"
    p1c_detail += " (baseline: no parse_schema_map)"
report("P1c header_col='null' (string) -> row.get('null') -> empty-header record",
       p1c_bad, p1c_detail)

# ---------------------------------------------------------------- Probe 2
# AST slicer drops decorators and misses async functions
src_dec = ("import functools\n\n"
           "@functools.lru_cache(maxsize=32)\n"
           "def fib(n: int) -> int:\n"
           "    \"\"\"Cached fibonacci.\"\"\"\n"
           "    if n < 2:\n"
           "        return n\n"
           "    return fib(n-1) + fib(n-2)\n")
sliced = gh.slice_python_functions(src_dec)
dec_lost = sliced and "@functools" not in sliced[0][1]
report("P2a decorated function sliced WITHOUT its decorator (semantics change)",
       bool(dec_lost), f"sliced code starts: {sliced[0][1].splitlines()[0]!r}" if sliced else "none")

src_async = ("async def fetch(session, url):\n"
             "    \"\"\"Fetch a URL.\"\"\"\n"
             "    async with session.get(url) as resp:\n"
             "        return await resp.text()\n")
report("P2b async def functions are never harvested (only ast.FunctionDef checked)",
       gh.slice_python_functions(src_async) == [], "slice_python_functions(async src) == []")

# ---------------------------------------------------------------- Probe 3
# check_freshness fallback false-positives on mentions inside strings/comments
rec = {"full_code": "def g():\n    \"\"\"Note: np.bool was removed in numpy 1.24.\"\"\"\n    return 1\n"}
fresh, reasons = gh.check_freshness(rec, "python")
report("P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' in a docstring",
       fresh is False, f"fresh={fresh}, reasons={reasons}")

# ---------------------------------------------------------------- Probe 4
# Markdown-fenced JSON from Gemma -> json.loads crash (no fence stripping)
# Re-anchored (R-1): the harvester's parse_schema_map choke point must
# successfully parse a fenced ```json payload.
fenced = '```json\n{"accept": true, "target_col": "content"}\n```'
if hasattr(gh, "parse_schema_map"):
    try:
        parsed_fenced = gh.parse_schema_map(fenced, ["content"])
        p4_bad = parsed_fenced.get("accept") is not True or parsed_fenced.get("target_col") != "content"
        p4_detail = f"choke point parsed fenced reply: accept={parsed_fenced.get('accept')!r}, target_col={parsed_fenced.get('target_col')!r}"
    except Exception as exc:
        p4_bad = True
        p4_detail = f"parse_schema_map raised on fenced reply: {exc}"
else:
    try:
        json.loads(fenced)
        p4_bad = False
        p4_detail = "parsed"
    except Exception as exc:
        p4_bad = True
        p4_detail = f"{exc} (baseline: no parse_schema_map)"
report("P4 ask_gemma_schema_map has no ```json fence stripping; raw json.loads crashes on typical LLM output",
       p4_bad, p4_detail)

# ---------------------------------------------------------------- Probe 5
# Error statuses retried forever (no backoff), incl. permanent failures
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db = gh.HarvesterStateDB(str(Path(tmp) / "state.db"))
    for status in ("GEMMA_ERROR: HTTP 500", "LOAD_ERROR: gated 401", "EMPTY_DATASET"):
        db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", status)
        retry = db.needs_harvest("org/x", "python", "sha1", "2026-01-01")
        report(f"P5 status {status.split(':')[0]!r} with unchanged sha -> re-attempted every run (no backoff/cap)",
               retry is True, f"needs_harvest={retry}")

    # ------------------------------------------------------------ Probe 6
    # Hallucinated target_col -> 0 records but status HARVESTED -> never revisited
    db2 = gh.HarvesterStateDB(str(Path(tmp) / "state2.db"))
    llm = {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}
    gh_real = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                            "target_col": "code",  # row actually has "content"
                                            "test_col": None, "is_raw_code_file": True}

    class DS:
        def __init__(self, id, sha, last_modified, gated=False):
            self.id, self.sha, self.last_modified, self.gated = id, sha, last_modified, gated

    class API:
        def __init__(self, items): self.items = items
        def list_datasets(self, search=None, sort=None, limit=None):
            return self.items if sort == "downloads" else []

    cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
           "output_dir": str(Path(tmp) / "out6"), "local_llm": llm}
    api = API([DS("org/mismatch", "shaA", "2026-01-01")])
    gh.harvest_category("python", {"search_query": "python", "modality": "code"},
                        cfg, api, db2,
                        dataset_loader=lambda ds_id, split="train", streaming=True:
                        iter([{"content": "def f():\n    \"\"\"D.\"\"\"\n    return 1\n"}]))
    rowdb = db2.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
    retry_after = db2.needs_harvest("org/mismatch", "python", "shaA", "2026-01-01")
    report("P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever",
           rowdb == ("HARVESTED", 0) and retry_after is False,
           f"status/records={rowdb}, needs_harvest_on_rerun={retry_after}")

    # ------------------------------------------------------------ Probe 7
    # Re-harvest after upstream update APPENDS; stale v1 rows remain, no versioning
    gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                            "target_col": "content", "test_col": None,
                                            "is_raw_code_file": True}
    db3 = gh.HarvesterStateDB(str(Path(tmp) / "state3.db"))
    code_v1 = "def area(r):\n    \"\"\"Circle area v1.\"\"\"\n    import math\n    return math.pi * r * r\n"
    code_v2 = "def area(r):\n    \"\"\"Circle area v2.\"\"\"\n    import math\n    return math.tau * r * r / 2\n"
    version = ["v1"]
    rows = {"v1": [{"content": code_v1}], "v2": [{"content": code_v2}]}
    cfg7 = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(Path(tmp) / "out7"), "local_llm": llm}
    loader = lambda ds_id, split="train", streaming=True: iter(rows[version[0]])
    gh.harvest_category("python", {"search_query": "p", "modality": "code"}, cfg7,
                        API([DS("org/geom", "sha1", "2026-01-01")]), db3, dataset_loader=loader)
    version[0] = "v2"
    gh.harvest_category("python", {"search_query": "p", "modality": "code"}, cfg7,
                        API([DS("org/geom", "sha2", "2026-02-01")]), db3, dataset_loader=loader)
    all_lines = []
    for name in ("train.jsonl", "eval.jsonl"):
        p = Path(cfg7["output_dir"]) / "python" / name
        if p.exists():
            all_lines += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l]
    stale = [r for r in all_lines if "v1" in r["full_code"]]
    has_version_field = all(("sha" in r or "version" in r) for r in all_lines)
    report("P7 after SHA-change re-harvest, STALE v1 rows persist in output files (append-only, no versioning)",
           len(stale) >= 1 and not has_version_field,
           f"total_records={len(all_lines)}, stale_v1={len(stale)}, records carry sha/version={has_version_field}")

    gh.ask_gemma_schema_map = gh_real
    for d in (db, db2, db3):
        d.close()

# ---------------------------------------------------------------- Probe 8
# Same code, different header -> can straddle train AND eval (near-dup leak)
code = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"
train_hdr = eval_hdr = None
for i in range(50000):
    rec = {"header": f"variant {i}", "full_code": code}
    if gh.is_eval_holdout(rec, 0.10):
        if eval_hdr is None:
            eval_hdr = i
    elif train_hdr is None:
        train_hdr = i
    if train_hdr is not None and eval_hdr is not None:
        break
report("P8 identical full_code with different headers lands in BOTH splits (content-hash uses header+code)",
       train_hdr is not None and eval_hdr is not None,
       f"header 'variant {train_hdr}' -> train, header 'variant {eval_hdr}' -> eval, same code")

print()
confirmed = sum(1 for _, c, _ in RESULTS if c)
print(f"PROBES COMPLETE: {confirmed}/{len(RESULTS)} suspected defects confirmed.")
if EXPECT_FIXED:
    # R-16 sentinel: the remediated repo must print INFO on every probe.
    print(
        "SENTINEL: "
        + ("all probes fixed (0 confirmed) - exit 0"
           if confirmed == 0
           else f"regression - {confirmed} probe(s) re-confirmed - exit 1")
    )
    sys.exit(0 if confirmed == 0 else 1)
sys.exit(0 if confirmed == len(RESULTS) else 1)
