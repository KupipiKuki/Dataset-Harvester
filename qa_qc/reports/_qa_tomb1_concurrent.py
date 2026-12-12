#!/usr/bin/env python3
"""QAQC item 6 (extended): concurrent-writer probe for --list-requests AND
the module's pre-existing read-only lever --list-deadletters (precedent
comparison), on a PRE-V11 DB and an ALREADY-V11 DB, with a second connection
holding an OPEN WRITE transaction."""
from __future__ import annotations

import importlib.util
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "gemma_dataset_harvester.py"
TMP = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "tomb1-qaqc"
TMP.mkdir(parents=True, exist_ok=True)


def yaml_cfg(root, name, out_root, db_path) -> Path:
    p = root / f"cfg_{name}.yaml"
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  physics:\n    search_query: "physics code"\n'
        '    modality: "text"\n', encoding="utf-8")
    return p


def base_module():
    src = subprocess.run(["git", "show", "1433e05:gemma_dataset_harvester.py"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
    d = TMP / "basemod2"; d.mkdir(parents=True, exist_ok=True)
    f = d / "base_gh2.py"; f.write_text(src, encoding="utf-8", newline="")
    spec = importlib.util.spec_from_file_location("base_gh2", f)
    mod = importlib.util.module_from_spec(spec); sys.modules["base_gh2"] = mod
    spec.loader.exec_module(mod)
    return mod


def run_case(label, lever_args, make_v10):
    d = TMP / ("cw_" + label.replace(" ", "_")); shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    db_path = d / "state.db"
    if make_v10:
        b = base_module()
        db = b.HarvesterStateDB(str(db_path)); db.close()
    else:
        sys.path.insert(0, str(ROOT))
        import gemma_dataset_harvester as gh
        db = gh.HarvesterStateDB(str(db_path)); db.close()
    uv = sqlite3.connect(str(db_path)).execute("PRAGMA user_version").fetchone()[0]
    cfg = yaml_cfg(d, "cw", d / "out", db_path)
    holder = sqlite3.connect(str(db_path), isolation_level=None)
    holder.execute("BEGIN IMMEDIATE")
    holder.execute(
        "INSERT OR REPLACE INTO harvested_datasets VALUES "
        "('org/writer','physics','downloads','shaW','2026-01-01','mit',"
        "'HARVESTED',1,0,NULL,1,NULL,'2026-01-01T00:00:00+00:00')")
    print(f"\n--- {label} | lever {' '.join(lever_args)} | db user_version={uv}")
    t0 = time.time()
    try:
        pr = subprocess.run([sys.executable, str(SCRIPT), "--config", str(cfg), *lever_args],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", cwd=str(ROOT), timeout=180)
        dt = time.time() - t0
        print(f"  rc={pr.returncode} elapsed={dt:.1f}s")
        if pr.stdout.strip():
            print("  stdout:", pr.stdout.strip()[:300])
        err = pr.stderr.strip().splitlines()
        if err:
            print("  stderr last 3 lines:")
            for l in err[-3:]:
                print("     ", l[:200])
        else:
            print("  stderr: <empty>")
    except subprocess.TimeoutExpired:
        print(f"  HUNG (>180s) <-- FAIL")
    holder.execute("ROLLBACK"); holder.close()
    uv2 = sqlite3.connect(str(db_path)).execute("PRAGMA user_version").fetchone()[0]
    cols = sqlite3.connect(str(db_path)).execute(
        "PRAGMA table_info(request_tombstones)").fetchall()
    integ = sqlite3.connect(str(db_path)).execute("PRAGMA integrity_check").fetchone()[0]
    print(f"  after: user_version={uv2} tombstone_cols={len(cols)} integrity={integ}")
    print("  corruption:", "YES <-- FAIL" if integ != "ok" else "no",
          "| torn migration:", "YES <-- FAIL" if (uv2 != uv and len(cols) == 0) else "no")


if __name__ == "__main__":
    for make_v10 in (True, False):
        tag = "PRE-V11" if make_v10 else "ALREADY-V11"
        run_case(f"{tag} --list-requests", ["--list-requests"], make_v10)
        run_case(f"{tag} --list-deadletters (precedent lever)", ["--list-deadletters"], make_v10)
