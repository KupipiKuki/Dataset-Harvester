"""ID-LOCKSTEP-1 QAQC independent CLI probe (read-only w.r.t. the checkout).

Writes ONLY under a private temp dir. Never touches the checkout's
harvested_datasets/ or harvester_state.db. Proves, by real subprocess:
  1. a trailing-newline request id is REJECTED (rc 1) and creates NO db/lock;
  2. the plain id is accepted (rc 0) and opens exactly one row;
  3. a newline id can NEVER become a second/distinct row (hazard closed);
  4. whitespace / embedded-newline shapes are rejected the same way;
  5. clearing the plain id empties the table (nothing stranded).

Usage: python qa_qc/reports/ID-LOCKSTEP-1_iter1_qaqc_probe.py
"""

from __future__ import annotations

import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "gemma_dataset_harvester.py"

PLAIN = "REQ-2026-12-12-001"
NEWLINE = PLAIN + "\n"

REJECT_SHAPES = [
    ("trailing-newline", NEWLINE),
    ("trailing-double-newline", PLAIN + "\n\n"),
    ("trailing-crlf", PLAIN + "\r\n"),
    ("trailing-space", PLAIN + " "),
    ("trailing-tab", PLAIN + "\t"),
    ("leading-space", " " + PLAIN),
    ("leading-tab", "\t" + PLAIN),
    ("leading-newline", "\n" + PLAIN),
    ("embedded-newline-1", "REQ-2026-\n12-12-001"),
    ("embedded-newline-2", "REQ-\n2026-12-12-001"),
]

failures: list[str] = []


def check(label: str, cond: bool, detail: str = "") -> None:
    status = "OK  " if cond else "FAIL"
    print(f"[{status}] {label}{(' :: ' + detail) if detail else ''}")
    if not cond:
        failures.append(label)


def write_cfg(root: Path, name: str, db_path: Path, out_root: Path) -> Path:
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
        encoding="utf-8",
    )
    return p


def cli(cfg: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--config", str(cfg), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(REPO),
    )


def rows(db_path: Path) -> list[tuple]:
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute(
            "SELECT request_id, opened_at FROM request_tombstones ORDER BY request_id"
        ).fetchall()
    finally:
        conn.close()


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="idlock_qaqc_probe_"))
    print(f"tmp dir: {tmp}")
    try:
        # ---- 1. newline id rejected BEFORE any work (no db, no lock) -------
        db1 = tmp / "state-nl.db"
        cfg1 = write_cfg(tmp, "nl", db1, tmp / "out-nl")
        r = cli(cfg1, "--open-request", NEWLINE)
        check("open-newline rc==1", r.returncode == 1, f"rc={r.returncode}")
        check(
            "open-newline stderr names the rejection",
            "is not a valid request id" in (r.stderr or ""),
            repr((r.stderr or "").strip().splitlines()[:1]),
        )
        check("open-newline created NO db", not db1.exists())
        check("open-newline created NO lock", not db1.with_name(db1.name + ".lock").exists())
        r = cli(cfg1, "--clear-request", NEWLINE)
        check("clear-newline rc==1", r.returncode == 1, f"rc={r.returncode}")
        check("clear-newline created NO db", not db1.exists())
        check(
            "clear-newline created NO lock",
            not db1.with_name(db1.name + ".lock").exists(),
        )

        # ---- 2. plain id accepted, exactly one row ------------------------
        db2 = tmp / "state-plain.db"
        cfg2 = write_cfg(tmp, "plain", db2, tmp / "out-plain")
        r = cli(cfg2, "--open-request", PLAIN)
        check("open-plain rc==0", r.returncode == 0, f"rc={r.returncode}")
        check("open-plain created the db", db2.exists())
        rrows = rows(db2)
        check("open-plain -> exactly one row", len(rrows) == 1, str(rrows))
        check(
            "open-plain row id is the PLAIN id (no newline suffix)",
            rrows and rrows[0][0] == PLAIN,
            str(rrows),
        )

        # ---- 3. hazard closed: a newline id cannot add a second row ------
        r = cli(cfg2, "--open-request", NEWLINE)
        check("re-open-newline rc==1", r.returncode == 1, f"rc={r.returncode}")
        check("re-open-newline added NO row", rows(db2) == rrows, str(rows(db2)))
        r = cli(cfg2, "--clear-request", NEWLINE)
        check("clear-newline rc==1", r.returncode == 1, f"rc={r.returncode}")
        check("clear-newline removed NO row", rows(db2) == rrows, str(rows(db2)))
        r = cli(cfg2, "--list-requests")
        check("list-requests rc==0", r.returncode == 0, f"rc={r.returncode}")
        listed = [
            ln.strip()
            for ln in (r.stdout or "").splitlines()
            if ln.strip().startswith("REQUEST ")
        ]
        check(
            "list-requests shows exactly ONE request line",
            len(listed) == 1,
            repr(listed),
        )
        check(
            "list-requests shows the PLAIN id (no newline suffix)",
            listed and listed[0].split()[1] == PLAIN,
            repr(listed),
        )
        check(
            "list-requests header count == 1",
            "OPEN REQUESTS (1)" in (r.stdout or ""),
            repr((r.stdout or "").splitlines()[:1]),
        )

        # ---- 4. every padded / embedded-newline shape rejected -----------
        for idx, (label, bad) in enumerate(REJECT_SHAPES):
            d = tmp / f"state-shape-{idx}.db"
            c = write_cfg(tmp, f"shape{idx}", d, tmp / f"out-shape-{idx}")
            rr = cli(c, "--open-request", bad)
            check(
                f"shape[{label}] rejected rc==1",
                rr.returncode == 1,
                f"rc={rr.returncode}",
            )
            check(f"shape[{label}] NO db", not d.exists())
            check(
                f"shape[{label}] NO lock",
                not d.with_name(d.name + ".lock").exists(),
            )

        # ---- 5. clearing the plain id empties the table -------------------
        r = cli(cfg2, "--clear-request", PLAIN)
        check("clear-plain rc==0", r.returncode == 0, f"rc={r.returncode}")
        check("clear-plain -> table EMPTY (nothing stranded)", rows(db2) == [], str(rows(db2)))

        # ---- 6. the checkout's own state was never touched ----------------
        checkout_db = REPO / "harvester_state.db"
        print(
            "checkout harvester_state.db exists:",
            checkout_db.exists(),
            "mtime:",
            checkout_db.stat().st_mtime if checkout_db.exists() else None,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"tmp removed: {not tmp.exists()}")

    print()
    if failures:
        print(f"PROBE RESULT: FAIL ({len(failures)} check(s)): {failures}")
        return 1
    print("PROBE RESULT: PASS (all checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
