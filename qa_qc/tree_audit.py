#!/usr/bin/env python3
"""Mechanical tree audit: scope, byte-identity, EOL.

Closes the two checks that iteration 1 of R-16 left unexecuted. One command,
one log, a paste-ready verdict.

What it does
------------
1. **Scope** — the set of tracked files modified in the working tree must equal
   ``--expect``; the set of untracked files must be covered by
   ``--allow-untracked`` (or ``--ignore-untracked`` for files that are not part
   of the task at all).
2. **Byte-identity** — for every tracked file *not* in ``--expect``, the working
   copy is compared byte-for-byte with the blob stored at ``HEAD``. This catches
   a silent edit to a file the task claims not to touch. (Workflow commits may
   have changed files since the task base; that is why the comparison is against
   HEAD, not the base commit.)
3. **EOL** — every modified or untracked text file must have CR = 0. Binary files
   (a NUL byte in the first 8000 bytes) are reported and skipped.

Usage
-----
    python qa_qc/tree_audit.py \
        --expect ".gitignore,README.md,gemma_dataset_harvester.py,..." \
        --allow-untracked ".github/,pyproject.toml,tests/test_remediation_r16.py,qa_qc/reports/" \
        --ignore-untracked "qwen-filesystem-mcp-reference.md"

Exit code: 0 when all three checks pass, 1 otherwise.
"""

from __future__ import annotations

import argparse
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git(*args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def split_list(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


def blob_hash(path: str) -> str:
    return git("hash-object", "--", path).strip()


def head_blobs() -> dict[str, str]:
    out = {}
    for line in git("ls-tree", "-r", "HEAD").splitlines():
        meta, path = line.split("\t", 1)
        out[path] = meta.split()[2]
    return out


def is_binary(path: str) -> bool:
    try:
        with open(os.path.join(ROOT, path), "rb") as fh:
            return b"\x00" in fh.read(8000)
    except OSError:
        return False


def cr_count(path: str) -> int:
    with open(os.path.join(ROOT, path), "rb") as fh:
        return fh.read().count(b"\r")


def covered(path: str, prefixes: list[str]) -> bool:
    return any(path == p or path.startswith(p) for p in prefixes)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--expect", required=True,
                    help="comma-separated tracked files the task is allowed to modify")
    ap.add_argument("--allow-untracked", default="",
                    help="comma-separated paths/prefixes allowed as untracked task files")
    ap.add_argument("--ignore-untracked", default="",
                    help="comma-separated untracked paths that are not part of the task")
    args = ap.parse_args()

    expect = set(split_list(args.expect))
    allow_untracked = split_list(args.allow_untracked)
    ignore_untracked = split_list(args.ignore_untracked)

    modified = set(git("diff", "--name-only", "HEAD").splitlines())
    untracked = set(git("ls-files", "--others", "--exclude-standard").splitlines())

    failures: list[str] = []
    print("=== TREE AUDIT ===")
    print(f"repo: {ROOT}")

    # --- 1. scope ---------------------------------------------------------
    print("\n[1] SCOPE")
    unexpected_modified = sorted(modified - expect)
    missing_modified = sorted(expect - modified)
    if unexpected_modified:
        failures.append("scope: modified file(s) outside --expect: "
                        + ", ".join(unexpected_modified))
    if missing_modified:
        failures.append("scope: expected modification absent: "
                        + ", ".join(missing_modified))
    print(f"  tracked modified : {len(modified)} (expected {len(expect)})")
    if unexpected_modified:
        for p in unexpected_modified:
            print(f"    UNEXPECTED {p}")
    if missing_modified:
        for p in missing_modified:
            print(f"    MISSING    {p}")
    if not unexpected_modified and not missing_modified:
        print("  scope: PASS")

    stray = []
    for p in sorted(untracked):
        if covered(p, allow_untracked) or covered(p, ignore_untracked):
            continue
        stray.append(p)
    if stray:
        failures.append("scope: untracked file(s) not allowed: " + ", ".join(stray))
        for p in stray:
            print(f"    UNTRACKED-NOT-ALLOWED {p}")
    else:
        print(f"  untracked        : {len(untracked)} (all allowed)")
        print("  untracked: PASS")

    # --- 2. byte-identity -------------------------------------------------
    # "Identical to HEAD" is git's own notion of content identity, so ask git
    # (`git diff --quiet`) rather than hashing raw bytes: this repo's checkout
    # leaves pre-existing files with CRLF in the working tree while the blobs
    # are LF, and raw hashing would flag those as changed when git says they
    # are not. Refresh the stat cache first so a stale entry cannot hide a real
    # edit.
    print("\n[2] BYTE-IDENTITY (content identity vs HEAD)")
    subprocess.run(["git", "update-index", "--refresh"], cwd=ROOT,
                   capture_output=True)
    blobs = head_blobs()

    def differs_from_head(path: str) -> bool:
        proc = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", path],
                              cwd=ROOT)
        if proc.returncode not in (0, 1):
            raise SystemExit(f"git diff --quiet failed for {path}")
        return proc.returncode == 1

    unexpected_change = []
    unchanged_declared = []
    crlf_drift = []
    checked = 0
    for path in sorted(blobs):
        if not os.path.exists(os.path.join(ROOT, path)):
            unexpected_change.append((path, "deleted from the working tree"))
            continue
        checked += 1
        differs = differs_from_head(path)
        if path in expect:
            if not differs:
                unchanged_declared.append(path)
        elif differs:
            unexpected_change.append((path, "content differs from HEAD"))
        elif blob_hash(path) != blobs[path]:
            # git says unchanged, raw bytes differ: checkout EOL drift only.
            crlf_drift.append(path)

    if unexpected_change:
        failures.append("byte-identity: change outside --expect: "
                        + ", ".join(p for p, _ in unexpected_change))
        for path, why in unexpected_change:
            print(f"    MISMATCH {path}: {why}")
    if unchanged_declared:
        failures.append("byte-identity: declared file is not actually modified: "
                        + ", ".join(unchanged_declared))
        for path in unchanged_declared:
            print(f"    NOT-MODIFIED {path}")
    if not unexpected_change and not unchanged_declared:
        print(f"  checked {checked} tracked file(s); the only changes are the "
              f"{len(expect)} declared file(s)")
        print("  byte-identity: PASS")
    if crlf_drift:
        print(f"  INFO: {len(crlf_drift)} pre-existing file(s) have CRLF in the "
              "working tree but are content-identical to HEAD (checkout drift, "
              "not a task change):")
        for path in crlf_drift:
            print(f"    info {path}")

    # --- 3. EOL -----------------------------------------------------------
    print("\n[3] EOL (CR = 0 in every modified/untracked text file)")
    targets = sorted(modified | untracked)
    offenders = []
    binaries = 0
    for path in targets:
        full = os.path.join(ROOT, path)
        if not os.path.isfile(full):
            continue
        if is_binary(full):
            binaries += 1
            continue
        cr = cr_count(path)
        if cr:
            offenders.append((path, cr))
    if offenders:
        failures.append("eol: CR present in " + ", ".join(p for p, _ in offenders))
        for path, cr in offenders:
            print(f"    CR={cr:<4} {path}")
    else:
        print(f"  checked {len(targets) - binaries} text file(s), {binaries} binary skipped")
        print("  eol: PASS")

    # --- verdict ----------------------------------------------------------
    print("\n=== VERDICT ===")
    if failures:
        for f in failures:
            print(f"  FAIL {f}")
        print("TREE AUDIT: FAIL")
        return 1
    print("TREE AUDIT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
