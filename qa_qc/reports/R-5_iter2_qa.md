# QA/QC Report — R-5, iteration 2 (scoped re-verification, doc-only delta)

- Task: `R-5 | P1 | Retry/backoff state machine | H-1b, M-6`
- Iteration-1 verdict: **PASS** (`qa_qc/reports/R-5_iter1_qa.md`, 41/41 checks) with exactly two required doc-truthfulness fixes; auditor rejected on those two only and fenced the logic/tests.
- Repo: HEAD `47a5e98`, tree DIRTY. Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| Gate | Result |
|---|---|
| (a) no unconditional last-good-version retention claim anywhere | **PASS** |
| (b) family-scoped retention statement (pre-row-loop + ERROR_EXHAUSTED retained; zero-yield purge consequence + pinning test) | **PASS** — matches my iteration-1 (k3) counterexample exactly |
| (c) backfill comment (version-gated re-run, transient phantom re-creation, compaction harmlessness) | **PASS** |
| Comment-only scope (no code/test line changed) | **PASS** — audited added *and* removed non-comment lines; tests unchanged vs iteration-1 numstat; fenced suites + probes byte-identical |
| Battery (`pytest` 106 / pyflakes 0 / probes 3-13, P5×3 INFO, no flips) | **PASS** |
| Behavioural re-run of the state machine | **PASS** — my 41-check iteration-1 script still `FAILURES: 0` |
| Out-of-scope doc edit (`REMEDIATION_PLAN.md`) | note (not code/test; content matches the audit ruling) |

**Overall: PASS.** Both required changes are made truthfully and nothing else moved.

## 1. The two comment blocks (read in place)

**Dead-letter block (`:319-337`)** — now family-scoped:

> "a dead-lettered or skipped dataset never itself triggers a purge - the only purge paths are (a) a COMPLETED row loop and (b) `_reconcile_staging_versions`, which requires row status HARVESTED. Retention of previous-version records is therefore family-scoped: they are retained across pre-row-loop failures (`LOAD_ERROR` / `GEMMA_ERROR` / `EMPTY_DATASET` / `SCHEMA_INVALID` / `REJECTED_BY_GEMMA` - all `continue` before the row loop) and across the `ERROR_EXHAUSTED` dead-letter … They are NOT retained when the zero-yield family completes a row loop that stages zero records: the superseded version's staging is purged immediately (ratified R-2 revise-to-latest policy, pinned by `test_version_bump_to_zero_rows_purges_staging`), so after a `HARVESTED_EMPTY` on a version bump - and a fortiori after `YIELD_EXHAUSTED` - that dataset's corpus contribution is zero."

Cross-check against code/evidence:
- purge paths: the only `unlink()` sites are `_purge_superseded_staging` (:1130/:1132) and `_reconcile_staging_versions` (:1183 merge-source after content is merged, :1196 superseded) → "(a)/(b)" is exact.
- the five named statuses are all recorded before the row loop (`LOAD_ERROR` at preview/stream open, `GEMMA_ERROR` at schema-map, `EMPTY_DATASET` at empty preview, `SCHEMA_INVALID` at parse failure and at harvest-site re-validation, `REJECTED_BY_GEMMA` at the accept gate) — all `continue` into the next dataset.
- the negative case matches my iteration-1 (k3) counterexample: v1 content present → zero-yield version bump → `YIELD_EXHAUSTED` → corpus contribution zero (purge inside the completed row loop). The cited pin exists (`tests/test_remediation_r2.py:429`).

**Backfill block (`:436-453`)**:

> "INSERT OR IGNORE keeps already-mirrored rows converged, but it does not make the backfill a no-op (see below). … the backfill is version-gated on PRAGMA user_version — it re-runs once per schema bump … (the 2 -> 3 bump in R-5 re-ran it). INSERT OR IGNORE re-creates transient phantom presence rows for content_index claims with no physical staging backing … These are harmless: start-of-category compaction rebuilds content_category as a derived cache from the materialized staging set before any row loop consults it, so no dedup decision ever reads a phantom row."

Cross-check: verified in iteration 1 (j) — `phantom after open=True`, `after first compaction=False`; the start-of-category order is `_migrate_legacy_tree → _reconcile_staging_versions → _compact_category` (:1417-1419) and no presence read precedes it in `harvest_category`. Both former false claims ("no-op", "runs exactly once") are gone; the residual word "no-op" appears only inside the negating sentence.

**Grep proof (run independently):** `last good` → 0 hits; `always retains` / `retains the last` / `never has its staging purged` → 0 hits. Retention-adjacent hits: the new family-scoped block, the (accurate) `HARVESTED_EMPTY` doc bullet about the version-bump purge, and the operator-recovery sentence *"recovery is idempotent and never loses corpus content (deleting a row never deletes staging …)"* — operation-scoped and accurate (DELETE-row recovery re-verified working in iteration 1 (k)).

## 2. Comment-only scope

- `git diff 47a5e98 -- gemma_dataset_harvester.py` = +288/−75 (iteration 1 was +262/−64; delta is comment expansion). I audited **every** added and removed non-comment line: all belong to the iteration-1 R-5 code changes I already reviewed (constants, `next_eligible_at` column/migration, `needs_harvest` rewrite, `record_result` rewrite, short-code call sites, `dup_skip_count`/`new_presence_claims`/`HARVESTED_DUP_ONLY`). No unfamiliar code line was added, and no iteration-1 code line was reverted or altered.
- Independent confirmation the code is byte-stable where it matters: `R-5_iter1_whatif.py` still finds its exact `record_result` patch target (it prints "PATCH TARGET NOT FOUND" otherwise) and reproduces the identical 5 test failures.
- `git diff 47a5e98 -- tests/`: r3 42/15 and r4 4/2 — the identical iteration-1 numstat (nothing new); `test_remediation_r5.py` mtime precedes both comment edits; `test_harvester.py`, `test_remediation_r1.py`, `test_remediation_r2.py`, `qa_qc/probe_findings.py` byte-identical.

## 3. Battery

```
> python -m pytest tests -q          106 passed in 9.23s
> python -m pyflakes …               pyflakes-exit=0
> python qa_qc/probe_findings.py
  [INFO] P5 GEMMA_ERROR / LOAD_ERROR / EMPTY_DATASET  -> needs_harvest=False
  PROBES COMPLETE: 3/13 suspected defects confirmed.      (exit 1, expected; no INFO→CONFIRMED flips)
> python qa_qc/reports/R-5_iter1_verify.py     FAILURES: 0 (41 checks; doc-block family check still passes)
```

## 4. Notes for the auditor

1. **`REMEDIATION_PLAN.md` is modified in the same tree** (+3/−1 vs `47a5e98`, mtime 7 s after the harvester): it records the R-5 SCHEMA_INVALID amendment ("R-5 audit, accepted deviation", citing this QA report), corrects the R-9 "corpus-retains-last-good-version" wording to family-scoped, and adds an R-6 streak note. Content is accurate and consistent with the ruling; it is not code/test and is most plausibly the auditor/orchestrator's own amendment — please confirm ownership so it lands in the right commit.
2. My iteration-1 script's `(d0)` NOTE still *prints* the old sentence it was written to flag (hard-coded text in my script, not a claim in the file); the file itself no longer contains it.

VERDICT: PASS