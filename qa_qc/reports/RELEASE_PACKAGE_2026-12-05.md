# Release package — R-2026-12-05 (approved generation)

## 1. Identity

| Field | Value |
| --- | --- |
| Generation | **R-2026-12-05** |
| Status | **PROMOTION APPROVED** (auditor re-review `APPROVE_PROMOTION`, head `9885a61`) |
| Corpus | **29,337 rows** — 26,514 train / 2,823 eval; 90 sources; 5 categories |
| Code state | `7820d11` (harvester `0.9.0-live12`); corpus harvested at `0.9.0-live9` |
| Package | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\release\R-2026-12-05\` |
| Zip | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\release\R-2026-12-05.zip` |
| Zip SHA-256 | `ddd286b74b2f4c926d053bead7bf1d5f0825c79aa7f1baebf4a492dff2b22b39` |
| Manifest SHA-256 | `8faf51712dce44110db7707693d680b58c5891cbd4c571fc3882a0f25e2199ce` |
| SHA256SUMS SHA-256 | `3eac5f6af6285a27f152f77a5600492dd8c90df0312b60ced7aada45752bec7b` |
| Frozen DB | `candidate\frozen_harvester_state_v10.db` — `a46f5997…` (matches the approved fingerprint) |
| Build record | `release\R-2026-12-05_build.json`; builder `qa_qc/reports/RELEASE_PACKAGE_2026-12-05_build.py` |

## 2. Package contents (31 files)

- `corpus/<category>/{train,eval}.jsonl` — the released pairs.
- `MANIFEST.json` — generation manifest: code, config, model, policy, runtime,
  dependencies, corpus delta, quality, rollback, evidence.
- `metadata/sources.json` — 90-source inventory (revision, rows, license, decision,
  split role, revision pins, staging evidence).
- `metadata/exclusions.json` — 9 retired + 5 deferred sources; no rows shipped; archive
  paths and verified hashes.
- `metadata/config_effective.yaml` — effective config; API key redacted; output/state
  paths placeholders.
- `metadata/environment.json` — Python/platform/SQLite, PyYAML 6.0.3,
  huggingface_hub 1.33.0, datasets 5.2.0; model id/runtime.
- `evidence/` — final gate report, post-deferral duplicate report, original/refrozen
  fingerprints, promotion approval/re-review/HOLD/remediation/correction, final return,
  handoff verification.
- `README.md`, `LICENSES.md`, `LICENSE`, `SHA256SUMS`, `checksums.json`.

## 3. Corpus

| Category | Train | Eval | Total | Train sha256 |
| --- | ---: | ---: | ---: | --- |
| python | 12,073 | 1,349 | 13,422 | `e09d270cbf6e9f3a…` |
| physics | 3,795 | 405 | 4,200 | `3955df3d205fc161…` |
| chemistry | 4,338 | 450 | 4,788 | `042844fa23e08362…` |
| biology | 3,136 | 299 | 3,435 | `4bcde49271bd5886…` |
| electrical | 3,172 | 320 | 3,492 | `58116b053d66bed1…` |
| **total** | **26,514** | **2,823** | **29,337** | |

Full per-view hashes are in `MANIFEST.json` and `checksums.json`; the generation is
reconciled to the frozen fingerprint and the final gate.

## 4. Source and license summary

- 90 sources: **58** `DECISION_ALLOW` (53 missing-license + 5 custom `other`; reviewer
  Jason Cheers, 2026-12-04; revision-scoped) + **32** `POLICY_RESOLVED` (allowlist).
- License counts: `apache-2.0` 10, `mit` 15, `cc-by-4.0` 5, `cc-by-sa-4.0` 1,
  `cc0-1.0` 1, `missing` 53, `other` 5.
- 1 split-role allow: `voynow/python-repos-metadata-and-code` / `filedata`.
- Code license: Apache-2.0. NC/ND licenses excluded by policy. Per-source licenses and
  decisions are authoritative in `metadata/sources.json`.

## 5. Exclusions

| Class | Sources | Rows | Disposition |
| --- | ---: | ---: | --- |
| Retired | 9 | 532 | Permanently excluded (8 upstream train-split removal + 1 model rejection); `retired_sources` |
| Deferred | 5 | 2,310 (2,263 unique) | Preserved in pending-verification archives; `deferred_sources`; archive hashes verified |
| **Total** | **14** | **2,842** | 32,179 requalified → 29,337 released |

## 6. Quality / invariants

- Exact-record overlap **0**.
- Target (`full_code`) **37** generic one-character pairs, all within a split, across
  unrelated categories; not leakage.
- Header **68 distinct** cross-split values; **68,114** all matching pairs; **11,356**
  train/eval pairs; electrical boilerplate 10,527 = **92.7%** of cross-split, +450 = **96.7%**;
  owner accepted 68 as-is and recorded the boilerplate as template-repeat/data-quality.
- Near-duplicate **1,727** estimated pairs (MinHash/LSH lower bound; 20 buckets over cap;
  not truncated).
- Effective verification: python `python_ast_exec`; physics/chemistry/electrical
  `sympy_symbolic`; biology `factual_qa`; freshness `passthrough` (external auditor stub).

## 7. Verification performed

- Corpus views re-hashed against the refrozen fingerprint: **10/10 match**; row counts
  equal the manifest (29,337).
- `SHA256SUMS`: **30 entries, 0 mismatches**; `checksums.json` included.
- Zip: **31 entries**, `testzip` clean; zip SHA matches the `.sha256` sidecar.
- `metadata/sources.json`: 90 entries; license/reason counts match the gate.
- `metadata/exclusions.json`: 9/532 retired, 5/2,310 deferred; **all deferred archive
  hashes verified**.
- Effective config: API key redacted; no `local-no-key` literal.
- Frozen DB unchanged: `a46f5997…`; gate replay against frozen DB + checked output tree
  earlier recorded **exit 0 / 29,337 / 90 / 0 / 0 / 9 / 5**.

## 8. Rollback

- `SNAP-20261203-PROD-BASE` (pre-requalification; DB sha `70bfab18…`).
- `evidence\pre_retirement_views_20261205T0206Z` (32,179 rows) and
  `evidence\pre_deferral_views_20261205T0636Z` (31,647 rows), each with DB + manifests.
- Frozen approved DB `candidate\frozen_harvester_state_v10.db` (`a46f5997…`).

## 9. Outstanding items (review)

These are **not release blockers**; they are the remaining decisions/work after this
generation.

1. **Five deferred sources** — `CodeT5SmallCAPS/CAPS_Python`,
   `code-rag-bench/github-repos-python`, `dlface/python_code_starcoder_completion`,
   `vlinhd11/python-github-code`, `maximkayo/biology_default_guacomole` — pending
   cross-source verification from the preserved archives; status `pending-verification`.
2. **Nine retired sources** — permanently excluded; if upstream restores a train split,
   a future requalification could re-evaluate. Staging is preserved.
3. **Header overlap** — 68 distinct accepted; electrical boilerplate (92.7%/+450=96.7% of
   cross-split pairs) is a recorded template-repeat/data-quality note. A future
   normalization/dedupe task could reduce the pair exposure but would remove eval rows;
   not recommended as a release blocker.
4. **Deferral crash-window hardening** — archive-first reordering is a future task; the
   order test must be re-pinned if the write order changes.
5. **Compaction ledger hardening** — `_compact_category` does not consult
   `retired_sources`/`deferred_sources`; a future harvest could re-materialize excluded
   rows. The release line is frozen; harden before any re-harvest.
6. **Fingerprint tooling** — document the per-table digest serialization; the repo and
   candidate fingerprint copies are JSON-identical but not byte-identical (LF vs CRLF).
7. **Freshness auditor / external audit** — the external `dataset_freshness_auditor` is a
   stub; QA uses `passthrough` with profile verifiers. Build to
   `docs/FRESHNESS_AUDITOR_CONTRACT.md` if external audit/revise is required.
8. **Near-duplicate policy** — exact/canonical dedup is in place; the 60 token-differing
   pairs (NEAR-1) / approximate ownership (`NEAR-3`) remain a future task; the audit's
   1,727 pairs are a lower bound.
9. **Module split (`SPLIT-1`)** — deferred per owner decision D-5; module remains
   single-file.
10. **Licensing review** — 53 missing-license and 5 custom `other` sources were allowed by
    owner policy; consumers must comply with per-source licenses. A legal/compliance
    review of those sources is a future owner step if required.
11. **Publication** — the package is in the ops workspace; the repo holds the code and this
    record, not the corpus. Uploading/publishing the zip (and confirming destination /
    access terms) is an operator step.
12. **Reproducibility** — the package records code/config/model/policy/runtime/delta and
    hashes; re-running the harvest is not bit-reproducible (LLM nondeterminism, upstream
    revisions). The hashed generation is the reproducibility artifact.

## 10. Verification commands

```powershell
$p = 'O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\release\R-2026-12-05'
Get-FileHash "$p\corpus\*\*.jsonl" -Algorithm SHA256
Get-Content "$p\SHA256SUMS"
(Get-Content "$p\corpus\python\train.jsonl" | Measure-Object -Line).Lines   # 12073
Get-FileHash 'O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\release\R-2026-12-05.zip' -Algorithm SHA256
```