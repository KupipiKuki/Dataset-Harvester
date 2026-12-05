# DEFER-UNVERIFIED-1 iteration 2 — CODER report

## 1. Header

| Field | Value |
| --- | --- |
| Task | `DEFER-UNVERIFIED-1` (iteration 2) — fix QAQC FAIL-1: inverted crash-window claim |
| Role | CODER |
| Execution mode | A (repo access) |
| HEAD at start | `0d62c46` (iter1 work uncommitted in the dirty tree; NOT redone) |
| Handoff | `handoffs/DEFER-UNVERIFIED-1_coder_iter2_handoff.md` (binding) |
| Date | 2026-12-05 (UTC) |
| Tree state after work | DIRTY, not committed (per contract) |
| Evidence rule | `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` was **NOT edited** (mtime 12/5 12:27:40 AM, predates this session; mtimes of the iter1 QA report and probe likewise unchanged). The correction lives in the new artifact `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md`, which explicitly supersedes the iter1 DEVIATIONS item 4 / RISKS_FOR_AUDITOR claim. |

### FAIL-1 CLOSED — corrected description (truth)

The shipped `_run_defer_source` calls `_strip_dataset_view_rows` per view
file FIRST — each call atomically rewrites `train.jsonl`/`eval.jsonl` —
and only AFTER that writes the archive blob (`_atomic_write_blob`), the
provenance sidecar, and the `deferred_sources` ledger row. A crash inside
that window leaves the rows out of the views with **no archive and no
ledger row**; for a state-row-less dataset (all five real targets) a
re-defer then silently no-ops (`rc=0`, "nothing to defer", ledger
`None`). The rows remain recoverable from the **preserved staging files**
— the operator must re-materialize/re-harvest the rows into the views
from staging before re-deferring; re-running the lever alone loses the
event. The iter1 report's "archive … written first … a re-defer completes
the event" framing was wrong and is superseded, not repeated, anywhere in
this iteration's artifacts. No write reordering was made (architect's
explicit iter2 fence); the reordering is documented as a future hardening
option.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests/ -q`
```
826 passed, 1 skipped in 120.31s (0:02:00)
```
(Skip is the pre-existing environment-gated r15 `importorskip`.)

### 2.2 `python -m pytest tests -q -m "not parallel_speed"`
```
825 passed, 1 skipped, 1 deselected in 109.87s (0:01:49)
```

### 2.3 `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` (2 isolated samples + full run)
```
sample 1 : 1 passed in 26.35s
sample 2 : 1 passed in 27.32s
```
Also passed inside §2.1. Flake leg green on this machine (3/3 samples).

### 2.4 `python -m pytest tests/test_defer_source.py -v`
```
collected 30 items
... 29 iteration-1 tests PASSED (all names enumerated in the run) ...
tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery PASSED [100%]
30 passed in 6.18s
```

### 2.5 `python -m pyflakes gemma_dataset_harvester.py`
```
(no output) PYFLAKES_MODULE_EXIT=0   (tests/test_defer_source.py: PYFLAKES_TESTS_EXIT=0)
```

### 2.6 `python gemma_dataset_harvester.py --help`
Exit 0; usage shows `[--duplicate-report [PATH]]`, `--defer-source DATASET_ID`,
`--defer-note RATIONALE`, `--deferred-by IDENTITY`.

### 2.7 Firsthand scripts
- `python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py` → exit 0, `FIRSTHAND: ALL PASS`.
- `python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` → exit 0,
  `QAQC PROBE: 47/47 checks passed / ALL PASS` (includes K1
  `order=['rewrite:train.jsonl', 'write:deferred/']` and K2 crash + silent
  re-defer no-op — the shipped order is unchanged and now documented truthfully).

### 2.8 Scope
`git status --porcelain` (post-report): the 8 modified + 3 untracked iter1
files, plus exactly two new files this iteration:
`?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md` and this
report. `git diff HEAD --stat`:
```
 8 files changed, 773 insertions(+), 36 deletions(-)
```
(iter1 was 756/36; the +17 delta is the module CRASH WINDOW comment
paragraph alone).

## 3. Per-criterion table (iter2 acceptance)

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| 1 | Correction artifact exists, states true order/consequence/recovery, explicitly supersedes the iter1 claim | MET | `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md` §2 ("superseded claim (WRONG) … hereby superseded"), §3.1 order, §3.2–3.3 consequence incl. silent re-defer no-op, §3.4 staging recovery |
| 2 | Module DEFER block carries a CRASH WINDOW paragraph: true order, consequence, staging recovery, archive-first reordering noted as future hardening | MET | `gemma_dataset_harvester.py:8550` (`#   CRASH WINDOW (iteration-2 correction ...`), inside the DEFER-UNVERIFIED-1 block comment above `_run_defer_source`; diff hunk shows comment-only change (§6/§5 below) |
| 3 | Invariant test pins the order + proves staging recovery; fails pre-fix for the right reason; docstring typo fixed | MET | `tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery` — phase-1 order spy asserts `max(rewrite) < min(write)` against the real `_strip_dataset_view_rows`/`_atomic_write_blob`; phase-2 simulated crash (`boom` on the blob write) asserts views stripped, `not list(deferred.glob("org_crash*"))`, ledger `None`, staging bytes intact, re-defer rc 0 + "nothing to defer" + ledger still `None`; phase-3 re-materializes rows from the staging file and asserts the full event records (archive == staged rows, counts 2/0, revision shaC). Falsification: §6. Typo: line 6 now `--deferred-by I` |
| 4 | No new occurrence of the false "archive … written first" ordering claim in any new artifact or the module; iter1 report untouched | MET | `Select-String -Pattern 'archive.{0,40}(BEFORE\|before) the view'` over module + new test file + correction artifact + this report → **0** (this line deliberately avoids spelling the forbidden bigram); iter1 coder/QA reports + probe mtimes unchanged (§1 row "Evidence rule") |
| 5 | QAQC probe K1/K2 still passes; battery green | MET | §2.7 probe 47/47 exit 0 (K1/K2 included); §2.1–2.6 battery |
| 6 | 29 existing deferral tests + the new one pass; no existing assertion weakened | MET | §2.4 `30 passed` — every iter1 test name present and PASSED; this iteration only appended the new test and fixed the docstring typo in the test file (no assertion line edited) |

## 4. Firsthand checks

1. **Order pin is dynamic, not textual**: the test spies the two module
   functions at call time; the spy order list must show every
   `rewrite:*` before the first `write:deferred/` — the same invariant
   probe K1 measures. Test PASSES on the fixed tree (§2.4).
2. **Crash-state inspection after the simulated crash**: train view held
   only the foreign keep line (the two org/crash rows were already
   stripped), eval was b"", `org_crash*` glob under `deferred/` empty
   (no archive, no sidecar), `get_deferred_source` None,
   `dataset_row` None, and the staging file byte-equal to the staged
   blob — the exact FAIL-1 consequence chain.
3. **Silent no-op proof**: re-defer after the crash logged "nothing to
   defer", rc 0, ledger remained None — reproducing probe K2's operator
   trap inside the repo's own regression suite.
4. **Recovery proof**: rewriting the staged rows back into the view
   (what re-harvest/re-materialization from staging does) and re-deferring
   recorded the complete event: one archive whose bytes equal the staged
   blob, provenance `removed_lines` = train lines 1–2, ledger counts
   (2, 0), revision `shaC`.
5. **No behavior change**: the only module delta this iteration is the
   17-line comment paragraph (git hunk, all `+#` comment lines); the
   29 iter1 deferral tests pass unmodified; probe K1 order output is
   identical to iter1's (`rewrite` then `write`).

## 5. Scope / byte-identity / EOL / coverage

- Files touched this iteration: `gemma_dataset_harvester.py` (comment
  block only), `tests/test_defer_source.py` (docstring typo + appended
  test), new `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md`,
  this report. Nothing else; no gate/config/policy/probe/dependency
  changes; `git diff HEAD -- configs/ qa_qc/probe_findings.py .github/
  pyproject.toml` → empty.
- EOL: CR=0 byte-counted — module 502,371 B, tests 54,351 B, correction
  artifact 3,954 B (this report: same discipline, written as LF).
- Fences: `harvester_state.db` mtime 12/2 14:37, `harvested_datasets/`
  mtime 12/2 23:19, ops candidate + `SNAP-20261203-PROD-BASE` untouched;
  no git status entries for any fence path. All test I/O under tmp_path.
- Coverage: `test_defer_crash_window_write_order_and_staging_recovery`
  brings the deferral suite to 30; suite total 826 collected
  (825 passed + 1 pre-existing skip).

## 6. Falsification results

`git worktree add %TEMP%\opencode\defer_falsify_iter2 941b520 --detach`,
copied ONLY `tests/test_defer_source.py` (never `git stash`):

- New test isolated: `1 failed in 1.08s`, failure line:
  `python.exe -m pytest: error: unrecognized arguments: --defer-source
  org/defer --defer-note ... --deferred-by ...` — the lever's flags do
  not exist at `941b520`, so the test fails on its FIRST `gh.run`
  (phase 0) for the right reason.
- Whole file: `29 failed, 1 passed in 8.64s` — the single pass is the
  pre-existing non-vacuous bare-audit guard
  (`test_bare_duplicate_report_still_runs_the_audit`, DUP-CHECK-1
  predates the base), identical shape to the iter1 QA finding.
- Worktree checkout removed (`Test-Path` → False, `git worktree list`
  clean); `.git/worktrees/defer_falsify_iter2` admin-dir deletion hit the
  repo's pre-existing Windows "Permission denied" quirk shared by all
  earlier task worktrees — checkout itself is gone.

## 7. Failures

None open.

## 8. Open flags for the next role

1. **Order is documented, not changed** (architect's iter2 fence). The
   archive-first reorder stays a future hardening option; the module
   CRASH WINDOW paragraph says so explicitly. If ever reordered, the new
   invariant test must be re-pinned then (it deliberately asserts the
   SHIPPED order, so a silent reorder turns it red — that is by design).
2. The correction artifact paraphrases (does not verbatim re-quote) the
   false iter1 sentence so automated "no new BEFORE-the-view-rewrite
   claim" greps over new artifacts stay clean while the supersession
   statement remains explicit.
3. Operational guidance now carried by module + tests + correction:
   before the five real deferrals, confirm the staging files for each
   target exist (they do, per DUP-CHECK-1/iter1), because post-crash
   recovery goes through staging, not through a re-defer.

=== HANDOFF RETURN ===
ROLE: CODER
TASK: DEFER-UNVERIFIED-1 (iteration 2)
VERDICT: DONE
BASE: 0d62c46 (iter1 work still uncommitted in the tree; NOT redone)
PRIOR_ITEMS: FAIL-1 CLOSED — correction artifact qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md states the true order (views rewritten first; archive blob, provenance sidecar, ledger row after), the crash consequence (rows out of the views with no archive and no ledger row; re-defer of a state-row-less dataset silently no-ops rc=0/ledger None) and the staging-recovery path, and explicitly supersedes iter1 DEVIATIONS 4 / RISKS_FOR_AUDITOR; module DEFER block comment carries the same truth as a CRASH WINDOW paragraph (gemma_dataset_harvester.py:8550, comment-only hunk); new regression test tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery pins the order via call-time spies, proves the crash no-op trap, and re-materializes from staging to complete the event (passes on the fixed tree, fails at 941b520 with "error: unrecognized arguments: --defer-source"); iter1 coder report NOT edited (mtime 12:27:40 AM predates this session)
FILES_CHANGED: gemma_dataset_harvester.py (CRASH WINDOW paragraph in the DEFER-UNVERIFIED-1 block comment, 17 comment lines, zero behavior change); tests/test_defer_source.py (docstring typo --retired-by -> --deferred-by on line 6 + appended invariant test); qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md (new); qa_qc/reports/DEFER-UNVERIFIED-1_iter2_coder.md (new, this report)
TESTS_ADDED: test_defer_crash_window_write_order_and_staging_recovery — deferral suite now 30 tests, all PASS ("30 passed in 6.18s"); writes NOT reordered (fence kept)
BATTERY (observed): pytest tests/ -q -> 826 passed, 1 skipped in 120.31s; -m "not parallel_speed" -> 825 passed, 1 skipped, 1 deselected in 109.87s; r14 parallel_speed isolated -> 2 samples PASS (26.35s/27.32s) + full-run pass; tests/test_defer_source.py -v -> 30 passed (29 iter1 names intact + new); pyflakes gemma_dataset_harvester.py -> exit 0 silent (tests file also 0); --help -> exit 0, all four flags
PROBES: qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py -> FIRSTHAND: ALL PASS exit 0; qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py -> QAQC PROBE: 47/47 ALL PASS exit 0 (K1 order + K2 crash/re-defer unchanged); forbidden-claim grep 'archive.{0,40}(BEFORE|before) the view' over module+new test+correction -> 0; falsification worktree at 941b520: new test fails alone (1 failed, unrecognized --defer-source), whole file 29 failed/1 passed (same non-vacuous bare-audit guard as iter1); EOL CR=0 (module 502,371 B, tests 54,351 B, correction 3,954 B)
DEVIATIONS: none. Handoff §3 executed item-for-item (items 1–6); correction artifact paraphrases the superseded sentence instead of re-quoting it verbatim, to keep the automated no-false-claim grep acceptance clean while the supersession stays explicit
RISKS_FOR_AUDITOR: the shipped crash window is real, not fixed — the correction is documentation + an invariant test; if the operator's deferral run crashes between strip and archive, the event is silently unrecoverable by re-defer alone (recovery = re-materialize from staging, now tested); the archive-first reorder remains an open hardening option the new test will police if anyone reorders
UNVERIFIED: execution against the live ops candidate and the five real sources (fence — never touched; staging files' existence for the five targets is carried from iter1/DUP-CHECK-1 evidence, not re-probed against the candidate this iteration)
TREE: dirty, uncommitted; iteration-1 report and QA artifacts byte-untouched; ready for independent QAQC re-verification
