# DEFER-UNVERIFIED-1 iteration 1 — CODER report CORRECTION (issued iteration 2)

## 1. Header

| Field | Value |
| --- | --- |
| Task | `DEFER-UNVERIFIED-1` — recoverable deferral lever (`--defer-source`) |
| Role | CODER (correction of the iteration-1 report; issued during iteration 2) |
| Corrects | `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` — DEVIATIONS item 4 and the RISKS_FOR_AUDITOR crash-window sentence |
| Trigger | QAQC FAIL-1, `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa.md` §7 |
| Date | 2026-12-05 (UTC) |
| Rule honoured | The iteration-1 report is historical evidence and was **not edited**; this artifact supersedes the false claim, per the repo rule "never edit the old artifact; add a correction note and a new artifact". |

## 2. The superseded claim (WRONG)

`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` DEVIATIONS item 4 asserted
a crash-window ordering in which the archive + sidecar were said to be
written first, so that a crash between steps could only orphan an additive
archive with "no data loss; a re-defer completes the event"; RISKS_FOR_AUDITOR
repeats the same shape ("crash window leaves an additive orphan archive — no
row loss").

**That ordering claim is inverted, and the "a re-defer completes the event"
remedy is false. Both sentences are hereby superseded by this correction.**
They were never true of the shipped code.

## 3. The truth (what the shipped code does)

1. **Order.** `_run_defer_source` calls `_strip_dataset_view_rows` per
   view file FIRST — each call atomically rewrites `train.jsonl` /
   `eval.jsonl` (`tmp` + fsync + `os.replace`) with only the surviving
   segments. ONLY AFTERWARDS are the archive blob (`_atomic_write_blob`),
   the provenance sidecar (`_atomic_write_json`) and the
   `deferred_sources` ledger row (`set_deferred_source`) written.
   Atomic per file, not transactional across files.
2. **Consequence.** A crash inside that window leaves the dataset's rows
   OUT of the release views with **NO archive, NO provenance sidecar and
   NO ledger row** — the deferral event is lost, not "an additive orphan
   archive with no data loss".
3. **Re-defer does NOT complete the event.** All five real deferral
   targets have no state row. After such a crash the views hold no rows
   for the dataset, the ledger holds no entry and no state row exists, so
   the lever hits its silent skip branch: a re-defer returns `rc=0`,
   logs "nothing to defer", and leaves the ledger row `None`. The
   iteration-1 remedy "a re-defer completes the event" is false for this
   shape; relying on it would drop a deferral silently.
4. **Recovery path.** "No row loss" holds only in the weak sense that the
   rows remain recoverable from the **preserved staging files** (staging
   exists for all five real sources and the lever never touches it). The
   operator must re-materialize/re-harvest the rows into the views from
   the staging files and THEN re-defer, so the event is recorded with its
   archive, sidecar and ledger row.
5. **Evidence.** QAQC probe K1 (`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py`)
   observed `order=['rewrite:train.jsonl', 'write:deferred/']`; K2 proved
   the crash state (views emptied of the dataset, no archive, ledger
   `None`, re-defer `rc=0` with ledger `None`). The regression test
   `tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery`
   (added iteration 2) pins the order, the no-op after the crash, and the
   staging-recovery path end to end; the module's DEFER-UNVERIFIED-1
   block comment now carries a CRASH WINDOW paragraph stating the same.

## 4. Disposition

- The write order is deliberately NOT changed in this iteration (the
  architect deferred archive-first reordering to a future hardening
  task; the shipped order is documented truthfully instead).
- Every other iteration-1 claim stands; this correction is confined to
  DEVIATIONS item 4 / RISKS_FOR_AUDITOR.
