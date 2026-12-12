#!/usr/bin/env python3
"""QAQC supplementary probes for TOMB-1 iter1 (item 10 sweep + non-vacuity
mutation probes + torn-migration convergence). Works on COPIES under a temp
dir; the repo checkout is never modified."""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[2]
TMP = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "tomb1-qaqc"
TMP.mkdir(parents=True, exist_ok=True)
REQ_A = "REQ-2026-12-11-001"


def yaml_cfg(root: Path, name, out_root, db_path) -> Path:
    p = root / f"cfg_{name}.yaml"
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        'categories:\n  physics:\n    search_query: "physics code"\n'
        '    modality: "text"\n', encoding="utf-8")
    return p


# ---------------------------------------------------------------- (a)
def torn_convergence():
    print("### (a) torn-migration-window convergence")
    d = TMP / "torn"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    db_path = d / "state.db"
    sys.path.insert(0, str(ROOT))
    import gemma_dataset_harvester as gh
    db = gh.HarvesterStateDB(str(db_path))
    db.close()
    # simulate the "CREATE TABLE committed but user_version bump lost" window
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA user_version = 10")
    conn.commit(); conn.close()
    print("  pre-state: user_version=10, request_tombstones present:",
          bool(sqlite3.connect(str(db_path)).execute(
              "SELECT COUNT(*) FROM sqlite_master WHERE name='request_tombstones'"
          ).fetchone()[0]))
    db2 = gh.HarvesterStateDB(str(db_path))
    uv = db2.conn.execute("PRAGMA user_version").fetchone()[0]
    rows = db2.conn.execute("SELECT * FROM request_tombstones").fetchall()
    db2.close()
    print(f"  after reopen: user_version={uv} tombstone_rows={rows}")
    print("  converges to v11 with an empty table:",
          "PASS" if uv == 11 and rows == [] else "FAIL")


# ---------------------------------------------------------------- (b)
def views_untouched():
    print("\n### (b) levers never touch on-disk views / staging")
    import gemma_dataset_harvester as gh
    d = TMP / "views"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    out = d / "out"; cat = out / "physics"; cat.mkdir(parents=True)
    db_path = d / "state.db"
    cfg = yaml_cfg(d, "views", out, db_path)
    train = cat / "train.jsonl"; eval_ = cat / "eval.jsonl"
    train.write_bytes(b'{"a":1}\r\n'); eval_.write_bytes(b'{"b":2}\n')
    staging = cat / "staging"; staging.mkdir()
    (staging / "x.jsonl").write_bytes(b'{"c":3}\n')
    before = {p: p.read_bytes() for p in (train, eval_, staging / "x.jsonl")}
    for args in (("--open-request", REQ_A), ("--list-requests",),
                 ("--clear-request", REQ_A)):
        r = subprocess.run([sys.executable, str(ROOT / "gemma_dataset_harvester.py"),
                            "--config", str(cfg), *args], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    after = {p: p.read_bytes() for p in (train, eval_, staging / "x.jsonl")}
    print("  view/staging bytes identical:", "PASS" if before == after else "FAIL")
    print("  no extra files created in the output dir:",
          "PASS" if sorted(p.name for p in cat.iterdir()) ==
          sorted(["train.jsonl", "eval.jsonl", "staging"]) else
          f"FAIL {sorted(p.name for p in cat.iterdir())}")


# ---------------------------------------------------------------- (c)
def testfile_sweep():
    print("\n### (c) new test file sweep (print / swallowed exceptions / "
          "special-casing)")
    import re
    src = (ROOT / "tests" / "test_request_tombstone.py").read_text(encoding="utf-8")
    lines = src.splitlines()
    prints = [(i + 1, l) for i, l in enumerate(lines) if re.search(r"\bprint\(", l)]
    excepts = [(i + 1, l) for i, l in enumerate(lines)
               if re.match(r"\s*except\b", l)]
    skips = [(i + 1, l) for i, l in enumerate(lines)
             if re.search(r"skip|xfail|@pytest.mark.skip", l)]
    probes = [(i + 1, l) for i, l in enumerate(lines)
              if re.search(r"probe_findings|qa_qc/", l)]
    print("  print() calls:", prints or "none")
    print("  except blocks:", excepts or "none")
    print("  skip/xfail markers:", skips or "none")
    print("  references to qa_qc/probe machinery:", probes or "none")
    print("  imports:", [l for l in lines if l.startswith("import ")
                         or l.startswith("from ")])


# ---------------------------------------------------------------- (d)
def mutation_probes():
    print("\n### (d) non-vacuity mutation probes (on COPIES)")
    import re
    src = (ROOT / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    test_src = (ROOT / "tests" / "test_request_tombstone.py").read_text(encoding="utf-8")
    mutations = {
        "M1 three-column tombstone (add an `outcome` column)": (
            "                request_id TEXT PRIMARY KEY,\n"
            "                opened_at TEXT NOT NULL\n",
            "                request_id TEXT PRIMARY KEY,\n"
            "                opened_at TEXT NOT NULL,\n"
            "                outcome TEXT\n"),
        "M2 re-open OVERWRITES opened_at (not idempotent)": (
            "    if existing is not None:\n",
            "    if False:\n"),
        "M3 clear is not a no-op on an absent id (raises)": (
            "    if cur.rowcount:\n",
            "    if not cur.rowcount:\n"),
        "M4 open/clear bypass the run lock": (
            "        or args.open_request is not None\n",
            "        or False\n"),
        "M5 id validation removed (accepts anything)": (
            "    if not _REQUEST_ID_RE.match(value):\n",
            "    if False:\n"),
    }
    for label, (old, new) in mutations.items():
        if old not in src:
            print(f"  {label}: SKIPPED (anchor not found)")
            continue
        sandbox = TMP / ("mut_" + re.sub(r"\W+", "_", label)[:24])
        shutil.rmtree(sandbox, ignore_errors=True)
        sandbox.mkdir(parents=True)
        (sandbox / "gemma_dataset_harvester.py").write_text(
            src.replace(old, new, 1), encoding="utf-8")
        (sandbox / "tests").mkdir()
        (sandbox / "tests" / "test_request_tombstone.py").write_text(
            test_src, encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "pytest",
                            "tests/test_request_tombstone.py", "-q", "--tb=no"],
                           cwd=str(sandbox), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        tail = [l for l in r.stdout.splitlines() if "passed" in l or "failed" in l]
        caught = "FAILED" in r.stdout or "failed" in r.stdout
        print(f"  {label}: {'CAUGHT' if caught else 'NOT CAUGHT'}  "
              f"(exit {r.returncode})  {tail[-1] if tail else ''}")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    fns = {"a": torn_convergence, "b": views_untouched, "c": testfile_sweep,
           "d": mutation_probes}
    if which == "all":
        for f in fns.values():
            f()
    else:
        fns[which]()
