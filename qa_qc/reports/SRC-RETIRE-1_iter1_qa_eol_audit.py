# QAQC evidence script (SRC-RETIRE-1 iter1): EOL/UTF-8 audit of the
# new/modified text files. CR must be 0 (LF-only discipline) and each
# file must decode as UTF-8. Read-only.
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FILES = [
    "gemma_dataset_harvester.py",
    "tests/test_retire_source.py",
    "tests/test_remediation_near2.py",
    "tests/test_remediation_r13.py",
    "tests/test_remediation_r15.py",
    "tests/test_remediation_r16.py",
    "tests/test_remediation_r6.py",
    "qa_qc/reports/SRC-RETIRE-1_fixture_probe.py",
    "qa_qc/reports/SRC-RETIRE-1_iter1_coder.md",
    "qa_qc/reports/SRC-RETIRE-1_iter1_orchestrator_verify.md",
]
fail = False
for rel in FILES:
    b = (REPO / rel).read_bytes()
    cr = b.count(b"\r")
    lf = b.count(b"\n")
    try:
        b.decode("utf-8")
        utf8 = True
    except UnicodeDecodeError:
        utf8 = False
    ok = cr == 0 and utf8
    fail |= not ok
    print(f"{rel}: CR={cr} LF={lf} utf8={utf8} -> {'OK' if ok else 'VIOLATION'}")
print("EOL-AUDIT", "FAIL" if fail else "OK")
raise SystemExit(1 if fail else 0)
