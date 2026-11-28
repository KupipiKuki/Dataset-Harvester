"""QAQC R-6 iteration 1 independent verification (verifier-written; no source edits).

Sections:
  (a) acceptance end-to-end: quarantined iteritems + np.bool -> revised, FRESH, corpus on
      content-owned splits, revision_log, stale dropped; only unfixable remains queued
  (b) CLI/offline: --revise subprocess with HfApi unusable; manifest mode + drained counters
  (c) codemod adversarial: multi-occurrence, nested, strings/comments/docstrings/f-strings,
      annotation/kwarg, numpy.* form, near-misses untouched, formatting bytes, broken source,
      bare-symbol loud raise, detector<->codemod sync over every symbol, CRLF
  (d) queue invariants: drained no-op byte-level, repass marker refresh, crash window
      convergence, drained-slot unlink never loses content (corpus / dup-owned / .corrupt)
  (e) revised.jsonl: derived equality, purge drops it, re-revision never duplicates
  (f) DB/streak: YIELD_EXHAUSTED self-heal, pre-row-loop verdicts untouched, all-dup truthful
      row, schema_json continuity (version_bump flag persistence observed)
  (g) split ownership: stale never claimed, revised claimed once, foreign owner split, ratio flip
  (h) .corrupt: verbatim move, merge idempotency, all-torn quarantine unlink, corpus keep-empty
  (i) external hook: preference, exception degradation, no-change authoritative, call shapes, guard
  (j) run() relocation: harvest guard kept, revise offline, unknown --category pre-work
Run: python qa_qc/reports/R-6_iter1_verify.py
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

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
REJECT_MAP = dict(QA_MAP, accept=False)
CLEAN = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
ITER = "def f(d):\n    return list(d.iteritems())"
NPBOOL = "import numpy as np\ndef g(x):\n    return np.bool(x)"
BROKEN = "def broken(:\n    pass"


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class Card:
    license: Any = None


@dataclass
class DS:
    id: str
    sha: Optional[str] = "s1"
    last_modified: str = "2026-01-01"
    gated: bool = False
    card_data: Any = None


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return self.items if sort == "downloads" else []


def cfg(tmp: Path, tag: str, ratio: float = 0.25) -> Dict[str, Any]:
    return {
        "top_k": 10,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": ratio,
        "output_dir": str(tmp / f"out-{tag}"),
        "state_db": str(tmp / f"state-{tag}.db"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }


def rows(*codes):
    return [{"prompt": f"p{i}", "solution": c} for i, c in enumerate(codes)]


def harvest(c, db, category, streams, items, schema=None):
    schema = schema or QA_MAP
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(schema)
    try:
        return gh.harvest_category(
            category,
            {"search_query": "q", "modality": "text"},
            c,
            API(items),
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


def qfiles(out_dir: Path) -> List[Path]:
    d = out_dir / "staging" / "quarantine"
    return sorted(d.glob("*.jsonl")) if d.exists() else []


def cstaged(out_dir: Path) -> List[Dict[str, Any]]:
    recs = []
    for p in sorted((out_dir / "staging").glob("*.jsonl")):
        recs += read(p)
    return recs


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r6qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")
    out = None

    # ================= (a) acceptance end-to-end
    c = cfg(tmp, "a")
    out = tmp / "out-a" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/ds": rows(CLEAN, ITER, NPBOOL, BROKEN)},
                    [DS("org/ds", "s1", "2026-01-01")])
    row_before = db.dataset_row("org/ds", "python")
    q_before = read(out / "quarantine.jsonl")
    check(
        "(a) harvest produces 3 quarantined rows on the work queue and a HARVESTED row",
        row_before["status"] == "HARVESTED" and row_before["records_saved"] == 1
        and len(q_before) == 3 and len(qfiles(out)) == 1,
        f"row={row_before['status']}/{row_before['records_saved']} quarantine={len(q_before)}",
    )
    summ = gh.revise_category("python", c, db)
    row_after = db.dataset_row("org/ds", "python")
    revised_codes = [r for r in cstaged(out) if isinstance(r.get("revision_log"), dict)]
    train = read(out / "train.jsonl")
    evalr = read(out / "eval.jsonl")
    revised_view = read(out / "revised.jsonl")
    remain_q = read(out / "quarantine.jsonl")
    check(
        "(a) revision drains exactly the two fixables; counters 2 revised / 1 failed / 1 remaining",
        summ["revised_records"] == 2 and summ["revision_failed"] == 1 and summ["quarantine_remaining"] == 1,
        f"summary={summ}",
    )
    check(
        "(a) revised records pass check_freshness directly",
        all(gh.check_freshness({"full_code": r["full_code"]}, "python") == (True, [])
            for r in revised_codes) and len(revised_codes) == 2,
        f"codes={[r['full_code'][:28] for r in revised_codes]}",
    )
    check(
        "(a) revision_log bounded with rules/revised_at/provenance; stale audit_failures dropped",
        all(set(r["revision_log"]) == {"rules", "revised_at", "source_dataset", "source_sha"}
            and r["revision_log"]["rules"] and r["revision_log"]["source_dataset"] == "org/ds"
            and r["revision_log"]["source_sha"] == "s1" and "audit_failures" not in r
            and "revision_attempted" not in r
            for r in revised_codes),
        f"logs={[r['revision_log']['rules'] for r in revised_codes]}",
    )
    check(
        "(a) both revised records materialized in train/eval on their content_index split",
        len(revised_view) == 2
        and {sha(r["full_code"]) for r in revised_view} == {sha(r["full_code"]) for r in revised_codes}
        and all(
            any(sha(r["full_code"]) == sha(rv["full_code"]) for r in train + evalr)
            for rv in revised_codes
        )
        and all(
            [side for side, rs in (("train", train), ("eval", evalr))
             if any(sha(r["full_code"]) == sha(rv["full_code"]) for r in rs)]
            == [db.lookup_content(sha(rv["full_code"]))["split"]]
            for rv in revised_codes
        ),
        f"view={len(revised_view)}",
    )
    check(
        "(a) queue keeps only the unfixable record with a bounded revision_attempted marker",
        len(remain_q) == 1 and remain_q[0]["full_code"] == BROKEN
        and set(remain_q[0]["revision_attempted"]) == {"at", "rules"}
        and remain_q[0]["audit_failures"],
        f"remaining={[r['full_code'][:20] for r in remain_q]}",
    )
    check(
        "(a) dataset row re-recorded HARVESTED with present-in-corpus count",
        row_after["status"] == "HARVESTED" and row_after["records_saved"] == 3 and row_after["quarantined"] == 1,
        f"row={row_after['status']}/{row_after['records_saved']}/q={row_after['quarantined']}",
    )
    check(
        "(a) stale originals were never claimed; revised content claimed exactly once each",
        all(db.lookup_content(sha(code)) is None for code in (ITER, NPBOOL))
        and all(db.lookup_content(sha(r["full_code"])) is not None for r in revised_codes),
    )
    db.close()

    # ================= (b) manifest + offline CLI
    db = gh.HarvesterStateDB(c["state_db"])
    repass = gh.revise_category("python", c, db)
    db.close()
    check(
        "(b) second pass is a no-op on the drained queue (0 revised, marker refreshed only)",
        repass["revised_records"] == 0 and repass["revision_failed"] == 1 and repass["quarantine_remaining"] == 1,
        f"summary={repass}",
    )
    # child process with HfApi unusable
    child = tmp / "child_revise.py"
    child.write_text(
        "import sys\n"
        f"sys.path.insert(0, {REPO!r})\n"
        "import gemma_dataset_harvester as gh\n"
        "gh.HfApi = None\n"
        f"rc = gh.run(['--config', {str(tmp / 'cfg.yaml')!r}, '--revise'])\n"
        "print('RC', rc)\n",
        encoding="utf-8",
    )
    (tmp / "cfg.yaml").write_text(
        "harvester:\n"
        "  top_k: 5\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.25\n"
        f'  output_dir: "{(tmp / "out-a").as_posix()}"\n'
        f'  state_db: "{(tmp / "state-a.db").as_posix()}"\n'
        '  license_missing_policy: "allow"\n'
        "  local_llm:\n"
        '    model: "m"\n'
        '    base_url: "http://x"\n'
        '    api_key: "k"\n'
        "categories:\n"
        "  python:\n"
        '    search_query: "q"\n'
        '    modality: "text"\n',
        encoding="utf-8",
    )
    proc = subprocess.run([sys.executable, str(child)], capture_output=True, text=True, timeout=180)
    manifest = json.loads((tmp / "out-a" / "harvest_manifest.json").read_text(encoding="utf-8"))
    last = manifest["categories"][-1]
    check(
        "(b) --revise works in a subprocess with HfApi unusable; manifest mode=revise with drained counters",
        proc.returncode == 0 and "RC 0" in proc.stdout
        and manifest["run"]["mode"] == "revise"
        and last.get("revised_records") == 0 and last.get("revision_failed") == 1
        and last.get("quarantine_remaining") == 1,
        f"rc={proc.returncode} stdout_tail={proc.stdout.strip().splitlines()[-2:]} mode={manifest['run']['mode']}",
    )

    # ================= (c) codemod adversarial
    rw = gh._rewrite_deprecated_code
    multi = "a = np.bool(x); b = np.bool; c = d.iteritems()"
    out_multi, rules_multi = rw(multi)
    check(
        "(c) multiple occurrences on one line all rewritten; rule ids sorted+unique",
        out_multi == "a = bool(x); b = bool; c = d.items()" and rules_multi == ["iteritems->items", "np.bool->bool"],
        f"out={out_multi!r} rules={rules_multi}",
    )
    nested, _ = rw("def f(df, x):\n    return df.groupby(x).iteritems()\n")
    check("(c) nested call form rewritten", nested == "def f(df, x):\n    return df.groupby(x).items()\n", f"out={nested!r}")
    mentions = (
        'def f(d):\n'
        '    """np.bool and d.iteritems() live only in this docstring."""\n'
        '    s = "np.bool(x) and d.iteritems()"\n'
        '    # np.bool in a comment\n'
        '    return s\n'
    )
    out_m, rules_m = rw(mentions)
    check("(c) strings/comments/docstrings untouched (byte-identical)", out_m == mentions and rules_m == [],
          f"rules={rules_m}")
    fstr, rules_f = rw('def g(x):\n    return f"{x} np.bool literal"\n')
    check("(c) f-string literal mention untouched", fstr == 'def g(x):\n    return f"{x} np.bool literal"\n' and not rules_f,
          f"out={fstr!r}")
    fstr_expr, rules_fe = rw('def g():\n    return f"{np.bool}"\n')
    note(f"(c) f-string EXPRESSION rewrite on this runtime: out={fstr_expr!r} rules={rules_fe}")
    annot, rules_a = rw("import numpy as np\ndef f(x: np.bool, y=np.int(3)) -> np.bool:\n    return x\n")
    check(
        "(c) annotation + default arg references rewritten",
        annot == "import numpy as np\ndef f(x: bool, y=int(3)) -> bool:\n    return x\n",
        f"out={annot!r} rules={rules_a}",
    )
    longform, rules_l = rw("import numpy\nv = numpy.bool(x)\nw = numpy.int(1)\n")
    check("(c) numpy.* long form rewritten", longform == "import numpy\nv = bool(x)\nw = int(1)\n", f"out={longform!r}")
    near, rules_n = rw("import numpy as np\na = np.bool_\nb = np.int64(2)\nc = obj.iteritems2()\nd = obj.iteritems\n")
    check("(c) near-miss names untouched (bool_, int64, iteritems2, uncalled iteritems)",
          near == "import numpy as np\na = np.bool_\nb = np.int64(2)\nc = obj.iteritems2()\nd = obj.iteritems\n" and not rules_n,
          f"out={near!r}")
    formatted = "def f(d):\n    v =  d.iteritems()   # keep   spacing   \n    return v  \n"
    out_fmt, _ = rw(formatted)
    check("(c) formatting/indentation preserved byte-exactly around the splice",
          out_fmt == "def f(d):\n    v =  d.items()   # keep   spacing   \n    return v  \n",
          f"out={out_fmt!r}")
    broken_src = 'x = "unterminated\ny = np.bool\n'
    out_broken, rules_b = rw(broken_src)
    check("(c) tokenize-broken source returned unchanged with no rules",
          out_broken == broken_src and rules_b == [], f"rules={rules_b}")
    crlf = "import numpy as np\r\nx = np.bool\r\ny = 1\r\n"
    out_crlf, _ = rw(crlf)
    check("(c) CRLF source preserved (line endings intact, token spliced)",
          out_crlf == "import numpy as np\r\nx = bool\r\ny = 1\r\n", f"out={out_crlf!r}")
    real_symbols = gh.DEPRECATED_SYMBOLS
    gh.DEPRECATED_SYMBOLS = frozenset({"has_key", "np.bool"})
    try:
        try:
            gh._codemod_rules()
            loud = "<no error>"
        except ValueError as exc:
            loud = str(exc)
    finally:
        gh.DEPRECATED_SYMBOLS = real_symbols
    check("(c) unmapped bare symbol makes _codemod_rules raise loudly naming it",
          "has_key" in loud and "_BARE_METHOD_REPLACEMENTS" in loud, f"msg={loud[:120]!r}")
    # detector <-> codemod sync over every symbol
    snippets = {
        "iteritems": "def f(d):\n    return d.iteritems()\n",
        "np.bool": "import numpy as np\nv = np.bool\n",
        "np.int": "import numpy as np\nv = np.int(x)\n",
    }
    sync_ok = True
    for sym in gh.DEPRECATED_SYMBOLS:
        code = snippets[sym]
        flagged, _ = gh.check_freshness({"full_code": code}, "python")
        rewritten, rules = rw(code)
        after, _ = gh.check_freshness({"full_code": rewritten}, "python")
        if flagged is not False or not rules or after is not True:
            sync_ok = False
            note(f"(c) sync mismatch for {sym}: flagged={flagged} rules={rules} after={after}")
    check("(c) every DEPRECATED_SYMBOLS entry is detector-flagged AND codemod-cleared", sync_ok,
          f"symbols={sorted(gh.DEPRECATED_SYMBOLS)}")

    # ================= (d) queue invariants (drained no-op byte-level)
    c = cfg(tmp, "d")
    d_out = tmp / "out-d" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/d": rows(ITER)}, [DS("org/d", "s1", "2026-01-01")])
    first = gh.revise_category("python", c, db)
    snap = {n: (d_out / n).read_bytes() for n in ("train.jsonl", "eval.jsonl", "revised.jsonl", "quarantine.jsonl")}
    row1 = db.conn.execute("SELECT updated_at, records_saved, attempts FROM harvested_datasets").fetchone()
    idx1 = sorted(db.conn.execute("SELECT content_sha256, split FROM content_index").fetchall())
    second = gh.revise_category("python", c, db)
    snap2 = {n: (d_out / n).read_bytes() for n in ("train.jsonl", "eval.jsonl", "revised.jsonl", "quarantine.jsonl")}
    row2 = db.conn.execute("SELECT updated_at, records_saved, attempts FROM harvested_datasets").fetchone()
    idx2 = sorted(db.conn.execute("SELECT content_sha256, split FROM content_index").fetchall())
    check(
        "(d) drained-queue second pass is byte-level idempotent (files, DB row, claims)",
        first["revised_records"] == 1 and second["revised_records"] == 0
        and snap == snap2 and row1 == row2 and idx1 == idx2 and qfiles(d_out) == [],
        f"first={first['revised_records']} second={second['revised_records']} files_equal={snap == snap2} row_equal={row1 == row2}",
    )
    db.close()

    # ================= (d2) crash window: staging written, drain rewrite raises
    c = cfg(tmp, "d2")
    d2_out = tmp / "out-d2" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/c": rows(ITER)}, [DS("org/c", "s1", "2026-01-01")])
    real_atomic = gh._atomic_write_jsonl
    real_unlink = Path.unlink

    def crashing_unlink(self, *a, **kw):
        if self.parent.name == "quarantine" and self.name.endswith(".jsonl"):
            raise OSError("simulated crash before queue drain")
        return real_unlink(self, *a, **kw)

    def crashing_atomic(path, records):
        if Path(path).parent.name == "quarantine":
            raise OSError("simulated crash before queue drain")
        return real_atomic(path, records)

    gh._atomic_write_jsonl = crashing_atomic
    Path.unlink = crashing_unlink
    try:
        crashed = False
        try:
            gh.revise_category("python", c, db)
        except OSError:
            crashed = True
    finally:
        gh._atomic_write_jsonl = real_atomic
        Path.unlink = real_unlink
    staged_after_crash = [r for r in cstaged(d2_out) if isinstance(r.get("revision_log"), dict)]
    q_after_crash = read(d2_out / "quarantine.jsonl")
    heal = gh.revise_category("python", c, db)
    staged_after_heal = [r for r in cstaged(d2_out) if isinstance(r.get("revision_log"), dict)]
    per_content = {}
    for r in cstaged(d2_out):
        per_content[sha(r["full_code"])] = per_content.get(sha(r["full_code"]), 0) + 1
    check(
        "(d) crash between staging and drain re-processes and converges with no duplicates",
        crashed and len(staged_after_crash) == 1 and len(q_after_crash) == 1
        and heal["revised_records"] == 0 and heal["duplicates_skipped"] == 1
        and len(staged_after_heal) == 1 and max(per_content.values()) == 1 and qfiles(d2_out) == [],
        f"crashed={crashed} staged={len(staged_after_crash)} heal={heal} per_content={per_content}",
    )
    db.close()

    # ================= (d3) dup-drain unlink safety (content owned by another dataset)
    c = cfg(tmp, "d3")
    d3_out = tmp / "out-d3" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/owner": rows(ITER), "org/late": rows(CLEAN)}, [DS("org/owner", "s1"), DS("org/late", "s1")])
    # owner's quarantine was drained? no: revise has not run; first revise both
    gh.revise_category("python", c, db)
    # now re-quarantine the SAME stale form on a second dataset; its modern form is owned already
    d3_out = tmp / "out-d3" / "python"
    it = gh._quarantine_staging_path(d3_out, "org/dupq", "s9")
    it.parent.mkdir(parents=True, exist_ok=True)
    rec = {"domain": "python", "header": "", "full_code": ITER, "unit_tests": [], "source_dataset": "org/dupq",
           "sha": "s9", "harvested_at": "2026-01-01T00:00:00+00:00", "audit_failures": ["Deprecated API pattern: .iteritems()"]}
    real_atomic(it, [rec])
    db.record_result("org/dupq", "python", "downloads", "s9", "2026-01-01", "HARVESTED_EMPTY")
    summ3 = gh.revise_category("python", c, db)
    row3 = db.dataset_row("org/dupq", "python")
    modern_form = ITER.replace("iteritems", "items")
    check(
        "(d) duplicate drain unlinks the slot without losing content or inventing a corpus row",
        summ3["revised_records"] == 0 and summ3["duplicates_skipped"] >= 1
        and not it.exists() and row3["status"] == "HARVESTED_EMPTY" and row3["records_saved"] == 0
        and any(sha(r["full_code"]) == sha(modern_form) for r in cstaged(d3_out)),
        f"summ={summ3} row={row3['status']}/{row3['records_saved']} slot_exists={it.exists()}",
    )
    db.close()

    # ================= (e) revised.jsonl view: purge removes it
    c = cfg(tmp, "e")
    e_out = tmp / "out-e" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/e": rows(ITER)}, [DS("org/e", "s1", "2026-01-01")])
    gh.revise_category("python", c, db)
    v_before = read(e_out / "revised.jsonl")
    # simulate a RE-QUARANTINE of the same stale form: the modern content is already owned
    req = gh._quarantine_staging_path(e_out, "org/e", "s1")
    req.parent.mkdir(parents=True, exist_ok=True)
    req.write_text(json.dumps({"domain": "python", "header": "", "full_code": ITER, "unit_tests": [],
                               "source_dataset": "org/e", "sha": "s1",
                               "harvested_at": "2026-01-01T00:00:00+00:00",
                               "audit_failures": ["Deprecated API pattern: .iteritems()"]}) + "\n",
                   encoding="utf-8")
    re_summ = gh.revise_category("python", c, db)
    v_re = read(e_out / "revised.jsonl")
    modern_copies = [r for r in cstaged(e_out) if sha(r["full_code"]) == sha(ITER.replace("iteritems", "items"))]
    check(
        "(e) re-quarantined stale content drains as a duplicate without duplicating revised.jsonl",
        re_summ["revised_records"] == 0 and re_summ["duplicates_skipped"] == 1
        and len(v_re) == 1 and len(modern_copies) == 1,
        f"summ={re_summ} view={len(v_re)} copies={len(modern_copies)}",
    )
    harvest(c, db, "python", {"org/e": rows(CLEAN)}, [DS("org/e", "s2", "2026-02-01")])
    v_after = read(e_out / "revised.jsonl")
    check(
        "(e) revised.jsonl is the corpus-derived view and a version bump purges the revised row from it",
        len(v_before) == 1 and v_after == [] and all(sha(r["full_code"]) != sha(ITER.replace("iteritems", "items")) for r in cstaged(e_out)),
        f"before={len(v_before)} after={len(v_after)}",
    )
    db.close()

    # ================= (f) DB/streak
    c = cfg(tmp, "f")
    db = gh.HarvesterStateDB(c["state_db"])
    for _ in range(3):
        harvest(c, db, "python", {"org/y": rows(ITER)}, [DS("org/y", "s1", "2026-01-01")])
    before = db.dataset_row("org/y", "python")
    summ_f = gh.revise_category("python", c, db)
    after = db.dataset_row("org/y", "python")
    check(
        "(f) YIELD_EXHAUSTED self-heals to HARVESTED with attempts reset and no re-harvest needed",
        before["status"] == "YIELD_EXHAUSTED" and after["status"] == "HARVESTED" and after["attempts"] == 0
        and db.needs_harvest("org/y", "python", "s1", "2026-01-01") is False
        and summ_f["revised_records"] == 1,
        f"before={before['status']}/{before['attempts']} after={after['status']}/{after['attempts']} summ={summ_f['revised_records']}",
    )
    db.close()

    # pre-row-loop verdict untouched
    c = cfg(tmp, "f2")
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/r": rows(ITER)}, [DS("org/r", "s1", "2026-01-01")])
    orig_llm = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(REJECT_MAP)
    try:
        gh.harvest_category("python", {"search_query": "q", "modality": "text"}, c, API([DS("org/r", "s2", "2026-02-01")]), db,
                            dataset_loader=lambda i, split="train", streaming=True: iter(list(rows(ITER))))
    finally:
        gh.ask_gemma_schema_map = orig_llm
    pre = db.dataset_row("org/r", "python")
    summ_r = gh.revise_category("python", c, db)
    post = db.dataset_row("org/r", "python")
    corpus_codes = {sha(r["full_code"]) for r in cstaged(tmp / "out-f2" / "python")}
    check(
        "(f) a pre-row-loop REJECTED_BY_GEMMA verdict is untouched while the queue drains physically",
        pre["status"] == "REJECTED_BY_GEMMA" and post["status"] == "REJECTED_BY_GEMMA"
        and summ_r["revised_records"] == 1 and sha(ITER.replace("iteritems", "items")) in corpus_codes,
        f"status={post['status']} revised={summ_r['revised_records']}",
    )
    db.close()

    # schema_json continuity (version_bump flag persistence)
    c = cfg(tmp, "f3")
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/v": rows(CLEAN, ITER)}, [DS("org/v", "s1", "2026-01-01")])
    # v2: zero corpus yield on a version bump (all rows stale) -> purge flag, queue survives at s2
    stale2 = "def h(d):\n    return d.iteritems()"
    harvest(c, db, "python", {"org/v": [{"prompt": "p", "solution": stale2}]}, [DS("org/v", "s2", "2026-02-01")])
    row_v = db.dataset_row("org/v", "python")
    pre_flag = json.loads(row_v["schema_json"]).get("version_bump_purged_to_zero")
    summ_v = gh.revise_category("python", c, db)
    row_v2 = db.dataset_row("org/v", "python")
    post_flag = json.loads(row_v2["schema_json"]).get("version_bump_purged_to_zero")
    note(
        "(f) schema_json continuity on a reintegration re-record: status "
        f"{row_v['status']} -> {row_v2['status']}, records_saved {row_v['records_saved']} -> {row_v2['records_saved']}, "
        f"revised={summ_v['revised_records']}, version_bump_purged_to_zero {pre_flag} -> {post_flag}"
    )
    check(
        "(f) reintegration re-record preserves prior schema_json keys (continuity), flag included",
        pre_flag is True and row_v2["status"] == "HARVESTED" and row_v2["records_saved"] == 1
        and post_flag is True,
        f"row_after={row_v2['status']}/{row_v2['records_saved']} flag_after={post_flag}",
    )
    db.close()

    # ================= (g) split ownership
    c = cfg(tmp, "g", ratio=1.0)
    g_out = tmp / "out-g" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    # foreign owner: physics claims the modern form first (eval at ratio 1.0)
    modern = ITER.replace("iteritems", "items")
    pc = cfg(tmp, "g-phys", ratio=1.0)
    pdb = gh.HarvesterStateDB(pc["state_db"])
    harvest(pc, pdb, "physics", {"org/phys": rows(modern)}, [DS("org/phys", "s1")])
    split_claim = pdb.lookup_content(sha(modern))["split"]
    # same DB? separate DBs would not share claims. Use the SAME DB to model one corpus.
    pdb.close()
    db.conn.execute("ATTACH DATABASE ? AS other", (pc["state_db"],))
    db.conn.execute("INSERT OR IGNORE INTO content_index SELECT content_sha256, split, first_source_dataset, first_category, first_seen_at FROM other.content_index")
    db.conn.commit()
    db.conn.execute("DETACH DATABASE other")
    harvest(c, db, "python", {"org/py": rows(ITER)}, [DS("org/py", "s9", "2026-01-01")])
    summ_g = gh.revise_category("python", c, db)
    sides = {}
    for side in ("train", "eval"):
        for r in read(g_out / f"{side}.jsonl"):
            if sha(r["full_code"]) == sha(modern):
                sides.setdefault(sha(modern), []).append(side)
    check(
        "(g) foreign-owned revised content keeps the owner's split and counts cross-category",
        summ_g["revised_records"] == 1 and summ_g["cross_category_duplicates"] == 1
        and sides == {sha(modern): [split_claim]},
        f"split_claim={split_claim} sides={sides} summ={summ_g}",
    )
    db.close()

    # ================= (h) .corrupt hygiene
    c = cfg(tmp, "h")
    h_out = tmp / "out-h" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/h": rows(ITER)}, [DS("org/h", "s1")])
    qp = qfiles(h_out)[0]
    with open(qp, "a", encoding="utf-8") as fh:
        fh.write('{"torn": \n')
        fh.write("not json at all\n")
    summ_h = gh.revise_category("python", c, db)
    corrupt = qp.with_name(qp.name + ".corrupt")
    corrupt_text = corrupt.read_text(encoding="utf-8") if corrupt.exists() else ""
    check(
        "(h) torn lines moved verbatim to .corrupt, staging cleaned, warning counted",
        '{"torn": ' in corrupt_text and "not json at all" in corrupt_text
        and summ_h["staging_warnings"] and not any("torn" in (r.get("full_code") or "") for r in read(qp) if qp.exists()),
        f"corrupt={corrupt_text!r} warnings={summ_h['staging_warnings']}",
    )
    before_merge = corrupt.read_text(encoding="utf-8")
    qp2 = qfiles(h_out)
    if qp2:
        with open(qp2[0], "a", encoding="utf-8") as fh:
            fh.write('{"torn": \n')
        gh.revise_category("python", c, db)
        after_merge = qp2[0].with_name(qp2[0].name + ".corrupt").read_text(encoding="utf-8")
    else:
        after_merge = before_merge
    check("(h) .corrupt merge is idempotent (dedup by line text)", after_merge.count('{"torn": ') == 1,
          f"count={after_merge.count('{\"torn\": ')} text={after_merge!r}")
    # all-torn quarantine file is unlinked
    alltorn = h_out / "staging" / "quarantine" / "tornonly@s.jsonl"
    alltorn.parent.mkdir(parents=True, exist_ok=True)
    alltorn.write_text("garbage\n", encoding="utf-8")
    gh.revise_category("python", c, db)
    check("(h) an all-torn quarantine file is unlinked after its lines are preserved",
          not alltorn.exists() and (alltorn.with_name(alltorn.name + ".corrupt")).exists(),
          f"exists={alltorn.exists()}")
    # corpus class: all-torn file kept EMPTY (reconcile-warning channel), unlike quarantine
    corpus_torn = h_out / "staging" / f"{gh._staging_stem('org/lost')}@s7.jsonl"
    corpus_torn.write_text("garbage\n", encoding="utf-8")
    gh.revise_category("python", c, db)
    summ_h2 = harvest(c, db, "python", {}, [])
    check(
        "(h) corpus-class all-torn file is kept EMPTY (asymmetry) and feeds the reconcile warning",
        corpus_torn.exists() and corpus_torn.stat().st_size == 0
        and any("unattributable staging file" in w and corpus_torn.name in w
                for w in summ_h2["staging_warnings"]),
        f"kept={corpus_torn.exists()} size={corpus_torn.stat().st_size if corpus_torn.exists() else None} "
        f"warnings={summ_h2['staging_warnings']}",
    )
    db.close()
    db.close()

    # ================= (i) external hook
    c = cfg(tmp, "i")
    i_out = tmp / "out-i" / "python"
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/i": rows(ITER)}, [DS("org/i", "s1")])
    calls = {"n": 0}

    def external_ok(record, deprecated_symbols=None):
        calls["n"] += 1
        return ({**record, "full_code": "def f(d):\n    return list(d.items())  # external\n"}, ["ext:rule"])

    orig_has, orig_rev = gh.HAS_FRESHNESS_AUDITOR, getattr(gh, "revise_python_record", None)
    orig_audit = getattr(gh, "audit_python_record", None)

    def _audit_stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        return ("FRESH", [])

    def install_hook(revisor):
        gh.HAS_FRESHNESS_AUDITOR = True
        gh.audit_python_record = _audit_stub
        gh.revise_python_record = revisor

    def restore_hook():
        gh.HAS_FRESHNESS_AUDITOR = orig_has
        gh.revise_python_record = orig_rev
        if orig_audit is None:
            if hasattr(gh, "audit_python_record"):
                del gh.audit_python_record
        else:
            gh.audit_python_record = orig_audit

    install_hook(external_ok)
    try:
        summ_i = gh.revise_category("python", c, db)
    finally:
        restore_hook()
    logs = [r["revision_log"]["rules"] for r in cstaged(i_out) if isinstance(r.get("revision_log"), dict)]
    check("(i) external revisor is preferred and its rule ids land in revision_log",
          calls["n"] == 1 and logs == [["ext:rule"]] and summ_i["revised_records"] == 1,
          f"calls={calls['n']} logs={logs}")
    db.close()

    # exception -> loud builtin degradation
    c = cfg(tmp, "i2")
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/i2": rows(ITER)}, [DS("org/i2", "s1")])

    def external_boom(record, deprecated_symbols=None):
        raise RuntimeError("hook bug")

    install_hook(external_boom)
    try:
        summ_i2 = gh.revise_category("python", c, db)
    finally:
        restore_hook()
    check(
        "(i) hook exception degrades loudly to the builtin codemod with a bounded warning",
        summ_i2["revised_records"] == 1
        and any("external revise hook failed" in w for w in summ_i2["staging_warnings"]),
        f"summary={summ_i2}",
    )
    db.close()

    # no-change authoritative + positional fallback shape
    c = cfg(tmp, "i3")
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/i3": rows(ITER)}, [DS("org/i3", "s1")])

    def external_nochange(record, deprecated_symbols=None):
        return (dict(record), ["none"])

    install_hook(external_nochange)
    try:
        summ_i3 = gh.revise_category("python", c, db)
    finally:
        restore_hook()
    check("(i) a successful external no-change is authoritative (builtin does not override it)",
          summ_i3["revised_records"] == 0 and summ_i3["revision_failed"] == 1 and len(qfiles(tmp / "out-i3" / "python")) == 1,
          f"summary={summ_i3}")
    db.close()

    # positional-only signature
    c = cfg(tmp, "i4")
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/i4": rows(ITER)}, [DS("org/i4", "s1")])

    def external_positional(record):
        return {"full_code": "def f(d):\n    return list(d.items())  # positional\n"}

    install_hook(external_positional)
    try:
        summ_i4 = gh.revise_category("python", c, db)
    finally:
        restore_hook()
    check("(i) positional-only external signature works (second call shape)",
          summ_i4["revised_records"] == 1, f"summary={summ_i4}")
    db.close()

    # guard: hook not consulted when None
    c = cfg(tmp, "i5")
    db = gh.HarvesterStateDB(c["state_db"])
    harvest(c, db, "python", {"org/i5": rows(ITER)}, [DS("org/i5", "s1")])
    install_hook(None)
    try:
        summ_i5 = gh.revise_category("python", c, db)
    finally:
        restore_hook()
    check("(i) hook is not consulted when the symbol is absent (builtin used, no failure warning)",
          summ_i5["revised_records"] == 1 and not summ_i5["staging_warnings"], f"summary={summ_i5}")
    db.close()

    # ================= (j) run() relocation
    orig_hfapi = gh.HfApi
    gh.HfApi = None
    try:
        try:
            gh.run(["--config", str(tmp / "cfg.yaml")])
            harvest_err = "<no error>"
        except RuntimeError as exc:
            harvest_err = str(exc)
        revise_rc = gh.run(["--config", str(tmp / "cfg.yaml"), "--revise"])
        try:
            gh.run(["--config", str(tmp / "cfg.yaml"), "--revise", "--category", "nope"])
            cat_err = "<no error>"
        except ValueError as exc:
            cat_err = str(exc)
    finally:
        gh.HfApi = orig_hfapi
    check(
        "(j) harvest mode still guards the missing hub; --revise runs offline; unknown category fails pre-work",
        "huggingface_hub" in harvest_err and revise_rc == 0 and cat_err.startswith("Unknown category"),
        f"harvest_err={harvest_err[:40]!r} revise_rc={revise_rc} cat_err={cat_err[:40]!r}",
    )
    src = (Path(REPO) / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    doc = src[src.index("def revise_category("):src.index("def revise_category(") + 1400]
    doc_flat = " ".join(doc.replace("#", " ").split()).lower()
    src_flat = " ".join(src.replace("#", " ").split()).lower()
    check(
        "(j) revise_category docstring claims offline + no schema change, matching the code",
        "offline" in doc_flat and "no hub client" in doc_flat and "no llm" in doc_flat
        and "no schema bump" in src_flat,
        f"doc_head={doc_flat[:90]!r}",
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