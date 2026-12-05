# HARDEN-1 iteration 2 - CODER report

## 1. Header

| Field | Value |
|---|---|
| Task | `HARDEN-1` iteration 2 - reconcile the now-false re-materialization sentences |
| Role | CODER (implements one task + evidence; does not self-verify) |
| Execution mode | A (repo access) |
| Handoff | `handoffs/HARDEN-1_coder_iter2_handoff.md` (binding) |
| Base commit (dispatch) | `90d70f2` (iter-2 handoff commit); iteration-1 base `6e038eb` |
| Tree at start | dirty - iteration-1 change set in place, uncommitted |
| Tree at end | dirty, NOT committed (section 5) |
| Date | 2026-12-05 |
| Python / pytest | 3.14.6 (win32) / pytest 9.2.0 |
| Change class | comment/docstring ONLY (module doc blocks + docstrings + one test comment + one same-test docstring) - zero behavior/CLI/schema/version/pin/assertion change |

## 2. Commands run + trimmed output

### 2.1 Full battery - `python -m pytest tests/ -q` (2 samples; r14 leg is the known load flake)

```
sample A: 1 failed, 834 passed, 1 skipped in 132.65s (0:02:12)
          FAILED tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup
          (exit code 1)
sample B: 835 passed, 1 skipped in 129.64s (0:02:09)   (exit code 0)
```

The only red is the r14 `parallel_speed` wall-clock leg (2.3: isolated 2/2 green;
release split green). The exact assertion text of sample A was not captured in
the retained tail (output truncated to the summary lines); the failure name plus
both re-runs green characterize it as the known flake, judged per sample as the
handoff instructs (honest gap, see UNVERIFIED).

### 2.2 Release split - `python -m pytest tests -q -m "not parallel_speed"`

```
834 passed, 1 skipped, 1 deselected in 97.14s (0:01:37)   (exit 0)
```

Identical shape to iteration 1 (834/1/1) - no test added, removed or altered.

### 2.3 Flake leg isolated - `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` (2 samples)

```
sample 1: 1 passed in 27.02s     (exit 0)
sample 2: 1 passed in 26.38s     (exit 0)
```

### 2.4 Durability file - `python -m pytest tests/test_exclusion_durability.py -v`

```
9 collected: all PASSED
test_compaction_excludes_retired_and_deferred_sources PASSED
test_excluded_duplicate_does_not_consume_dedup_slot PASSED
test_exclusion_scoped_to_dataset_category PASSED
test_exclusion_sets_read_once_and_ledgers_not_mutated PASSED
test_second_compaction_byte_stable_with_exclusions PASSED
test_revise_reintegration_of_excluded_source_is_not_materialized PASSED
test_valid_gate_stays_clean_after_retirement_recompaction PASSED
test_empty_ledgers_keep_existing_semantics PASSED
test_hardening_version_and_schema_pins PASSED
============================== 9 passed in 3.67s ==============================   (exit 0)
```

### 2.5 `python -m pyflakes gemma_dataset_harvester.py`

```
(no output) py_compile exit: 0; pyflakes exit: 0
```

Also clean on the edited test file: `python -m pyflakes tests/test_defer_source.py` exit 0.

### 2.6 `python gemma_dataset_harvester.py --help`

```
current exit 0 bytes 12330 stderr 0
base    exit 0 bytes 12330 stderr 0
HELP BYTE-IDENTICAL
```

Comparison run in-process: `subprocess` captured RAW stdout bytes of the current
module vs the `6e038eb` module blob extracted to a temp dir (the temp copy's
`git hash-object` is `304b8eeec1a81b34ce0f40caec89b9ba124b7708`, identical to
`git rev-parse 6e038eb:gemma_dataset_harvester.py` - the base really is `6e038eb`;
`0.9.0-live12` in base copy: True). (An earlier PowerShell-file-redirection
variant was discarded because PS5 re-encodes redirects; the in-memory byte
comparison is the authoritative one. No candidate/release-package file touched.)

### 2.7 `git status --porcelain`

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-1_iter1_audit.md
?? qa_qc/reports/HARDEN-1_iter1_coder.md
?? qa_qc/reports/HARDEN-1_iter1_orchestrator_verify.md
?? qa_qc/reports/HARDEN-1_iter1_qa.md
?? qa_qc/reports/harden1_iter1_qa_probe.py
?? qa_qc/reports/logs/HARDEN-1_iter1_01_help_current.log
?? qa_qc/reports/logs/HARDEN-1_iter1_02_help_base.log
?? tests/test_exclusion_durability.py
```

Same six task files as iteration 1 (no new tracked file this iteration); other
roles' untracked `qa_qc` artifacts as before. Nothing committed (HEAD `90d70f2`).

### 2.8 `git diff HEAD --stat`

```
 gemma_dataset_harvester.py     | 91 ++++++++++++++++++++++++++++++------------
 tests/test_defer_source.py     | 20 +++++-----
 tests/test_duplicate_report.py |  2 +-
 tests/test_remediation_r16.py  |  7 +++-
 tests/test_remediation_r6.py   |  2 +-
 5 files changed, 83 insertions(+), 39 deletions(-)
```

Cumulative vs HEAD (= iteration-1 code change + iteration-2 doc reconciliation).
The four iter-1 pin files other than `test_defer_source.py` are byte-identical to
the iteration-1 state this iteration (my edits touched only the module and
`tests/test_defer_source.py`).

## 3. Per-criterion table (handoff section 2 acceptance + section 3 exact changes)

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| A1 | No present-tense compaction-re-materializes-ledgered-row claim remains in the module (changelog excepted) | MET | `grep 'would re-materialize|future compaction|later harvest re|later compaction re' gemma_dataset_harvester.py` -> **no matches**; remaining re-materialize hits are all current-truth or mechanism-free: :244 conditional (auditor finding 10 "no change required"), :853 changelog (excepted, states "can no longer re-materialize"), crash-window paragraph "the operator re-materializes ... from the PRESERVED STAGING FILES" (manual path, true), :9924 argparse help "re-materialized rows yield" (conditional, no mechanism attribution; argparse untouched) |
| A2 | Corrected text cites the live13 filter `:4042-4043` | MET | All four corrected locations cite it: module :1772, :1903, :8340, :8585; filter verified still physically at :4042-4043 by direct byte read after the edits (section 4.1) |
| A3 | `--help` byte-identical | MET | 2.6: raw stdout 12330 == 12330 bytes vs the `6e038eb` blob module, exit 0 both; no argparse-region hunk in the diff |
| A4 | `pytest tests -q -m "not parallel_speed"` green | MET | 2.2: 834 passed, 1 skipped, 1 deselected, exit 0 |
| A5 | `tests/test_exclusion_durability.py` 9/9 | MET | 2.4: 9 passed in 3.67s |
| A6 | Falsification at `6e038eb` still 8 failed / 1 passed (docs change does not alter it) | MET | 6.2: `8 failed, 1 passed in 2.35s`, same eight test names as iteration 1, pass = `test_empty_ledgers_keep_existing_semantics` |
| A7 | pyflakes exit 0 | MET | 2.5 |
| A8 | CR=0 (and UTF-8) | MET | 5: byte audit on all six touched files |
| C1 | Retirement block reconciled (~:8338) | MET | :8338-8345 now: "compaction is now LEDGER-AWARE - it filters ledgered (dataset, category) rows out of staging at :4042-4043, so a later harvest/revise compaction can no longer re-materialize a retired dataset's rows; the retire -> check -> promote ordering is therefore no longer required for durability (the gate report's retired_sources section remains the operator cross-check before promotion). The only re-appearance paths are a crash-window/manual restore, or removing the ledger row." PRESERVES lead-in (:8334-8337) and EXECUTION paragraph (:8347+) verbatim intact |
| C2 | Deferral LEDGER block reconciled (~:8583) | MET | :8583-8587 now: "Only a crash-window/manual restore brings ledgered rows back again (since HARDEN-1 compaction filters them at :4042-4043); such a re-deferral still writes a NEW archive and UPSERTS the row; the prior archive file stays on disk." |
| C3 | `set_retired_source` docstring (:1771 region) | MET | :1770-1775 now cite "a crash-window/manual restore is the only way rows return - compaction filters ledgered rows at :4042-4043"; same example removed |
| C4 | `set_deferred_source` docstring (:1902 region) | MET | :1901-1908 same correction; "(e.g. after a later compaction re-materialized them)" gone |
| C5 | `tests/test_defer_source.py:743` comment | MET | now two lines (:744-745 after the docstring grew by one): "simulate a crash-window/manual re-materialization with a direct view write - compaction now filters ledgered rows (:4042-4043)"; plus the same function's docstring (was :722) corrected to the same truth (see DEVIATIONS 1) |
| C6 | No behavior change / no version bump / no CLI change / no assertion change / no test weakening; iter-1 reports untouched | MET | Diff review: every changed line is comment or docstring prose; `HARVESTER_VERSION = "0.9.0-live13"` (:859) and `SCHEMA_VERSION = 10` (:779) unchanged; all 835 tests green (2.1B) with the same count as iter-1 full-green runs; iter-1 reports untracked and unmodified (2.7) |

## 4. Firsthand checks

### 4.1 Cited line numbers stay honest

Both module docstring edits (above :4042) are **line-count neutral** (6-for-6 and
8-for-8 replacement), so the filter the new text cites is verified by direct
byte read AFTER the edits to still sit exactly at `gemma_dataset_harvester.py:4042`
(`if str(rec.get("source_dataset") or "unknown") in excluded_sources:`) and
`:4043` (`continue`). The two lever comment blocks are below the filter; the
retirement block stayed 8 lines, the deferral block grew 3 -> 5 lines, so module
text below the deferral LEDGER block shifted **+2** (CRASH WINDOW paragraph now
:8589; module 10295 content lines). The module contains **no** internal `:NNNN` line
citations (grep `:\d{4}` -> zero hits), so nothing else references moved lines.

### 4.2 Acceptance grep

`re-materiali[sz]e|re-materiali[sz]ed|rows come back|future compaction|later harvest|later compaction`
over the module -> 8 hits, all reviewed: :243-244 (conditional module docstring,
auditor-cleared), :848-855 changelog (excepted), :1772/:1903/:8340/:8585 (my new
correct text, each citing :4042-4043), :8596+ (crash-window manual restore, true),
argparse help (untouched). No present-tense compaction-re-materializes-ledgered-row
claim remains.

### 4.3 What was deliberately NOT changed

- `gemma_dataset_harvester.py:9924` argparse help text ("re-materialized rows yield") -
  CLI surface fence; conditional phrasing, no false mechanism attribution.
- `gemma_dataset_harvester.py:244` module docstring - auditor finding 10: conditional,
  names no mechanism, "no change required".
- `tests/test_exclusion_durability.py:512-513` - the comment self-corrects in the next
  clause ("post-fix the retired row never comes back (pre-fix it does - the defect)");
  file is an iteration-1 artifact not in this handoff's change list.
- `tests/test_retire_source.py:313-315` "when rows reappear (e.g. a later compaction
  re-materialized them)" - same stale-attribution class as F3 but OUTSIDE the handoff's
  exact change list (file untouched in both iterations). Flagged below for the architect;
  SUPERSEDED by the follow-up (section 8.1) - reworded on the architect's instruction.

### 4.4 Help-output environment parity

Both `--help` captures were run by the same interpreter
(`C:\Users\jmc53\AppData\Local\Python\pythoncore-3.14-64\python.exe`) with the
base copy at its own temp dir under the identical filename, so the byte
comparison is like-for-like; the blob-hash equality pins the base content to
`6e038eb`.

## 5. Scope / byte-identity / EOL / coverage

- Files changed THIS iteration: `gemma_dataset_harvester.py` (four comment/docstring
  hunks: :1770-1775, :1901-1908, :8338-8345, :8583-8587) and
  `tests/test_defer_source.py` (docstring :722-727, comment :744-745). No other
  file touched; the other four tracked files carry the iteration-1 change set only.
- Every edited line is comment or docstring prose. No executable statement, pin,
  literal, marker, mark/skip/xfail or assertion changed (diff hunk-by-hunk review).
- `git status --porcelain` (2.7): exactly the six task files + other roles' untracked
  qa_qc artifacts. No probe/config/policy/workflow change; candidate/release package,
  `harvested_datasets/`, `harvester_state.db` untouched. Nothing committed (HEAD `90d70f2`).
- EOL/encoding byte audit: `gemma_dataset_harvester.py`, `tests/test_defer_source.py`,
  `tests/test_duplicate_report.py`, `tests/test_remediation_r16.py`,
  `tests/test_remediation_r6.py`, `tests/test_exclusion_durability.py` ->
  **CR=0** on all six, UTF-8 decodable on all six.
- No new dependencies. Iteration-1 coder/QA/auditor reports NOT edited (they remain
  the untracked artifacts exactly as written; this report is new).

## 6. Falsification results

### 6.1 Why it must be unchanged

The iteration-2 delta is comment/docstring text only; the filter, pins and version
constant that the durability file tests are byte-identical to iteration 1 (py_compile
+ full suite green), so the pre-fix behavior is untouched.

### 6.2 Worktree at `6e038eb` + only `tests/test_exclusion_durability.py`

```
git worktree add C:\Users\jmc53\AppData\Local\Temp\opencode\harden1_iter2_falsify 6e038eb
Copy-Item tests\test_exclusion_durability.py <wt>\tests\
python -m pytest tests/test_exclusion_durability.py -v
-> 8 failed, 1 passed in 2.35s   (exit 1)
FAILED test_compaction_excludes_retired_and_deferred_sources
FAILED test_excluded_duplicate_does_not_consume_dedup_slot
FAILED test_exclusion_scoped_to_dataset_category
FAILED test_exclusion_sets_read_once_and_ledgers_not_mutated
FAILED test_second_compaction_byte_stable_with_exclusions
FAILED test_revise_reintegration_of_excluded_source_is_not_materialized
FAILED test_valid_gate_stays_clean_after_retirement_recompaction
FAILED test_hardening_version_and_schema_pins   (assert shows 0.9.0-live12)
passed: test_empty_ledgers_keep_existing_semantics
```

Identical pass/fail set and reasons to iteration 1 (re-materialization shape, zero
ledger reads, live12 pin) - the docs change does not alter the falsification. The
worktree checkout dir was deleted after the run (`Test-Path` -> False) and
`git worktree list` no longer lists it; the `.git/worktrees/harden1_iter2_falsify`
admin residue could not be deleted ("Directory not empty" / "Permission denied" on
prune, same Windows residue class as the 16 pre-existing admin dirs from earlier
iterations, which were left untouched). `git stash` was never used.

## 7. Failures

None attributable to this change. Full-suite sample A failed only the known r14
`parallel_speed` wall-clock leg; isolated 2/2 green and full-suite sample B green.

## 8. Open flags for the next role

- r14: per-sample judgment (handoff); my session: isolated 2/2 passed, full suite 1/2
  passed with the single fail being the flake leg.
- Line drift +2 below the deferral LEDGER block (module now 10295 content lines): the iter-1
  audit's citations `:8587-8602` (CRASH WINDOW) and `:9922` (help) are now :8589-8604
  and :9924. Citations ABOVE the drift (filter :4042-4043, docstrings, retirement
  block :8338-8345) are unaffected and verified.
- Same-class stale prose intentionally left for the architect: `tests/test_retire_source.py:313`
  "(e.g. a later compaction re-materialized them)" and the lead-in of
  `tests/test_exclusion_durability.py:512` - both outside this handoff's exact change
  list; grep of tests for the old mechanism is otherwise clean.
- QAQC may re-verify the byte-level help comparison via
  `%TEMP%\opencode\harden1_iter2_help\help_{current,base}_raw.txt`.

## 8.1 Follow-up (architect request) - fold in the two same-class stale test comments

The architect directed folding in the two items previously flagged as
RISKS_FOR_AUDITOR (b), still doc/comment-only, same iteration 2:

1. `tests/test_retire_source.py:313` (`test_ledger_re_records_after_a_re_materialization`
   docstring): the parenthetical "(e.g. a later compaction re-materialized them)" replaced
   with the instructed wording "(a manual/crash-window restore — HARDEN-1 compaction filters
   ledgered rows at gemma_dataset_harvester.py:4042-4043)"; rewrapped to 5 docstring lines,
   all remaining docstring text verbatim. numstat 5 insertions / 3 deletions, all inside the
   docstring; assertions and the `>0` fact sentence untouched in substance.
2. `tests/test_exclusion_durability.py:512-513` comment: replaced with the instructed 3 lines
   "# a future compaction rebuilds the views but now filters ledgered / # (dataset, category)
   rows at gemma_dataset_harvester.py:4042-4043: / # the retired row never comes back (pre-fix
   it did — the defect)." Comment-only; no line of executable test code changed in this file.

Focused result (comment/docstring edits only; full release split re-run not required per the
architect, the earlier 2.1B/2.2 runs cover the unchanged code):

```
python -m pytest tests/test_defer_source.py tests/test_retire_source.py tests/test_exclusion_durability.py -q
-> 52 passed in 7.80s   (exit 0)

python -m pyflakes gemma_dataset_harvester.py
-> (no output) exit 0

EOL byte check: tests/test_retire_source.py CR=0 UTF-8 OK; tests/test_exclusion_durability.py CR=0 UTF-8 OK
git status --porcelain: tests/test_retire_source.py now ' M' (sixth modified tracked file, docstring only);
tests/test_exclusion_durability.py remains untracked (comment change inside the iter-1 new file).
```

With these folded in, no present-tense compaction-re-materializes-ledgered-row claim remains
in tests/ either (remaining hits reviewed: the two files' other re-materialize mentions are
manual-restore descriptions or corrected by their own clauses). The iter-1 coder/QA/auditor
reports and the candidate/release package were NOT edited; nothing committed; tree stays dirty
at HEAD `90d70f2`.

Short return block for this follow-up (identical in chat and here):

=== HANDOFF RETURN (FOLLOW-UP) ===
ROLE: CODER
TASK: HARDEN-1
ITERATION: 2 (doc-only follow-up)
VERDICT: DONE
FILES_CHANGED:
  - tests/test_retire_source.py — :313-315 docstring parenthetical replaced per instruction ("a manual/crash-window restore — HARDEN-1 compaction filters ledgered rows at gemma_dataset_harvester.py:4042-4043"); docstring only (numstat 5+/3-), assertions untouched
  - tests/test_exclusion_durability.py — :512-514 comment replaced per instruction ("rebuilds the views but now filters ledgered (dataset, category) rows at gemma_dataset_harvester.py:4042-4043"); comment only, zero executable-line change
FOCUSED_TESTS: python -m pytest tests/test_defer_source.py tests/test_retire_source.py tests/test_exclusion_durability.py -q -> 52 passed in 7.80s (exit 0)
PYFLAKES: python -m pyflakes gemma_dataset_harvester.py -> no output, exit 0
EOL: tests/test_retire_source.py CR=0 UTF-8 OK; tests/test_exclusion_durability.py CR=0 UTF-8 OK
CONFIRM: iteration-1 coder/QA/auditor reports and the candidate/release package untouched; nothing committed; tree stays dirty (test_retire_source.py now the sixth modified tracked file, docstring-only)
=== HANDOFF RETURN (FOLLOW-UP) ===

=== HANDOFF RETURN ===
ROLE: CODER
TASK: HARDEN-1
ITERATION: 2
VERDICT: DONE
PRIOR_ITEMS:
  - F1 CLOSED - gemma_dataset_harvester.py:8338-8345 rewritten: "compaction is now LEDGER-AWARE - it filters ledgered (dataset, category) rows out of staging at :4042-4043, so a later harvest/revise compaction can no longer re-materialize a retired dataset's rows; retire -> check -> promote ... no longer required for durability ... only re-appearance paths are a crash-window/manual restore, or removing the ledger row"; PRESERVES/EXECUTION paragraphs verbatim; grep 'would re-materialize|future compaction|later harvest re' -> no matches
  - F2 CLOSED - :8583-8587 now "Only a crash-window/manual restore brings ledgered rows back again (since HARDEN-1 compaction filters them at :4042-4043); such a re-deferral still writes a NEW archive and UPSERTS the row; the prior archive file stays on disk"
  - F3 CLOSED - set_retired_source (:1770-1775) and set_deferred_source (:1901-1908) docstrings now cite the :4042-4043 compaction filter and attribute re-appearance to crash-window/manual restore only; both "e.g. after a later harvest/compaction re-materialized them" examples removed
FILES_CHANGED:
  - gemma_dataset_harvester.py - comment/docstring-only reconciliation at four locations (:1770-1775 set_retired_source docstring, :1901-1908 set_deferred_source docstring, :8338-8345 SRC-RETIRE-1 boundary paragraph, :8583-8587 DEFER-UNVERIFIED-1 LEDGER paragraph); net +2 module lines (docstring edits line-count neutral; retirement 8-for-8, deferral 3->5); zero code/CLI/version/schema change
  - tests/test_defer_source.py - :743 stale comment replaced ("simulate a crash-window/manual re-materialization with a direct view write - compaction now filters ledgered rows (:4042-4043)", now :744-745 after the same-function docstring grew by one line) + that docstring (was :722, now :722-727) mechanism corrected; prose only, no assertion change
TESTS_ADDED: 0 (iteration-2 scope is doc/comment reconciliation; all 9 iteration-1 durability tests unchanged and green)
APPROACH: The auditor's REJECT was truthfulness-only: HARDEN-1's live13 filter at :4042-4043 made four pre-existing canonical sentences assert a mechanism that no longer exists (compaction re-materializing ledgered rows). Each sentence was rewritten in place to the current truth - compaction filters ledgered (dataset, category) rows, a later harvest/revise compaction can no longer re-materialize them, retire->check->promote is no longer required for durability (gate report remains the cross-check), and the only re-appearance paths are crash-window/manual restore or ledger-row removal - with every corrected text citing the filter line pair. The two docstring edits above the filter were kept line-count neutral so the cited :4042-4043 stays exact (verified by byte read after the edits); the lever comment blocks below it changed line count (retirement 8-for-8, deferral 3->5, so the module grew 2 lines and text below :8587 shifted +2: CRASH WINDOW :8587->:8589, help line :9922->:9924).
PROBES:
  - P1 release split EXPECTED green OBSERVED 834 passed, 1 skipped, 1 deselected in 97.14s, exit 0
  - P2 full battery EXPECTED green (r14 per-sample) OBSERVED sample A 1 failed(=r14 leg)/834 passed/1 skipped exit 1; sample B 835 passed, 1 skipped, exit 0; r14 isolated 2/2 passed (27.02s / 26.38s)
  - P3 durability file EXPECTED 9/9 OBSERVED 9 passed in 3.67s (-v, all ids listed)
  - P4 falsification at 6e038eb + only the new test file EXPECTED unchanged 8F/1P OBSERVED "8 failed, 1 passed in 2.35s", identical failing set, pass = test_empty_ledgers_keep_existing_semantics; worktree checkout deleted, admin dir left (pre-existing Windows residue class); never git stash
  - P5 --help EXPECTED byte-identical OBSERVED raw stdout 12330 vs 12330 bytes, both exit 0, in-memory subprocess comparison against a temp module whose git hash-object equals `git rev-parse 6e038eb:gemma_dataset_harvester.py` (304b8eee)
  - P6 acceptance grep EXPECTED no present-tense compaction-re-materializes-ledgered-row claim OBSERVED zero matches for 'would re-materialize|future compaction|later harvest re|later compaction re' in the module; all four corrected spots cite :4042-4043; filter verified still at :4042-4043 by direct byte read after the edits
  - P7 pyflakes EXPECTED clean OBSERVED exit 0 on the module (and on tests/test_defer_source.py); py_compile exit 0
  - P8 EOL/encoding EXPECTED CR=0 UTF-8 OBSERVED CR=0 + UTF-8 decodable on all six touched files
  - P9 follow-up focused run EXPECTED green OBSERVED "52 passed in 7.80s" exit 0 (test_defer_source + test_retire_source + test_exclusion_durability); pyflakes exit 0; CR=0/UTF-8 on both newly edited test files (section 8.1)
DEVIATIONS:
  (1) Also reworded the docstring of the SAME test function at tests/test_defer_source.py:722 ("rows re-materialized by a later compaction") - same false-mechanism sentence class as suggestion 9, one function above the mandated :743 comment; leaving it would have contradicted the corrected comment directly below it. Prose only; zero assertions touched; blast radius = that one docstring.
  (2) The PowerShell `utf8NoBOM` file-redirect used by the iter-1 help procedure was unavailable on this shell; replaced with a strictly stronger in-memory raw-byte subprocess comparison (P5). Same conclusion, same fence.
  (3) Full-suite sample A hit the known r14 wall-clock flake; reported per-sample as instructed, not suppressed.
RISKS_FOR_AUDITOR:
  (a) Module text below the deferral block shifted +2 lines (CRASH WINDOW now :8589, help line now :9924, module 10295 content lines) - the module has no internal :NNNN citations (grep zero hits), but the iter-1 audit's :8587-8602/:9922 references now read +2.
  (b) Same stale-class prose at tests/test_retire_source.py:313 "(e.g. a later compaction re-materialized them)" and the lead-in at tests/test_exclusion_durability.py:512 - RESOLVED by the architect-requested follow-up (section 8.1): both reworded doc/comment-only; the architect's "no present-tense compaction-re-materializes-ledgered-row claim" acceptance now holds across tests/ as well.
  (c) set_deferred_source docstring compression re-wrapped the pre-existing "deferred_at ... stamp ONE instant" sentence into "caller-supplied: row+sidecar share it" - same fact, fewer words; the full invariant remains documented in the DEFER-UNVERIFIED-1 PROVENANCE paragraph ("deferred_at (UTC, the SAME stamp as the ledger row)").
  (d) The falsification worktree's .git/worktrees admin dir could not be deleted (Windows permission residue, same class as the 16 pre-existing entries); checkout dir removed, worktree deregistered, nothing committed.
UNVERIFIED: QAQC independent re-run and the auditor diff review of this iteration; the precise assertion text of full-suite sample A's r14 failure (tail truncation) - mitigated by isolated 2/2 green + sample B green + zero behavior change in the diff; production candidate behavior (fenced, untouched - all evidence is temp fixtures). Note: the iteration-1 coder/QA/auditor reports were NOT edited.
=== HANDOFF RETURN ===
