# Deferred-source verification — 2026-12-05

## 1. Purpose

The five sources deferred under `DEFER-UNVERIFIED-1` are in the pending-verification
register. This pass performs the read-only part of the later verification: re-check the
current upstream availability/revisions and re-confirm the duplicate profile. It does not
harvest, alter the release corpus, or un-defer anything.

## 2. Method

- Read-only Hub query (`HfApi.dataset_info` + `datasets.get_dataset_split_names`) for each
  of the five, on 2026-12-05. No download, no harvest, no model call.
- Compared the current revision with the revision recorded in the deferred ledger.
- Re-used the post-deferral DUP-CHECK-1 report for the duplicate profile.
- Evidence: `evidence/upstream_recheck_2026-12-05.json`; candidate
  `deferred_sources` ledger; `duplicate_report_post_deferral.json`; release
  `metadata/exclusions.json`.

## 3. Upstream result

| Category | Dataset | Current revision | Same as deferred? | Splits now |
| --- | --- | --- | --- | --- |
| python | `CodeT5SmallCAPS/CAPS_Python` | `70d4d73872f4…` | YES | **train**, val, test |
| python | `code-rag-bench/github-repos-python` | `307ea799bf6f…` | YES | **train** |
| python | `dlface/python_code_starcoder_completion` | `2c45829c93ce…` | YES | **train** |
| python | `vlinhd11/python-github-code` | `84c218c95d90…` | YES | **train** |
| biology | `maximkayo/biology_default_guacomole` | `50257098bad1…` | YES | **train** |

**All five remain source-validatable at the current revision.** Their deferral was caused
by the discovery review window (top-20 reviewed per rank source with fall-through), not by
a missing train split. This is the key new fact: the pending register has a viable path.

## 4. Duplicate profile (unchanged)

| Source | Rows | Unique | Header rows | Near rows | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| `CodeT5SmallCAPS/CAPS_Python` | 500 | 499 | 0 | 1 | all 500 headers are empty strings |
| `code-rag-bench/github-repos-python` | 500 | 484 | 12 | 4 | 8 distinct shared headers |
| `dlface/python_code_starcoder_completion` | 500 | 494 | 5 | 1 | |
| `vlinhd11/python-github-code` | 500 | 476 | 24 | 0 | 7 distinct shared headers |
| `maximkayo/biology_default_guacomole` | 310 | 310 | 0 | 0 | 100% unique |
| **Total** | **2,310** | **2,263** | | | 0 exact/target duplicates vs the retained corpus |

## 5. Verification status / recommendation

- **Status: pending-verification (read-only re-check complete; no harvest).**
- The five archives (2,310 rows) remain the preserved register; the release corpus stays
  frozen at 29,337 rows.
- **Recommended next-line action:** a targeted requalification pass for these five — either
  a widened `top_k` (the only current CLI scope lever) or a future targeted-source lever —
  re-harvests and source-validates them at the current revisions. A successful pass could
  replace the legacy archive rows in a future generation; it must not alter the approved
  `R-2026-12-05` corpus.
- If the requalification is not run, the five remain deferred with no data loss.

## 6. Evidence

- `evidence/upstream_recheck_2026-12-05.json`
- `candidate/deferred_sources` (5 rows, `pending-verification`)
- `candidate/duplicate_report_post_deferral.json`
- `release/R-2026-12-05/metadata/exclusions.json` (archives + verified hashes)
- `qa_qc/reports/DUP-CHECK-1_candidate_profile.md` §5