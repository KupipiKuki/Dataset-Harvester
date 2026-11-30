# TEST-1 — CODER report

Date: 2026-11-30. Task: post-closure TEST-1 (owner decision D-10 adopting the
D4-optional probe-sentinel pin). Change-set fences honored: this task is
TEST-ONLY — `tests/test_remediation_test1.py` plus this report. No
change to `gemma_dataset_harvester.py`, configs, docs, or
`qa_qc/probe_findings.py`; nothing committed.

## Iteration 2 — auditor REQUIRED-CHANGES

The auditor rejected iteration 1 with one material gap and one doc
correction; both applied in this iteration. No file outside the fences
was touched.

**RC1 — the "sentinel ignores evidence" gap (material).** The iteration-1
pins covered "sentinel exits 0 in the fixed state" but not "sentinel
exits 1 when a defect re-confirms". An unconditional `sys.exit(0)` in
the sentinel branch — codes still distinct (default still exits 1),
strings still intact — passes ALL four iteration-1 pins while the CI
gate goes blind (the auditor reproduced this; the new test now fails
that mutant, see the executed non-vacuity below). Added
`test_sentinel_exits_one_when_a_defect_reconfirms(tmp_path)`:

1. Copies `gemma_dataset_harvester.py` from the repo root into
   `tmp_path` (the temp "repo dir").
2. Replaces exactly `isinstance(node, (ast.FunctionDef,
   ast.AsyncFunctionDef))` → `isinstance(node, ast.FunctionDef)` (the
   P2b async-slicer defect), hard-asserting the target occurs exactly
   once (`module_text.count(old) == 1`) and failing loudly on source
   drift — the test can never pass vacuously on a no-op mutation.
3. Writes the mutated copy. No `__init__.py` needed (the probe inserts
   the repo dir at `sys.path[0]`).
4. Runs the REAL probe script with an explicit repo dir —
   `[sys.executable, str(PROBE_SCRIPT), str(tmp_path), "--expect-fixed"]`
   — via the same `_run_probe` discipline (capture, `encoding="utf-8"`,
   `errors="replace"`, `timeout=180`, `check=False`), deliberately NOT
   the module-scoped `sentinel_run` fixture.
5. Asserts: `returncode == 1`; exactly one line starting
   `[BUG-CONFIRMED]` and it contains `P2b`; exactly 12 lines starting
   `[INFO]` (`PROBE_COUNT - 1`); stdout contains `PROBES COMPLETE:
   1/13`; stdout contains `regression` and `1 probe(s) re-confirmed`
   (the sentinel's failure wording). An inline comment names the pin as
   the "sentinel ignores evidence" failure-mode pin.

Observed first-run behavior of the new pin: the P2b revert re-confirms
exactly one probe (`[BUG-CONFIRMED] P2b async def functions are never
harvested (only ast.FunctionDef checked) ...`), the other 12 stay INFO,
summary `PROBES COMPLETE: 1/13 suspected defects confirmed.`, sentinel
line `SENTINEL: regression - 1 probe(s) re-confirmed - exit 1`, exit 1.

**RC2 — docstrings now match the enforced coverage.** The module
docstring gained an explicit failure-mode → owning-test map:

- INVERSION (sentinel exits 1 in the fixed state / default exits 0
  there) → the C1/C2 pair (`test_default_mode_exits_one_after_all_fixes`,
  `test_sentinel_exits_zero`).
- BOTH-CODES-AGREE (both modes return the same code) →
  `test_sentinel_inverts_the_default_exit` (relation assert).
- WORDING (self-description lost) →
  `test_sentinel_output_states_the_inverted_contract` + the
  failure-wording asserts in the re-confirm test.
- SENTINEL-IGNORES-EVIDENCE (constant 0 with distinct codes) →
  `test_sentinel_exits_one_when_a_defect_reconfirms`.

`test_sentinel_inverts_the_default_exit`'s docstring no longer claims
the neuter class: it now states it pins ONLY the codes-agree class and
points the constant-0 class at the new test (iteration 1's claim that
the relation assert catches "both modes exit 0 (sentinel neutered)"
was exactly the over-claim the auditor falsified). The module
docstring's non-vacuity paragraph was corrected the same way and now
records the EXECUTED falsification below.

### Executed non-vacuity (outside the repo — nothing in the repo touched)

Sandbox: `%TEMP%\test1_iter2_nonvacuity\` (kept for QAQC inspection)
containing `probe_real.py` (pristine probe copy), `probe_neutered.py`
(pristine copy with the sentinel branch's `sys.exit(0 if confirmed ==
0 else 1)` replaced — exactly 1 occurrence — by an unconditional
`sys.exit(0)`; strings untouched), and `repo_defect\` (pristine module
copy per run; the P2b revert applied by the replay itself). The one-off
`replay_test_logic.py` replays the new test's assertion logic verbatim
(the same six assertions, same subprocess discipline).

Control — REAL probe, P2b-reverted module (observed output):

```
  PASS  returncode == 1
  PASS  exactly one [BUG-CONFIRMED] line, containing P2b
  PASS  exactly 12 [INFO] lines
  PASS  stdout contains 'PROBES COMPLETE: 1/13'
  PASS  stdout contains 'regression'
  PASS  stdout contains '1 probe(s) re-confirmed'
observed returncode = 1
observed SENTINEL: regression - 1 probe(s) re-confirmed - exit 1
REPLAY RESULT: all assertions HOLD -> the real test PASSES on this probe
```

Neutered probe — sentinel branch an unconditional `sys.exit(0)`, same
inputs (observed output):

```
  FAIL  returncode == 1
  PASS  exactly one [BUG-CONFIRMED] line, containing P2b
  PASS  exactly 12 [INFO] lines
  PASS  stdout contains 'PROBES COMPLETE: 1/13'
  PASS  stdout contains 'regression'
  PASS  stdout contains '1 probe(s) re-confirmed'
observed returncode = 0
observed SENTINEL: regression - 1 probe(s) re-confirmed - exit 1
REPLAY RESULT: assertion(s) FAILED -> the real test FAILS on this probe (non-vacuous)
```

The neutered run also exhibits the hazard perfectly: the process still
PRINTS "regression - 1 probe(s) re-confirmed - exit 1" while exiting 0 —
wording pins alone cannot catch the lie; only the exit-code assertion
does. In pytest the new test would fail at `assert
reconfirm_run.returncode == 1`.

### Iteration-2 battery

1. `python -m pytest tests -q` → `642 passed, 1 skipped in 73.64s`
   (expected 642 = 637 + 5).
2. `python -m pytest tests/test_remediation_test1.py -v` → `5 passed in
   8.90s` (four iteration-1 pins + the new re-confirm pin; the four
   retain their names and assertions, unchanged).
3. `python -m pyflakes gemma_dataset_harvester.py tests
   qa_qc/probe_findings.py` → no output, exit 0.
4. `python qa_qc/probe_findings.py` → `PROBES COMPLETE: 0/13 suspected
   defects confirmed.`, `DEFAULT_EXIT=1`;
   `python qa_qc/probe_findings.py --expect-fixed` → `SENTINEL: all
   probes fixed (0 confirmed) - exit 0`, `SENTINEL_EXIT=0`.
5. Tree audit (corrected `--expect ""`, see D1/D2/D3 below), final run:

   ```
   [1] SCOPE
     tracked modified : 1 (expected 0)
       UNEXPECTED COMPLETION_SUBPLAN.md
     untracked        : 4 (all allowed)
     untracked: PASS
   [2] BYTE-IDENTITY (content identity vs HEAD)
       MISMATCH COMPLETION_SUBPLAN.md: content differs from HEAD
   [3] EOL (CR = 0 in every modified/untracked text file)
       CR=1    qa_qc/reports/TEST-1_iter1_audit.md
   === VERDICT ===
     FAIL scope: modified file(s) outside --expect: COMPLETION_SUBPLAN.md
     FAIL byte-identity: change outside --expect: COMPLETION_SUBPLAN.md
     FAIL eol: CR present in qa_qc/reports/TEST-1_iter1_audit.md
   TREE AUDIT: FAIL
   ```

   Residual-failure attribution: every FAIL line names a file this
   task's fences forbid touching — the orchestrator's pre-existing
   dirty `COMPLETION_SUBPLAN.md` (D2) and the auditor's own
   `TEST-1_iter1_audit.md`, which arrived untracked between iterations
   carrying a stray CR (D3). This task's own files —
   `tests/test_remediation_test1.py` and
   `qa_qc/reports/TEST-1_iter1_coder.md` — are inside the allowed
   untracked prefixes and EOL-clean (`untracked: PASS`; the only CR
   offender is the auditor's file).

## Iteration 1 — original delivery


## TASK

TEST-1 — add the missing regression pin for the probe sentinel's inverted
exit semantics.

`qa_qc/probe_findings.py` owns two deliberately different exit contracts
(module docstring, lines 10–21):

- **default mode**: exit 0 only while ALL 13 defects reproduce (the
  audit-era state). Post-remediation it prints
  `PROBES COMPLETE: 0/13 suspected defects confirmed.` and exits **1** —
  the correct post-fix state, which CI must never gate on.
- **`--expect-fixed` sentinel** (R-16): the inverted assertion — exit **0**
  only when all 13 probes print INFO (`SENTINEL: all probes fixed
  (0 confirmed) - exit 0`); any BUG-CONFIRMED line exits 1. This is the
  mode CI gates on.

CI runs the sentinel, but no test in `tests/` pinned these semantics, so a
refactor that inverted/neutered an exit code — or made CI run the sentinel
in default mode, where exit 0 means "all defects reproduce" — would pass
silently. Durable ruling D4 left the pin optional; D-10 adopted it.

## FILES CHANGED

- `tests/test_remediation_test1.py` (NEW, 5 tests + 2 module-scoped
  subprocess fixtures; iteration 2 added the re-confirm pin and the
  docstring corrections): the regression pin described above. Resolves
  `Path(__file__).resolve().parents[1] / "qa_qc" / "probe_findings.py"`
  (absolute, never cwd-dependent; the probe script self-anchors its repo
  the same way), runs it OUT OF PROCESS via
  `subprocess.run([sys.executable, script, ...], capture_output=True,
  encoding="utf-8", errors="replace", timeout=180, check=False)` and
  asserts on exit codes, the summary/sentinel lines, and per-probe line
  counts — never on timing.
- `qa_qc/reports/TEST-1_iter1_coder.md` (NEW): this report.

Nothing else touched: byte-identity vs HEAD for every other tracked file
holds (corrected tree-audit evidence below; the single modified file it
reports is the parent session's own `COMPLETION_SUBPLAN.md`, see D2).

## APPROACH

Root cause → fix mapping: the hazard is not a code defect but an UNPINNED
process contract — the sentinel's inverted exit semantics existed only in
the probe script's docstring and in CI's invocation, with nothing in the
pytest suite failing if they drifted. The fix converts that contract into
four executable pins that observe the REAL `sys.exit` boundary by running
the probe script out of process exactly as CI does (a fresh interpreter via
`sys.executable`, output captured, exit code compared). Test 1 pins the
default mode's correct post-remediation nonzero exit (1) together with the
zero-confirmed summary and 13× `[INFO]`; test 2 pins the sentinel's exit 0
with its success line; test 3 pins the INVERSION as a relation
(default == 1, sentinel == 0, codes differ) so both failure modes D-10
guards against — both-modes-0 (sentinel neutered) and both-modes-1
(sentinel re-inverted onto default semantics) — fail loudly; test 4 pins
the sentinel's self-describing output ("all probes fixed", "0 confirmed")
so the pin is on the documented contract, not an incidental string.
Two module-scoped fixtures run the probe exactly once per mode and share
the results across all four tests (2 subprocess runs total, ~4.4s;
a single probe run measures ~2.4s, far under the 180s ceiling).

## ACCEPTANCE CRITERIA

(From the TEST-1 required-change spec; "Tests:" items C1–C4.)

- **C1** — "`test_default_mode_exits_one_after_all_fixes` — default mode
  returns 1 and stdout contains `PROBES COMPLETE: 0/13 suspected defects
  confirmed.` and prints `[INFO]` 13 times."
  MET: asserts `returncode == 1`, the exact summary line,
  `len(info_lines()) == 13` (lines starting `[INFO]`), and — stricter than
  required — `"[BUG-CONFIRMED]" not in stdout` (13 INFO lines with zero
  BUG-CONFIRMED lines = all 13 probes print INFO). Evidence: pytest
  `test_default_mode_exits_one_after_all_fixes PASSED`; battery command 4
  hand-confirms the same contract outside pytest
  (`PROBES COMPLETE: 0/13 suspected defects confirmed.` / `DEFAULT_EXIT=1`).
- **C2** — "`test_sentinel_exits_zero` — `--expect-fixed` returns 0 and
  stdout contains `SENTINEL: all probes fixed (0 confirmed) - exit 0`."
  MET: asserts `returncode == 0` and the exact sentinel success line on
  stdout (plus the same no-BUG-CONFIRMED belt-and-braces). Evidence: pytest
  `test_sentinel_exits_zero PASSED`; battery command 5
  (`SENTINEL: all probes fixed (0 confirmed) - exit 0` / `SENTINEL_EXIT=0`).
- **C3** — "`test_sentinel_inverts_the_default_exit` — assert the two codes
  differ (`default == 1`, `sentinel == 0`), so a refactor that makes both
  return 0 (or both 1) fails."
  MET: pins `default_run.returncode == 1`, `sentinel_run.returncode == 0`,
  and the explicit `default_run.returncode != sentinel_run.returncode`
  relation over the two shared fixture runs. Evidence: pytest
  `test_sentinel_inverts_the_default_exit PASSED`. Falsification thought
  experiment: swapping the two exit codes in probe_findings.py flips both
  first asserts; neutering the sentinel to exit 0 unconditionally leaves
  this test green but fails C3's relation only if default also became 0 —
  hence both pins are needed; a both-1 or both-0 drift fails C3 directly.
  (Iteration-2 note: the auditor showed the constant-0 neuter keeps this
  test green too — that "sentinel ignores evidence" class is owned by
  the re-confirm pin, see the iteration-2 section; the docstring of this
  test was corrected accordingly and no longer claims the neuter class.)
- **C4** — "`test_sentinel_output_states_the_inverted_contract` — the
  sentinel's output names the expectation (e.g. contains 'all probes
  fixed' and '0 confirmed'), so the pin is on the documented contract, not
  an incidental string."
  MET: asserts `"SENTINEL:" in out`, `"all probes fixed" in out`,
  `"0 confirmed" in out` — the semantic components of the documented
  contract rather than one brittle full-line literal. Evidence: pytest
  `test_sentinel_output_states_the_inverted_contract PASSED`.

Hermeticity (spec requirement): the probe script is offline, reads only
the repo, and writes only OS-temp SQLite/scratch files
(`tempfile.TemporaryDirectory`); assertions are on exit codes, contract
lines and line counts — no timing, no network, no cwd dependence (script
path resolved from `__file__`; probe self-anchors its repo root). The
conftest autouse freshness/seam fixtures are inert here (nothing is
patched in-process; the probe runs in its own interpreter).

## VERIFICATION (iteration-1 battery)

Historical iteration-1 run; the FINAL battery (5 tests, 642 passed) is in
the "Iteration 2" section above.

Mandatory battery, run from the repo root (observed values):

1. `python -m pytest tests -q`
   → `641 passed, 1 skipped in 63.59s` — exactly the expected
   637 + 4 (baseline was `637 passed, 1 skipped in 58.83s` before this
   change); no existing test weakened.
2. `python -m pytest tests/test_remediation_test1.py -v`
   → `4 passed in 4.41s`:
   `test_default_mode_exits_one_after_all_fixes PASSED`,
   `test_sentinel_exits_zero PASSED`,
   `test_sentinel_inverts_the_default_exit PASSED`,
   `test_sentinel_output_states_the_inverted_contract PASSED`.
3. `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`
   → no output, exit 0.
4. `python qa_qc/probe_findings.py`
   → `PROBES COMPLETE: 0/13 suspected defects confirmed.`, `DEFAULT_EXIT=1`.
5. `python qa_qc/probe_findings.py --expect-fixed`
   → `SENTINEL: all probes fixed (0 confirmed) - exit 0`, `SENTINEL_EXIT=0`.
6. Tree audit — see DEVIATIONS D1/D2 (mandated invocation FAILs on stale
   inputs, not on this change-set; corrected invocation isolates the
   change-set as clean).

## FALSIFICATION

**Test-only task; non-vacuity first argued (iteration 1), then EXECUTED
(iteration 2).** There is no product code change to falsify. The pins'
non-vacuity:

- The fixed-state pins assert the hand-verified OBSERVED contract
  (battery commands 4 and 5 reproduce the exact exit codes and output
  lines outside pytest, so QAQC's manual re-run has a baseline to
  compare against).
- They exercise the real `sys.exit` boundary of a child interpreter, not
  an in-process emulation — no import-time shortcut can satisfy them.
- C3's relation assert fails only when the two codes AGREE; C1 would
  fail if default mode regressed to exit 0 or if any of the 13 probes
  reverted to BUG-CONFIRMED; C2 would fail if the sentinel regressed to
  exiting 1 while defects are fixed; C4 fails if the sentinel line loses
  its self-description.
- **Executed (iteration 2):** the auditor's neuter mutant — sentinel
  branch an unconditional `sys.exit(0)`, codes/strings otherwise
  untouched — passes all four fixed-state pins but FAILS the new
  re-confirm pin. Proven outside the repo by replaying the new test's
  assertion logic against a TEMP probe copy (control: all assertions
  HOLD on the real probe; neutered: the `returncode == 1` assertion
  FAILS, observed returncode 0 — full output in the iteration-2
  section). The iteration-1 claim that the four pins covered the
  swap/neuter hazard was therefore falsifiable and partially false; the
  fifth pin closes the remaining class.
- Sanity: a single probe run is ~2.4s, so the 180s timeout only bites a
  genuine hang, and the fixtures guarantee the pins observe real process
  launches (three kinds total: default, fixed-state sentinel,
  re-confirm sentinel).

## DEVIATIONS

- **D1 — mandated tree-audit `--expect` list is stale boilerplate.** The
  mandated command declares `gemma_dataset_harvester.py`,
  `tests/test_remediation_r6.py`, `tests/test_remediation_r16.py`,
  `tests/test_remediation_r9.py` as expected-modified, but those files
  were committed in the R-cycle/LIVE-4 commits (HEAD = `6da1d14`) and are
  correctly UNMODIFIED for this test-only task — the audit flagged them
  `MISSING`/`NOT-MODIFIED` and returned `TREE AUDIT: FAIL`. Same failure
  class as LIVE-4 iteration 1 (their D1: the boilerplate lagged the task's
  actual change-set; corrected there by appending the r9 file, QAQC
  upheld). For a test-only task the honest `--expect` is the EMPTY set.
  Mandated invocation, final run (observed, abridged to the verdict):
  `tracked modified : 1 (expected 4)` → `UNEXPECTED COMPLETION_SUBPLAN.md` +
  `MISSING` all four declared files; `untracked : 2 (all allowed)`; `eol:
  PASS`; `TREE AUDIT: FAIL` (exit 1).
- **D2 — `COMPLETION_SUBPLAN.md` is modified in the working tree by the
  parent orchestrator session** (11 insertions; its own journal entry
  "2026-11-30 — HYG-1 done; TEST-1 in the cycle: pin qa_qc/probe_findings.py's
  default exit 1 and --expect-fixed exit 0..."). That modification PRE-DATES
  this subagent and is the parent session's live plan state. My fences
  forbid touching it; reverting or staging it would destroy the parent's
  state and is out of scope. Corrected invocation (empty `--expect`), final
  run — observed verbatim:

  ```
  === TREE AUDIT ===
  [1] SCOPE
    tracked modified : 1 (expected 0)
      UNEXPECTED COMPLETION_SUBPLAN.md
    untracked        : 2 (all allowed)
    untracked: PASS
  [2] BYTE-IDENTITY (content identity vs HEAD)
      MISMATCH COMPLETION_SUBPLAN.md: content differs from HEAD
  [3] EOL (CR = 0 in every modified/untracked text file)
    checked 3 text file(s), 0 binary skipped
    eol: PASS
  === VERDICT ===
    FAIL scope: modified file(s) outside --expect: COMPLETION_SUBPLAN.md
    FAIL byte-identity: change outside --expect: COMPLETION_SUBPLAN.md
  TREE AUDIT: FAIL
  ```

  i.e. BOTH failures name ONLY the orchestrator's pre-existing journal;
  `tracked modified : 1 (expected 0)` (the 1 = the orchestrator's file),
  `untracked: PASS` (my two new files are the only untracked ones, both
  allowed) and `eol: PASS` (both have CR = 0). Excluding the parent
  session's own dirty journal, this task's change-set is exactly
  `{untracked: tests/test_remediation_test1.py,
  qa_qc/reports/TEST-1_iter1_coder.md}` — both inside the allowed
  prefixes. QAQC verdict should treat the audit's residual FAIL as
  environmental (pre-existing orchestrator dirty state), not as a coder
  scope violation.
- **D3 — `qa_qc/reports/TEST-1_iter1_audit.md` (the auditor's own
  rejection report) arrived untracked between iterations carrying a
  stray CR** (`CR=1` in the audit's EOL check). Not my file, not in my
  fences; my files (`tests/test_remediation_test1.py`,
  `qa_qc/reports/TEST-1_iter1_coder.md`) are EOL-clean. Like D2, this
  residual FAIL is environmental and should not count against the coder
  change-set.

## NOTES/RISKS

- The pins hardcode the two contract strings and the probe count 13. If a
  future task legitimately adds/renumbers probes or rewords the summary,
  these tests fail until updated IN THE SAME CHANGE — that friction is the
  point (contract changes must be conscious; D-10's hazard was silent
  drift).
- The re-confirm pin anchors the P2b revert to the slicer's exact
  `isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))` text and
  hard-asserts it occurs exactly once — a slicer refactor re-anchors the
  pin loudly (the assert message says so), never vacuously. The revert is
  surgical by construction: probes other than P2b exercise only plain
  `def` slicing or code paths untouched by the node-type check, and the
  observed run confirms exactly 1/13 re-confirmed.
- `encoding="utf-8", errors="replace"` on the captured stream: the current
  probe output is pure ASCII (exact matching), and a future non-ASCII
  detail line can no longer crash a pin with a decode error regardless
  of the child interpreter's console encoding.
- Module-scoped fixtures share one subprocess run per mode across the
  fixed-state tests (2 launches); the re-confirm test adds its own
  launch with a per-call `timeout=180`. Whole file: `5 passed in 8.90s`.
  Any timeout fails loudly (not silently).
- The executed-non-vacuity sandbox is kept (outside the repo) at
  `%TEMP%\test1_iter2_nonvacuity\` for QAQC inspection; it is not part
  of the repo change-set.
- Nothing was committed or staged: the new test file and this report are
  deliberately left untracked, both covered by the audit's
  `--allow-untracked` prefixes.

## HANDOFF RETURN (iteration 2)

```
=== HANDOFF RETURN ===
TASK: TEST-1 iter2 — close the auditor's sentinel-ignores-evidence gap
  (fifth pin: sentinel exits 1 when a defect re-confirms) + docstring
  corrections
BATTERY:
  python -m pytest tests -q
    -> 642 passed, 1 skipped in 73.64s   (expected 642 = 637 + 5)
  python -m pytest tests/test_remediation_test1.py -v
    -> 5 passed in 8.90s (4 unchanged iteration-1 pins + the new
       test_sentinel_exits_one_when_a_defect_reconfirms)
  python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
    -> (no output) exit 0
  python qa_qc/probe_findings.py
    -> "PROBES COMPLETE: 0/13 suspected defects confirmed."  DEFAULT_EXIT=1
  python qa_qc/probe_findings.py --expect-fixed
    -> "SENTINEL: all probes fixed (0 confirmed) - exit 0"   SENTINEL_EXIT=0
  python qa_qc/tree_audit.py --expect "" --allow-untracked
    "...,tests/test_remediation_test1.py,...,qa_qc/reports/" ...
    -> tracked modified : 1 (expected 0) [UNEXPECTED COMPLETION_SUBPLAN.md];
       untracked : 4 (all allowed); MISMATCH COMPLETION_SUBPLAN.md;
       CR=1 qa_qc/reports/TEST-1_iter1_audit.md; TREE AUDIT: FAIL —
       every FAIL line names a file OUTSIDE this task's fences
       (orchestrator's dirty journal D2, auditor's own report D3)
CRITERIA:
  RC1 (new pin) -> MET: test_sentinel_exits_one_when_a_defect_reconfirms
     copies the module to tmp_path, applies the P2b revert with
     count(old)==1 hard-assert (drift fails loudly, no vacuous pass),
     runs the REAL probe as [sys.executable, PROBE_SCRIPT, tmp_path,
     "--expect-fixed"] with the shared subprocess discipline (NOT the
     module fixture), asserts exit 1, exactly one [BUG-CONFIRMED] P2b
     line, 12 [INFO] lines, "PROBES COMPLETE: 1/13", "regression",
     "1 probe(s) re-confirmed". Observed: exit 1, P2b sole re-confirm,
     "SENTINEL: regression - 1 probe(s) re-confirmed - exit 1".
  RC2 (docstrings match coverage) -> MET: module docstring now maps
     INVERSION->C1/C2, BOTH-CODES-AGREE->C3, WORDING->C4, SENTINEL-
     IGNORES-EVIDENCE->the new test;
     test_sentinel_inverts_the_default_exit states it pins ONLY the
     codes-agree class and points constant-0 at the new pin.
  Non-vacuity (executed, outside the repo) -> MET: TEMP sandbox with
     probe_real.py / probe_neutered.py (sentinel = unconditional
     sys.exit(0), strings untouched) + per-run pristine module copy;
     replay of the new test's assertion logic:
       control (real probe)  -> 6/6 assertions HOLD, exit 1
       neutered probe        -> FAIL returncode == 1 (observed 0) while
                                still PRINTING "regression - 1 probe(s)
                                re-confirmed - exit 1" -> the real test
                                fails on the neuter (non-vacuous)
  Regression: the four iteration-1 pins unchanged and green; full suite
     642 passed, 1 skipped; pyflakes 0; both probe modes correct.
FILES_CHANGED:
  tests/test_remediation_test1.py         (5 tests; new re-confirm pin +
                                          docstring corrections)
  qa_qc/reports/TEST-1_iter1_coder.md     (this report, iter-2 section)
TESTS_ADDED:
  test_sentinel_exits_one_when_a_defect_reconfirms   (sentinel-ignores-
  evidence class: real P2b re-confirm must flip the sentinel to exit 1)
APPROACH: The auditor's mutant (unconditional sys.exit(0) in the sentinel
  branch) leaves every fixed-state observable intact, so only a
  defect-carrying state can expose it; the new pin manufactures that
  state (P2b async-slicer revert in a temp repo copy), drives the REAL
  probe against it in sentinel mode, and demands the full failure
  contract (exit 1, 1x BUG-CONFIRMED P2b, 12x INFO, 1/13 summary,
  regression wording). Docstrings now name the owner of each D-10
  failure mode instead of over-claiming coverage.
FALSIFICATION: EXECUTED (outside the repo): the new test's assertion
  logic passes 6/6 against the real probe on a P2b-reverted module and
  FAILS on the neutered-probe copy at `returncode == 1` (observed 0,
  wording still printed) — the pin catches the auditor's mutant;
  sandbox kept at %TEMP%\test1_iter2_nonvacuity\ for QAQC inspection.
DEVIATIONS: D1 stale mandated tree-audit --expect (corrected to "",
  precedent LIVE-4 iter1 D1); D2 orchestrator's pre-existing dirty
  COMPLETION_SUBPLAN.md; D3 auditor's own TEST-1_iter1_audit.md arrived
  untracked with CR=1 — all three outside this task's fences.
RISKS: the P2b mutation target is anchored to the slicer's exact
  isinstance text (re-anchored loudly on drift, never vacuously); the
  contract strings/count 13 remain deliberate hardcodes; conftest
  autouse fixtures inert under subprocess isolation; nothing committed.
VERDICT: COMPLETE
```
