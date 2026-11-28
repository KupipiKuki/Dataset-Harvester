"""
R-14 iteration-1 QAQC — NON-VACUITY PROOF for the repo's thread-asserting
pins (the "FAIL for: vacuous pins" gate).

Method: copy the repo into a scratch tree, mutate ONE thing in the module so
that a call the pin is supposed to watch moves OFF the coordinator thread (or
the pool stops being joined), and run the PINNING TEST against the mutated
module. A pin that cannot detect its own violation is vacuous and fails.

Mutations
  M1  a state-DB lookup moved into the phase-2 pool job
      -> test_workers_never_touch_the_state_db must FAIL
  M2  a durable staging write moved into the phase-2 pool job
      -> test_staging_writers_stay_on_the_coordinator_thread must FAIL
  M3  a check_freshness call moved into the phase-2 pool job
      -> test_check_freshness_runs_on_coordinator_and_table_frozen must FAIL
  M4  the R-11 verifier wiring relocated AFTER the first pool-visible call
      -> test_verifier_wiring_precedes_any_pool_work must FAIL
  M5  the pool no longer joined (shutdown(wait=True) removed)
      -> test_pool_threads_do_not_outlive_the_harvest_call must FAIL
  CTRL  unmutated copy -> all of the above must PASS
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

MUTATIONS = [
    ("M1-db-off-thread",
     "tests/test_remediation_r14.py::test_workers_never_touch_the_state_db",
     [(  # move a DB read into the phase-2 pool job
         '                lambda item=item: _llm_fetch(\n'
         '                    item, category, cat_cfg["modality"], llm_cfg, resolved_llm_timeout\n'
         '                )\n',
         '                lambda item=item: (\n'
         '                    state_db.lookup_schema_map(\n'
         '                        category, item.ds_id, item.col_fingerprint\n'
         '                    ),\n'
         '                    _llm_fetch(\n'
         '                        item, category, cat_cfg["modality"], llm_cfg, resolved_llm_timeout\n'
         '                    ),\n'
         '                )[1]\n',
     )]),
    ("M2-staging-off-thread",
     "tests/test_remediation_r14.py::test_staging_writers_stay_on_the_coordinator_thread",
     [(  # a durable staging write inside the pool job
         '    try:\n        schema_map = ask_gemma_schema_map(\n',
         '    try:\n        _atomic_write_jsonl(Path("mutant_staging.jsonl"), [])\n'
         '        schema_map = ask_gemma_schema_map(\n',
     )]),
    ("M3-freshness-off-thread",
     "tests/test_remediation_r14.py::test_check_freshness_runs_on_coordinator_and_table_frozen",
     [(  # a freshness consult inside the pool job
         '    try:\n        schema_map = ask_gemma_schema_map(\n',
         '    try:\n        check_freshness({}, category)\n'
         '        schema_map = ask_gemma_schema_map(\n',
     )]),
    ("M4-wiring-after-pool",
     "tests/test_remediation_r14.py::test_verifier_wiring_precedes_any_pool_work",
     [(  # relocate the R-11 verifier wiring to AFTER the whole harvest loop
         '    _apply_verifier_strategies(categories)\n',
         '    # MUTANT: the R-11 verifier wiring was relocated (see below)\n',
     ),
      (  # ...and re-inserted after the last category has been harvested
         '    finally:\n'
         '        state_db.close()\n'
         '\n'
         '    print(f"Saved handoff manifest -> {manifest_path}")\n'
         '    return 1 if manifest["run"]["categories_failed"] else 0\n'
         '\n'
         '\n'
         'def main() -> None:\n',
         '    finally:\n'
         '        state_db.close()\n'
         '\n'
         '    _apply_verifier_strategies(categories)\n'
         '    print(f"Saved handoff manifest -> {manifest_path}")\n'
         '    return 1 if manifest["run"]["categories_failed"] else 0\n'
         '\n'
         '\n'
         'def main() -> None:\n',
      )]),
    ("M5-pool-not-joined",
     "tests/test_remediation_r14.py::test_pool_threads_do_not_outlive_the_harvest_call",
     [(  # the pool is never shut down / joined AND is kept alive, so its
         # worker threads really do outlive the harvest call
         '    with ThreadPoolExecutor(max_workers=workers) as pool:\n'
         '        futures = [pool.submit(job) for job in jobs]\n'
         '        return [future.result() for future in futures]\n',
         '    pool = ThreadPoolExecutor(max_workers=workers)\n'
         '    _MUTANT_LEAKED_POOLS.append(pool)\n'
         '    futures = [pool.submit(job) for job in jobs]\n'
         '    return [future.result() for future in futures]\n',
     ),
      (  # the leak list itself
         'RUN_PARALLEL_SETTINGS: Dict[str, Any] = {\n',
         '_MUTANT_LEAKED_POOLS: List[Any] = []\n'
         '\n'
         'RUN_PARALLEL_SETTINGS: Dict[str, Any] = {\n',
      )]),
]


def make_scratch(tmp: Path, tag: str) -> Path:
    dst = tmp / tag
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / "gemma_dataset_harvester.py", dst / "gemma_dataset_harvester.py")
    shutil.copy2(REPO / "categories.yaml", dst / "categories.yaml")
    shutil.copy2(REPO / "requirements.txt", dst / "requirements.txt")
    shutil.copytree(REPO / "tests", dst / "tests",
                    ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def run_pytest(cwd: Path, target: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", target, "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=str(cwd), capture_output=True, text=True,
    )


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r14mut_"))
    print(f"scratch: {tmp}")
    ok = True

    # ---- control ------------------------------------------------------
    ctrl = make_scratch(tmp, "CTRL")
    r = run_pytest(ctrl, "tests/test_remediation_r14.py")
    ctrl_pass = r.returncode == 0
    print(f"CTRL unmutated r14 file: rc={r.returncode} -> "
          f"{'PASS (all pins green)' if ctrl_pass else 'FAIL'}")
    if not ctrl_pass:
        ok = False
        print(r.stdout[-3000:])

    # ---- mutations ----------------------------------------------------
    for tag, target, subs in MUTATIONS:
        tree = make_scratch(tmp, tag)
        src_path = tree / "gemma_dataset_harvester.py"
        src = src_path.read_text(encoding="utf-8")
        applied = 0
        for old, new in subs:
            n = src.count(old)
            if n != 1:
                print(f"  !! {tag}: anchor matched {n} times (expected 1): {old[:60]!r}")
                ok = False
            else:
                src = src.replace(old, new)
                applied += 1
        if applied != len(subs):
            print(f"{tag}: SKIPPED (mutation not applied)")
            ok = False
            continue
        src_path.write_text(src, encoding="utf-8")
        r = run_pytest(tree, target)
        detected = r.returncode != 0
        print(f"{tag}: target={target.split('::')[-1]} rc={r.returncode} -> "
              f"{'DETECTED (pin fires)' if detected else 'NOT DETECTED (VACUOUS PIN)'}")
        if not detected:
            ok = False
            print(r.stdout[-3000:])
            if tag == "M3-freshness-off-thread":
                print("      [diagnosis] the spy's AssertionError is raised inside the "
                      "pool job, where _llm_fetch's `except Exception` converts it into a "
                      "GEMMA_ERROR verdict; the pinning test asserts neither the verdict "
                      "nor the call count, so the violation is invisible to it.")
        else:
            tail = [ln for ln in r.stdout.splitlines() if "assert" in ln.lower() or "Error" in ln]
            for ln in tail[:6]:
                print("      " + ln.strip())

    print("")
    print("MUTATION RESULT:", "PASS (every pin detects its own violation)" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
