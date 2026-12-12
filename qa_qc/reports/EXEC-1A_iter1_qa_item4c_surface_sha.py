"""EXEC-1A QAQC item 4c — cross-tree SURFACE-SHA invariance (clock-free).

`_record_surface_sha` hashes the WHOLE record dict, so it necessarily
contains the wall-clock `harvested_at`: two runs at different instants
produce different surface shas even for identical inputs. The clock-free
question E5 actually asks is: "for a GIVEN record, is the export surface
identity the same before and after this task?"

This probe answers it directly: take the BASE tree's staged record BYTES
(dumped by the item-4 probe, verbatim including its harvested_at) and
recompute the surface identity under the WORKING tree's implementation.
If EXEC-1A had touched a record field or the surface-sha function, the two
would differ.

Also re-checks the dedup key (target-only) on the same base bytes.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

src = Path(sys.argv[1])
data = json.loads(src.read_text(encoding="utf-8"))

print("=" * 78)
print("ITEM 4c — cross-tree surface-sha invariance on the BASE tree's bytes")
print("=" * 78)
print(f"source dump : {src}")
print(f"computing under : {ROOT / 'gemma_dataset_harvester.py'}")
print()

fails = 0
for entry in data["staged_records"]:
    rec = json.loads(entry["record_json"])
    work_surface = gh._record_surface_sha(rec)
    work_content = gh._record_content_sha(rec)
    same_surface = work_surface == entry["surface_sha"]
    same_content = work_content == entry["content_sha"]
    target_only = work_content == gh._content_sha256(rec["full_code"])
    ok = same_surface and same_content and target_only
    fails += 0 if ok else 1
    print(f"  {'PASS' if ok else 'FAIL'}  {rec['full_code'].splitlines()[0][:44]:46s}")
    print(f"        surface_sha base={entry['surface_sha'][:16]}… work={work_surface[:16]}… equal={same_surface}")
    print(f"        content_sha base={entry['content_sha'][:16]}… work={work_content[:16]}… equal={same_content} target_only={target_only}")
    print(f"        field set = {entry['field_set']}")

# quarantine records too
for entry in data["quarantine_records"]:
    rec = json.loads(entry["record_json"])
    keys = sorted(rec.keys())
    ok = keys == ["audit_failures", "domain", "full_code", "harvested_at",
                  "header", "sha", "source_dataset", "unit_tests"]
    fails += 0 if ok else 1
    print(f"  {'PASS' if ok else 'FAIL'}  quarantine field set = {keys}")

print(f"\n{len(data['staged_records'])} staged records checked; failures = {fails}")
print("E5 surface-identity invariance (clock-free):", "PROVEN" if fails == 0 else "VIOLATION")
sys.exit(1 if fails else 0)
