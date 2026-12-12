"""EXEC-1A QAQC — capture the mandatory battery as raw logs under
qa_qc/reports/logs/ (handoffs/README.md §8.2 convention: one file per command,
verbatim output + exit code, UTF-8, LF only).
"""
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGDIR = ROOT / "qa_qc" / "reports" / "logs"
LOGDIR.mkdir(parents=True, exist_ok=True)
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")

COMMANDS = [
    ("01_pytests_full", ["python", "-m", "pytest", "tests", "-q"],
     "the full suite must pass, including the 19 new regression tests"),
    ("02_pyflakes", ["python", "-m", "pyflakes", "gemma_dataset_harvester.py", "tests",
                     "qa_qc/probe_findings.py"], "pyflakes must report zero findings"),
    ("03_probes_sentinel", ["python", "qa_qc/probe_findings.py", "--expect-fixed"],
     "sentinel: 0/13 confirmed, exit 0"),
    ("04_probes_default", ["python", "qa_qc/probe_findings.py"],
     "default probes: per-line judgement only; exit code is not a gate"),
    ("05_help", ["python", "gemma_dataset_harvester.py", "--help"],
     "CLI surface unchanged (no new flag)"),
    ("06_git_status", ["git", "status", "--porcelain"], "scope: changed paths"),
    ("07_git_diff_stat", ["git", "diff", "--stat", "d39612a"], "diff vs the base commit"),
]

for name, argv, note in COMMANDS:
    import time
    t0 = time.time()
    proc = subprocess.run(argv, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    elapsed = time.time() - t0
    path = LOGDIR / f"EXEC-1A_iter1_{STAMP}_{name}.log"
    header = (
        f"# command: {' '.join(argv)}\n"
        f"# exit: {proc.returncode}\n"
        f"# cwd: {ROOT}\n"
        f"# utc: {datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')}\n"
        f"# elapsed_s: {elapsed:.1f}\n"
        f"# note: {note}\n"
        "# --- raw output below, unedited ---\n"
    )
    body = proc.stdout
    if proc.stderr:
        body += "\n--- stderr ---\n" + proc.stderr
    path.write_text(header + body, encoding="utf-8", newline="\n")
    print(f"{path.name}  exit={proc.returncode}  elapsed={elapsed:.1f}s")
print("logs written to", LOGDIR)
