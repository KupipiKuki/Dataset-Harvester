# Outstanding items — final review register — 2026-12-05

## 1. Release state

- Approved corpus: **29,337 rows / 90 sources / 5 categories**; export gate **exit 0**,
  0 blocked, 0 view failures; 9 retired (532 rows) + 5 deferred (2,310 rows).
- Promotion: auditor **APPROVE_PROMOTION**; package built/verified (zip `ddd286b7…`).
- Hardening: **HARDEN-1** (compaction ledger durability, `12b5e5d`) and **HARDEN-2**
  (archive-first deferral + crash recovery, `3bec7b6`) both audited/approved; corpus
  unchanged.
- Code state: `3bec7b6` (harvester `0.9.0-live14`); the package was built at live12 and is
  corpus-neutral relative to the hardening.

## 2. Item-by-item disposition

| # | Item | Disposition | Evidence / next action |
| --- | --- | --- | --- |
| 1 | Compaction ledger durability | **DONE** | HARDEN-1 `12b5e5d`; QAQC PASS, auditor APPROVE iter2 |
| 2 | Archive-first deferral + crash recovery | **DONE** | HARDEN-2 `3bec7b6`; QAQC PASS, auditor APPROVE (0 required changes) |
| 3 | Deferred-source verification (5) | **DONE — 3 eligible, 2 deferred** | `DEFERRED_SOURCE_VERIFICATION_2026-12-05.md` and `REQUALIFICATION_2026-12-05.md` establish eligibility for `code-rag-bench/github-repos-python`, `dlface/python_code_starcoder_completion` and `maximkayo/biology_default_guacomole` (1,310 rows). The owner confirmed the eligible rows may be used as needed in a future generation. `CodeT5SmallCAPS/CAPS_Python` (zero valid rows) and `vlinhd11/python-github-code` (zero unique targets) remain deferred. |
| 4 | Retired-source re-check (9) | **DONE** | `RETIRED_SOURCE_RECHECK_2026-12-05.md`: the 8 train-split removals still have no train split (same revisions); physics remains model/schema-rejected. Retirements stand; re-evaluate only if upstream/model changes. |
| 5 | License / compliance review | **DONE (owner decision for publication)** | `LICENSE_COMPLIANCE_REVIEW_2026-12-05.md`: 53 missing + 5 custom `other` + 32 allowlisted; private/internal is the low-risk path; public corpus needs owner/legal sign-off. |
| 6 | Documentation nits (fingerprint digest / LF-CRLF) | **DONE** | `FINGERPRINT_TOOLING_NOTES.md` records the digest method, live-vs-frozen DB freeze, and the canonical/mirror copy distinction. |
| 7 | Publication | **DONE — private/internal (verified)** | `PUBLICATION_RECORD_2026-12-05.md`: zip `ddd286b7…` copied to the designated internal store `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\R-2026-12-05\` and re-hashed identical; no public corpus; access/terms recorded. |
| 8 | Header overlap ruling (68 distinct) | **CLOSED** | Owner accepted as-is; electrical boilerplate note (10,527 = 92.7% of 11,356 cross-split; +450 = 96.7%); no filter. |
| 9 | 37 generic target pairs | **CLOSED** | Single-character answers; all within a split; not leakage. |
| 10 | External freshness auditor | **CLOSED / DEFERRED** | Owner D-6 keeps the stub; QA categories use `passthrough` + profile verifiers. Build only if external audit/revise is required. |
| 11 | NEAR-3 approximate ownership | **DEFERRED** | The 60 token-differing pairs remain documented; the release is frozen; no split changes. Future engineering. |
| 12 | SPLIT-1 module split | **DEFERRED** | Owner D-5; module remains single-file; no release impact. |
| 13 | r14 `parallel_speed` flake | **MONITOR** | Known machine-load flake; the release split (`-m "not parallel_speed"`) is the gate; CI/speed job remains. |
| 14 | Reproducibility | **DOCUMENTED** | The hashed generation is the artifact; re-harvest is not bit-reproducible (LLM/upstream). |
| 15 | Recovery-hardening observations | **DEFERRED future** | Re-defer crash-B ledger staleness (rows preserved), archive re-hash/path confinement, multi-orphan suite pins — non-blocking, documented in the HARDEN-2 audit. |
| 16 | Package metadata at live14 | **OPTIONAL** | The package was built at live12; corpus hashes are unchanged by HARDEN-1/2. A metadata-only refresh changes only MANIFEST/zip hashes; not required for the approved corpus. |
| 17 | Next-generation evaluation coverage | **FUTURE WORK — validate when building** | All 310 eligible biology rows materialized in train because they share an empty canonical key. Check evaluation coverage using the materialized views against the next generation's requirements. |

## 3. What remains

The release is **published and complete for its private/internal scope**. The owner confirmed
that requalified sources are eligible for admission and their eligible rows may be used as
needed in a future generation. If all 1,310 eligible rows are used, the projected total is
**30,647 rows across 93 sources and 5 categories**, subject to the usual generation checks.

When building the next generation, check evaluation coverage against its requirements using
materialized views. The 310 eligible biology rows currently land in `train` because the
canonicalizer assigns their comment-prefixed QA prose an empty token key. The shipped views
also contain 508 rows with that key, all in `train` (500 biology and 8 Python). If the next
generation needs this biology material in evaluation, adjust canonicalization and verify
split ownership and coverage on the resulting views.

## 4. Evidence

- Release: `qa_qc/reports/RELEASE_PACKAGE_2026-12-05.md`, `PROMOTION_APPROVAL_2026-12-05.md`,
  `release/R-2026-12-05_build.json`
- Hardening: `HARDEN-1_iter2_audit.md`, `HARDEN-2_iter1_audit.md`
- Reviews: `DEFERRED_SOURCE_VERIFICATION_2026-12-05.md`,
  `REQUALIFICATION_2026-12-05.md`,
  `RETIRED_SOURCE_RECHECK_2026-12-05.md`, `LICENSE_COMPLIANCE_REVIEW_2026-12-05.md`,
  `FINGERPRINT_TOOLING_NOTES.md`, `RELEASE_PUBLICATION_CHECKLIST_2026-12-05.md`
- Upstream re-check data: `evidence/upstream_recheck_2026-12-05.json`
