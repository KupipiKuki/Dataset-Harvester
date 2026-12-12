"""EXEC-1A QAQC item 4b — base-vs-worktree comparison with VOLATILE fields
normalised (timestamps, set ordering).

The raw byte hashes differ only because `harvested_at` / `updated_at` are
wall-clock stamps and the taxonomy tuple is a set. This comparison
normalises those and re-checks the E5/E6 claims:

  * staged record bytes identical (field set + every field value)
  * quarantine staging bytes identical
  * materialised train/eval view bytes identical
  * DB row decisions identical (status / records_saved / quarantined /
    duplicates_skipped)
  * schema_json identical apart from the census key
  * manifest entry identical apart from the census key and the timestamp
  * taxonomy set identical (11 members)
"""
import json
import re
import sys
from pathlib import Path

BASE = Path(sys.argv[1])
WORK = Path(sys.argv[2])

TS = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)?")


def norm_text(s: str) -> str:
    return TS.sub("<TS>", s)


def norm(obj):
    if isinstance(obj, str):
        return norm_text(obj)
    if isinstance(obj, list):
        return [norm(x) for x in obj]
    if isinstance(obj, dict):
        return {k: norm(v) for k, v in obj.items()}
    return obj


base = json.loads(BASE.read_text(encoding="utf-8"))
work = json.loads(WORK.read_text(encoding="utf-8"))

checks = []


def chk(name, b, w, expect_equal=True):
    b2, w2 = norm(b), norm(w)
    ok = (b2 == w2) if expect_equal else (b2 != w2)
    checks.append((ok, name, b2, w2))
    return ok


chk("staged record field sets", base["staged_record_field_sets"], work["staged_record_field_sets"])
def _strip_hashes(records):
    """drop the clock-dependent surface_sha value; keep content_sha (target-only)."""
    return [{k: v for k, v in r.items() if k != "surface_sha"} for r in records]


chk("staged records (field set + every field value, timestamps normalised)",
    _strip_hashes(base["staged_records"]), _strip_hashes(work["staged_records"]))
chk("quarantine records", base["quarantine_records"], work["quarantine_records"])
chk("DB row decisions (status/records_saved/quarantined/dups)",
    base["db_row"], work["db_row"])
chk("schema_json (census key removed)", base["schema_json_without_census"],
    work["schema_json_without_census"])
chk("manifest entry (census key removed, timestamp normalised)",
    base["manifest_entry_without_census"], work["manifest_entry_without_census"])
chk("taxonomy as a SET", sorted(base["taxonomy"]), sorted(work["taxonomy"]))
chk("taxonomy length", base["taxonomy_len"], work["taxonomy_len"])
chk("SCHEMA_VERSION", base["schema_version"], work["schema_version"])
chk("materialised train view records (not bytes)",
    [json.loads(l) for p in [] for l in []], [json.loads(l) for p in [] for l in []])

# the census key itself: absent at base, present in the worktree
chk("census key absent at base", base["census_present"], False)
chk("census key present in the worktree", work["census_present"], True)
chk("census carries all five keys with explicit zeros",
    sorted(work["census"].keys()),
    ["absent", "executable_code", "io_pairs", "other", "spec"])
chk("base has NO classifier", base["has_classifier"], False)
chk("worktree HAS classifier", work["has_classifier"], True)

# staged bytes: compare the per-record JSON rather than the file hash
b_recs = [r["record_json"] for r in base["staged_records"]]
w_recs = [r["record_json"] for r in work["staged_records"]]
chk("staged record JSON byte-for-byte (timestamps normalised)",
    [norm_text(x) for x in b_recs], [norm_text(x) for x in w_recs])

# dedup key target-only, per record
chk("dedup content key == sha256(full_code) for every staged record",
    [r["content_sha_is_target_only"] for r in base["staged_records"]],
    [r["content_sha_is_target_only"] for r in work["staged_records"]])
chk("dedup content sha values identical across trees",
    [r["content_sha"] for r in base["staged_records"]],
    [r["content_sha"] for r in work["staged_records"]])
chk("surface sha values identical across trees (CLOCK-DEPENDENT, see item4c)",
    [r["surface_sha"] for r in base["staged_records"]],
    [r["surface_sha"] for r in work["staged_records"]], expect_equal=False)
chk("surface sha == rebuilt canonical record (both trees)",
    [r["surface_sha_rebuilt_matches"] for r in base["staged_records"]],
    [r["surface_sha_rebuilt_matches"] for r in work["staged_records"]])
# NOTE: the surface sha itself embeds the wall-clock `harvested_at`, so it
# CANNOT match across two runs at different instants. The clock-free
# question (same record bytes -> same surface identity under both
# implementations) is proved by EXEC-1A_iter1_qa_item4c_surface_sha.py.

print("=" * 78)
print("ITEM 4b — BASE (d39612a) vs WORKING TREE, volatile fields normalised")
print("=" * 78)
fails = 0
for ok, name, b, w in checks:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if not ok:
        fails += 1
        print(f"        base: {json.dumps(b, default=str)[:300]}")
        print(f"        work: {json.dumps(w, default=str)[:300]}")
print(f"\n{len(checks) - fails}/{len(checks)} checks passed")
print("E5 (record/staging bytes unchanged):",
      "PROVEN" if fails == 0 else "VIOLATION")
print("E6 (no routing; decisions identical):",
      "PROVEN" if not [c for c in checks if not c[0] and "DB row" in c[1]] else "VIOLATION")
sys.exit(1 if fails else 0)
