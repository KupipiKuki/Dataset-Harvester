#!/usr/bin/env python3
"""Materialise the iteration-1 state of the two edited test files into a
throwaway git worktree (never the checkout) so the F1 acceptance test can be
falsified: (a) necessity of the prose fix, (b) the new test file against the
pre-TOMB-1 base.
"""
import os
import shutil
import subprocess
import sys

SRC = r"C:\Git\Dataset Harvester"
WT = sys.argv[1]

ED = "tests/test_exclusion_durability.py"
DS = "tests/test_defer_source.py"

ED_OLD = (b'    """Criterion 7: HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION\n'
          b'    stays 10 (HARDEN-1/2 add no table \xe2\x80\x94 HARDEN-1 reads the two v9/v10\n'
          b'    ledgers, HARDEN-2 reorders the deferral writes and recovers the\n'
          b'    deferred_sources row from orphan provenance)."""\n')
ED_NEW = (b'    """Criterion 7: HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is\n'
          b'    11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table \xe2\x80\x94\n'
          b'    HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral\n'
          b'    writes and recovers the deferred_sources row from orphan provenance)."""\n')
DS_OLD = (b'9. SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here (the version\n'
          b'   literal moves with every bump; schema stays 10 through HARDEN-1/2).\n')
DS_NEW = (b'9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the version\n'
          b'   literal moves with every bump; the schema moved 10 to 11 at TOMB-1).\n')

for rel, old, new in ((ED, ED_OLD, ED_NEW), (DS, DS_OLD, DS_NEW)):
    dst = os.path.join(WT, rel.replace("/", os.sep))
    with open(dst, "rb") as fh:
        data = fh.read()
    # the base blob carries the OLD prose; the iteration-1 state is the base
    # prose + the iteration-1 assertion pins.  Take the CURRENT working-copy
    # file from the checkout and revert only the prose block.
    with open(os.path.join(SRC, rel.replace("/", os.sep)), "rb") as fh:
        cur = fh.read()
    recon = cur.replace(new, old)
    assert recon != cur and old in recon, rel
    with open(dst, "wb") as fh:
        fh.write(recon)
    print(f"[reconstructed iteration-1 state written] {rel}")

# the other nine modified task files are byte-identical between iteration 1
# and iteration 2 -> copy them so the worktree carries the FULL iteration-1 state
OTHERS = ["README.md", "gemma_dataset_harvester.py",
          "tests/test_duplicate_report.py", "tests/test_remediation_near2.py",
          "tests/test_remediation_r13.py", "tests/test_remediation_r15.py",
          "tests/test_remediation_r16.py", "tests/test_remediation_r6.py",
          "tests/test_retire_source.py"]
for rel in OTHERS:
    shutil.copyfile(os.path.join(SRC, rel.replace("/", os.sep)),
                    os.path.join(WT, rel.replace("/", os.sep)))
print(f"[copied] {len(OTHERS)} unchanged task files (full iteration-1 state)")

# copy the new test file so the pre-fix base can be falsified against it
shutil.copyfile(os.path.join(SRC, "tests", "test_request_tombstone.py"),
                os.path.join(WT, "tests", "test_request_tombstone.py"))
print("[copied] tests/test_request_tombstone.py")

print("\n=== F1 acceptance grep AT THE RECONSTRUCTED ITERATION-1 STATE ===")
p = subprocess.run(["git", "grep", "-n", "live14", "tests/"], cwd=WT,
                   capture_output=True, text=True)
print(p.stdout.strip())
print(f"(grep exit {p.returncode}; hits = {len(p.stdout.strip().splitlines())})")

print("\n=== stale-prose sweep AT THE RECONSTRUCTED ITERATION-1 STATE ===")
p = subprocess.run(["git", "grep", "-n", "-E",
                    r"SCHEMA_VERSION (10|stays)|stays 10|is the live|user_version.{0,3}10\b",
                    "tests/"], cwd=WT, capture_output=True, text=True)
print(p.stdout.strip() or "(no hits)")
print(f"(sweep exit {p.returncode})")
