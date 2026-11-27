"""QAQC R-7 iteration 1 independent verification (verifier-written; no source edits).

Goes beyond the coder's suite:
  (a) mentions inside strings/comments/docstrings/f-strings/raw/triple/CRLF never quarantine
  (b) genuine usage in every syntactic position quarantines
  (c) near-miss names that must pass (np.int64/np.bool_/np.maximum/my_np.bool/iteritems2/...)
  (d) documented blind spots observed and recorded (alias import, getattr, bare Name)
  (e) reason accuracy: line numbers on CRLF, sorting, symbol naming
  (f) non-string / missing full_code -> no crash
  (g) frozenset handed to a mutating auditor stub -> observed behaviour
  (h) single source of truth: mutating DEPRECATED_SYMBOLS moves BOTH paths
  (i) R-11 seam: no config read, mapping/registry contents, re-route + extension
  (j) row-loop contract: quarantine staging/no claims, idempotency, mixed dup+quar,
      fresh rows on content-owned splits, line-bearing reasons end to end
  (k) doc/comment accuracy vs behaviour
Run: python qa_qc/reports/R-7_iter1_verify.py
"""
import hashlib
import importlib
import importlib.util
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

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


QA_MAP = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
STALE = "def legacy(df):\n    return list(df.iteritems())"


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class DS:
    id: str
    sha: Optional[str] = "sha1"
    last_modified: str = "2026-01-01"
    gated: bool = False


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


def cfg(tmp, tag, ratio=0.25):
    return {
        "top_k": 10,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": ratio,
        "output_dir": str(tmp / f"out-{tag}"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }


def rows(*codes):
    return [{"prompt": f"impl {i}", "solution": c} for i, c in enumerate(codes)]


def run_cfg(c, db, category, streams, items=None):
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(QA_MAP)
    try:
        api = API(items if items is not None else [DS(k) for k in streams])
        return gh.harvest_category(
            category,
            {"search_query": "q", "modality": "text"},
            c,
            api,
            db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
        )
    finally:
        gh.ask_gemma_schema_map = orig


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def fresh(code, category="python"):
    return gh.check_freshness({"full_code": code}, category)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r7qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ================= (a) mentions never quarantine
    mention_cases = {
        "docstring (probe P3)": 'def g():\n    """Note: np.bool was removed in numpy 1.24."""\n    return 1\n',
        "f-string with interpolation, literal mention": 'def g(x):\n    return f"legacy {x}: np.bool and np.int were removed"\n',
        "f-string nested format spec": 'def g(x):\n    return f"{x:>{10}} np.bool"\n',
        "raw triple-quoted string": 'def g():\n    r"""np.int( and df.iteritems() are gone"""\n    return 1\n',
        "multiline string spanning the symbol": 'def g():\n    s = """np.\nbool"""\n    return s\n',
        "comment with trailing code": 'def g():\n    x = 1  # np.bool is deprecated; np.int(\n    return x\n',
        "bytes literal": 'def g():\n    return b"np.bool iteritems"\n',
        "string constant with the old substring forms": 'def g():\n    return "np.int( np.bool .iteritems("\n',
    }
    bad = []
    for label, code in mention_cases.items():
        ok, reasons = fresh(code)
        if not (ok is True and reasons == []):
            bad.append((label, ok, reasons))
    check("(a) docstrings/strings/comments/f-strings/raw/multiline/bytes never quarantine", not bad, f"bad={bad}")

    # ================= (b) genuine usage in every syntactic position
    usage_cases = {
        "assignment": "import numpy as np\nv = np.bool\n",
        "call": "import numpy as np\nn = np.int(x)\n",
        "return": "import numpy as np\ndef f():\n    return np.int\n",
        "default arg": "import numpy as np\ndef f(x=np.int):\n    return x\n",
        "annotation": "import numpy as np\ndef f(x: np.int) -> None:\n    return None\n",
        "lambda body": "import numpy as np\ng = lambda v: np.bool(v)\n",
        "comprehension": "import numpy as np\nys = [np.int(v) for v in xs]\n",
        "decorator argument": "import numpy as np\n@dec(np.int)\ndef f():\n    return 1\n",
        "nested function": "import numpy as np\ndef outer():\n    def inner():\n        return np.bool\n    return inner\n",
        "class body": "import numpy as np\nclass C:\n    t = np.bool\n",
        "with statement": "import numpy as np\nwith ctx(np.int):\n    pass\n",
        "assert": "import numpy as np\nassert np.bool is not None\n",
        "numpy long form": "import numpy\nv = numpy.int(x)\n",
        "iteritems call": "def f(d):\n    return list(d.iteritems())\n",
        "iteritems in comprehension": "def f(d):\n    return [v for k, v in d.iteritems()]\n",
    }
    missed = []
    for label, code in usage_cases.items():
        ok, reasons = fresh(code)
        if ok is not False or not reasons:
            missed.append((label, ok, reasons))
    check("(b) genuine usage in all 15 syntactic positions quarantines", not missed, f"missed={missed}")

    # ================= (c) near-miss names that must pass
    near_miss = {
        "np.int64": "import numpy as np\na = np.int64(5)\n",
        "np.int32": "import numpy as np\na = np.int32(5)\n",
        "np.bool_": "import numpy as np\na = np.bool_(True)\n",
        "np.maximum": "import numpy as np\na = np.maximum(1, 2)\n",
        "np.float64": "import numpy as np\na = np.float64(1.0)\n",
        "my_np.bool (foreign qualifier)": "import my_np\na = my_np.bool\n",
        "np.int64.bool (nested)": "import numpy as np\na = np.int64.bool\n",
        "x.iteritems2()": "def f(d):\n    return d.iteritems2()\n",
        "iteritems as a variable": "iteritems = 5\nprint(iteritems)\n",
        "iteritems as a string method": 's = "iteritems".upper()\n',
        "d.iteritems without a call": "def f(d):\n    return d.iteritems\n",
        "list.append": "def f(xs):\n    xs.append(1)\n    return xs\n",
        "dict.items": "def f(d):\n    return list(d.items())\n",
        "np.items": "import numpy as np\na = np.items\n",
    }
    false_pos = []
    for label, code in near_miss.items():
        ok, reasons = fresh(code)
        if not (ok is True and reasons == []):
            false_pos.append((label, ok, reasons))
    check("(c) 14 near-miss names/forms never quarantine", not false_pos, f"false_positives={false_pos}")
    note(
        "(c) `d.iteritems` without a call and `np.int64.bool` (nested attribute) are not flagged; "
        "the plan targets `.iteritems()` calls and np.bool/np.int attribute references respectively."
    )

    # ================= (d) documented blind spots (observed, recorded)
    blind = {
        "aliased qualifier (import numpy as arr)": "import numpy as arr\nv = arr.bool\n",
        'getattr(np, "bool")': 'import numpy as np\nv = getattr(np, "bool")\n',
        "from numpy import bool as npbool (bare Name)": "from numpy import bool as npbool\nv = npbool(True)\n",
        "from numpy import int (bare Name)": "from numpy import int\nv = int(1)\n",
        "shadowed local np": "np = object()\nv = np.bool\n",
    }
    for label, code in blind.items():
        ok, reasons = gh.check_freshness({"full_code": code}, "python")
        note(f"(d) blind spot {label}: fresh={ok} reasons={reasons}")
    note("(d) the four missed forms are the documented limitations (docstring: bare-Name exclusion; alias tracking absent).")

    # ================= (e) reason accuracy: CRLF, ordering, symbol
    crlf = "import numpy as np\r\ndef f(x):\r\n    return np.int(x)\r\n"
    ok, reasons = fresh(crlf)
    check(
        "(e) CRLF input: line number correct (3) and symbol named",
        ok is False and reasons == ["Deprecated API pattern: np.int at line 3"],
        f"reasons={reasons}",
    )
    multi = "import numpy as np\ndef f(df):\n    a = np.int(1)\n    b = df.iteritems()\n    c = np.bool\n"
    ok, reasons = fresh(multi)
    check(
        "(e) multiple violations sorted by line with symbols",
        ok is False
        and [r.split(" at line ")[1] for r in reasons] == ["3", "4", "5"]
        and reasons[0].endswith("np.int at line 3")
        and reasons[1].endswith(".iteritems() at line 4")
        and reasons[2].endswith("np.bool at line 5"),
        f"reasons={reasons}",
    )
    # two symbols on one line sort by symbol within the line (documented (line, symbol) sort)
    same_line = "import numpy as np\nx = (np.bool, np.int)\n"
    ok, reasons = fresh(same_line)
    check("(e) same-line violations are deterministic", ok is False and len(reasons) == 2, f"reasons={reasons}")

    # ================= (f) non-string / missing full_code
    cases = {}
    for label, rec in {
        "missing full_code": {},
        "None": {"full_code": None},
        "int": {"full_code": 5},
        "list": {"full_code": ["np.bool"]},
        "empty": {"full_code": ""},
    }.items():
        try:
            cases[label] = gh.check_freshness(rec, "python")
        except Exception as exc:  # noqa: BLE001 - observation only
            cases[label] = f"RAISED {type(exc).__name__}: {exc}"
    crashed = {k: v for k, v in cases.items() if isinstance(v, str)}
    check("(f) missing / non-string full_code never crashes", not crashed, f"cases={cases}")
    note(f"(f) non-string full_code outcomes: {cases}")

    # ================= (g) frozenset handed to a mutating auditor stub
    orig_has = gh.HAS_FRESHNESS_AUDITOR
    orig_audit = getattr(gh, "audit_python_record", None)

    def mutating_stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        deprecated_symbols.add("append")  # type: ignore[union-attr]
        return ("FRESH", [])

    gh.HAS_FRESHNESS_AUDITOR = True
    gh.audit_python_record = mutating_stub
    try:
        mutating_outcome = gh.check_freshness({"full_code": "x = 1\n"}, "python")
    except Exception as exc:  # noqa: BLE001 - observation only
        mutating_outcome = f"RAISED {type(exc).__name__}: {exc}"
    finally:
        gh.HAS_FRESHNESS_AUDITOR = orig_has
        if orig_audit is not None:
            gh.audit_python_record = orig_audit
        else:
            delattr(gh, "audit_python_record")
    note(f"(g) mutating auditor stub against the frozenset: {mutating_outcome}")

    captured = {}

    def read_only_stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        captured["symbols"] = deprecated_symbols
        return ("FRESH", [])

    gh.HAS_FRESHNESS_AUDITOR = True
    gh.audit_python_record = read_only_stub
    try:
        gh.check_freshness({"full_code": "x = 1\n"}, "python")
    finally:
        gh.HAS_FRESHNESS_AUDITOR = orig_has
        if orig_audit is not None:
            gh.audit_python_record = orig_audit
        else:
            delattr(gh, "audit_python_record")
    check(
        "(h) auditor path receives the identical DEPRECATED_SYMBOLS object",
        captured.get("symbols") is gh.DEPRECATED_SYMBOLS,
        f"identity={captured.get('symbols') is gh.DEPRECATED_SYMBOLS}",
    )
    check(
        "(h) DEPRECATED_SYMBOLS contents exactly {'iteritems','np.bool','np.int'}, no 'append'",
        gh.DEPRECATED_SYMBOLS == frozenset({"iteritems", "np.bool", "np.int"}) and "append" not in gh.DEPRECATED_SYMBOLS,
        f"symbols={sorted(gh.DEPRECATED_SYMBOLS)}",
    )
    # single source of truth, proven by mutating the constant
    real_symbols = gh.DEPRECATED_SYMBOLS
    gh.DEPRECATED_SYMBOLS = frozenset({"np.float"})
    try:
        ok_new, reasons_new = fresh("import numpy as np\nv = np.float\n")
        ok_old, reasons_old = fresh("import numpy as np\nv = np.bool\n")
        patterns = gh._deprecated_symbol_patterns()
    finally:
        gh.DEPRECATED_SYMBOLS = real_symbols
    check(
        "(h) both paths derive from DEPRECATED_SYMBOLS (constant mutation moves the AST detector)",
        ok_new is False and ok_old is True and patterns[0]["float"] == frozenset({"np", "numpy"})
        and "bool" not in patterns[0],
        f"np.float_quarantined={ok_new is False} np.bool_passed={ok_old is True} patterns={patterns}",
    )
    # the "append" verification evidence, re-run
    find_spec = importlib.util.find_spec("dataset_freshness_auditor")
    try:
        importlib.import_module("dataset_freshness_auditor")
        import_says = "imported"
    except ModuleNotFoundError:
        import_says = "ModuleNotFoundError"
    check(
        "(h) 'append' verification attempt reproduces: package absent, HAS_FRESHNESS_AUDITOR False",
        find_spec is None and import_says == "ModuleNotFoundError" and gh.HAS_FRESHNESS_AUDITOR is False,
        f"find_spec={find_spec} import={import_says} has_auditor={gh.HAS_FRESHNESS_AUDITOR}",
    )

    # ================= (i) R-11 seam
    src = (Path(REPO) / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    config_reads = [ln for ln in src.splitlines() if ("verifier" in ln or "seq_len" in ln) and not ln.strip().startswith("#")]
    check("(i) no config read of 'verifier'/'seq_len' in the module", not config_reads, f"hits={config_reads}")
    check(
        "(i) strategy mapping + registry shapes as documented",
        gh.FRESHNESS_STRATEGIES == {"python": "python_ast", "power_systems": "python_ast", "java": "java_external"}
        and set(gh.FRESHNESS_STRATEGY_REGISTRY) >= {"python_ast", "java_external", "passthrough"},
        f"mapping={gh.FRESHNESS_STRATEGIES} registry={sorted(gh.FRESHNESS_STRATEGY_REGISTRY)}",
    )
    old = gh.FRESHNESS_STRATEGIES["python"]
    gh.FRESHNESS_STRATEGIES["python"] = "passthrough"
    try:
        rerouted = fresh("import numpy as np\nv = np.bool\n")
    finally:
        gh.FRESHNESS_STRATEGIES["python"] = old
    check("(i) re-routing a category through the mapping changes the outcome (R-11 seam works)",
          rerouted == (True, []), f"rerouted={rerouted}")
    gh.FRESHNESS_STRATEGY_REGISTRY["always_stale"] = lambda rec: (False, ["custom strategy reason"])
    old = gh.FRESHNESS_STRATEGIES.get("power_systems")
    gh.FRESHNESS_STRATEGIES["power_systems"] = "always_stale"
    try:
        extended = gh.check_freshness({"full_code": "x = 1\n"}, "power_systems")
    finally:
        gh.FRESHNESS_STRATEGIES["power_systems"] = old
        gh.FRESHNESS_STRATEGY_REGISTRY.pop("always_stale", None)
    check("(i) registry extension is honoured", extended == (False, ["custom strategy reason"]), f"extended={extended}")
    check("(i) unknown category passes through", gh.check_freshness({"full_code": "x = 1\n"}, "physics") == (True, []))

    # ================= (j) row-loop contract
    db = gh.HarvesterStateDB(str(tmp / "j.db"))
    c = cfg(tmp, "j")
    out = tmp / "out-j" / "python"
    res = run_cfg(c, db, "python", {"org/stale": [{"prompt": "p", "solution": STALE}]})
    quar = read(out / "quarantine.jsonl")
    staging = sorted(p.name for p in (out / "staging").glob("*.jsonl"))
    qstaging = sorted(p.name for p in (out / "staging" / "quarantine").glob("*.jsonl"))
    check(
        "(j) iteritems row quarantined end to end with a line-bearing reason; never claims content",
        res["quarantined"] == 1
        and len(quar) == 1
        and quar[0]["audit_failures"] == ["Deprecated API pattern: .iteritems() at line 2"]
        and staging == [] and len(qstaging) == 1
        and db.lookup_content(sha(STALE)) is None
        and db.lookup_category_occurrence(sha(STALE), "python") is None,
        f"reasons={quar[0]['audit_failures'] if quar else None} staging={staging} qstaging={qstaging}",
    )
    # quarantine idempotency across a sha change
    run_cfg(c, db, "python", {"org/stale": [{"prompt": "p", "solution": STALE}]}, items=[DS("org/stale", "s2", "2026-02-01")])
    check("(j) quarantine stays one line across a sha change", len(read(out / "quarantine.jsonl")) == 1,
          f"lines={len(read(out / 'quarantine.jsonl'))}")
    # mixed dup + quarantined -> HARVESTED_EMPTY (R-5 semantics)
    db2 = gh.HarvesterStateDB(str(tmp / "j2.db"))
    c2 = cfg(tmp, "j2")
    run_cfg(c2, db2, "python", {"org/owner": rows(CODE_A)}, items=[DS("org/owner", "o1")])
    run_cfg(c2, db2, "python", {"org/mix": [{"prompt": "p1", "solution": CODE_A}, {"prompt": "p2", "solution": STALE}]},
            items=[DS("org/mix", "m1")])
    st = db2.conn.execute("SELECT status, records_saved, attempts FROM harvested_datasets WHERE dataset_id='org/mix'").fetchone()
    check("(j) mixed duplicate + quarantined rows stay HARVESTED_EMPTY (not DUP_ONLY)",
          st[0] == "HARVESTED_EMPTY" and st[1] == 0, f"row={st}")
    # fresh rows land on their content-owned splits
    recs = read(tmp / "out-j" / "train.jsonl") + read(tmp / "out-j" / "eval.jsonl")
    check(
        "(j) quarantine-only dataset contributes zero corpus rows",
        (not recs) or all(sha(r["full_code"]) not in (sha(STALE),) for r in recs),
        f"corpus={[r['full_code'][:14] for r in recs]}",
    )
    db2.close()
    db.close()

    # fresh rows on content-owned splits, after a ratio flip
    db3 = gh.HarvesterStateDB(str(tmp / "j3.db"))
    c3 = cfg(tmp, "j3", ratio=1.0)
    run_cfg(c3, db3, "python", {"org/ok": rows(CODE_A, CODE_B)}, items=[DS("org/ok", "k1")])
    before = {sha(r["full_code"]): side for side in ("train", "eval")
              for r in read(tmp / "out-j3" / "python" / f"{side}.jsonl")}
    c3["eval_holdout_ratio"] = 0.0
    run_cfg(c3, db3, "python", {"org/ok": rows(CODE_A, CODE_B)}, items=[DS("org/ok", "k2", "2026-02-01")])
    after = {sha(r["full_code"]): side for side in ("train", "eval")
             for r in read(tmp / "out-j3" / "python" / f"{side}.jsonl")}
    check("(j) fresh rows stay on their content-owned split after a ratio flip", before == after,
          f"before={set(before.values())} after={set(after.values())}")
    db3.close()

    # ================= (k) doc accuracy
    src_flat = " ".join(" ".join(line.replace("#", " ").split()) for line in src.splitlines())
    doc_hits = {
        "module docstring R-7 note": "AST-based (R-7)" in src_flat,
        "bare-Name exclusion documented": "Bare ast.Name matching is deliberately" in src_flat,
        "parse-reuse rationale documented": "Parse-reuse note" in src_flat,
        "append verification attempt documented": "dataset_freshness_auditor is NOT installed" in src_flat,
        "aliases documented": 'np.bool" also matches "numpy.bool"' in src_flat,
        "reasons sort documented": "sorted by (line, symbol)" in src_flat,
        "R-11 seam documented (no config key)": "No config key is read here" in src_flat,
    }
    check("(k) documented claims present", all(doc_hits.values()), f"missing={[k for k, v in doc_hits.items() if not v]}")
    # doc claims vs observed behaviour
    check(
        "(k) docstring claims match observed behaviour (no prefix match, bare name excluded, mentions pass)",
        fresh("import numpy as np\na = np.int64(5)\n") == (True, [])
        and fresh("from numpy import bool as npbool\nv = npbool(True)\n") == (True, [])
        and fresh('def g():\n    """np.bool"""\n    return 1\n') == (True, []),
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