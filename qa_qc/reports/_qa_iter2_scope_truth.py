#!/usr/bin/env python3
"""TOMB-1 iteration 2 — QAQC evidence script (read-only against the repo).

Checks:
  A. Minimal scope vs the iteration-1 state (reconstructed from the BASE blobs
     + the base prose blocks) and vs the coder's reported pre-edit hashes.
  B. Truthfulness of the two reworded sentences against the module constants
     and the module's own version history.
  C. Stale-version/schema sweep over tests/ (beyond the single live14 grep).
  D. FLAG-1 consistency: defer_source:14/:476 and r16:1072-1086 unchanged.

Nothing under the checkout is written; the only writes are to a temp dir.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = "5e005ae"


def git(*args: str) -> str:
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode not in (0, 1):
        raise SystemExit(f"git {' '.join(args)} failed: {p.stderr}")
    return p.stdout


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def read(path: str) -> bytes:
    with open(os.path.join(ROOT, path), "rb") as fh:
        return fh.read()


def diff_lines(a: bytes, b: bytes, a_name: str, b_name: str) -> list[str]:
    """Unified diff between two byte blobs (LF normalised for the tool)."""
    with tempfile.TemporaryDirectory() as td:
        pa = os.path.join(td, "a")
        pb = os.path.join(td, "b")
        for p, data in ((pa, a), (pb, b)):
            with open(p, "wb") as fh:
                fh.write(data.replace(b"\r\n", b"\n"))
        out = subprocess.run(
            ["git", "diff", "--no-index", "--unified=0", "--", pa, pb],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
    txt = out.stdout.replace(pa, a_name).replace(pb, b_name)
    return txt.splitlines()


print("=" * 78)
print("A. MINIMAL SCOPE — iteration-1 state reconstruction")
print("=" * 78)

ED = "tests/test_exclusion_durability.py"
DS = "tests/test_defer_source.py"

cur_ed = read(ED)
cur_ds = read(DS)
base_ed = git("show", f"{BASE}:{ED}").replace("\r\n", "\n").encode("utf-8")
base_ds = git("show", f"{BASE}:{DS}").replace("\r\n", "\n").encode("utf-8")

# --- reconstruct the iteration-1 state: current file with the prose blocks
# --- reverted to the base blobs (iteration 1 never touched those lines).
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

for label, cur, old, new in (("ED", cur_ed, ED_OLD, ED_NEW), ("DS", cur_ds, DS_OLD, DS_NEW)):
    print(f"\n[{label}] current file contains NEW prose block : {new in cur}")
    print(f"[{label}] current file contains OLD prose block : {old in cur}")
    print(f"[{label}] BASE blob contains OLD prose block    : {old in base_ed if label == 'ED' else old in base_ds}")

recon_ed = cur_ed.replace(ED_NEW, ED_OLD)
recon_ds = cur_ds.replace(DS_NEW, DS_OLD)
print(f"\nreconstruction applied cleanly (ED): {recon_ed != cur_ed and ED_OLD in recon_ed}")
print(f"reconstruction applied cleanly (DS): {recon_ds != cur_ds and DS_OLD in recon_ds}")

CODER_PRE_EDIT = {
    ED: "654C4C837EF93134",
    DS: "A525B3707ABA066A",
}
recon = {ED: recon_ed, DS: recon_ds}
cur = {ED: cur_ed, DS: cur_ds}
print("\n-- SHA-256 (first 16) : reconstructed iteration-1 state vs current state --")
for p in (ED, DS):
    h_rec = sha(recon[p])[:16]
    h_cur = sha(cur[p])[:16]
    coder = CODER_PRE_EDIT[p]
    print(f"  {p}")
    print(f"     reconstructed(iter1) = {h_rec}   coder-reported pre-edit = {coder}   MATCH={h_rec == coder}")
    print(f"     current(iter2)       = {h_cur}")

print("\n-- diff: BASE  vs  reconstructed iteration-1 state (must be the iteration-1 diff) --")
for p in (ED, DS):
    base_p = base_ed if p == ED else base_ds
    d = diff_lines(base_p, recon[p], f"base:{p}", f"iter1:{p}")
    changed = [l for l in d if (l.startswith("+") or l.startswith("-")) and not l.startswith(("+++", "---"))]
    print(f"\n  {p}: {len(changed)} changed line(s) vs BASE")
    for l in changed:
        print("     " + l)

print("\n-- diff: reconstructed iteration-1 state  vs  current (iteration-2 delta) --")
for p in (ED, DS):
    d = diff_lines(recon[p], cur[p], f"iter1:{p}", f"iter2:{p}")
    changed = [l for l in d if (l.startswith("+") or l.startswith("-")) and not l.startswith(("+++", "---"))]
    print(f"\n  {p}: {len(changed)} changed line(s)")
    for l in changed:
        print("     " + l)

print("\n-- assertion lines: unchanged between reconstructed iter-1 and current? --")
ASSERT_RE = re.compile(r"^\s*assert\b")
for p in (ED, DS):
    a = [l for l in recon[p].decode("utf-8").splitlines() if ASSERT_RE.match(l)]
    b = [l for l in cur[p].decode("utf-8").splitlines() if ASSERT_RE.match(l)]
    print(f"  {p}: {len(a)} assert lines in iter1 / {len(b)} now -> identical multiset: {sorted(a) == sorted(b)}")

print()
print("=" * 78)
print("B. TRUTHFULNESS of the two reworded sentences")
print("=" * 78)

mod = read("gemma_dataset_harvester.py").decode("utf-8")
base_mod = git("show", f"{BASE}:gemma_dataset_harvester.py").replace("\r\n", "\n")
hv = re.search(r'^HARVESTER_VERSION\s*=\s*"([^"]+)"', mod, re.M)
sv = re.search(r"^SCHEMA_VERSION\s*=\s*(\d+)", mod, re.M)
bhv = re.search(r'^HARVESTER_VERSION\s*=\s*"([^"]+)"', base_mod, re.M)
bsv = re.search(r"^SCHEMA_VERSION\s*=\s*(\d+)", base_mod, re.M)
print(f"  current module : HARVESTER_VERSION={hv.group(1)!r}  SCHEMA_VERSION={sv.group(1)}")
print(f"  BASE {BASE}   : HARVESTER_VERSION={bhv.group(1)!r}  SCHEMA_VERSION={bsv.group(1)}")
print(f"  'the schema moved 10 to 11 at TOMB-1'  -> base==10 and now==11 : "
      f"{bsv.group(1) == '10' and sv.group(1) == '11'}")
print(f"  'the version literal moves with every bump' -> base {bhv.group(1)} -> now {hv.group(1)} : "
      f"{bhv.group(1) != hv.group(1)}")
print(f"  'TOMB-1 adds the request_tombstones table' -> CREATE TABLE present now: "
      f"{'CREATE TABLE request_tombstones' in mod}")
print(f"                                     -> absent in BASE module: "
      f"{'request_tombstones' not in base_mod}")

# table sets across the three historical bumps
print("\n  -- table sets / schema across the historical bumps --")
def tables_of(rev: str) -> set:
    src = git("show", f"{rev}:gemma_dataset_harvester.py").replace("\r\n", "\n")
    return set(re.findall(r"CREATE TABLE(?: IF NOT EXISTS)?\s+(\w+)", src, re.I))

def schema_of(rev: str) -> str:
    src = git("show", f"{rev}:gemma_dataset_harvester.py").replace("\r\n", "\n")
    m = re.search(r"^SCHEMA_VERSION\s*=\s*(\d+)", src, re.M)
    return m.group(1) if m else "?"

history = [("7820d11", "DEFER-UNVERIFIED-1"), ("12b5e5d", "HARDEN-1"),
           ("3bec7b6", "HARDEN-2"), (BASE, "base-at-iter1")]
prev = None
for rev, label in history:
    t = tables_of(rev)
    s = schema_of(rev)
    if prev is None:
        print(f"    {rev} ({label}): schema={s} tables={len(t)}")
    else:
        added = sorted(t - prev[1])
        print(f"    {rev} ({label}): schema={s} tables={len(t)}  NEW TABLES vs previous = {added or 'NONE'}")
    prev = (rev, t)

print("\n  -- module version-history comment (does it record TOMB-1?) --")
for i, line in enumerate(mod.splitlines(), 1):
    if "tomb1" in line.lower() and ("TOMB-1" in line or "tomb1" in line):
        if 900 <= i <= 960:
            print(f"    module:{i}: {line.strip()[:160]}")

print("\n  -- the reworded sentences, verbatim from disk --")
ed_lines = cur[ED].decode("utf-8").splitlines()
ds_lines = cur[DS].decode("utf-8").splitlines()
for i in range(561, 574):
    print(f"    ED:{i}: {ed_lines[i-1]}")
for i in range(29, 33):
    print(f"    DS:{i}: {ds_lines[i-1]}")

print()
print("=" * 78)
print("C. STALE-VERSION / STALE-SCHEMA SWEEP over tests/")
print("=" * 78)
PATTERNS = [
    r"live\d+", r"0\.9\.0-[A-Za-z0-9_]+", r"schema v\d+", r"schema \d+",
    r"SCHEMA_VERSION\D{0,12}\d+", r"user_version\D{0,24}\b\d+\b",
    r"stays \d+", r"remains \d+", r"is the \w+ marker", r"version\D{0,8}0\.9\.\d",
    r"\bv\d+\b",
]
rx = re.compile("|".join(f"(?:{p})" for p in PATTERNS), re.I)
hits = []
for path in sorted(os.listdir(os.path.join(ROOT, "tests"))):
    if not path.endswith(".py"):
        continue
    full = os.path.join(ROOT, "tests", path)
    with open(full, "r", encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if rx.search(line):
                hits.append((f"tests/{path}", n, line.rstrip("\n")))
print(f"  candidate lines: {len(hits)}")
for p, n, line in hits:
    print(f"  {p}:{n}: {line.strip()[:190]}")

print()
print("=" * 78)
print("D. FLAG-1 CONSISTENCY — defer_source:14/:476, r16:1072-1086 unchanged")
print("=" * 78)
for p, lines in ((DS, (14, 476)), ("tests/test_remediation_r16.py", tuple(range(1072, 1087)))):
    blob = git("show", f"{BASE}:{p}").replace("\r\n", "\n").splitlines()
    now = read(p).decode("utf-8").replace("\r\n", "\n").splitlines()
    for ln in lines:
        same = blob[ln - 1] == now[ln - 1]
        print(f"  {p}:{ln} identical-to-BASE={same}  |  {now[ln-1].strip()[:150]}")

print("\n  -- git diff for those two files: which BASE line numbers are touched? --")
for p in (DS, "tests/test_remediation_r16.py"):
    d = git("diff", "-U0", BASE, "--", p).splitlines()
    hunks = [l for l in d if l.startswith("@@")]
    print(f"    {p}: {len(hunks)} hunk(s)")
    for h in hunks:
        print(f"       {h}")

print()
print("DONE")
