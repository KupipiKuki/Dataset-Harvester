# QAQC evidence script (SRC-RETIRE-1 iter1) — INDEPENDENT of the coder's probe.
# Reproduces firsthand requirements 1-7 of the QAQC handoff against a fresh
# temp fixture per check. Read-only wrt the repo (all writes in a temp dir).
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

BASE = Path(tempfile.mkdtemp(prefix="qaqc-retire-"))
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"[{'OK' if cond else 'FAIL'}] {name} {detail}")


def make_cfg(tag, cats):
    out_root = BASE / f"out_{tag}"
    db_path = BASE / f"state_{tag}.db"
    p = BASE / f"cfg_{tag}.yaml"
    cat_block = "".join(
        f'  {c}:\n    search_query: "{c} code"\n    modality: "text"\n' for c in cats
    )
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        f"categories:\n{cat_block}", encoding="utf-8")
    return p, out_root, db_path


def rec(ds, sha, tag, full_code=None):
    return {"full_code": full_code if full_code is not None
            else f"def f_{tag}():\n    return '{tag}'\n",
            "source_dataset": ds, "sha": sha, "header": f"# {tag}"}


def lb(rec_, term="\n"):
    return (json.dumps(rec_, ensure_ascii=False) + term).encode("utf-8")


# ---------------------------------------------------------------- check 1
# Views -> contributor mapping: a no-rows dataset is NOT a contributor.
tag = "c1"
cfgp, out_root, db_path = make_cfg(tag, ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
db = HarvesterStateDB(str(db_path))
# fully valid contributor org/keep (state row + sidecar + staging)
keep_rows = [rec("org/keep", "shaK", f"k{i}") for i in (1, 2)]
(cat_dir / "train.jsonl").write_bytes(b"".join(lb(r) for r in keep_rows))
(cat_dir / "eval.jsonl").write_bytes(b"".join(lb(r) for r in keep_rows))
stg = cat_dir / "staging"
stg.mkdir(parents=True, exist_ok=True)
staging_path = gh._corpus_staging_path(cat_dir, "org/keep", "shaK")
gh._atomic_write_jsonl(staging_path, keep_rows)
gh._atomic_write_json(gh._provenance_path(cat_dir, "org/keep", "shaK"), {
    "schema": gh.PROVENANCE_SCHEMA_VERSION, "dataset_id": "org/keep",
    "revision": "shaK", "split": "train", "split_role": "train", "config": None,
    "source_row_locator": gh._SOURCE_ROW_LOCATOR, "rows_scanned": 2,
    "records_staged": 2, "quarantined_staged": 0, "scan_truncated": False,
    "transform_version": gh.HARVESTER_VERSION,
    "revision_pinned_preview": True, "revision_pinned_bulk": True,
    "staging_sha256": gh._file_sha256(staging_path),
    "written_at": "2026-12-04T00:00:00+00:00"})
db.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01",
                 "HARVESTED", records_saved=2, schema_map={"split": "train"}, license="mit")
# org/ghost has a state row but ZERO view rows
db.record_result("org/ghost", "physics", "downloads", "shaG", "2026-01-01", "HARVESTED")
db.close()
db = HarvesterStateDB(str(db_path))
try:
    rep, all_resolved = gh.build_export_gate_report(out_root, db, ["physics"], ["mit"])
finally:
    db.close()
contribs = [e["dataset_id"] for e in rep["categories"]["physics"]["contributors"]]
check("1a: gate groups contributors FROM VIEWS", contribs == ["org/keep"], f"got {contribs}")
check("1b: no-rows dataset is NOT a contributor", "org/ghost" not in contribs)
check("1c: gate source_dataset grouping key is str(rec['source_dataset'])",
      'ds = str(rec.get("source_dataset"))' in (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- check 2
# Byte identity under mixed terminators / torn / blank / unterminated tail.
tag = "c2"
cfgp, out_root, db_path = make_cfg(tag, ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
db = HarvesterStateDB(str(db_path))
db.record_result("org/retire", "physics", "downloads", "shaR", "2026-01-01",
                 "HARVESTED", records_saved=9, schema_map={"split": "train"}, license="mit")
db.close()
keep_lf = lb(rec("org/keep", "shaK", "k1"))                      # LF
gone_crlf = lb(rec("org/retire", "shaR", "r1"), "\r\n")          # CRLF, current rev
gone_old = lb(rec("org/retire", "shaOLD", "r2"))                 # LF, OTHER revision
keep_crlf = lb(rec("org/keep", "shaK", "k2"), "\r\n")            # CRLF
torn = b"{not json,,,\r\n"                                        # torn line
blank = b"\n"                                                     # blank line
u2028 = lb(rec("org/other", "shaO", "u1",
               full_code="def u():\n    s = '\u2028'\n    return s\n"))  # U+2028 payload
tail_gone = lb(rec("org/retire", "shaR", "r3"), "")               # unterminated tail
train_bytes = keep_lf + gone_crlf + gone_old + keep_crlf + torn + blank + u2028 + tail_gone
(cat_dir / "train.jsonl").write_bytes(train_bytes)
eval_bytes = lb(rec("org/retire", "shaR", "e1"), "\r\n")
(cat_dir / "eval.jsonl").write_bytes(eval_bytes)
(quar := cat_dir / "quarantine.jsonl").write_bytes(lb(rec("org/retire", "shaR", "q1")))
(rev := cat_dir / "revised.jsonl").write_bytes(lb(rec("org/retire", "shaR", "v1")))
staged = gh._corpus_staging_path(cat_dir, "org/retire", "shaR")
staged.parent.mkdir(parents=True, exist_ok=True)
staged.write_bytes(train_bytes)
sidecar = gh._provenance_path(cat_dir, "org/retire", "shaR")
sidecar.write_text('{"schema": "provenance.v2"}', encoding="utf-8")
pre = {p: p.read_bytes() for p in (staged, sidecar, quar, rev)}

rc = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
             "org/retire", "--retire-note", "qa byte check", "--retired-by", "qaqc"])
check("2a: retire exit 0", rc == 0, f"rc={rc}")
check("2b: survivors byte-identical (content+terminator, mixed CRLF/LF, blank, torn, U+2028)",
      (cat_dir / "train.jsonl").read_bytes() == keep_lf + keep_crlf + torn + blank + u2028)
check("2c: retired rows gone across ALL revisions (shaR + shaOLD)",
      b'"org/retire"' not in (cat_dir / "train.jsonl").read_bytes())
check("2d: fully-retired eval view EMPTIED not deleted",
      (cat_dir / "eval.jsonl").exists() and (cat_dir / "eval.jsonl").read_bytes() == b"")
check("2e: no .tmp residue", not (cat_dir / "train.jsonl.tmp").exists()
      and not (cat_dir / "eval.jsonl.tmp").exists())
check("2f: staging/sidecar/quarantine/revised untouched (criterion 5)",
      all(p.read_bytes() == b for p, b in pre.items()))
db = HarvesterStateDB(str(db_path))
try:
    led = db.get_retired_source("org/retire", "physics")
finally:
    db.close()
check("2g: ledger row fields complete",
      led is not None and led["sha"] == "shaR" and led["rows_removed_train"] == 3
      and led["rows_removed_eval"] == 1 and led["retired_by"] == "qaqc"
      and led["note"] == "qa byte check" and "T" in led["retired_at"]
      and led["retired_at"].endswith("+00:00"), json.dumps(led))

# ---------------------------------------------------------------- check 3
# v8 -> v9 migration on an EXISTING db (drop table + user_version=8), CLI works.
tag = "c3"
cfgp, out_root, db_path = make_cfg(tag, ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
db = HarvesterStateDB(str(db_path))
db.record_result("org/d", "physics", "downloads", "shaD", "2026-01-01", "HARVESTED", license="mit")
db.close()
conn = sqlite3.connect(str(db_path))
conn.execute("DROP TABLE retired_sources")
conn.execute("PRAGMA user_version = 8")
conn.commit()
conn.close()
db = HarvesterStateDB(str(db_path))
try:
    tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    ver = db.conn.execute("PRAGMA user_version").fetchone()[0]
    row = db.dataset_row("org/d", "physics")
finally:
    db.close()
check("3a: v8 db reopens with retired_sources table", "retired_sources" in tables)
check("3b: user_version bumped to 9", ver == 9, f"got {ver}")
check("3c: existing data intact after migration", row is not None and row["status"] == "HARVESTED")
(cat_dir / "train.jsonl").write_bytes(lb(rec("org/d", "shaD", "d1")))
rc = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
             "org/d", "--retire-note", "post-migration", "--retired-by", "qaqc"])
db = HarvesterStateDB(str(db_path))
try:
    led = db.get_retired_source("org/d", "physics")
finally:
    db.close()
check("3d: CLI retires on the migrated db", rc == 0 and led is not None
      and led["rows_removed_train"] == 1, f"rc={rc} led={led}")

# ---------------------------------------------------------------- check 4
# Idempotent no-op + re-materialization re-record.
tag = "c4"
cfgp, out_root, db_path = make_cfg(tag, ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
(cat_dir / "train.jsonl").write_bytes(lb(rec("org/r", "sha1", "a")) + lb(rec("org/k", "s", "b")))
rc1 = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
              "org/r", "--retire-note", "first", "--retired-by", "qaqc"])
db = HarvesterStateDB(str(db_path))
first = db.get_retired_source("org/r", "physics")
db.close()
snap = {n: (cat_dir / n).read_bytes() if (cat_dir / n).exists() else None
        for n in ("train.jsonl", "eval.jsonl")}
rc2 = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
              "org/r", "--retire-note", "second", "--retired-by", "other"])
db = HarvesterStateDB(str(db_path))
try:
    second = db.get_retired_source("org/r", "physics")
    n = db.conn.execute("SELECT count(*) FROM retired_sources").fetchone()[0]
finally:
    db.close()
check("4a: second retire exit 0", rc1 == 0 and rc2 == 0)
check("4b: views byte-identical after no-op second call",
      all(((cat_dir / nm).read_bytes() if (cat_dir / nm).exists() else None) == b
          for nm, b in snap.items()))
check("4c: ledger untouched by no-op (original retired_at survives)",
      second == first and n == 1)
# re-materialization: rows come back, re-retire removes >0, ledger re-records ONE row
(cat_dir / "train.jsonl").write_bytes(lb(rec("org/r", "shaNEW", "c")))
rc3 = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
              "org/r", "--retire-note", "third", "--retired-by", "qaqc"])
db = HarvesterStateDB(str(db_path))
try:
    n = db.conn.execute("SELECT count(*) FROM retired_sources").fetchone()[0]
    entry = db.get_retired_source("org/r", "physics")
finally:
    db.close()
check("4d: re-materialization re-record: one row, fresh counts",
      rc3 == 0 and n == 1 and entry["rows_removed_train"] == 1
      and entry["sha"] == "shaNEW"  # no state row -> first removed view row's sha (documented fallback)
      and entry["note"] == "third", json.dumps(entry))

# ---------------------------------------------------------------- check 5
# Export check: contributor drop, retired_sources section, key present when empty.
tag = "c5"
cfgp, out_root, db_path = make_cfg(tag, ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
db = HarvesterStateDB(str(db_path))
for ds, sha in (("org/keep", "shaK"), ("org/bye", "shaB")):
    rows = [rec(ds, sha, f"{ds[-1]}{i}") for i in (1,)]
    (cat_dir / ("train.jsonl" if ds == "org/keep" else "eval.jsonl")).open("ab").write(
        b"".join(lb(r) for r in rows))
    stg.mkdir(parents=True, exist_ok=True)
    sp = gh._corpus_staging_path(cat_dir, ds, sha)
    gh._atomic_write_jsonl(sp, rows)
    gh._atomic_write_json(gh._provenance_path(cat_dir, ds, sha), {
        "schema": gh.PROVENANCE_SCHEMA_VERSION, "dataset_id": ds, "revision": sha,
        "split": "train", "split_role": "train", "config": None,
        "source_row_locator": gh._SOURCE_ROW_LOCATOR, "rows_scanned": 1,
        "records_staged": 1, "quarantined_staged": 0, "scan_truncated": False,
        "transform_version": gh.HARVESTER_VERSION,
        "revision_pinned_preview": True, "revision_pinned_bulk": True,
        "staging_sha256": gh._file_sha256(sp), "written_at": "2026-12-04T00:00:00+00:00"})
    db.record_result(ds, "physics", "downloads", sha, "2026-01-01", "HARVESTED",
                     records_saved=1, schema_map={"split": "train"}, license="mit")
db.close()
rc = gh.run(["--config", str(cfgp), "--export-check"])
rep = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
pre_c = [e["dataset_id"] for e in rep["categories"]["physics"]["contributors"]]
check("5a: pre-retirement both contributors, key present & empty",
      rc == 0 and pre_c == ["org/bye", "org/keep"] and rep["retired_sources"] == [])
rc = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
             "org/bye", "--retire-note", "upstream gone", "--retired-by", "qaqc"])
rc = gh.run(["--config", str(cfgp), "--export-check"])
rep = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
post_c = [e["dataset_id"] for e in rep["categories"]["physics"]["contributors"]]
check("5b: retired contributor dropped, survivor stays, section carries rationale",
      rc == 0 and post_c == ["org/keep"]
      and rep["retired_sources"][0]["dataset_id"] == "org/bye"
      and rep["retired_sources"][0]["note"] == "upstream gone"
      and rep["retired_sources"][0]["rows_removed_eval"] == 1, f"rc={rc} {post_c}")

# ---------------------------------------------------------------- check 6
# Held lock -> RUN_EXIT_LOCKED, nothing removed, DB not created; success releases.
tag = "c6"
cfgp, out_root, db_path = make_cfg(tag, ["physics"])
cat_dir = out_root / "physics"
cat_dir.mkdir(parents=True)
blob = lb(rec("org/x", "s", "x")) + lb(rec("org/y", "s", "y"))
(cat_dir / "train.jsonl").write_bytes(blob)
lock_path = gh._run_lock_path({"state_db": str(db_path)})
lock_path.parent.mkdir(parents=True, exist_ok=True)
lock_path.write_text(json.dumps({"pid": 999999, "mode": "harvest"}), encoding="utf-8")
rc = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
             "org/x", "--retire-note", "locked", "--retired-by", "qaqc"])
check("6a: held lock -> RUN_EXIT_LOCKED (2)", rc == gh.RUN_EXIT_LOCKED, f"rc={rc}")
check("6b: nothing removed under lock", (cat_dir / "train.jsonl").read_bytes() == blob)
check("6c: DB not created under lock", not db_path.exists())
lock_path.unlink()
rc = gh.run(["--config", str(cfgp), "--category", "physics", "--retire-source",
             "org/x", "--retire-note", "go", "--retired-by", "qaqc"])
check("6d: success exit 0 AND releases its own lock",
      rc == 0 and not lock_path.exists(), f"rc={rc} lock_exists={lock_path.exists()}")

# ---------------------------------------------------------------- check 7
# Fresh DB: table + version from the start.
db = HarvesterStateDB(str(BASE / "state_fresh.db"))
try:
    ver = db.conn.execute("PRAGMA user_version").fetchone()[0]
    tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
finally:
    db.close()
check("7a: fresh db: retired_sources @ v9", ver == 9 and "retired_sources" in tables)

# ---------------------------------------------------------------- summary
fails = [n for n, ok, _ in results if not ok]
print(f"QAQC-VERIFY {'FAIL ' + str(fails) if fails else 'OK: all ' + str(len(results)) + ' checks passed'}")
shutil.rmtree(BASE, ignore_errors=True)
raise SystemExit(1 if fails else 0)
