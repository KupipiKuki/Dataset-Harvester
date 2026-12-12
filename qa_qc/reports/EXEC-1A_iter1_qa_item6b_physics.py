"""EXEC-1A QAQC item 6b — physics io_pairs-vs-spec difference diagnosis.

The architect's basis says physics carries 24 io_pairs and 78 spec records;
the shipped classifier reports 0 io_pairs / 96 spec / 6 other (absent 3978
matches exactly; total non-absent 102 == 24 + 78). This probe dumps the
actual non-absent physics payloads so the difference can be judged.

READ-ONLY.
"""
import ast
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

train = ROOT / "harvested_datasets" / "physics" / "train.jsonl"

rows = []
for line in train.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    rec = json.loads(line)
    tests = rec.get("unit_tests")
    if not tests:
        continue
    rows.append(tests)

print(f"physics non-absent records: {len(rows)}")
print("element counts per record:", Counter(len(r) for r in rows))

kinds = Counter()
examples = {}
for tests in rows:
    for el in tests:
        text = el if isinstance(el, str) else str(el)
        stripped = text.strip()
        try:
            lit = ast.literal_eval(stripped)
        except Exception:
            kinds["unparseable"] += 1
            examples.setdefault("unparseable", []).append(stripped)
            continue
        if isinstance(lit, dict):
            keys = tuple(sorted(lit.keys()))
            kinds["dict:" + ",".join(map(str, keys))] += 1
            examples.setdefault("dict:" + ",".join(map(str, keys)), []).append(stripped)
        elif isinstance(lit, list):
            kinds["list"] += 1
            examples.setdefault("list", []).append(stripped)
        else:
            kinds[f"scalar:{type(lit).__name__}"] += 1
            examples.setdefault(f"scalar:{type(lit).__name__}", []).append(stripped)

print("\nELEMENT SHAPES:")
for k, v in kinds.most_common():
    print(f"  {v:5d}  {k}")

print("\nSHIPPED CLASSIFICATION OF THE 102 RECORDS:")
cls = Counter()
for tests in rows:
    cls[gh.classify_test_payload(tests)] += 1
print(" ", dict(cls))

print("\nSAMPLE PAYLOADS (one per element shape):")
for k, v in examples.items():
    print(f"\n  [{k}]  (n={len(v)})")
    for s in v[:3]:
        print("     ", s[:300])

# Does ANY physics element carry BOTH 'input' and 'output' keys?
both = 0
near = Counter()
for tests in rows:
    for el in tests:
        text = (el if isinstance(el, str) else str(el)).strip()
        try:
            lit = ast.literal_eval(text)
        except Exception:
            continue
        if isinstance(lit, dict):
            if "input" in lit and "output" in lit:
                both += 1
            else:
                near[tuple(sorted(map(str, lit.keys())))] += 1
print(f"\nelements with BOTH 'input' and 'output' keys: {both}")
print("dict elements WITHOUT both keys (key sets):")
for k, v in near.most_common():
    print(f"  {v:5d}  {k}")

# Would a LOOSER heuristic (dict having input/output among ANY keys, case
# insensitive, or any dict at all) recover the architect's 24 io_pairs?
io_like = 0
for tests in rows:
    if any(isinstance(el, str) and "'input'" in el and "'output'" in el for el in tests):
        io_like += 1
print(f"\nrecords whose RAW TEXT mentions both 'input' and 'output': {io_like}")
