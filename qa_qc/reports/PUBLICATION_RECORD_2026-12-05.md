# Publication record — R-2026-12-05 — private / internal

## 1. Decision

| Field | Value |
| --- | --- |
| Owner decision | **Private / internal artifact** (2026-12-05) |
| Release class | Internal NCM use; **no public redistribution of the corpus** |
| Artifact | `R-2026-12-05.zip` |
| SHA-256 | `ddd286b74b2f4c926d053bead7bf1d5f0825c79aa7f1baebf4a492dff2b22b39` |
| Private staging | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\release\private\R-2026-12-05\` |
| Published internal store | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\R-2026-12-05\` (2026-12-05; zip hash re-verified identical) |
| Package | `release\R-2026-12-05\` (31 files; `MANIFEST.json`, `SHA256SUMS`, `checksums.json`, corpus, sources, exclusions, evidence) |
| Approval | Auditor re-review `APPROVE_PROMOTION`; promotion approval 2026-12-05 |
| Corpus | 29,337 rows / 90 sources / 5 categories; gate exit 0; 0 blocked; 0 view failures |
| Exclusions | 9 retired (532 rows) + 5 deferred (2,310 rows; pending verification) |

## 2. Verification at publication

- `SHA256SUMS`: 30 entries, **0 mismatches**; `checksums.json` included.
- Zip: 31 entries, `testzip` clean; SHA-256 equals the `.sha256` sidecar.
- 10/10 view hashes match the refrozen fingerprint; row counts = 29,337.
- Frozen DB `a46f5997…` unchanged; gate replay against the frozen DB + checked output
  tree = exit 0 / 29,337 / 90 / 0 / 0 / 9 / 5.
- Source inventory 90; `missing` 53 + `other` 5 + 32 allowlisted; 58 decisions + 1
  split-role; per-source licenses in `metadata/sources.json`.
- Package is immutable; a future change is a new generation.

## 3. Access and terms

- **Class:** owner-controlled internal artifact.
- **Recipients:** as designated by the owner; no public redistribution.
- **Terms:** internal NCM use; attribution and per-source license terms apply; include
  `LICENSES.md` + `metadata/sources.json` with any copy.
- **Licensing posture:** the 53 missing-license and 5 custom `other` sources are allowed
  under the owner policy for this private path; public corpus publication would require
  separate legal sign-off (not this release).

## 4. Status

**PUBLISHED — private/internal (distributed to the internal store).** The verified zip and
its SHA are staged in the private folder above and copied to the designated internal store
at `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\R-2026-12-05\`
on 2026-12-05. The copy was re-hashed and matches the staged zip (`ddd286b7…`); the record
copy at the store is byte-identical to this file. The repo holds the code and release record,
not the corpus.

## 5. Post-publication

- Do not modify the zip/package; keep the pre-deferral/pre-retirement backups and frozen DB
  for rollback and re-verification.
- The five deferred archives remain the pending-verification register; the nine retired
  sources remain excluded.
- The 5 deferred sources still expose train splits; a targeted requalification is a
  next-line task, not a change to this generation.
- HARDEN-1/2 post-date the package but are corpus-neutral (29,337 rows/hashes unchanged);
  the final repo code state is `3bec7b6` (`0.9.0-live14`).

## 6. Evidence

- `release/R-2026-12-05.zip` (`ddd286b7…`), `R-2026-12-05.zip.sha256`
- `release/R-2026-12-05/` (MANIFEST, SHA256SUMS, checksums, corpus, metadata, evidence)
- `qa_qc/reports/PROMOTION_APPROVAL_2026-12-05.md`,
  `PRODUCTION_REQUALIFICATION_promotion_rereview.md`,
  `RELEASE_PACKAGE_2026-12-05.md`, `RELEASE_PUBLICATION_CHECKLIST_2026-12-05.md`
- `qa_qc/reports/LICENSE_COMPLIANCE_REVIEW_2026-12-05.md`,
  `OUTSTANDING_ITEMS_2026-12-05.md`
- `release/R-2026-12-05_build.json`