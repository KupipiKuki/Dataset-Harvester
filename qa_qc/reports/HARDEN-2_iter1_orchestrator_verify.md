# HARDEN-2 iteration 1 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-05 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | HARDEN-2 — archive-first deferral ordering + crash recovery |
| Handoff | `handoffs/HARDEN-2_coder_handoff.md` (base `623e017`) |
| Dispatch base | `0c42e8f` (handoff commit) |
| HEAD at verification | `0c42e8f` (tree dirty) |
| Scope | 6 modified tracked + 1 untracked report |
| Who ran | Architect |

## 2. Scope

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-2_iter1_coder.md
```

Module +300/−? (`_plan_dataset_view_strip`, `_strip_dataset_view_rows` reuse,
`_recover_defer_ledger_from_orphan`, `_run_defer_source` reorder, CRASH WINDOW docs,
live14). `tests/test_defer_source.py` +391/−? (33 tests; order/crash rewrite + 3 new).
Literal live14 pins in duplicate/exclusion/r16/r6. No config/probe/candidate/release
change.

## 3. Battery

| # | Command | Exit | Observed |
| --- | --- | --- | --- |
| 1 | `pytest tests -q -m "not parallel_speed"` | 0 | **837 passed, 1 skipped, 1 deselected** in 99.90s |
| 2 | `pytest tests/test_defer_source.py -q` | 0 | **33 passed** in 3.34s |
| 3 | `pyflakes gemma_dataset_harvester.py` | 0 | silent |
| 4 | `--help` | 0 | byte-identical to `623e017` (coder) |
| 5 | coder full suite | 0 | 838 passed, 1 skipped |
| 6 | coder r14 sample | 0 | 1 passed 25.66s; known flake |

## 4. Falsification

`git worktree` at `623e017` + only `tests/test_defer_source.py`: **5 failed / 28 passed**
(`test_defer_archive_integrity_matches_ledger_and_sidecar`,
`test_defer_crash_window_write_order_and_staging_recovery`,
`test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it`,
`test_defer_crash_b_state_known_recovers_from_orphan`,
`test_defer_orphan_recovery_refuses_malformed_sidecar`). The failures are the new API/order/
recovery shapes; the 28 normal-path tests pass. Falsification confirmed.

## 5. Code review

- `_plan_dataset_view_strip` performs the byte split/filter read-only and returns
  `(removed, shas, removed_segments, survivors)`; `_strip_dataset_view_rows` reuses it and
  writes with `_atomic_write_blob` (retirement bytes unchanged).
- `_run_defer_source` order: plan train/eval → idempotent no-op → orphan recovery when
  `removed==0/existing is None` → archive blob → provenance → rewrite `survivors` →
  `set_deferred_source` last. No view byte changes before the archive/provenance write.
- Crash A (before/during rewrite): views still hold rows; re-run plans, writes a new
  archive/provenance, strips, records the ledger; a duplicate archive is allowed/additive.
- Crash B (rewrite done, ledger missing): re-run plans 0 rows, no ledger; orphan recovery
  scans `deferred/*.jsonl.provenance.json`, validates scope/schema/archive/fields, records
  the ledger verbatim from the newest well-formed sidecar; malformed/archive-gone
  candidates are refused with a warning; no new archive.
- `deferral_history`/re-materialization path still works.
- Docs: CRASH WINDOW rewritten; the "archive-first future hardening" note removed;
  retirement block still cites the HARDEN-1 compaction filter.
- live14/schema 10; pins literal-only.

## 6. Judgment items for QAQC/auditor

1. **Crash A history:** the re-run's new archive is not chained to the crashed orphan in
   `deferral_history` (both archives stand; the ledger points at the completing one).
   Acceptable per C2?
2. **Re-defer crash B residual:** if a *re-defer* (prior ledger row exists) crashes after
   the view strip but before the ledger update, the new archive/provenance is orphaned and
   the ledger still points at the prior archive; rows are preserved but the pending register
   is stale. The recovery predicate only runs when `existing is None`. Is this a material
   residual to close now or a documented future hardening?
3. Multiple orphan candidates resolve to the newest `deferred_at`/filename (deterministic);
   only the single-orphan shape is exercised.
4. Crash model is injected exceptions at writer boundaries, not process kills/fsync under
   power loss; the atomic writers are pre-existing.
5. The historical `DEFER-UNVERIFIED-1_iter1_qa_probe.py` K1 views-first expectation is a
   pre-HARDEN-2 artifact; the new test is the authority.

## 7. Disposition

Bookable to QAQC. No scope drift, no gate/test weakening, no candidate/release write.

## 8. Signature

Architect (this session), 2026-12-05. Falsification worktree at
`%TEMP%\harden2_base_623e017`; main tree unaffected.