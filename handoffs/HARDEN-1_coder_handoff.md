# Coder Handoff — `HARDEN-1` (iteration 1) — exclusion-ledger durability across view materialization

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `6e038eb` on `main` (release package commit)
> **Working tree at issue:** clean

---

## 1. Your role

CODER. Implement exactly one hardening task + regression tests. Do not verify your own
work; QAQC follows.

## 2. Objective

The exclusion ledgers (`retired_sources`, `deferred_sources`) currently record the
rulings, but the view materializer `_compact_category` rebuilds `train.jsonl`/`eval.jsonl`
from **all** staging and does not consult them. A future harvest/compaction could
re-materialize excluded rows. Make the ledgers durable at the materialization boundary:
compaction (and the `--revise` reintegration path that ends in it) must never write a row
whose `(source_dataset, category)` is in either ledger.

**Acceptance criteria:**

1. `_compact_category` loads the retired/deferred `(dataset, category)` sets for the
   category being compacted and excludes those staging records **before** content dedup,
   canonical split ownership, presence-row building, and the atomic view writes. Excluded
   rows must be absent from `train.jsonl`, `eval.jsonl` and `revised.jsonl`; non-excluded
   rows must be byte/semantics-identical to the current behavior.
2. `--revise` reintegration: a revised record staged for an excluded source must not be
   materialized by the compaction at the end of the revise pass; the revised view also
   excludes it. Staging/sidecars are not deleted.
3. Scope is `(dataset, category)`: retirement/deferral in one category does not exclude
   the same dataset in another category.
4. The exclusion sets are read once per compaction (no per-row DB query); the ledgers are
   never mutated by compaction; the presence ledger (`content_category`) is rebuilt
   without excluded rows.
5. Idempotent: a second compaction is byte-stable; the export gate stays clean for a
   valid fixture; staging, sidecars, quarantine, revised and state rows are untouched
   apart from the derived views/presence.
6. Existing behavior for non-excluded sources is unchanged (NEAR-2 canonical ownership,
   exact dedup, split assignment, revision view). No gate weakening.
7. `HARVESTER_VERSION` bumps `0.9.0-live12` → `0.9.0-live13`; `SCHEMA_VERSION` stays 10
   (no table change). Update **all** literal version pins (including
   `tests/test_retire_source.py`, `tests/test_duplicate_report.py`,
   `tests/test_remediation_r6.py`, `r16.py`); no assertion weakened.
8. `--help`/CLI surface unchanged.

## 3. Binding context

- `_compact_category` is at `gemma_dataset_harvester.py:3976`; it reads
  `_corpus_staging_files`, dedups by `_record_content_sha`, assigns the canonical split
  via `lookup_canonical_owner`/`lookup_content`, builds `presence_rows`, then writes
  `train/eval/quarantine/revised` atomically.
- `retired_sources` and `deferred_sources` tables/methods are in `HarvesterStateDB`
  (`list_retired_sources`, `list_deferred_sources`); each row carries `dataset_id` and
  `category`. The export gate already surfaces both ledgers.
- `--revise` reintegration stages revised records into the corpus staging and calls
  `_compact_category` at the end (see the revise path around `:4923`); the materializer is
  the single choke point, so filtering there covers both harvest and revise.
- The 9 retired + 5 deferred sources are recorded on the candidate; the candidate is
  frozen and fenced. The release package is already built; do not touch it.
- Existing compaction tests: `tests/test_remediation_near2.py` (canonical ownership,
  idempotency, cross-split), `tests/test_remediation_live4.py` (zero-candidate warning),
  `tests/test_defer_source.py::test_rematerialization_new_archive_ledger_update_history_chain`
  (the deferral re-materialization semantics).

## 4. Tests (minimum, new `tests/test_exclusion_durability.py`)

- A fixture staging set with a retired source, a deferred source and a normal source;
  compaction writes only the normal source; excluded rows are absent from train/eval and
  from the presence ledger; the normal source is unchanged.
- Category scoping: retired in `physics` does not exclude the same dataset in `chemistry`.
- A `--revise`/reintegration scenario: an excluded source's revised record is staged but
  not materialized; the revised view excludes it.
- Idempotent second compaction (bytes stable; ledger untouched).
- A valid-gate fixture: after compaction the gate has no view failures and no excluded
  contributor (or use the existing gate fixture pattern).
- **Pre-fix regression proof:** at least one test fails against the pre-fix module
  (compaction re-materializes the excluded row).
- No existing test weakened; all version literals updated.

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

The r14 `parallel_speed` wall-clock test is the known machine-load flake; judge per
sample.

## 6. Falsification

`git worktree` at `6e038eb` + only `tests/test_exclusion_durability.py`; the new test(s)
must fail for the right reason. Never `git stash`.

## 7. Return contract

Write `qa_qc/reports/HARDEN-1_iter1_coder.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: CODER;
DONE/BLOCKED/NEEDS-DECISION; FILES_CHANGED, TESTS_ADDED, APPROACH, PROBES, DEVIATIONS,
RISKS_FOR_AUDITOR, UNVERIFIED).

## 8. Fences

- Never write the candidate/release package, `harvested_datasets/`, `harvester_state.db`,
  or the snapshot.
- No config/policy/probe changes; no dependency additions; no test weakening.
- UTF-8/LF; no commit; leave the tree dirty.