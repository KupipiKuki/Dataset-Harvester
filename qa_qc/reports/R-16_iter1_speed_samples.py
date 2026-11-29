"""Characterise the marginal R-14 speed test: N single-test samples with -s.

The ratio is only printed by the test itself, and pytest captures it on a pass.
``-s`` disables capture so every sample is recorded whether it passes or fails.

Usage:  python qa_qc/reports/R-16_iter1_speed_samples.py [N]
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LOGDIR = os.path.join(HERE, "logs")
TEST = "tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup"
PY = sys.executable


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    os.makedirs(LOGDIR, exist_ok=True)
    utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rows = []
    for i in range(1, n + 1):
        argv = [PY, "-m", "pytest", TEST, "-q", "-s"]
        proc = subprocess.run(argv, cwd=ROOT, capture_output=True)
        body = proc.stdout.decode("utf-8", "replace")
        err = proc.stderr.decode("utf-8", "replace")
        body = (body + (("\n--- stderr ---\n" + err) if err.strip() else ""))
        body = body.replace("\r\n", "\n").replace("\r", "\n")
        path = os.path.join(LOGDIR, f"R-16_iter1_11_speed_sample{i}.log")
        header = (
            f"# command: {' '.join(argv)}\n"
            f"# exit: {proc.returncode}\n"
            f"# cwd: {ROOT}\n"
            f"# utc: {utc}\n"
            f"# eol: normalized to LF (captured output may emit CRLF)\n"
            f"# note: speed-test sample {i}/{n}; -s so the ratio is visible on pass\n"
            "# --- raw output below, unedited ---\n"
        )
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(header + body)
        m = re.search(r"ratio ([0-9.]+)x", body)
        ratio = m.group(1) if m else "n/a"
        rows.append((i, proc.returncode, ratio))
        print(f"sample {i}: exit={proc.returncode} ratio={ratio}x")
    print("\nsummary: " + ", ".join(f"{r}x" for _, _, r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
