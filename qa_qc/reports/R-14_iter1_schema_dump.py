"""R-14 iter-1 QAQC: dump the state-DB table schemas (column names) so the
determinism comparison can exclude fields BY NAME (not by a timestamp regex)."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import gemma_dataset_harvester as gh  # noqa: E402


def main() -> int:
    tmp = tempfile.mkdtemp()
    db = gh.HarvesterStateDB(os.path.join(tmp, "schema.db"))
    rows = db.conn.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    for name, sql in rows:
        print("=== TABLE", name)
        print(sql)
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
