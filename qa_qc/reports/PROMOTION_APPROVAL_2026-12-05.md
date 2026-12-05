# Promotion approval — 2026-12-05

## 1. Decision

**APPROVED — promotion may proceed.** The auditor's independent re-review of the
reconciled freeze returned **APPROVE_PROMOTION** (reviewed head `9885a61`), with
**REQUIRED_CHANGES: NONE**.

| Field | Value |
| --- | --- |
| Auditor re-review | `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_rereview.md` |
| Original HOLD review | `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_review.md` |
| Remediation | `qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_remediation.md` |
| Correction | `qa_qc/reports/PROMOTION_RULING_2026-12-05_correction.md` |
| Frozen DB | `candidate\frozen_harvester_state_v10.db` — `a46f5997…` (matches the recorded fingerprint) |
| Live DB | `candidate\harvester_state.db` — `7ca005c9…` (logical identity proven) |
| Gate replay | `evidence\promotion_replay_full_20261205T120312Z\` — **exit 0, 29,337 rows, 90 contributors, 0 blocked, 0 view failures, 9 retired, 5 deferred** (report `e897abcc…`) |
| Refrozen fingerprint | `candidate\promotion_readiness_fingerprint_refrozen.json` — `6b3c169a…`; repo copy JSON-identical |
| Header ruling | 68 distinct cross-split values; 68,114 all pairs; 11,356 cross-split; electrical 10,527 = 92.7%, +450 = 96.7% |
| Candidate mutation | **NONE** (frozen DB and views unchanged; replay under `evidence/`) |
| Focused tests | 71 passed (retirement + deferral + duplicate report) |

## 2. What the re-review verified

- The frozen DB matches the recorded hash byte-for-byte; the live file differs only by
  SQLite backup layout. All ten tables are identical in row count and per-table digest
  (279 harvested, 58 license, 1 split-role, 9 retired, 5 deferred, plus index/cache
  tables). A fresh `sqlite3.backup` reproduces `a46f5997…` exactly.
- The gate replays at exit 0 against the frozen DB + full checked output tree (views,
  staging, sidecars). A views-only replay correctly blocks `LEGACY_PROVENANCE`; that is
  gate semantics, not a defect.
- The refrozen fingerprint records the old/new DB hashes, frozen path, logical digests,
  replay, and header block; the views/archives/gate/duplicate/tree sections are unchanged
  from the original fingerprint.
- The header denominator is corrected; the 68 distinct acceptance stands.
- No candidate or evidence mutation is unexplained; the original review/ruling artifacts
  are not rewritten.

## 3. Non-blocking observations carried

- The refrozen fingerprint's per-table digest serialization (rowid-ordered rows,
  `json.dumps(default=str, sort_keys=True)`, sha256 over the concatenation) should be
  documented in the next fingerprint-tooling revision for independent reproduction. The
  auditor proved identity with its own consistent digest in this review.
- The repo and candidate fingerprint copies are **JSON-identical but not byte-identical**
  (repo copy normalized to LF for the EOL gate; candidate copy is the canonical approved
  file). This is formatting only.

## 4. Status

The candidate is **PROMOTION APPROVED** and may proceed to release packaging. The
`candidate\PROMOTION_READY.md` marker is updated to approved; the promotion record is this
artifact plus the auditor re-review. The deferred archives remain the pending cross-source
verification register; the 9 retired sources remain excluded.

```text
=== APPROVAL RETURN ===
TASK: PRODUCTION_REQUALIFICATION
REVIEWED_HEAD: 9885a61
AUDITOR_REVIEW: qa_qc/reports/PRODUCTION_REQUALIFICATION_promotion_rereview.md
FROZEN_DB: a46f5997… (matches)
LIVE_DB: 7ca005c9… (logical identity proven)
GATE_REPLAY: PASS 29337/90/0/0 (9 retired, 5 deferred)
REFROZEN_FINGERPRINT: 6b3c169a…
HEADER_DENOMINATOR: 68114 all / 11356 cross-split / 10527=92.7% / +450=96.7%
CANDIDATE_MUTATION: NONE
VERDICT: PROMOTION_APPROVED
=== END APPROVAL RETURN ===
```