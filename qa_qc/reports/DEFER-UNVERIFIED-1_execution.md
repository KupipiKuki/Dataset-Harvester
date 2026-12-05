# DEFER-UNVERIFIED-1 — candidate deferral execution

## 1. Header

| Field | Value |
| --- | --- |
| Task | DEFER-UNVERIFIED-1 execution — defer the 5 blocked sources into the preserved verification register |
| Code state | `7820d11` (lever audited: QAQC iter2 PASS, auditor APPROVE, 0 required changes); tree clean at `6986dd4` |
| Candidate | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\` |
| Candidate config | `production_categories_candidate.yaml` |
| Pre-deferral backup | `evidence\pre_deferral_views_20261205T0636Z\` (views + v9 SQLite backup + pre/post manifests of all 290 output files) |
| Executed by | Architect session, on the owner's instruction; ledger identity **Jason Cheers (operator, owner)** |
| Date / UTC | 2026-12-05T06:36Z backup; deferrals immediately after |

## 2. Pre-deferral state (observed)

- 31,647 rows / 95 sources / 5 categories; export gate **exit 3**, 5 blocked
  (`BLOCKED/STATE_MISSING`), 0 view failures; 9 retired exclusions recorded.
- State DB `user_version = 9`; `deferred_sources` table absent (created/migrated by the
  first lever invocation, as designed).
- The five targets each carry one view revision:
  - `CodeT5SmallCAPS/CAPS_Python` — `70d4d738…`, 462 train / 38 eval (500)
  - `code-rag-bench/github-repos-python` — `307ea799…`, 452 / 48 (500)
  - `dlface/python_code_starcoder_completion` — `2c45829c…`, 455 / 45 (500)
  - `vlinhd11/python-github-code` — `84c218c9…`, 450 / 50 (500)
  - `maximkayo/biology_default_guacomole` — `50257098…`, 310 / 0 (310)

## 3. Deferrals executed

Five `--defer-source` invocations, each with `--category`, the owner identity, a
ruling/rationale note, and `--duplicate-report candidate\duplicate_report_candidate.json`.
All exited **0**. Logs: `candidate\defer_01_python.log` … `defer_05_biology.log`.

Each wrote:
- `harvested_datasets/<category>/deferred/<slug>@<sha>__<stamp>.jsonl` — the removed raw
  segments (train then eval; 2,310 lines total across the five);
- the sibling `.provenance.json` (line map, sha/bytes, duplicate profile, identity, note,
  UTC, `status: pending-verification`, `verification_attempts: []`, `deferral_history: []`);
- a `deferred_sources` ledger row.

| # | Category | Dataset | Deferred train / eval | Unique rows (DUP-CHECK-1) |
| --- | --- | --- | --- | ---: |
| 1 | python | `CodeT5SmallCAPS/CAPS_Python` | 462 / 38 | 499 / 500 |
| 2 | python | `code-rag-bench/github-repos-python` | 452 / 48 | 484 / 500 |
| 3 | python | `dlface/python_code_starcoder_completion` | 455 / 45 | 494 / 500 |
| 4 | python | `vlinhd11/python-github-code` | 450 / 50 | 476 / 500 |
| 5 | biology | `maximkayo/biology_default_guacomole` | 310 / 0 | 310 / 310 |
| | | **total** | **2,129 / 181 = 2,310** | **2,263 / 2,310** |

## 4. Post-deferral state (observed)

- State DB `user_version = 10`; **5 `deferred_sources` rows**, each with a non-null
  duplicate profile and `status = pending-verification`; **9 `retired_sources` rows**
  unchanged.
- Views: **29,337 rows** — exactly 31,647 − 2,310.

| Category | Before | After | Delta |
| --- | --- | --- | --- |
| python | 15,422 | 13,422 | −2,000 |
| physics | 4,200 | 4,200 | 0 |
| chemistry | 4,788 | 4,788 | 0 |
| biology | 3,745 | 3,435 | −310 |
| electrical | 3,492 | 3,492 | 0 |
| **total** | **31,647** | **29,337** | **−2,310** |

- Output-tree diff (`pre_manifest` vs `post_manifest`, 290 files): **3 changed** —
  `python/train.jsonl`, `python/eval.jsonl`, `biology/train.jsonl`; **10 added** — the five
  archives + five provenance sidecars; **0 removed**; **no `.tmp`**. Staging, sidecars,
  `quarantine.jsonl`, `revised.jsonl` and the state rows are byte-identical (the DB row
  changes are the ledger/table migration, not content rows).
- Archive integrity: each archive's sha256/bytes match its ledger row and provenance;
  each archive has the expected line count (500/500/500/500/310); status
  `pending-verification`.

## 5. Export gate (observed)

Command: `python gemma_dataset_harvester.py --config <candidate> --export-check`
→ **exit 0** (`0`), log `candidate\export_check_post_deferral.log`, report
`candidate\export_gate_report_post_deferral.json` (copied from
`harvested_datasets/export_gate_report.json`).

```
Export gate: 90 contributor(s), 0 blocked, 29337 row(s) considered
Export gate: 9 retired source(s) recorded in the ledger (report retired_sources section)
Export gate: 5 deferred source(s) pending verification (report deferred_sources section)
```

- **0 blocked, 0 view failures.**
- 90 contributors (95 − 5 deferred), 9 retired exclusions, 5 deferred pending entries.
- The report's `deferred_sources` section carries dataset/category/revision/counts/archive
  path+sha/duplicate profile/identity/note/status for each of the five.

## 6. Post-deferral duplicate profile (releasable 29,337 rows)

Command: `--duplicate-report` on the post-deferral candidate → exit 0, 123.8 s, report
`candidate\duplicate_report_post_deferral.json`.

| Class | Pairs | Rows involved |
| --- | ---: | ---: |
| exact_record | **0** | 0 |
| target (`full_code`) | **37** | 50 — the same generic one-character answers (`0`,`1`,`2`,`3`,`4`,`8`,`A`,`C`) across unrelated categories |
| header | **68,114** | 1,164 — pair-level exposure; **68 distinct** train/eval header values |
| near ≥ 0.9 | **1,727** | 750 — lower bound; 20 buckets over cap, not truncated |

- The five deferred sources are **absent** from the 90-source report (not contributors).
- The 68 distinct header overlaps are python 40, physics 3, chemistry 6, biology 11,
  electrical 8. The electrical boilerplate remains the pair-count driver: one Russian
  instruction 319 train × 33 eval = **10,527 pairs**, plus a 450-pair variant.
- The 70 ruling is therefore now **68 distinct headers** (one lost to retirement, one to
  deferral); the recommendation remains: accept 68 as-is and record the electrical
  boilerplate as a template-repeat/data-quality note, not a leak.

## 7. Evidence

| Artifact | Path | sha256 |
| --- | --- | --- |
| Evidence manifest | `evidence\pre_deferral_views_20261205T0636Z\deferral_evidence_manifest.json` | `7ba07ede14725ec21346775a1f594b3cbd38432169cb521c59f799160346290b` |
| Pre/post manifests + diff | same backup dir | in the manifest |
| Deferral logs | `candidate\defer_01..05_*.log` | in the manifest |
| Post-deferral gate | `candidate\export_check_post_deferral.log`, `export_gate_report_post_deferral.json` | in the manifest |
| Post-deferral audit | `candidate\duplicate_report_post_deferral.json` / `.log` | in the manifest |
| Pre-deferral gate | `candidate\export_gate_report_post_retirement.json` (31,647 rows) | in the manifest |
| Pre-deferral backup | `evidence\pre_deferral_views_20261205T0636Z\` (views + v9 DB) | — |

Rollback: the pre-deferral backup restores the 31,647-row candidate exactly;
`SNAP-20261203-PROD-BASE` remains the outer pre-requalification rollback.

## 8. Next

1. **70 ruling** — now 68 distinct header values; owner decision: accept as-is (recommended,
   with the electrical boilerplate note) or commission a filter/normalization task.
2. **Promotion** — the candidate is otherwise releasable: 29,337 rows, 90 contributors,
   0 blocked, 0 view failures, 9 retired + 5 deferred exclusions recorded with evidence.
3. **Deferred verification** — the five archives + provenance + ledger are the pending
   register; a future pass can attempt cross-source verification and update the status
   (the archive is recoverable by design).

```text
=== DEFERRAL EXECUTION RETURN ===
TASK: DEFER-UNVERIFIED-1 (candidate execution)
CODE_COMMIT: 7820d11
CANDIDATE: ...\PRODUCTION_REQUALIFICATION_2026-12-03\candidate
PRE_ROWS: 31647 (5 blocked, 0 view failures, DB v9, 9 retired)
DEFERRALS: 5/5 exit 0; 2310 rows moved (python 2000, biology 310); 5 archives + 5 provenance
POST_ROWS: 29337 (90 contributors, 0 blocked, 0 view failures, DB v10, 5 deferred + 9 retired)
GATE_EXIT: 0
TREE_DIFF: 3 view files changed, 10 added (archives/provenance), 0 removed, 0 .tmp;
            staging/quarantine/revised/state content untouched
POST_AUDIT: exact 0; target 37 (generic 1-char); header 68114 pairs / 68 distinct;
            near 1727 (lower bound); deferred sources absent
BACKUP: evidence\pre_deferral_views_20261205T0636Z
EVIDENCE: candidate\defer_01..05_*.log, export_check_post_deferral.log,
          export_gate_report_post_deferral.json, duplicate_report_post_deferral.json,
          deferral_evidence_manifest.json (sha256 7ba07ede...)
VERDICT: EXECUTED — gate PASS, 68-header ruling remains
=== END EXECUTION RETURN ===
```