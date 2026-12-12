"""AUDITOR independent probe for ID-LOCKSTEP-1 (iteration 1).

Read-only with respect to both repos: this script runs the REAL harvester
CLI as a subprocess against a PRIVATE temp config/DB and inspects the
resulting sqlite file. It NEVER touches the checkout's harvested_datasets/
or harvester_state.db. It exercises the newline-id hazard (TOMB-1 finding 1)
directly: newline id must be rejected rc 1 with no DB/lock, plain id must
open, and clearing the plain id must leave nothing stranded.

Run:  python qa_qc/reports/ID-LOCKSTEP-1_iter1_audit_probe.py [<repo-root>]
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "gemma_dataset_harvester.py"

PLAIN = "REQ-2026-12-12-001"
NEWLINE = PLAIN + "\n"

SHAPES = {
    "trailing-newline": NEWLINE,
    "trailing-double-newline": PLAIN + "\n\n",
    "trailing-crlf": PLAIN + "\r\n",
    "trailing-space": PLAIN + " ",
    "trailing-tab": PLAIN + "\t",
    "leading-space": " " + PLAIN,
    "leading-tab": "\t" + PLAIN,
    "leading-newline": "\n" + PLAIN,
    "embedded-newline-1": "REQ-2026-\n12-12-001",
    "embedded-newline-2": "REQ-\n2026-12-12-001",
}

results = []


def add(ok, label, detail=""):
    results.append((ok, label, detail))
    print(f"[{'OK  ' if ok else 'FAIL'}] {label} :: {detail}")


def make_cfg(tmp: Path) -> Path:
    db = tmp / "state.db"
    p = tmp / "cfg.yaml"
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{(tmp / "out").as_posix()}"\n'
        f'  state_db: "{db.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  physics:\n    search_query: "physics code"\n'
        '    modality: "text"\n',
        encoding="utf-8",
    )
    return p


def run(cfg: Path, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--config", str(cfg), *args],
        capture_output=True, text=True,
    )


def rows(db: Path):
    import sqlite3

    if not db.exists():
        return None
    conn = sqlite3.connect(str(db))
    try:
        return conn.execute(
            "SELECT request_id, opened_at FROM request_tombstones ORDER BY request_id"
        ).fetchall()
    except sqlite3.OperationalError:
        return None
    finally:
        conn.close()


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="idlock_audit_"))
    print(f"tmp dir: {tmp}")
    try:
        cfg = make_cfg(tmp)
        db = tmp / "state.db"
        lock = tmp / "state.db.lock"

        # 1. newline id rejected, no DB/lock
        p = run(cfg, "--open-request", NEWLINE)
        add(p.returncode == 1, "open-newline rc==1", f"rc={p.returncode}")
        add("is not a valid request id" in p.stderr, "open-newline stderr names rejection",
            f"stderr_has_msg={'is not a valid request id' in p.stderr}")
        add(not db.exists(), "open-newline no DB", f"db_exists={db.exists()}")
        add(not lock.exists(), "open-newline no lock", f"lock_exists={lock.exists()}")

        # 2. clear newline rejected, no DB/lock
        p = run(cfg, "--clear-request", NEWLINE)
        add(p.returncode == 1, "clear-newline rc==1", f"rc={p.returncode}")
        add(not db.exists(), "clear-newline no DB", f"db_exists={db.exists()}")
        add(not lock.exists(), "clear-newline no lock", f"lock_exists={lock.exists()}")

        # 3. plain id opens, exactly one row
        p = run(cfg, "--open-request", PLAIN)
        add(p.returncode == 0, "open-plain rc==0", f"rc={p.returncode}")
        r = rows(db)
        add(r is not None and len(r) == 1, "open-plain exactly one row", f"rows={r}")
        add(r is not None and r[0][0] == PLAIN, "open-plain row id is plain", f"row_id={r[0][0] if r else None!r}")

        # 4. re-open newline rejected, no extra row
        p = run(cfg, "--open-request", NEWLINE)
        add(p.returncode == 1, "re-open-newline rc==1", f"rc={p.returncode}")
        r2 = rows(db)
        add(r2 == r, "re-open-newline added no row", f"rows={r2}")

        # 5. clear newline rejected, no row removed
        p = run(cfg, "--clear-request", NEWLINE)
        add(p.returncode == 1, "clear-newline-after-open rc==1", f"rc={p.returncode}")
        add(rows(db) == r, "clear-newline removed no row", f"rows={rows(db)}")

        # 6. every padding/embedded shape rejected rc 1, no DB
        for name, shape in SHAPES.items():
            sdb = tmp / f"state-{name}.db"
            scfg = tmp / f"cfg-{name}.yaml"
            scfg.write_text(Path(cfg).read_text(encoding="utf-8").replace(
                f'"{db.as_posix()}"', f'"{sdb.as_posix()}"'), encoding="utf-8")
            p = run(scfg, "--open-request", shape)
            ok = p.returncode == 1 and not sdb.exists() and "is not a valid request id" in p.stderr
            add(ok, f"shape[{name}] rejected rc1/no-db",
                f"rc={p.returncode} db={sdb.exists()}")

        # 7. clear plain empties the table - nothing stranded
        p = run(cfg, "--clear-request", PLAIN)
        add(p.returncode == 0, "clear-plain rc==0", f"rc={p.returncode}")
        add(rows(db) == [], "clear-plain table EMPTY (nothing stranded)", f"rows={rows(db)}")

        ok = all(r[0] for r in results)
        print(f"\nPROBE RESULT: {'PASS' if ok else 'FAIL'} ({sum(1 for r in results if r[0])}/{len(results)} checks)")
        return 0 if ok else 1
    finally:
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)
        print(f"tmp removed: {not tmp.exists()}")


if __name__ == "__main__":
    sys.exit(main())
