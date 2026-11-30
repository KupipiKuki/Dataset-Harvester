# TEST-1 - iteration 1 - AUDITOR report

Repo HEAD `6da1d14`; worktree delta beyond the task = the orchestrator's own
`COMPLETION_SUBPLAN.md` journal (D2 upheld, environmental). Change-set verified
scope-clean: `qa_qc/probe_findings.py` and `gemma_dataset_harvester.py`
hash-identical to HEAD (f64d650..., 6bc1b45... re-computed here); only
`tests/test_remediation_test1.py` + `qa_qc/reports/TEST-1_iter1_coder.md` new;
pyflakes clean on both; no existing test touched.

## Firsthand re-verification
- `python qa_qc/probe_findings.py` -> exit 1, 13x [INFO], `PROBES COMPLETE: 0/13 suspected defects confirmed.`  [C1 state OK]
- `python qa_qc/probe_findings.py --expect-fixed` -> exit 0, `SENTINEL: all probes fixed (0 confirmed) - exit 0`. [C2 state OK]
- `python -m pytest tests/test_remediation_test1.py -v` from a FOREIGN cwd -> 4 passed in 5.34s (cwd-independence confirmed directly).
- `python -m pytest tests -q` -> 641 passed, 1 skipped (637 baseline + exactly the 4 new pins; nothing weakened).
- Mutation replay harness (scratch, outside repo; repointed `PROBE_SCRIPT` at mutated probe copies, drove the 4 real test functions): control copy all-PASS; QA cases A-E reproduce as reported.

## MATERIAL GAP (falsified empirically)
Sentinel neutered to UNCONDITIONAL `sys.exit(0)` (probe_findings.py:261
condition dropped, all output strings intact): observed exits default=1 /
sentinel=0 -> ALL FOUR TESTS STILL PASS. The exact hazard D-10 adopted this
pin against - "a future refactor ... neuters the sentinel ... while every
other test stays green" (test file docstring lines 18-22) - survives the pin.
The suite pins "exits 0 in the fixed state" but not the "ONLY when" half of
the contract stated in the task row itself. The discriminator is cheaply
pinnable against the REAL, unmutated probe script: it already accepts a
`<repo_dir>` argument (probe_findings.py:32). Prototype run (real script,
temp repo dir holding the module copy with the R-10 async fix reverted at
gemma_dataset_harvester.py:1565):
  exit 1, exactly 1 [BUG-CONFIRMED] (P2b), 12 [INFO],
  "PROBES COMPLETE: 1/13 suspected defects confirmed.",
  "SENTINEL: regression - 1 probe(s) re-confirmed - exit 1".
QA's matrix missed this case (its "neuter" cases made the two codes collide;
the true-constant-0 mutation keeps them distinct and slips through C3).

## Verdict
REJECT (single required change; everything else is at audit standard).

REQUIRED-CHANGES
1. Add `test_sentinel_exits_one_when_a_defect_reconfirms` to
   tests/test_remediation_test1.py:
   - Copy `gemma_dataset_harvester.py` (path from `Path(__file__).resolve().parents[1]`)
     into a temp dir and replace
     `isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))`
     with `isinstance(node, ast.FunctionDef)`;
     HARD-ASSERT the replacement applied (`assert mutated != original`,
     message naming the drift) so the test can never pass vacuously if the
     module text moves.
   - Run the REAL `PROBE_SCRIPT` out of process as
     `[sys.executable, str(PROBE_SCRIPT), str(tmp_repo_dir), "--expect-fixed"]`
     (same timeout/encoding/check=False discipline as `_run_probe`).
   - Assert: `returncode == 1`; exactly ONE `[BUG-CONFIRMED]` line mentioning `P2b`;
     exactly 12 `[INFO]` lines; stdout contains `PROBES COMPLETE: 1/13` and the
     sentinel regression wording (`"regression"` + `"1 probe(s) re-confirmed"`).
   - Temp-dir only; no production file, no probe-script edit; keeps the
     TEST-ONLY fence. Falsification: applying the unconditional-exit mutation
     to probe_findings.py must turn exactly this new test red (reproduce
     before submission).
2. Correct the over-claim: module docstring lines 18-22 (and the C3 test
   docstring) currently assert the pin guards "neuters"; after change 1,
   state precisely which test owns which failure mode (inversion -> C1/C2,
   codes-agree -> C3, wording -> C4, sentinel-ignores-evidence -> new test).

SUGGESTIONS
- Optional preflight `assert PROBE_SCRIPT.is_file()` with a clear message
  (case E already fails loudly; this just improves the error text).
- `ProbeRun.argv` stores only the mode args, not the full command - repr
  fidelity nit.
- The new isinstance-text pin joins the "0/13" literal in the
  must-update-in-the-same-change family; note it for SPLIT-1/A-1.
