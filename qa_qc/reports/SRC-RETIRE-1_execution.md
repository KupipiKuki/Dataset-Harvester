# SRC-RETIRE-1 — candidate retirement execution

## 1. Header

| Field | Value |
| --- | --- |
| Task | SRC-RETIRE-1 execution — apply the 9-source exclusion ruling to the requalification candidate |
| Code state | `30a0311` (lever audited: QAQC PASS, auditor APPROVE, 0 required changes); working tree clean at `d4bdda6` |
| Candidate | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\` |
| Candidate config | `production_categories_candidate.yaml` (absolute `output_dir`/`state_db`) |
| Snapshot / rollback reference | `SNAP-20261203-PROD-BASE` (pre-requalification) |
| Executed by | Architect session, on the owner's instruction; ledger identity **Jason Cheers (operator, owner)** |
| Ruling | Operator report `qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md` §6.2 (2026-12-04): the 9 unvalidatable sources are EXCLUDED |
| Date / UTC | 2026-12-05T02:06Z backup; retirements immediately after |

## 2. Pre-retirement state (observed)

- `export_gate_report_final_acceptance.json`: **32,179 rows, 14 blocked, 0 view failures**,
  empty `retired_sources`.
- Candidate state DB: `PRAGMA user_version = 8`; **no `retired_sources` table** (the
  migration ran on the first lever invocation, as designed).
- No run lock present.
- Exact JSON attribution of the 9 ruled sources in the views: **532 rows** —
  physics 500 (450 train / 50 eval); chemistry 12; biology 12; electrical 8.

### Backup / rollback

Consistent pre-retirement backup at
`O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\evidence\pre_retirement_views_20261205T0206Z\`:

- `views/<category>/{train,eval}.jsonl` — copies of all 10 view files;
- `harvester_state.db` — SQLite backup API copy, pre-retirement (v8);
- `export_gate_report_pre_retirement.json`;
- `pre_manifest.json` — SHA-256 + size of all **289** files under `harvested_datasets`;
- `post_manifest.json`, `retirement_diff.json`, `retirement_evidence_manifest.json`
  (SHA-256 of all 9 retire logs, the post-retirement gate log/report, and the manifests).

The pre-requalification `SNAP-20261203-PROD-BASE` remains the outer rollback reference;
this backup preserves the requalified 32,179-row candidate exactly.

## 3. Retirements executed

Nine `--retire-source` invocations, each `--category <cat>` with the owner identity and
the ruling rationale. All exited **0**. Logs: `candidate\retire_01_chemistry.log` …
`retire_09_physics.log`.

| # | Category | Dataset | State revision at retirement | Removed train / eval |
| --- | --- | --- | --- | --- |
| 1 | chemistry | `hails/agieval-gaokao-chemistry` | `96d28b642bd7…` | 1 / 3 |
| 2 | chemistry | `joey234/mmlu-college_chemistry-neg` | `c9983804ae16…` | 3 / 0 |
| 3 | chemistry | `joey234/mmlu-high_school_chemistry-neg-prepend` | `a6ff23ec9f30…` | 5 / 0 |
| 4 | biology | `hails/agieval-gaokao-biology` | `78831b0c4fbe…` | 1 / 3 |
| 5 | biology | `joey234/mmlu-college_biology-neg` | `d33182966272…` | 3 / 0 |
| 6 | biology | `joey234/mmlu-high_school_biology-neg-prepend-fix` | `7f1e350ac289…` | 5 / 0 |
| 7 | electrical | `brucewlee1/mmlu-electrical-engineering` | `3cb5cfeec7ab…` | 3 / 1 |
| 8 | electrical | `cristiano-sartori/electrical_engineering` | `3011b42b9bc2…` | 4 / 0 |
| 9 | physics | `HydraLM/physics_dataset_standardized` | `1b3e1507abd1…` | 450 / 50 |

Notes: the 8 upstream-train-split removals carry the upstream rationale; physics carries
the `REJECTED_BY_GEMMA` rationale (flattened conversation log, prompt/response in
separate rows, unmappable to a header/target QA pair).

## 4. Post-retirement state (observed)

- State DB: `PRAGMA user_version = 9`; **9 `retired_sources` rows**, one per
  (dataset, category), with the revision, per-view counts, identity, note and UTC
  timestamp. No duplicate rows.
- Views: **31,647 rows** — exactly 32,179 − 532.

| Category | Before | After | Delta |
| --- | --- | --- | --- |
| python | 15,422 | 15,422 | 0 |
| physics | 4,700 | 4,200 | −500 |
| chemistry | 4,800 | 4,788 | −12 |
| biology | 3,757 | 3,745 | −12 |
| electrical | 3,500 | 3,492 | −8 |
| **total** | **32,179** | **31,647** | **−532** |

- Tree diff (`pre_manifest` vs `post_manifest`, all 289 files): **exactly 8 changed
  files** — `physics`, `chemistry`, `biology`, `electrical` × `{train,eval}.jsonl`.
  No file added, none removed, **no `.tmp` residue**. Staging, provenance sidecars,
  `quarantine.jsonl`, `revised.jsonl` and the state rows are byte-identical.
- Fully-retired views (none in this run because every affected view retains other
  contributors) would be emptied, not deleted; the chemistry/biology/eval views that
  lost their only retired rows remain present and valid.

## 5. Post-retirement export gate (observed)

Command: `python gemma_dataset_harvester.py --config <candidate> --export-check`
→ **exit 3** (`RUN_EXIT_EXPORT_BLOCKED`), log
`candidate\export_check_post_retirement.log`, report
`candidate\export_gate_report_post_retirement.json` (copied from
`harvested_datasets/export_gate_report.json`).

```
Export gate: 95 contributor(s), 5 blocked, 31647 row(s) considered
Export gate: 9 retired source(s) recorded in the ledger (report retired_sources section)
```

- **0 view failures.**
- **9 retired sources** surfaced in the report's `retired_sources` section with
  dataset/category/revision/counts/identity/note/timestamp.
- The 5 remaining blocked contributors are the discovery-window misses, all
  `BLOCKED/STATE_MISSING` at their current view revisions:
  - python `CodeT5SmallCAPS/CAPS_Python` (500), `code-rag-bench/github-repos-python` (500),
    `dlface/python_code_starcoder_completion` (500), `vlinhd11/python-github-code` (500);
  - biology `maximkayo/biology_default_guacomole` (310).

The gate correctly remains exit 3: the 9-source exclusion is executed, but the
5-source ruling and the 70 question-header overlap ruling are still open.

## 6. Reconciliation

- The removed-row total reconciles exactly to the ruling: **532 = 500 (physics) + 12
  (chemistry) + 12 (biology) + 8 (electrical)**.
- Every removed row belonged to each source's recorded state revision (no mixed-revision
  surprise); the ledger's revision-at-retirement matches the state row queried
  pre-execution.
- No other file under the candidate output tree changed (manifest diff).
- Evidence manifest SHA-256:
  `3de72472d9b5e85ec20278cf32f81fcd82034bfea42d689bcef298a0bc10df98`.

## 7. Next steps

1. **5 discovery-window misses** — owner ruling: accept as unresolved for this release,
   or widen the review window (`top_k` scope change). Until then the gate is exit 3 with
   5 blocked.
2. **70 train/eval question-header overlaps** — owner ruling: accept as-is, or
   filter/deduplicate before release.
3. **Promotion** — only after both rulings; the candidate is otherwise frozen at
   31,647 rows, 95 contributors, 0 view failures, 9 recorded exclusions.
4. **Future harvest hardening (auditor suggestion)** — `_compact_category` does not read
   the ledger; a later harvest could re-materialize retired rows from preserved staging.
   The current ruling order (retire → check → promote on a frozen candidate) is safe, but
   a future task should harden compaction if the release line harvests again.

```text
=== EXECUTION RETURN ===
TASK: SRC-RETIRE-1 (candidate execution)
CODE_COMMIT: 30a0311
CANDIDATE: ...\PRODUCTION_REQUALIFICATION_2026-12-03\candidate
PRE_ROWS: 32179 (14 blocked, 0 view failures, DB v8)
RETIREMENTS: 9/9 exit 0; 532 rows removed (physics 500, chemistry 12, biology 12, electrical 8)
POST_ROWS: 31647 (95 contributors, 5 blocked, 0 view failures, DB v9, 9 ledger rows)
GATE_EXIT: 3 (RUN_EXIT_EXPORT_BLOCKED) — 5 discovery-window misses remain
TREE_DIFF: 8 view files changed, 0 added, 0 removed, 0 .tmp; staging/quarantine/revised/state untouched
BACKUP: evidence\pre_retirement_views_20261205T0206Z (views + DB + pre/post manifests)
EVIDENCE: candidate\retire_01..09_*.log, export_check_post_retirement.log,
          export_gate_report_post_retirement.json, retirement_evidence_manifest.json
VERDICT: EXECUTED
=== END EXECUTION RETURN ===
```