# EXEC-1B-BATCH iteration 1 — QAQC report

## 1. Header
- Task: EXEC-1B-BATCH — one-child batched in-process `io_exec` driver
- Role: QAQC; Mode A (repo access); base `aa3fc19`; HEAD `ac3d0c8`; date 2026-12-14.
- Tree at return: 9 modified tracked files, 0 untracked files. No coder report was issued (disclosed turn-cap); this verification uses source, test diffs, and the independent probe.

## 2. Commands run + trimmed output
`python -m pytest tests -q` (exit 0):
```
1266 passed, 1 skipped in 145.33s (0:02:25)
```
`python -m pyflakes gemma_dataset_harvester.py tests` (exit 0; no output).
`python gemma_dataset_harvester.py --help` (exit 0; usage/options printed).
Version check:
```
0.9.0-exec1b2
```
`python qa_qc/reports/EXEC-1B-BATCH_iter1_qa_evidence/probe_batch.py` (exit 0; full output):
```
PASS  pytest suite  --  1266 passed, 1 skipped in 131.51s (0:02:11)
PASS  pyflakes  -- exit=0
PASS  version 0.9.0-exec1b2  -- 0.9.0-exec1b2
PASS  --help exit 0
PASS  fenced files byte-identical
PASS  CA repo clean
PASS  EOL CR=0  -- {}
PASS  no test function removed  -- removed=[] changed=27 added=11
PASS  version-pin files changed only the version literal
PASS  old version literal gone from tests
PASS  EXEC1B_PAIR_TIMEOUT_SECONDS removed
PASS  record budget 10.0
PASS  _IO_EXEC_FORBIDDEN_ATTRS exact
PASS  one child per record + driver argv/timeout/stdin/cwd  -- calls=1
PASS  per-pair builtins isolation  -- ok=True reasons=[]
PASS  per-pair stdio restore  -- ok=True reasons=[]
PASS  sys.exit(0) passes, sys.exit(1) fails  -- ['io-exec: pair 0 exited 1 (stderr:  | expected: partial | got: partial)']
PASS  argv + stdin per pair  -- ok=True reasons=[]
PASS  expected outputs never in inputs.json/driver/argv
PASS  pre-gate rejects all 12 frame/introspection attrs
PASS  batch timeout counts 1 + keeps partial stdout  -- ['io-exec: record budget (1.5s) timed out after 1/2 pairs (pair 1 has no result)'] stats={'records_attempted': 1, 'records_passed': 0, 'records_failed': 1, 'pairs_total': 2, 'pairs_matched': 1, 'gate_rejections': 0, 'timeouts': 1}
PASS  zero budget -> zero spawns, zero writes  -- ['io-exec: record budget (0.0s) exhausted after 0/2 pairs']
PASS  malformed protocol -> child-exit reason naming pair 0  -- ['io-exec: child exited 0 after 0/2 pairs (pair 0 has no result)']
PASS  pristine control passes all four kill tests  -- exit codes=[0, 0, 0, 0]
PASS  mutant (a) shared builtins killed  -- rc=1 FAILED tests/test_exec1b_io_exec.py::test_batch_per_pair_builtins_isolation
PASS  mutant (b) no frame-attr gate check killed  -- rc=1 FAILED tests/test_exec1b_io_exec.py::test_batch_gate_rejects_frame_introspection_attributes[import sys\nf = sys._getframe(0)\nprint(f)\n-_ge
PASS  mutant (c) no zero-budget guard killed  -- rc=1 FAILED tests/test_exec1b_io_exec.py::test_batch_zero_or_negative_budget_zero_spawns_zero_writes[0.0]
PASS  mutant (d) expected outputs in inputs.json  -- rc=1 FAILED tests/test_exec1b_io_exec.py::test_batch_expected_outputs_never_enter_the_child

SUMMARY: 28 passed, 0 failed
```
Scope commands: `git status --porcelain -uall` showed exactly the nine expected modified implementation/test files; `git diff --stat aa3fc19` showed the same nine modified files plus the already-present handoff/probe additions in the base-to-HEAD diff. No additional dirty paths. Probe verified fenced paths byte-identical and Corpus Architect clean. Probe CR scan over all changed implementation/test files: `CR=0`.

## 3. Per-criterion table
| Criterion | Verdict | Evidence |
|---|---|---|
| B1 one child per record; fixed driver; inputs only | MET | Probe spy: `calls=1`; `_io_exec_run_record` writes only pair inputs to `inputs.json`, fixed `_IO_EXEC_DRIVER_SOURCE`, one `subprocess.run` with required argv/timeout/cwd/env/DEVNULL. Capture test found expected secret nowhere in child inputs, driver or argv. |
| B2 driver protocol and per-pair isolation | MET | Probe real harness passes builtins/stdio/argv/stdin/exit checks; source confirms fresh globals and builtins dict, capture/restore in `finally`, protocol on real stdout. |
| B3 timeout and zero-budget behavior | MET | Probe observed partial completion `1/2`, `timeouts: 1`, missing pair 1; zero budget `0/2`, no spawn/temp dir. Code uses `TimeoutExpired.stdout` and `subprocess.run` timeout. |
| B4 verdict parity and stats | MET | Source review: all matches return `(True, [])`; missing result, nonzero exit, mismatch, timeout, budget, gate rejection fail; stats keys and reason cap preserved. |
| B5 gate hardening | MET | Exact 12-name set pinned; AST attribute check applies to all receivers; all 12 attribute payloads pre-gate rejected. Legacy gate arms remain in place. |
| B6 tests | MET | Diff retains all pre-existing test functions; 27 adaptations and 11 additions; suite 1266 passed, 1 skipped. |
| B7 battery/fences/version | MET | Direct full suite, pyflakes, help, version and probe checks pass; fences and EOL pass. |
| B8 falsification | MET | Four mutants run on copies: each intended test returned pytest rc=1; pristine control selectors all rc=0. |

## 4. Firsthand checks
1. **Forced-pin adaptations:** Compared all changed functions in `tests/test_exec1b_io_exec.py` against `aa3fc19`. The original test-function set is retained (`removed=[]`); 27 changed and 11 added. Inspected the adapted timeout/no-orphan test (record budget and process census remain), subprocess-shape test (`-I -B`, isolated env/cwd, `DEVNULL`, record timeout, one driver argv), zero-budget test (now also asserts no temp dir/writes), and `_RunSpy` JSONL protocol helper. The retained assertions express the same underlying invariants in batched form; no skip/deletion/weakened assertion found.
2. **Verdict parity and isolation:** Read `_io_exec_run_record` and `_IO_EXEC_DRIVER_SOURCE`. Stats keys remain `records_attempted`, `records_passed`, `records_failed`, `pairs_total`, `pairs_matched`, `gate_rejections`, `timeouts`; reason cap still uses `EXEC1B_MAX_REASONS`. Driver gives each pair fresh globals/builtins, `StringIO` stdio and argv, catches `SystemExit`/`BaseException`, restores stdio and argv in `finally`, then emits protocol using retained real stdout.
3. **Expected output non-disclosure:** Source writes `[pair_input for pair_input, _ in pairs]` only. The probe capture test inspected actual temporary `inputs.json`, driver source and spawn argv while the temp files existed; secret expected value absent.
4. **Timeout:** Probe real timeout preserved partial stdout and evaluated pair 0; `timeouts == 1`; failure identified first missing pair 1 at `1/2`. Existing timeout/no-orphan regression and full suite passed. `subprocess.run` is the sole child invocation and its timeout path kills/reaps; probe and test process census found no orphan.
5. **Gate:** Probe's 12 payloads were additionally compared against `aa3fc19` test assertions, where each explicitly asserts the old gate returned `None` (non-vacuous). New gate checks `node.attr` irrespective of receiver. `sys` remains allowlisted and positive legitimate-program controls pass.
6. **Battery:** Independently reran the exact pytest command: 1266 passed, 1 skipped. Pyflakes had zero findings; help exited 0; version is exact.
7. **Adversarial/source checks:** Probe directly exercised `__builtins__` subscript poisoning across pairs, stdout mutation, `sys.exit(0)/(1)`, argv/stdin per pair, expected-output secrecy, and frame-gate rejection. Reviewed driver restoration for stdin/stdout/stderr/argv, per-pair exception handling and real-stdout protocol separation: candidate prints target per-pair `StringIO`, so candidate JSON-looking lines cannot become parent protocol frames. Existing exception/return-without-output coverage remained and full suite passed. `--revise`, strategy seam and stats wiring are outside the edited harness area; diff/source inspection found no changes to those paths. Security comments now describe co-residence residual risk, mitigation, heuristic limitation and EXEC-1C direction.

## 5. Scope / byte-identity / EOL / coverage
Dirty scope is exactly the implementation plus the eight specified test files. Probe's base comparison confirms fenced files byte-identical, CA repository clean, version-pin-only changes in the pin files, and no CR bytes in changed task files. No test functions were removed/skipped; 27 changed and 11 added. The handoff and probe are present as base-to-HEAD additions and are not dirty changes from this QAQC run.

## 6. Falsification results
All four B8 mutants were applied to independent temporary copies. Pristine control pytest exit codes were `[0, 0, 0, 0]`. Mutants (a) shared builtins, (b) disabled frame gate, (c) disabled zero-budget guard, and (d) serialized expected outputs were each killed by the intended named test (`rc=1`, test reported FAILED). Probe total: 28 passed, 0 failed.

## 7. Failures
None.

## 8. Open flags for the next role
None. QAQC verdict is PASS.

## 9. HANDOFF RETURN
=== HANDOFF RETURN ===
TASK: EXEC-1B-BATCH — one-child batched in-process io_exec driver
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: aa3fc19
HEAD_AT_RETURN: ac3d0c8
TREE_AT_RETURN: 9 modified, 0 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-BATCH_iter1_qa.md
BATTERY:
  pytest:           PASS 1266 passed, 1 skipped
  pyflakes:         PASS exit 0
  version:          PASS 0.9.0-exec1b2
  help:             PASS exit 0
  ca-untouched:     PASS clean
  scope:            CLEAN
  eol:              CLEAN
PROBE:
  probe_batch.py:   PASS 28/28
HAND_CHECKS:
  - forced-pin adaptations non-weakening — yes; 27 retained/adapted functions, none removed, 11 new tests
  - verdict parity + driver isolation — confirmed; source review and real probe
  - expected outputs never in child — confirmed; actual captured inputs/driver/argv inspected
  - timeout partial stdout + no orphan — confirmed; pair 0 matched, timeout=1, pair 1 first missing; no orphan
  - gate hardening non-vacuous + no over-reject — confirmed; prior gate accepts all 12, positive legitimate programs pass
  - battery reproduced — pytest 1266 passed/1 skipped; pyflakes exit 0; help exit 0; version exact
CRITERIA:
  B1 .. B8          MET — one child/input secrecy; isolation; timeout; parity; gate; tests; battery/fences/version; four mutants killed
MUTANTS:
  (a) shared builtins — KILLED
  (b) no frame-attr gate check — KILLED
  (c) no zero-budget guard — KILLED
  (d) expected outputs in inputs.json — KILLED
FINDINGS:
  None.
VERDICT: PASS
=== END RETURN ===
