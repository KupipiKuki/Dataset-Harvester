# Coder Handoff — `DEFER-UNVERIFIED-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `941b520` on `main`
> **Working tree at issue:** clean

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task and its regression tests. You do
not verify your own work; an independent QAQC pass follows.

Rules: read the task and binding context before editing; scope discipline; no test or
probe weakening; stdlib only; UTF-8 / LF (CR = 0); do not commit; leave the tree dirty.

## 2. Objective

Add a **recoverable deferral lever** for the five sources that cannot be source-validated
yet. Unlike `--retire-source` (a permanent exclusion), deferral moves the source's rows
out of the release views into a preserved archive and records a `pending-verification`
entry, so the release gate can pass now and a later pass can attempt verification from
other sources.

**Command:**

```
python gemma_dataset_harvester.py --config <cfg> [--category <cat>] \
  --defer-source <dataset_id> --defer-note "<rationale>" --deferred-by "<identity>" \
  [--duplicate-report <path>]
```

**Acceptance criteria:**

1. `--defer-source` removes every `(dataset, category)` row from the category's
   `train.jsonl`/`eval.jsonl` views (all revisions), atomically and byte-verbatim for
   every surviving line (content + terminator, same discipline as
   `_retire_strip_view_rows`), and writes the removed rows to a preserved archive:
   `<output_dir>/<category>/deferred/<slug>@<sha>__<stamp>.jsonl` (train rows first,
   then eval rows, in file order, raw bytes content+terminator). A sibling
   `<archive>.provenance.json` records the dataset, category, revision, per-view counts,
   the removed view/line locations in archive order, archive sha256/bytes, the duplicate
   profile, `deferred_by`, `note`, `deferred_at` UTC, `status: "pending-verification"`,
   and an empty `verification_attempts` list. The dataset id must be slugged for the
   filename (no raw `/`, `..`, or path separators; assert the archive stays under
   `deferred/`).
2. The deferral is recorded in the state DB as a new `deferred_sources` ledger
   (dataset_id, category, revision at deferral, rows_deferred_train/eval, archive_path,
   archive_sha256, archive_bytes, duplicate_profile JSON, deferred_by, note, deferred_at
   UTC, status) with a schema migration (v9 → v10) safe on an existing DB and a fresh
   one. The ledger row's PK is `(dataset_id, category)`.
3. A subsequent `--export-check` no longer counts the deferred dataset as a contributor
   (no view rows → no contributor entry), the report carries a top-level
   `deferred_sources` section with the archive/evidence fields, and the gate still exits
   0 when no other blocker remains. The gate logic itself is unchanged: deferred sources
   are a read-only evidence section, not a verdict.
4. Idempotent: re-deferring an already-deferred source is a 0-row no-op — no view
   rewrite, no new archive, no ledger change. If rows are later re-materialized (a future
   compaction), a re-defer creates a **new** archive (distinct stamp), updates the ledger
   row to the new archive, and leaves the prior archive file on disk; the new provenance
   records the prior archive sha in `deferral_history`.
5. Staging files, provenance sidecars, `quarantine.jsonl`, `revised.jsonl`, and the state
   rows are **not** deleted (the `--recover` preserve-staging discipline). Deferral moves
   only the exported view rows. A fully-deferred view is emptied, never deleted.
6. The lever is lock-guarded under its own mode (`defer-source`), refuses with
   `RUN_EXIT_LOCKED` (2) while a harvest holds the lock, exits after the action, and
   composes with nothing else (like `--recover`). `--defer-note` and `--deferred-by` are
   required non-blank (validated before any lock/DB/archive work).
7. `--duplicate-report <path>` is optional: when supplied, read the DUP-CHECK-1 report,
   validate `schema`/`mode` and that `sources[dataset_id]` exists, and store that
   source block as the ledger/provenance `duplicate_profile`. When absent, store `null`
   with a note; do not invent counts. A supplied report that is invalid or lacks the
   source is a loud failure (exit nonzero, no rows moved, no archive/ledger write).
8. `--help` documents `--defer-source` / `--defer-note` / `--deferred-by` /
   `--duplicate-report`; the action is read-only apart from the views, archive, ledger,
   and report.
9. `HARVESTER_VERSION` bumps `0.9.0-live11` → `0.9.0-live12`; `SCHEMA_VERSION` bumps
   9 → 10. Update the deliberate pins (`tests/test_remediation_near2.py`,
   `r13.py`, `r15.py` table set + version, `r16.py`, `r6.py`) without weakening any
   assertion.

## 3. Binding context

- `_retire_strip_view_rows` (~`:8058`) is the audited byte-verbatim view filter (segment
  split over `\r\n|\r|\n`, match on `str(rec.get("source_dataset")) == dataset_id`,
  sibling `.tmp` + fsync + `os.replace`). Reuse it or factor a shared helper that also
  returns the removed `(content, terminator)` segments; the retire behavior must stay
  byte-identical. Do not invent a different read model.
- `_run_retire_source` (~`:8128`) and the `retired_sources` table/methods/ledger
  (~`:1179`, `:1660`) are the closest precedents for the standalone lock-guarded action,
  the additive table, the report section, and idempotency.
- `build_export_gate_report` (~`:7667`) and `_run_export_check` (~`:8211`) are where the
  `retired_sources` section was added; add `deferred_sources` the same way (scoped to
  the checked categories, read-only, key always present). Check whether any test pins the
  exact report key set and update it deliberately.
- `_atomic_write_json` is the atomic JSON writer for the sidecar; the archive is a raw
  byte write (the same binary atomic discipline as the view filter). `_dataset_sha_key`
  (~`:2763`) normalizes the revision; the source has no state row (the five are
  `STATE_MISSING`), so use the single distinct view-row `sha` and record the set in the
  provenance; a dataset with multiple view revisions uses the sorted first sha as the
  display key and records all of them.
- DUP-CHECK-1 (`34b9de3`) is committed. Its report shape: top-level `schema`, `mode`,
  `threshold`, `sources[dataset_id]` with `rows`, `train`, `eval`,
  `rows_with_duplicates`, `internal`, `cross_source`, `unique_rows`. The candidate
  report is at `candidate\duplicate_report_candidate.json`; the five source blocks are
  summarized in `qa_qc/reports/DUP-CHECK-1_candidate_profile.md` §5.
- The five sources/categories/revisions (from the candidate views):
  - python `CodeT5SmallCAPS/CAPS_Python` — `70d4d73872f42366c00cddbc578259ad386ea715`, 462 train / 38 eval
  - python `code-rag-bench/github-repos-python` — `307ea799bf6fc64ca1145e51f0dd27e5c91f0fe3`, 452 / 48
  - python `dlface/python_code_starcoder_completion` — `2c45829c93ce314ef834001d9156e96ea06cf522`, 455 / 45
  - python `vlinhd11/python-github-code` — `84c218c95d90a238774bb8735b6f792cc4e6dfac`, 450 / 50
  - biology `maximkayo/biology_default_guacomole` — `50257098bad1bd9aa246d6e1b1bb2b6bf6416e49`, 310 / 0
  Total 2,310 rows; 2,263 unique in the audit. The operator executes these after QA
  (fence §8); do not touch the candidate yourself.
- The archive is a **separate entry**, not a deletion. Later verification reads the
  archive + provenance + ledger; no `--restore` is required in this task.

## 4. Current state

- Expected files: `gemma_dataset_harvester.py`, `tests/test_defer_source.py` (new), the
  five pin files. No config/probe changes.
- Fences: checkout `harvested_datasets/`, `harvester_state.db`, the ops candidate, and
  `SNAP-20261203-PROD-BASE` are untouchable; no gate weakening; no dependency additions.

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python -m pytest tests/test_defer_source.py -v
```

Expected: pytest fully green (824 collected: 796 + 28 new), pyflakes exit 0, help shows
the four flags. The `r14 parallel_speed` wall-clock test is a known machine-load flake;
report samples honestly and use `-m "not parallel_speed"` plus the isolated test for the
governing distinction.

**New tests must cover (minimum):**

- archive byte-exactness: mixed CRLF/LF, blank/torn/undecodable surviving lines, an
  unterminated tail, train+eval order, no `.tmp`, archive sha matches the sidecar;
- ledger fields (dataset/category/sha/counts/archive path+sha/duplicate profile/identity/
  note/UTC/status) and the provenance location map;
- duplicate-report ingestion: valid block stored; absent -> null; invalid/missing source
  -> loud failure with no view/archive/ledger change;
- gate: contributor gone, `deferred_sources` section present with the evidence, gate
  exits 0 when only the deferred source was blocking; `retired_sources` still works;
- idempotent no-op; re-materialization -> new archive + ledger update + old archive kept;
- lock refusal (`RUN_EXIT_LOCKED`, nothing moved/created), flags required before work;
- fresh v10 DB and an existing v9 DB migration (drop table + user_version=9 -> reopen ->
  table back, data intact, CLI works); the exact migrated-table set updated;
- staging/sidecar/quarantine/revised/state untouched; emptied-not-deleted view;
- slug/path safety (`/`, `..`, unusual characters) keeps the archive under `deferred/`;
- `--category` scope and no-match behavior; help surface / pre-fix regression proof
  (flag absent at the pre-fix commit), plus at least one test that fails pre-fix.

## 6. Firsthand requirements

- Reproduce the views→contributor mapping and the retire byte filter yourself; do not
  trust the handoff's line numbers.
- Build a fixture output tree with a clean gate, a staging file, a sidecar, quarantine and
  revised; defer the source and prove only the views + archive + ledger + report changed.
- Falsify the new test file in a `git worktree` at `941b520` with only the new test file
  added; the flag/help tests must fail there for the right reason (never `git stash`).
- Confirm a re-materialization produces a second archive and preserves the first.

## 7. Return contract

Write `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` (handoffs/README §7.6 order) and
end both it and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE:
CODER; verdict DONE/BLOCKED/NEEDS-DECISION; FILES_CHANGED, TESTS_ADDED, APPROACH, PROBES,
DEVIATIONS, RISKS_FOR_AUDITOR, UNVERIFIED). Observed values only.

## 8. Fences

- Never write the checkout's `harvested_datasets/`, `harvester_state.db`, the ops
  candidate, or the snapshot. The operator executes on the candidate after QA.
- Do not modify `configs/production_categories.yaml` or any policy allowlist.
- Do not weaken the export gate, tests, or probes; no new dependencies.
- One-off scripts under `qa_qc/reports/`; task code in the module and its tests.
- UTF-8 / LF; `ensure_ascii=False` stays with its newline-exact readers.
- Do not commit. Leave the tree dirty for verification.