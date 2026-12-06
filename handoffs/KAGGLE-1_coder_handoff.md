# Coder Handoff — `KAGGLE-1` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-06 by the orchestrator (auditor role)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `31c21df`
> **Working tree at issue:** CLEAN

---

## 1. Your role

You are the **CODER**. Implement exactly this one task and its tests. You do not
verify your own work — an independent QAQC pass follows, then an auditor gate.

- Read sections 2 and 3 before editing.
- Scope discipline: change only what the task requires.
- Do not weaken, delete, skip, or xfail existing tests.
- **No new dependencies.** Kaggle deps arrive in KAGGLE-2, not here.
- Do not commit. Leave the tree dirty.
- Every file you touch: UTF-8, LF only (CR = 0).
- **Leave `tests/test_remediation_p0p1_iter4.py` byte-identical** (CRLF vs repo
  blob; any edit fails the byte-identity audit).

---

## 2. Objective

Introduce a **dataset-source provider boundary** and route the Hugging Face
(HF) path through it, with **zero behavioral drift** for every existing profile.

This is a refactor-with-tests task. No Kaggle network code, no catalog search,
no new runtime dependency. The goal is a seam that KAGGLE-2 (pinned Kaggle
reads) can implement without touching the harvest pipeline, and that can be
revised later for OpenML/Zenodo without a rewrite.

### 2.1 Target design (decided; implement to this shape, flag concerns)

1. **A small provider protocol / class** — call it `DatasetSource` (protocol) with
   a concrete `HuggingFaceSource`. It must cover exactly three responsibilities,
   which correspond to the three things the harvest loop already does with `api`
   and `dataset_loader`:
   - **discovery**: given a search query + config, return `(rank_source,
     ds_info-like)` candidates — today `fetch_top_datasets(...)` returns a
     `List[Tuple[str, Any]]`.
   - **metadata/open**: given an `ds_info-like`, open a stream — today the loop
     calls `_open_dataset_stream(loader, ds_id, split, config, revision, pin_report)`.
   - **license**: `_extract_dataset_license(ds_info)` (already a helper; the
     provider owns this call site).
2. **Plug `DatasetSource` into `harvest_category` as an explicit optional
   parameter** — `source: Optional[DatasetSource] = None`, defaulting to a
   module-level `HUGGINGFACE_SOURCE` (or constructed HF source) so every
   existing direct caller of `harvest_category` keeps working. `run()` passes
   the HF source explicitly. **Do not add a global registry.** The existing
   `api` / `dataset_loader` parameters stay and must keep working (tests inject
   them); the HF provider built by `harvest_category` should use those injected
   seams when supplied, or the defaults when not. See §3.2 for the exact
   compatibility contract.
3. **A provider-qualified key helper** — one canonical function (e.g.
   `qualified_dataset_key(provider: str, dataset_id: str) -> str`) that:
   - returns `dataset_id` **unchanged** for the `"huggingface"` provider (this is
     non-negotiable: existing state rows, all four ledgers, staging stems, and
     provenance sidecars key on the raw HF id);
   - returns a deterministic namespaced form for any other provider (proposed:
     `"<provider>:<dataset_id>"`, e.g. `"kaggle:owner/dataset"`).
   Every place that will need a provider-qualified identity later
   (`needs_harvest`, `record_result`, staging stem, provenance) continues to
   receive the raw id for HF; the helper is the single place the scheme lives.
   KAGGLE-2 will call it.
4. **Carry the provider on the plan item** — `_HarvestPlanItem` gains a
   `provider: str` field, defaulting to `"huggingface"`. It is recorded
   nowhere new in this task (no sidecar/DB schema change); it exists so
   KAGGLE-2 can write provenance without re-plumbing. If you find a clean,
   additive place to surface it in the category summary, do so and document it;
   otherwise leave it on the item only.

### 2.2 Acceptance criteria

- **A1. Boundary exists and is used.** A `DatasetSource` protocol and an
  `HuggingFaceSource` implementation exist; `harvest_category` obtains
  discovery, stream-open, and license through the source. The HF source
  delegates to the existing `fetch_top_datasets`, `_open_dataset_stream`, and
  `_extract_dataset_license` — it does not reimplement them.
- **A2. Zero behavioral drift.** The full existing suite passes unchanged. The
  outputs (staging files, manifest entries, state-DB rows, provenance sidecars)
  for an HF run must be unchanged. Existing direct callers that pass
  `api=`/`dataset_loader=` (the whole suite) must keep working with no edits.
- **A3. Key helper.** `qualified_dataset_key` exists, is unit-tested:
  HF ids are returned unchanged; a non-HF provider yields a namespaced key
  distinct from the raw id; the mapping is deterministic and injective for
  reasonable ids; the HF raw id is **not** prefixed.
- **A4. No Kaggle dependency needed.** The module imports with no Kaggle
  packages installed, and there is a test proving the provider machinery is
  constructed from injected seams / defaults without importing Kaggle.
- **A5. Scope.** Only the module and a new test file change (plus your report).
  No state-DB schema bump, no sidecar schema-version change, no ledger change.

---

## 3. Binding context

### 3.1 Where the seams are today (line refs at `31c21df`)

| Concern | Current symbol | Line |
|---|---|---|
| Harvest loop entry | `harvest_category(category, cat_cfg, global_cfg, api, state_db, dataset_loader=None, workers=None, llm_timeout=None)` | 5921 |
| Discovery call | `fetch_top_datasets(api, search_query, top_k, errors_out, workers)` | 6116 (call), 5308 (def) |
| Plan item | `_HarvestPlanItem.__slots__` | 5445 |
| Stream open | `_open_dataset_stream(loader, ds_id, split, config, revision, pin_report)` | 5659 (def), 5857 (preview call) |
| Preview worker | `_preview_fetch(loader, item)` | 5813 |
| License | `_extract_dataset_license(ds_info)` | 5066 |
| Bulk open | second `_open_dataset_stream` call in the row loop | ~6581 |
| Eligibility | `needs_harvest(dataset_id, category, sha, last_modified)` | 1348 |
| Record write | `record_result(...)`; `source_dataset` set in `normalize_row` | 1384 / 2657, 2680 |
| Staging identity | `_staging_stem(dataset_id)`, `_corpus_staging_path` | 3049 / 3063 |
| Provenance | `_provenance_path`, `_write_staging_provenance` | 3103 / 3113 |

### 3.2 Compatibility contract (critical)

- `harvest_category` keeps its exact signature **plus** a new trailing keyword
  `source=None`. Positional callers are unaffected.
- When `source is None`, `harvest_category` builds the HF source from its own
  `api`/`dataset_loader` arguments (falling back to the module defaults
  `HfApi`/`hf_load_dataset` exactly as today). A caller that passes neither
  `api` nor `source` must still get the same behavior (the current code takes
  `api` as required positional; preserve that — the source default is only
  consulted when `api` is provided as today, OR make `api` optional only if
  every existing call still works; prefer **not** changing `api`'s position).
- The suite injects `gh.HfApi`, `gh.hf_load_dataset`, and `gh.ask_gemma_schema_map`
  via `monkeypatch`. The HF source must consult the module globals at call
  time (not at import), or the tests break. Verify by running the suite.

### 3.3 The integrity invariant

"Preserve existing HF keys" is a **data-integrity** requirement, not a style
preference. If an HF id were suddenly namespaced, every existing
`harvested_datasets` row, `content_index`/`content_category` row,
`license_decisions`/`split_role_decisions`/`retired_sources`/`deferred_sources`
entry, staging stem, and provenance sidecar would silently orphan. The export
gate would then see "unknown" contributors. Treat any drift here as a hard
failure, and prove it with a test (A2/A3).

### 3.4 Governance note

`KAGGLE_IMPLEMENTATION_PLAN.md` is a **living outline**, not a contract. Where
its wording and the existing-data-preservation invariant disagree, the
invariant wins. If you believe the provider seam as specified is wrong for a
future source (OpenML/Zenodo), implement this task to the spec and record the
concern under `RISKS_FOR_AUDITOR`; do not pre-build the future.

---

## 4. Current state

- Expected files: `gemma_dataset_harvester.py`, a new
  `tests/test_kaggle_source.py` (or `tests/test_source_provider.py` — pick one
  and name it in your report), plus your report under `qa_qc/reports/`.
- Files that must remain byte-identical: everything else (the byte-identity
  audit checks every tracked file not in your change set).
- Probe mapping: none. This task is not tied to the 13 probe IDs.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"
```

Expected: **838 passed, 1 skipped** (existing) plus your new tests, 0 failed;
pyflakes exit 0; `--help` still works; probe sentinel exit 0; tree audit PASS.

Also verify:

- EOL CR = 0 on every touched file.
- `git status --porcelain` matches your change set.

---

## 6. Firsthand requirements (what QAQC will reproduce)

- Confirm the existing suite is untouched and green (A2).
- Confirm HF ids are byte-identical through staging/manifest/DB for a fixture run
  (QAQC will run a before/after comparison on a fixture config).
- Confirm the module imports with `kagglehub`/`kaggle` absent (A4) — QAQC will
  simulate by blocking the import.
- Confirm the qualified-key helper: HF passthrough, non-HF namespaced,
  injective, deterministic (A3).
- Confirm no schema/ledger/sidecar change (A5).

---

## 7. Return contract

Write `qa_qc/reports/KAGGLE-1_coder_notes.md` (UTF-8, LF). End both it and your
chat reply with:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  A1 "<boundary used>"         MET | UNMET — <evidence>
  A2 "<zero drift>"            MET | UNMET — <evidence>
  A3 "<key helper>"            MET | UNMET — <evidence>
  A4 "<no kaggle dep>"         MET | UNMET — <evidence>
  A5 "<scope>"                 MET | UNMET — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<test ids>
APPROACH:
  <3-6 sentences: seam -> wiring -> invariant preservation>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise; future-source concerns; any API-signature judgment>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 8. Fences

- Do **not** change HF dataset ids, ledger keys, sidecar schema version,
  `SCHEMA_VERSION`, or the record schema.
- Do **not** add `kagglehub`/`kaggle` imports or dependencies.
- Do **not** touch `tests/test_remediation_p0p1_iter4.py`.
- Do **not** edit `tests/conftest.py`, other tests' files (except your new one),
  `configs/`, `categories.yaml`, or docs.
- Do not run live network harvests.
- Do not `git commit`, `git stash`, or `git checkout` the working tree.
- Falsification worktrees (if you use any) under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\`.

If the design cannot meet A2 without a source change you believe is out of scope,
return `BLOCKED` with the exact reason and the smallest additional change you'd need.
