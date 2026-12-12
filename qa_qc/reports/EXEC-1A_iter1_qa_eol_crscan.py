"""EXEC-1A QAQC — explicit CR byte-scan over every changed/new path.

The handoff battery requires "CR = 0 in every new/modified file". This is an
independent byte-level scan (not the tree_audit's own check).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
out = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT),
                     capture_output=True, text=True).stdout.splitlines()
files = []
for line in out:
    st = line[:2].strip()
    p = line[3:].strip().strip('"')
    if st == "M" or st == "??":
        files.append(p)

print(f"CR BYTE-SCAN over {len(files)} changed/new paths")
bad = []
for p in files:
    f = ROOT / p
    if not f.is_file():
        print(f"  SKIP (not a plain file): {p}")
        continue
    b = f.read_bytes()
    cr = b.count(b"\r")
    crlf = b.count(b"\r\n")
    if cr:
        bad.append((p, cr, crlf))
    print(f"  CR={cr:<4} CRLF={crlf:<4} {p}")

print()
print("RESULT:", "CLEAN (CR=0 in every changed/new file)" if not bad else f"VIOLATION {bad}")
sys.exit(0 if not bad else 1)
