"""QAQC R-5 iter1 what-if probe: does a time-based backoff on SCHEMA_INVALID
(the REMEDIATION_PLAN bullet read literally) actually break the fenced R-1/R-3
tests, as the coder claims?

Builds a scratch copy of the module with ONE added timer branch for
SCHEMA_INVALID and runs the R-1/R-3/R-5 suites against it. Repo files are only read.
"""
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRATCH = Path(__file__).resolve().parents[2] / ".." / "__r5_whatif_scratch"

OLD = '''        if stored_status in ZERO_YIELD_STATUSES:
            if attempts >= MAX_ZERO_YIELD_ATTEMPTS:
                stored_status = "YIELD_EXHAUSTED"'''
NEW = '''        if stored_status in ZERO_YIELD_STATUSES:
            if attempts >= MAX_ZERO_YIELD_ATTEMPTS:
                stored_status = "YIELD_EXHAUSTED"
            elif stored_status == "SCHEMA_INVALID":
                # WHAT-IF: plan-literal timer on SCHEMA_INVALID
                _delay = min(
                    ERROR_BACKOFF_BASE_SECONDS * (2 ** (attempts - 1)),
                    ERROR_BACKOFF_MAX_SECONDS,
                )
                next_eligible_at = (
                    datetime.now(timezone.utc) + timedelta(seconds=_delay)
                ).isoformat()'''


def main():
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    if OLD not in src:
        print("PATCH TARGET NOT FOUND — what-if could not be built")
        return 2
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    (SCRATCH / "tests").mkdir(parents=True)
    (SCRATCH / "gemma_dataset_harvester.py").write_text(src.replace(OLD, NEW, 1), encoding="utf-8")
    for name in ("test_remediation_r1.py", "test_remediation_r3.py", "test_remediation_r5.py"):
        shutil.copy(REPO / "tests" / name, SCRATCH / "tests" / name)

    print(f"scratch module: {SCRATCH / 'gemma_dataset_harvester.py'}")
    print(f"timer added for SCHEMA_INVALID: {NEW.splitlines()[-6].strip()}\n")
    for target in ("tests/test_remediation_r1.py", "tests/test_remediation_r3.py", "tests/test_remediation_r5.py"):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", target, "-q", "--no-header", "-p", "no:cacheprovider"],
            cwd=str(SCRATCH), capture_output=True, text=True,
        )
        tail = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()][-6:]
        print(f"=== {target}: exit={proc.returncode}")
        for ln in tail:
            print("   " + ln)
        print()
    shutil.rmtree(SCRATCH)
    print("scratch removed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())