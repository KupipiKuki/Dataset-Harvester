#!/usr/bin/env python3
"""QAQC R14-FLAKE-1 iter1 — raw-byte command logger (evidence helper).

Usage: python R14-FLAKE-1_iter1_runlog.py <logfile> <note> <cwd> <cmd> [args...]

Runs the command with subprocess (no PowerShell re-encoding), writes a fixed
header (command, exit, cwd, utc, elapsed_s, note) then the untouched output
with CRLF normalized to LF and encoded UTF-8, so the log satisfies the
qa_qc/reports evidence convention (UTF-8, LF only).
"""
from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    logfile, note, cwd = sys.argv[1], sys.argv[2], sys.argv[3]
    cmd = sys.argv[4:]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True)
    elapsed = time.perf_counter() - t0
    out = (proc.stdout + (b"\n--- stderr ---\n" + proc.stderr if proc.stderr else b""))
    text = out.replace(b"\r\n", b"\n").replace(b"\r", b"\n").decode("utf-8", errors="replace")
    header = (
        f"# command: {' '.join(cmd)}\n"
        f"# exit: {proc.returncode}\n"
        f"# cwd: {cwd}\n"
        f"# utc: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
        f"# elapsed_s: {elapsed:.2f}\n"
        f"# note: {note}\n"
        "# --- raw output below, unedited (CRLF normalized to LF) ---\n"
    )
    Path(logfile).write_text(header + text, encoding="utf-8", newline="\n")
    print(f"exit={proc.returncode} elapsed={elapsed:.2f}s log={logfile}")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
