# QAQC Handoff — `HARDEN-1` (iteration 2)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `90d70f2`
> **Iteration-1 base:** `6e038eb` (iter1 work still uncommitted)
> **Working tree at issue:** DIRTY — iter1 code + iter2 doc/comment reconciliation

---

## 1. Your role

QAQC re-verifying iteration 2. Do not modify source/tests/probes/config or the
candidate/release package; write only under `qa_qc/reports/`.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key; this execution uses `opencode/glm-5.3-flash` (same GLM-5.3-Flash family
as the intended `mistral/zai-glm-5-3-flash`). Independence from the coder (Qwen) is intact.

## 2. Prior REJECT (verbatim from the auditor)

> **F1 [material]** `gemma_dataset_harvester.py:8338-8345` — present-tense canonical
> sentence "a LATER harvest's compaction ... would re-materialize the retired dataset's
> rows; the lever is therefore executed AFTER the final harvest of the release line" is
> FALSE since live13 (compaction filters retired `(dataset, category)` rows at `:4042-4043`).
>
> **F2 [material]** `gemma_dataset_harvester.py:8583-8585` — "When rows come back (a future
> compaction) ..." attributes re-materialization to a future compaction; for a ledgered row
> that path no longer exists.
>
> **F3 [material]** `gemma_dataset_harvester.py:1771, :1902` — "e.g. after a later
> harvest/compaction re-materialized them" examples can no longer occur for ledgered rows.
>
> **Required change:** comment/docstring-only reconciliation ... state that a later
> harvest/revise compaction can no longer re-materialize ledgered rows; retire->check->
> promote no longer required for durability; crash-window/manual re-materialization remain
> the only re-appearance paths. Acceptance: no present-tense compaction-re-materializes-
> ledgered-row claim remains (changelog excepted); corrected text cites `:4042-4043`;
> `--help` byte-identical; release split green; durability 9/9; falsification 8/9; pyflakes
> 0; CR=0.

## 3. What changed

- Module: retirement block, deferral block, `set_retired_source` docstring,
  `set_deferred_source` docstring — each now cites the live13 filter at `:4042-4043` and
  the true re-appearance paths. No executable/CLI/version/schema change; still live13.
- Tests: `tests/test_defer_source.py` docstring + comment, `tests/test_retire_source.py:313`
  docstring, `tests/test_exclusion_durability.py:512` comment — same-class prose only; no
  assertions changed.
- Iteration-1 coder/QA/auditor reports untouched.

## 4. Battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_exclusion_durability.py -v
python -m pytest tests/test_defer_source.py tests/test_retire_source.py tests/test_exclusion_durability.py -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per sample.

## 5. Firsthand checks

1. Read the four corrected module blocks; confirm each states the live13 filter and cites
   `:4042-4043`; confirm no present-tense "compaction re-materializes ledgered rows" claim
   remains (a sentence that says compaction **filters** them is correct, not a violation).
2. Grep the module and tests for the old mechanism; distinguish accurate "filters" phrasing
   from false claims.
3. Confirm the changes are doc/comment-only: inspect the diff for executable lines; the
   module remains live13; `--help` raw bytes equal the `6e038eb` blob.
4. Release split + durability 9/9 + focused 52; pyflakes 0; CR=0 on touched files.
5. Falsification at `6e038eb` + only the new test file: 8 failed / 1 passed (empty-ledger
   pin) for the right reason.
6. Confirm the iter1 evidence reports are byte/mtime-unchanged and the candidate/release
   package was not touched.

## 6. Judgment items

- Is the corrected text accurate for the `--revise` path (the compaction at the end) and
  for manual/crash-window re-materialization?
- The module's line shifts (+2 below the deferral block) — no internal `:NNNN` citations;
  iter1 report references may be off by 2, acceptable.
- The `test_exclusion_durability.py:512` sentence contains "future compaction" but says
  it now filters; confirm it is not a false claim.

## 7. Return contract (iteration ≥ 2)

Write `qa_qc/reports/HARDEN-1_iter2_qa.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: QAQC;
PASS/FAIL; `PRIOR_ITEMS: F1/F2/F3 CLOSED — evidence`; FAIL requires numbered failures;
include the r14 samples and the release-gate split; header records the provider
substitution).