"""R-14 iter-1 QAQC: inspect the state DBs produced by the speed legs."""
import sqlite3
import sys
from pathlib import Path

d = Path(sys.argv[1])
for dbp in sorted(d.glob("state-speed*.db")):
    conn = sqlite3.connect(str(dbp))
    rows = conn.execute(
        "SELECT category, dataset_id, status, sha, attempts FROM harvested_datasets"
        " ORDER BY category, dataset_id"
    ).fetchall()
    print(f"--- {dbp.name}: {len(rows)} rows")
    for r in rows[:6]:
        print("   ", r)
    conn.close()
