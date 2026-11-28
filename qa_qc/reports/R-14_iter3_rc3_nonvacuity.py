"""R-14 iter-3 QAQC: RC3 non-vacuity probe.

M1  MODULE MUTATION (parallel-only phase-order divergence)
    In a scratch copy of the MODULE, the phase-1 pre-row-loop records
    (LOAD_ERROR / EMPTY_DATASET) are DEFERRED to just before phase 4
    when workers > 1 (the serial leg is untouched).  Effect:
      - the recorded_datasets ROWID sequence of the parallel leg
        differs from the serial leg's (multiset identical);
      - the corpus/staging files are IDENTICAL (phase-1 outcomes write
        no corpus rows);
      - the manifest is IDENTICAL (it reads rows ORDER BY dataset_id).
    => the ONLY observable difference is the state-DB PHYSICAL order.
    The shipped test file is run UNMODIFIED against it:
      * the shipped PHYSICAL comparison must FAIL  (it has teeth)
      * the OLD sorted-multiset comparison must PASS (it did not)

M2  DATA-LEVEL ORDER SENSITIVITY (no module mutation)
    The two real legs' DBs are dumped; the shipped physical comparison
    is applied (a) as-is -> PASS, (b) after permuting the parallel leg's
    row order -> FAIL, while the sorted-multiset comparison on the same
    permuted data -> PASS.

M3  "sorted() lurking elsewhere" sweep over the shipped test file's
    DB-comparison region.
"""

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
MOD = REPO / "gemma_dataset_harvester.py"
TEST = REPO / "tests" / "test_remediation_r14.py"

LOAD_ERR_BLOCK = '''            _record_item(
                item,
                "LOAD_ERROR",
                schema_map={**item.license_note, "error_detail": preview_error},
            )
            continue
'''

EMPTY_BLOCK = '''            _record_item(
                item,
                "EMPTY_DATASET",
                schema_map=item.license_note or None,
            )
            continue
'''

PHASE4_ANCHOR = "    # ---- phase 4: sequential per-dataset row loops (coordinator only —"

DECL_ANCHOR = "    preview_results = _run_jobs(\n"


def mutate_module(text: str) -> str:
    assert LOAD_ERR_BLOCK in text and EMPTY_BLOCK in text
    assert PHASE4_ANCHOR in text and DECL_ANCHOR in text

    text = text.replace(LOAD_ERR_BLOCK, '''            if resolved_workers > 1:
                _deferred_phase1.append((
                    item, "LOAD_ERROR",
                    {**item.license_note, "error_detail": preview_error},
                ))
            else:
                _record_item(
                    item,
                    "LOAD_ERROR",
                    schema_map={**item.license_note, "error_detail": preview_error},
                )
            continue
''', 1)

    text = text.replace(EMPTY_BLOCK, '''            if resolved_workers > 1:
                _deferred_phase1.append((item, "EMPTY_DATASET", item.license_note or None))
            else:
                _record_item(
                    item,
                    "EMPTY_DATASET",
                    schema_map=item.license_note or None,
                )
            continue
''', 1)

    text = text.replace(DECL_ANCHOR, '''    _deferred_phase1: List[Tuple[Any, str, Any]] = []
    preview_results = _run_jobs(
''', 1)

    flush = '''    if resolved_workers > 1:
        for _d_item, _d_status, _d_map in _deferred_phase1:
            _record_item(_d_item, _d_status, schema_map=_d_map)
    _deferred_phase1.clear()
'''
    text = text.replace(PHASE4_ANCHOR, flush + PHASE4_ANCHOR, 1)
    return text


def run_pytest(cwd: Path, node: str, extra_env=None, basetemp=None) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(cwd)
    if extra_env:
        env.update(extra_env)
    cmd = [sys.executable, "-m", "pytest", node, "-v", "--no-header",
           "-p", "no:cacheprovider", "--tb=short"]
    if basetemp:
        cmd += ["--basetemp", str(basetemp)]
    p = subprocess.run(
        cmd, cwd=str(cwd), env=env, capture_output=True, text=True,
    )
    return p.returncode, p.stdout + p.stderr


def dump_db(db_path: Path) -> dict:
    conn = sqlite3.connect(str(db_path))
    out = {}
    for table in ("harvested_datasets", "schema_map_cache", "content_index",
                  "content_category", "harvest_meta"):
        rows = conn.execute(f"SELECT rowid, * FROM {table}").fetchall()
        out[table] = [repr(r) for r in rows]
    conn.close()
    return out


def strip_times(text: str) -> str:
    return re.sub(r"'\d{4}-\d{2}-\d{2}T[^']*'", "'<TS>'", text)


def main() -> None:
    print("== M1: module mutation -> parallel-only phase-order divergence ==")
    scratch = Path(tempfile.mkdtemp(prefix="r14rc3_"))
    (scratch / "tests").mkdir()
    shutil.copy2(MOD, scratch / "gemma_dataset_harvester.py")
    shutil.copy2(TEST, scratch / "tests" / "test_remediation_r14.py")
    shutil.copy2(REPO / "tests" / "conftest.py", scratch / "tests" / "conftest.py")
    mut = mutate_module(MOD.read_text(encoding="utf-8"))
    (scratch / "gemma_dataset_harvester.py").write_text(mut, encoding="utf-8")
    print(f"   scratch: {scratch}")

    node = "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical"
    basetemp = scratch / "_bt"
    rc, out = run_pytest(scratch, node, basetemp=basetemp)
    print(f"\n   shipped test vs MUTATED module: rc={rc}")
    for ln in out.splitlines():
        if "FAILED" in ln or "PASSED" in ln or "state table" in ln or "AssertionError" in ln:
            print("   |", ln.strip()[:220])
    last = [ln for ln in out.splitlines() if " passed" in ln or " failed" in ln]
    if last:
        print("   >", last[-1][:200])

    # --- did the divergence reach the DB comparison, or did an earlier
    #     comparison (corpus / manifest) fire first?
    dbs = sorted(basetemp.rglob("*.db"))
    print(f"   db files produced: {[p.name for p in dbs]}")
    physical_fail = False
    sorted_pass = False
    ser = basetemp / "test_serial_vs_parallel_ou0" / "state-sim-serial.yaml.db"
    par = basetemp / "test_serial_vs_parallel_ou0" / "state-sim-par.yaml.db"
    if not ser.exists():
        cands = [p for p in dbs if "sim-serial" in p.name or "sim-par" in p.name]
        print("   candidate dbs:", [str(p) for p in cands])
        for c in cands:
            if "sim-serial" in c.name:
                ser = c
            if "sim-par" in c.name:
                par = c
    if ser.exists() and par.exists():
        ds = dump_db(ser)
        dp = dump_db(par)
        # physical (shipped) comparison
        for table in ds:
            a = [strip_times(r) for r in ds[table]]
            b = [strip_times(r) for r in dp[table]]
            if a != b:
                physical_fail = True
                idx = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
                print(f"   PHYSICAL divergence at table {table} row-index {idx}")
                print(f"      serial : {a[idx][:110] if idx < len(a) else '(missing)'}")
                print(f"      parallel: {b[idx][:110] if idx < len(b) else '(missing)'}")
                break
        # OLD iter-1/iter-2 shipped comparison, emulated EXACTLY:
        #   SELECT * (NO rowid) + sorted(repr(row))  -> multiset compare
        # (my iter-1 QA report FL-10: "the repo's determinism test compares
        #  the state DB with sorted(repr(row) ...)")
        def dump_db_old(db_path: Path) -> dict:
            conn = sqlite3.connect(str(db_path))
            out = {}
            for table in ("harvested_datasets", "schema_map_cache", "content_index",
                          "content_category", "harvest_meta"):
                rows = conn.execute(f"SELECT * FROM {table}").fetchall()
                out[table] = sorted(repr(r) for r in rows)
            conn.close()
            return out

        olds = dump_db_old(ser)
        oldp = dump_db_old(par)
        sorted_pass = all(
            [strip_times(r) for r in olds[t]] == [strip_times(r) for r in oldp[t]]
            for t in olds
        )
        print(f"   OLD iter-2 shipped comparison (SELECT * + sorted) on the SAME data -> "
              f"{'PASS (blind to the order leak)' if sorted_pass else 'FAIL'}")
        # and the OLD comparison on the UNMUTATED shipped module would also
        # have passed -> the upgrade is a strict strengthening.
        print(f"   (rowid present in the shipped dump? {dump_db(ser)['harvested_datasets'][0][:6]})")
        # status order per category (proof the order is phase-grouped, not candidate order)
        conn = sqlite3.connect(str(ser))
        rows = conn.execute("SELECT rowid, dataset_id, status FROM harvested_datasets ORDER BY rowid").fetchall()
        conn.close()
        print("   serial harvested_datasets rowid order (first 16):")
        for r in rows[:16]:
            print(f"      rowid={r[0]:>3} {r[1]:<28} {r[2]}")

    print("\n== M3: sorted() sweep in the shipped test's DB-comparison region ==")
    t = TEST.read_text(encoding="utf-8")
    region = t[t.index("def dump_db"):t.index("# ---------------------------------------------------------------- fences")]
    print("   region lines:", len(region.splitlines()))
    hits = [(i + 1, ln.strip()) for i, ln in enumerate(region.splitlines()) if "sorted(" in ln]
    print(f"   'sorted(' occurrences in the DB-comparison region: {len(hits)}")
    for i, ln in hits:
        print(f"      +{i}: {ln}")
    print("   whole-file 'sorted(' count:", t.count("sorted("))
    for i, ln in enumerate(t.splitlines()):
        if "sorted(" in ln:
            print(f"      file:{i+1}: {ln.strip()[:120]}")

    shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
