# HARDEN-1 iteration 1 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-05 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | HARDEN-1 — exclusion-ledger durability at the view-materialization boundary |
| Handoff | `handoffs/HARDEN-1_coder_handoff.md` (base `6e038eb`) |
| Dispatch base | `d796f58` (handoff commit) |
| HEAD at verification | `d796f58` (coder left the tree dirty) |
| Tree | 5 modified tracked + 2 untracked (new test, coder report) |
| Who ran | Architect (this session) |

## 2. Scope

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-1_iter1_coder.md
?? tests/test_exclusion_durability.py
```

Module +39 lines (version marker/comment + the filter/docstring); four literal
version pins (`r6`, `r16`, `duplicate_report`, `defer_source`). No `test_retire_source.py`
edit (it holds no literal live12 pin — confirmed). No config/probe/candidate/release
package change. `git diff HEAD --stat`: 5 files, +48/−8 (module +39; pins).

## 3. Battery

| # | Command | Exit | Observed | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `python -m pytest tests -q -m "not parallel_speed"` | 0 | **834 passed, 1 skipped, 1 deselected** in 102.73s | PASS |
| 2 | `python -m pytest tests/test_exclusion_durability.py -q` | 0 | **9 passed** in 2.12s | PASS |
| 3 | `python -m pyflakes gemma_dataset_harvester.py` | 0 | silent | PASS |
| 4 | `python gemma_dataset_harvester.py --help` | 0 | byte-identical to base (coder compared; no new flag) | PASS |
| 5 | coder full suite sample | 0 | 835 passed, 1 skipped | PASS |
| 6 | coder r14 isolated samples | — | 2/3 failed at 2.95x vs the 3.0 wall-clock bound; functional legs green | known flake (release split green) |

## 4. Falsification

`git worktree` at `6e038eb`, copied only `tests/test_exclusion_durability.py`:

```
8 failed, 1 passed in 3.16s
```

The pass is `test_empty_ledgers_keep_existing_semantics` — the deliberate
no-weakening pin (empty ledgers must preserve the prior NEAR-2/dedup behavior). All
eight durability tests fail at pre-fix for the right reason (compaction re-materializes
the excluded row).

## 5. Code review

- `_compact_category` now loads
  `{row["dataset_id"] for row in state_db.list_retired_sources([category])}` plus the
  deferred set **once** per call, then skips a staging record when
  `str(rec.get("source_dataset") or "unknown")` is in the set — **before** the exact-content
  dedup slot, canonical owner claim, split assignment, presence-row append, and the
  atomic view writes.
- Scope is `(dataset, category)`: the list methods filter by category; a retirement in
  another category does not filter here (tested).
- The ledgers are read-only; staging/sidecars/quarantine/revised/state are untouched
  (tested). `revised_records` derives from the filtered corpus, so it excludes them.
- `--revise` ends in the same compaction; the CLI-boundary test proves no re-materialization.
- Non-excluded behavior is unchanged; the empty-ledger test pins NEAR-2/dedup.
- `HARVESTER_VERSION` live13; `SCHEMA_VERSION` 10; pins literal-only.

## 6. Judgment items for QAQC/auditor

1. **Quarantine view** still materializes excluded datasets' queue records; the release
   gate/corpus is train/eval/revised, and the levers document quarantine untouched.
   Confirm that scope is acceptable.
2. **`harvested_datasets` re-recording** in `--revise` counts staging bytes of excluded
   datasets in `records_saved`/present counts (unchanged); it is outside the
   materialization boundary. Confirm it cannot affect the export views/gate.
3. **Claim survival**: `content_index`/`canonical_owner` claims previously made by an
   excluded dataset are never purged (product invariant); a surviving formatting variant
   can follow the old owner's split claim. No excluded bytes ship; confirm no leak.
4. **Key projection**: exclusion compares the presence-row projection
   (`source_dataset or "unknown"`); a retirement literally recorded for the id `"unknown"`
   would filter sha-less rows too (conservative).
5. **Filter timing**: the ledger set is read at compaction; a ledger row added mid-run is
   honored by the next compaction. The gate is the authority for the current views.

## 7. Disposition

Bookable to QAQC. No scope drift, no gate/test weakening, no production candidate
write, no unresolved claim. Verdict: **candidate for QAQC PASS**.

## 8. Signature

Architect (this session), 2026-12-05. Falsification worktree at
`%TEMP%\harden1_base_6e038eb`; main tree unaffected.