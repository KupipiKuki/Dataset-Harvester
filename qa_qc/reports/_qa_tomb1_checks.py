#!/usr/bin/env python3
"""QAQC firsthand evidence for TOMB-1 (iteration 1).

READ-ONLY with respect to the repo: writes only under a temp dir and under
qa_qc/reports/. Never touches the checkout's harvested_datasets/ or
harvester_state.db.

Usage:  python qa_qc/reports/_qa_tomb1_checks.py <subcommand>
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "gemma_dataset_harvester.py"
sys.path.insert(0, str(ROOT))

import gemma_dataset_harvester as gh  # noqa: E402

TMP = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "tomb1-qaqc"
TMP.mkdir(parents=True, exist_ok=True)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # pragma: no cover
    pass

REQ_A = "REQ-2026-12-11-001"
REQ_B = "REQ-2026-12-11-002"


# --------------------------------------------------------------- helpers
def yaml_cfg(root: Path, name: str, out_root: Path, db_path: Path) -> Path:
    p = root / f"cfg_{name}.yaml"
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  physics:\n    search_query: "physics code"\n'
        '    modality: "text"\n',
        encoding="utf-8")
    return p


def cli(cfg: Path, *args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--config", str(cfg), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(ROOT), timeout=timeout)


def snapshot(db_path: Path) -> dict:
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        uv = conn.execute("PRAGMA user_version").fetchone()[0]
        return {"user_version": uv,
                "tables": {t: conn.execute(f'SELECT * FROM "{t}" ORDER BY 1').fetchall()
                           for t in tables}}
    finally:
        conn.close()


def load_base_module():
    """The BASE-commit (1433e05) module, imported as a separate module."""
    src = subprocess.run(["git", "show", "1433e05:gemma_dataset_harvester.py"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert src.returncode == 0, src.stderr
    d = TMP / "basemod"
    d.mkdir(parents=True, exist_ok=True)
    f = d / "base_gh.py"
    f.write_text(src.stdout, encoding="utf-8", newline="")
    spec = importlib.util.spec_from_file_location("base_gh", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["base_gh"] = mod
    spec.loader.exec_module(mod)
    return mod


def seed_state(db) -> None:
    db.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01",
                     "HARVESTED", records_saved=2, license="mit")
    db.record_result("org/dead", "physics", "likes", "shaD", "2026-01-02",
                     "YIELD_EXHAUSTED")
    db.claim_content("abc123", "train", "org/keep", "physics")
    db.claim_category_occurrence("abc123", "physics", "org/keep")
    db.set_meta("witness_key", "witness_value")
    db.set_license_decision("org/keep", "physics", "shaK", "allow", "ops", "ok")
    db.set_split_role_decision("org/keep", "extra", "allow", "ops", "ok")
    db.set_retired_source("org/gone", "physics", "shaG", 5, 2, "ops", "was retired")
    db.set_deferred_source(
        "org/defer", "physics", "shaF", 1, 1, "physics/deferred/a.jsonl",
        "0" * 64, 10, None, "ops", "pending verification",
        "2026-12-01T00:00:00+00:00", "pending-verification")


# ================================================================ item 1
def item1_t1_storage():
    print("### ITEM 1 — T1 storage surface")
    print("SCHEMA_VERSION =", gh.SCHEMA_VERSION, "| HARVESTER_VERSION =", gh.HARVESTER_VERSION)
    d = TMP / "t1"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    db_path = d / "fresh.db"
    db = gh.HarvesterStateDB(str(db_path))
    info = db.conn.execute("PRAGMA table_info(request_tombstones)").fetchall()
    ddl = db.conn.execute(
        "SELECT sql FROM sqlite_master WHERE name='request_tombstones'").fetchone()[0]
    uv = db.conn.execute("PRAGMA user_version").fetchone()[0]
    tables = sorted(r[0] for r in db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"))
    db.close()
    print("fresh table_info (cid,name,type,notnull,dflt,pk) =", info)
    print("fresh DDL =", " ".join(ddl.split()))
    print("fresh user_version =", uv)
    print("fresh tables =", tables)
    pin = [("request_id", "TEXT", 0, 1), ("opened_at", "TEXT", 1, 0)]
    got = [(r[1], r[2], r[3], r[5]) for r in info]
    print("EXACTLY-TWO-COLUMNS PIN:", "PASS" if got == pin else f"FAIL {got}")
    print("user_version == 11:", "PASS" if uv == 11 else f"FAIL {uv}")

    # --- genuine v10 fixture built by the BASE module (1433e05) ---
    base = load_base_module()
    print("base module SCHEMA_VERSION =", base.SCHEMA_VERSION,
          "| base HARVESTER_VERSION =", base.HARVESTER_VERSION)
    v10_path = d / "populated-v10.db"
    bdb = base.HarvesterStateDB(str(v10_path))
    seed_state(bdb)
    bdb.close()
    pre = snapshot(v10_path)
    print("v10 fixture user_version =", pre["user_version"],
          "| tables =", sorted(pre["tables"]))
    print("v10 fixture row counts =",
          {t: len(r) for t, r in pre["tables"].items()})
    assert "request_tombstones" not in pre["tables"]
    assert pre["user_version"] == 10

    db2 = gh.HarvesterStateDB(str(v10_path))
    uv2 = db2.conn.execute("PRAGMA user_version").fetchone()[0]
    newt = sorted(r[0] for r in db2.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"))
    empt = db2.conn.execute("SELECT * FROM request_tombstones").fetchall()
    db2.close()
    post = snapshot(v10_path)
    print("after migration user_version =", uv2, "| tables =", newt)
    print("new table rows (must be empty) =", empt)
    ok = True
    for t, rows in pre["tables"].items():
        if post["tables"].get(t) != rows:
            ok = False
            print(f"  ROW DRIFT in {t}")
    print("every pre-existing table+row byte-preserved:", "PASS" if ok else "FAIL")
    print("only the new table added:",
          "PASS" if set(post["tables"]) == set(pre["tables"]) | {"request_tombstones"}
          else "FAIL")
    print("only user_version changed (10 -> 11):",
          "PASS" if pre["user_version"] == 10 and post["user_version"] == 11 else "FAIL")
    # re-open idempotent
    db3 = gh.HarvesterStateDB(str(v10_path))
    db3.close()
    post2 = snapshot(v10_path)
    print("re-open idempotent (snapshot identical):",
          "PASS" if post2 == post else "FAIL")


# ================================================================ item 2
def item2_t2t3_cli():
    print("\n### ITEM 2 — T2/T3 real-CLI end-to-end + malformed ids")
    d = TMP / "t2"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    db_path = d / "state.db"
    cfg = yaml_cfg(d, "e2e", d / "out", db_path)

    p = cli(cfg, "--open-request", REQ_A)
    print("open  rc=%s | %s" % (p.returncode, (p.stdout + p.stderr).strip()[:400]))
    p = cli(cfg, "--open-request", REQ_B)
    print("open2 rc=%s" % p.returncode)
    p = cli(cfg, "--list-requests")
    print("list  rc=%s | %s" % (p.returncode, p.stdout.strip()))
    p = cli(cfg, "--clear-request", REQ_A)
    print("clear rc=%s | %s" % (p.returncode, (p.stdout + p.stderr).strip()[:300]))
    p = cli(cfg, "--list-requests")
    print("list2 rc=%s | %s" % (p.returncode, p.stdout.strip()))

    print("\n-- malformed ids (real CLI, fresh dir each; NO db file must appear) --")
    bad = [
        "", "REQ-2026-12-11-1", "REQ-2026-12-11-0011", "req-2026-12-11-001",
        "REQ-2026/12/11-001", "REQ-2026-12-11-00A", " REQ-2026-12-11-001",
        "REQ-2026-12-11-001 ", "REQ-2026-12-11-001\n",
        "REQ-2026-12-11-001\r\n",
    ]
    for i, b in enumerate(bad):
        md = TMP / "t2bad" / f"case{i}"
        shutil.rmtree(md, ignore_errors=True); md.mkdir(parents=True)
        mdb = md / "state.db"
        mcfg = yaml_cfg(md, "bad", md / "out", mdb)
        pr = cli(mcfg, "--open-request", b)
        created = mdb.exists()
        lockf = mdb.with_name(mdb.name + ".lock").exists()
        leftovers = sorted(p.name for p in md.iterdir())
        last = (pr.stderr.strip().splitlines() or ["<no stderr>"])[-1]
        print(f"  bad={b!r:28} rc={pr.returncode} db_created={created} "
              f"lock_created={lockf} dir={leftovers}")
        print(f"      stderr-last: {last[:160]}")

    print("\n-- in-process validator: same shapes via gh.run --")
    for b in bad:
        try:
            gh.run(["--config", str(cfg), "--open-request", b])
            print(f"  bad={b!r:28} ACCEPTED (no ValueError)  <-- check")
        except ValueError as exc:
            print(f"  bad={b!r:28} rejected: {str(exc)[:110]}")
        except SystemExit as exc:
            print(f"  bad={b!r:28} SystemExit {exc}")
    print("CA pattern (from CA repo, read-only):",
          re.search(r'"pattern":\s*"([^"]+)"',
                    (Path(r"C:\Git\Corpus Architect\schemas\harvest_request.schema.json")
                     ).read_text(encoding="utf-8")).group(1))
    print("module pattern:", gh._REQUEST_ID_PATTERN)


# ================================================================ item 3
def item3_t4_idempotency():
    print("\n### ITEM 3 — T4 idempotency + isolation")
    d = TMP / "t4"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    db_path = d / "state.db"
    cfg = yaml_cfg(d, "idem", d / "out", db_path)
    db = gh.HarvesterStateDB(str(db_path))
    seed_state(db)
    db.close()
    before = snapshot(db_path)

    p = cli(cfg, "--open-request", REQ_A)
    rows = sqlite3.connect(str(db_path)).execute(
        "SELECT request_id, opened_at FROM request_tombstones").fetchall()
    print("first open rc=%s rows=%s" % (p.returncode, rows))
    opened_at_1 = rows[0][1]
    time.sleep(1.2)
    p2 = cli(cfg, "--open-request", REQ_A)
    rows2 = sqlite3.connect(str(db_path)).execute(
        "SELECT request_id, opened_at FROM request_tombstones").fetchall()
    print("re-open rc=%s rows=%s" % (p2.returncode, rows2))
    print("opened_at preserved byte-exact:",
          "PASS" if rows2[0][1] == opened_at_1 else "FAIL")
    print("re-open message says idempotent:",
          "PASS" if "opening is idempotent" in (p2.stdout + p2.stderr) else "FAIL")
    print("single row:", "PASS" if len(rows2) == 1 else "FAIL")

    # clear-absent
    p3 = cli(cfg, "--clear-request", REQ_B)
    out3 = (p3.stdout + p3.stderr)
    print("clear-absent rc=%s msg-has-noop=%s msg-has-nothing-to-do=%s"
          % (p3.returncode, "no open tombstone found" in out3,
             "nothing to do" in out3))

    p4 = cli(cfg, "--clear-request", REQ_A)
    print("clear rc=%s msg-has-removed=%s"
          % (p4.returncode, "tombstone removed" in (p4.stdout + p4.stderr)))

    after = snapshot(db_path)
    diffs = []
    for t, rows in before["tables"].items():
        if after["tables"].get(t) != rows:
            diffs.append(t)
    print("ALL other tables byte-identical before/after open+list+clear:",
          "PASS" if not diffs else f"FAIL {diffs}")
    print("table set delta:", set(after["tables"]) ^ set(before["tables"]))


# ================================================================ item 4
def item4_t5_lock():
    print("\n### ITEM 4 — T5 lock matrix (real lock holder subprocess)")
    d = TMP / "t5"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    db_path = d / "state.db"
    cfg = yaml_cfg(d, "lock", d / "out", db_path)
    gh.HarvesterStateDB(str(db_path)).close()
    lock_path = db_path.with_name(db_path.name + ".lock")

    holder = subprocess.Popen(
        [sys.executable, "-c",
         "import sys,time,pathlib;sys.path.insert(0,%r);import gemma_dataset_harvester as gh;"
         "p=pathlib.Path(%r);"
         "ok=gh._acquire_run_lock(p,'harvest');print('HELD' if ok else 'FAILED',flush=True);"
         "sys.stdin.readline();"
         "gh._release_run_lock(p);print('RELEASED',flush=True)"
         % (str(ROOT), str(lock_path))],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    line = holder.stdout.readline()
    print("holder says:", line.strip())
    print("lock file exists:", lock_path.exists(),
          "| content:", lock_path.read_text(encoding="utf-8").strip() if lock_path.exists() else "-")

    p = cli(cfg, "--open-request", REQ_A)
    print("open under held lock  rc=%s | %s"
          % (p.returncode, (p.stdout + p.stderr).strip()[:300]))
    print("  locked message present:", "lock" in (p.stdout + p.stderr).lower())
    rows = sqlite3.connect(str(db_path)).execute(
        "SELECT COUNT(*) FROM request_tombstones").fetchone()[0]
    print("  tombstone rows written:", rows, "(must be 0)")
    p = cli(cfg, "--clear-request", REQ_A)
    print("clear under held lock rc=%s" % p.returncode)
    p = cli(cfg, "--list-requests")
    print("list under held lock  rc=%s | %s" % (p.returncode, p.stdout.strip()[:200]))

    lock_before = lock_path.read_text(encoding="utf-8")
    holder.stdin.write("\n"); holder.stdin.flush()
    print("holder says:", holder.stdout.readline().strip())
    holder.wait(timeout=30)
    time.sleep(0.3)
    print("after release, lock file present:", lock_path.exists())
    p = cli(cfg, "--open-request", REQ_A)
    print("open after release rc=%s" % p.returncode)
    rows = sqlite3.connect(str(db_path)).execute(
        "SELECT request_id FROM request_tombstones").fetchall()
    print("  tombstone rows now:", rows)
    p = cli(cfg, "--clear-request", REQ_A)
    print("clear after release rc=%s" % p.returncode)
    rows = sqlite3.connect(str(db_path)).execute(
        "SELECT request_id FROM request_tombstones").fetchall()
    print("  tombstone rows now:", rows)
    lock_after = lock_path.read_text(encoding="utf-8") if lock_path.exists() else "<gone>"
    print("lock file content before/after levers:", lock_before.strip(), "->", lock_after.strip())


# ================================================================ item 5
def item5_t6_coupling():
    print("\n### ITEM 5 — T6 no coupling")
    out = subprocess.run(
        ["git", "grep", "-n", "request_tombstones", "--", "gemma_dataset_harvester.py"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
    print("git grep request_tombstones in module:")
    for ln in out.splitlines():
        print("   ", ln.strip()[:150])
    src = SCRIPT.read_text(encoding="utf-8")
    code_lines = []
    for i, ln in enumerate(src.splitlines(), 1):
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if "request_tombstones" in s:
            code_lines.append((i, s))
    print("\nNON-COMMENT lines mentioning request_tombstones:")
    for i, s in code_lines:
        print(f"    {i}: {s}")
    harvest_names = ["harvest_category", "def discover", "_KNOWN_STATUS_CODES",
                     "needs_harvest", "compaction", "export"]
    print("\nfrozen taxonomy: TERMINAL=%s" % (gh.TERMINAL_STATUSES,))
    print("  ZERO_YIELD=%s" % (gh.ZERO_YIELD_STATUSES,))
    print("  TRANSIENT=%s" % (gh.TRANSIENT_ERROR_STATUSES,))
    print("  len(_KNOWN_STATUS_CODES) =", len(gh._KNOWN_STATUS_CODES))


# ================================================================ item 6
def item6_concurrent_writer():
    print("\n### ITEM 6 — CONCURRENT-WRITER PROBE")
    base = load_base_module()
    d = TMP / "t6"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)

    for label, make_v10 in (("PRE-V11 DB", True), ("ALREADY-V11 DB", False)):
        db_path = d / f"{label.replace(' ', '_').replace('-', '_')}.db"
        if make_v10:
            bdb = base.HarvesterStateDB(str(db_path))
            seed_state(bdb)
            bdb.close()
        else:
            db = gh.HarvesterStateDB(str(db_path))
            seed_state(db)
            db.close()
        uv = sqlite3.connect(str(db_path)).execute("PRAGMA user_version").fetchone()[0]
        cfg = yaml_cfg(d, label.replace(" ", "_").replace("-", "_"), d / "out", db_path)
        print(f"\n--- {label} (user_version={uv}) ---")

        holder = sqlite3.connect(str(db_path), isolation_level=None)
        holder.execute("BEGIN IMMEDIATE")
        holder.execute(
            "INSERT OR REPLACE INTO harvested_datasets VALUES "
            "('org/writer','physics','downloads','shaW','2026-01-01','mit',"
            "'HARVESTED',1,0,NULL,1,NULL,'2026-01-01T00:00:00+00:00')")
        print("  writer holds an OPEN WRITE transaction (BEGIN IMMEDIATE + INSERT)")
        t0 = time.time()
        try:
            pr = cli(cfg, "--list-requests", timeout=120)
            dt = time.time() - t0
            print(f"  --list-requests rc={pr.returncode} elapsed={dt:.1f}s")
            out = (pr.stdout + pr.stderr)
            print("  stdout:", pr.stdout.strip()[:300] or "<empty>")
            print("  stderr tail:", " | ".join(pr.stderr.strip().splitlines()[-3:])[:400])
        except subprocess.TimeoutExpired:
            dt = time.time() - t0
            print(f"  --list-requests HUNG (timeout after {dt:.1f}s)  <-- FAIL")
        holder.execute("ROLLBACK")
        holder.close()
        # post-state: any torn migration?
        uv2 = sqlite3.connect(str(db_path)).execute("PRAGMA user_version").fetchone()[0]
        tinfo = sqlite3.connect(str(db_path)).execute(
            "PRAGMA table_info(request_tombstones)").fetchall()
        integrity = sqlite3.connect(str(db_path)).execute(
            "PRAGMA integrity_check").fetchone()[0]
        writer_rows = sqlite3.connect(str(db_path)).execute(
            "SELECT COUNT(*) FROM harvested_datasets WHERE dataset_id='org/writer'"
        ).fetchone()[0]
        print(f"  after: user_version={uv2} (was {uv}) tombstone_cols={len(tinfo)} "
              f"integrity_check={integrity} writer_row_present={writer_rows}")
        torn = (uv2 != uv) and (len(tinfo) == 0)
        print("  torn migration (version bumped but table missing):", "YES <-- FAIL" if torn else "no")
        print("  corruption:", "YES <-- FAIL" if integrity != "ok" else "no")


# ================================================================ item 8
def item8_pins():
    print("\n### ITEM 8 — forced pins (literal-only) + no other existing-test edit")
    files = ["tests/test_defer_source.py", "tests/test_duplicate_report.py",
             "tests/test_exclusion_durability.py", "tests/test_remediation_near2.py",
             "tests/test_remediation_r13.py", "tests/test_remediation_r15.py",
             "tests/test_remediation_r16.py", "tests/test_remediation_r6.py",
             "tests/test_retire_source.py"]
    for f in files:
        print(f"\n--- {f}")
        d = subprocess.run(["git", "diff", "-U0", "1433e05", "--", f],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
        for ln in d.splitlines():
            if ln.startswith(("+++", "---", "@@", "diff ", "index ")):
                continue
            print("   ", ln)
    # any other tracked test file changed?
    d = subprocess.run(["git", "diff", "--name-only", "1433e05", "--", "tests/"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
    print("\nall changed files under tests/:", d.split())
    # remaining live14 / SCHEMA_VERSION == 10 pins
    for pat in ["live14", "SCHEMA_VERSION == 10", "user_version == 10", "user_version = 10"]:
        r = subprocess.run(["git", "grep", "-n", pat, "--", "tests/"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
        print(f"\ngrep tests/ '{pat}':")
        for ln in r.splitlines():
            print("   ", ln.strip()[:170])


# ================================================================ item 9
def item9_readme():
    print("\n### ITEM 9 — README block")
    d = subprocess.run(["git", "diff", "1433e05", "--", "README.md"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
    print(d)


if __name__ == "__main__":
    cmd = sys.argv[1]
    fn = [v for k, v in globals().items() if k.startswith(f"item{cmd}_")][0]
    fn()
