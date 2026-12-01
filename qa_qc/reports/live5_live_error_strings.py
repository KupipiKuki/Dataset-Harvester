"""QA/QC evidence: the REAL live LOAD_ERROR error_detail strings in the
production state DB, checked against the LIVE-5 matcher's substrings.

Read-only against harvester_state.db.
"""
import collections
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
db_path = ROOT / "harvester_state.db"

con = sqlite3.connect(str(db_path))
rows = con.execute(
    "SELECT dataset_id, category, status, schema_json FROM harvested_datasets "
    "WHERE status LIKE 'LOAD_ERROR%' OR status LIKE 'ERROR_EXHAUSTED%'"
).fetchall()
print("LOAD_ERROR/ERROR_EXHAUSTED rows:", len(rows))

cnt = collections.Counter()
sample = {}
for ds, cat, st, sj in rows:
    try:
        payload = json.loads(sj) if sj else {}
    except Exception:
        payload = {}
    detail = payload.get("error_detail", "") or ""
    key = detail[:80]
    cnt[key] += 1
    sample.setdefault(key, (ds, cat, st))

print("\n-- distinct error_detail prefixes --")
for key, c in cnt.most_common(20):
    print(f"{c:4d} | {key!r} | {sample[key]}")

MATCHERS = ("bad split", "config name is missing", "pick one among the available configs")
matched = sum(c for k, c in cnt.items() if any(m in k.lower() for m in MATCHERS))
print(f"\nrows whose detail prefix matches a LIVE-5 matcher substring: {matched}/{len(rows)}")

unmatched = [(k, c, sample[k]) for k, c in cnt.items()
             if not any(m in k.lower() for m in MATCHERS)]
print(f"\n-- UNMATCHED detail prefixes ({len(unmatched)}) --")
for k, c, s in unmatched:
    print(f"{c:4d} | {k!r} | {s}")

con.close()
sys.exit(0)
