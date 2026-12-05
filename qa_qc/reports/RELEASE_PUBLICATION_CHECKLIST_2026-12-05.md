# Release publication checklist — R-2026-12-05

## 1. Package

| Item | Value |
| --- | --- |
| Generation | `R-2026-12-05` — 29,337 rows / 90 sources / 5 categories |
| Package | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\release\R-2026-12-05\` |
| Zip | `R-2026-12-05.zip` — sha256 `ddd286b74b2f4c926d053bead7bf1d5f0825c79aa7f1baebf4a492dff2b22b39` |
| Manifest | `MANIFEST.json` — sha256 `8faf51712dce44110db7707693d680b58c5891cbd4c571fc3882a0f25e2199ce` |
| Integrity | `SHA256SUMS` (30 entries, 0 mismatches), `checksums.json`; zip `testzip` clean |
| Approval | auditor re-review `APPROVE_PROMOTION`; repo `qa_qc/reports/PROMOTION_APPROVAL_2026-12-05.md` |
| Exclusions | 9 retired (532 rows) + 5 deferred (2,310 rows; pending verification) |
| Rollback | `evidence\pre_deferral_views_20261205T0636Z` (31,647 rows) + `SNAP-20261203-PROD-BASE` |

The package was built at release tooling `0.9.0-live12` / `7820d11`; the post-package
hardening (`HARDEN-1` live13 compaction durability, `HARDEN-2` live14 archive-first
deferral) is **corpus-neutral** — the 29,337-row corpus and all view/archive hashes are
unchanged. The final repo code state is `3bec7b6` (live14). If a metadata-only refresh is
required to name live14 in the package, it changes only `MANIFEST`/zip hashes, not the
corpus; it is optional and not required for the approved corpus.

## 2. Pre-publication checklist

- [ ] Re-verify the zip SHA-256 (`Get-FileHash` / `sha256sum`).
- [ ] Re-verify `SHA256SUMS` (30/30) and the 10 view hashes vs `MANIFEST`.
- [ ] Re-verify the frozen DB hash `a46f5997…` if the DB is part of the distribution.
- [ ] Confirm the release `LICENSES.md` + `metadata/sources.json` travel with the corpus.
- [ ] Record the publication class and access terms (below).
- [ ] Record the published artifact ID/URL and date; do not re-harvest or modify the
      package after upload.

## 3. Publication class (owner decision)

| Option | Fits | Notes |
| --- | --- | --- |
| **A. Private/internal artifact store** (recommended) | internal NCM consumers | Lowest compliance risk; the 53 missing-license + 5 custom sources remain under the owner's accepted policy; keep access controlled. |
| **B. Public code-only release** | public repo | Apache-2.0 code + release record; do **not** upload the corpus. |
| **C. Public corpus release** | public dataset | Requires owner/legal sign-off for the 53 missing-license + 5 custom `other` sources (see `LICENSE_COMPLIANCE_REVIEW_2026-12-05.md`); the CC-BY/CC-BY-SA attribution/share-alike terms apply. A license-filtered generation would be a new generation/approval, not this one. |

## 4. Access / terms

- Define recipients/tenancy and terms (internal use, no redistribution, attribution).
- Include `LICENSES.md` and `metadata/sources.json` in every copy.
- Keep the pre-deferral/pre-retirement backups and the frozen DB in the ops workspace for
  rollback and re-verification.

## 5. Owner decisions required

1. Publication class (A, B, or C).
2. For C, legal sign-off for the missing/custom sources.
3. Destination/URL and recipient scope.
4. Whether to do the optional metadata-only refresh to live14 (corpus unchanged).

## 6. After upload

- Record the artifact ID/URL, date, SHA-256, and access scope in the release record.
- Keep the package immutable; a future change is a new generation.
- The five deferred archives remain the pending-verification register; the nine retired
  sources remain excluded.