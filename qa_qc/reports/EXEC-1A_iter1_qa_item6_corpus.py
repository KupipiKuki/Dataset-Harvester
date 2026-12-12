"""EXEC-1A QAQC item 6 — REAL-CORPUS CENSUS (READ-ONLY).

Classifies EVERY record in harvested_datasets/*/train.jsonl with the SHIPPED
classifier and compares per-category counts with the architect's measured
basis (handoff §5 item 6):

  python     12385 absent / 371 io_pairs / 0 other
  physics     3978 absent /   24 io_pairs / 78 spec
  biology     3455 absent
  chemistry   3903 absent
  electrical  3179 absent

absent / io_pairs counts should MATCH. Differences in the other-vs-spec
split are informative, not failures.

STRICTLY READ-ONLY: opens corpus files for reading only; never writes to
harvested_datasets/ or harvester_state.db.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

CORPUS = ROOT / "harvested_datasets"

BASIS = {
    "python": {"absent": 12385, "io_pairs": 371, "other": 0},
    "physics": {"absent": 3978, "io_pairs": 24, "spec": 78},
    "biology": {"absent": 3455},
    "chemistry": {"absent": 3903},
    "electrical": {"absent": 3179},
}

CLASSES = list(gh.TEST_PAYLOAD_CLASSES)

out = {}
for cat_dir in sorted(p for p in CORPUS.iterdir() if p.is_dir()):
    train = cat_dir / "train.jsonl"
    if not train.exists():
        continue
    counts = Counter()
    total = 0
    shapes = Counter()
    examples = {}
    for line in train.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        total += 1
        rec = json.loads(line)
        tests = rec.get("unit_tests")
        got = gh.classify_test_payload(tests)
        counts[got] += 1
        # shape of the unit_tests container (for reporting only)
        if tests is None:
            shapes["none"] += 1
        elif isinstance(tests, list):
            shapes["list"] += 1
        else:
            shapes[type(tests).__name__] += 1
        if got != "absent":
            examples.setdefault(got, []).append(tests)
    out[cat_dir.name] = {
        "records": total,
        "counts": {k: counts.get(k, 0) for k in CLASSES},
        "container_shapes": dict(shapes),
        "examples": {k: v[:3] for k, v in examples.items()},
    }

print("=" * 78)
print("REAL-CORPUS CENSUS (shipped classify_test_payload, READ-ONLY)")
print("=" * 78)
for cat, info in out.items():
    basis = BASIS.get(cat, {})
    c = info["counts"]
    print(f"\n--- {cat}: {info['records']} records in train.jsonl")
    print(f"    counts: {c}")
    print(f"    container shapes: {info['container_shapes']}")
    if basis:
        print(f"    architect basis : {basis}")
        for k, v in basis.items():
            mine = c.get(k, 0)
            flag = "MATCH" if mine == v else "*** DIFF ***"
            print(f"      {k:16s} basis={v:<8d} mine={mine:<8d} {flag}")
    else:
        print("    architect basis : (none published for this category)")

print("\n" + "=" * 78)
print("SUMMARY: absent / io_pairs / other comparison vs architect basis")
print("=" * 78)
mismatches = []
for cat, basis in BASIS.items():
    if cat not in out:
        mismatches.append((cat, "CATEGORY MISSING", None))
        continue
    c = out[cat]["counts"]
    for k, v in basis.items():
        if c.get(k, 0) != v:
            mismatches.append((cat, k, f"basis={v} mine={c.get(k, 0)}"))
print("MISMATCHES (absent/io_pairs/other only):")
if mismatches:
    for m in mismatches:
        print("  ", m)
else:
    print("   none — every published basis figure matches exactly")

print("\nFULL COUNTS JSON:")
print(json.dumps(out, indent=1, default=str)[:12000])
