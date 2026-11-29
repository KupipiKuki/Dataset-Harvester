"""Orchestrator verification battery for R-16 (iteration 1).

Reproducible, non-interactive capture of every gate command. Writes one raw log
per command under ``qa_qc/reports/logs/`` and prints a manifest with sha256 of
each log so the summary report can pin them.

Rules honoured:
  * raw output is written verbatim (no editing, no trimming);
  * UTF-8, LF only (CR count must stay 0);
  * every log starts with command / exit code / cwd / UTC timestamp headers;
  * nothing under tests/ or the module is touched.

Run from anywhere:  python qa_qc/reports/R-16_iter1_orchestrator_battery.py
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LOGDIR = os.path.join(HERE, "logs")
BASE_COMMIT = "c652532"

PY = sys.executable

# (slug, argv, note)
COMMANDS = [
    ("01_pytest", [PY, "-m", "pytest", "tests", "-q"], "full suite, plain run"),
    ("02_pyflakes", [PY, "-m", "pyflakes", "gemma_dataset_harvester.py", "tests",
                     "qa_qc/probe_findings.py"], "CI lint scope only"),
    ("03_probes_default", [PY, "qa_qc/probe_findings.py"],
     "audit-era semantics; exit 1 is the EXPECTED post-fix state"),
    ("04_probes_sentinel", [PY, "qa_qc/probe_findings.py", "--expect-fixed"],
     "the only CI-safe probe mode"),
    ("05_help", [PY, "gemma_dataset_harvester.py", "--help"], "CLI surface"),
    ("06_scope", ["git", "status", "--porcelain"], "working-tree scope vs HEAD"),
    ("07_diff_stat_base", ["git", "diff", "--stat", BASE_COMMIT],
     "cumulative stat vs the R-16 base commit (includes workflow commits)"),
    ("08_diff_stat_head", ["git", "diff", "--stat"],
     "R-16 change set only (uncommitted vs HEAD)"),
    ("09_coverage_run", [PY, "-m", "coverage", "run",
                         "--source=gemma_dataset_harvester", "-m", "pytest", "tests", "-q"],
     "second suite run under the coverage tracer"),
    ("10_coverage_report", [PY, "-m", "coverage", "report", "-m"], "missing lines"),
]


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    os.makedirs(LOGDIR, exist_ok=True)
    utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    env = {
        "utc": utc,
        "python": sys.version.split()[0],
        "executable": PY,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cwd": ROOT,
        "base_commit": BASE_COMMIT,
    }
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip()
    env["head"] = head
    print(json.dumps({"environment": env}, indent=2))

    manifest = []
    for slug, argv, note in COMMANDS:
        started = time.perf_counter()
        proc = subprocess.run(argv, cwd=ROOT, capture_output=True)
        elapsed = time.perf_counter() - started
        out = proc.stdout.decode("utf-8", "replace")
        err = proc.stderr.decode("utf-8", "replace")
        body = out + (("\n--- stderr ---\n" + err) if err.strip() else "")
        # Windows child processes emit CRLF; normalise so the repo EOL gate
        # (CR = 0) holds for the log itself. Content is otherwise untouched.
        body = body.replace("\r\n", "\n").replace("\r", "\n")
        header = (
            f"# command: {' '.join(argv)}\n"
            f"# exit: {proc.returncode}\n"
            f"# cwd: {ROOT}\n"
            f"# utc: {utc}\n"
            f"# elapsed_s: {elapsed:.2f}\n"
            f"# eol: normalized to LF (captured output may emit CRLF)\n"
            f"# note: {note}\n"
            "# --- raw output below, unedited ---\n"
        )
        path = os.path.join(LOGDIR, f"R-16_iter1_{slug}.log")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(header + body)
        manifest.append({
            "log": os.path.relpath(path, ROOT).replace("\\", "/"),
            "command": " ".join(argv),
            "exit": proc.returncode,
            "elapsed_s": round(elapsed, 2),
            "sha256": _sha256(path),
            "note": note,
        })
        print(f"{slug:<22} exit={proc.returncode:<3} {elapsed:6.2f}s  {manifest[-1]['sha256'][:16]}")

    with open(os.path.join(LOGDIR, "R-16_iter1_manifest.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump({"environment": env, "logs": manifest}, fh, indent=2)
        fh.write("\n")
    print("\nMANIFEST ->", os.path.relpath(os.path.join(LOGDIR, "R-16_iter1_manifest.json"), ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
