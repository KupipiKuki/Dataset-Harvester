"""EXEC-1B PILOT review — read-only extraction of M1-M12 from the scratch tree.

Architect-run, 2026-12-12. Reads live_pilot_exec1b/ only; writes nothing
except this script's stdout (captured to the evidence note). Never touches
production harvested_datasets/ or harvester_state.db.
"""
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = ROOT / "live_pilot_exec1b"
HD = SCRATCH / "harvested_datasets"

m = json.loads((HD / "harvest_manifest.json").read_text(encoding="utf-8"))
run = m["run"]
print("== M1 run header ==")
print("harvester_version:", run.get("harvester_version"),
      "| state_schema_version:", run.get("state_schema_version"),
      "| categories_failed:", run.get("categories_failed"),
      "| llm_timeout:", run.get("llm_timeout"))
cat = m["categories"][0]
print("category summary:", {k: cat[k] for k in (
    "datasets_checked", "datasets_harvested", "datasets_rejected",
    "train_rows", "eval_rows", "quarantined", "duplicates_skipped",
    "freshness_strategy", "schema_cache_misses")})

print("\n== M2/M3/M12 per-dataset census + stats ==")
for ds in m["datasets"]:
    print("---", ds["dataset_id"], "| status:", ds["status"],
          "| saved:", ds.get("records_saved"), "| quar:", ds.get("quarantined"),
          "| dup:", ds.get("duplicates_skipped"), "| scanned:", ds.get("rows_scanned"),
          "| truncated:", ds.get("truncated", False))
    if "test_payload_census" in ds:
        print("   census:", ds["test_payload_census"])
    if "executed_test_stats" in ds:
        print("   stats:", ds["executed_test_stats"])

print("\n== M4 pass rates (Codeforces) ==")
cf = next(d for d in m["datasets"] if d["dataset_id"] == "MatrixStudio/Codeforces-Python-Submissions")
s = cf["executed_test_stats"]
print(f"records: {s['records_passed']}/{s['records_attempted']} = {s['records_passed']/s['records_attempted']:.3f}")
print(f"pairs:   {s['pairs_matched']}/{s['pairs_total']} = {s['pairs_matched']/s['pairs_total']:.3f}")
print(f"gate_rejections: {s['gate_rejections']} | timeouts: {s['timeouts']}")

print("\n== M5/M6/M7 quarantine reason breakdown ==")
qpath = HD / "python" / "quarantine.jsonl"
reasons = Counter()
pregate_detail = Counter()
mismatch_samples = []
timeout_samples = []
fieldsets = Counter()
n = 0
if qpath.exists():
    with qpath.open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            n += 1
            fieldsets[tuple(sorted(r.keys()))] += 1
            af = r.get("audit_failures", [])
            for a in af:
                if a.startswith("pre-gate:"):
                    reasons["pre-gate"] += 1
                    pregate_detail[a[:90]] += 1
                elif a.startswith("io-exec:"):
                    if "timeout" in a or "budget" in a:
                        reasons["timeout/budget"] += 1
                        if len(timeout_samples) < 3:
                            timeout_samples.append((r["source_dataset"], r["header"][:60], a[:120]))
                    elif "mismatch" in a:
                        reasons["mismatch"] += 1
                        if len(mismatch_samples) < 5:
                            mismatch_samples.append((r["source_dataset"], r["header"][:60], a[:160]))
                    else:
                        reasons["io-exec-other"] += 1
                        if len(mismatch_samples) < 5:
                            mismatch_samples.append((r["source_dataset"], r["header"][:60], a[:160]))
                else:
                    reasons["other:" + a[:40]] += 1
print("quarantine records:", n)
print("reason classes:", dict(reasons))
print("\npre-gate detail (M5 watch list):")
for k, v in pregate_detail.most_common(20):
    print(f"  {v:4d}  {k}")
print("\nmismatch samples (M6):")
for smp in mismatch_samples:
    print("  ", smp)
print("\ntimeout samples (M7):")
for smp in timeout_samples:
    print("  ", smp)

print("\n== M9 record field invariance ==")
for fs, cnt in fieldsets.items():
    print(f"  {cnt:5d} records: {fs}")
train = HD / "python" / "train.jsonl"
if train.exists():
    with train.open(encoding="utf-8") as f:
        first = json.loads(f.readline())
    print("train record fields:", sorted(first.keys()))

print("\n== M3 census<->stats consistency (scratch DB) ==")
db = sqlite3.connect(str(SCRATCH / "harvester_state.db"))
print("user_version:", db.execute("PRAGMA user_version").fetchone()[0])
for row in db.execute("SELECT dataset_id, status, schema_json FROM harvested_datasets"):
    ds_id, status, sj = row
    payload = json.loads(sj) if sj else {}
    c = payload.get("test_payload_census")
    st = payload.get("executed_test_stats")
    if c or st:
        ok = (st is None) or (st["records_attempted"] <= c["io_pairs"])
        print(f"  {ds_id}: census_io={c['io_pairs'] if c else '-'} attempted={st['records_attempted'] if st else '-'} consistent={ok}")
db.close()
print("\nDONE (read-only)")
