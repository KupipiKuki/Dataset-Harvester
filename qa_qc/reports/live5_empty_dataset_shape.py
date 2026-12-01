"""QA/QC evidence: the PRE-LIVE-5 shape of EMPTY_DATASET schema_json in the
production state DB (proves the LIVE-5 change of EMPTY_DATASET's payload
from None/{} to {"split": ...} is not a structural change: the column was
already a JSON object, never NULL).

Read-only against harvester_state.db.
"""
import collections
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
con = sqlite3.connect(str(ROOT / "harvester_state.db"))
rows = con.execute(
    "SELECT status, schema_json FROM harvested_datasets WHERE status = 'EMPTY_DATASET'"
).fetchall()
print("EMPTY_DATASET rows:", len(rows))
shapes = collections.Counter()
for _status, sj in rows:
    if sj is None:
        shapes["NULL"] += 1
    elif sj.strip() == "":
        shapes["EMPTY-STRING"] += 1
    else:
        try:
            shapes[f"json:{type(json.loads(sj)).__name__}"] += 1
        except Exception:
            shapes["non-json"] += 1
print("schema_json shapes (pre-LIVE-5 production DB):", dict(shapes))
for _status, sj in rows[:5]:
    print("  sample:", repr(sj)[:120])
con.close()
