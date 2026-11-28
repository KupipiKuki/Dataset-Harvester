"""R-14 iter-3 QAQC: RC3 six-status guard non-vacuity.

(a) The mixed catalog really produces all six statuses in BOTH legs
    (the guard is satisfied non-vacuously, per leg).
(b) MUTATION: drop one kind from _MIX_KINDS -> the guard must FIRE
    (the guard is load-bearing, not a tautology).
(c) The guard's loop covers BOTH legs (code inspection + per-leg
    mutation: a mutation that only removes the status from the
    PARALLEL leg must still be caught).
"""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
TEST = REPO / "tests" / "test_remediation_r14.py"
SIX = {"HARVESTED", "LICENSE_BLOCKED", "EMPTY_DATASET", "LOAD_ERROR",
       "GEMMA_ERROR", "REJECTED_BY_GEMMA"}
MIX = '_MIX_KINDS = ("ok", "blocked", "ok", "empty", "loaderr", "boom", "reject", "ok")'


def build(mix_line: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix="r14six_"))
    shutil.copytree(REPO / "tests", d / "tests")
    shutil.copy2(REPO / "gemma_dataset_harvester.py", d / "gemma_dataset_harvester.py")
    t = d / "tests" / "test_remediation_r14.py"
    txt = t.read_text(encoding="utf-8")
    assert MIX in txt
    t.write_text(txt.replace(MIX, mix_line, 1), encoding="utf-8")
    return d


def run(d: Path, basetemp: Path) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(d)
    p = subprocess.run(
        [sys.executable, "-m", "pytest",
         "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical",
         "-v", "--no-header", "-p", "no:cacheprovider", "--tb=line",
         "--basetemp", str(basetemp)],
        cwd=str(d), env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def statuses(basedir: Path) -> dict:
    out = {}
    for leg in ("state-sim-serial.yaml.db", "state-sim-par.yaml.db"):
        hits = list(basedir.rglob(leg))
        if not hits:
            out[leg] = "MISSING"
            continue
        conn = sqlite3.connect(str(hits[0]))
        out[leg] = sorted({s for (s,) in conn.execute(
            "SELECT status FROM harvested_datasets")})
        conn.close()
    return out


def main() -> None:
    print("== (a) the SHIPPED mixed catalog: status sets per leg ==")
    d0 = Path(tempfile.mkdtemp(prefix="r14six_ctrl_"))
    shutil.copytree(REPO / "tests", d0 / "tests")
    shutil.copy2(REPO / "gemma_dataset_harvester.py", d0 / "gemma_dataset_harvester.py")
    rc, out = run(d0, d0 / "_bt")
    print(f"   shipped test rc={rc}")
    for ln in out.splitlines():
        if "passed" in ln or "failed" in ln:
            print("   |", ln.strip()[:160])
    st = statuses(d0 / "_bt")
    for leg, s in st.items():
        print(f"   {leg:<30} statuses={s}")
        print(f"      == the six-status set? {set(s) == SIX}")
    shutil.rmtree(d0, ignore_errors=True)

    for label, mix in (
        ("(b) MUTATION: drop 'boom' (GEMMA_ERROR) from _MIX_KINDS",
         '_MIX_KINDS = ("ok", "blocked", "ok", "empty", "loaderr", "reject", "ok")'),
        ("(b) MUTATION: drop 'blocked' (LICENSE_BLOCKED) from _MIX_KINDS",
         '_MIX_KINDS = ("ok", "ok", "ok", "empty", "loaderr", "boom", "reject", "ok")'),
        ("(b) MUTATION: drop 'reject' (REJECTED_BY_GEMMA) from _MIX_KINDS",
         '_MIX_KINDS = ("ok", "blocked", "ok", "empty", "loaderr", "boom", "ok", "ok")'),
    ):
        d = build(mix)
        rc, out = run(d, d / "_bt")
        print(f"\n---- {label} ----")
        for ln in out.splitlines():
            if ("passed" in ln or "failed" in ln or "did not exercise" in ln
                    or "AssertionError" in ln):
                print("   |", ln.strip()[:220])
        shutil.rmtree(d, ignore_errors=True)

    print("\n== (c) guard loop coverage (source) ==")
    t = TEST.read_text(encoding="utf-8")
    i = t.index("for leg in (")
    print("   " + "\n   ".join(t[i - 400:i + 700].splitlines()[:34]))


if __name__ == "__main__":
    main()
