"""AUDITOR TOMB-1 evidence probe 2: genuine base-module v10 fixture ->
v11 migration (byte preservation, idempotency), and the T9
'right-reason' claim (ImportError / collection error at base).

Repo untracked/read-only here: the base module blob is read with
`git show 1433e05:gemma_dataset_harvester.py` into a temp dir; every DB
lives under temp. Nothing in the checkout is written except this file.
"""
import hashlib
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"C:\Git\Dataset Harvester")
TMP = Path(tempfile.mkdtemp(prefix="tomb1-aud2-",
                            dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))

# ---- 1. materialise the BASE module (1433e05) outside the checkout ----
base_src = subprocess.run(
    ["git", "show", "1433e05:gemma_dataset_harvester.py"],
    cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8").stdout
base_dir = TMP / "base"
base_dir.mkdir()
(base_dir / "gemma_dataset_harvester.py").write_text(base_src, encoding="utf-8")
print("base module bytes:", len(base_src))
print("base SCHEMA_VERSION=10:", "\nSCHEMA_VERSION = 10\n" in base_src)
print("base HARVESTER_VERSION live14:", 'HARVESTER_VERSION = "0.9.0-live14"' in base_src)
print("base mentions request_tombstones:", "request_tombstones" in base_src)

sys.path.insert(0, str(base_dir))
import gemma_dataset_harvester as base  # noqa: E402
db_path = TMP / "v10.db"
bdb = base.HarvesterStateDB(str(db_path))
bdb.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01",
                  "HARVESTED", records_saved=2, license="mit")
bdb.set_retired_source("org/gone", "physics", "shaG", 5, 2, "ops", "was retired")
bdb.set_deferred_source("org/defer", "physics", "shaF", 1, 1,
                        "physics/deferred/a.jsonl", "0" * 64, 10, None, "ops",
                        "pending verification", "2026-12-01T00:00:00+00:00",
                        "pending-verification")
bdb.close()
sys.path.pop(0)
del base


def snapshot(p):
    con = sqlite3.connect(str(p))
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return ({t: con.execute(f'SELECT * FROM "{t}" ORDER BY 1').fetchall()
                 for t in tables},
                con.execute("PRAGMA user_version").fetchone()[0])
    finally:
        con.close()


import gemma_dataset_harvester as cur  # noqa: E402  (the working tree module)
snap0, v0 = snapshot(db_path)
print("\nfixture user_version:", v0, "| tables:", sorted(snap0))
cdb = cur.HarvesterStateDB(str(db_path))
cdb.close()
snap1, v1 = snapshot(db_path)
print("after open user_version:", v1, "| new tables:", set(snap1) - set(snap0))
print("every pre-existing table byte-preserved:",
      all(snap1[t] == snap0[t] for t in snap0))
print("tombstone rows after migration:", snap1.get("request_tombstones"))
cdb = cur.HarvesterStateDB(str(db_path))
cdb.close()
snap2, v2 = snapshot(db_path)
print("re-open idempotent:", snap2 == snap1 and v1 == v2)

# ---- 2. T9 right-reason claim at a base worktree ----
wt = ROOT.parent / "tomb1-auditor-base"
subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=str(ROOT),
               capture_output=True)
r = subprocess.run(["git", "worktree", "add", str(wt), "1433e05"], cwd=str(ROOT),
                   capture_output=True, text=True)
print("\nworktree add rc:", r.returncode, r.stderr.strip()[:200])
if r.returncode == 0:
    (wt / "tests" / "test_request_tombstone.py").write_bytes(
        (ROOT / "tests" / "test_request_tombstone.py").read_bytes())
    p = subprocess.run([sys.executable, "-m", "pytest",
                        "tests/test_request_tombstone.py", "-q", "-x",
                        "--no-header", "-p", "no:cacheprovider"],
                       cwd=str(wt), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    tail = [ln for ln in p.stdout.splitlines() if ln.strip()][-6:]
    print("worktree pytest (-q -x) rc:", p.returncode)
    for ln in tail:
        print("  ", ln)
    p2 = subprocess.run([sys.executable, "-m", "pytest",
                         "tests/test_request_tombstone.py", "-q",
                         "--no-header", "-p", "no:cacheprovider", "--co"],
                        cwd=str(wt), capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    print("collect-only rc:", p2.returncode, "|",
          [ln for ln in p2.stdout.splitlines() if "error" in ln.lower()][:3])
    subprocess.run(["git", "worktree", "remove", "--force", str(wt)],
                   cwd=str(ROOT), capture_output=True)
print("worktree removed:", not wt.exists())
print("tmp:", TMP)
