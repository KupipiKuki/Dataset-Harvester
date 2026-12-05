# Correction to PROMOTION_RULING_2026-12-05

> The owner decision itself is unchanged: the **68 distinct cross-split header values are
> accepted**, and the 9 retired + 5 deferred dispositions stand. This artifact corrects two
> factual statements in the ruling, per the auditor's promotion review. The original ruling
> is not rewritten.

## 1. Database freeze correction

The original ruling's frozen fingerprint recorded DB sha256
`a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93`. That hash was
computed on a **consistent SQLite backup** (`sqlite3.backup`), not the live candidate file.

| Artifact | SHA-256 |
| --- | --- |
| Frozen DB (recovered/preserved at `candidate\frozen_harvester_state_v10.db`) | `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93` |
| Live candidate file `candidate\harvester_state.db` | `7ca005c93dc7d0bfc4984343c0eac337ce1a446ddea86ad62a25fe65014bb0a0` |

The live and frozen databases are **logically identical**: all ten tables have identical
row counts and per-table SHA-256 digests (279 harvested rows, 58 license decisions, 1
split-role, 9 retired, 5 deferred, plus the index/cache tables). The frozen DB matches the
recorded hash exactly; it is preserved and untouched. The gate replays against the frozen
DB + the full checked output tree at **exit 0, 29,337 rows, 90 contributors, 0 blocked, 0
view failures, 9 retired, 5 deferred** (report sha `e897abcc…`). A views-only replay
correctly blocked all 90 as `LEGACY_PROVENANCE` because the staging sidecars are required.

Refrozen fingerprint: `candidate\promotion_readiness_fingerprint_refrozen.json` (sha
`6b3c169a…`), repo copy `PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json`.

**Promotion status: ON HOLD pending independent re-review of the reconciled freeze.** The
candidate must not be promoted or modified until that review returns.

## 2. Header denominator correction

The ruling said "the pair-level total is 68,114, of which 92% is one repeated Russian
electrical instruction". The correct denominators are:

| Metric | Value |
| --- | ---: |
| All matching-header pairs (within + cross split) | **68,114** |
| Train/eval cross-split pairs | **11,356** |
| Electrical boilerplate (319 × 33) | 10,527 = **92.7% of 11,356** |
| Boilerplate + 450-pair variant | 10,977 = **96.7% of 11,356** |

The **68 distinct acceptance stands**. The 92% / 96.7% shares apply to the 11,356
cross-split pairs, not to the 68,114 all-pairs total. This matches the auditor's review.

## 3. Evidence

- Auditor review: `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_review.md` (untouched)
- Remediation: `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_remediation.md`
- Frozen DB: `candidate\frozen_harvester_state_v10.db` (`a46f5997…`)
- Refrozen fingerprint: `candidate\promotion_readiness_fingerprint_refrozen.json`
  (`6b3c169a…`); repo copy `PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json`
- Replay: `evidence\promotion_replay_full_20261205T120312Z\` (exit 0; report sha `e897abcc…`)