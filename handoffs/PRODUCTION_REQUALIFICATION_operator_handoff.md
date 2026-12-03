# Production Corpus Requalification Handoff

| Handoff field | Value |
| --- | --- |
| Issued | December 3, 2026 |
| Recipient | Operator with repository and live endpoint access, with policy reviewers for source split and license decisions |
| Tested baseline | `764c0a0` on `main`, harvester `0.9.0-live9`, state schema 8 |
| Entry condition | Iteration 5 provenance remediation approved and CI-1 closed |
| Starting inventory | 30,237 legacy records across five production categories and 98 blocked contributor entries |
| Expected return | Candidate inventory, export report, review evidence, and promotion-readiness verdict |

Rebuild the intended release set with pinned source and policy evidence, starting from an isolated snapshot of production. Return the candidate for a promotion decision. [Engineering closeout](../qa_qc/reports/P0P1-2026-12-02_phase_closeout.md) · [Closing audit](../qa_qc/reports/P0P1-2026-12-02_iter5_audit.md) · [Passing CI](https://github.com/KupipiKuki/Dataset-Harvester/actions/runs/47083221440)

## Prepare an isolated candidate

1. Stop concurrent writes during the snapshot. Capture the output tree including staging, quarantine and views, the matching SQLite state, and the effective production profile. Use a consistent SQLite backup and record the baseline snapshot path and checksums. Keep the snapshot available for rollback.
2. Make a writable candidate copy in an operator-controlled directory outside the checkout or under an ignored run directory. Give it its own output root, state DB and config. Set absolute `harvester.output_dir` and `harvester.state_db` in the copied production profile. Check both resolved paths before running the CLI. The production roster covers Python, physics, chemistry, biology and electrical. Java and power systems are excluded in that profile. [Production profile](../configs/production_categories.yaml)
3. Run `--export-check` against the candidate copy and preserve the baseline report before subsequent checks replace it. Inventory each contributor by category, dataset and recorded revision. The baseline production check returned exit `3` with 98 `LEGACY_PROVENANCE` entries and zero view failures. Explain any starting differences from that baseline.

## Pilot and requalify

1. Use the live runbook for endpoint preflight and an isolated smoke run. Check the configured model appears and the requested chat probe actually completed. Run Python as the first candidate category and inspect source coverage, pinned staging evidence, withheld rows and gate results before expanding to the four QA categories. [Live runbook](../live/README.md)
2. Revisit settled contributors explicitly. `--recover` clears the scoped state row while preserving staging. The following harvest still selects candidates through ranked discovery. Record missed sources as unresolved, even after recovery. A category-level exit `0` alone leaves those sources unresolved. Escalate a missing-source or exclusion decision if the current CLI cannot produce the intended candidate. [Recovery help and discovery flow](../gemma_dataset_harvester.py)
3. Require the actual acquired revision and source split for each requalified contributor. Check the sidecar and resulting export verdict alongside the manifest. Record source changes, failed or zero-yield retries, and old rows still visible after requalification. Preserve each category's manifest and logs before a subsequent run updates the shared files.

Example commands use a copy of the production profile with candidate paths. Set `$candidateConfig` to that file and `$targetDataset` to a reviewed contributor from the candidate inventory. The example scopes recovery to Python.

```powershell
python gemma_dataset_harvester.py --config $candidateConfig --export-check
python gemma_dataset_harvester.py --config $candidateConfig --category python --recover $targetDataset
python gemma_dataset_harvester.py --config $candidateConfig --category python
python gemma_dataset_harvester.py --config $candidateConfig --category python --export-check
```

## Resolve policy findings

- Record license decisions for the specific dataset, category and revision. Use `--decide-license`, `--category`, `--decision-sha`, `--decision`, `--decided-by` and `--decision-note`. Save the evidence location and reviewer rationale for missing, custom or ambiguous metadata. Recheck decisions when the revision changes.
- Record reviewed unknown source roles with `--decide-split-role`, `--decision-split`, `--decision`, `--decided-by` and `--decision-note`. This ledger applies by dataset and split. Record the actual configuration and revision reviewed in the evidence. Known held-out splits remain blocked independently of license review.
- Preserve materialized blockers in the evidence. The gate reports unresolved contributors in the checked views. Any scope change or exclusion belongs in the candidate inventory and promotion decision.

## Acceptance and return

Run `--export-check` across the full candidate production profile. Exit `0` with zero blocked contributors and zero view failures is the export-gate criterion. Reconcile the accepted record counts and hashes against the intended release inventory, including explanations for missing contributors, duplicate-only sources, yield changes and withholding. An empty candidate leaves the intended release set unresolved.

The promotion review also needs the existing record-quality and publication checks. Report exact train/eval target overlap and QA question overlap. Include the effective verification mode for each category, the frozen candidate manifest with counts and hashes, and the snapshot or generation that supports rollback. Carry any unmet quality or publication criteria into the promotion decision. [Release gates](../docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md#delivery-order-and-release-gates)

Write the operator report to `qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md`. Reference the candidate export report, category manifests and logs, snapshot identity, contributor reconciliation, and license and split-role evidence. Keep runtime corpora, databases and credentials in the operating workspace.

```text
TASK: PRODUCTION_REQUALIFICATION
BASE_COMMIT:
SNAPSHOT_ID:
CANDIDATE_PROFILE:
CATEGORIES_AND_CONTRIBUTOR_COVERAGE:
EXPORT_CHECK_EXIT:
ROWS_CONSIDERED:
CONTRIBUTORS_BLOCKED:
VIEW_FAILURES:
POLICY_AND_QUALITY_DECISIONS:
ROLLBACK_REFERENCE:
EVIDENCE_PATHS:
VERDICT: READY_FOR_PROMOTION_REVIEW | BLOCKED
```
