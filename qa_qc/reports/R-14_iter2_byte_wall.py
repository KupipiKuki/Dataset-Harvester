"""
R-14 iteration-2 QAQC — byte-identity wall / EOL / scope.

Checks
  1. Every FROZEN path (the 15 tracked test files + tests/conftest.py +
     categories.yaml + requirements.txt + the probe file + README.md +
     AUDIT_REPORT.md + REMEDIATION_PLAN.md + the planning reference)
     is byte-identical to its HEAD blob (git hash-object of the worktree
     file == the HEAD blob's sha1), i.e. an EMPTY diff vs HEAD.
  2. The two task-touched files carry ZERO CR bytes (pure LF) and
     `git hash-object <file>` == sha1 of the LF-normalized blob.
  3. git status / numstat scope.
  4. git worktree list (scratch worktrees pruned) + stash list (empty).
"""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

FROZEN = [
    "tests/conftest.py",
    "tests/test_harvester.py",
    "tests/test_remediation_r1.py",
    "tests/test_remediation_r2.py",
    "tests/test_remediation_r3.py",
    "tests/test_remediation_r4.py",
    "tests/test_remediation_r5.py",
    "tests/test_remediation_r6.py",
    "tests/test_remediation_r7.py",
    "tests/test_remediation_r8.py",
    "tests/test_remediation_r9.py",
    "tests/test_remediation_r10.py",
    "tests/test_remediation_r11.py",
    "tests/test_remediation_r12.py",
    "tests/test_remediation_r13.py",
    "tests/test_remediation_r15.py",
    "categories.yaml",
    "requirements.txt",
    "qa_qc/probe_findings.py",
    "README.md",
    "AUDIT_REPORT.md",
    "REMEDIATION_PLAN.md",
    "Dataset_Harvester_planning reference.md",
]
TOUCHED = ["gemma_dataset_harvester.py", "tests/test_remediation_r14.py"]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(REPO),
                          capture_output=True).stdout.decode("utf-8", "replace")


def blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def main() -> int:
    ok = True
    print("HEAD:", git("rev-parse", "HEAD").strip())
    print("")
    print("== 1. FROZEN PATHS: byte-identical to HEAD? ==")
    for rel in FROZEN:
        p = REPO / rel
        if not p.exists():
            print(f"  MISSING {rel}")
            ok = False
            continue
        raw = p.read_bytes()
        head_blob = subprocess.run(["git", "cat-file", "-p", f"HEAD:{rel}"],
                                   cwd=str(REPO), capture_output=True).stdout
        same = raw == head_blob
        modified = bool(git("status", "--porcelain=v1", "--", rel).strip())
        cr = raw.count(b"\r")
        flag = "OK " if same and not modified else "*** DIFFERS ***"
        if not (same and not modified):
            ok = False
        print(f"  {flag} {rel:<45} bytes={len(raw):<8} CR={cr:<4} "
              f"identical_to_HEAD={same} git_says_modified={modified}")
    print("")

    print("== 2. TASK-TOUCHED FILES: EOL + blob hash ==")
    for rel in TOUCHED:
        p = REPO / rel
        raw = p.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        ho = git("hash-object", rel).strip()
        try:
            head_blob = subprocess.run(["git", "cat-file", "-p", f"HEAD:{rel}"],
                                       cwd=str(REPO), capture_output=True).stdout
            head_note = f"HEAD blob CR={head_blob.count(b'\r')}"
        except Exception:
            head_note = "HEAD blob n/a (new file)"
        good = raw.count(b"\r") == 0 and ho == blob_sha(lf)
        if not good:
            ok = False
        print(f"  {'OK ' if good else '*** BAD ***'} {rel}")
        print(f"      worktree bytes={len(raw)} CR={raw.count(b'\r')} LF={raw.count(b'\n')}")
        print(f"      git hash-object = {ho}")
        print(f"      sha1(LF blob)   = {blob_sha(lf)}")
        print(f"      hash-object == LF blob: {ho == blob_sha(lf)}   ({head_note})")
    print("")

    print("== 3. scope ==")
    print("  git diff --name-only:")
    print("   ", git("diff", "--name-only").strip() or "(none)")
    print("  git diff --numstat:")
    print("   ", git("diff", "--numstat").strip() or "(none)")
    print("  git status --porcelain (non-qa_qc-reports entries):")
    for ln in git("status", "--porcelain=v1", "--untracked-files=all").splitlines():
        if "qa_qc/reports/" not in ln:
            print("   ", ln)
    print("")

    print("== 4. worktrees / stash ==")
    print("  worktrees:", " | ".join(
        l.strip() for l in git("worktree", "list").splitlines()))
    print("  stash:", git("stash", "list").strip() or "(empty)")
    print("")

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
