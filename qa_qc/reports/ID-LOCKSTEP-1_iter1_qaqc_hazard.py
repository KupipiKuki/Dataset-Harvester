"""ID-LOCKSTEP-1 QAQC hazard reproduction against a given checkout.

Usage: python qa_qc/reports/ID-LOCKSTEP-1_iter1_qaqc_hazard.py <repo_path>

Proves, at the PRE-FIX base, that Python's `$` under re.match accepts a
trailing newline so "REQ-...\n" and "REQ-..." become DISTINCT tombstone rows
and a plain-id clear STRANDS the newline row.  Writes only under a private
temp dir; never touches the repo's harvested_datasets/ or harvester_state.db.
"""

from __future__ import annotations

import importlib.util
import inspect
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
script = repo / "gemma_dataset_harvester.py"

PLAIN = "REQ-2026-12-12-001"
NEWLINE = PLAIN + "\n"

tmp = Path(tempfile.mkdtemp(prefix="idlock_qaqc_hazard_"))
cfg = tmp / "cfg.yaml"
db = tmp / "state.db"
cfg.write_text(
    "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
    "  eval_holdout_ratio: 0.1\n"
    f'  output_dir: "{(tmp / "out").as_posix()}"\n'
    f'  state_db: "{db.as_posix()}"\n'
    '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
    '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
    'categories:\n  physics:\n    search_query: "physics code"\n'
    '    modality: "text"\n',
    encoding="utf-8",
)


def cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), "--config", str(cfg), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(repo),
    )


def rows() -> list:
    if not db.exists():
        return []
    c = sqlite3.connect(str(db))
    try:
        return c.execute(
            "SELECT request_id FROM request_tombstones ORDER BY request_id"
        ).fetchall()
    finally:
        c.close()


def main() -> int:
    print("repo:", repo)
    try:
        spec = importlib.util.spec_from_file_location("ghprobe", script)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        src = inspect.getsource(mod._validate_request_id)
        print("version:", mod.HARVESTER_VERSION)
        print("validator uses:", "fullmatch" if "fullmatch(value)" in src else "match (PRE-FIX)")
    except Exception as exc:  # pragma: no cover - diagnostics only
        print("module probe failed:", exc)

    r = cli("--open-request", PLAIN)
    print("open plain rc", r.returncode)
    r = cli("--open-request", NEWLINE)
    print("open NEWLINE id rc", r.returncode)
    print("rows after both opens:", rows())
    r = cli("--clear-request", PLAIN)
    print("clear plain rc", r.returncode)
    stranded = rows()
    print("rows after plain clear:", stranded)
    if len(stranded) == 1 and str(stranded[0][0]).endswith("\n"):
        print("HAZARD REPRODUCED: the newline row was STRANDED")
    elif not stranded:
        print("NO HAZARD: the newline id never became a row")
    else:
        print("UNEXPECTED rows:", stranded)
    shutil.rmtree(tmp, ignore_errors=True)
    print("tmp removed:", not tmp.exists())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
