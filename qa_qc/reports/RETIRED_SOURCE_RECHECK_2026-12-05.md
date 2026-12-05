# Retired-source upstream re-check — 2026-12-05

## 1. Purpose

The nine retired sources were excluded on 2026-12-04 because they could not be
source-validated (eight upstream train-split removals, one model rejection). This read-only
pass checks whether the upstream situation has changed. It does not harvest or un-retire.

## 2. Method

- Read-only Hub query (`HfApi.dataset_info` + `datasets.get_dataset_split_names`) on
  2026-12-05; no download/harvest/model call.
- Compared the current revision with the retirement ledger revision.
- Evidence: `evidence/upstream_recheck_2026-12-05.json`; `retired_sources` ledger.

## 3. Upstream result

| Category | Dataset | Revision | Splits now | Retirement reason still holds? |
| --- | --- | --- | --- | --- |
| chemistry | `hails/agieval-gaokao-chemistry` | `96d28b64…` | test | **YES** — no train |
| chemistry | `joey234/mmlu-college_chemistry-neg` | `c9983804…` | test | **YES** — no train |
| chemistry | `joey234/mmlu-high_school_chemistry-neg-prepend` | `a6ff23ec…` | dev, test | **YES** — no train |
| biology | `hails/agieval-gaokao-biology` | `78831b0c…` | test | **YES** — no train |
| biology | `joey234/mmlu-college_biology-neg` | `d3318296…` | test | **YES** — no train |
| biology | `joey234/mmlu-high_school_biology-neg-prepend-fix` | `7f1e350a…` | dev, test | **YES** — no train |
| electrical | `brucewlee1/mmlu-electrical-engineering` | `3cb5cfee…` | validation, test | **YES** — no train |
| electrical | `cristiano-sartori/electrical_engineering` | `3011b42b…` | test | **YES** — no train |
| physics | `HydraLM/physics_dataset_standardized` | `1b3e1507…` | train | **Model/schema rejection** — not a split issue |

## 4. Reading

- The eight upstream train-split removals are **unchanged**: their current revisions expose
  only test/dev/validation splits. The 532-row retirement stands.
- The physics source has a train split, but it was rejected by the model because the current
  form is a **flattened conversation log with prompt and response in separate rows**, which
  cannot map to a header/target QA pair. A future re-review would need both the model
  endpoint and a schema-mapping decision; it is not a split-availability issue.
- No upstream revision changed since the retirement (all revisions match the ledger).

## 5. Recommendation

- **Keep the nine retirements for `R-2026-12-05`.** The exclusions are still justified.
- If any upstream later restores a train split, a future requalification can re-evaluate
  that source against the preserved staging. If the physics source is reformatted or a
  model re-review is commissioned, it can be reconsidered separately.
- Do not un-retire into the frozen release.

## 6. Evidence

- `evidence/upstream_recheck_2026-12-05.json`
- `candidate/retired_sources` (9 rows; 532 removed rows)
- `qa_qc/reports/SRC-RETIRE-1_execution.md`