"""AUDITOR TOMB-1 evidence probe 4: --list-requests read-only claim under a
GENUINE held run lock (the module's own _acquire_run_lock, mode 'harvest')
plus an open SQLite write transaction on an ALREADY-v11 DB and on a PRE-v11 DB.
Temp DBs only; the checkout state DB is never opened.
"""
import importlib.util
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"C:\Git\Dataset Harvester")
SCRIPT = ROOT / "gemma_dataset_harvester.py"
TMP = Path(tempfile.mkdtemp(prefix="tomb1-aud4-",
                            dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


cur = load("gdh_c", ROOT / "gemma_dataset_harvester.py")


def cfg_for(db_path):
    p = TMP / (db_path.stem + ".yaml")
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{(TMP / "out").as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  physics:\n    search_query: "p code"\n    modality: "text"\n',
        encoding="utf-8")
    return p


def probe(label, db_path):
    lock = db_path.with_name(db_path.name + ".lock")
    cfg = cfg_for(db_path)
    cur.HarvesterStateDB(str(db_path)).close()      # create at v11
    if label == "PRE-v11":
        con = sqlite3.connect(str(db_path))
        con.execute("DROP TABLE request_tombstones")
        con.execute("PRAGMA user_version = 10")
        con.commit()
        con.close()
    acquired = cur._acquire_run_lock(lock, "harvest")
    writer = sqlite3.connect(str(db_path), timeout=1.0)
    try:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("INSERT INTO harvest_meta (key, value) "
                       "VALUES ('aud_probe', 'live-writer') "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value")
    except sqlite3.OperationalError as exc:
        print(f"[{label}] writer could not begin:", exc)
    try:
        p = subprocess.run([sys.executable, str(SCRIPT), "--config", str(cfg),
                            "--list-requests"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=str(ROOT), timeout=120)
        print(f"[{label}] lock_acquired={acquired}")
        print(f"[{label}] --list-requests rc={p.returncode} "
              f"out={(p.stdout or '').strip().splitlines()[-1:] or ['']}"
              f" err={(p.stderr or '').strip().splitlines()[-1:] or ['']}")
    finally:
        try:
            writer.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        writer.close()
        if acquired:
            cur._release_run_lock(lock)
    con = sqlite3.connect(str(db_path))
    try:
        uv = con.execute("PRAGMA user_version").fetchone()[0]
        integ = con.execute("PRAGMA integrity_check").fetchone()[0]
        cols = len(con.execute("PRAGMA table_info(request_tombstones)").fetchall())
    finally:
        con.close()
    print(f"[{label}] after: user_version={uv} integrity={integ} tombstone_cols={cols}")


probe("ALREADY-v11", TMP / "v11.db")
probe("PRE-v11", TMP / "v10.db")
print("tmp:", TMP)
