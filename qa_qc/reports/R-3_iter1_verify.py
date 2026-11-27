"""Independent QAQC verification for R-3 (iteration 1). Not part of the repo suite.

Run: python qa_qc/reports/R-3_iter1_verify.py
Every check prints PASS/FAIL; exit code 1 if any FAIL.
"""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))
    if not cond:
        FAILS.append(name)


# ---------------------------------------------------------------- helpers
class DS:
    def __init__(self, id, sha, last_modified, gated=False):
        self.id, self.sha, self.last_modified, self.gated = id, sha, last_modified, gated


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


def cfg(tmp, tag):
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(Path(tmp) / f"out-{tag}"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }


def row_of(db):
    return db.conn.execute("SELECT status, records_saved, attempts FROM harvested_datasets").fetchone()


def run_harvest(gh_mod, tmp, tag, rows, ds=None, cat_cfg=None, loader=None):
    ds = ds or DS("org/ds", "shaA", "2026-01-01")
    cat_cfg = cat_cfg or {"search_query": "p", "modality": "text"}
    if loader is None:
        loader = lambda ds_id, split="train", streaming=True: iter(list(rows))
    return gh_mod.harvest_category(tag, cat_cfg, cfg(tmp, tag), API([ds]), run_harvest.db,
                                   dataset_loader=loader)


# =============================================== 1. P5 FENCE (error statuses)
print("\n=== 1. P5 fence: error statuses never increment attempts / escalate ===")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db = gh.HarvesterStateDB(str(Path(tmp) / "fence.db"))
    ok = True
    seq = ["GEMMA_ERROR: HTTP 500", "LOAD_ERROR: gated 401", "EMPTY_DATASET"] * 5  # 15 recordings
    for i, status in enumerate(seq):
        db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", status)
        st, saved, attempts = row_of(db)
        eligible = db.needs_harvest("org/x", "python", "sha1", "2026-01-01")
        if not (st == status and attempts == 0 and saved == 0 and eligible is True):
            ok = False
            check(f"1.{i} {status}", False, f"row=({st},{saved},{attempts}) needs_harvest={eligible}")
    check("1. 15x alternating GEMMA_ERROR/LOAD_ERROR/EMPTY_DATASET: attempts stay 0, always re-eligible, never YIELD_EXHAUSTED", ok)

    # harvest_category path: loader raising => LOAD_ERROR, no attempts growth
    db2 = gh.HarvesterStateDB(str(Path(tmp) / "fence2.db"))

    def boom(ds_id, split="train", streaming=True):
        raise OSError("gated 401")

    run_harvest.db = db2
    for _ in range(5):
        run_harvest(gh, tmp, "python", None, loader=boom)
    st, saved, attempts = row_of(db2)
    check("1b. 5x harvest_category LOAD_ERROR: attempts==0, status LOAD_ERROR, re-eligible",
          attempts == 0 and st.startswith("LOAD_ERROR") and db2.needs_harvest("org/ds", "python", "shaA", "2026-01-01") is True,
          f"row=({st[:20]}...,{saved},{attempts})")
    db.close()
    db2.close()


# =============================================== 2. MIGRATION (legacy DB)
print("\n=== 2. Migration of a legacy (pre-R-3) database ===")
OLD_SCHEMA = """
CREATE TABLE harvested_datasets (
    dataset_id TEXT NOT NULL,
    category TEXT NOT NULL,
    rank_source TEXT NOT NULL,
    sha TEXT,
    last_modified TEXT,
    status TEXT NOT NULL,
    records_saved INTEGER DEFAULT 0,
    quarantined INTEGER DEFAULT 0,
    schema_json TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, category)
)
"""
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    p = str(Path(tmp) / "legacy.db")
    raw = sqlite3.connect(p)
    raw.execute(OLD_SCHEMA)
    raw.execute("INSERT INTO harvested_datasets VALUES ('org/old','python','downloads','shaOld','2026-01-01','HARVESTED',5,2,'{\"a\":1}','2025-12-31T00:00:00+00:00')")
    raw.execute("INSERT INTO harvested_datasets VALUES ('org/err','python','downloads','shaE','2026-01-01','GEMMA_ERROR: HTTP 500',0,0,NULL,'2025-12-31T00:00:00+00:00')")
    raw.commit()
    raw.close()

    db = gh.HarvesterStateDB(p)
    cols = [r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")]
    check("2a. attempts column added by migration", "attempts" in cols, f"columns={cols}")
    rows = db.conn.execute(
        "SELECT dataset_id, status, records_saved, quarantined, schema_json, attempts, sha FROM harvested_datasets ORDER BY dataset_id"
    ).fetchall()
    check("2b. legacy rows preserved with attempts defaulted to 0",
          rows == [
              ("org/err", "GEMMA_ERROR: HTTP 500", 0, 0, None, 0, "shaE"),
              ("org/old", "HARVESTED", 5, 2, '{"a":1}', 0, "shaOld"),
          ], f"rows={rows}")
    check("2c. legacy HARVESTED still skipped at same version, re-eligible after change",
          db.needs_harvest("org/old", "python", "shaOld", "2026-01-01") is False
          and db.needs_harvest("org/old", "python", "shaOld", "2026-02-01") is True)

    db.record_result("org/old", "python", "downloads", "shaOld", "2026-01-01", "HARVESTED", records_saved=5)
    db.record_result("org/old", "python", "downloads", "shaOld", "2026-01-01", "HARVESTED_EMPTY")
    got = db.conn.execute("SELECT status, attempts FROM harvested_datasets WHERE dataset_id='org/old'").fetchone()
    check("2d. post-migration upsert works; zero-yield streak counts from 0 -> 1", got == ("HARVESTED_EMPTY", 1), f"got={got}")
    db.record_result("org/old", "python", "downloads", "shaOld", "2026-01-01", "HARVESTED_EMPTY")
    got2 = db.conn.execute("SELECT status, attempts FROM harvested_datasets WHERE dataset_id='org/old'").fetchone()
    check("2e. second zero-yield -> attempts 2 (streak survives migration)", got2 == ("HARVESTED_EMPTY", 2), f"got={got2}")
    db.close()

    # idempotency: reopening an already-migrated DB must not error or duplicate
    db = gh.HarvesterStateDB(p)
    cols2 = [r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")]
    check("2f. reopening already-migrated DB is a no-op (no duplicate attempts column)",
          cols2.count("attempts") == 1, f"columns={cols2}")
    check("2g. no data loss on reopen",
          db.conn.execute("SELECT COUNT(*) FROM harvested_datasets").fetchone()[0] == 2)
    db.close()


# =============================================== 3. CAP SEMANTICS
print("\n=== 3. Cap semantics (record_result) ===")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    db = gh.HarvesterStateDB(str(Path(tmp) / "cap.db"))
    A = ("org/a", "python", "downloads")
    # (a) 2 zero-yield on same sha
    db.record_result(*A, "sha1", "2026-01-01", "HARVESTED_EMPTY")
    r1 = db.conn.execute("SELECT status, records_saved, attempts FROM harvested_datasets WHERE dataset_id='org/a'").fetchone()
    e1 = db.needs_harvest("org/a", "python", "sha1", "2026-01-01")
    db.record_result(*A, "sha1", "2026-01-01", "SCHEMA_INVALID")
    r2 = db.conn.execute("SELECT status, records_saved, attempts FROM harvested_datasets WHERE dataset_id='org/a'").fetchone()
    e2 = db.needs_harvest("org/a", "python", "sha1", "2026-01-01")
    check("3a(i). 2 zero-yield recordings (mixed statuses) -> attempts 1,2, both re-eligible",
          r1 == ("HARVESTED_EMPTY", 0, 1) and e1 is True and r2 == ("SCHEMA_INVALID", 0, 2) and e2 is True,
          f"r1={r1} e1={e1} r2={r2} e2={e2}")
    db.record_result(*A, "sha1", "2026-01-01", "HARVESTED_EMPTY")  # 3rd consecutive
    r3 = db.conn.execute("SELECT status, records_saved, attempts FROM harvested_datasets WHERE dataset_id='org/a'").fetchone()
    e3 = db.needs_harvest("org/a", "python", "sha1", "2026-01-01")
    check("3a(ii). 3rd consecutive -> YIELD_EXHAUSTED (attempts 3), needs_harvest False",
          r3 == ("YIELD_EXHAUSTED", 0, 3) and e3 is False, f"r3={r3} e3={e3}")

    # (c1) streak reset on sha change
    db.record_result(*A, "sha2", "2026-02-01", "HARVESTED_EMPTY")
    rc = db.conn.execute("SELECT status, attempts, sha FROM harvested_datasets WHERE dataset_id='org/a'").fetchone()
    check("3c1. sha+last_modified change after exhaustion -> attempts reset to 1, re-eligible",
          rc == ("HARVESTED_EMPTY", 1, "sha2") and db.needs_harvest("org/a", "python", "sha2", "2026-02-01") is True,
          f"got={rc}")

    # (c2) reset on intervening successful HARVESTED
    db.record_result(*A, "sha2", "2026-02-01", "HARVESTED", records_saved=1)
    rc2 = db.conn.execute("SELECT status, attempts FROM harvested_datasets WHERE dataset_id='org/a'").fetchone()
    check("3c2. intervening successful HARVESTED resets attempts to 0", rc2 == ("HARVESTED", 0), f"got={rc2}")
    # streak restarts at 1 after a zero-yield following success
    db.record_result(*A, "sha2", "2026-02-01", "HARVESTED_EMPTY")
    rc3 = db.conn.execute("SELECT status, attempts FROM harvested_datasets WHERE dataset_id='org/a'").fetchone()
    check("3c3. zero-yield after success restarts streak at 1", rc3 == ("HARVESTED_EMPTY", 1), f"got={rc3}")

    # (d) last_modified-only change resets too (documented superset of task text)
    db2 = gh.HarvesterStateDB(str(Path(tmp) / "cap2.db"))
    for _ in range(3):
        db2.record_result("org/b", "python", "downloads", "shaX", "2026-01-01", "HARVESTED_EMPTY")
    pre = db2.conn.execute("SELECT status, attempts FROM harvested_datasets").fetchone()
    lm_changed = db2.needs_harvest("org/b", "python", "shaX", "2026-03-03")
    db2.record_result("org/b", "python", "downloads", "shaX", "2026-03-03", "HARVESTED_EMPTY")
    post = db2.conn.execute("SELECT status, attempts FROM harvested_datasets").fetchone()
    check("3d. last_modified-only change re-eligibilises and resets the streak",
          pre == ("YIELD_EXHAUSTED", 3) and lm_changed is True and post == ("HARVESTED_EMPTY", 1),
          f"pre={pre} lm_changed={lm_changed} post={post}")
    db.close()
    db2.close()


# =============================================== 4. harvest_category end-to-end paths
print("\n=== 4. harvest_category paths (P6 / non-string / oversize) ===")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    real_ask = gh.ask_gemma_schema_map
    try:
        # (e) non-string target_col
        gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                                "target_col": 123, "test_col": None,
                                                "is_raw_code_file": False}
        db = gh.HarvesterStateDB(str(Path(tmp) / "e.db"))
        run_harvest.db = db
        try:
            run_harvest(gh, tmp, "e", [{"content": "def f():\n    pass\n"}])
            crashed = None
        except Exception as exc:  # noqa: BLE001
            crashed = exc
        row = row_of(db)
        check("4e. non-string target_col (123) -> SCHEMA_INVALID, no crash, re-eligible",
              crashed is None and row == ("SCHEMA_INVALID", 0, 1)
              and db.needs_harvest("org/ds", "e", "shaA", "2026-01-01") is True,
              f"crashed={crashed!r} row={row}")
        sj = db.conn.execute("SELECT schema_json FROM harvested_datasets").fetchone()[0]
        check("4e2. SCHEMA_INVALID detail stashed in schema_json (bounded), status <= 64 chars",
              isinstance(sj, str) and "reason" in json.loads(sj) and len("SCHEMA_INVALID") <= 64,
              f"schema_json={sj[:120]}...")
        db.close()

        # (f) accepted map, valid target_col, all rows oversize -> HARVESTED_EMPTY, re-eligible
        gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                                "target_col": "content", "test_col": None,
                                                "is_raw_code_file": False}
        db = gh.HarvesterStateDB(str(Path(tmp) / "f.db"))
        run_harvest.db = db
        res = run_harvest(gh, tmp, "f", [{"content": "x" * 2000}])
        row = row_of(db)
        tr = (Path(tmp) / "out-f" / "f" / "train.jsonl").read_text(encoding="utf-8")
        check("4f. all rows oversize -> HARVESTED_EMPTY, records_saved 0, re-eligible, datasets_harvested 0",
              row == ("HARVESTED_EMPTY", 0, 1) and not tr.strip() and res["datasets_harvested"] == 0,
              f"row={row} harvested={res['datasets_harvested']}")
        # 2 more runs -> YIELD_EXHAUSTED, then 4th run is skipped
        run_harvest(gh, tmp, "f", [{"content": "x" * 2000}])
        r2 = row_of(db)
        run_harvest(gh, tmp, "f", [{"content": "x" * 2000}])
        r3 = row_of(db)
        res4 = run_harvest(gh, tmp, "f", [{"content": "x" * 2000}])
        r4 = row_of(db)
        check("4f2. harvest path reaches YIELD_EXHAUSTED after 3 zero-yield runs and is then skipped",
              r2 == ("HARVESTED_EMPTY", 0, 2) and r3 == ("YIELD_EXHAUSTED", 0, 3)
              and r4 == ("YIELD_EXHAUSTED", 0, 3) and res4["datasets_skipped"] == 1,
              f"r2={r2} r3={r3} r4={r4} skipped={res4['datasets_skipped']}")
        db.close()

        # (g) ordering: validation happens BEFORE row consumption
        gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                                "target_col": "code", "test_col": None,
                                                "is_raw_code_file": False}
        db = gh.HarvesterStateDB(str(Path(tmp) / "g.db"))
        run_harvest.db = db
        consumed = {"n": 0}

        def counting_loader(ds_id, split="train", streaming=True):
            for i in range(10):
                consumed["n"] += 1
                yield {"content": f"def f{i}():\n    return {i}\n"}

        run_harvest(gh, tmp, "g", None, loader=counting_loader)
        check("4g. hallucinated target_col: re-validation fires BEFORE the row loop (only 3 preview rows consumed)",
              consumed["n"] == 3 and row_of(db) == ("SCHEMA_INVALID", 0, 1),
              f"rows_consumed={consumed['n']} row={row_of(db)}")
        db.close()

        # (h) happy path: records saved -> HARVESTED, attempts 0, counter incremented
        gh.ask_gemma_schema_map = lambda **kw: {"accept": True, "header_col": None,
                                                "target_col": "content", "test_col": None,
                                                "is_raw_code_file": False}
        db = gh.HarvesterStateDB(str(Path(tmp) / "h.db"))
        run_harvest.db = db
        res = run_harvest(gh, tmp, "h", [{"content": "short text"}])
        check("4h. non-zero yield -> HARVESTED, attempts 0, datasets_harvested 1, terminal at same version",
              row_of(db) == ("HARVESTED", 1, 0) and res["datasets_harvested"] == 1
              and db.needs_harvest("org/ds", "h", "shaA", "2026-01-01") is False,
              f"row={row_of(db)} harvested={res['datasets_harvested']}")
        db.close()

        # (i) rejected path unchanged: REJECTED_BY_GEMMA, attempts 0, terminal
        gh.ask_gemma_schema_map = lambda **kw: {"accept": False, "reason": "no"}
        db = gh.HarvesterStateDB(str(Path(tmp) / "i.db"))
        run_harvest.db = db
        run_harvest(gh, tmp, "i", [{"content": "x"}])
        check("4i. REJECTED_BY_GEMMA untouched: attempts 0, terminal at same version",
              row_of(db) == ("REJECTED_BY_GEMMA", 0, 0)
              and db.needs_harvest("org/ds", "i", "shaA", "2026-01-01") is False,
              f"row={row_of(db)}")
        db.close()
    finally:
        gh.ask_gemma_schema_map = real_ask


print("\n=== SUMMARY ===")
print(f"FAILURES: {len(FAILS)}")
for f in FAILS:
    print(" -", f)
sys.exit(1 if FAILS else 0)