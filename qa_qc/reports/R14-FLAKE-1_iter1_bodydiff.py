#!/usr/bin/env python3
"""QAQC R14-FLAKE-1 iter1 — C2 no-loosening structural diff (evidence script).

Extracts the two target test functions from the pre-fix blob (907422f) and
the working-tree file, normalizes ONLY the leg-name renames (serial/par ->
w1/w4 and the derived variable names), and prints the unified diff. If the
only differences are docstring/comment text and the leg names, the compared
artifacts are unchanged in kind.
"""
from __future__ import annotations

import difflib
import pathlib
import subprocess

ROOT = pathlib.Path(r"O:\Data\Programming\Github\Dataset Harvester")

old = subprocess.run(
    ["git", "show", "907422f:tests/test_remediation_r14.py"],
    capture_output=True, cwd=ROOT,
).stdout.decode("utf-8").replace("\r\n", "\n")
new = (ROOT / "tests/test_remediation_r14.py").read_text(encoding="utf-8")


def extract(text: str, name: str) -> list[str]:
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("def " + name))
    end = next(
        i for i, l in enumerate(lines[start + 1:], start + 1)
        if l.startswith("def ") or l.startswith("# ---")
    )
    return lines[start:end]


RENAMES = [
    ("out_serial", "out_X"), ("out_par", "out_X"), ("out_w1", "out_X"), ("out_w4", "out_X"),
    ("stage_s", "stage_A"), ("stage_p", "stage_B"),
    ("manifest_s", "manifest_A"), ("manifest_p", "manifest_B"),
    ("db_s", "db_A"), ("db_p", "db_B"),
    ('"serial"', "TAG"), ('"par"', "TAG"), ('"w1"', "TAG"), ('"w4"', "TAG"),
    ("state-sim-serial.yaml.db", "DBX"), ("state-sim-par.yaml.db", "DBX"),
    ("state-sim-w1.yaml.db", "DBX"), ("state-sim-w4.yaml.db", "DBX"),
    ("serial and parallel", "X and X"), ("w1 and w4", "X and X"),
]


def norm(lines: list[str]) -> list[str]:
    out = []
    for l in lines:
        for a, b in RENAMES:
            l = l.replace(a, b)
        out.append(l)
    return out


for name in [
    "test_serial_vs_parallel_outputs_byte_identical",
    "test_full_seven_category_run_parallel_speedup",
]:
    a, b = extract(old, name), extract(new, name)
    print("=====", name, "old", len(a), "lines / new", len(b), "lines")
    diff = list(difflib.unified_diff(norm(a), norm(b), lineterm="", n=1))
    print("\n".join(diff) if diff else "(no structural diff after leg-name normalization)")
    print()
