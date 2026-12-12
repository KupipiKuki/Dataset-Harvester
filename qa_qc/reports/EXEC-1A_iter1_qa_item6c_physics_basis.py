"""EXEC-1A QAQC item 6c — reverse-engineer the architect's physics split.

Architect basis for physics: 3978 absent / 24 io_pairs / 78 spec (total
4080 non-absent = 102, which matches this corpus snapshot exactly).
The shipped classifier reports 3978 absent / 0 io_pairs / 96 spec / 6 other.

This probe enumerates candidate SIMPLER heuristics and reports which (if
any) reproduces exactly 24 io_pairs / 78 spec on the same 102 records.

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
    if line.strip():
        rec = json.loads(line)
        if rec.get("unit_tests"):
            rows.append(rec["unit_tests"])

print(f"records: {len(rows)}   (architect: 24 io_pairs + 78 spec = 102)")


def parse(tests):
    el = tests[0]
    text = (el if isinstance(el, str) else str(el)).strip()
    try:
        return ast.literal_eval(text), None
    except Exception:
        return None, text


feats = []
for tests in rows:
    lit, raw = parse(tests)
    text = (tests[0] if isinstance(tests[0], str) else str(tests[0])).strip()
    d = lit if isinstance(lit, dict) else {}
    try:
        j = json.loads(text)
    except Exception:
        j = None
    read = d.get("read") if isinstance(d.get("read"), dict) else {}
    feats.append({
        "text": text,
        "lit": lit,
        "json": j,
        "has_input_top": "input" in d,
        "has_output_top": "output" in d,
        "has_input_any": "input" in text,
        "has_output_any": "output" in text,
        "read_kind_input": read.get("kind") == "input",
        "has_read": isinstance(d.get("read"), dict),
        "has_direction": "direction" in d,
        "has_fixed": "fixed" in d,
        "has_stop_name": "stop_name" in d,
        "unit_null": "null" in text,
        "json_ok": j is not None,
        "literal_ok": lit is not None,
        "nkeys": len(d),
    })

cands = {
    "dict-literal with input+output (E1 rule 2, shipped)": lambda f: f["has_input_top"] and f["has_output_top"],
    "raw text mentions 'input'": lambda f: f["has_input_any"],
    "raw text mentions 'output'": lambda f: f["has_output_any"],
    "nested read.kind == 'input'": lambda f: f["read_kind_input"],
    "has a 'read' dict key": lambda f: f["has_read"],
    "has 'direction'": lambda f: f["has_direction"],
    "has 'fixed'": lambda f: f["has_fixed"],
    "has 'stop_name'": lambda f: f["has_stop_name"],
    "unit is null (JSON-only literal)": lambda f: f["unit_null"],
    "literal_eval fails": lambda f: not f["literal_ok"],
    "json.loads ok": lambda f: f["json_ok"],
    "exactly 2 keys": lambda f: f["nkeys"] == 2,
    "exactly 1 key": lambda f: f["nkeys"] == 1,
    "exactly 4 keys": lambda f: f["nkeys"] == 4,
    "exactly 6 keys": lambda f: f["nkeys"] == 6,
}
print("\nCANDIDATE HEURISTIC COUNTS (target for 'io_pairs' = 24):")
for name, fn in cands.items():
    n = sum(1 for f in feats if fn(f))
    mark = "  <== 24" if n == 24 else ""
    print(f"  {n:5d}  {name}{mark}")

print("\nkey-count distribution:", Counter(f["nkeys"] for f in feats))
print("json_ok:", Counter(f["json_ok"] for f in feats))
print("read_kind_input:", Counter(f["read_kind_input"] for f in feats))

# brute force: which single natural feature partition yields 24?
print("\nsearching feature combos summing to 24 ...")
keys = [k for k in cands if k not in ("dict-literal with input+output (E1 rule 2, shipped)",)]
found = []
for a in keys:
    if sum(1 for f in feats if cands[a](f)) == 24:
        found.append(a)
print("single-feature hits for 24:", found or "NONE")

# which records does the shipped classifier call spec, and what do the 24
# "candidates" look like under a json-first heuristic?
spec_n = sum(1 for f in feats if gh.classify_test_payload([f["text"]]) == "spec")
other_n = sum(1 for f in feats if gh.classify_test_payload([f["text"]]) == "other")
print(f"\nshipped on the 102: spec={spec_n} other={other_n} io_pairs=0")
print("\nThe 6 'other' records (literal_eval fails because of JSON null):")
for f in feats:
    if not f["literal_ok"]:
        print("   ", f["text"][:140])

print("\nA json-first ('json.loads' before literal_eval) variant of rule 4 would")
print("move those 6 to spec -> spec=102, other=0.")
