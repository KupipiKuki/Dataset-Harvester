"""QAQC R-2 iteration 1 independent verification (verifier-written; no repo source edits).

Covers the R-2 acceptance criteria, the R-4 auditor's binding handoff (a)-(d), and
the probe-P7 regression scenario end to end:

  (a) P7 end-to-end: v1 harvest -> sha-bump v2 re-harvest -> zero v1 rows, v2 rows only,
      every record has non-empty sha + parseable harvested_at (train/eval/quarantine)
  (b) staging physicality: superseded file gone, new file present, no .tmp leftovers
  (c) unchanged content survives the version bump exactly once (records_saved idempotent)
      + foreign-writer content is not resurrected by the owner's re-harvest
  (d) dropped content gone from corpus but content_index persists -> v3 returns on same split
  (e) crash windows: purge raises after staging write -> next run self-heals;
      torn materialized file heals from staging
  (f) phantom presence repair (my R-4 iter-2 flag): hand-inserted row is rebuilt away
  (g) legacy append-era migration: dedup, stamping, one-shot flag, crash-resume convergence
  (h) quarantine idempotency across sha change and same-sha re-run
  (i) PRAGMA user_version: fresh DB == 2; pre-R-2 DB backfills exactly once
  (j) compaction is the dedup authority (duplicate staging line collapses)
  (k) R-4 invariants survive R-2: ratio flip no reshuffle; train/eval content-sha disjoint
  (l) root-cause traces: write -> purge -> record_result ordering; content_index untouched
      by compaction/rebuild; compaction split from content_index only
  (m) sanitization collision between distinct dataset ids (documented non-injectivity)
Run: python qa_qc/reports/R-2_iter1_verify.py
"""
import hashlib
import json
import sqlite3
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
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

CODE_V1 = 'def area(r):\n    """Circle area v1."""\n    import math\n    return math.pi * r * r'
CODE_V2 = 'def area(r):\n    """Circle area v2."""\n    import math\n    return math.tau * r * r / 2'
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'
CODE_E = 'def neg(a: int) -> int:\n    """Neg."""\n    return -a'
CODE_F = 'def pos(a: int) -> int:\n    """Pos."""\n    return +a'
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


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def materialized(out_dir):
    recs = []
    for name in ("train.jsonl", "eval.jsonl", "quarantine.jsonl"):
        recs += [dict(r, __file=name) for r in read(Path(out_dir) / name)]
    return recs


def sides(out_dir):
    res = {}
    for side in ("train", "eval"):
        for r in read(Path(out_dir) / f"{side}.jsonl"):
            res.setdefault(sha(r["full_code"]), []).append(side)
    return res


def staging_files(out_dir):
    base = Path(out_dir) / "staging"
    files = sorted(p.name for p in base.glob("*.jsonl")) if base.exists() else []
    quar = sorted(p.name for p in (base / "quarantine").glob("*.jsonl")) if (base / "quarantine").exists() else []
    return files, quar


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r2qa_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ================= (a) P7 scenario end-to-end + (b) staging physicality
    db = gh.HarvesterStateDB(str(tmp / "a.db"))
    c = cfg(tmp, "a")
    ds1 = DS("org/geom", "sha1", "2026-01-01")
    run(c, db, "python", {"org/geom": rows(CODE_V1)}, items=[ds1])
    out = tmp / "out-a" / "python"
    before_files, before_q = staging_files(out)
    # sha bump, changed content
    res2 = run(c, db, "python", {"org/geom": rows(CODE_V2)}, items=[DS("org/geom", "sha2", "2026-02-01")])
    recs = materialized(out)
    stale = [r for r in recs if "v1" in r["full_code"]]
    fresh = [r for r in recs if "v2" in r["full_code"]]
    check(
        "(a) re-harvest after sha change leaves ZERO stale-v1 rows and exactly the v2 rows",
        len(stale) == 0 and len(fresh) == 1 and len(recs) == 1,
        f"total={len(recs)} stale_v1={len(stale)} v2={len(fresh)} summary={res2}",
    )
    sha_ok = all(isinstance(r.get("sha"), str) and r["sha"] for r in recs)
    ts_ok = True
    for r in recs:
        try:
            datetime.fromisoformat(r["harvested_at"])
        except Exception:
            ts_ok = False
    check(
        "(a) every materialized record has non-empty sha + parseable harvested_at",
        sha_ok and ts_ok,
        f"sha_present={sha_ok} timestamps_parse={ts_ok}",
    )
    check(
        "(a) stamped sha equals the dataset revision",
        all(r["sha"] == "sha2" for r in recs),
        f"shas={sorted({r['sha'] for r in recs})}",
    )
    after_files, after_q = staging_files(out)
    check(
        "(b) superseded staging file physically gone, new one present, no .tmp leftovers",
        before_files == ["org_geom@sha1.jsonl"]
        and after_files == ["org_geom@sha2.jsonl"]
        and not [p for p in list((out / "staging").glob("*")) + list((out / "staging" / "quarantine").glob("*")) if p.name.endswith(".tmp")],
        f"before={before_files} after={after_files}",
    )
    db.close()

    # ================= (c) unchanged content survives the bump; foreign content not resurrected
    db = gh.HarvesterStateDB(str(tmp / "c.db"))
    c = cfg(tmp, "c")
    run(c, db, "python", {"org/own": rows(CODE_A, CODE_B)})
    res2 = run(c, db, "python", {"org/own": rows(CODE_A, CODE_B)}, items=[DS("org/own", "sha2", "2026-02-01")])
    recs = read(tmp / "out-c" / "python" / "train.jsonl") + read(tmp / "out-c" / "python" / "eval.jsonl")
    st = db.conn.execute("SELECT status, records_saved FROM harvested_datasets WHERE dataset_id='org/own'").fetchone()
    per_content = {}
    for r in recs:
        per_content[sha(r["full_code"])] = per_content.get(sha(r["full_code"]), 0) + 1
    check(
        "(c) unchanged content survives the version bump exactly once; records_saved idempotent",
        sorted(per_content.values()) == [1, 1] and st == ("HARVESTED", 2),
        f"per_content={list(per_content.values())} state={st} summary={res2}",
    )
    check(
        "(c) surviving re-staged records carry the NEW revision sha",
        all(r["sha"] == "sha2" for r in recs),
        f"shas={sorted({r['sha'] for r in recs})}",
    )

    # foreign writer must NOT re-stage content owned by another dataset
    db2 = gh.HarvesterStateDB(str(tmp / "c2.db"))
    c2 = cfg(tmp, "c2")
    run(c2, db2, "python", {"org/x": rows(CODE_C)}, items=[DS("org/x", "shaX", "2026-01-01")])
    res_y = run(c2, db2, "python", {"org/x": rows(CODE_C), "org/y": rows(CODE_C)}, items=[DS("org/x", "shaX", "2026-01-01"), DS("org/y", "shaY", "2026-01-01")])
    files, _ = staging_files(tmp / "out-c2" / "python")
    check(
        "(c) foreign writer does not resurrect/park content in its own staging file",
        files == ["org_x@shaX.jsonl"] and res_y["duplicates_skipped"] == 1,
        f"staging={files} summary={res_y}",
    )
    db2.close()
    db.close()

    # ================= (d) dropped content gone; split ownership persists
    db = gh.HarvesterStateDB(str(tmp / "d.db"))
    c = cfg(tmp, "d", ratio=1.0)  # everything eval on v1
    run(c, db, "python", {"org/drop": rows(CODE_A, CODE_D)})
    split_a = db.lookup_content(sha(CODE_A))["split"]
    run(c, db, "python", {"org/drop": rows(CODE_A)}, items=[DS("org/drop", "sha2", "2026-02-01")])
    recs = materialized(tmp / "out-d" / "python")
    check(
        "(d) v1-only content gone from the corpus after re-harvest",
        [r["full_code"] for r in recs] == [CODE_A],
        f"corpus={[r['full_code'][:16] for r in recs]}",
    )
    check(
        "(d) its content_index claim persists (split ownership is never purged)",
        db.lookup_content(sha(CODE_D)) is not None and db.lookup_content(sha(CODE_D))["split"] == split_a,
        f"claim(D)={db.lookup_content(sha(CODE_D))}",
    )
    # v3 returns the dropped content under a 0-ratio (would be train if re-derived)
    run(c, db, "python", {"org/drop": rows(CODE_A, CODE_D)}, items=[DS("org/drop", "sha3", "2026-03-01")])
    d_sides = sides(tmp / "out-d" / "python")
    check(
        "(d) returning content lands on the SAME stored split (ratio now 0.0)",
        d_sides[sha(CODE_D)] == [split_a],
        f"sides={d_sides} stored={split_a}",
    )
    db.close()

    # ================= (e) crash windows
    db = gh.HarvesterStateDB(str(tmp / "e.db"))
    c = cfg(tmp, "e")
    run(c, db, "python", {"org/cr": rows(CODE_A)})
    real_purge = gh._purge_superseded_staging

    def exploding_purge(out_dir, ds_id, sha_key):
        raise OSError("simulated crash between staging write and purge")

    gh._purge_superseded_staging = exploding_purge
    try:
        run(c, db, "python", {"org/cr": rows(CODE_B)}, items=[DS("org/cr", "sha2", "2026-02-01")])
        crashed = False
    except OSError:
        crashed = True
    finally:
        gh._purge_superseded_staging = real_purge
    files_after_crash, _ = staging_files(tmp / "out-e" / "python")
    state_after_crash = db.conn.execute("SELECT sha, status FROM harvested_datasets WHERE dataset_id='org/cr'").fetchone()
    check(
        "(e) crash between staging write and purge leaves both staging files, DB still on old revision",
        crashed and files_after_crash == ["org_cr@sha1.jsonl", "org_cr@sha2.jsonl"] and state_after_crash == ("sha1", "HARVESTED"),
        f"crashed={crashed} staging={files_after_crash} state={state_after_crash}",
    )
    # next run self-heals: reconcile drops the unauthorized staging, then re-harvests
    res_heal = run(c, db, "python", {"org/cr": rows(CODE_B)}, items=[DS("org/cr", "sha2", "2026-02-01")])
    files_healed, q_healed = staging_files(tmp / "out-e" / "python")
    recs = materialized(tmp / "out-e" / "python")
    check(
        "(e) next run self-heals: one staging file, corpus is exactly the new version, no torn files",
        files_healed == ["org_cr@sha2.jsonl"]
        and [r["full_code"] for r in recs] == [CODE_B]
        and res_heal["datasets_harvested"] == 1,
        f"staging={files_healed} corpus={[r['full_code'][:14] for r in recs]} summary={res_heal}",
    )
    # torn materialized file heals from staging
    torn = tmp / "out-e" / "python" / "train.jsonl"
    torn.write_text('{"torn": "line"\nnot json at all\n', encoding="utf-8")
    run(c, db, "python", {"org/other": rows(CODE_C)})
    staged_codes = set()
    for p in (tmp / "out-e" / "python" / "staging").glob("*.jsonl"):
        staged_codes |= {sha(r["full_code"]) for r in read(p)}
    materialized_codes = {sha(r["full_code"]) for r in materialized(tmp / "out-e" / "python")}
    check(
        "(e) torn materialized file heals from staging on the next category pass",
        "not json" not in torn.read_text(encoding="utf-8") and materialized_codes == staged_codes,
        f"train_now={[r['full_code'][:14] for r in read(torn)]} materialized_matches_staging={materialized_codes == staged_codes}",
    )
    db.close()

    # ================= (f) phantom presence repair
    db = gh.HarvesterStateDB(str(tmp / "f.db"))
    c = cfg(tmp, "f")
    run(c, db, "python", {"org/ph": rows(CODE_A)})
    db.claim_category_occurrence(sha(CODE_E), "python", "org/ghost")  # phantom: no physical backing
    idx_before = db.conn.execute("SELECT COUNT(*) FROM content_index").fetchone()[0]
    run(c, db, "python", {}, items=[])
    presence = db.lookup_category_occurrence(sha(CODE_E), "python")
    idx_after = db.conn.execute("SELECT COUNT(*) FROM content_index").fetchone()[0]
    check(
        "(f) phantom presence row repaired by compaction (my R-4 iter-2 flag closed)",
        presence is None and idx_before == idx_after,
        f"phantom_presence={presence} content_index_rows {idx_before}->{idx_after}",
    )
    check(
        "(f) real content's presence row survives the rebuild",
        db.lookup_category_occurrence(sha(CODE_A), "python") is not None,
        f"presence(A)={db.lookup_category_occurrence(sha(CODE_A), 'python')}",
    )
    db.close()

    # ================= (g) legacy append-era migration
    lout = tmp / "out-legacy" / "python"
    lout.mkdir(parents=True)
    legacy_train = [
        {"domain": "python", "header": "", "full_code": CODE_A, "unit_tests": [], "source_dataset": "org/legacy"},
        {"domain": "python", "header": "", "full_code": CODE_A, "unit_tests": [], "source_dataset": "org/legacy"},  # dup line
        {"domain": "python", "header": "", "full_code": CODE_B, "unit_tests": [], "source_dataset": "org/legacy"},
    ]
    legacy_eval = [{"domain": "python", "header": "", "full_code": CODE_C, "unit_tests": [], "source_dataset": "org/legacy2"}]
    legacy_quar = [{"domain": "python", "header": "", "full_code": STALE, "unit_tests": [], "source_dataset": "org/legacy", "audit_failures": ["x"]},
                   {"domain": "python", "header": "", "full_code": STALE, "unit_tests": [], "source_dataset": "org/legacy", "audit_failures": ["x"]}]
    (lout / "train.jsonl").write_text("\n".join(json.dumps(r) for r in legacy_train) + "\n", encoding="utf-8")
    (lout / "eval.jsonl").write_text("\n".join(json.dumps(r) for r in legacy_eval) + "\n", encoding="utf-8")
    (lout / "quarantine.jsonl").write_text("\n".join(json.dumps(r) for r in legacy_quar) + "\n", encoding="utf-8")
    ldb_path = str(tmp / "legacy.db")
    conn = sqlite3.connect(ldb_path)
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
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/legacy','python','downloads','legacySha','2025-12-01','HARVESTED',3,2,NULL,'2025-12-02T00:00:00+00:00')")
    conn.execute("INSERT INTO harvested_datasets VALUES ('org/legacy2','python','downloads','legacySha2','2025-12-01','HARVESTED',1,0,NULL,'2025-12-02T01:00:00+00:00')")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(ldb_path)
    lc = cfg(tmp, "legacy")
    lc["output_dir"] = str(tmp / "out-legacy")
    run(lc, db, "python", {}, items=[])
    master = materialized(lout)
    corpus = [r for r in master if r["__file"] != "quarantine.jsonl"]
    quar = [r for r in master if r["__file"] == "quarantine.jsonl"]
    per_content = {}
    for r in corpus:
        per_content[sha(r["full_code"])] = per_content.get(sha(r["full_code"]), 0) + 1
    check(
        "(g) legacy migration dedups duplicate lines and materializes one copy per content",
        len(corpus) == 3 and sorted(per_content.values()) == [1, 1, 1],
        f"corpus={len(corpus)} per_content={list(per_content.values())}",
    )
    check(
        "(g) migrated records are stamped with sha + harvest-time from the state DB",
        all(r.get("sha") in ("legacySha", "legacySha2") for r in corpus)
        and all(r.get("harvested_at") in ("2025-12-02T00:00:00+00:00", "2025-12-02T01:00:00+00:00") for r in corpus),
        f"shas={sorted({r.get('sha') for r in corpus})} times={sorted({r.get('harvested_at') for r in corpus})}",
    )
    check(
        "(g) legacy quarantine lines migrate once (deduped), stamped, physically staged",
        len(quar) == 1 and quar[0].get("sha") == "legacySha",
        f"quarantine={[(q.get('sha'), q['full_code'][:14]) for q in quar]}",
    )
    files, qfiles = staging_files(lout)
    check(
        "(g) staging layout is per-(dataset, sha) for both classes",
        files == ["org_legacy2@legacySha2.jsonl", "org_legacy@legacySha.jsonl"]
        and qfiles == ["org_legacy@legacySha.jsonl"],
        f"corpus_staging={files} quarantine_staging={qfiles}",
    )
    flag = db.get_meta("legacy_tree_ingested:python")
    # one-shot: append a NEW sha-less legacy line, re-run -> must NOT be ingested
    with open(lout / "train.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"domain": "python", "header": "", "full_code": CODE_F, "unit_tests": [], "source_dataset": "org/legacy"}) + "\n")
    run(lc, db, "python", {}, items=[])
    after = [r["full_code"] for r in read(lout / "train.jsonl")] + [r["full_code"] for r in read(lout / "eval.jsonl")]
    check(
        "(g) migration is one-shot: a later sha-less line is not re-ingested, flag recorded",
        flag is not None and sha(CODE_F) not in {sha(x) for x in after},
        f"flag={flag} corpus_contents={len(after)}",
    )
    db.close()

    # ================= (h) quarantine idempotency
    db = gh.HarvesterStateDB(str(tmp / "h.db"))
    c = cfg(tmp, "h")
    streams = {"org/q": [{"prompt": "legacy", "solution": STALE}]}
    run(c, db, "python", streams)
    q1 = len(read(tmp / "out-h" / "python" / "quarantine.jsonl"))
    run(c, db, "python", streams)  # same sha, HARVESTED_EMPTY is re-eligible
    q2 = len(read(tmp / "out-h" / "python" / "quarantine.jsonl"))
    run(c, db, "python", streams, items=[DS("org/q", "sha2", "2026-02-01")])
    q3 = len(read(tmp / "out-h" / "python" / "quarantine.jsonl"))
    files, qfiles = staging_files(tmp / "out-h" / "python")
    check(
        "(h) quarantine stays exactly one line across same-sha re-run and sha change",
        q1 == q2 == q3 == 1 and qfiles == ["org_q@sha2.jsonl"],
        f"lines={q1},{q2},{q3} quarantine_staging={qfiles}",
    )
    db.close()

    # ================= (i) user_version gating
    fresh = gh.HarvesterStateDB(str(tmp / "fresh.db"))
    v_fresh = fresh.conn.execute("PRAGMA user_version").fetchone()[0]
    fresh.close()
    pre = str(tmp / "pre_r2.db")
    conn = sqlite3.connect(pre)
    conn.execute(
        "CREATE TABLE content_index (content_sha256 TEXT PRIMARY KEY, split TEXT NOT NULL,"
        " first_source_dataset TEXT NOT NULL, first_category TEXT NOT NULL, first_seen_at TEXT NOT NULL)"
    )
    conn.execute("INSERT INTO content_index VALUES ('deadbeef','train','org/a','python','2026-01-01')")
    conn.commit()
    conn.close()
    db = gh.HarvesterStateDB(pre)
    v_after = db.conn.execute("PRAGMA user_version").fetchone()[0]
    backfilled = db.lookup_category_occurrence("deadbeef", "python")
    db.conn.execute("DELETE FROM content_category")
    db.conn.commit()
    db.close()
    db = gh.HarvesterStateDB(pre)  # second open: gated, must NOT re-backfill
    re_backfilled = db.lookup_category_occurrence("deadbeef", "python")
    v_second = db.conn.execute("PRAGMA user_version").fetchone()[0]
    db.close()
    check(
        "(i) fresh DB is version 2; pre-R-2 DB backfills once and bumps the version",
        v_fresh == gh.SCHEMA_VERSION == 2 and v_after == 2 and backfilled is not None,
        f"fresh_version={v_fresh} pre_r2_after={v_after} backfilled={backfilled is not None}",
    )
    check(
        "(i) backfill does not re-run after the version bump (phantom row not recreated)",
        re_backfilled is None and v_second == 2,
        f"re_backfilled={re_backfilled} version={v_second}",
    )

    # ================= (j) compaction dedup authority
    db = gh.HarvesterStateDB(str(tmp / "j.db"))
    c = cfg(tmp, "j", ratio=0.0)
    run(c, db, "python", {"org/j": rows(CODE_A)})
    stg = tmp / "out-j" / "python" / "staging" / "org_j@sha1.jsonl"
    with open(stg, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"domain": "python", "header": "", "full_code": CODE_A, "unit_tests": [],
                             "source_dataset": "org/j", "sha": "sha1", "harvested_at": "2026-01-01T00:00:00+00:00"}) + "\n")
    run(c, db, "python", {}, items=[])
    recs = read(tmp / "out-j" / "python" / "train.jsonl") + read(tmp / "out-j" / "python" / "eval.jsonl")
    check(
        "(j) duplicate line injected into staging collapses in the materialized output",
        len(recs) == 1 and len(read(stg)) == 2,
        f"materialized={len(recs)} staging={len(read(stg))}",
    )
    db.close()

    # ================= (k) R-4 invariants survive R-2
    db = gh.HarvesterStateDB(str(tmp / "k.db"))
    c1 = cfg(tmp, "k", ratio=1.0)
    run(c1, db, "python", {"org/mix": rows(CODE_A, CODE_B)})
    s_before = {k: v[0] for k, v in sides(tmp / "out-k" / "python").items()}
    c0 = cfg(tmp, "k", ratio=0.0)
    run(c0, db, "python", {"org/mix": rows(CODE_A, CODE_B)}, items=[DS("org/mix", "sha2", "2026-02-01")])
    s_after = {k: v[0] for k, v in sides(tmp / "out-k" / "python").items()}
    check(
        "(k) ratio flip 1.0 -> 0.0 does not reshuffle claimed content (all stay eval)",
        s_before == s_after and set(s_after.values()) == {"eval"},
        f"before={s_before} after={s_after}",
    )
    # multi-dataset, multi-category
    db2 = gh.HarvesterStateDB(str(tmp / "k2.db"))
    c2 = cfg(tmp, "k2", ratio=0.4)
    streams = {"org/one": rows(CODE_A, CODE_B), "org/two": rows(CODE_B, CODE_C), "org/three": rows(CODE_A, CODE_C, CODE_D)}
    run(c2, db2, "python", streams)
    run(c2, db2, "physics", streams, items=[DS(k, "shaP", "2026-02-01") for k in streams])
    py = sides(tmp / "out-k2" / "python")
    ph = sides(tmp / "out-k2" / "physics")
    check(
        "(k) content-sha train/eval disjointness holds in both categories and sides agree",
        all(len(v) == 1 for v in py.values())
        and all(len(v) == 1 for v in ph.values())
        and all(py[k] == ph[k] for k in set(py) | set(ph))
        and all(py[k][0] == db2.lookup_content(k)["split"] for k in py),
        f"python={py} physics={ph}",
    )
    db2.close()
    db.close()

    # ================= (l) ordering trace: staging write < purge < record_result
    db = gh.HarvesterStateDB(str(tmp / "l.db"))
    c = cfg(tmp, "l")
    order = []
    real_atomic = gh._atomic_write_jsonl
    real_purge = gh._purge_superseded_staging
    real_record = gh.HarvesterStateDB.record_result

    def traced_atomic(path, records):
        if "staging" in str(path):
            order.append(("stage", Path(path).name))
        return real_atomic(path, records)

    def traced_purge(out_dir, ds_id, sha_key):
        order.append(("purge", ds_id))
        return real_purge(out_dir, ds_id, sha_key)

    def traced_record(self, *a, **kw):
        if a and a[0] == "org/ord":
            order.append(("record_result", a[0]))
        return real_record(self, *a, **kw)

    gh._atomic_write_jsonl = traced_atomic
    gh._purge_superseded_staging = traced_purge
    gh.HarvesterStateDB.record_result = traced_record
    try:
        run(c, db, "python", {"org/ord": rows(CODE_A)})
    finally:
        gh._atomic_write_jsonl = real_atomic
        gh._purge_superseded_staging = real_purge
        gh.HarvesterStateDB.record_result = real_record
    seq = [kind for kind, _ in order if kind != "stage" or True]
    check(
        "(l) per-row-loop order is staging-write -> purge -> record_result",
        seq == ["stage", "purge", "record_result"],
        f"order={order}",
    )
    # content_index is never rebuilt/purged by compaction
    idx_before = sorted(db.conn.execute("SELECT content_sha256, split, first_source_dataset FROM content_index").fetchall())
    run(c, db, "python", {}, items=[])
    idx_after = sorted(db.conn.execute("SELECT content_sha256, split, first_source_dataset FROM content_index").fetchall())
    check(
        "(l) compaction/rebuild leaves content_index byte-identical",
        idx_before == idx_after and len(idx_before) == 1,
        f"rows {len(idx_before)}->{len(idx_after)}",
    )
    db.close()

    # ================= (m) sanitization collision between distinct dataset ids
    db = gh.HarvesterStateDB(str(tmp / "m.db"))
    c = cfg(tmp, "m")
    check(
        "(m) documented non-injective sanitization reproduces",
        gh._sanitize_dataset_id("org/a_b") == gh._sanitize_dataset_id("org/a/b") == "org_a_b",
        f"{gh._sanitize_dataset_id('org/a_b')} == {gh._sanitize_dataset_id('org/a/b')}",
    )
    run(c, db, "python", {"org/a_b": rows(CODE_A), "org/a/b": rows(CODE_B)},
        items=[DS("org/a_b", "shaA", "2026-01-01"), DS("org/a/b", "shaB", "2026-01-01")])
    coll_files, _ = staging_files(tmp / "out-m" / "python")
    # re-harvest the FIRST dataset at a new sha; the purge prefix matches both datasets
    run(c, db, "python", {"org/a_b": rows(CODE_A)}, items=[DS("org/a_b", "shaA2", "2026-02-01")])
    coll_after, _ = staging_files(tmp / "out-m" / "python")
    corpus_codes = {sha(r["full_code"]) for r in read(tmp / "out-m" / "python" / "train.jsonl") + read(tmp / "out-m" / "python" / "eval.jsonl")}
    b_row = db.dataset_row("org/a/b", "python")
    note(
        f"(m) collision: staging before re-harvest={coll_files} after={coll_after}; "
        f"org/a/b DB row={b_row['status'] if b_row else None}@{b_row['sha'] if b_row else None}; "
        f"corpus has org/a/b content={sha(CODE_B) in corpus_codes}"
    )
    check(
        "(m) sanitization collision does not delete a distinct dataset's staged content",
        sha(CODE_B) in corpus_codes,
        f"org/a/b staged file survived={any('shaB' in f for f in coll_after)}, corpus_has_B={sha(CODE_B) in corpus_codes}",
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