"""QAQC one-off: compute reference MinHash estimates for the QAQC fixture.

Uses qa_qc/near_dup_measure.py (the reference implementation) directly --
NOT the harvester's adapted copy -- so the expected near-pair estimate in
the QAQC probe is derived independently of the code under test.
"""
import importlib.util
import sys
from pathlib import Path

_repo = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "near_dup_measure", _repo / "qa_qc" / "near_dup_measure.py")
ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ref)

Y = "def solve(items):\n" + "".join(
    f"    buf_{i} = items[{i}] * {i} - {i}\n" for i in range(1, 41)
)
# Y2: change the first line + first three body lines (4 shingle windows)
Y2 = Y.replace("def solve(items):\n", "def solve(values):\n", 1).replace(
    "    buf_1 = items[1] * 1 - 1\n"
    "    buf_2 = items[2] * 2 - 2\n"
    "    buf_3 = items[3] * 3 - 3\n",
    "    buf_1 = values[1] * 1 - 1\n"
    "    buf_2 = values[2] * 2 - 2\n"
    "    buf_3 = values[3] * 3 - 3\n",
    1,
)
# YLO: every line rewritten (must be far below every threshold)
YLO = "def solve(items):\n" + "".join(
    (f"    alt_{i} = items[{i}] + {i}\n" if i % 2 else f"    buf_{i} = items[{i}] * {i} - {i}\n")
    for i in range(1, 41)
)
sig_y = ref.signature(Y)
sig_y2 = ref.signature(Y2)
sig_ylo = ref.signature(YLO)


def jac(a, b):
    return sum(1 for x, y in zip(a, b) if x == y) / len(a)


print(f"Y/Y2  estimate = {jac(sig_y, sig_y2)}")
print(f"Y/YLO estimate = {jac(sig_y, sig_ylo)}")
print(f"Y  tokens={len(ref.TOKEN_RE.findall(Y))} shingles={len(set(ref.TOKEN_RE.findall(Y)))}")
# LSH: do Y and Y2 share at least one band bucket?
for k in range(ref.BANDS):
    if sig_y[k * ref.ROWS:(k + 1) * ref.ROWS] == sig_y2[k * ref.ROWS:(k + 1) * ref.ROWS]:
        print(f"LSH: Y/Y2 share band {k}")
        break
else:
    print("LSH: Y/Y2 share NO band (would be missed as candidates!)")
shared = any(
    sig_y[k * ref.ROWS:(k + 1) * ref.ROWS] == sig_ylo[k * ref.ROWS:(k + 1) * ref.ROWS]
    for k in range(ref.BANDS)
)
print(f"LSH: Y/YLO share a band: {shared}")
# Also confirm the harvester's own digest path agrees with the reference
# signature construction on Y (identical parameters, byte-level check).
import hashlib  # noqa: E402

TOKEN_RE = ref.TOKEN_RE
tokens = TOKEN_RE.findall(Y)
shingles = {" ".join(tokens[i:i + 4]) for i in range(max(1, len(tokens) - 3))}
mins = []
for k in range(64):
    best = None
    for s in shingles:
        v = int.from_bytes(hashlib.blake2b(f"{k}|{s}".encode(), digest_size=8).digest(), "big")
        if best is None or v < best:
            best = v
    mins.append(best)
print(f"recomputed == reference signature: {tuple(mins) == sig_y}")
