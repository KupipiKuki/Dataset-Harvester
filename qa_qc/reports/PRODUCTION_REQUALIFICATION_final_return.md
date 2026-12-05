# PRODUCTION_REQUALIFICATION — final return (post-rulings)

> **This final return supersedes the historical return block in
> `PRODUCTION_REQUALIFICATION_operator_report.md`**, which recorded the 2026-12-04
> snapshot (exit 3, 32,179 rows, 14 blocked) and correctly escalated the missing-source
> and exclusion decisions in §6. The exclusion/deferral rulings and their engineering
> were completed afterwards; this block records the final candidate.
>
> Documentation reconciliation: the operator report's policy line says **39 license
> allows** (34 missing + 5 custom). That was an earlier tally. The final ledger holds
> **58** revision-scoped decisions (53 missing-license + 5 custom), all dated
> 2026-12-04, all by Jason Cheers, all matching final contributors; the final gate's
> `DECISION_ALLOW` count is 58. The 19 additional missing-license allows were recorded in
> the final requalification round after the report's count. The ledger and final gate are
> authoritative; the historical report is not rewritten.

```text
TASK: PRODUCTION_REQUALIFICATION
BASE_COMMIT: 8fd02a4 (tested baseline; docs finalized at 1b24aad/d828f78; final code 7820d11)
SNAPSHOT_ID: SNAP-20261203-PROD-BASE
CANDIDATE_PROFILE: O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\production_categories_candidate.yaml
CATEGORIES_AND_CONTRIBUTOR_COVERAGE: python 35 allowed (31 baseline + 4 new) + 4 deferred; physics 14 allowed (12 baseline + 2 new) + 1 retired; chemistry 17 allowed + 3 retired; biology 16 allowed + 4 unresolved (3 retired + 1 deferred); electrical 8 allowed + 2 retired; total 90 allowed (84 baseline + 6 new) + 14 unresolved (9 retired + 5 deferred)
EXPORT_CHECK_EXIT: 0
ROWS_CONSIDERED: 29337 (train 26514, eval 2823)
CONTRIBUTORS_BLOCKED: 0
VIEW_FAILURES: 0
POLICY_AND_QUALITY_DECISIONS: 58 license allows (53 missing-license, 5 custom "other") + 1 split-role allow (voynow "filedata"); reviewer Jason Cheers (operator, owner); exact-record overlap 0; target overlap 0 (37 generic one-character cross-category pairs are not leakage); header overlap 68 distinct train/eval values (68,114 pairs; electrical boilerplate recorded as template-repeat/data-quality); 9 retired (532 rows) + 5 deferred (2,310 rows; 2,263 unique)
ROLLBACK_REFERENCE: snapshot SNAP-20261203-PROD-BASE (pre-requalification) + evidence\pre_deferral_views_20261205T0636Z (31,647-row candidate) + evidence\pre_retirement_views_20261205T0206Z (32,179-row candidate)
EVIDENCE_PATHS: candidate\export_gate_report_post_deferral.json; candidate\duplicate_report_post_deferral.json; candidate\reconciliation.json; candidate\promotion_measurements.json; candidate\discovery_rank_probe.json; candidate\promotion_readiness_fingerprint.json; evidence\rq1_*; evidence\rq2_*; evidence\pre_deferral_views_20261205T0636Z; evidence\pre_retirement_views_20261205T0206Z; qa_qc\reports\PRODUCTION_REQUALIFICATION_operator_report.md; qa_qc\reports\SRC-RETIRE-1_execution.md; qa_qc\reports\DUP-CHECK-1_candidate_profile.md; qa_qc\reports\DEFER-UNVERIFIED-1_execution.md; qa_qc\reports\PROMOTION_RULING_2026-12-05.md
VERDICT: READY_FOR_PROMOTION_REVIEW
```

## Final candidate

- **29,337 rows** (train 26,514 / eval 2,823), **90 contributors**, **0 blocked**,
  **0 view failures**, export gate **exit 0**.
- Exclusions: **9 retired** (532 rows) + **5 deferred** (2,310 rows; 2,263 unique).
- Frozen fingerprint: gate `6f8b0212…`, duplicate report `023e5e01…`, DB `a46f5997…`,
  manifest `e9f62b28…`, output tree `0b62d951…` (full data in
  `PROMOTION_RULING_2026-12-05_fingerprint.json` and
  `candidate\promotion_readiness_fingerprint.json`).

## Why the original report said BLOCKED

The 2026-12-04 report was correct at its snapshot: 32,179 rows, 14 blocked, exit 3, with
the 9 unvalidatable sources and the 5 discovery-window misses escalated. The owner then
ruled the 9 excluded (SRC-RETIRE-1, 532 rows) and the 5 deferred for later
cross-source verification (DEFER-UNVERIFIED-1, 2,310 rows). The final gate therefore
passes at 29,337 rows. This is the handoff's documented escalation path, not a deviation.