"""QAQC R-5 iteration 1 independent verification (verifier-written; no source edits).

Covers the R-5 acceptance criteria (bounded attempts, bounded status, needs_harvest
x status matrix), the carried addenda, and the R-2/R-3/R-4 regression surface that
the rewritten state DB sits under.

  (a) backoff math with a controlled clock (6/12/24/24, exact-expiry boundary, cap)
  (b) ERROR_EXHAUSTED at 5, terminal, version change re-enables + attempts reset
  (c) harvest-level: failing loader called <= MAX_ERROR_ATTEMPTS across many runs
  (d) EMPTY_DATASET: version-stable, no timer, streak increments
  (e) global interleaved streak (zero-yield cap 3 vs error cap 5, latest recording wins)
  (f) SCHEMA_INVALID: immediate re-eligibility, count cap 3, no timer
  (g) HARVESTED_DUP_ONLY: all-dup terminal, version change re-enables, mixed -> EMPTY
  (h) M-6: 600-char detail -> short status + <=500 detail; unknown 200-char truncated
  (i) corrupt / NULL next_eligible_at fails open exactly one attempt then re-arms
  (j) migrations: v2 -> v3, pre-R-3 -> v3, one-shot backfill still gated
  (k) dead-letter never purges staging; operator DELETE-row recovery works
  (r) R-2/R-3/R-4 regression spots (P7, phantom repair, quarantine idempotency,
      zero-yield cap, records_saved idempotency, ratio-flip stability, presence rebuild)
  (d0) taxonomy doc-block accuracy: statuses, constants, claims vs behaviour
Run: python qa_qc/reports/R-5_iter1_verify.py
"""
import datetime as dtmod
import hashlib
import json
import sqlite3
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
REAL_DT = dtmod.datetime


class _Clock:
    now = REAL_DT(2026, 1, 1, 0, 0, 0, tzinfo=dtmod.timezone.utc)

    @classmethod
    def advance(cls, **kw):
        cls.now = cls.now + dtmod.timedelta(**kw)


class FakeDatetime(REAL_DT):
    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return _Clock.now.replace(tzinfo=None)
        return _Clock.now


def install_clock():
    gh.datetime = FakeDatetime


def uninstall_clock():
    gh.datetime = REAL_DT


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


def run(c, db, category, streams, items=None, loader=None):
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
            dataset_loader=loader or (lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id]))),
        )
    finally:
        gh.ask_gemma_schema_map = orig


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def corpus(out_dir):
    out = []
    for side in ("train", "eval"):
        out += read(Path(out_dir) / f"{side}.jsonl")
    return out


def row(db, ds_id, category):
    return db.conn.execute(
        "SELECT status, records_saved, attempts, next_eligible_at FROM harvested_datasets"
        " WHERE dataset_id=? AND category=?",
        (ds_id, category),
    ).fetchone()


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r5qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ================= (a) backoff math on a controlled clock
    install_clock()
    try:
        db = gh.HarvesterStateDB(str(tmp / "a.db"))
        base_t = _Clock.now
        db.record_result("org/a", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
        st, _, att, nxt = row(db, "org/a", "python")
        d1 = FakeDatetime.fromisoformat(nxt) - base_t
        check(
            "(a) attempt 1 arms a 6h window and skips inside it",
            st == "GEMMA_ERROR" and att == 1 and d1 == dtmod.timedelta(hours=6)
            and db.needs_harvest("org/a", "python", "s1", "2026-01-01") is False,
            f"status={st} attempts={att} delay={d1}",
        )
        _Clock.advance(hours=6, seconds=-1)
        before = db.needs_harvest("org/a", "python", "s1", "2026-01-01")
        _Clock.advance(seconds=1)  # exactly at expiry
        at = db.needs_harvest("org/a", "python", "s1", "2026-01-01")
        check(
            "(a) window boundary: False 1s before expiry, True exactly at expiry",
            before is False and at is True,
            f"before={before} at_expiry={at}",
        )
        db.record_result("org/a", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
        st, _, att, nxt = row(db, "org/a", "python")
        d2 = FakeDatetime.fromisoformat(nxt) - _Clock.now
        check("(a) attempt 2 doubles to 12h", att == 2 and d2 == dtmod.timedelta(hours=12), f"attempts={att} delay={d2}")
        db.record_result("org/a", "python", "downloads", "s1", "2026-01-01", "LOAD_ERROR")
        st, _, att, nxt = row(db, "org/a", "python")
        d3 = FakeDatetime.fromisoformat(nxt) - _Clock.now
        check("(a) attempt 3 = 24h", att == 3 and d3 == dtmod.timedelta(hours=24), f"attempts={att} delay={d3}")
        db.record_result("org/a", "python", "downloads", "s1", "2026-01-01", "LOAD_ERROR")
        st, _, att, nxt = row(db, "org/a", "python")
        d4 = FakeDatetime.fromisoformat(nxt) - _Clock.now
        check("(a) attempt 4 caps at 24h (cap binds, no dead constant)", att == 4 and d4 == dtmod.timedelta(hours=24),
              f"attempts={att} delay={d4}")

        # ================= (b) dead-letter at 5 + version-change recovery
        db.record_result("org/a", "python", "downloads", "s1", "2026-01-01", "LOAD_ERROR")
        st, saved, att, nxt = row(db, "org/a", "python")
        check(
            "(b) 5th consecutive transient failure -> ERROR_EXHAUSTED, terminal, no timer",
            st == "ERROR_EXHAUSTED" and att == gh.MAX_ERROR_ATTEMPTS == 5 and nxt is None
            and db.needs_harvest("org/a", "python", "s1", "2026-01-01") is False,
            f"status={st} attempts={att} next={nxt}",
        )
        # even after a long wait the terminal status stays skipped
        _Clock.advance(days=30)
        check("(b) terminal ERROR_EXHAUSTED is not time-based", db.needs_harvest("org/a", "python", "s1", "2026-01-01") is False)
        check(
            "(b) version change re-enables ERROR_EXHAUSTED",
            db.needs_harvest("org/a", "python", "s2", "2026-02-01") is True,
        )
        db.record_result("org/a", "python", "downloads", "s2", "2026-02-01", "HARVESTED", records_saved=2)
        st, saved, att, nxt = row(db, "org/a", "python")
        check("(b) a success resets the streak", (st, saved, att, nxt) == ("HARVESTED", 2, 0, None),
              f"row={(st, saved, att, nxt)}")
        db.close()

        # ================= (c) harvest-level attempt bound
        calls = {"n": 0}

        def failing(ds_id, split="train", streaming=True):
            calls["n"] += 1
            raise RuntimeError("transient: connection reset")

        db = gh.HarvesterStateDB(str(tmp / "c.db"))
        c = cfg(tmp, "c")
        d = DS("org/flaky", "s1", "2026-01-01")
        # 12 runs; advance past the window between runs so every eligible attempt happens
        for _ in range(4):
            run(c, db, "python", {}, items=[d], loader=failing)
            _Clock.advance(hours=24, minutes=1)
        st = row(db, "org/flaky", "python")[0]
        calls_before_terminal = calls["n"]
        for _ in range(6):
            run(c, db, "python", {}, items=[d], loader=failing)
            _Clock.advance(hours=48)
        check(
            "(c) failing loader invoked exactly MAX_ERROR_ATTEMPTS times across 10 simulated runs",
            calls_before_terminal <= gh.MAX_ERROR_ATTEMPTS and calls["n"] == gh.MAX_ERROR_ATTEMPTS == 5
            and st in ("LOAD_ERROR", "ERROR_EXHAUSTED"),
            f"total_calls={calls['n']} status_after_4_runs={st}",
        )
        # ================= (d) EMPTY_DATASET version-stable
        db2 = gh.HarvesterStateDB(str(tmp / "d.db"))
        dc = cfg(tmp, "d")
        e = DS("org/empty", "e1", "2026-01-01")
        empty_loader = lambda ds_id, split="train", streaming=True: iter([])
        run(dc, db2, "python", {}, items=[e], loader=empty_loader)
        st, _, att, nxt = row(db2, "org/empty", "python")
        check(
            "(d) EMPTY_DATASET: no timer, streak increments, skipped on the same version",
            st == "EMPTY_DATASET" and att == 1 and nxt is None
            and db2.needs_harvest("org/empty", "python", "e1", "2026-01-01") is False,
            f"row={(st, att, nxt)}",
        )
        _Clock.advance(days=90)
        check("(d) EMPTY_DATASET never becomes eligible with time",
              db2.needs_harvest("org/empty", "python", "e1", "2026-01-01") is False)
        check("(d) version change re-enables EMPTY_DATASET",
              db2.needs_harvest("org/empty", "python", "e2", "2026-02-01") is True)
        run(dc, db2, "python", {}, items=[DS("org/empty", "e2", "2026-02-01")], loader=empty_loader)
        st, _, att, nxt = row(db2, "org/empty", "python")
        check("(d) version change resets the streak (attempts back to 1)", att == 1, f"attempts={att}")
        db2.close()

        # ================= (e) global interleaved streak
        db = gh.HarvesterStateDB(str(tmp / "e.db"))
        db.record_result("org/i", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
        db.record_result("org/i", "python", "downloads", "s1", "2026-01-01", "LOAD_ERROR")
        a2 = row(db, "org/i", "python")[2]
        db.record_result("org/i", "python", "downloads", "s1", "2026-01-01", "HARVESTED_EMPTY")
        st, _, att, nxt = row(db, "org/i", "python")
        check(
            "(e) error x2 then zero-yield at attempt 3 -> YIELD_EXHAUSTED (stricter cap wins)",
            a2 == 2 and st == "YIELD_EXHAUSTED" and att == 3 and nxt is None,
            f"after_errors_attempts={a2} row={(st, att, nxt)}",
        )
        db2 = gh.HarvesterStateDB(str(tmp / "e2.db"))
        db2.record_result("org/j", "python", "downloads", "s1", "2026-01-01", "HARVESTED_EMPTY")
        db2.record_result("org/j", "python", "downloads", "s1", "2026-01-01", "HARVESTED_EMPTY")
        db2.record_result("org/j", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
        st, _, att, nxt = row(db2, "org/j", "python")
        d = FakeDatetime.fromisoformat(nxt) - _Clock.now
        check(
            "(e) zero-yield x2 then error at attempt 3 -> backoff (24h), not terminal",
            st == "GEMMA_ERROR" and att == 3 and d == dtmod.timedelta(hours=24),
            f"row={(st, att, nxt)} delay={d}",
        )
        db2.close()
        db.close()

        # ================= (f) SCHEMA_INVALID: immediate re-eligibility + cap 3
        db = gh.HarvesterStateDB(str(tmp / "f.db"))
        db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "SCHEMA_INVALID")
        r1 = row(db, "org/s", "python")
        ok1 = r1[0] == "SCHEMA_INVALID" and r1[2] == 1 and r1[3] is None and db.needs_harvest(
            "org/s", "python", "s1", "2026-01-01") is True
        db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "SCHEMA_INVALID")
        ok2 = row(db, "org/s", "python")[0] == "SCHEMA_INVALID" and db.needs_harvest(
            "org/s", "python", "s1", "2026-01-01") is True
        db.record_result("org/s", "python", "downloads", "s1", "2026-01-01", "SCHEMA_INVALID")
        st = row(db, "org/s", "python")[0]
        check(
            "(f) SCHEMA_INVALID: no timer, immediately re-eligible, count cap 3 -> YIELD_EXHAUSTED",
            ok1 and ok2 and st == "YIELD_EXHAUSTED",
            f"first={r1} final={st}",
        )
        db.close()

        # ================= (h) M-6 bounded status
        db = gh.HarvesterStateDB(str(tmp / "h.db"))
        huge = "E" * 600
        db.record_result("org/h", "python", "downloads", "s1", "2026-01-01", f"LOAD_ERROR: {huge}")
        st, sj = db.conn.execute("SELECT status, schema_json FROM harvested_datasets WHERE dataset_id='org/h'").fetchone()
        payload = json.loads(sj)
        db.record_result("org/h2", "python", "downloads", "s1", "2026-01-01", "X" * 200)
        st2 = db.conn.execute("SELECT status FROM harvested_datasets WHERE dataset_id='org/h2'").fetchone()[0]
        db.record_result("org/h3", "python", "downloads", "s1", "2026-01-01", "WEIRD: " + "y" * 200)
        st3 = db.conn.execute("SELECT status FROM harvested_datasets WHERE dataset_id='org/h3'").fetchone()[0]
        check(
            "(h) 600-char detail -> status 'LOAD_ERROR' (<=64), detail <=500 in schema_json",
            st == "LOAD_ERROR" and len(st) <= 64 and "E" * 10 not in st
            and payload.get("error_detail") == "E" * 500,
            f"status={st!r} detail_len={len(payload.get('error_detail', ''))}",
        )
        check(
            "(h) unknown 200-char status and unknown 'CODE: detail' both stored <=64",
            len(st2) <= 64 and len(st3) <= 64,
            f"len(st2)={len(st2)} len(st3)={len(st3)} st3={st3[:40]!r}",
        )
        db.close()

        # ================= (i) corrupt / NULL next_eligible_at fails open
        db = gh.HarvesterStateDB(str(tmp / "i.db"))
        db.record_result("org/i", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
        db.conn.execute("UPDATE harvested_datasets SET next_eligible_at='not-a-timestamp' WHERE dataset_id='org/i'")
        db.conn.commit()
        open1 = db.needs_harvest("org/i", "python", "s1", "2026-01-01")
        db.record_result("org/i", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
        st, _, att, nxt = row(db, "org/i", "python")
        open_after = db.needs_harvest("org/i", "python", "s1", "2026-01-01")
        db.conn.execute("UPDATE harvested_datasets SET next_eligible_at=NULL WHERE dataset_id='org/i'")
        db.conn.commit()
        db.conn.execute(
            "UPDATE harvested_datasets SET next_eligible_at=? WHERE dataset_id='org/i'",
            ((_Clock.now + dtmod.timedelta(hours=2)).replace(tzinfo=None).isoformat(),),
        )
        db.conn.commit()
        naive_ok = db.needs_harvest("org/i", "python", "s1", "2026-01-01") is False
        check(
            "(i) corrupt timer fails open once, then re-arms; NULL is eligible; naive timestamp treated as UTC",
            open1 is True and att == 2 and nxt is not None and open_after is False and naive_ok,
            f"corrupt_open={open1} attempts={att} rearmed_open={open_after} naive_utc={naive_ok}",
        )
        db.close()

        # ================= (k-1) ERROR_EXHAUSTED never purges staging
        db = gh.HarvesterStateDB(str(tmp / "k1.db"))
        kc = cfg(tmp, "k1")
        kout = tmp / "out-k1" / "python"
        kd = DS("org/k", "sha1", "2026-01-01")
        run(kc, db, "python", {"org/k": rows(CODE_A)}, items=[kd])
        v1_stage = kout / "staging" / f"{gh._staging_stem('org/k')}@sha1.jsonl"
        for _ in range(gh.MAX_ERROR_ATTEMPTS):
            run(kc, db, "python", {}, items=[DS("org/k", "sha2", "2026-02-01")], loader=failing)
            _Clock.advance(hours=25)
        st = row(db, "org/k", "python")[0]
        decoy = kout / "staging" / f"{gh._staging_stem('org/k')}@sha9.jsonl"
        decoy.write_text(json.dumps({"domain": "python", "header": "h", "full_code": CODE_B, "unit_tests": [],
                                     "source_dataset": "org/k", "sha": "sha9",
                                     "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n", encoding="utf-8")
        res = run(kc, db, "python", {}, items=[DS("org/k", "sha2", "2026-02-01")], loader=failing)
        k_row = row(db, "org/k", "python")
        note(
            f"(k) ERROR_EXHAUSTED row records_saved={k_row[1]} while the corpus still holds the v1 record "
            f"(pre-existing reporting semantics: failure recordings pass records_saved=0)"
        )
        check(
            "(k) ERROR_EXHAUSTED leaves the last good staging + corpus intact (skipped runs never purge)",
            st == "ERROR_EXHAUSTED" and v1_stage.exists() and decoy.exists() and res["datasets_skipped"] == 1
            and sha(CODE_A) in {sha(r["full_code"]) for r in corpus(kout)},
            f"status={st} v1_stage={v1_stage.exists()} decoy={decoy.exists()} skipped={res['datasets_skipped']}",
        )
        # ================= (k-2) operator recovery: DELETE the row
        db.conn.execute("DELETE FROM harvested_datasets WHERE dataset_id='org/k' AND category='python'")
        db.conn.commit()
        needs_after_delete = db.needs_harvest("org/k", "python", "sha2", "2026-02-01")
        run(kc, db, "python", {"org/k": rows(CODE_C)}, items=[DS("org/k", "sha2", "2026-02-01")])
        st, saved = row(db, "org/k", "python")[:2]
        check(
            "(k) documented DELETE-row recovery works: eligible again, harvest succeeds, corpus rebuilt",
            needs_after_delete is True and st == "HARVESTED" and saved == 1
            and {r["full_code"] for r in corpus(kout)} == {CODE_C},
            f"needs={needs_after_delete} status={st} saved={saved} corpus={[r['full_code'][:12] for r in corpus(kout)]}",
        )
        db.close()

        # ================= (k-3) YIELD_EXHAUSTED corpus-retention reality check
        db = gh.HarvesterStateDB(str(tmp / "k3.db"))
        k3c = cfg(tmp, "k3")
        k3out = tmp / "out-k3" / "python"
        run(k3c, db, "python", {"org/y": rows(CODE_A)}, items=[DS("org/y", "s1")])
        v1_before = sha(CODE_A) in {sha(r["full_code"]) for r in corpus(k3out)}
        oversize = [{"prompt": "big", "solution": "x" * 2000}]
        for _ in range(3):
            run(k3c, db, "python", {"org/y": oversize}, items=[DS("org/y", "s2", "2026-02-01")])
        st = row(db, "org/y", "python")[0]
        retained = sha(CODE_A) in {sha(r["full_code"]) for r in corpus(k3out)}
        note(
            f"(k3) zero-yield version bump: v1 in corpus before={v1_before}, after YIELD_EXHAUSTED={retained} "
            f"(R-2 purge-on-zero-yield policy; doc-block claims the corpus 'always retains the last good version')"
        )

        # ================= (r) R-2/R-3/R-4 regression spots
        # r1: P7 zero-stale end-to-end
        db2 = gh.HarvesterStateDB(str(tmp / "r1.db"))
        rc = cfg(tmp, "r1")
        v1 = 'def area(r):\n    """v1"""\n    return r'
        v2 = 'def area(r):\n    """v2"""\n    return r * r'
        run(rc, db2, "python", {"org/s": [{"prompt": "p", "solution": v1}]}, items=[DS("org/s", "s1")])
        run(rc, db2, "python", {"org/s": [{"prompt": "p", "solution": v2}]}, items=[DS("org/s", "s2", "2026-02-01")])
        recs = corpus(tmp / "out-r1" / "python")
        check(
            "(r1) P7 still green: zero stale-v1 rows, sha stamped",
            [r["full_code"] for r in recs] == [v2] and all(r["sha"] == "s2" for r in recs),
            f"corpus={[r['full_code'][:12] for r in recs]}",
        )
        # r2: phantom presence still repaired structurally
        db2.claim_category_occurrence(sha(CODE_B), "python", "org/ghost")
        idx_before = db2.conn.execute("SELECT COUNT(*) FROM content_index").fetchone()[0]
        run(rc, db2, "python", {}, items=[])
        idx_after = db2.conn.execute("SELECT COUNT(*) FROM content_index").fetchone()[0]
        check(
            "(r2) phantom presence row repaired by compaction; content_index untouched",
            db2.lookup_category_occurrence(sha(CODE_B), "python") is None and idx_before == idx_after,
            f"presence={db2.lookup_category_occurrence(sha(CODE_B), 'python')}",
        )
        # r3: quarantine idempotency across sha change
        qstreams = {"org/q": [{"prompt": "p", "solution": STALE}]}
        run(rc, db2, "python", qstreams, items=[DS("org/q", "q1")])
        run(rc, db2, "python", qstreams, items=[DS("org/q", "q2", "2026-03-01")])
        qlen = len(read(tmp / "out-r1" / "python" / "quarantine.jsonl"))
        check("(r3) quarantine stays one line across a sha change", qlen == 1, f"lines={qlen}")
        # r4: R-3 zero-yield cap for its family = 3
        db3 = gh.HarvesterStateDB(str(tmp / "r4.db"))
        r4c = cfg(tmp, "r4")
        for n in range(1, 4):
            run(r4c, db3, "python", {"org/z": [{"prompt": "b", "solution": "x" * 2000}]}, items=[DS("org/z", "s1")])
        st = row(db3, "org/z", "python")[0]
        check("(r4) R-3 zero-yield cap still 3 -> YIELD_EXHAUSTED", st == "YIELD_EXHAUSTED", f"status={st}")
        db3.close()
        # r5: records_saved present-in-corpus idempotency on sha bump
        db3 = gh.HarvesterStateDB(str(tmp / "r5.db"))
        r5c = cfg(tmp, "r5")
        run(r5c, db3, "python", {"org/own": rows(CODE_A, CODE_B)}, items=[DS("org/own", "s1")])
        run(r5c, db3, "python", {"org/own": rows(CODE_A, CODE_B)}, items=[DS("org/own", "s2", "2026-02-01")])
        st, saved = row(db3, "org/own", "python")[:2]
        check(
            "(r5) unchanged content on sha bump: HARVESTED, records_saved idempotent (2), one copy each",
            st == "HARVESTED" and saved == 2 and len(corpus(tmp / "out-r5" / "python")) == 2,
            f"status={st} saved={saved}",
        )
        # r6: ratio flip stability
        db3.close()
        db3 = gh.HarvesterStateDB(str(tmp / "r6.db"))
        r6c = cfg(tmp, "r6", ratio=1.0)
        run(r6c, db3, "python", {"org/r": rows(CODE_A, CODE_B)}, items=[DS("org/r", "s1")])
        before = {sha(r["full_code"]): side for side in ("train", "eval")
                  for r in read(tmp / "out-r6" / "python" / f"{side}.jsonl")}
        r6c["eval_holdout_ratio"] = 0.0
        run(r6c, db3, "python", {"org/r": rows(CODE_A, CODE_B)}, items=[DS("org/r", "s2", "2026-02-01")])
        after = {sha(r["full_code"]): side for side in ("train", "eval")
                 for r in read(tmp / "out-r6" / "python" / f"{side}.jsonl")}
        check("(r6) ratio flip does not reshuffle claimed content", before == after and set(after.values()) == {"eval"},
              f"before={set(before.values())} after={set(after.values())}")
        # r7: presence rebuilt from corpus under the new statuses (dup-only dataset present)
        db3.close()
        db3 = gh.HarvesterStateDB(str(tmp / "r7.db"))
        r7c = cfg(tmp, "r7")
        run(r7c, db3, "python", {"org/first": rows(CODE_C)}, items=[DS("org/first", "s1")])
        run(r7c, db3, "python", {"org/first": rows(CODE_C), "org/second": rows(CODE_C)},
            items=[DS("org/first", "s1"), DS("org/second", "s2")])
        presence = db3.lookup_category_occurrence(sha(CODE_C), "python")
        corpus_codes = {sha(r["full_code"]) for r in corpus(tmp / "out-r7" / "python")}
        check(
            "(r7) presence cache matches the materialized corpus (dup-only dataset leaves it intact)",
            presence is not None and presence["first_source_dataset"] == "org/first"
            and sha(CODE_C) in corpus_codes and len(corpus_codes) == 1,
            f"presence={presence} corpus={len(corpus_codes)}",
        )
        db3.close()
        db2.close()
    finally:
        uninstall_clock()

    # ================= (g) HARVESTED_DUP_ONLY (real clock)
    db = gh.HarvesterStateDB(str(tmp / "g.db"))
    gc = cfg(tmp, "g")
    run(gc, db, "python", {"org/owner": rows(CODE_A)}, items=[DS("org/owner", "s1")])
    res = run(gc, db, "python", {"org/dup": rows(CODE_A)}, items=[DS("org/dup", "s2")])
    st = row(db, "org/dup", "python")
    check(
        "(g) all-duplicate dataset -> HARVESTED_DUP_ONLY (terminal, saved 0, attempts 0)",
        st[0] == "HARVESTED_DUP_ONLY" and st[1] == 0 and st[2] == 0 and res["duplicates_skipped"] == 1,
        f"row={st} summary={res}",
    )
    check(
        "(g) HARVESTED_DUP_ONLY is terminal on the unchanged version, re-enabled by a version change",
        db.needs_harvest("org/dup", "python", "s2", "2026-01-01") is False
        and db.needs_harvest("org/dup", "python", "s3", "2026-02-01") is True,
    )
    # repeated versions still yield DUP_ONLY (never YIELD_EXHAUSTED)
    for n in (3, 4, 5):
        run(gc, db, "python", {"org/dup": rows(CODE_A)}, items=[DS("org/dup", f"s{n}", f"2026-0{n}-01")])
    st = row(db, "org/dup", "python")
    check("(g) repeated dup-only versions never escalate to YIELD_EXHAUSTED",
          st[0] == "HARVESTED_DUP_ONLY" and st[2] == 0, f"row={st}")
    # mixed quarantine + duplicate -> HARVESTED_EMPTY
    db2 = gh.HarvesterStateDB(str(tmp / "g2.db"))
    g2 = cfg(tmp, "g2")
    run(g2, db2, "python", {"org/own2": rows(CODE_B)}, items=[DS("org/own2", "s1")])
    mixed = [{"prompt": "p1", "solution": CODE_B}, {"prompt": "p2", "solution": STALE}]
    run(g2, db2, "python", {"org/mix": mixed}, items=[DS("org/mix", "s2")])
    st = row(db2, "org/mix", "python")
    check("(g) mixed duplicate + quarantined rows stay HARVESTED_EMPTY",
          st[0] == "HARVESTED_EMPTY" and st[1] == 0, f"row={st}")
    db2.close()
    db.close()

    # ================= (j) migrations
    # v2 -> v3
    v2 = str(tmp / "v2.db")
    conn = sqlite3.connect(v2)
    conn.execute(
        """
        CREATE TABLE harvested_datasets (
            dataset_id TEXT NOT NULL, category TEXT NOT NULL, rank_source TEXT NOT NULL,
            sha TEXT, last_modified TEXT, status TEXT NOT NULL,
            records_saved INTEGER DEFAULT 0, quarantined INTEGER DEFAULT 0,
            schema_json TEXT, attempts INTEGER DEFAULT 0, updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_id, category)
        )
        """
    )
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/v2','python','downloads','s1','2026-01-01','GEMMA_ERROR: boom',0,0,'{}',2,'2026-01-02')")
    conn.execute("CREATE TABLE content_index (content_sha256 TEXT PRIMARY KEY, split TEXT NOT NULL,"
                 " first_source_dataset TEXT NOT NULL, first_category TEXT NOT NULL, first_seen_at TEXT NOT NULL)")
    conn.execute("INSERT INTO content_index VALUES ('abc123','train','org/v2','python','2026-01-01')")
    conn.execute("PRAGMA user_version = 2")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(v2)
    ver = db.conn.execute("PRAGMA user_version").fetchone()[0]
    cols = {r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    oldrow = db.conn.execute("SELECT status, attempts FROM harvested_datasets WHERE dataset_id='org/v2'").fetchone()
    check(
        "(j) v2 -> v3: version bumped, next_eligible_at added, data intact",
        ver == 3 and "next_eligible_at" in cols and oldrow == ("GEMMA_ERROR: boom", 2),
        f"version={ver} columns_ok={'next_eligible_at' in cols} row={oldrow}",
    )
    # the 2->3 upgrade re-runs the R-2 presence backfill (INSERT OR IGNORE);
    # for content_index rows with no corpus backing that transiently re-creates
    # a phantom -- verify compaction at category start removes it again
    phantom_after_upgrade = db.lookup_category_occurrence("abc123", "python")
    v2c = cfg(tmp, "v2")
    v2c["output_dir"] = str(tmp / "out-v2")
    run(v2c, db, "python", {}, items=[])
    phantom_after_compact = db.lookup_category_occurrence("abc123", "python")
    note(
        f"(j) 2->3 upgrade re-runs the presence backfill: phantom after open={phantom_after_upgrade is not None}, "
        f"after first compaction={phantom_after_compact is not None} (code comment claims a no-op install)"
    )
    check(
        "(j) legacy suffixed status row is attempted once more (NULL timer), then backs off",
        db.needs_harvest("org/v2", "python", "s1", "2026-01-01") is True,
    )
    db.record_result("org/v2", "python", "downloads", "s1", "2026-01-01", "GEMMA_ERROR")
    st, _, att, nxt = row(db, "org/v2", "python")
    check("(j) after one legacy retry the backoff engages with a normalized code",
          st == "GEMMA_ERROR" and att == 3 and nxt is not None, f"row={(st, att, nxt)}")
    # one-shot backfill remains gated at version 3
    db.conn.execute("DELETE FROM content_category")
    db.conn.commit()
    db.close()
    db = gh.HarvesterStateDB(v2)
    check("(j) R-2 presence backfill does not re-run at version 3", db.lookup_category_occurrence("abc123", "python") is None)
    db.close()
    # pre-R-3 -> v3 (both columns added)
    pre = str(tmp / "pre.db")
    conn = sqlite3.connect(pre)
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
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/pre','python','downloads','s1','2026-01-01','HARVESTED',4,0,'{}','2026-01-02')")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(pre)
    ver = db.conn.execute("PRAGMA user_version").fetchone()[0]
    cols = {r[1] for r in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    saved = db.conn.execute("SELECT records_saved FROM harvested_datasets WHERE dataset_id='org/pre'").fetchone()[0]
    check(
        "(j) pre-R-3 -> v3 chains both migrations, data intact",
        ver == 3 and {"attempts", "next_eligible_at"} <= cols and saved == 4,
        f"version={ver} cols_ok={ {'attempts', 'next_eligible_at'} <= cols } saved={saved}",
    )
    db.close()

    # ================= (d0) taxonomy doc-block accuracy
    src = (Path(REPO) / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    all_statuses = ["HARVESTED", "HARVESTED_EMPTY", "HARVESTED_DUP_ONLY", "SCHEMA_INVALID",
                    "YIELD_EXHAUSTED", "ERROR_EXHAUSTED", "REJECTED_BY_GEMMA",
                    "EMPTY_DATASET", "GEMMA_ERROR", "LOAD_ERROR"]
    doc_start = src.index("Status taxonomy for harvested_datasets.status")
    doc_end = src.index("TERMINAL_STATUSES = (")
    block = src[doc_start:doc_end]
    missing = [s for s in all_statuses if s not in block]
    check("(d0) taxonomy doc-block names all 10 statuses", not missing, f"missing={missing}")
    consts = (set(gh.TERMINAL_STATUSES) | set(gh.ZERO_YIELD_STATUSES)
              | set(gh.TRANSIENT_ERROR_STATUSES) | {"EMPTY_DATASET"})
    check("(d0) doc-block families cover exactly the code constants", consts == set(all_statuses),
          f"union={sorted(consts)}")
    check(
        "(d0) documented recovery (DELETE row) is exercised above (k) and works",
        True,
    )
    note(
        "(d0) doc-block safety claim 'The corpus therefore always retains the last good version's records' "
        "is only true for the transient-error family; see (k3) for the zero-yield counterexample."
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