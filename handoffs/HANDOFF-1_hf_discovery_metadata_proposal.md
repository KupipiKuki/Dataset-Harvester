# HANDOFF-1 — HF discovery metadata (proposal, pre-cycle)

> **Status:** DRAFT PROPOSAL. Not issued to a coder. Records a measured defect
> and a proposed fix for review before it enters the engineering cycle.
> **Date:** 2026-12-08. **Base:** `53ca89b`.

## 1. The measured finding

The harvester's discovery call requests `expand=["cardData", "gated",
"lastModified", "sha"]` (`_LICENSE_EXPAND_PROPERTIES`, `gemma_dataset_harvester.py:5095`).
When `cardData` is expanded, the Hub returns `tags: None` — so `DatasetInfo.tags`
is empty for every discovered dataset.

Verified directly:

```
expand=['cardData']           -> tags: None
expand=['cardData','tags']    -> tags: ['modality:document', 'modality:text',
                                       'format:text', 'size_categories:n<1K',
                                       'language:en', ...]
no expand                     -> tags: [same, populated]
```

Consequence: discovery sees only `id`, `downloads`, licence and card data. It
cannot tell **what a dataset is** — its modality, task, size, or language — so
the candidate pool contains datasets the pipeline cannot use.

Measured noise in the current top-K for three categories (real candidate sets,
read-only probe 2026-12-08):

| Category | Examples of unusable candidates | Their tags |
|---|---|---|
| physics | `home3d2001/OpenUsd_Physics_Showcase` | `modality:3d` |
| physics | `khoavucao2511/ambench-cabinet-pick-place-...` | `modality:video` |
| physics | `Anates-Labs-Research/Physics-IQ-Verified` | `modality:video`, task `image-to-video` |
| physics | `meta13sphere/..._Physics` | `modality:document,image` |
| chemistry | `joey234/mmlu-*-chemistry-neg` (×6) | `size_categories:n<1K` |
| electrical | `joey234/mmlu-*` + `Lots-of-LoRAs/task695_*` | **9 of 18** slots are MMLU variants |

Benchmark variants crowd out genuine corpora: electrical's rank sources return
the same MMLU benchmark re-published under prompt permutations.

## 2. Proposed change (for review)

1. **Add `"tags"` to `_LICENSE_EXPAND_PROPERTIES`.** The contract-fallback
   (`_is_expand_fallback_exception`) already covers hubs that reject the option,
   so a pre-`tags`-support hub degrades to today's behaviour.
2. **Derive a per-candidate descriptor** from tags: `modality`, `task_categories`,
   `size_categories`, `language`, `format` — a pure helper, unit-tested.
3. **Config-selectable discovery filter** (default OFF so no existing profile
   changes), e.g. per-category `discovery_modalities: ["text"]` and
   `discovery_min_size` / `discovery_exclude_variants: true`.
4. **Apply the filter before the pre-check**, counting exclusions in the summary
   (`discovery_filtered`) so the reduction is visible, not silent.

## 3. Why this is a proposal, not a go

- It changes the **R-12 discovery contract**, which has regression history
  (the expand fallback, the camelCase retry, M-3 error capture). Every one of
  those must stay green.
- Config keys are a schema change: `validate_config` rejects unknown keys and
  r11 pins the shipped `categories.yaml` key surface. A new key needs the same
  treatment KAGGLE-2's `--kaggle-config` got (verified against r11) or a
  separate discovery config.
- Default-OFF is essential: the 2026-11-29/2026-12-08 smokes are the baseline,
  and they must reproduce byte-identically.

## 4. Known limitations of the proposed filter

- **Missing metadata is not "bad".** `camel-ai/physics` and `camel-ai/chemistry`
  carry **no `modality` tag** but do have `task_categories:text-generation`.
  A strict `modality:text` filter would discard them — so the filter needs a
  task-based fallback, and "no tags at all" should be *kept*, not dropped.
- **Size is a heuristic.** MMLU variants are `n<1K`; a floor catches them but
  would also catch small legitimate corpora.
- **It improves the pool, not the verdict.** The LLM schema check remains the
  authority on usability (and, per the Kaggle smoke finding 6, is itself not
  reproducible on borderline content).

## 5. What to decide before issuing

1. Is a **config-selectable, default-off** filter acceptable, or should the
   filter be a fixed policy (harder to justify without measurement)?
2. Should variant suppression live in discovery, or in dedup (near-duplicate
   detection already exists — MMLU permutations are near-dupes by name)?
3. Is this worth a full cycle now, or should it wait until the interim's
   category selection defines what "on-domain" means (the interim owns that
   judgement per `docs/INTERIM_TASK_ARCHITECT_CONTRACT.md` §4.3)?

## 6. Evidence

- `_LICENSE_EXPAND_PROPERTIES` — `gemma_dataset_harvester.py:5095`
- `_list_datasets_enriched` — `gemma_dataset_harvester.py:5217`
- Probes (read-only, not committed): discovery with/without `tags`, per-category
  candidate tag dumps for physics / chemistry / electrical, 2026-12-08.
