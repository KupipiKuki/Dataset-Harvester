# Production Corpus Requalification — Operator Report

**Task:** PRODUCTION_REQUALIFICATION (per [`handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md`](../../handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md), resumed via [`handoffs/PRODUCTION_REQUALIFICATION_resume_handoff.md`](../../handoffs/PRODUCTION_REQUALIFICATION_resume_handoff.md))

| Field | Value |
| --- | --- |
| Run window | December 3–4, 2026 (live phase; model endpoint up from 2026-12-03T22:12Z) |
| Operator / reviewer | Jason Cheers (operator, owner) — pre-authorized run scope; policy reviewer for license and split-role decisions |
| Baseline | `8fd02a4` on `main`, harvester `0.9.0-live9`, state schema 8 |
| Snapshot | `SNAP-20261203-PROD-BASE` (rollback reference) |
| Candidate | isolated copy outside the checkout (own output root, state DB, profile) |
| Result | **Export gate NOT passed: exit `3`, 14 of 104 contributors blocked, zero view failures.** 90 contributors allowed (84 of the 98 legacy baseline plus 6 new). Verdict: **BLOCKED** — see §5 and the return block. |

## 1. Snapshot and candidate

- **Snapshot `SNAP-20261203-PROD-BASE`**: consistent SQLite backup of the production `harvester_state.db` (source and backup both `PRAGMA integrity_check = ok`; DB sha256 `70bfab185a1d9f46d5999299dab19bf5d57b278dbbad4da5cbad70b4a6245016`), full copy of `harvested_datasets/` (164 files, SHA-256 manifest), copy of the effective production profile, and metadata (base commit `8fd02a4`, no concurrent harvester writes at capture). The snapshot is untouched and is the rollback reference.
- **Candidate copy**: own output root, own state DB (byte-identical to the snapshot at start), own config with absolute `harvester.output_dir` / `harvester.state_db`; both resolved paths verified by preflight. All runtime artifacts stayed in the ops workspace; the checkout's production tree was never written.
- **Baseline `--export-check` on the candidate**: exit `3`, 98/98 contributors `BLOCKED/LEGACY_PROVENANCE`, 30,237 rows, zero view failures — identical to the documented production baseline; no starting differences. Baseline report and 98-row contributor inventory preserved.

## 2. Requalification run record

Smoke run (isolated config, ops workspace): clean — 9 datasets checked, 5 harvested, 250 records, manifest written, no error storm. Preflight with `--chat` passed before every live stage.

Per the handoff, each category was recovered (`--recover` per baseline contributor, state rows only, staging preserved), re-harvested, license/split-role reviewed, and evidence preserved. Three harvest rounds were needed; root cause of round 1's 62 `GEMMA_ERROR` failures was the model server, not the harvester: the llama-swap preset ran llama-server at default context, so large schema-map prompts returned HTTP 500 (36×) or timed out (30×) and the server eventually crashed. After the operator restarted the model directly at **n_ctx 32768** (verified via `/props`), all retries were re-run with `--timeout 180` (one final round at `--timeout 300`), which resolved every transient failure. One consequence is recorded as a profile deviation: the served model id changed from the alias `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL` to the local GGUF path of the **same weights and quant**, and the candidate profile's `local_llm.model` was updated to match. The shipped `configs/production_categories.yaml` was not modified.

| Category | Contributors (baseline/new) | Allowed | Blocked | Train / eval rows | Verifier (config) | Freshness |
| --- | --- | --- | --- | --- | --- | --- |
| python | 39 (35 + 4 new) | 35 | 4 | 13,892 / 1,530 | `python_ast_exec` | `python_ast` |
| physics | 15 (13 + 2 new) | 14 | 1 | 4,245 / 455 | `sympy_symbolic` | `passthrough` |
| chemistry | 20 (20 + 0) | 17 | 3 | 4,347 / 453 | `sympy_symbolic` | `passthrough` |
| biology | 20 (20 + 0) | 16 | 4 | 3,455 / 302 | `factual_qa` | `passthrough` |
| electrical | 10 (10 + 0) | 8 | 2 | 3,179 / 321 | `sympy_symbolic` | `passthrough` |
| **total** | **104 (98 + 6)** | **90** | **14** | **29,118 / 3,061** | | |

Freshness note: `dataset_freshness_auditor` is not installed (stub world); QA categories ran under `passthrough` freshness with the profile verifiers as the effective content check — same posture as the documented baseline runs.

## 3. Policy decisions

All decisions recorded through the CLI, revision-scoped, reviewer **Jason Cheers (operator, owner)**, with evidence notes naming the reviewed report and rationale.

- **39 license allows**: 34 missing-license (owner policy 2026-11-29; profile `license_missing_policy: allow` with warning) and 5 custom/"other" licenses (owner allowlist entry `other`: `gonglinyuan/code_search_net_python_tokenized`, `summykai/chemistry-sft-ultra`, `Bteles63/Electrical-engineering`, `STEM-AI-mtl/Electrical-engineering`, `Ur-Origin/aliothpress-python-cms-source-code`).
- **1 split-role allow**: `voynow/python-repos-metadata-and-code`, split `filedata` — the dataset's sole content split, not a held-out name; train-role acquisition per the DEFAULT-BOTH policy (P0-2); provenance sidecar at revision `b81fe007` records split `filedata`, 500 staged rows.
- No license blocks were recorded; no held-out splits were acquired (none of the gate's split verdicts other than `SPLIT_ROLE_UNREVIEWED` occurred).

## 4. Contributor reconciliation vs the intended release inventory

All 98 baseline contributors are accounted for; none dropped out of the report.

- **84 of 98 requalified** (pinned revision, provenance sidecar, license resolved): every one re-acquired at its recorded revision unless upstream moved, in which case the new revision was pinned and reviewed; revision changes and re-staged rows are visible in the per-category evidence (`evidence/rq2_<category>/state_rows.json` and view copies).
- **14 unresolved baseline contributors**, by root cause:
  1. **Upstream layout breakage (8)** — the source no longer exposes a `train` split (`LOAD_ERROR: Bad split: train. Available splits: ['test'/'dev'/'validation'…]`), so train-role acquisition is impossible: chemistry `hails/agieval-gaokao-chemistry`, `joey234/mmlu-college_chemistry-neg`, `joey234/mmlu-high_school_chemistry-neg-prepend`; biology `hails/agieval-gaokao-biology`, `joey234/mmlu-college_biology-neg`, `joey234/mmlu-high_school_biology-neg-prepend-fix`; electrical `brucewlee1/mmlu-electrical-engineering`, `cristiano-sartori/electrical_engineering`.
  2. **Model rejection after full retry budget (1)** — physics `HydraLM/physics_dataset_standardized`: two server-failure rounds, then a clean 300 s consultation answered and the model **rejected** the dataset's current form (`REJECTED_BY_GEMMA`); its 500 legacy view rows cannot be re-sourced at the current revision.
  3. **Outside the discovery review window (5)** — python `CodeT5SmallCAPS/CAPS_Python`, `code-rag-bench/github-repos-python`, `dlface/python_code_starcoder_completion`, `vlinhd11/python-github-code`; biology `maximkayo/biology_default_guacomole`. The intended discovery semantics (owner clarification, 2026-12-04): each rank source (downloads, likes, trending) walks its listing and **skips unavailable (gated) or already-seen entries without consuming a review slot**, continuing until 20 datasets have been reviewed per source or the list runs out. The implementation matches this intent (`fetch_top_datasets`: gated/duplicate skip, `added_for_sort >= top_k` stop; the walk is bounded by the `top_k×2` fetch per source, i.e. "runs out" means the 2× fetch window). A post-run simulation (`tools/discovery_window_probe.py`) confirmed the fall-through behaved correctly: every source filled all 20 slots with available datasets and **zero gated entries sat ahead of any of the five**, so they were excluded because the lists ahead of them were fully available and reviewed (code-rag-bench at downloads rank 21 — one slot outside; vlinhd11 at 27; CodeT5SmallCAPS at likes 39 / trending 35; maximkayo at trending 36; dlface beyond the 2× window). Per the handoff these are recorded as **unresolved, not failures**; they are outside the current review window by design, not because of a `top_k` defect.
- **6 new contributors** (not in the baseline; found by discovery during requalification, all requalified and allowed): `graycatHCO3/CodeAlpaca-20K-Python`, `quangduc1112001/python-code-DPO-fine-tune`, `Ur-Origin/aliothpress-python-cms-source-code`, `bobbydeveloper2014/python-code` (python), `andersonbcdefg/physics`, `TerryJCZhang/OpenSciReasoning-Physics-20K` (physics).
- Old rows still visible after requalification: none — every requalified contributor's exported rows matched its sidecar-bound staging (`EXPORT_ROW_UNSOURCED` never fired); the one `REVISION_STALE` incident (`zero-trust-physics/zero-trust-physics-environments`, a server-timeout artifact with 118 old-revision rows) was resolved by a successful re-harvest at the new revision and re-verified by the gate.
- Yield changes: re-harvests were duplicate-dominated (the corpus already contains the rows; e.g. python round 3 skipped 11,738 duplicates), so accepted row counts grew only where new sources or upstream revisions contributed: final views hold 32,179 rows vs the 30,237-row baseline (+1,942; +6.4%).

## 5. Quality and publication checks for the promotion review

- **Exact train/eval overlap: 0** identical records in every category (full-record identity, all five categories).
- **Target overlap: 0** (identical `full_code` answers shared between train and eval).
- **QA question overlap: 70** identical `header` strings across train/eval (physics 3, chemistry 6, biology 11, electrical 8, python 42) — 2.3% of the 3,061 eval rows; these are question-text collisions across different sources/records, not record leakage. `SPLIT-1`/question-group split ownership remain in their engineering plans per the closeout.
- **Effective verification mode per category**: `python_ast_exec` for python; `sympy_symbolic` for physics/chemistry/electrical; `factual_qa` for biology; freshness `python_ast` for python, `passthrough` elsewhere (`dataset_freshness_auditor` not installed).
- **Frozen candidate manifest**: final `harvest_manifest.json` plus per-category view SHA-256 hashes in the acceptance export report (`candidate/export_gate_report_final_acceptance.json`); per-run manifest copies and view snapshots with SHA-256 in `evidence/rq1_*` and `evidence/rq2_*`.
- **Rollback**: snapshot `SNAP-20261203-PROD-BASE` (see §1) restores the pre-requalification production corpus exactly.

## 6. Escalations carried into the promotion decision

1. **Missing-source decision (5 contributors)** — under the owner-clarified discovery semantics (top-20 reviewed per rank source with fall-through past unavailable entries — verified working, see §4), these sources sit outside the review window because the lists ahead of them were fully available. The decision is whether to accept them as unresolved for this release, or to widen the review window (a `top_k` scope change remains the only CLI lever); the fall-through itself needs no change.
2. **Exclusion decision (9 contributors) — RULED December 4, 2026 (owner, promotion review): EXCLUDED.** The 8 sources whose upstream removed the train split and the 1 model-rejected source (`HydraLM/physics_dataset_standardized`, rejection rationale: flattened conversation log, prompt/response in separate rows, unmappable to a header/target QA pair) are excluded from the release inventory. Their 532 legacy rows cannot be source-validated and will not ship. Executing the exclusion requires a source-retirement lever that does not exist in the CLI today (no command removes a dataset's rows from the candidate views); the engineering handoff [`handoffs/SRC-RETIRE-1_coder_handoff.md`](../handoffs/SRC-RETIRE-1_coder_handoff.md) specifies it (`--retire-source` with a `retired_sources` ledger, gate/report surfacing, and tests). Until it lands and the retirements are executed, the export gate correctly keeps reporting these 9 as blocked.
3. The 70-question train/eval header overlap needs a ruling (acceptable as-is, or filter/deduplicate before release).

## 7. Return block

```text
TASK: PRODUCTION_REQUALIFICATION
BASE_COMMIT: 8fd02a4 (tested baseline; requalification docs finalized at 1b24aad/d828f78)
SNAPSHOT_ID: SNAP-20261203-PROD-BASE
CANDIDATE_PROFILE: O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\production_categories_candidate.yaml (copy of configs/production_categories.yaml with candidate-absolute output_dir/state_db; local_llm.model updated to the served model id after the server restart, same weights/quant)
CATEGORIES_AND_CONTRIBUTOR_COVERAGE: python 35/35 baseline (35 allowed incl. 3 new), physics 13/13 (14 allowed incl. 2 new), chemistry 20/20, biology 20/20, electrical 10/10; 98 baseline total: 84 requalified, 14 unresolved; 6 new contributors allowed
EXPORT_CHECK_EXIT: 3 (RUN_EXIT_EXPORT_BLOCKED)
ROWS_CONSIDERED: 32179 (train 29118, eval 3061)
CONTRIBUTORS_BLOCKED: 14 (8 upstream train-split removal, 1 model rejection at current revision, 5 outside the discovery review window - top-20-reviewed-per-source semantics verified working)
VIEW_FAILURES: 0
POLICY_AND_QUALITY_DECISIONS: 39 license allows (34 missing-license, 5 custom "other") + 1 split-role allow (voynow "filedata", train role); reviewer Jason Cheers; exact train/eval record overlap 0, target overlap 0, QA question overlap 70 (2.3% of eval)
ROLLBACK_REFERENCE: snapshot SNAP-20261203-PROD-BASE (consistent SQLite backup + full output tree + checksums; untouched)
EVIDENCE_PATHS: O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\{snapshot, candidate, evidence}\ — baseline/round export reports and logs in candidate\, per-category evidence in evidence\rq1_* and rq2_*, reconciliation.json, promotion_measurements.json, discovery_rank_probe.json, freshness_strategies.json
VERDICT: BLOCKED
```

**BLOCKED rationale:** the export-gate acceptance criterion (exit `0`, zero blocked contributors, zero view failures) is not met — 14 baseline contributors are unresolved under the current CLI and production profile, and each unresolved case requires an owner decision (scope change or exclusion) that belongs to the promotion review, per the handoff. Everything decidable by the operator has been executed and evidenced; the candidate corpus (90 allowed contributors, 32,179 rows, pinned revisions and provenance sidecars throughout, zero view failures, zero record-level train/eval leakage) is otherwise promotion-ready pending those decisions and the existing record-quality and publication gates.
