"""Probe 5: what does --open-request + --defer-source actually do? (temp only)"""
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"C:\Git\Dataset Harvester")
SCRIPT = ROOT / "gemma_dataset_harvester.py"
TMP = Path(tempfile.mkdtemp(prefix="tomb1-aud5-",
                            dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))
db = TMP / "state.db"
cfg = TMP / "cfg.yaml"
cfg.write_text(
    "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
    "  eval_holdout_ratio: 0.1\n"
    f'  output_dir: "{(TMP / "out").as_posix()}"\n'
    f'  state_db: "{db.as_posix()}"\n'
    '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
    '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
    'categories:\n  physics:\n    search_query: "p code"\n    modality: "text"\n',
    encoding="utf-8")


def snap():
    con = sqlite3.connect(str(db))
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return {t: con.execute(f'SELECT * FROM "{t}" ORDER BY 1').fetchall()
                for t in tables}
    finally:
        con.close()


before = None
p = subprocess.run(
    [sys.executable, str(SCRIPT), "--config", str(cfg), "--open-request",
     "REQ-2026-12-11-009"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=str(ROOT))
print("baseline open rc=", p.returncode)
before = snap()
p = subprocess.run(
    [sys.executable, str(SCRIPT), "--config", str(cfg), "--open-request",
     "REQ-2026-12-11-010", "--defer-source", "org/x"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=str(ROOT))
print("combined rc=", p.returncode)
print("stderr tail:", p.stderr.strip().splitlines()[-3:])
print("stdout tail:", p.stdout.strip().splitlines()[-3:])
after = snap()
print("tables changed:", [t for t in before if before[t] != after.get(t)])
print("request_tombstones before:", [r[0] for r in before.get("request_tombstones", [])])
print("request_tombstones after :", [r[0] for r in after.get("request_tombstones", [])])
print("tmp:", TMP)
