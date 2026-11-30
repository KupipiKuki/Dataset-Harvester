"""Read-only near-duplicate meter for a materialized category.

NEAR-1 / NEAR-2 acceptance tool. Estimates shingle-level Jaccard similarity
between records with MinHash + LSH and reports how many near-duplicate pairs
straddle the train/eval boundary (the leak signal).

Usage:
    python qa_qc/near_dup_measure.py harvested_datasets/python
    python qa_qc/near_dup_measure.py harvested_datasets/python --threshold 0.9

Exit code 0 always (a measurement, not a gate). Import nothing from the
harvester: this must keep working independently of the pipeline.
"""
import argparse
import collections
import hashlib
import itertools
import json
import re
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z_]\w*|\d+|[^\s\w]")
HASHES = 64
BANDS = 16
ROWS = 4  # BANDS * ROWS == HASHES


def signature(code: str):
    tokens = TOKEN_RE.findall(code)
    if len(tokens) < 5:
        tokens = [code.strip()]
    shingles = {" ".join(tokens[i:i + 4]) for i in range(max(1, len(tokens) - 3))}
    out = []
    for k in range(HASHES):
        best = None
        for shingle in shingles:
            digest = hashlib.blake2b((str(k) + "|" + shingle).encode(), digest_size=8).digest()
            value = int.from_bytes(digest, "big")
            if best is None or value < best:
                best = value
        out.append(best if best is not None else 0)
    return tuple(out)


def load(category_dir: Path):
    records = []
    for split in ("train", "eval"):
        path = category_dir / f"{split}.jsonl"
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                row = json.loads(line)
                records.append((split, row.get("source_dataset"), row.get("full_code") or ""))
    return records


def measure(category_dir: Path, threshold: float):
    records = load(category_dir)
    signatures = [signature(code) for _, _, code in records]
    buckets = collections.defaultdict(list)
    for index, sig in enumerate(signatures):
        for band in range(BANDS):
            buckets[(band, sig[band * ROWS:(band + 1) * ROWS])].append(index)

    candidates = set()
    for ids in buckets.values():
        if 1 < len(ids) <= 60:
            for a, b in itertools.combinations(ids, 2):
                candidates.add((a, b) if a < b else (b, a))

    def jaccard(a, b):
        return sum(1 for x, y in zip(a, b) if x == y) / len(a)

    high = mid = 0
    cross_split = []
    for a, b in candidates:
        j = jaccard(signatures[a], signatures[b])
        if j >= 0.9:
            high += 1
        elif j >= threshold:
            mid += 1
        if j >= threshold and records[a][0] != records[b][0]:
            cross_split.append((j, records[a][:2], records[b][:2]))

    return {
        "category_dir": str(category_dir),
        "records": len(records),
        "candidate_pairs": len(candidates),
        "pairs_ge_0.9": high,
        "pairs_threshold_to_0.9": mid,
        "threshold": threshold,
        "cross_split_pairs": len(cross_split),
        "cross_split_examples": [
            {"jaccard": round(j, 4), "a": list(a), "b": list(b)}
            for j, a, b in sorted(cross_split, reverse=True)[:5]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("category_dir", type=Path)
    parser.add_argument("--threshold", type=float, default=0.8)
    args = parser.parse_args()
    print(json.dumps(measure(args.category_dir, args.threshold), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
