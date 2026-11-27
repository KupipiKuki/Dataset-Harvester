"""QAQC R-4 iteration 2 independent verification (verifier-written; no repo source edits).

Targets QAQC F-1 closure plus the coder's iteration-2 design notes:
  (x) three datasets in category Y carrying X-owned content -> 1 copy, dups==2, cross_cat==1
  (y) owner category re-harvest after sha bump -> no second copy, records_saved idempotent
  (z) iteration-1-style DB (content_index only, no content_category): reopen backfills,
      same-category harvest skips instead of rewriting
  (w) quarantined foreign-owned content claims neither table
  (v) claim_category_occurrence returns True once, False afterwards (same handle + reopen)
  (n2) note 2: global claim in THIS category but no presence row -> stored split, cross_cat==0
  (n1) note 1: simulate the read->claim race -> defensive branch never writes, no crash
  (n3) note 3: bound on the iteration-1 foreign-write drift (at most one extra copy)
  (n4) note 4: backfill is correctness-neutral on repeat opens
  (iv) global split invariant across categories after mixed harvest with header variants
  (fi) claim-before-write failure injection: phantom presence row? (robustness note only)
Run: python qa_qc/reports/R-4_iter2_verify.py
"""
import hashlib
import json
import sys
import tempfile
from dataclasses import dataclass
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
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass
class DS:
    id: str
    sha: str = "sha1"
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
    return [{"prompt": f"implement {i}", "solution": c} for i, c in enumerate(codes)]


def run(c, db, category, streams, items=None, schema=None):
    schema = schema or QA_MAP
    orig = gh.ask_gemma_schema_map
    gh.ask_gemma_schema_map = lambda **kw: dict(schema)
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


def records(out_dir):
    out = []
    for side in ("train", "eval"):
        p = Path(out_dir) / f"{side}.jsonl"
        if p.exists():
            out += [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line]
    return out


def content_sides(out_dir):
    res = {}
    for side in ("train", "eval"):
        p = Path(out_dir) / f"{side}.jsonl"
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if line:
                res.setdefault(sha(json.loads(line)["full_code"]), []).append(side)
    return res


def table_rows(db, table):
    cols = [r[1] for r in db.conn.execute(f"PRAGMA table_info({table})")]
    return cols, db.conn.execute(f"SELECT * FROM {table}").fetchall()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r4qa2_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ---------------- (x) three datasets in the destination category
    db = gh.HarvesterStateDB(str(tmp / "x.db"))
    c = cfg(tmp, "x")
    run(c, db, "physics", {"org/phys": rows(CODE_A)})
    res = run(c, db, "python", {"org/p1": rows(CODE_A), "org/p2": rows(CODE_A), "org/p3": rows(CODE_A)})
    py = records(tmp / "out-x" / "python")
    check(
        "(x) 3 datasets bring X-owned content -> 1 copy, dups==2, cross_cat==1",
        len(py) == 1 and res["duplicates_skipped"] == 2 and res["cross_category_duplicates"] == 1,
        f"physical={len(py)}, summary={res}",
    )
    check(
        "(x) writer of the single copy is the first dataset, split is the owner's",
        py[0]["source_dataset"] == "org/p1"
        and content_sides(tmp / "out-x" / "physics").get(sha(CODE_A)) == content_sides(tmp / "out-x" / "python").get(sha(CODE_A)),
        f"record_source={py[0]['source_dataset']}, phys={content_sides(tmp / 'out-x' / 'physics')}",
    )
    check(
        "(x) presence ledger has exactly one row for (sha, python)",
        db.conn.execute("SELECT COUNT(*) FROM content_category WHERE content_sha256=? AND category='python'", (sha(CODE_A),)).fetchone()[0] == 1,
        "count==1",
    )
    db.close()

    # ---------------- (y) owner category re-harvest after sha bump
    db = gh.HarvesterStateDB(str(tmp / "y.db"))
    c = cfg(tmp, "y")
    run(c, db, "python", {"org/own": rows(CODE_A, CODE_B)})
    before = len(records(tmp / "out-y" / "python"))
    res2 = run(c, db, "python", {"org/own": rows(CODE_A, CODE_B)}, items=[DS("org/own", "sha2", "2026-02-01")])
    after = len(records(tmp / "out-y" / "python"))
    st = db.conn.execute("SELECT status, records_saved FROM harvested_datasets WHERE dataset_id='org/own'").fetchone()
    check(
        "(y) owner re-harvest appends nothing, counts both records idempotently",
        before == after == 2 and res2["duplicates_skipped"] == 2 and st == ("HARVESTED", 2),
        f"before={before} after={after} summary={res2} state={st}",
    )
    db.close()

    # ---------------- (z) iteration-1-style DB backfill, with a pre-existing corpus copy
    dbpath = tmp / "z.db"
    db = gh.HarvesterStateDB(str(dbpath))
    db.claim_content(sha(CODE_A), "train", "org/first", "python")
    db.claim_content(sha(CODE_B), "eval", "org/first", "python")
    # iteration-1 outputs already on disk (one copy per content)
    out = tmp / "out-z" / "python"
    out.mkdir(parents=True)
    for side, code in (("train", CODE_A), ("eval", CODE_B)):
        (out / f"{side}.jsonl").write_text(
            json.dumps({"domain": "python", "header": "", "full_code": code, "unit_tests": [], "source_dataset": "org/first"}) + "\n",
            encoding="utf-8",
        )
    assert db.lookup_category_occurrence(sha(CODE_A), "python") is None  # iter-1 state
    db.close()

    db = gh.HarvesterStateDB(str(dbpath))  # reopen -> backfill
    pres_a = db.lookup_category_occurrence(sha(CODE_A), "python")
    pres_b = db.lookup_category_occurrence(sha(CODE_B), "python")
    check(
        "(z) backfill mirrors content_index ownership into content_category",
        pres_a is not None
        and pres_a["first_source_dataset"] == "org/first"
        and pres_b is not None
        and pres_b["first_source_dataset"] == "org/first",
        f"presence(A)={pres_a} presence(B)={pres_b}",
    )
    z = cfg(tmp, "z")
    z["output_dir"] = str(tmp / "out-z")
    res = run(z, db, "python", {"org/new": rows(CODE_A, CODE_B)})
    check(
        "(z) post-backfill harvest skips instead of rewriting the corpus",
        len(records(out)) == 2 and res["duplicates_skipped"] == 2 and res["train_rows"] + res["eval_rows"] == 0,
        f"physical={len(records(out))}, summary={res}",
    )
    check(
        "(z) split ownership untouched by backfill + skip",
        db.lookup_content(sha(CODE_A))["split"] == "train" and db.lookup_content(sha(CODE_B))["split"] == "eval",
        f"A={db.lookup_content(sha(CODE_A))['split']}, B={db.lookup_content(sha(CODE_B))['split']}",
    )
    db.close()

    # ---------------- (w) quarantined foreign-owned content claims neither table
    stale = "def legacy(df):\n    return list(df.iteritems())"
    db = gh.HarvesterStateDB(str(tmp / "w.db"))
    db.claim_content(sha(stale), "train", "org/phys", "physics")  # simulate foreign ownership
    res = run(cfg(tmp, "w"), db, "python", {"org/stale": [{"prompt": "x", "solution": stale}]})
    check(
        "(w) quarantined content claims no presence row and leaves the global claim untouched",
        res["quarantined"] == 1
        and res["duplicates_skipped"] == 0
        and db.lookup_category_occurrence(sha(stale), "python") is None
        and db.lookup_content(sha(stale))["first_category"] == "physics",
        f"summary={res}, presence={db.lookup_category_occurrence(sha(stale), 'python')}, claim={db.lookup_content(sha(stale))}",
    )
    db.close()

    # ---------------- (v) claim_category_occurrence return semantics
    db = gh.HarvesterStateDB(str(tmp / "v.db"))
    first = db.claim_category_occurrence("deadbeef", "python", "org/a")
    second = db.claim_category_occurrence("deadbeef", "python", "org/b")
    other_cat = db.claim_category_occurrence("deadbeef", "physics", "org/b")
    db.close()
    db = gh.HarvesterStateDB(str(tmp / "v.db"))
    after_reopen = db.claim_category_occurrence("deadbeef", "python", "org/c")
    pres = db.lookup_category_occurrence("deadbeef", "python")
    db.close()
    check(
        "(v) True on first insert, False afterwards (same handle, other category, reopen)",
        first is True
        and second is False
        and other_cat is True
        and after_reopen is False
        and pres["first_source_dataset"] == "org/a",
        f"first={first} second={second} other_cat={other_cat} reopen={after_reopen} presence={pres}",
    )

    # ---------------- (n2) global claim in THIS category but no presence row
    db = gh.HarvesterStateDB(str(tmp / "n2.db"))
    db.claim_content(sha(CODE_C), "eval", "org/orig", "python")  # claim without presence (direct API)
    res = run(cfg(tmp, "n2"), db, "python", {"org/new": rows(CODE_C)})
    sides = content_sides(tmp / "out-n2" / "python")
    check(
        "(n2) stored split used, cross_category_duplicates stays 0, record written",
        sides.get(sha(CODE_C)) == ["eval"] and res["cross_category_duplicates"] == 0 and res["duplicates_skipped"] == 0,
        f"sides={sides}, summary={res}",
    )
    db.close()

    # ---------------- (n1) defensive branch: simulate a claim between read and insert
    db = gh.HarvesterStateDB(str(tmp / "n1.db"))
    db.claim_category_occurrence(sha(CODE_A), "python", "org/racer")  # concurrent writer already won
    real_lookup = gh.HarvesterStateDB.lookup_category_occurrence
    calls = {"n": 0}

    def racing_lookup(self, content_sha256, category):
        # pretend the pre-freshness read did not see the concurrent claim
        calls["n"] += 1
        if calls["n"] == 1 and content_sha256 == sha(CODE_A):
            return None
        return real_lookup(self, content_sha256, category)

    gh.HarvesterStateDB.lookup_category_occurrence = racing_lookup
    try:
        res = run(cfg(tmp, "n1"), db, "python", {"org/late": rows(CODE_A)})
    finally:
        gh.HarvesterStateDB.lookup_category_occurrence = real_lookup
    check(
        "(n1) race branch writes nothing, counts one skip, no crash",
        len(records(tmp / "out-n1" / "python")) == 0
        and res["duplicates_skipped"] == 1
        and res["cross_category_duplicates"] == 0,
        f"physical={len(records(tmp / 'out-n1' / 'python'))}, summary={res}",
    )
    st = db.conn.execute("SELECT status, records_saved FROM harvested_datasets WHERE dataset_id='org/late'").fetchone()
    note(f"(n1) race-branch dataset status={st} (foreign writer -> 0 saved -> HARVESTED_EMPTY expected)")
    db.close()

    # ---------------- (n3) drift bound after an iteration-1 foreign-category write
    dbpath = tmp / "n3.db"
    db = gh.HarvesterStateDB(str(dbpath))
    db.claim_content(sha(CODE_A), "train", "org/phys", "physics")  # iter-1 global claim
    out = tmp / "out-n3" / "python"
    out.mkdir(parents=True)
    # iteration-1 foreign write left a copy in python but no DB trace
    (out / "train.jsonl").write_text(
        json.dumps({"domain": "python", "header": "", "full_code": CODE_A, "unit_tests": [], "source_dataset": "org/py"}) + "\n",
        encoding="utf-8",
    )
    db.close()
    db = gh.HarvesterStateDB(str(dbpath))  # backfill: only physics category mirrored
    check(
        "(n3) backfill does NOT fabricate a python presence row for the iter-1 foreign write",
        db.lookup_category_occurrence(sha(CODE_A), "python") is None
        and db.lookup_category_occurrence(sha(CODE_A), "physics") is not None,
        f"python_presence={db.lookup_category_occurrence(sha(CODE_A), 'python')}, physics_presence={db.lookup_category_occurrence(sha(CODE_A), 'physics')}",
    )
    c3 = cfg(tmp, "n3")
    c3["output_dir"] = str(tmp / "out-n3")
    run(c3, db, "python", {"org/py": rows(CODE_A)})
    after_first = len(records(out))
    for n in range(2, 5):
        run(c3, db, "python", {"org/py": rows(CODE_A)}, items=[DS("org/py", f"sha{n}", f"2026-0{n}-01")])
    after_more = len(records(out))
    check(
        "(n3) at most ONE extra copy on upgrade, then stable across further re-harvests",
        after_first == 2 and after_more == 2,
        f"copies after upgrade run={after_first}, after 3 more re-harvests={after_more}",
    )
    note(f"(n3) drift bound holds: pre-existing iter-1 copy + 1 re-write = {after_more} physical copies max")
    db.close()

    # ---------------- (n4) repeat opens are correctness-neutral
    db = gh.HarvesterStateDB(str(tmp / "n4.db"))
    db.claim_content(sha(CODE_B), "eval", "org/x", "python")
    db.close()
    snapshots = []
    for _ in range(3):
        d = gh.HarvesterStateDB(str(tmp / "n4.db"))
        snapshots.append(table_rows(d, "content_category")[1])
        d.close()
    check(
        "(n4) three reopen/backfill cycles leave content_category byte-identical",
        snapshots[0] == snapshots[1] == snapshots[2] and len(snapshots[0]) == 1,
        f"rows={snapshots[0]}",
    )

    # ---------------- (iv) global split invariant across categories, header variants
    db = gh.HarvesterStateDB(str(tmp / "iv.db"))
    c = cfg(tmp, "iv", ratio=0.35)
    streams = {
        "org/a": [{"prompt": f"h{i}", "solution": CODE_A} for i in range(3)] + rows(CODE_B),
        "org/b": rows(CODE_C, CODE_A),
    }
    run(c, db, "python", streams)
    run(c, db, "physics", streams, items=[DS("org/a", "shaP", "2026-02-01"), DS("org/b", "shaP", "2026-02-01")])
    py_s = content_sides(tmp / "out-iv" / "python")
    ph_s = content_sides(tmp / "out-iv" / "physics")
    check(
        "(iv) each content sits on exactly one side in every category, sides agree across categories",
        all(len(v) == 1 for v in py_s.values())
        and all(len(v) == 1 for v in ph_s.values())
        and all(py_s[k] == ph_s[k] for k in set(py_s) | set(ph_s)),
        f"python={py_s} physics={ph_s}",
    )
    global_sides = {}
    for k in set(py_s) | set(ph_s):
        global_sides[k] = db.lookup_content(k)["split"]
    check(
        "(iv) on-disk side equals the global claim's split for every content",
        all(py_s[k][0] == global_sides[k] for k in py_s) and all(ph_s[k][0] == global_sides[k] for k in ph_s),
        f"claims={ {k: v for k, v in global_sides.items()} }",
    )
    db.close()

    # ---------------- (fi) claim-before-write failure injection (robustness note)
    db = gh.HarvesterStateDB(str(tmp / "fi.db"))
    real_dumps = gh.json.dumps

    def exploding_dumps(obj, *a, **kw):
        if isinstance(obj, dict) and obj.get("full_code") == CODE_C:
            raise OSError("simulated disk failure")
        return real_dumps(obj, *a, **kw)

    gh.json.dumps = exploding_dumps
    try:
        run(cfg(tmp, "fi"), db, "python", {"org/fi": rows(CODE_C)})
    except OSError as exc:
        note(f"(fi) simulated write failure propagated: {exc}")
    finally:
        gh.json.dumps = real_dumps
    presence = db.lookup_category_occurrence(sha(CODE_C), "python")
    written = len(records(tmp / "out-fi" / "python"))
    note(f"(fi) after failed write: presence_row={presence} physical_rows={written}")
    res = run(cfg(tmp, "fi"), db, "python", {"org/fi": rows(CODE_C)}, items=[DS("org/fi", "shaF", "2026-02-01")])
    st = db.conn.execute("SELECT status, records_saved FROM harvested_datasets WHERE dataset_id='org/fi'").fetchone()
    phantom = presence is not None and written == 0 and len(records(tmp / "out-fi" / "python")) == 0
    note(
        f"(fi) retry after failure: physical_rows={len(records(tmp / 'out-fi' / 'python'))} summary={res} "
        f"state={st} phantom_record={phantom}"
    )
    check(
        "(fi) [robustness only] retry re-writes the lost record (no phantom HARVESTED with 0 rows)",
        not phantom or st == ("HARVESTED", 1) and len(records(tmp / "out-fi" / "python")) == 1,
        f"presence={presence}, rows={len(records(tmp / 'out-fi' / 'python'))}, state={st}",
    )
    db.close()

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())