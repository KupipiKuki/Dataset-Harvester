# QAQC Handoff — `SRC-RETIRE-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `8bb744c`
> **Recorded handoff base:** `3509e73` (docs-only delta; the coder used the current tree)
> **Working tree at issue:** DIRTY — expected change set: `gemma_dataset_harvester.py`,
> `tests/test_retire_source.py` (new), the five deliberate schema/version pin files,
> and the coder report/probe under `qa_qc/reports/`

---

## 1. Your role

You are **QAQC**: an independent verifier, deliberately a different model family from
the coder. Your job is skepticism, not repair.

- You must **not** modify source or test files.
- You may write evidence scripts and your report only under `qa_qc/reports/`.
- Judge the code and the evidence, not the coder's confidence.
- When in doubt, FAIL with specifics. The iteration budget exists for a reason.

## 2. Objective and acceptance criteria (verbatim from the handoff)

**Objective:** add an operator CLI lever `--retire-source` that removes one dataset's
contribution from the exported corpus and records the exclusion as evidence.

1. `python gemma_dataset_harvester.py --config <cfg> --category <cat> --retire-source <dataset_id> --retire-note "<rationale>" --retired-by "<identity>"` removes every row of `(dataset_id, category)` from the category's `train.jsonl` and `eval.jsonl` views under `harvester.output_dir`, writing atomically (temp file + rename) and preserving every other row byte-for-byte (line-ending discipline included).
2. The retirement is recorded in the state DB as a new `retired_sources` ledger (dataset, category, revision at retirement, rows removed per view, retired_by, note, retired_at UTC) — including a state-schema migration with a version bump, or a documented additive-table decision if the existing machinery supports it; the migration must be safe against both an existing DB and a fresh one.
3. A subsequent `--export-check` no longer counts the retired dataset as a contributor (no view rows → no contributor entry), and the export report/manifest surfaces the retirement (e.g. a `retired_sources` section) so the promotion decision sees the exclusion with its rationale.
4. The lever is idempotent: retiring an already-retired dataset succeeds as a no-op (0 rows removed) without corrupting the ledger.
5. Staging behavior: the dataset's staging files are **not** deleted (mirrors `--recover`'s preserve-staging discipline); retirement removes only the exported rows and records evidence. The quarantine view is untouched.
6. The lever refuses to run concurrently with a harvest (reuse the run-lock discipline, lock name distinct per action), and exits after the retirement — composable with nothing else, like `--recover`.

**Binding context:** the export gate groups contributors from the materialized views
(`_run_export_check` / `build_export_gate_report`; the grouping key is
`str(rec.get("source_dataset"))`). Views are the membership authority; a dataset with
zero view rows contributes nothing. The ledger is additive; `SCHEMA_VERSION` was 8.
`--recover` is the closest precedent.

## 3. Coder's report (read it in full)

`qa_qc/reports/SRC-RETIRE-1_iter1_coder.md` — coder verdict **DONE**. Key claims:

- `pytest tests/ -x -q` → 768 passed, 1 skipped (one earlier full-suite r14 flake,
  disclosed as pre-existing); pyflakes exit 0; help exit 0 with the three flags.
- 13 new tests in `tests/test_retire_source.py`; 13 failed against the pre-fix module.
- `SCHEMA_VERSION` 8→9 (additive `CREATE TABLE IF NOT EXISTS` + version bump),
  `HARVESTER_VERSION` live9→live10; five test-pin files updated deliberately.
- New raw-byte atomic writer `_retire_strip_view_rows` (deliberate second write path,
  because the existing writers would re-serialize/normalize survivors).
- Compaction re-materialization and combined-flag precedence are disclosed boundaries.

## 4. Architect verification already performed (do not trust it; reproduce)

Report: `qa_qc/reports/SRC-RETIRE-1_iter1_orchestrator_verify.md`. Observed:

- Scope: 6 modified + 3 untracked, matching the expected set; probes/config/production
  tree untouched; `git diff --check` clean.
- Full suite: one r14 `parallel_speed` failure while other commands ran, then
  **768 passed, 1 skipped** alone; release-gate split **767 passed, 1 skipped, 1
  deselected**; isolated r14 **passed** in 27.24s; baseline worktree **755 passed, 1
  skipped** with r14 passing.
- Falsification in a `git worktree` at `8bb744c` + only the new test file → **13 failed**.
- pyflakes exit 0; help exit 0; 13 new tests pass; fixture probe `PROBE-OK`; CR=0 on all
  9 new/modified text files.

## 5. Mandatory battery (run all, capture the real output)

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_retire_source.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/reports/SRC-RETIRE-1_fixture_probe.py
git status --porcelain
git diff --stat 8bb744c
```

Interpret the r14 `parallel_speed` test per-sample and honestly: it is a known
machine-load flake already isolated by the project's release gate. Do not pass or fail
the task on a single wall-clock sample; fail only if the isolated speed check or the
rest of the suite is red, or if the change caused a regression.

## 6. Firsthand requirements (do not trust the coder or the architect)

1. **Views→contributor mapping** — read `_run_export_check` /
   `build_export_gate_report` and confirm the grouping key; build a small fixture DB +
   output tree and show a no-rows dataset is not a contributor.
2. **Byte identity** — construct a view with mixed `\r\n`, `\n`, an unterminated tail,
   a blank line, a torn/non-JSON line, and a non-matching dataset row; retire one
   dataset and assert the survivors are byte-identical (content + terminator) and the
   retired segments are gone across **all revisions**. Check the `.tmp` discipline and
   that a fully-retired view is emptied, not deleted.
3. **Ledger** — verify the row (dataset, category, revision, per-view counts,
   retired_by, note, UTC timestamp), the fresh-DB path, and an existing v8 DB (drop the
   table + set user_version=8, reopen, confirm table + version + data intact + CLI
   works). Confirm the schema bump is deliberate and the pins are not weakened.
4. **Idempotency** — second call: exit 0, 0 rows, views byte-identical, ledger
   untouched; a re-materialization followed by a re-retirement re-records one row.
5. **Export check** — pre/post gate: contributor entry disappears, surviving
   contributor stays allowed, `retired_sources` section carries the rationale, and the
   key exists even when empty.
6. **Preservation** — staging files, provenance sidecars, `quarantine.jsonl`,
   `revised.jsonl`, and the state row remain untouched; quarantine is not modified.
7. **Lock** — a held lock yields `RUN_EXIT_LOCKED`, removes nothing, does not create
   the DB; success releases its own lock.
8. **Falsification** — in a `git worktree` at `8bb744c`, add only the new test file and
   confirm the tests fail there for the right reason. Never `git stash` on a dirty tree.
9. **Test adequacy** — read the 13 tests; confirm they pin the invariant (byte-exact
   survivors, all revisions, migration, idempotency, lock, report) and are not vacuous
   or fixture-special-cased. Confirm the five pin-file changes only move version/schema
   literals and extend the exact table-set assertion.

## 7. Judgment items for your disposition (not automatic failures)

- **Compaction re-materialization:** a later harvest's compaction can rebuild the views
  from preserved staging and re-materialize retired rows. Is the documented
  retire→check→promote boundary + gate report enough for this task's criteria?
- **Second write path:** is `_retire_strip_view_rows` justified by criterion 1's
  byte-for-byte requirement, and does it use the same atomic discipline?
- **Per-file atomicity:** train and eval are replaced atomically one at a time; the
  ledger is written after both. Is that within "writing atomically (temp file + rename)"?
- **Combined flags:** `--retire-source` + another action follows the existing silent
  precedence. Acceptable for "composable with nothing else, like `--recover`"?
- **Lock release on DB-open failure:** the `HarvesterStateDB(...)` construction sits
  before the `try/finally` that releases the lock (same shape as neighbouring
  `--decide-*` actions). Material?
- **Revision evidence:** the ledger's `sha` prefers the state row's revision, falling
  back to the first removed view row. Is that the right "revision at retirement"?

## 8. Verdict rules

**FAIL** if any battery item fails (allowing the documented r14 flake only when the
isolated speed check and the rest of the suite are green), an acceptance criterion is
unmet, a regression is introduced, tests were weakened, scope drifted, EOL/byte-identity
is broken, or a canonical sentence is false. **PASS** only when all of the above are
clean.

## 9. Return contract

Write `qa_qc/reports/SRC-RETIRE-1_iter1_qa.md` using the section order in
`handoffs/README.md` §7.6, and end both the file and your chat reply with the identical
`=== HANDOFF RETURN ===` block (ROLE: QAQC; verdict `PASS` / `FAIL`). `FAIL` requires at
least one numbered `FAILURES` entry with evidence and an acceptance-testable required
change. Include the observed r14 samples and the release-gate split. Do not omit the
block; a return without it is sent back before bookkeeping.