# Production Requalification Promotion Review

**Verdict — requalification complete, promotion on hold.** The candidate reproduces the passing export gate at **29,337 rows and 90 contributors**. Its current SQLite database does not match the SHA-256 recorded for the frozen candidate. Resolve that mismatch before promoting the candidate.

| Review field | Value |
| --- | --- |
| Date | December 5, 2026 |
| Repository reviewed | `c8c8a75` on `main` |
| Candidate code baseline | `7820d11`, harvester `0.9.0-live12`, SQLite schema 10 |
| Candidate | `DatasetHarvester_Ops/PRODUCTION_REQUALIFICATION_2026-12-03/candidate` |
| Inputs | [Operator handoff](../../handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md) · [Handoff verification](PRODUCTION_REQUALIFICATION_handoff_verification.md) · [Final return](PRODUCTION_REQUALIFICATION_final_return.md) · [Owner ruling](PROMOTION_RULING_2026-12-05.md) |

## Independent evidence

| Check | Result |
| --- | --- |
| Candidate and repository fingerprint copies | Identical JSON |
| Explicit artifact fingerprints | 18 of 19 SHA-256 checks matched. This includes all ten export views, all five deferred archives, the export report, the duplicate report and the last category manifest. The candidate SQLite database is the exception. |
| Output tree count | 300 files |
| Export gate replay | Passed with 29,337 rows, 90 contributors, zero blocked and zero view failures. The result matches the recorded post-deferral report after omitting its generation timestamp. |
| Export inventory | 26,514 train rows and 2,823 eval rows. All ten per-view row counts match the fingerprint. |
| Policy ledgers | 58 attributed license allows match the final category, dataset and revision entries. They cover 53 missing and five custom metadata cases. The separate split-role ledger has one attributed `filedata` allow. |
| Source disposition | Nine retirements covering 532 rows and five deferrals covering 2,310 rows. Those contributor scopes are absent from the checked views. The five archived files contain 2,310 rows. |
| Rollback | All 164 baseline snapshot file checksums matched. Pre-retirement and pre-deferral backups contain 32,179 and 31,647 view rows respectively, and both copied databases passed SQLite `quick_check`. |
| Focused retirement, deferral and duplicate-report tests | 71 passed. The first run hit a test-fixture formatting error on the sandbox path's braces. The rerun used a brace-free temporary path. |

The review read the operational evidence and candidate files in place, opened the candidate database read-only, and replayed the export gate against an in-memory SQLite backup. The output tree file count and the listed artifact digests were checked individually. [Recorded fingerprint](PROMOTION_RULING_2026-12-05_fingerprint.json)

## Blocking finding Candidate state fingerprint mismatch

| Evidence | SHA-256 |
| --- | --- |
| Frozen `harvester_state.db` in both fingerprint copies | `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93` |
| Current candidate `harvester_state.db` | `7ca005c93dc7d0bfc4984343c0eac337ce1a446ddea86ad62a25fe65014bb0a0` |

The database is readable, passes SQLite `quick_check`, and reproduces the recorded gate and decision totals. Those checks establish the current export result. The mismatch leaves the identity of the frozen state database unresolved. None of the 15 SQLite database files inspected in the operations workspace matched the recorded hash. The evidence establishes the mismatch without establishing its cause or timing. [Fingerprint record](PROMOTION_RULING_2026-12-05_fingerprint.json)

**Required before promotion.** Reconcile the reviewed state to the fingerprint. If the original database is recovered, verify it against the recorded hash and replay the gate using the checked views. If the current database is the intended candidate, document why the hashes differ and review its reconciled state, then explicitly refreeze the approved database and views together. Record the old and new hashes and repeat the fingerprint and gate checks against the approved files before promotion.

## Evidence correction Header overlap denominator

The owner accepted **68 distinct cross-split header values**. The two pair totals measure different things. **68,114** counts all matching-header pairs across the corpus, including within a split. **11,356** counts the train/eval pairs. The largest electrical template group contributes 10,527 train/eval pairs, or **92.7% of 11,356**. Its 450-pair variant brings their combined share to **96.7% of train/eval pairs**. This corrects the denominator used in the ruling and leaves the 68-value acceptance in place. [Owner ruling](PROMOTION_RULING_2026-12-05.md#2-rulings)

The independent counts found zero exact-record duplicate pairs and zero exact target pairs across train and eval. All 37 exact target pairs occur within a split. The preserved MinHash/LSH report records 1,727 estimated near pairs, of which 317 cross train and eval. That scan skipped 20 oversized buckets, so these counts describe its measured scope.

## Review return

```text
TASK: PRODUCTION_REQUALIFICATION
REVIEWED_HEAD: c8c8a75
REQUALIFICATION: COMPLETE
EXPORT_GATE: PASS — 29337 rows, 90 contributors, 0 blocked, 0 view failures
FREEZE_CHECK: FAIL — candidate harvester_state.db SHA-256 differs from the frozen fingerprint
QUALITY_RECORD: 68 distinct cross-split headers, 11356 cross-split pairs, 68114 all pairs
REQUIRED_ACTION: Reconcile the candidate DB to the frozen evidence, then replay the gate against the verified snapshot.
VERDICT: HOLD_PROMOTION
```
