# Deferred-source requalification — 2026-12-05

## 1. Header

| Field | Value |
| --- | --- |
| Task | Targeted requalification of the five deferred sources (next-line verification) |
| Code state | `ea83526` (harvester `0.9.0-live14`, code unchanged since `3bec7b6`) |
| Release under test | frozen `R-2026-12-05` — 29,337 rows / 90 sources; **not modified** |
| Workspace | `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\requalification_2026-12-05\` |
| Date | 2026-12-05 |
| Outcome | **3 eligible for a future generation; 2 not eligible** |

This pass performs the write-side verification the read-only re-check could not: a real
re-harvest and source validation of the five pinned sources at their current revisions,
plus a cross-source duplicate audit against the released corpus. It writes only to the
scratch workspace above. The frozen package, candidate tree, and deferred ledger are
untouched (hashes re-verified in §9).

## 2. Method

- Pinned revisions from the `deferred_sources` ledger; `HfApi.dataset_info(revision=…)`
  confirmed all five still resolve to the same SHA and are ungated.
- Re-harvest through the **real** `harvest_category` path (schema map, split policy,
  verifiers, dedup) with only the discovery step replaced by the five pinned
  `DatasetInfo` objects — no `top_k` widening, so nothing else is harvested.
- Fresh scratch state DB; models: the served Gemma 4 31B Q4_K_XL; `llm_timeout=300 s`,
  workers=1.
- Export gate on the scratch tree; license decisions for missing-license sources under the
  owner's private/internal policy.
- Duplicate audit twice: (a) the 1,810 new rows alone, (b) a read-only **combined** tree of
  the released 29,337 rows + the 1,810 new rows, so per-source `cross_source` counts are
  measured against the actual release corpus.
- Exact/target/header overlaps recomputed directly from the JSONL rows (independent of the
  report's capped example lists); near is the report's MinHash/LSH class (t=0.9).

## 3. Upstream confirmation

| Category | Dataset | Revision | Same | Gated | License |
| --- | --- | --- | --- | --- | --- |
| python | `CodeT5SmallCAPS/CAPS_Python` | `70d4d738…` | YES | no | none published |
| python | `code-rag-bench/github-repos-python` | `307ea799…` | YES | no | `cc-by-sa-4.0` |
| python | `dlface/python_code_starcoder_completion` | `2c45829c…` | YES | no | `apache-2.0` |
| python | `vlinhd11/python-github-code` | `84c218c9…` | YES | no | none published |
| biology | `maximkayo/biology_default_guacomole` | `50257098…` | YES | no | none published |

All five remain available at the deferred revisions. The three missing-license sources are
allowed under the owner's `license_missing_policy: allow` for the private/internal path;
public corpus publication would still need the separate sign-off recorded in
`LICENSE_COMPLIANCE_REVIEW_2026-12-05.md`.

## 4. Harvest result

| Category | Dataset | Status | Rows (train / eval) | Notes |
| --- | --- | --- | ---: | --- |
| python | `code-rag-bench/github-repos-python` | `HARVESTED` | 500 (452 / 48) | clean |
| python | `dlface/python_code_starcoder_completion` | `HARVESTED` | 500 (455 / 45) | clean |
| python | `vlinhd11/python-github-code` | `HARVESTED` | 500 (463 / 37) | clean harvest, redundant content (see §6) |
| python | `CodeT5SmallCAPS/CAPS_Python` | `HARVESTED_EMPTY` | **0** | 618 quarantine, 0 staged |
| biology | `maximkayo/biology_default_guacomole` | `HARVESTED` | 310 (310 / 0) | clean |

Category summaries: python checked 4 / harvested 3 / harvested_empty 1, 1,370 train + 130
eval, 3 duplicate rows skipped, 623 quarantined. Biology checked 1 / harvested 1, 310 rows
(view **310 train / 0 eval**; the summary's 279/31 is the pre-canonical hash split), 0
quarantined. Export gate on the scratch tree: **exit 0, 4 contributors, 1,810 rows, 0
blocked, 0 view failures** (after the two owner-policy license decisions).

Biology split note: `maximkayo` rows are single-line `### Human: … ### Assistant: …` prose.
`_canonical_content_key` tokenizes a `#`-leading line as one Python COMMENT, which the
skip set drops, so all 310 rows share the empty-token canonical key and follow one owner's
split claim (`train`). The rows are intact and unique; only the eval holdout is not realized
for this shape. The frozen release already contains 500 biology train rows of the same
shape (and 8 in python train), so this is pre-existing release behaviour, not something the
requalification introduces. No release change follows from it.

### 4.1 `CAPS_Python` failure — content-level, not a mapping artifact

`full_code` in this dataset is a **serialized AST sketch**, not Python source, e.g.
`def function[append_dynamic, parameter[self, t, dynamic, canvas, color]]:` /
`constant[…]` / `call[name[…]…]`; a few rows are raw `<ast.AsyncFunctionDef object …>`
reprs. 608 of 618 quarantined rows share the `def function[` prefix; 555 fail with
`SyntaxError: expected '('`. The Python AST verifier correctly rejects the source as-is.
Making it usable needs a dedicated AST-sketch → source transform, which is a separate
engineering task (not in this pass).

## 5. Duplicate audit — new rows alone (1,810)

| Source | Rows | Exact | Target | Header pairs (internal / cross) | Near pairs (internal / cross) | Unique rows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `code-rag-bench/github-repos-python` | 500 | 0 | 0 | 16 / 25 | 2 / 0 | 487 |
| `dlface/python_code_starcoder_completion` | 500 | 0 | 0 | 4 / 0 | 0 / 0 | 495 |
| `vlinhd11/python-github-code` | 500 | 0 | 0 | 8 / 25 | 2 / 0 | 487 |
| `maximkayo/biology_default_guacomole` | 310 | 0 | 0 | 0 / 0 | 0 / 0 | 310 |

Report totals: 53 header pairs, 4 near pairs. No exact or target duplicates inside the new
set. The 4 near pairs are within-source repeated scaffolds; the header pairs are internal
boilerplate (16 / 8 / 4) plus 25 header pairs shared between the two new Python sources
(`code-rag-bench` and `vlinhd11`) — the latter vanish against the release because `vlinhd11`
is the redundant mirror (see §6).

## 6. Cross-source audit — combined 31,147 rows (release + new)

Report totals: exact **0**, target **537** (baseline 37, +500), header **68,856 pairs**
(baseline 68,114, +742), near **2,236** (baseline 1,727, +509). The header delta recomputes
as 714 new cross-source pairs + 28 pairs internal to the new sources; per-source
`cross_source` counts (136 + 603) sum to 739 because the 25 pairs shared between the two new
Python sources are counted once under each. The near delta is 504 (vlinhd11) + 1 (dlface)
plus new-internal pairs. Rows matching the released corpus only:

| Source | Exact vs release | Target vs release (rows / distinct) | Header vs release (rows / distinct) | Near cross (report) | Unique rows (combined) | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `code-rag-bench/github-repos-python` | 0 | 0 / 0 | 8 / **3** | 0 | 486/500 | **eligible** |
| `dlface/python_code_starcoder_completion` | 0 | 0 / 0 | 0 / 0 | 1 | 494/500 | **eligible** |
| `maximkayo/biology_default_guacomole` | 0 | 0 / 0 | 0 / 0 | 0 | 310/310 | **eligible** |
| `vlinhd11/python-github-code` | 0 | **500 / 500** | 500 / 495 | 504 | **0/500** | **not eligible** |
| `CodeT5SmallCAPS/CAPS_Python` | — | — | — | — | 0 valid | **not eligible** |

- `vlinhd11` is a **100% content mirror** of `angie-chen55/python-github-code`, which is
  already in the release: all 500 `full_code` values match (counterpart count 500/500),
  with 495 shared header values and 504 near pairs. It adds nothing.
- `code-rag-bench` shares **3 distinct header values** (8 rows) with the release — the
  accepted boilerplate/header-overlap class, not answer leakage; 0 exact/target/near.
- `dlface` has one near pair and nothing else.
- `maximkayo` is clean against the release (0/0/0/0).
- `CAPS_Python` contributes no rows, so it is absent from the 94-source report.

## 7. Decision register (recommendation for the next generation)

| Source | Recommendation | Rationale |
| --- | --- | --- |
| `code-rag-bench/github-repos-python` | **ADMIT (next generation)** | 500 valid rows; `cc-by-sa-4.0` (attribution/share-alike); 0 exact/target/near; 3 shared header values accepted as boilerplate |
| `dlface/python_code_starcoder_completion` | **ADMIT (next generation)** | 500 valid rows; `apache-2.0`; 0 exact/target/header; 1 near |
| `maximkayo/biology_default_guacomole` | **ADMIT (next generation)** | 310 valid rows, 310 unique; 0 overlaps; missing license allowed under the private/internal owner policy. All 310 consolidate to `train` (empty canonical key, same shape as 500 rows already in the release), so it adds no holdout rows |
| `vlinhd11/python-github-code` | **EXCLUDE / keep deferred** | 100% target-identical to `angie-chen55/python-github-code`; 0 unique rows; no data loss from exclusion |
| `CodeT5SmallCAPS/CAPS_Python` | **EXCLUDE / keep deferred** | 0 valid rows; AST-sketch content fails `python_ast_exec` (618/618 sampled); revisit only with a dedicated transform |

If the three eligible sources are admitted in a future generation, the projection is
**30,647 rows / 93 sources / 5 categories** (29,337 + 1,310). The two ineligible sources
remain out; keeping them deferred preserves the archives and the option to revisit, with no
data loss. This register does **not** change `R-2026-12-05` or its ledger.

## 8. Reproduction

```
# targeted harvest (scratch only)
python requalification_2026-12-05\tools\targeted_requal.py --reset

# gate + duplicate audits
python gemma_dataset_harvester.py --config ...\configs\requal_categories.yaml --export-check
python gemma_dataset_harvester.py --config ...\configs\requal_categories.yaml --duplicate-report
python requalification_2026-12-05\tools\build_combined.py
python gemma_dataset_harvester.py --config ...\configs\combined_categories.yaml --duplicate-report

# exact overlap recomputation + CAPS evidence
python requalification_2026-12-05\tools\analyze_overlap.py
python requalification_2026-12-05\tools\characterize_caps.py
```

## 9. Release immutability check (post-run)

- Frozen DB `a46f5997…` — unchanged.
- Release zip `ddd286b7…` — unchanged.
- 10/10 corpus view hashes still match the refrozen fingerprint.
- Repo working tree clean before this report was added; the release ledger and package were
  never opened for write.

## 10. Evidence

| Artifact | SHA-256 |
| --- | --- |
| `evidence/harvest_summaries.json` | `4186777e6e6836927b38484940fcaa12ea5b1dbcbf53d8235300ea9a30b0552d` |
| `evidence/exact_overlap.json` | `65935a23ab8ec00c775959691ef076008e7624ff9d6626ad838c0a4b3460f0cf` |
| `evidence/header_delta.json` | `787198a964ec10e0d0eef08cf1c4c6acca134097599f6939aa0002638e380536` |
| `evidence/caps_python_failure.json` | `af98333d1136818c05b1d9982ad3489ad3e26e756360adf22733f363eb8bfec0` |
| `work/harvested_datasets/export_gate_report.json` | `81de4f722762d25f1ad0f9d951f5eaee2fe0c13769b10f5de8eacefa2315124c` |
| `work/harvested_datasets/duplicate_report.json` | `db814d9238d6dba019f72960dd6fe9c628d6c6479273791944862cf43dc02774` |
| `combined/harvested_datasets/duplicate_report.json` | `0210a6919b31d3759ef65c855db6f6f5708204e97d7eb7a07d1f81b456997508` |
| `logs/harvest.log` | `54b2ca386923db9b607caccab1a49a97347cbfb35101097668c2b27bbe02d6ae` |
| `logs/export_check_after_decisions.log` | `6d7bf592a16602901ffd1acbb93b895f1059a9f6fbd6b059bd87c666e9e91c6b` |
| `logs/duplicate_scratch.log` | `1bdbc1ed681c1e685b2cb310be2797c45cd78e33eba3720df15b8aac6d620534` |
| `logs/duplicate_combined.log` | `b2fc4a183d3fd989f3ce4e40c5b67f77e0d8d2b6442da65f128fad959d17aa53` |

All under `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\requalification_2026-12-05\`.

```text
=== REQUALIFICATION RETURN ===
TASK: DEFERRED-SOURCE-REQUALIFICATION (5)
CODE: 0.9.0-live14 @ ea83526
UPSTREAM: 5/5 pinned revisions unchanged, ungated
HARVEST: 4 HARVESTED (1,810 rows) + 1 HARVESTED_EMPTY (CAPS, 0 rows, 618 quarantine)
GATE: exit 0 / 4 contributors / 1,810 rows / 0 blocked / 0 view failures
CROSS-SOURCE: exact 0; target 0 for 3 + 500/500 redundant (vlinhd11 vs angie-chen55);
              code-rag 3 distinct headers, dlface 1 near, maximkayo clean
DECISION: ADMIT 3 (code-rag-bench, dlface, maximkayo; 1,310 rows -> 30,647 next gen);
          EXCLUDE/KEEP DEFERRED 2 (CAPS: AST-sketch invalid; vlinhd11: 100% redundant)
RELEASE: R-2026-12-05 unchanged (DB a46f5997, zip ddd286b7, 10/10 views)
VERDICT: REQUALIFIED - decision register ready for owner ruling
=== END RETURN ===
```
