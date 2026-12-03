# P0/P1 Export Gate Phase Closeout

**Engineering phase complete.** The export-gate remediations passed audit, and the follow-up CI run passed. The production corpus remains pending requalification and promotion review.

| Closeout field | Evidence |
| --- | --- |
| Closed | December 3, 2026 |
| Code baseline | `0411637` for the final provenance fixes and `764c0a0` for the CI test portability follow-up |
| Closeout commit | `8fd02a4` |
| QA/QC and auditor | Iteration 5 QA/QC PASS and auditor APPROVE for F2a and F2b |
| Latest verified CI | Run `47083221440` passed lint, speed, and both test legs on Python 3.11, 3.13 and 3.14 |
| Closeout battery | 754 passed, one skipped, one timing test deselected. Pyflakes passed and the historical probe sentinel reproduced 0 of 13 defects. |
| Production baseline | 30,237 rows, 98 of 98 contributors blocked as `LEGACY_PROVENANCE`, zero view failures under the production profile |
| Next phase | Production corpus requalification on an isolated snapshot |

The engineering evidence is recorded in the [iteration 5 QA/QC report](P0P1-2026-12-02_iter5_qa.md), the [updated iteration 5 audit](P0P1-2026-12-02_iter5_audit.md), and the [passing CI run](https://github.com/KupipiKuki/Dataset-Harvester/actions/runs/47083221440).

## Accepted changes

- The harvester pins upstream revisions and records acquisition evidence. The export gate checks the complete exported record against the qualified staging contribution, checks view integrity, and resolves source split roles and revision-scoped license decisions.
- Revision verifies the quarantine queue before refreshing its evidence. An interrupted write and repeated revision passes leave an unmatched queue ineligible for export.
- The parser-limit test now preserves coverage for both the deeply nested input that blocks export and the deterministic `RecursionError` diagnostic. Both Python 3.14 CI test legs passed after the test update. [CI follow-up commit](https://github.com/KupipiKuki/Dataset-Harvester/commit/764c0a007cd3996950958c9972d789fd9958add9)

## Finalization record

Commit `8fd02a4` records the completed phase, accepted CI closure, and operator handoff. The cycle log contains the closeout battery results. The production baseline is still legacy data. Release approval depends on evidence from a requalified candidate and the publication checks in the remediation plan. [Cycle log](../cycle_log.md) · [Original remediation report](../../docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md#delivery-order-and-release-gates)

## Next phase and carryovers

The [production corpus requalification brief](../../handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md) is ready for the operator. It covers the snapshot, pilot, source coverage, review decisions and evidence needed for a promotion decision.

Generation-based publication and locking, QA identity and question-group split ownership, `NEAR-3`, `SPLIT-1`, and performance work remain in their engineering plans. Requalification supplies the next corpus and measurements for those decisions. [Remediation plan](../../docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md) · [Completion plan](../../COMPLETION_SUBPLAN.md) · [Module split plan](../../MODULE_SPLIT_PLAN.md)
