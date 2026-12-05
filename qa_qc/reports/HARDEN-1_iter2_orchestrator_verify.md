# HARDEN-1 iteration 2 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-05 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | HARDEN-1 iteration 2 — reconcile false re-materialization canonical sentences |
| Handoff | `handoffs/HARDEN-1_coder_iter2_handoff.md` |
| Dispatch base | `90d70f2` (iter2 handoff commit) |
| HEAD | `90d70f2` (tree dirty: iter1 code + iter2 docs) |
| Auditor iter1 | `qa_qc/reports/HARDEN-1_iter1_audit.md` — REJECT (F1-F3 doc-only) |

## 2. Prior items

- **F1 CLOSED** — retirement block now says the live13 compaction filters ledgered
  `(dataset, category)` rows at `:4042-4043`; retire→check→promote is no longer required
  for durability; only crash-window/manual restore or ledger removal can bring rows back.
- **F2 CLOSED** — deferral block now says only a crash-window/manual restore brings
  ledgered rows back; compaction filters them; a re-defer still writes a new archive and
  upserts.
- **F3 CLOSED** — `set_retired_source` / `set_deferred_source` docstrings cite the
  `:4042-4043` filter and attribute re-appearance to crash-window/manual restore.
- **Suggestion 9 + same-class comments** — `tests/test_defer_source.py` (docstring +
  comment), `tests/test_retire_source.py:313`, `tests/test_exclusion_durability.py:512`
  reconciled. Doc/comment-only.

## 3. Scope

Tree: module + 6 test files (the iter1 module + four version pins; `test_retire_source.py`
docstring-only; `test_exclusion_durability.py` new), evidence reports. No executable change
since iter1 beyond the live13 filter itself; no version/CLI/schema change in iter2. The
`tests/test_defer_source.py` docstring/comment and the two test comments changed; no
assertions. Iter1 coder/QA/auditor reports untouched.

## 4. Battery

| # | Command | Exit | Observed |
| --- | --- | --- | --- |
| 1 | `pytest tests -q -m "not parallel_speed"` | 0 | **834 passed, 1 skipped, 1 deselected** in 108.80s |
| 2 | `pytest tests/test_exclusion_durability.py -q` | 0 | **9 passed** in 1.42s |
| 3 | `pyflakes gemma_dataset_harvester.py` | 0 | silent |
| 4 | `--help` | 0 | coder compared raw 12,330 bytes to the `6e038eb` blob; identical |
| 5 | focused defer/retire/durability (coder) | 0 | 52 passed |
| 6 | falsification at `6e038eb` + only the new test | 1 | **8 failed / 1 passed** (empty-ledger pin) |

The r14 `parallel_speed` sample is the known flake; the release split is green.

## 5. Grep / truthfulness

- Module: zero matches for `would re-materialize | future compaction | later harvest re |
  later compaction re`.
- Tests: the only match is the corrected `test_exclusion_durability.py:512` sentence
  "a future compaction rebuilds the views **but now filters** ledgered … rows … the
  retired row never comes back" — accurate, not a false claim.
- Every corrected module location cites `:4042-4043`; the filter remains at `:4042`.

## 6. Disposition

Bookable to QAQC iteration 2. Doc-only; behavior unchanged; falsification unchanged.

## 7. Signature

Architect (this session), 2026-12-05.