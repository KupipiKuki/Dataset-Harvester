"""QAQC evidence script for ERRATUM-1 iteration 1 (docs-only erratum).

Read-only with respect to source/tests/probes/config and to the two task
documents.  Writes nothing; prints observed values only.

Usage:  python qa_qc/reports/ERRATUM-1_iter1_qa_evidence.py
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs" / "PROJECT_STATE_HANDOFF_2026-12-10.md"
ROOT = REPO / "PROJECT_STATE_HANDOFF.md"
CYCLE = REPO / "qa_qc" / "cycle_log.md"
LIVE = REPO / "live" / "LIVE_RUN_NOTES.md"
OUTSTANDING = REPO / "qa_qc" / "reports" / "OUTSTANDING_ITEMS_2026-12-05.md"

SEP = "=" * 78


def banner(title: str) -> None:
    print()
    print(SEP)
    print(title)
    print(SEP)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout


def show(text: str, width: int = 400) -> None:
    for line in text.splitlines():
        print(line[:width])


def _try(raw: bytes) -> bool:
    try:
        raw.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


# --------------------------------------------------------------------------
banner("E1 — EOL / encoding / byte census of the two modified documents")
for p in (DOC, ROOT):
    raw = p.read_bytes()
    print(f"{p.relative_to(REPO)}: bytes={len(raw)} CR={raw.count(b'\r')} "
          f"LF={raw.count(b'\n')} CRLF={raw.count(b'\r\n')} "
          f"ends_with_LF={raw.endswith(b'\n')} "
          f"utf8_decode={'OK' if _try(raw) else 'FAIL'}")
    print(f"   sha256={hashlib.sha256(raw).hexdigest()}")


# --------------------------------------------------------------------------
banner("E2 — A2: byte-for-byte fidelity of the quoted KAGGLE-3 cycle-log parenthetical")
doc_text = DOC.read_text(encoding="utf-8")
cycle_text = CYCLE.read_text(encoding="utf-8")

m = re.search(
    r"final Evidence parenthetical: \"(.*?)\"\)\n",
    doc_text,
    re.S,
)
if not m:
    print("FAIL: quoted parenthetical not located in the doc")
    sys.exit(1)
quoted = " ".join(m.group(1).split())

# locate the source parenthetical in the cycle log
cand = None
for mm in re.finditer(r"\(The auditor pass for KAGGLE-3 was performed inline.*?\)", cycle_text, re.S):
    cand = " ".join(mm.group(0).split())
    break
if cand is None:
    print("FAIL: cycle-log parenthetical not located")
    sys.exit(1)

print("DOC quote  :", quoted)
print("CYCLE src  :", cand)
print("IDENTICAL (whitespace-normalised):", quoted == cand)
print("doc em-dash U+2014 count  :", quoted.count("\u2014"))
print("cycle em-dash U+2014 count:", cand.count("\u2014"))
print("doc hyphen-minus '-' count:", quoted.count("-"))
print("raw byte slice in doc equals raw byte slice in cycle log:",
      ("The auditor pass for KAGGLE-3 was performed inline".encode("utf-8")
       in DOC.read_bytes()) and
      ("The auditor pass for KAGGLE-3 was performed inline".encode("utf-8")
       in CYCLE.read_bytes()))

# --------------------------------------------------------------------------
banner("E3 — A3: cycle-log survey citation (DESIGN RECORD 2026-12-07)")
for i, line in enumerate(cycle_text.splitlines(), 1):
    if "DESIGN RECORD" in line or "Live survey finding" in line:
        print(f"cycle_log.md:{i}: {line.strip()[:400]}")

banner("E3b — A3: live notes 2026-12-08 Kaggle pinned-read smoke")
live_lines = LIVE.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(live_lines, 1):
    if 375 <= i <= 392 or 444 <= i <= 456:
        print(f"LIVE_RUN_NOTES.md:{i}: {line[:400]}")

banner("E3c — A3: owner-ruling search for Kaggle value")
pats = ["owner judgement", "owner ruling", "low value", "keep for option"]
for p in pats:
    for i, line in enumerate(cycle_text.splitlines(), 1):
        if p.lower() in line.lower():
            print(f"cycle_log.md:{i} [{p}]: {line.strip()[:300]}")
    for i, line in enumerate(live_lines, 1):
        if p.lower() in line.lower():
            print(f"LIVE_RUN_NOTES.md:{i} [{p}]: {line.strip()[:300]}")

# --------------------------------------------------------------------------
banner("E4 — A6: OUTSTANDING_ITEMS_2026-12-05.md §3 biology numbers")
out_lines = OUTSTANDING.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(out_lines, 1):
    if 38 <= i <= 52:
        print(f"OUTSTANDING_ITEMS_2026-12-05.md:{i}: {line[:400]}")

# --------------------------------------------------------------------------
banner("E5 — A1/A2/A7: history recoverability at 1ba06fe")
orig = git("show", "1ba06fe:docs/PROJECT_STATE_HANDOFF_2026-12-10.md")
print("1ba06fe doc retrievable:", bool(orig))
for needle in [
    "auditor used \"officer audit\" once",
    "**R14-FLAKE-1** — one test (`test_module_has_no_kaggle_import_text`)",
    "Owner judgement: low value, keep for option",
    "the ops repo is the only copy",
]:
    print(f"  original text present at 1ba06fe: {needle[:60]!r} ->", needle in orig)
print("git log --oneline for docs/PROJECT_STATE_HANDOFF_2026-12-10.md:")
show(git("log", "--oneline", "--", "docs/PROJECT_STATE_HANDOFF_2026-12-10.md"))

# --------------------------------------------------------------------------
banner("E6 — A9 byte-identity: every tracked path vs 4917f48")
names = git("ls-tree", "-r", "--name-only", "4917f48").splitlines()
diffs = git("diff", "--name-only", "4917f48").splitlines()
print(f"tracked paths at 4917f48: {len(names)}")
print(f"paths differing from 4917f48 (tracked+staged+unstaged): {len(diffs)}")
for d in diffs:
    print("   DIFF:", d)

# --------------------------------------------------------------------------
banner("E7 — A8 root banner: only +2/0 and placement")
print(git("diff", "--numstat", "4917f48", "--", "PROJECT_STATE_HANDOFF.md"))
root_lines = ROOT.read_text(encoding="utf-8").splitlines()
print("root line 1 :", root_lines[0][:120])
print("root line 2 :", repr(root_lines[1][:40]))
print("root line 3 :", root_lines[2][:400])
print("root line 4 :", repr(root_lines[3][:40]))
print("root line 5 :", root_lines[4][:160])

print()
print("DONE")
