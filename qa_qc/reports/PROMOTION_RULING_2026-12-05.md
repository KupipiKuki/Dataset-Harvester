# Promotion ruling — 2026-12-05 — candidate closed for promotion

## 1. Header

| Field | Value |
| --- | --- |
| Owner ruling | December 5, 2026 — **accept the 68 distinct header overlaps as-is, record the electrical boilerplate note, and close the 29,337-row candidate for promotion** |
| Task context | PRODUCTION_REQUALIFICATION / SRC-RETIRE-1 / DUP-CHECK-1 / DEFER-UNVERIFIED-1 |
| Code state | `7820d11` (DEFER-UNVERIFIED-1 audited) + execution evidence `7b9efc5` |
| Candidate | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\candidate\` |
| Candidate config | `production_categories_candidate.yaml` |
| Snapshot / outer rollback | `SNAP-20261203-PROD-BASE` (pre-requalification) |
| Pre-deferral backup | `evidence\pre_deferral_views_20261205T0636Z` (31,647-row state + v9 DB) |
| Fingerprint | `candidate\promotion_readiness_fingerprint.json` (copy committed as `PROMOTION_RULING_2026-12-05_fingerprint.json`) |

## 2. Rulings

1. **Header/filename overlaps — ACCEPTED AS-IS.** The post-deferral corpus has **68
   distinct** train/eval header values (python 40, physics 3, chemistry 6, biology 11,
   electrical 8). The pair-level total is 68,114, of which **92% is one repeated Russian
   electrical instruction** (319 train × 33 eval = 10,527 pairs, plus a 450-pair variant).
   This is a **template-repeat / data-quality** property, not answer leakage (the answer
   is `full_code`). No filter or dedupe task is commissioned; the note is recorded here
   and in the post-deferral audit.
2. **Generic target pairs — NOT LEAKAGE.** The 37 `full_code` target pairs are
   single-character answers (`0`,`1`,`2`,`3`,`4`,`8`,`A`,`C`) across unrelated categories,
   same split, cross-source, cross-category; exact-record overlap is 0.
3. **9 retired sources — EXCLUDED** per the 2026-12-04 ruling; 532 legacy rows removed;
   recorded in `retired_sources`.
4. **5 unverified sources — DEFERRED, not excluded.** 2,310 rows (2,263 unique) moved to
   preserved `deferred/` archives with provenance and a `pending-verification` ledger; the
   release views no longer count them, and a later pass can attempt cross-source
   verification from the archive.

## 3. Final candidate inventory

**29,337 rows / 90 contributors / 5 categories / 0 blocked / 0 view failures / gate exit 0.**

| Category | Train | Eval | Total | train.jsonl sha256 | eval.jsonl sha256 |
| --- | ---: | ---: | ---: | --- | --- |
| python | 12,073 | 1,349 | 13,422 | `e09d270cbf6e9f3a7c3f46657012f34b2f52b990c7d7d7ef0db2a097cda6b0dd` | `896a614dfc17f842fe8a285d5a2217a24e2de9069fd42772d3ba86c641eb0bf4` |
| physics | 3,795 | 405 | 4,200 | `3955df3d205fc16147802fcb602e8299cc46ab87a88dcbb24705c38af9b68ce8` | `df525d9a0a8a46579e5f2b139defeb060dfb9c82d2ec5849a40f758080285ebc` |
| chemistry | 4,338 | 450 | 4,788 | `042844fa23e08362a50850ba60cc09f162e5502e33414a84ba1c13a687d17b8a` | `c8494e4f1290b7f4f213d01e6080db4b404b8d77533291f2fe470897f7ddee61` |
| biology | 3,136 | 299 | 3,435 | `4bcde49271bd58861ae822a11abed944687e306e2c4e942791b451150676134e` | `34fc9f27181d94c4f056e3327f041141665d78adc782022334b1e577dd9dd562` |
| electrical | 3,172 | 320 | 3,492 | `58116b053d66bed1a2857c905a92c4f3f2d37f7a0667402ca48fe56ff5f47976` | `3b80366dd0499411364c6b68e6c575c6576cb7c9e963b8c0d47d5bc53e8189b5` |
| **total** | **26,514** | **2,823** | **29,337** | | |

Exclusions recorded: **9 retired** (532 rows) + **5 deferred** (2,310 rows) = 14 sources,
2,842 rows not shipped; 32,179 requalified rows → 29,337 shipped.

## 4. Quality and duplicate metrics (post-deferral)

| Metric | Value |
| --- | --- |
| exact-record duplicates | **0** |
| `full_code` target duplicates | 37 pairs / 50 rows — generic one-character answers, not leakage |
| header distinct overlap | **68** distinct values |
| header pair exposure | 68,114 pairs; electrical boilerplate 10,527 + 450, the rest small |
| near-duplicate (>= 0.9) | 1,727 pairs / 750 rows (MinHash/LSH lower bound; 20 buckets over cap, not truncated) |
| deferred sources in the contributor report | 0 (absent) |
| gate | exit 0; 90 contributors; 0 blocked; 0 view failures |

## 5. Frozen fingerprint

| Artifact | sha256 |
| --- | --- |
| Export gate report (`export_gate_report_post_deferral.json`) | `6f8b021250eb7864f01c49c9e02bb010fff04b3ee035cabcfb8e202bc4e38efc` |
| Post-deferral duplicate report | `023e5e01ef1ca694b2f893d99e73e16cc1ca68776f74921b767db4ff912170cb` |
| Candidate state DB (v10, 9 retired + 5 deferred) | `a46f59971ee85f6a2f95b51684f730183b9c743d15653be51102c08e5f400f93` |
| `harvest_manifest.json` | `e9f62b28d3228a1d70435a9aec50e28712795718957ae59a0aa64612991e47b5` |
| Output tree (300 files) | `0b62d951e8c2c192bc1d34f3af1f94a9a09db6567a6af43c6d2f011afb0afa5a` |

The full machine-readable fingerprint (per-view hashes, archive hashes, ledger counts,
duplicate classes, tree manifest) is `PROMOTION_RULING_2026-12-05_fingerprint.json`.

## 6. Evidence chain

- Requalification: `qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md` (baseline
  32,179 / 14 blocked; §6.2 exclusion ruling).
- Retirement: `qa_qc/reports/SRC-RETIRE-1_execution.md` (9 sources, 532 rows; 31,647 rows).
- Duplicate audit: `qa_qc/reports/DUP-CHECK-1_candidate_profile.md` + the audited
  `--duplicate-report` tool (`34b9de3`).
- Deferral: `qa_qc/reports/DEFER-UNVERIFIED-1_execution.md` (5 sources, 2,310 rows;
  29,337 rows; gate exit 0).
- Post-deferral audit: `candidate\duplicate_report_post_deferral.json` (68 distinct).
- Promotion ruling: this file; fingerprint copy; candidate
  `promotion_readiness_fingerprint.json`; `PROMOTION_READY.md`.

## 7. Promotion readiness

**READY.** The candidate is frozen at 29,337 rows with a passing export gate, zero view
failures, zero exact-record overlap, recorded exclusions (9 retired + 5 deferred), a
pinned manifest, per-view hashes, and a rollback chain (pre-deferral backup; pre-
requalification snapshot). No further data work is required for this release line.

Residual carries (not promotion blockers): archive-first deferral hardening (future task;
the order test must be re-pinned if done); `_compact_category` ledger hardening if the
release line harvests again; deferred cross-source verification is a future pass over the
five archives.

```text
=== PROMOTION RULING RETURN ===
TASK: PROMOTION_RULING_2026-12-05
CANDIDATE_ROWS: 29337
CONTRIBUTORS: 90 (0 blocked, 0 view failures)
EXCLUSIONS: 9 retired (532 rows) + 5 deferred (2310 rows, 2263 unique)
HEADER_RULING: ACCEPT 68 distinct + electrical boilerplate note (no filter)
TARGET_RULING: 37 generic 1-char pairs, not leakage
GATE: exit 0
FROZEN: gate 6f8b0212...; duplicate 023e5e01...; DB a46f5997...; manifest e9f62b28...; tree 0b62d951...
ROLLBACK: pre_deferral_views_20261205T0636Z + SNAP-20261203-PROD-BASE
VERDICT: PROMOTION_READY
=== END PROMOTION RULING RETURN ===
```