# KAGGLE-1 iteration 1 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first) |
| Role | AUDITOR (read-only judgment gate) |
| Mode | A (repo access + shell) |
| Base commit | `31c21df` |
| Date | 2026-12-06 |
| HEAD at return | `31c21df` |
| Tree at return | 1 modified + 1 staged-added (`gemma_dataset_harvester.py`, `tests/test_kaggle_source.py`); rest untracked evidence |
| Inputs | `handoffs/KAGGLE-1_coder_handoff.md`, `handoffs/KAGGLE-1_qaqc_handoff.md`, `qa_qc/reports/KAGGLE-1_coder_notes.md`, `qa_qc/reports/KAGGLE-1_iter1_qa.md`, the diff |

## 2. Decision I had to make myself

Two QAQC flags were candidates for rejection. I verified both against code and by
mutation rather than accepting either summary.

**FLAG 2 — `qualified_dataset_key` does not raise on colon/empty provider.**
True: the shipped body is `if provider == HF_PROVIDER: return dataset_id; return f"{provider}:{dataset_id}"` (`gh:5584-5586`), with no validation. The *reverted first
attempt* had that validation; the landed version documents the limitation instead
("injective for reasonable ids"). Its tests assert only documented behavior, so
they are not vacuous, and A3's verbatim text ("injective for reasonable ids")
is met. **Not a rejection.** Carried as a SUGGESTION for KAGGLE-2, where the
helper first gets called with a new provider's ids; an escaping revision is a
one-line change plus a data migration only if a real id ever contains ':'.

**FLAG 1 — no test catches a hard-coded plan-item provider.**
True and material. I mutated the plan-build site
(`_HarvestPlanItem(..., provider=source.provider)` → `provider='huggingface'`)
in a scratch copy and ran the new suite: **18 passed, exit 0**. The only test
touching that field (`test_plan_items_record_source_provider_during_harvest`,
`tests/test_kaggle_source.py:319`) uses the *default* HF source, whose provider
is already `"huggingface"`, so the mutation is invisible; the custom-source test
asserts the DB row status but not the plan item's provider.

This is the field's entire reason to exist: KAGGLE-2 will read `item.provider`
to write provider-qualified provenance. A seam that mislabels every Kaggle row
as `huggingface` is exactly the class of defect this task was built to prevent —
the same class as the HF-key drift the handoff §3.3 makes a hard invariant. The
task adds the field and must pin where it comes from. This is a missing negative
test for the added behavior, which the auditor rules make a REJECT condition.

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 boundary exists and is used | **MET** | `DatasetSource` `gh:5477`, `HuggingFaceSource` `gh:5513`; four call sites `gh:6288` (discover), `gh:6014` via `_preview_fetch` `gh:6479`, `gh:6754` (bulk open), `gh:6449` (license); `provider=source.provider` `gh:6432`. QAQC removed each call site (M1–M4) and each was caught. |
| A2 zero behavioral drift | **MET** | 856 passed/1 skipped (orchestrator + QAQC, independent); baseline 838/1 re-proven at `31c21df`; `git diff 31c21df -- tests/` shows only the new file; my HF-namespacing mutation failed 5/13. |
| A3 key helper | **MET** | `gh:5570`; HF passthrough unconditional, non-HF namespaced, deterministic, injective for sampled ids; 6 tests, non-vacuous. |
| A4 no Kaggle dependency | **MET** | Subprocess `sys.meta_path` blocker (coder, QAQC, and my tree audit all separate) import + machinery OK. |
| A5 scope | **MET** | Tree audit PASS (598 files, only the 2 declared); no `SCHEMA_VERSION`/provenance/ledger change. |
| (coverage) provider attribution pinned | **UNMET** | FLAG 1: hard-coded provider stays green (mutation M6, 18/18). |

## 4. Firsthand checks

- Diff read in full; all 12 hunks are the provider seam + `typing` import.
- Falsification 1 (auditor): HF ids namespaced in a scratch copy →
  **5 failed, 13 passed**, incl. `test_hf_fixture_run_raw_ids_and_delegation`
  and `test_module_imports_in_subprocess_without_kaggle`.
- Falsification 2 (auditor, FLAG 1): plan-item `provider=source.provider` →
  `provider='huggingface'` → **18 passed**. Undetected.
- `harvest_category` signature adds a trailing keyword `source=None`; existing
  positional callers unaffected. `run()`'s five-arg call (`gh:10609`) remains.

## 5. Scope / EOL / coverage

Scope CLEAN; EOL CLEAN (CR=0 on all touched files); coverage N/A beyond the
suite. Stale `.git/worktrees` metadata with locked handles is pre-existing and
unrelated.

## 6. Falsification results

| Mutation | Outcome |
|---|---|
| HF ids namespaced (`qualified_dataset_key`) | 5 failed / 13 passed — caught |
| Each `source.` call site removed (M1–M4, QAQC) | caught by custom-source test |
| Plan-item provider hard-coded (M6, auditor) | **18 passed — NOT caught** |

## 7. Findings

1. `[material]` `tests/test_kaggle_source.py:319` / `gemma_dataset_harvester.py:6432`
   — the plan-item `provider` field's source-wiring is untested: hard-coding
   `"huggingface"` passes the whole new suite. KAGGLE-2 depends on this field for
   provider-qualified provenance; a regression mislabels every foreign row.
2. `[observation]` `gemma_dataset_harvester.py:5584-5586` — `qualified_dataset_key`
   performs no validation (no raise on colon/empty provider); documented as
   "reasonable ids" only. Fine for KAGGLE-1; require explicit handling in KAGGLE-2.
3. `[observation]` run() deviation ratified (A1 met in effect; explicit `source=`
   would TypeError the frozen r9 five-arg doubles). Closing it literally needs a
   process-approved edit of frozen tests and is not required.

## 8. Open flags for the next role

- The provider-attribution test must exercise a **custom (non-HF) source** and
  assert the plan item's `provider` equals that source's id — not the default.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: 31c21df
TREE_AT_RETURN: 1 modified + 1 staged, 19 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_iter1_audit.md
BATTERY:
  pytest:           PASS 856 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13)
  help:             PASS
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
  coverage:         N/A
CRITERIA:
  A1 "boundary exists and is used"  MET — four call sites, QAQC M1-M4 caught
  A2 "zero drift"                   MET — 856/1, 5/13 on namespacing mutation
  A3 "key helper"                   MET — 6 non-vacuous tests
  A4 "no kaggle dependency"         MET — subprocess meta_path blocker
  A5 "scope"                        MET — tree audit PASS, no schema/ledger change
  (coverage) provider attribution   UNMET — hard-coded provider stays green (M6)
FINDINGS:
  1. [material] tests/test_kaggle_source.py:319 + gh:6432 — plan-item provider
     wiring untested; hard-coding 'huggingface' passes 18/18.
  2. [observation] gh:5584-5586 — qualified_dataset_key has no validation.
  3. [observation] run() deviation ratified (A1 met in effect).
REQUIRED-CHANGES:
  1. Add a test that harvests via a CUSTOM (non-HF) source and asserts the
     resulting plan item's `provider` equals that source's provider id (e.g.
     'kaggle'), so that hard-coding `provider='huggingface'` at gh:6432 fails
     the suite. Acceptance: with the M6 mutation (provider hard-coded), the new
     test fails; on the unmutated tree the full suite passes.
SUGGESTIONS:
  - Make qualified_dataset_key reject ':' in provider (and empty) before KAGGLE-2
    calls it with real ids. — owner: KAGGLE-2
  - ratify the run() five-arg shape in the plan as the intended pattern. — owner: future
UNVERIFIED: NONE
VERDICT: REJECT
=== END RETURN ===
```
