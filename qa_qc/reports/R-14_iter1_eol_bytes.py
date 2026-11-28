"""
R-14 iteration-1 QAQC — EOL / blob-hash / byte-identity wall.

Checks
  1. Every tracked path is byte-identical to HEAD (except the two expected
     surfaces: the module M and the new r14 test file ??).
  2. EOL: the two task-touched files carry ZERO CR bytes (pure LF), and
     `git hash-object <file>` equals the SHA-1 of the LF-normalized blob
     (i.e. git will store exactly the LF bytes).
  3. The probe file's worktree state is reported for the record (its CRLF
     worktree copy is PRE-EXISTING — mtime predates the R-14 session — and
     git reports it unmodified).
"""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(REPO), capture_output=True).stdout.decode("utf-8", "replace")


def blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def main() -> int:
    print("HEAD:", git("rev-parse", "HEAD").strip())
    print("")
    print("== 1. byte-identity wall (git diff --name-only vs HEAD) ==")
    print(git("diff", "--name-only").strip() or "(no tracked modifications)")
    print("untracked:")
    print(git("status", "--porcelain=v1", "--untracked-files=all").strip())
    print("")
    print("== 2. EOL + blob-hash for the task-touched files ==")
    for rel in ("gemma_dataset_harvester.py", "tests/test_remediation_r14.py"):
        p = REPO / rel
        raw = p.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        head_blob = subprocess.run(["git", "cat-file", "-p", f"HEAD:{rel}"], cwd=str(REPO),
                                   capture_output=True).stdout
        head_lf = head_blob.replace(b"\r\n", b"\n")
        ho = subprocess.run(["git", "hash-object", rel], cwd=str(REPO),
                            capture_output=True).stdout.decode().strip()
        print(f"{rel}:")
        print(f"   worktree bytes={len(raw)} CR={raw.count(b'\r')} LF={raw.count(b'\n')}")
        print(f"   HEAD blob bytes={len(head_blob)} CR={head_blob.count(b'\r')} "
              f"(HEAD LF-normalized bytes={len(head_lf)})")
        print(f"   git hash-object            = {ho}")
        print(f"   sha1(worktree raw bytes)   = {blob_sha(raw)}")
        print(f"   sha1(LF-normalized bytes)  = {blob_sha(lf)}")
        print(f"   hash-object == LF blob     : {ho == blob_sha(lf)}")
        if rel.endswith("gemma_dataset_harvester.py"):
            print(f"   HEAD blob is pure LF       : {head_blob.count(b'\r') == 0}")
            print(f"   worktree == HEAD-LF modulo the task's real edits: "
                  f"{len(raw)} vs {len(head_lf)} bytes")
    print("")
    print("== 3. probe file record ==")
    rel = "qa_qc/probe_findings.py"
    raw = (REPO / rel).read_bytes()
    head_blob = subprocess.run(["git", "cat-file", "-p", f"HEAD:{rel}"], cwd=str(REPO),
                               capture_output=True).stdout
    print(f"{rel}: worktree CR={raw.count(b'\r')} LF={raw.count(b'\n')} bytes={len(raw)}")
    print(f"{rel}: HEAD    CR={head_blob.count(b'\r')} LF={head_blob.count(b'\n')} bytes={len(head_blob)}")
    print(f"{rel}: content equal after CR strip: {head_blob == raw.replace(b'\r\n', b'\n')}")
    print(f"{rel}: git reports it modified: "
          f"{bool(git('status', '--porcelain=v1', '--', rel).strip())}")
    mtime = os.path.getmtime(REPO / rel)
    import datetime
    print(f"{rel}: worktree mtime = {datetime.datetime.fromtimestamp(mtime)}")
    mod_mtime = os.path.getmtime(REPO / "gemma_dataset_harvester.py")
    print(f"gemma_dataset_harvester.py mtime = {datetime.datetime.fromtimestamp(mod_mtime)}")
    print("")
    print("== 4. numstat scale (semantic, not whole-file) ==")
    print(git("diff", "--numstat").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
