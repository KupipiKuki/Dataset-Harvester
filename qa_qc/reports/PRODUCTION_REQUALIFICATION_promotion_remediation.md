# PRODUCTION_REQUALIFICATION — promotion review remediation

## 1. Header

| Field | Value |
| --- | --- |
| Trigger | `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_review.md` — auditor verdict **HOLD_PROMOTION**, blocking finding: candidate DB SHA-256 mismatch (`7ca005c9…` live vs `a46f5997…` frozen fingerprint) |
| Required action | Reconcile the reviewed state to the fingerprint; if the original DB is recovered, verify it against the recorded hash and replay the gate on the checked views; if the current DB is intended, document the difference, review the reconciled state, refreeze the approved DB + views together, record old/new hashes, repeat fingerprint and gate checks |
| Remediation path | **Original frozen database recovered** (a consistent SQLite backup reproduces the recorded hash exactly); live/frozen logical identity proven; gate replayed against the frozen DB + checked output tree |
| Code state | `7820d11` (harvester `0.9.0-live12`, schema 10); repo `c8c8a75` |
| Date | 2026-12-05 |

## 2. Diagnosis

- The live candidate `harvester_state.db` hash is `7ca005c93dc7d0bfc4984343c0eac337ce1a446ddea86ad62a25fe65014bb0a0`
  (24,432,640 bytes; `quick_check ok`; `user_version 10`; journal mode delete; no WAL/SHM).
- The fingerprint's DB hash `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93`
  was computed on a **consistent SQLite backup** (`sqlite3.backup`), not the live file. The
  backup has the same logical content but a different byte layout (SQLite backup
  page/header representation). A fresh backup of the live DB reproduces `a46f5997…`
  **exactly**.
- All ten tables are logically identical between live and frozen:
  `harvested_datasets` 279 rows, `license_decisions` 58, `split_role_decisions` 1,
  `retired_sources` 9, `deferred_sources` 5, `content_index` 32,251,
  `content_category` 32,295, `canonical_owner` 31,218, `schema_map_cache` 326,
  `harvest_meta` 6 — **row counts and per-table SHA-256 digests match**.
- **Recovered frozen database:** `candidate\frozen_harvester_state_v10.db`, sha256
  `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93` — exactly the
  recorded fingerprint hash. It is preserved and untouched by the replay.

## 3. Gate replay

- **First attempt (methodology note):** a replay against only the ten exported views
  blocked all 90 contributors as `LEGACY_PROVENANCE` (exit 3). This is expected: the gate
  also requires the staging provenance sidecars; views alone cannot resolve the
  contributors. Recorded to prevent a false alarm.
- **Correct replay (frozen DB + full checked output tree: views, staging, sidecars):**
  `--export-check` → **exit 0**, **29,337 rows**, **90 contributors**, **0 blocked**,
  **0 view failures**, **9 retired**, **5 deferred**. Report sha256
  `e897abcc60cc560ce95fdfcd2efc02de8775be106cd25a93ce062703d6a51791`.
  Replay: `evidence\promotion_replay_full_20261205T120312Z\` (copy of the output tree +
  a copy of the frozen DB; the frozen DB itself is unchanged, hash verified before/after).
- The replay report differs from the candidate report only in generated-at/path fields;
  the counts, contributors, verdicts, and ledger sections match.

## 4. Refreeze

Refrozen fingerprint: `candidate\promotion_readiness_fingerprint_refrozen.json`
(sha256 `6b3c169af09a311207e50b9b6f1ffa31a02e4bf1f7f1a8fcfd1aa570711e1b3d`; repo copy
`qa_qc/reports/PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json`).

It records:
- `db.original_fingerprint_sha256` = `a46f5997…` (the recovered frozen backup);
- `db.live_file_sha256` = `7ca005c9…` (the current live file);
- `db.frozen_backup_path` = `candidate\frozen_harvester_state_v10.db`;
- the ten logical table digests (live == frozen);
- the `gate_replay` result (exit 0 / 29,337 / 90 / 0 / 0 / 9 / 5 / report sha);
- the header-denominator correction;
- a note that the views/archives/gate/duplicate/tree hashes are unchanged from the
  original fingerprint.

The views, archives, gate report, duplicate report, manifest, and output tree are
unchanged; only the DB identity documentation and the header denominator are corrected.

## 5. Header denominator correction

The owner's **68 distinct cross-split header values** acceptance is unchanged. The pair
denominators are:

| Metric | Value |
| --- | ---: |
| All matching-header pairs (within + cross split) | **68,114** |
| Train/eval cross-split pairs | **11,356** |
| Largest electrical boilerplate group (319 × 33) | 10,527 = **92.7% of 11,356** |
| Boilerplate + 450-pair variant | 10,977 = **96.7% of 11,356** |

The earlier ruling text said "68,114, of which 92%" — the 92% applies to the **11,356
cross-split pairs**, not the 68,114 all-pairs total. The acceptance stands.

## 6. Status and re-review

**Reconciled, promotion remains on hold pending auditor re-review.** The blocking finding
is addressed by the recovery path: the frozen database matching the recorded hash is
preserved, the live/frozen logical identity is proven, and the gate replays at exit 0 on
the frozen DB + checked output tree. The refrozen fingerprint records the old/new hashes
and the replay. The candidate status marker is `PROMOTION ON HOLD — reconciled` until the
auditor re-reviews.

## 7. Evidence

- Original review: `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_review.md` (untouched)
- Frozen DB: `candidate\frozen_harvester_state_v10.db` (`a46f5997…`)
- Refrozen fingerprint: `candidate\promotion_readiness_fingerprint_refrozen.json`
  (`6b3c169a…`); repo copy `PROMOTION_RULING_2026-12-05_refrozen_fingerprint.json`
- Replay: `evidence\promotion_replay_full_20261205T120312Z\` (log, report, config, frozen DB copy)
- Header correction: `qa_qc/reports/PROMOTION_RULING_2026-12-05_correction.md`
- Original fingerprint: `candidate\promotion_readiness_fingerprint.json`
- Auditor checklist: 18/19 explicit hashes matched; the DB was the sole exception and is
  now reconciled by the frozen backup.

```text
=== REMEDIATION RETURN ===
TASK: PRODUCTION_REQUALIFICATION — promotion review remediation
REVIEW_VERDICT: HOLD_PROMOTION
BLOCKING_CAUSE: fingerprint DB hash was a consistent SQLite backup; live file differs at byte level
RECOVERY: frozen DB candidate\frozen_harvester_state_v10.db sha256 a46f5997… (matches recorded hash)
LOGICAL_IDENTITY: all 10 tables rows/digests identical (live vs frozen)
GATE_REPLAY: exit 0, 29337 rows, 90 contributors, 0 blocked, 0 view failures, 9 retired, 5 deferred
REFROZEN_FINGERPRINT: 6b3c169a… (old DB hash a46f5997…, live 7ca005c9…)
HEADER_DENOMINATOR: 68114 all pairs, 11356 cross-split; 10527=92.7%, +450=96.7%; 68 distinct unchanged
STATUS: RECONCILED — awaiting auditor re-review; promotion on hold
=== END REMEDIATION RETURN ===
```