"""AUDITOR TOMB-1 evidence probe 3 (corrected import): genuine
base-module v10 fixture -> working-tree v11 migration. Temp DBs only."""
import importlib.util
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"C:\Git\Dataset Harvester")
TMP = Path(tempfile.mkdtemp(prefix="tomb1-aud3-",
                            dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


base_src = subprocess.run(
    ["git", "show", "1433e05:gemma_dataset_harvester.py"],
    cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8").stdout
base_path = TMP / "gemma_dataset_harvester.py"
base_path.write_text(base_src, encoding="utf-8")
base = load("gdh_base", base_path)
print("base SCHEMA_VERSION:", base.SCHEMA_VERSION, "|", base.HARVESTER_VERSION)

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
del bdb


def snapshot(p):
    con = sqlite3.connect(str(p))
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        snap = {t: con.execute(f'SELECT * FROM "{t}" ORDER BY 1').fetchall()
                for t in tables}
        return snap, con.execute("PRAGMA user_version").fetchone()[0]
    finally:
        con.close()


cur = load("gdh_cur", ROOT / "gemma_dataset_harvester.py")
print("cur SCHEMA_VERSION:", cur.SCHEMA_VERSION, "|", cur.HARVESTER_VERSION)
snap0, v0 = snapshot(db_path)
print("fixture user_version:", v0, "| tables:", sorted(snap0))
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
print("tmp:", TMP)
