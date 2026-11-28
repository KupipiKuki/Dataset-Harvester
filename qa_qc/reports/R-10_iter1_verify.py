"""QAQC R-10 iteration 1 independent verification (verifier-written; no source edits).

Milestone integrity is the headline: probe tally must be 0/13, from code not probe edits,
and every INFO must be earned. Plus the R-10 slice semantics and its interaction fences.

  (m) milestone: probe file hash vs HEAD, parse every probe line, re-earn P2a/P2b,
      4 retired probes re-run (P1a, P3, P5, P7, P8)
  (a) decorator forms (single, stacked, multi-line, paren-broken, backslash, trailing
      comment, mixed multi-line, '@' inside decorator-arg strings)
  (b) async forms (plain, decorated, await/async-with/async-for, async generator)
  (c) header semantics + undecorated byte-parity against a 1fc57b5 worktree
  (d) window boundaries incl. decorator counting, custom max_lines
  (e) correction-degradation branch (code trace) + exotic spelling
  (f) top-level-only policy (class methods, nested, decorated-nested)
  (g) CRLF + form-feed splitlines hazard (observed)
  (h) R-7 / R-6 / normalize_row interaction fences
Run: python qa_qc/reports/R-10_iter1_verify.py
"""
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = str(Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO)

import gemma_dataset_harvester as gh  # noqa: E402

FAILS = []
NOTES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        FAILS.append(f"{name}: {detail}")
    return cond


def note(msg):
    NOTES.append(msg)
    print(f"[NOTE] {msg}")


def sl(src, max_lines=40):
    return gh.slice_python_functions(src, max_lines=max_lines)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r10qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ================= (m) milestone integrity
    probe = Path(REPO) / "qa_qc" / "probe_findings.py"
    wt_hash = subprocess.run(["git", "hash-object", str(probe)], cwd=REPO, capture_output=True, text=True).stdout.strip()
    head_hash = subprocess.run(["git", "rev-parse", "1fc57b5:qa_qc/probe_findings.py"], cwd=REPO,
                               capture_output=True, text=True).stdout.strip()
    diff_quiet = subprocess.run(["git", "diff", "--quiet", "1fc57b5", "--", "qa_qc/probe_findings.py"],
                                cwd=REPO, capture_output=True).returncode
    check(
        "(m) probe file is byte-identical to HEAD (milestone is not earned by probe edits)",
        wt_hash == head_hash and diff_quiet == 0,
        f"working={wt_hash[:16]}… head={head_hash[:16]}… git_diff_rc={diff_quiet}",
    )
    proc = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, timeout=600)
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("[INFO]") or ln.startswith("[BUG-CONFIRMED]")]
    confirmed = [ln for ln in lines if ln.startswith("[BUG-CONFIRMED]")]
    tally = [ln for ln in proc.stdout.splitlines() if "PROBES COMPLETE" in ln]
    check(
        "(m) all 13 probe assertions print INFO; tally line says 0/13",
        len(lines) == 13 and not confirmed and tally and "0/13" in tally[0],
        f"lines={len(lines)} confirmed={len(confirmed)} tally={tally}",
    )
    # re-earn P2a / P2b directly (not via the probe)
    src_dec = ("import functools\n\n"
               "@functools.lru_cache(maxsize=32)\n"
               "def fib(n: int) -> int:\n"
               '    """Cached fibonacci."""\n'
               "    if n < 2:\n"
               "        return n\n"
               "    return fib(n-1) + fib(n-2)\n")
    sliced = sl(src_dec)
    check(
        "(m) P2a earned: decorated slice starts at the decorator line",
        len(sliced) == 1 and sliced[0][1].startswith("@functools.lru_cache(maxsize=32)"),
        f"first_line={sliced[0][1].splitlines()[0] if sliced else None!r}",
    )
    src_async = ("async def fetch(session, url):\n"
                 '    """Fetch a URL."""\n'
                 "    async with session.get(url) as resp:\n"
                 "        return await resp.text()\n")
    check(
        "(m) P2b earned: async source yields a slice",
        sl(src_async) != [],
        f"slices={len(sl(src_async))}",
    )
    # end-to-end: both reach a harvested record through normalize_row raw-code path
    raw_schema = {"accept": True, "target_col": "content", "header_col": None,
                  "test_col": None, "is_raw_code_file": True}
    out_dec = gh.normalize_row({"content": src_dec}, "python", "ds", raw_schema)
    out_async = gh.normalize_row({"content": src_async}, "python", "ds", raw_schema)
    check(
        "(m) end-to-end raw-code path: decorated + async both become records with decorator/async intact",
        len(out_dec) == 1 and "@functools.lru_cache" in out_dec[0]["full_code"]
        and len(out_async) == 1 and out_async[0]["full_code"].startswith("async def fetch"),
        f"dec={len(out_dec)} async={len(out_async)}",
    )
    # retired probes re-run independently
    p1a = gh.normalize_row({"prompt": "def add(a, b):", "solution": "def add(a: int, b: int) -> int:\n    return a + b\n"},
                           "python", "ds", {"accept": True, "header_col": "prompt", "target_col": "solution",
                                            "test_col": "tests", "is_raw_code_file": "false"})
    p3 = gh.check_freshness({"full_code": 'def g():\n    """Note: np.bool was removed in numpy 1.24."""\n    return 1\n'}, "python")
    dbp = gh.HarvesterStateDB(str(tmp / "p5.db"))
    dbp.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR: HTTP 500")
    p5 = dbp.needs_harvest("org/x", "python", "sha1", "2026-01-01")
    dbp.close()
    p8 = {gh.is_eval_holdout({"header": f"v{i}", "full_code": "def f():\n    return 1"}, 0.10) for i in range(500)}
    check(
        "(m) retired probes re-earned: P1a 1 record, P3 fresh, P5 needs_harvest False, P8 single split side",
        len(p1a) == 1 and p3 == (True, []) and p5 is False and len(p8) == 1,
        f"p1a={len(p1a)} p3={p3} p5={p5} p8_sides={p8}",
    )
    # P7 zero-stale re-harvest end-to-end (slicer change must not affect it)
    c = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
         "output_dir": str(tmp / "out-p7"), "state_db": str(tmp / "p7.db"),
         "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"}}
    QA = {"accept": True, "reason": "r", "header_col": "prompt", "target_col": "solution",
          "test_col": None, "is_raw_code_file": False}
    v1 = 'def area(r):\n    """v1"""\n    return r'
    v2 = 'def area(r):\n    """v2"""\n    return r * r'
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(QA)

    class _API:
        def __init__(self, items):
            self.items = items

        def list_datasets(self, search=None, sort=None, limit=None, expand=None):
            return self.items if sort == "downloads" else []

    class _DS:
        def __init__(self, i, s, lm="2026-01-01"):
            self.id, self.sha, self.last_modified, self.gated = i, s, lm, False

    db = gh.HarvesterStateDB(c["state_db"])
    try:
        for sha, code in (("s1", v1), ("s2", v2)):
            gh.harvest_category("python", {"search_query": "q", "modality": "text"}, c,
                                _API([_DS("org/s", sha)]), db,
                                dataset_loader=lambda i, split="train", streaming=True: iter([{"prompt": "p", "solution": code}]))
        recs = []
        for side in ("train", "eval"):
            pth = tmp / "out-p7" / "python" / f"{side}.jsonl"
            if pth.exists():
                recs += [json.loads(l) for l in pth.read_text(encoding="utf-8").splitlines() if l.strip()]
        p7 = [r for r in recs if "v1" in r["full_code"]]
    finally:
        db.close()
        gh.ask_gemma_schema_map = orig
    check("(m) P7 re-earned: zero stale rows after a sha-bump re-harvest", p7 == [] and len(recs) == 1,
          f"stale_v1={len(p7)} total={len(recs)}")

    # ================= (a) decorator forms
    def one(src, label):
        got = sl(src)
        if len(got) != 1:
            note(f"(a) {label}: expected 1 slice, got {len(got)}")
        return got[0] if got else (None, None)

    h, f = one("@dec\ndef f():\n    a = 1\n    return a\n", "single")
    check("(a) single decorator included, body intact",
          f and f.splitlines()[0] == "@dec" and f.splitlines()[-1] == "    return a", f"first={f.splitlines()[0] if f else None!r}")
    h, f = one("@a\n@b\n@c\ndef f():\n    a = 1\n    return a\n", "stacked")
    check("(a) stacked decorators all present in source order",
          f and f.splitlines()[:3] == ["@a", "@b", "@c"], f"head={f.splitlines()[:3] if f else None}")
    h, f = one("@functools.wraps(\n    fn\n)\ndef f():\n    a = 1\n    return a\n", "multiline")
    check("(a) multi-line parameterized decorator not clipped",
          f and f.startswith("@functools.wraps(\n    fn\n)\ndef f"), f"head={f.splitlines()[:4] if f else None}")
    h, f = one("@(\n    staticmethod\n)\ndef f():\n    a = 1\n    return a\n", "paren-broken")
    check("(a) paren-broken decorator spelling not clipped (correction path)",
          f and f.startswith("@(\n    staticmethod\n)\ndef f"), f"head={f.splitlines()[:4] if f else None}")
    h, f = one("@staticmethod  # keep me\ndef f():\n    a = 1\n    return a\n", "trailing comment")
    check("(a) decorator with trailing comment preserved",
          f and f.splitlines()[0] == "@staticmethod  # keep me", f"first={f.splitlines()[0] if f else None!r}")
    h, f = one("@simple\n@functools.wraps(\n    fn\n)\ndef f():\n    a = 1\n    return a\n", "mixed")
    check("(a) two decorators, only the second multi-line: both intact and ordered",
          f and f.splitlines()[:4] == ["@simple", "@functools.wraps(", "    fn", ")"],
          f"head={f.splitlines()[:4] if f else None}")
    h, f = one("@register('@route /x')\ndef f():\n    a = 1\n    return a\n", "at-in-string")
    check("(a) '@' inside decorator-argument strings does not confuse the start",
          f and f.splitlines()[0] == "@register('@route /x')", f"first={f.splitlines()[0] if f else None!r}")
    # backslash continuation decorator
    bsrc = "@functools.wraps(fn) \\\n\ndef f():\n    a = 1\n    return a\n"
    try:
        got = sl(bsrc)
        note(f"(a) backslash-continuation decorator source: slices={len(got)} first={got[0][1].splitlines()[0] if got else None!r}")
    except Exception as exc:  # noqa: BLE001
        note(f"(a) backslash-continuation variant raised {type(exc).__name__}: {exc}")

    # ================= (b) async forms
    forms = {
        "plain async": "async def fetch(x):\n    a = 1\n    b = 2\n    return a + b\n",
        "decorated async": "@cached\nasync def fetch(x):\n    a = 1\n    return a\n",
        "await + async with/for": (
            "async def run(session, xs):\n"
            "    async with session.get('u') as r:\n"
            "        async for x in r:\n"
            "            print(await x)\n"
        ),
        "async generator": "async def gen(items):\n    a = 1\n    for it in items:\n        yield await it\n",
    }
    bad_b = {}
    for label, src in forms.items():
        got = sl(src)
        if not got or "async def" not in got[0][1] or got[0][1].splitlines()[-1].strip() == "":
            bad_b[label] = got
    check("(b) all four async forms slice with body intact", not bad_b, f"bad={list(bad_b)}")
    h, f = one("@cached\nasync def fetch(x):\n    a = 1\n    return a\n", "decorated async")
    check("(b) decorated async keeps decorator and starts at '@cached'", f and f.startswith("@cached\nasync def"),
          f"head={f.splitlines()[:2] if f else None}")

    # ================= (c) header semantics + undecorated parity
    src = "@deco(a=1)\ndef f(x: int) -> int:\n    \"\"\"Doc.\"\"\"\n    return x\n"
    h, f = one(src, "header")
    check(
        "(c) decorated header = def-through-docstring, no decorator lines",
        h == 'def f(x: int) -> int:\n    """Doc."""' and "@deco" not in h,
        f"header={h!r}",
    )
    prefix_strict = f.startswith(h) if f and h else None
    prefix_with_decorators = f.startswith("@deco(a=1)\n" + h) if f and h else None
    note(
        "(c) header is a strict prefix of full_code: "
        f"{prefix_strict}; 'decorators + header' is a prefix: {prefix_with_decorators}"
    )
    # undecorated byte-parity against the pre-R-10 worktree
    wt = Path(tempfile.gettempdir()) / "r10_base"
    if wt.exists():
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=REPO, capture_output=True)
    subprocess.run(["git", "worktree", "add", str(wt), "1fc57b5"], cwd=REPO, capture_output=True)
    corpus = [
        'def f(a, b):\n    """Doc."""\n    return a + b\n',
        'def g(x):\n    if x:\n        return 1\n    return 2\n',
        'def h():\n    """No docstring use."""\n    pass\n',
        'def big():\n' + "".join(f"    x{i} = {i}\n" for i in range(42)),
        'async def a1():\n    a = 1\n    b = 2\n    return a + b\n',
    ]
    script = wt / "parity.py"
    script.write_text(
        "import json, sys\n"
        "sys.path.insert(0, {!r})\n"
        "import gemma_dataset_harvester as gh\n"
        "srcs = json.loads(sys.stdin.read())\n"
        "print(json.dumps([gh.slice_python_functions(s) for s in srcs]))\n".format(str(wt)),
        encoding="utf-8",
    )
    cur = json.dumps([sl(s) for s in corpus])
    base = subprocess.run([sys.executable, str(script)], input=json.dumps(corpus), capture_output=True,
                          text=True, timeout=180).stdout.strip()
    parity_dec = [c for c in corpus if not c.startswith("async") and "@" not in c]
    cur_dec = json.dumps([sl(s) for s in parity_dec])
    base_dec = subprocess.run([sys.executable, str(script)], input=json.dumps(parity_dec), capture_output=True,
                              text=True, timeout=180).stdout.strip()
    check("(c) undecorated sync slices are byte-identical to pre-R-10 (sync/undecorated corpus)",
          cur_dec == base_dec, f"equal={cur_dec == base_dec}")
    note(
        "(c) full corpus (incl. async) differs from pre-R-10 as expected: "
        f"async_old={json.loads(base)[4]!r} async_new={json.loads(cur)[4]!r}"
    )

    # ================= (d) window bounds
    def lines_fn(n_def_body: int, ndecorators: int) -> str:
        dec = "".join(f"@d{i}\n" for i in range(ndecorators))
        body = "".join(f"    x{i} = {i}\n" for i in range(n_def_body))
        return dec + "def f():\n" + body

    src40 = lines_fn(37, 2)  # 2 + 1 + 37 = 40
    src41 = lines_fn(38, 2)  # 2 + 1 + 38 = 41
    check(
        "(d) exactly-40-line decorated span IN (decorators counted), 41 OUT",
        len(sl(src40)) == 1 and len(sl(src41)) == 0,
        f"span40={len(src40.splitlines())} slices40={len(sl(src40))} span41={len(src41.splitlines())} slices41={len(sl(src41))}",
    )
    src4 = "@d\ndef f():\n    a = 1\n    return a\n"
    src3 = "@d\ndef f():\n    return 1\n"
    check(
        "(d) lower bound counts decorators: 4-line span IN, 3-line span OUT",
        len(sl(src4)) == 1 and len(sl(src3)) == 0,
        f"span4={len(src4.splitlines())} in={len(sl(src4))} span3={len(src3.splitlines())} out={len(sl(src3))}",
    )
    check(
        "(d) custom max_lines applies to decorated spans (6 in, 7 out)",
        len(sl(lines_fn(3, 2), max_lines=6)) == 1 and len(sl(lines_fn(4, 2), max_lines=6)) == 0,
        f"six={len(lines_fn(3, 2).splitlines())} seven={len(lines_fn(4, 2).splitlines())}",
    )

    # ================= (e) correction-degradation trace
    src_ce = Path(REPO, "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    seg = src_ce[src_ce.index("def slice_python_functions("):src_ce.index("def normalize_row(")]
    check(
        "(e) correction falls back to the uncorrected start when no '@' line is found (fail-soft)",
        "while j >= 0 and not lines[j].lstrip().startswith(\"@\")" in seg and "if j >= 0:" in seg,
    )
    note(
        "(e) degradation is unreachable for parseable source: a decorator's '@' always exists on or above "
        "its expression anchor by grammar; the branch stays defensive."
    )

    # ================= (f) top-level-only
    nested = (
        "class C:\n"
        "    @staticmethod\n"
        "    def m():\n"
        "        a = 1\n"
        "        return a\n"
        "\n"
        "def outer():\n"
        "    @dec\n"
        "    def inner():\n"
        "        a = 1\n"
        "        return a\n"
        "    return inner\n"
    )
    got_nested = sl(nested)
    check(
        "(f) class methods and nested functions are not separately sliced (only the top-level outer)",
        len(got_nested) == 1 and got_nested[0][1].startswith("def outer():")
        and not any(g[1].lstrip().startswith(("def m(", "def inner(")) for g in got_nested),
        f"slices={[(g[0].splitlines()[0]) for g in got_nested]}",
    )

    # ================= (g) CRLF + form-feed
    crlf = "@cached\r\ndef f():\r\n    a = 1\r\n    return a\r\n"
    got = sl(crlf)
    check("(g) CRLF source: decorator included and slice parses", len(got) == 1 and got[0][1].startswith("@cached")
          and ast.parse(got[0][1]) is not None, f"first={got[0][1].splitlines()[0] if got else None!r}")
    ff = "@cached\ndef f():\n    \"\"\"doc \x0c ff\"\"\"\n    return 1\n"
    got_ff = sl(ff)
    note(
        f"(g) form-feed INSIDE a docstring: slices={len(got_ff)} full_code={got_ff[0][1]!r}" if got_ff
        else "(g) form-feed-inside-docstring source produced no slice"
    )
    # page-break style form feed BETWEEN top-level functions (^L separators are real in legacy code)
    ff_pages = ("def a():\n    x = 1\n    y = 2\n    return x + y\n\x0c\ndef b():\n    y = 2\n    z = 3\n    return y + z\n")
    got_pages = sl(ff_pages)
    note(
        "(g) form-feed PAGE BREAK between two 4-line top-level functions: "
        f"AST sees a=1-4,b=6-9; splitlines yields {len(ff_pages.splitlines())} entries; "
        f"slices={len(got_pages)} names={[h.splitlines()[0] for h, _ in got_pages]} "
        "-> the post-form-feed function is silently dropped (pre-existing splitlines hazard, deferred to R-16)"
    )

    # ================= (h) interaction fences
    dec_rec = {"full_code": "@cached\nasync def f():\n    return await g()\n"}
    check("(h) check_freshness accepts decorated + async records",
          gh.check_freshness(dec_rec, "python") == (True, []))
    bad_rec = {"full_code": "@cached\ndef f(v):\n    return np.bool(v)\n"}
    check("(h) body np.bool in a decorated function still quarantines",
          gh.check_freshness(bad_rec, "python")[0] is False,
          f"reasons={gh.check_freshness(bad_rec, 'python')[1]}")
    quarantined = (
        "@np.bool_validator\n"
        "def legacy(d):\n"
        "    return d.iteritems()\n"
    )
    rewritten, rules = gh._rewrite_deprecated_code(quarantined)
    check(
        "(h) R-6 codemod: decorator attribute immune, body .iteritems( rewritten, decorator survives",
        rewritten == "@np.bool_validator\ndef legacy(d):\n    return d.items()\n"
        and rules == ["iteritems->items"],
        f"out={rewritten!r} rules={rules}",
    )

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())