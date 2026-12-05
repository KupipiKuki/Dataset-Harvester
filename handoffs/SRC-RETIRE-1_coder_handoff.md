# Coder Handoff — `SRC-RETIRE-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the orchestrator (operator ruling recorded in [`qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md`](../qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md) §6)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `3509e73` on `main`
> **Working tree at issue:** clean

---

## 1. Your role

You are the **CODER**. Implement exactly **one** remediation task and its regression
tests. You do not verify your own work — an independent QAQC pass follows.

Rules:

- No scope beyond this task; no workflow/config changes mixed in.
- Every new/modified text file: UTF-8, **LF only** (CR = 0).
- Never weaken or delete existing tests or probe assertions.

## 2. Objective

**Operator ruling (verbatim from the promotion review):**

> The 9 sources that can no longer be source-validated (8 whose upstream removed the
> train split, 1 rejected by the model at its current revision — 532 legacy rows) are
> **excluded** from the release inventory. Executing the exclusion requires a
> documented source-retirement lever, because no CLI command exists today that removes
> a source's rows from the candidate views.

**Task:** add an operator CLI lever `--retire-source` that removes one dataset's
contribution from the exported corpus and records the exclusion as evidence.

**Acceptance criteria:**

1. `python gemma_dataset_harvester.py --config <cfg> --category <cat> --retire-source <dataset_id> --retire-note "<rationale>" --retired-by "<identity>"` removes every row of `(dataset_id, category)` from the category's `train.jsonl` and `eval.jsonl` views under `harvester.output_dir`, writing atomically (temp file + rename) and preserving every other row byte-for-byte (line-ending discipline included).
2. The retirement is recorded in the state DB as a new `retired_sources` ledger (dataset, category, revision at retirement, rows removed per view, retired_by, note, retired_at UTC) — including a state-schema migration with a version bump, or a documented additive-table decision if the existing machinery supports it; the migration must be safe against both an existing DB and a fresh one.
3. A subsequent `--export-check` no longer counts the retired dataset as a contributor (no view rows → no contributor entry), and the export report/manifest surfaces the retirement (e.g. a `retired_sources` section) so the promotion decision sees the exclusion with its rationale.
4. The lever is idempotent: retiring an already-retired dataset succeeds as a no-op (0 rows removed) without corrupting the ledger.
5. Staging behavior: the dataset's staging files are **not** deleted (mirrors `--recover`'s preserve-staging discipline); retirement removes only the exported rows and records evidence. The quarantine view is untouched.
6. The lever refuses to run concurrently with a harvest (reuse the run-lock discipline, lock name distinct per action), and exits after the retirement — composable with nothing else, like `--recover`.

## 3. Binding context

- The export gate reads `<output_dir>/<category>/{train,eval}.jsonl` rows and resolves each to a staging provenance sidecar + state row (`_run_export_check` and helpers around `gemma_dataset_harvester.py:7232-7650`); verdicts are per `(dataset, revision)` contributor found **in the views** — a dataset with no view rows contributes nothing, which is exactly the lever's mechanism.
- Staging layout: `<output_dir>/<category>/staging/<ds>__<slug>@<sha>.{jsonl,provenance.json}`; view writes/compaction are owned by the coordinator thread with atomic replace discipline — reuse those helpers, do not invent a second write path.
- State DB: tables `harvested_datasets`, `license_decisions`, `split_role_decisions`, `schema_map_cache`, …; `state_schema_version` is currently **8** and pinned by tests (`tests/` reference it) — a bump must update those pins deliberately, or the ledger lands as an additive change with the version held; document whichever you choose in the docstring.
- `--recover` (`_recovery_delete_dataset_rows`, ~`:7186`) is the closest precedent: state-row deletion, staging untouched, exits after the action, idempotent.
- The R-16 CLI surface (`--list-deadletters`, `--unlock`, …) shows the established help-text and exit-code conventions (`RUN_EXIT_*` constants).

## 4. Current state

- The production-requalification candidate lives outside the repo at
  `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\`
  (own output root/state DB/config). The lever will be exercised there first; the
  checkout's `harvested_datasets/` is production data and must not be touched by the
  coder (fence §8).
- The 9 sources to retire after QA (do not retire them yourself): chemistry
  `hails/agieval-gaokao-chemistry`, `joey234/mmlu-college_chemistry-neg`,
  `joey234/mmlu-high_school_chemistry-neg-prepend`; biology `hails/agieval-gaokao-biology`,
  `joey234/mmlu-college_biology-neg`, `joey234/mmlu-high_school_biology-neg-prepend-fix`;
  electrical `brucewlee1/mmlu-electrical-engineering`, `cristiano-sartori/electrical_engineering`;
  physics `HydraLM/physics_dataset_standardized`.
- Expected files: `gemma_dataset_harvester.py` (lever + ledger + gate/report surfacing),
  `tests/test_retire_source*.py` (new), possibly `qa_qc/` tooling untouched.

## 5. Mandatory battery

Run and report verbatim results (exit codes and key lines):

```powershell
python -m pytest tests/ -x -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help        # shows --retire-source / --retire-note / --retired-by
```

Expected: pytest fully green (754+ existing tests plus the new ones), pyflakes exit 0,
help shows the new flags. Any red is a FAIL return, not a negotiation.

**New tests must cover (minimum):** retire removes exactly the dataset's rows from
both views and leaves others byte-identical; idempotent second call; ledger row
recorded with rationale; export-check no longer lists the contributor; concurrent
lock refusal; fresh-DB and existing-DB ledger migration; retirement surfaces in the
export report.

## 6. Firsthand requirements

Do not trust this handoff's claims about the gate; reproduce them yourself: read
`_run_export_check`, confirm the views→contributor mapping, and confirm with a small
fixture DB/output tree that a no-rows dataset is not a contributor. Write at least one
test that fails against the pre-fix binary (the lever does not exist) — that is your
regression proof.

## 7. Return contract

Write your report to `qa_qc/reports/SRC-RETIRE-1_iter1_coder.md` and paste the
`=== HANDOFF RETURN ===` block per `handoffs/README.md` §7 (coder block: FILES_CHANGED,
TESTS_ADDED, APPROACH, PROBES, DEVIATIONS, RISKS_FOR_AUDITOR; verdict vocabulary
DONE / BLOCKED / NEEDS-DECISION). Evidence file and chat block must be identical.

## 8. Fences

- Never write to the checkout's `harvested_datasets/` or `harvester_state.db` (live
  production data; the snapshot `SNAP-20261203-PROD-BASE` is the rollback and is
  untouchable).
- Do not modify `configs/production_categories.yaml` or any policy allowlist.
- Do not weaken the export gate or any test/probe assertion.
- One-off scripts go in `qa_qc/reports/`; the task code goes in the harvester and its
  tests. UTF-8 / LF discipline; `ensure_ascii=False` stays with its newline-exact readers.
- **Mode B fallback** (chat-only coder): return full replacement files + exact commands;
  the orchestrator applies, runs the battery, and only its runs count as evidence.
