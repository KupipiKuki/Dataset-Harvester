"""AUDITOR TOMB-1 evidence probe (iterations 1-2). Read-only w.r.t. the repo:
every DB/config lives under a temp dir; the checkout's harvester_state.db and
harvested_datasets/ are never opened. Run from the repo root:
    python qa_qc/reports/_aud_tomb1_probe.py
"""
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "gemma_dataset_harvester.py"
TMP = Path(tempfile.mkdtemp(prefix="tomb1-aud-",
                            dir=r"C:\Users\jmc53\AppData\Local\Temp\opencode"))
TMPDB = TMP / "state.db"
CFG = TMP / "cfg.yaml"


def write_cfg(cfg_path: Path, db_path: Path, out: Path) -> Path:
    cfg_path.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  physics:\n    search_query: "p code"\n    modality: "text"\n',
        encoding="utf-8")
    return cfg_path


write_cfg(CFG, TMPDB, TMP / "out")


def cli(*args, cfg=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--config", str(cfg or CFG), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT))


def rows():
    con = sqlite3.connect(str(TMPDB))
    try:
        return con.execute(
            "SELECT request_id, opened_at FROM request_tombstones ORDER BY 1"
        ).fetchall()
    finally:
        con.close()


print("== 1. open / reopen / list / clear / clear-absent (fresh DB) ==")
for a in (("--open-request", "REQ-2026-12-11-001"),
          ("--open-request", "REQ-2026-12-11-001"),
          ("--list-requests",),
          ("--clear-request", "REQ-2026-12-11-001"),
          ("--clear-request", "REQ-2026-12-11-001")):
    p = cli(*a)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    print(f"  {a} rc={p.returncode} | {tail}")
print("  rows after:", rows())
con = sqlite3.connect(str(TMPDB))
print("  user_version:", con.execute("PRAGMA user_version").fetchone()[0])
print("  table_info:", con.execute("PRAGMA table_info(request_tombstones)").fetchall())
con.close()

print("\n== 2. trailing-newline id accepted; is plain-id clear able to forget it? ==")
p = cli("--open-request", "REQ-2026-12-11-002\n")
print("  open 'REQ-2026-12-11-002\\n' rc=", p.returncode, "rows=", rows())
p = cli("--clear-request", "REQ-2026-12-11-002")
print("  plain clear rc=", p.returncode,
      (p.stdout.strip().splitlines() or [""])[-1], "rows=", rows())
p = cli("--clear-request", "REQ-2026-12-11-002\n")
print("  newline clear rc=", p.returncode, "rows=", rows())

print("\n== 3. malformed ids create no DB file ==")
for bad in ("", "REQ-26-12-11-001", "REQ-2026-12-11-001 "):
    d = TMP / ("m%d" % abs(hash(bad)))
    d.mkdir(exist_ok=True)
    dbq, cfgq = d / "s.db", d / "c.yaml"
    write_cfg(cfgq, dbq, d / "out")
    p = cli("--open-request", bad, cfg=cfgq)
    print("  ", repr(bad), "rc=", p.returncode, "db_created=", dbq.exists(),
          "last_stderr=", (p.stderr.strip().splitlines() or [""])[-1])

print("\n== 4. --list-requests combined with a harvest-only flag (--workers 1) ==")
p = cli("--list-requests", "--workers", "1")
print("  rc=", p.returncode, "out_tail=", p.stdout.strip().splitlines()[-2:],
      "err_tail=", p.stderr.strip().splitlines()[-3:])

print("\n== 5. open+clear in one invocation (help says 'combine with nothing else') ==")
p = cli("--open-request", "REQ-2026-12-11-007",
        "--clear-request", "REQ-2026-12-11-008")
print("  rc=", p.returncode, "rows=", [r[0] for r in rows()])
if rows():
    cli("--clear-request", "REQ-2026-12-11-007")

print("\n== 6. --open-request combined with --defer-source (privileged mutation) ==")
p = cli("--open-request", "REQ-2026-12-11-009", "--defer-source", "org/x")
print("  rc=", p.returncode, "err_tail=", p.stderr.strip().splitlines()[-4:])
print("  rows=", [r[0] for r in rows()])

print("\n== 7. absolute-idempotency guard effectiveness: does a synthetic triple-open test exist? ==")
src = (ROOT / "tests" / "test_request_tombstone.py").read_text(encoding="utf-8")
print("  test file mentions IntegrityError:", "IntegrityError" in src)
print("  test file mentions ImportError:", "ImportError" in src)

print("\nfinal rows:", rows())
print("tmp:", TMP)
