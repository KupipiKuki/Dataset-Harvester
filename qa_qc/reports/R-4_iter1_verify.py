"""QAQC R-4 iter1 independent verification (verifier-written; does not touch source).

Checks the acceptance criteria for R-4/C-4 first-hand:
  (a) P8 invariant: 500 header variants over one full_code never straddle splits
  (b) stored claim beats eval_holdout_ratio flips (0.0 <-> 1.0), same-category and cross-category
  (c) cross-dataset same-category duplicate: one physical copy, duplicates_skipped==1, owner intact
  (d) cross-category: record in both category dirs, same split, cross_category_duplicates==1
  (e) quarantined content never claims the index; fresh identical content later can claim
  (f) persistence across DB reopen + legacy (pre-R-3/R-4) DB migration
  (g) train/eval content-sha disjointness after mixed multi-dataset harvest
  (h) extra probes: counted_shas accounting, cross-category duplicate-row behaviour,
      cross-category repeated-run behaviour, within-run dedup of cross-category content
Run: python qa_qc/reports/R-4_iter1_verify.py
"""
import hashlib
import json
import sqlite3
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
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'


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


def side_of(out_dir, code):
    hits = [s for s in ("train", "eval") if sha(code) in {sha(r["full_code"]) for r in records(Path(out_dir) / "x")}]
    return hits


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


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r4qaqc_", dir=str(Path(tempfile.gettempdir()))))
    print(f"scratch: {tmp}\n")

    # ---------------- (a) P8 invariant: 500 header variants -> one split side
    for ratio in (0.0, 0.05, 0.1, 0.25, 0.5, 1.0):
        sides = {gh.is_eval_holdout({"header": f"variant {i}", "full_code": CODE_A}, ratio) for i in range(500)}
        check(f"(a) 500 header variants constant split @ratio={ratio}", len(sides) == 1, f"sides={sides}")
    check(
        "(a) header absent from split key (dict without header works)",
        gh.is_eval_holdout({"full_code": CODE_A}, 0.1)
        == gh.is_eval_holdout({"header": "zzz", "full_code": CODE_A}, 0.1),
    )
    bucket = int(sha(CODE_A)[:8], 16) / 0xFFFFFFFF
    note(f"bucket(CODE_A)={bucket:.6f}; is_eval_holdout@0.10={gh.is_eval_holdout({'full_code': CODE_A}, 0.10)}")

    # ---------------- (b) ratio flip: claim beats later ratio
    db = gh.HarvesterStateDB(str(tmp / "b.db"))
    c = cfg(tmp, "b")
    streams = {"org/one": rows(CODE_A, CODE_B, CODE_C, CODE_D)}
    run(c, db, "python", streams)  # ratio 0.25 establishes ownership
    sides_before = content_sides(tmp / "out-b" / "python")
    # same sha again (needs_harvest false -> skipped); flip upstream sha so re-harvest runs
    c2 = cfg(tmp, "b", ratio=1.0)
    run(c2, db, "python", streams, items=[DS("org/one", "sha2", "2026-02-01")])
    sides_after_eval = content_sides(tmp / "out-b" / "python")
    c3 = cfg(tmp, "b", ratio=0.0)
    run(c3, db, "python", streams, items=[DS("org/one", "sha3", "2026-03-01")])
    sides_after_train = content_sides(tmp / "out-b" / "python")
    check(
        "(b) ratio 0.25 -> 1.0 -> 0.0 leaves each content on its original side",
        all(sorted(sides_before[k]) == sorted(sides_after_eval[k]) == sorted(sides_after_train[k]) for k in sides_before),
        f"before={sides_before} after1.0={sides_after_eval} after0.0={sides_after_train}",
    )
    counts = [len(v) for v in sides_after_train.values()]
    check(
        "(b) no duplicate appends across the two re-harvests",
        counts == [1, 1, 1, 1],
        f"per-content copy counts={counts}",
    )
    db.close()

    # cross-category ratio flip
    db = gh.HarvesterStateDB(str(tmp / "b2.db"))
    c = cfg(tmp, "b2", ratio=1.0)
    run(c, db, "physics", {"org/phys": rows(CODE_A)})
    c0 = cfg(tmp, "b2", ratio=0.0)
    res = run(c0, db, "python", {"org/py": rows(CODE_A)})
    check(
        "(b) cross-category write obeys owner split under flipped ratio",
        content_sides(tmp / "out-b2" / "python").get(sha(CODE_A)) == ["eval"]
        and res["cross_category_duplicates"] == 1,
        f"python sides={content_sides(tmp / 'out-b2' / 'python')}, res={res}",
    )
    db.close()

    # ---------------- (c) cross-dataset same-category exact duplicate
    db = gh.HarvesterStateDB(str(tmp / "c.db"))
    c = cfg(tmp, "c")
    res = run(c, db, "python", {"org/first": rows(CODE_A), "org/second": rows(CODE_A)})
    recs = records(tmp / "out-c" / "python")
    claim = db.lookup_content(sha(CODE_A))
    check(
        "(c) one physical copy + duplicates_skipped==1",
        len(recs) == 1 and res["duplicates_skipped"] == 1,
        f"physical_records={len(recs)}, summary={res}",
    )
    check(
        "(c) owner metadata intact (first dataset/category, split)",
        claim is not None
        and claim["first_source_dataset"] == "org/first"
        and claim["first_category"] == "python"
        and claim["split"] in ("train", "eval")
        and recs[0]["source_dataset"] == "org/first",
        f"claim={claim}",
    )
    # partial duplicate: second dataset has one dup + one new code
    db2 = gh.HarvesterStateDB(str(tmp / "c2.db"))
    res2 = run(cfg(tmp, "c2"), db2, "python", {"org/a": rows(CODE_A), "org/b": rows(CODE_A, CODE_B)})
    recs2 = records(tmp / "out-c2" / "python")
    check(
        "(c) partial-overlap dataset writes only its unique record",
        res2["duplicates_skipped"] == 1 and len(recs2) == 2 and {r["source_dataset"] for r in recs2} == {"org/a", "org/b"},
        f"records={[r['source_dataset'] for r in recs2]}, res={res2}",
    )
    db2.close()
    db.close()

    # ---------------- (d) cross-category: both dirs, same split
    db = gh.HarvesterStateDB(str(tmp / "d.db"))
    c = cfg(tmp, "d", ratio=0.5)
    run(c, db, "physics", {"org/phys": rows(CODE_A, CODE_B)})
    res = run(c, db, "python", {"org/py": rows(CODE_A, CODE_B)})
    phys_s = content_sides(tmp / "out-d" / "physics")
    py_s = content_sides(tmp / "out-d" / "python")
    check(
        "(d) cross-category content in both dirs on the owner's split",
        all(phys_s[k] == py_s[k] for k in phys_s) and res["cross_category_duplicates"] == 2,
        f"physics={phys_s} python={py_s} res={res}",
    )
    check(
        "(d) cross-category writes do not steal ownership",
        db.lookup_content(sha(CODE_A))["first_category"] == "physics",
        f"claim={db.lookup_content(sha(CODE_A))}",
    )
    db.close()

    # ---------------- (e) quarantine never claims; later fresh identical content claims
    stale = "def legacy(df):\n    return list(df.iteritems())\n"
    stale_norm = stale.rstrip("\n")  # normalize_row strips the target column
    db = gh.HarvesterStateDB(str(tmp / "e.db"))
    res_q = run(cfg(tmp, "e"), db, "python", {"org/stale": [{"prompt": "legacy", "solution": stale}]})
    check(
        "(e) quarantined content leaves no index entry",
        res_q["quarantined"] == 1 and db.lookup_content(sha(stale_norm)) is None,
        f"res={res_q}, claim={db.lookup_content(sha(stale_norm))}",
    )
    # identical content in a category where freshness does not apply (java) -> fresh, must claim
    res_j = run(cfg(tmp, "e"), db, "java", {"org/j": [{"prompt": "legacy", "solution": stale}]})
    claim_j = db.lookup_content(sha(stale_norm))
    check(
        "(e) same content fresh in another category can still claim normally",
        res_j["train_rows"] + res_j["eval_rows"] == 1 and claim_j is not None and claim_j["first_category"] == "java",
        f"res={res_j}, claim={claim_j}",
    )
    db.close()

    # ---------------- (f) persistence + legacy migration
    db = gh.HarvesterStateDB(str(tmp / "f.db"))
    db.claim_content(sha(CODE_A), "eval", "org/x", "python")
    db.close()
    db = gh.HarvesterStateDB(str(tmp / "f.db"))
    claim = db.lookup_content(sha(CODE_A))
    db.claim_content(sha(CODE_A), "train", "org/y", "physics")
    claim2 = db.lookup_content(sha(CODE_A))
    check(
        "(f) claim survives reopen and is immutable",
        claim["split"] == "eval" and claim2["split"] == "eval" and claim2["first_source_dataset"] == "org/x",
        f"after_reopen={claim} after_second_claim={claim2}",
    )
    db.close()

    legacy = str(tmp / "legacy.db")
    conn = sqlite3.connect(legacy)
    conn.execute(
        """
        CREATE TABLE harvested_datasets (
            dataset_id TEXT NOT NULL, category TEXT NOT NULL, rank_source TEXT NOT NULL,
            sha TEXT, last_modified TEXT, status TEXT NOT NULL,
            records_saved INTEGER DEFAULT 0, quarantined INTEGER DEFAULT 0,
            schema_json TEXT, updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_id, category)
        )
        """
    )
    conn.execute(
        "INSERT INTO harvested_datasets VALUES ('org/old','python','downloads','s','2026-01-01','HARVESTED',3,0,NULL,'2026-01-01')"
    )
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(legacy)
    cols = {r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    check(
        "(f) legacy DB migrates (attempts column + content_index), old row preserved",
        "attempts" in cols
        and "content_index" in tables
        and db.conn.execute("SELECT records_saved FROM harvested_datasets").fetchone()[0] == 3
        and db.lookup_content("nope") is None,
        f"cols={sorted(cols)}, tables={sorted(tables)}",
    )
    # legacy DB full harvest path still works end to end
    res_legacy = run(cfg(tmp, "f"), db, "python", {"org/new": rows(CODE_C)})
    check(
        "(f) harvest on migrated legacy DB writes + claims",
        res_legacy["train_rows"] + res_legacy["eval_rows"] == 1 and db.lookup_content(sha(CODE_C)) is not None,
        f"res={res_legacy}",
    )
    db.close()

    # ---------------- (g) content-sha disjointness after mixed multi-dataset harvest
    db = gh.HarvesterStateDB(str(tmp / "g.db"))
    streams = {"org/one": rows(CODE_A, CODE_B), "org/two": rows(CODE_B, CODE_C), "org/three": rows(CODE_A, CODE_C, CODE_D)}
    res = run(cfg(tmp, "g", ratio=0.4), db, "python", streams)
    sides = content_sides(tmp / "out-g" / "python")
    check(
        "(g) no content sha in both train and eval",
        all(len(v) == 1 for v in sides.values()),
        f"content->sides={sides}",
    )
    check(
        "(g) exactly 4 distinct contents, 3 dups skipped",
        len(sides) == 4 and sum(len(v) for v in sides.values()) == 4 and res["duplicates_skipped"] == 3,
        f"distinct={len(sides)}, total={sum(len(v) for v in sides.values())}, res={res}",
    )
    check(
        "(g) every written record's split matches its claim",
        all(
            db.lookup_content(k)["split"] == v[0] for k, v in sides.items()
        ),
        "checked per content",
    )
    db.close()

    # ---------------- (h) extra: counted_shas accounting
    db = gh.HarvesterStateDB(str(tmp / "h.db"))
    res = run(cfg(tmp, "h"), db, "python", {"org/dupA": rows(CODE_A, CODE_A, CODE_B)})
    st = db.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
    check(
        "(h) within-dataset dup rows not double-counted (A,A,B -> saved=2)",
        st == ("HARVESTED", 2) and len(records(tmp / "out-h" / "python")) == 2,
        f"state={st}, physical={len(records(tmp / 'out-h' / 'python'))}",
    )
    db.close()

    # (h2) CROSS-CATEGORY duplicate rows: same content arriving from TWO datasets
    # in the second category. Does 'cross-dataset exact duplicates counted and
    # skipped' still hold there?
    db = gh.HarvesterStateDB(str(tmp / "h2.db"))
    c = cfg(tmp, "h2")
    run(c, db, "physics", {"org/phys": rows(CODE_A)})
    res = run(c, db, "python", {"org/py1": rows(CODE_A), "org/py2": rows(CODE_A)})
    py = records(tmp / "out-h2" / "python")
    note(
        "(h2) cross-category dedup: python records="
        f"{[(r['source_dataset'], r['full_code'][:20]) for r in py]} summary={res}"
    )
    check(
        "(h2) same content from 2 datasets inside the 2nd category writes once, skips once",
        len(py) == 1 and res["duplicates_skipped"] == 1 and res["cross_category_duplicates"] == 1,
        f"physical_python_records={len(py)}, summary={res}",
    )
    db.close()

    # (h3) repeated cross-category harvest (new upstream sha) -> duplicate appends?
    db = gh.HarvesterStateDB(str(tmp / "h3.db"))
    c = cfg(tmp, "h3")
    run(c, db, "physics", {"org/phys": rows(CODE_A)})
    run(c, db, "python", {"org/py": rows(CODE_A)})
    run(c, db, "python", {"org/py": rows(CODE_A)}, items=[DS("org/py", "sha2", "2026-02-01")])
    py = records(tmp / "out-h3" / "python")
    check(
        "(h3) repeated cross-category re-harvest does not append the same content again",
        len(py) == 1,
        f"physical_python_records={len(py)}",
    )
    db.close()

    # (h4) SAME dataset, duplicate rows, in a category that does not own the content
    db = gh.HarvesterStateDB(str(tmp / "h4.db"))
    c = cfg(tmp, "h4")
    run(c, db, "physics", {"org/phys": rows(CODE_B)})
    res = run(c, db, "python", {"org/py1": rows(CODE_B, CODE_B)})
    py = records(tmp / "out-h4" / "python")
    check(
        "(h4) within-dataset duplicate rows in a foreign category write once, skip once",
        len(py) == 1 and res["duplicates_skipped"] == 1,
        f"physical_python_records={len(py)}, summary={res}",
    )
    db.close()

    # (i) all-duplicate dataset (content owned by another dataset, same category)
    #     -> HARVESTED_EMPTY -> consecutive zero-yield attempts -> YIELD_EXHAUSTED?
    db = gh.HarvesterStateDB(str(tmp / "i.db"))
    c = cfg(tmp, "i")
    run(c, db, "python", {"org/owner": rows(CODE_C)})
    for n in range(1, 5):
        run(
            c,
            db,
            "python",
            {"org/owner": rows(CODE_C), "org/mirror": rows(CODE_C)},
            items=[DS("org/owner", "shaO", "2026-01-01"), DS("org/mirror", f"shaM{n}", f"2026-0{n}-01")],
        )
        st = db.conn.execute(
            "SELECT status, records_saved, attempts FROM harvested_datasets WHERE dataset_id='org/mirror'"
        ).fetchone()
        print(f"[NOTE] (i) all-duplicate healthy dataset run {n}: status/records/attempts={st}")
    st = db.conn.execute(
        "SELECT status, records_saved, attempts FROM harvested_datasets WHERE dataset_id='org/mirror'"
    ).fetchone()
    note(f"(i) all-duplicate dataset final state={st}, still in corpus={len(records(tmp / 'out-i' / 'python'))} rows")
    db.close()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())