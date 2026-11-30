# TEST-1 - iteration 2 - AUDITOR report

Re-audit of the iteration-1 REJECT (one material gap + one doc correction).
Repo HEAD 6da1d14 unchanged for the audited surface. Verdict: APPROVE.

## RC1 - CLOSED, acceptance falsified firsthand
`test_sentinel_exits_one_when_a_defect_reconfirms` (tests/test_remediation_test1.py:184-239)
implements the required pin verbatim: temp-dir module copy, P2b revert
(`isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))` -> `isinstance(node, ast.FunctionDef)`),
hard `count(old) == 1` drift assert (:206-209), REAL probe invoked as
`[sys.executable, PROBE_SCRIPT, str(tmp_path), "--expect-fixed"]` (:216), asserts
exit 1 (:218), exactly one `[BUG-CONFIRMED]` naming P2b (:227), 12 INFO (:234),
`PROBES COMPLETE: 1/13` (:235), regression wording both fragments (:238-239).
Auditor replay (scratch harness, mirrored `qa_qc/` tree outside the repo):
- CONTROL (faithful mirror): all 5 PASS - harness faithful.
- NEUTER (sentinel -> unconditional `sys.exit(0)`, strings intact, module
  unmutated): 4 old pins PASS, new test FAILS at the return-code assert.
  Iteration-1's blind spot is closed EXACTLY by the new pin (matches QA's
  M7 and the coder's replay: the neutered probe still prints
  "regression - 1 probe(s) re-confirmed - exit 1" while exiting 0 - only the
  exit-code assertion catches the lie).
- DRIFT (mutation target absent from the module copy): new test FAILS loudly
  on the count assert; can never pass vacuously.
Import-shadowing verified structurally and empirically: the probe does
`sys.path.insert(0, REPO)` (probe_findings.py:33) with REPO = the explicit
tmp dir, the child's own sys.path[0] is the script's dir (repo `qa_qc/`,
which holds no harvester module), stdlib/PYTHONPATH cannot shadow it; the
`[BUG-CONFIRMED] P2b` line (12 INFO + 1 BUG) is itself proof the MUTATED
copy was imported, since the repo module cannot produce it. Fresh tmp_path
per run -> no stale __pycache__; all writes stay in OS temp dirs; the probe
closes its DBs and uses `ignore_cleanup_errors=True` - no Windows lock
surface. Test-only fence held: `qa_qc/probe_findings.py` (f64d650...) and
`gemma_dataset_harvester.py` (6bc1b45...) hash-identical to HEAD (recomputed).

## RC2 - CLOSED with one phrase nit (non-blocking)
Failure-mode -> owning-test map present (:16-40); C3's docstring (:158-168)
now states it pins ONLY the codes-agree class and points the constant-0 class
at the new test; the non-vacuity paragraph (:51-60) records the executed
falsification and matches my reproduction. Nit: the lead sentence "Every
hazard D-10 guards against has exactly one owning test" (:20) is loose -
INVERSION is owned by the C1/C2 PAIR and WORDING by C4 PLUS the re-confirm
wording asserts (the per-bullet map itself says so). Design-intent reading
makes it true (every hazard has an owner; iteration-1's problem was an
unowned hazard); a literal reading is imprecise. Not material; QA flagged
the same.

## Firsthand battery
- `python -m pytest tests -q` -> 642 passed, 1 skipped (637 baseline + 5).
- `python -m pytest tests/test_remediation_test1.py -v` -> 5 passed in 7.61s.
- Stub-site leg (CI auditor-importable): `PYTHONPATH=stub-site` -> 5 passed
  in 7.48s (child probe inherits PYTHONPATH; tmp-repo arg still wins the
  sys.path race as designed).
- Foreign-cwd behavior unchanged (iter-1 verified; path logic untouched).
- pyflakes 0 on the test file; test file is LF-only.
- Scope: `git status` = test file + four reports untracked, only the
  orchestrator's COMPLETION_SUBPLAN.md modified (D2 stands; coder's D3 -
  the CR in MY iteration-1 report - is upheld and since fixed).

## Residual risks (non-blocking, for the final report)
- Hardcoded "0/13", PROBE_COUNT=13, the two contract strings, and now the
  isinstance expression at gemma_dataset_harvester.py:1565: all conscious
  same-change-update friction, documented; SPLIT-1 must carry this file.
- ~7.5s of subprocess time per matrix cell x 2 legs: acceptable.
- `module_src` derives from `PROBE_SCRIPT.parents[1]`; if SPLIT-1 relocates
  the probe, the re-confirm test errors loudly (file-not-found / count
  assert), never silently.

## VERDICT: APPROVE - TEST-1 may be marked DONE.