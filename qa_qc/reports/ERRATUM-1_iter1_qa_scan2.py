"""QAQC evidence scan #2 for ERRATUM-1 iteration 1: full-tree 'officer' scan,
KAGGLE-3 artefact inventory, and CR/EOL census of every in-scope file."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", "harvested_datasets", "__pycache__", ".pytest_cache",
             "gemma_dataset_harvester.egg-info"}

SEP = "=" * 78


def banner(t: str) -> None:
    print()
    print(SEP)
    print(t)
    print(SEP)


banner("S1 — full-tree byte scan for 'officer' (case-insensitive), excluding .git/harvested_datasets/")
hits: list[tuple[str, int, str]] = []
scanned = 0
for root, dirs, files in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in files:
        p = Path(root) / f
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        scanned += 1
        low = raw.lower()
        if b"officer" in low:
            for i, line in enumerate(raw.split(b"\n"), 1):
                if b"officer" in line.lower():
                    hits.append((str(p.relative_to(REPO)), i,
                                 line.decode("utf-8", "replace").strip()[:150]))
print(f"files scanned: {scanned}")
print(f"files containing 'officer': {len({h[0] for h in hits})}")
for path, ln, txt in hits:
    print(f"  {path}:{ln}: {txt}")

banner("S2 — KAGGLE-3 artefacts: do any contain 'officer'?")
k3 = sorted(p for p in REPO.rglob("*")
            if p.is_file() and "KAGGLE-3" in p.name
            and not any(s in p.parts for s in SKIP_DIRS))
for p in k3:
    raw = p.read_bytes()
    print(f"  {p.relative_to(REPO)}: officer={'officer' in raw.decode('utf-8','replace').lower()}")
print(f"  total KAGGLE-3-named files: {len(k3)}")

banner("S3 — CR/EOL census of every file in scope (2 docs + coder report + this evidence file)")
for rel in ["docs/PROJECT_STATE_HANDOFF_2026-12-10.md",
            "PROJECT_STATE_HANDOFF.md",
            "qa_qc/reports/ERRATUM-1_iter1_coder.md",
            "qa_qc/reports/ERRATUM-1_iter1_qa_evidence.py"]:
    p = REPO / rel
    if not p.exists():
        print(f"  {rel}: MISSING")
        continue
    raw = p.read_bytes()
    try:
        raw.decode("utf-8")
        dec = "utf8-OK"
    except UnicodeDecodeError:
        dec = "utf8-FAIL"
    print(f"  {rel}: bytes={len(raw)} CR={raw.count(b'\r')} LF={raw.count(b'\n')} "
          f"CRLF={raw.count(b'\r\n')} {dec} sha256={hashlib.sha256(raw).hexdigest()[:16]}")

banner("S4 — 508/500/8 biology figures: search the whole repo for the shipped-view claim")
for p in [REPO / "qa_qc" / "reports" / "OUTSTANDING_ITEMS_2026-12-05.md"]:
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if "508" in line:
            print(f"  {p.relative_to(REPO)}:{i}: {line.strip()[:250]}")

print()
print("DONE")
