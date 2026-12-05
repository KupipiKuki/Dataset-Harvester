# Coder Handoff — `HARDEN-1` (iteration 2) — reconcile the now-false re-materialization sentences

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `fa9985f`
> **Iteration-1 base:** `6e038eb` (coder work still uncommitted in the tree)
> **Working tree at issue:** DIRTY — the iteration-1 change set is in place

---

## 1. Your role

CODER for iteration 2. Fix exactly the auditor's required doc/comment reconciliation; do
not redo accepted work. QAQC and the auditor re-verify.

## 2. Auditor verdict (iteration 1): **REJECT** — documentation-only material defect

Auditor report: `qa_qc/reports/HARDEN-1_iter1_audit.md`. The behavior is sound (filter at
`gemma_dataset_harvester.py:4042-4043`, before dedup/claims/presence/views; QAQC PASS). But
HARDEN-1 made several **pre-existing canonical sentences false**:

> **F1 [material]** `gemma_dataset_harvester.py:8338-8345` — present-tense canonical sentence
> "a LATER harvest's compaction ... would re-materialize the retired dataset's rows; the lever
> is therefore executed AFTER the final harvest of the release line" is FALSE since live13
> (compaction filters retired `(dataset, category)` rows at `:4042-4043`) and contradicts the
> new `_compact_category` docstring `:4009-4024` / changelog `:848-856` in the same module.
>
> **F2 [material]** `gemma_dataset_harvester.py:8583-8585` — "When rows come back (a future
> compaction) ..." attributes re-materialization to a future compaction; for a ledgered row
> that path no longer exists (crash-window recovery where no ledger row was written remains
> valid).
>
> **F3 [material]** `gemma_dataset_harvester.py:1771, :1902` — "e.g. after a later
> harvest/compaction re-materialized them" examples can no longer occur for ledgered rows.

Suggestion 9: `tests/test_defer_source.py:743` comment "a future compaction re-materializes
rows" is stale; the test simulates re-materialization by a direct view write.

**Required change (verbatim):** comment/docstring-only reconciliation of the orphaned
re-materialization sentences at `gemma_dataset_harvester.py:8338-8345`, `:8583-8585`,
`:1771`, `:1902` with the live13 filter at `:4042-4043` (state that a later harvest/revise
compaction can no longer re-materialize ledgered rows; retire->check->promote ordering no
longer required for durability; crash-window/manual re-materialization remain the only
re-appearance paths). Acceptance: no present-tense compaction-re-materializes-ledgered-row
claim remains (changelog excepted); corrected text cites `:4042-4043`; `--help` byte-identical
(argparse untouched); `pytest tests -q -m "not parallel_speed"` green; 
`tests/test_exclusion_durability.py` 9/9; falsification at `6e038eb` still 8 failed / 1
passed; pyflakes exit 0; CR=0.

## 3. What to change (exactly)

1. **Retirement block** (near `:8338`): replace the "LATER harvest's compaction ...
   re-materialize ... executed AFTER the final harvest ... Hardening compaction ... NOT part
   of this task's scope" sentences with the current truth: the live13 compaction filters
   ledgered `(dataset, category)` rows at `:4042-4043`, so a later harvest/revise compaction
   cannot re-materialize them; retire -> check -> promote is no longer required for
   durability (the gate report remains the cross-check); the only re-appearance paths are a
   crash-window/manual restore or removing the ledger row. Keep the PRESERVES and EXECUTION
   paragraphs otherwise intact.
2. **Deferral block** (near `:8583`): replace "When rows come back (a future compaction)..."
   with the same truth: only a crash-window/manual restore can bring ledgered rows back;
   compaction filters them. If rows do come back, the re-deferral still writes a NEW archive
   and upserts the row; the prior archive stays.
3. **`set_retired_source` docstring** (near `:1771`): change "e.g. after a later harvest
   re-materialized them" to a manual/crash-window re-materialization example, citing the
   compaction filter at `:4042-4043`.
4. **`set_deferred_source` docstring** (near `:1902`): same correction for compaction.
5. **Test comment** `tests/test_defer_source.py:743`: say the direct view write simulates a
   manual/crash-window re-materialization; compaction now filters ledgered rows.
6. No behavior change, no version bump (stay `0.9.0-live13`), no CLI/help change, no test
   assertion change, no test weakening. Do not edit the iteration-1 coder/QA/auditor reports.

## 4. Acceptance (iteration 2)

- Grep the module for present-tense claims that a later compaction re-materializes a
  ledgered retired/deferred row; expect none (the HARDEN-1 changelog may describe the old
  behavior as background, but the operational text must be current).
- The corrected text cites the live13 filter (`:4042-4043`).
- `--help` byte-identical; battery green; 9/9 durability tests; falsification 8/9 at
  `6e038eb`; pyflakes 0; CR=0.
- `HARDEN-1_iter2_coder.md` has `PRIOR_ITEMS: F1/F2/F3 CLOSED — evidence` and the
  suggestion-9 note.

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_exclusion_durability.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per sample.

## 6. Falsification

`git worktree` at `6e038eb` + only `tests/test_exclusion_durability.py`: still 8 failed / 1
passed for the right reason (the docs change does not alter it). Never `git stash`.

## 7. Return contract (iteration ≥ 2)

Write `qa_qc/reports/HARDEN-1_iter2_coder.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: CODER;
DONE/BLOCKED/NEEDS-DECISION; `PRIOR_ITEMS: F1/F2/F3 CLOSED — evidence`; FILES_CHANGED,
TESTS_ADDED, APPROACH, PROBES, DEVIATIONS, RISKS_FOR_AUDITOR, UNVERIFIED). Note the
iteration-1 reports were not edited.

## 8. Fences

- Never edit the iteration-1 coder/QA/auditor reports or the candidate/release package.
- No behavior/CLI/schema/version change; no test weakening; UTF-8/LF; no commit.