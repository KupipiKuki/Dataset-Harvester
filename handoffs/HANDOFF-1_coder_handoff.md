# Coder Handoff — `HANDOFF-1` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-08 by the orchestrator (auditor role)
> **Repo:** `C:\Git\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `53ca89b`
> **Working tree at issue:** CLEAN (one untracked proposal doc,
> `handoffs/HANDOFF-1_hf_discovery_metadata_proposal.md`, which you should read)

---

## 1. Your role

You are the **CODER**. Implement this task and its tests. QAQC and the auditor
follow; you do not grade your own work.

- Read §2 and §3 before editing.
- Do not weaken, delete, skip, or xfail existing tests.
- Do not commit. Leave the tree dirty.
- UTF-8/LF only (CR = 0); leave `tests/test_remediation_p0p1_iter4.py` untouched.
- `HF_TOKEN` and `KAGGLE_API_TOKEN` are present in the environment. You may use
  them for **evidence** (a live probe in your notes), but **the test suite must
  stay offline** — no network in tests.

---

## 2. Objective

**HF discovery currently cannot see what a dataset is.** When the discovery call
expands `cardData`, the Hub returns `tags: None`, so every candidate arrives with
no modality, task, size, or language. Discovery is therefore blind to
unusable candidates, and they occupy the `top_k` slots.

This task restores that metadata and makes it **usable as an opt-in filter**.

### 2.1 Verified defect (measured 2026-12-08)

`_LICENSE_EXPAND_PROPERTIES = ("cardData", "gated", "lastModified", "sha")`
(`gemma_dataset_harvester.py:5095`). Live, same query:

```
expand=['cardData']        -> tags: None
expand=['cardData','tags'] -> tags: ['modality:document','modality:text',
                                    'format:text','size_categories:n<1K','language:en', ...]
no expand                  -> tags: populated
```

Concrete unusable candidates currently occupying top-K:

| Category | Candidate | Its tags |
|---|---|---|
| physics | `home3d2001/OpenUsd_Physics_Showcase` | `modality:3d` |
| physics | `Anates-Labs-Research/Physics-IQ-Verified` | `modality:video`, `task:image-to-video` |
| physics | `khoavucao2511/ambench-cabinet-pick-place-...` | `modality:video` |
| chemistry | `joey234/mmlu-*-chemistry-neg` (×6) | `size_categories:n<1K` |
| electrical | `joey234/mmlu-*` + `Lots-of-LoRAs/task695_*` | **9 of 18 slots** |

### 2.2 Target design (decided; implement to this shape)

1. **Restore tags in discovery.** Add `"tags"` to `_LICENSE_EXPAND_PROPERTIES`.
   The existing contract fallback (`_is_expand_fallback_exception` →
   `_list_datasets_enriched`) already degrades to the plain call on
   TypeError/HTTP-400, so a hub that rejects the option behaves exactly as today.
   Do **not** change the fallback's semantics.

2. **A pure descriptor helper.** One function that derives a bounded dict from a
   `DatasetInfo`-like object:
   `{modality: [...], task_categories: [...], size_categories: [...],
     language: [...], format: [...], has_tags: bool}`.
   It must tolerate `tags=None`, non-list tags, and objects without `.tags`
   (the suite's doubles). Never raise. Pure — no network, no I/O.

3. **An opt-in discovery filter, off by default.** Config lives in a **separate
   optional file**, following the proven `--kaggle-config` precedent — NOT new
   keys in `categories.yaml`, because r11 pins
   `set(cfg) == set(CONFIG_TOP_LEVEL_KEYS)` /
   `set(cfg["harvester"]) == set(CONFIG_HARVESTER_KEYS)` /
   `set(entry) == set(CONFIG_CATEGORY_KEYS)` and the shipped config is fenced.

   New CLI flag `--discovery-config PATH`; YAML shape:

   ```yaml
   discovery:
     physics:
       modals: ["text"]            # keep only candidates with >= 1 matching modality
       tasks: ["text-generation", "question-answering"]   # optional
       min_size: "1K"              # drop size_categories below this
       exclude_variants: true      # drop benchmark-permutation ids
     chemistry:
       modals: ["text"]
       exclude_variants: true
   ```

   Validated with the existing bounded-error discipline (exact key paths,
   bounded value reprs, one bulleted ConfigError) — the same shape
   `validate_kaggle_config` uses.

4. **Filter semantics (must be exact).**
   - **Missing metadata is KEPT.** A candidate with no tags at all (e.g.
     `camel-ai/physics`: no `modality`, but `task_categories:text-generation`)
     must survive a `modals: ["text"]` filter when its task matches, and must
     survive when *both* are absent (unknown ≠ bad).
   - **`min_size`** orders the HF size buckets
     (`n<1K` < `1K<n<10K` < `10K<n<100K` < `100K<n<1M` < `1M<n<10M` < …);
     a candidate at or above the floor passes; unknown size is kept.
   - **`exclude_variants`** drops ids matching the benchmark-permutation pattern
     (the `joey234/mmlu-*`, `Lots-of-LoRAs/task695_*` family). Define the rule
     precisely in code and document it; it is a heuristic and must be
     config-selectable.
   - **Counting:** filtered-out candidates increment a new summary counter
     `discovery_filtered` (int) so the reduction is visible, never silent.

5. **No behaviour change when unconfigured.** With no `--discovery-config`, or a
   category absent from it, discovery and harvesting behave **byte-identically**
   to `53ca89b`. The 2026-11-29 and 2026-12-08 smokes are the baseline.

### 2.3 Acceptance criteria

- **E1. Tags restored.** `_LICENSE_EXPAND_PROPERTIES` includes `"tags"`; a
  candidate's tags are visible to the descriptor helper. The contract fallback
  (TypeError / HTTP-400 → plain call) still works unchanged.
- **E2. Descriptor helper.** Pure, total, bounded: handles `tags=None`,
  malformed tags, and doubles with no `.tags`. Unit-tested.
- **E3. Filter, off by default.** With no discovery config the candidate set,
  ordering, counters and outputs are byte-identical to `53ca89b` (prove with a
  fixture/worktree diff).
- **E4. Filter semantics.** `modals`, `tasks`, `min_size`, `exclude_variants`
  each behave as specified, **including the keep-on-missing-metadata rule**;
  `discovery_filtered` counts what was dropped.
- **E5. Config validated loudly.** Bad discovery configs fail before any work
  with one bulleted ConfigError naming exact key paths (same discipline as
  `validate_kaggle_config`); a valid one is accepted.
- **E6. Scope.** `gemma_dataset_harvester.py`, a new test file, and your report.
  **No change to `categories.yaml`, `configs/`, or r11's registries.**

---

## 3. Binding context

### 3.1 Seams (at `53ca89b`)

| Concern | Symbol | Line |
|---|---|---|
| Expand properties | `_LICENSE_EXPAND_PROPERTIES` | 5095 |
| Enriched list + fallback | `_list_datasets_enriched`, `_is_expand_fallback_exception` | 5217 / 5185 |
| Discovery entry | `fetch_top_datasets(api, search_query, top_k, errors_out, workers)` | — |
| Candidate consumption | `for rank_source, ds_info in candidates:` | 7190 |
| Category summary | `datasets_checked` immediate after | 7191 |
| Config precedent | `KAGGLE_CONFIG_TOP_KEY`, `validate_kaggle_config`, `--kaggle-config` | 5706 / 6122 / run() |
| r11 constraint | `set(entry) == set(CONFIG_CATEGORY_KEYS)` | `tests/test_remediation_r11.py` |

Read `handoffs/HANDOFF-1_hf_discovery_metadata_proposal.md` (the proposal this
task implements, including its stated limitations) and the discovery code above.

### 3.2 Invariants

- No network in tests; the suite must pass with no tokens and no Hub access.
- Default (unconfigured) behaviour byte-identical to `53ca89b`.
- r11's config registries and the shipped `categories.yaml` unchanged.
- Unknown/missing metadata is **kept**, never silently dropped.

---

## 4. Current state

- Expected files: `gemma_dataset_harvester.py`, a new
  `tests/test_discovery_filter.py`, plus your report.
- Byte-identical: `categories.yaml`, `configs/`, all existing tests.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_discovery_filter.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "tests/test_discovery_filter.py,handoffs/,qa_qc/reports/"
```

Expected: baseline **934 passed / 1 skipped** + your new tests, 0 failed;
pyflakes 0; `--help` lists `--discovery-config`; probe sentinel exit 0; tree
audit PASS; CR = 0.

Prove E3 with a worktree: an unconfigured run on `53ca89b` vs your tree produces
identical candidate ids, order, and counters.

Optional live evidence (not a test): with the token present, show the real
candidate set for `electrical` before/after a `exclude_variants` + `modals:
["text"]` filter, and record how many MMLU variants it removes.

---

## 6. Firsthand requirements (QAQC will reproduce)

- E1: confirm tags are populated by the enriched call, and that the fallback
  path still returns candidates when expand is unsupported.
- E2: descriptor helper against `tags=None`, `["modality:text"]`, malformed
  entries, and a double with no `.tags`.
- E3: the byte-identical default path (worktree diff).
- **E4, especially keep-on-missing:** `camel-ai/physics`-shaped input (no
  modality, task `text-generation`) must survive `modals: ["text"]`; input with
  no tags at all must survive.
- E5: loud, bounded config errors.
- E6: scope — no edit to `categories.yaml`/`configs/`/r11 registries.

---

## 7. Return contract

Write `qa_qc/reports/HANDOFF-1_coder_notes.md` (UTF-8, LF), incrementally. End
both it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: HANDOFF-1 — HF discovery metadata + opt-in filter
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 53ca89b
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/HANDOFF-1_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  E1 "tags restored"             MET | UNMET — <evidence>
  E2 "descriptor helper"         MET | UNMET — <evidence>
  E3 "filter off by default"     MET | UNMET — <evidence>
  E4 "filter semantics"          MET | UNMET — <evidence>
  E5 "config validated loudly"   MET | UNMET — <evidence>
  E6 "scope"                     MET | UNMET — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<ids>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <...>
RISKS_FOR_AUDITOR:
  - <variant-rule definition, min_size bucket ordering, missing-metadata policy>
UNVERIFIED:
  - <claim — ASSERTED (not executed)>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 8. Fences

- Do **not** add keys to `CONFIG_*_KEYS` or edit `categories.yaml`/`configs/`
  (r11 pins them; the separate `--discovery-config` file is the approved shape).
- Do not change dedup, split, licence, provenance, or status-taxonomy behaviour.
- Do not add network calls to tests.
- Do not touch `tests/conftest.py` or `tests/test_remediation_p0p1_iter4.py`.
- No commit/stash/checkout. Scratch/worktrees under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\`.

If the `exclude_variants` rule cannot be defined precisely enough to test, STOP
and return NEEDS-DECISION with your proposed rule and its false-positive risk.
