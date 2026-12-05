# Coder Handoff — `DEFER-UNVERIFIED-1` (iteration 2)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `7576f9b`
> **Iteration-1 base:** `fede8b9` (coder work uncommitted in the working tree)
> **Working tree at issue:** DIRTY — the iteration-1 change set is still in place
> (`gemma_dataset_harvester.py`, `tests/test_defer_source.py`, seven pins, evidence).

---

## 1. Your role

You are the **CODER** for iteration 2. Fix exactly the QAQC failure below; do not redo
accepted work. An independent QAQC re-verification follows.

Rules: no scope creep; no test/probe weakening; stdlib only; UTF-8 / LF; do not commit;
leave the tree dirty.

## 2. QAQC verdict (iteration 1): **FAIL**

QAQC report: `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa.md`. All nine acceptance criteria
were MET and the battery was green; the single failure is a **material report-integrity /
operator-guidance defect**:

> **FAIL-1** — coder report crash-window claim inverted: DEVIATIONS item 4 /
> RISKS_FOR_AUDITOR say "archive + sidecar are written BEFORE the view rewrite … crash …
> orphan archive (no data loss; a re-defer completes the event)"; probe K1 proves views
> are rewritten BEFORE the archive write, and K2 proves a crash in that window leaves rows
> stripped from the views with NO archive and NO ledger row, after which a re-defer of a
> state-row-less dataset silently no-ops ("nothing to defer", ledger row None) — the event
> is lost unless the operator re-materializes from staging.
>
> **REQUIRED CHANGE:** correct the coder report (DEVIATIONS 4 + RISKS_FOR_AUDITOR) and add
> a CRASH WINDOW paragraph to the module's DEFER-UNVERIFIED-1 block comment stating the
> true order and recovery path; acceptance = corrected text present, no "archive …
> BEFORE the view rewrite" claim remains, probe K1/K2 passes, battery green. (Recommended,
> optional: reorder archive-before-strip for the benign orphan window; re-run battery +
> falsification if done.)

QAQC also noted a test-docstring typo (nit): `tests/test_defer_source.py` module docstring
says `--retired-by I`; it should be `--deferred-by I`.

### Evidence rule — do not rewrite history

**Do not edit `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md`.** The repo rule is
"never edit the old artifact; add a correction note and a new artifact." The corrected
description must therefore live in:

1. a new `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md` that explicitly
   states the true order, the consequence, and the recovery path, and explicitly
   supersedes the false iteration-1 claim; and
2. the iteration-2 report `qa_qc/reports/DEFER-UNVERIFIED-1_iter2_coder.md` (repeat the
   correction there, per the iteration ≥ 2 return contract).

## 3. What to change (exactly)

1. **Correction artifact** `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md`
   (new): state the shipped order truthfully —
   `_strip_dataset_view_rows` atomically rewrites `train.jsonl`/`eval.jsonl` **first**;
   the archive blob, provenance sidecar, and `deferred_sources` ledger row are written
   **after**; a crash in that window leaves the rows out of the views with **no archive
   and no ledger row**; for a state-row-less dataset (all five real targets) a re-defer
   then silently no-ops (`rc=0`, ledger `None`); the rows remain recoverable **from the
   preserved staging files** (which exist for all five), so the operator must
   re-materialize/re-harvest from staging before re-deferring. Explicitly say this
   supersedes the iteration-1 DEVIATIONS item 4 / RISKS_FOR_AUDITOR sentence.
2. **Module CRASH WINDOW paragraph** in the DEFER-UNVERIFIED-1 block comment
   (`gemma_dataset_harvester.py`, the block above `_strip_dataset_view_rows` /
   `_run_defer_source`): same truthful order, consequence, and staging-recovery path;
   add a one-line note that archive-first reordering is a future hardening option.
3. **Regression invariant test** in `tests/test_defer_source.py`: pin the true order
   (spy on `_strip_dataset_view_rows` / `_atomic_write_blob`, or equivalently assert the
   sequence) and prove the staging-recovery story — after a simulated crash between the
   view strip and the archive/ledger write, the preserved staging file still holds the
   rows and a re-defer of a state-row-less dataset is a no-op; document that recovery is
   from staging. (The QAQC probe `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py`
   checks K1/K2 and must still pass.)
4. **Docstring typo**: `tests/test_defer_source.py` module docstring `--retired-by` →
   `--deferred-by`.
5. **Do not reorder the writes in this iteration.** The architect defers archive-first
   reordering to a future hardening task; keep the shipped order and document it
   truthfully. (If you believe reordering is safer, record the argument as a RISK, but do
   not make the change in this iteration.)
6. Update the iteration-2 report with `PRIOR_ITEMS: FAIL-1 CLOSED — …` and the corrected
   description; do not repeat the false claim.

## 4. Acceptance (iteration 2)

- `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md` exists, states the true
  order/consequence/recovery, and explicitly supersedes the old claim.
- The module DEFER block contains a CRASH WINDOW paragraph with the same truth.
- `tests/test_defer_source.py` contains the order/recovery invariant test and the typo is
  fixed; the test fails pre-fix for the right reason.
- No new occurrence of "archive … BEFORE the view rewrite" in any new artifact or the
  module; the old iteration-1 report remains untouched (the correction supersedes it).
- QAQC probe K1/K2 still passes; full battery green.
- The 29 existing deferral tests + the new one pass; no existing assertion weakened.

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_defer_source.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py
git status --porcelain
git diff HEAD --stat
```

Expected: fully green; the r14 `parallel_speed` test is the known machine-load flake
(judge per sample); probe K1/K2 passes; the new invariant test passes on the fixed tree
and fails at `941b520` for the right reason.

## 6. Falsification

In a `git worktree` at `941b520`, copy only `tests/test_defer_source.py` and run it; the
deferral tests (including the new order/recovery test) must fail for the right reason
(unknown flag / missing table). Do not use `git stash` on the dirty tree.

## 7. Return contract (iteration ≥ 2)

Write `qa_qc/reports/DEFER-UNVERIFIED-1_iter2_coder.md` (handoffs/README §7.6 order) and
end both it and your chat reply with the identical `=== HANDOFF RETURN ===` block
(ROLE: CODER; verdict DONE/BLOCKED/NEEDS-DECISION; include `PRIOR_ITEMS: FAIL-1 CLOSED —
evidence`, FILES_CHANGED, TESTS_ADDED, APPROACH, PROBES, DEVIATIONS, RISKS_FOR_AUDITOR,
UNVERIFIED). Note the iteration-1 report was not edited.

## 8. Fences

- Never edit `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` or the iter1 QA report.
- Never write the checkout's `harvested_datasets/`, `harvester_state.db`, the ops
  candidate, or `SNAP-20261203-PROD-BASE`.
- Do not change the export gate, config, policy, probes, or dependencies; do not weaken
  tests; UTF-8 / LF; do not commit.
- The correction is documentation + one invariant test; no behavior change to the
  deferral lever.