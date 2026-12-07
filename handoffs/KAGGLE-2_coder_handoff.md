# Coder Handoff — `KAGGLE-2` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-06 by the orchestrator (auditor role)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `203c030`
> **Working tree at issue:** CLEAN

---

## 1. Your role

You are the **CODER**. Implement exactly this one task and its tests. QAQC and
the auditor follow; you do not grade your own work.

- Read §2 and §3 before editing.
- Do not weaken, delete, skip, or xfail existing tests.
- Do not commit. Leave the tree dirty.
- UTF-8/LF only (CR = 0); leave `tests/test_remediation_p0p1_iter4.py` untouched.

### Dependency approval (recorded)

The plan requires Kaggle **discovery** via the official client and **versioned
file access** via KaggleHub. Both are approved for this task as **optional**
dependencies:
- `kagglehub` (tested 1.0.3, installed in this environment; handles are
  `owner/dataset` or `owner/dataset/versions/<int>`, file paths must stay
  dataset-relative — `normalize_dataset_path` rejects `..`/absolute/drive).
- `kaggle` CLI/API client 2.x (discovery/metadata).

Requirements:
- **Guarded imports** (`try: import ... except ImportError`), module still
  imports with neither installed.
- Add them to `pyproject.toml` `[project.optional-dependencies]` as an **extra**
  (e.g. `kaggle = [...]`), NOT to `requirements.txt` (runtime-only file; see its
  header comment) — the same optional-extra pattern used for `dev`. Document the
  extra in your report. If you believe they must be core runtime deps, STOP and
  return `NEEDS-DECISION` (that is an auditor call, not yours).
- No import of either package at module top level in a way that breaks import
  when absent.

---

## 2. Objective

Implement **pinned Kaggle reads** as a second `DatasetSource` behind the seam
KAGGLE-1 built, with **no catalog search** in this task (bounded discovery is a
later, explicitly opt-in step). Kaggle datasets are named **explicitly** in
config, pinned to a specific version and file, so ingestion is deterministic and
reviewable.

### 2.1 Scope for THIS task (governance)

`KAGGLE_IMPLEMENTATION_PLAN.md` is a **living outline** (owner direction
2026-12-06), not a contract. This task implements plan step 2 for **pinned
reads only**:

- a Kaggle `DatasetSource` that resolves each configured `owner/dataset` to a
  **specific version and file** before ingestion, and streams its rows;
- provenance recording of provider, dataset id, version, file path, checksum,
  original URL, and the declared license or its absence;
- bounded, version-and-file-keyed download caching;
- authentication/access/format failures surfaced through the existing
  reporting/retry rules (per-dataset LOAD_ERROR-family statuses — do NOT add a
  new 12th status; the taxonomy is frozen; use the existing transient/terminal
  families and `schema_json` signals).

**Out of scope (do not build):** catalog search / `--search`-style discovery,
competition data, private datasets, notebook outputs, reconciliation against
Hugging Face (that is the next task), and any live network test.

### 2.2 Target design

1. **`KaggleSource`** implementing the `DatasetSource` protocol
   (`discover` / `open_stream` / `extract_license`; `provider = "kaggle"`).
   - `discover`: returns the configured, pinned candidates for the category —
     NOT a search. If config lists N pinned datasets, return N `(rank_source,
     info)` items (use `rank_source="config"` or similar stable tag). The
     `info` carries the resolved version, selected file, and declared license.
   - `open_stream`: ensure the pinned version+file is downloaded (cached under a
     bounded cache dir keyed by `owner/dataset` + version + file), open it, and
     yield row dicts (CSV/JSONL/Parquet). Must set `pin_report["pinned"] = True`
     ONLY when the exact configured version+file was used (truthful pin
     evidence, same discipline as HF).
   - `extract_license`: the declared license from discovery metadata, or `None`.
2. **Config surface** (minimal, additive, validated):
   - a per-category key (suggest `kaggle_datasets`) listing pinned entries, e.g.
     `[{dataset: "owner/name", version: 3, file: "data.csv"}, ...]`; and/or a
     harvester-level toggle. Because `validate_config` REJECTS unknown keys, you
     must add the new key(s) to `CONFIG_CATEGORY_KEYS` / `CONFIG_HARVESTER_KEYS`
     and validate their types/values with the existing error discipline
     (bounded messages, exact key paths). Choose the smallest surface that
     supports pinned reads; document it. HF profiles remain the default and
     unchanged.
   - Selection of the provider for a category: e.g. presence of
     `kaggle_datasets` selects `KaggleSource`; otherwise HF. Do NOT change the
     default for any existing category/config.
3. **Provenance**: extend `_write_staging_provenance` with ADDITIVE fields for
   non-HF sources (`provider`, `source_version`, `source_file`,
   `source_checksum`, `source_url`, `declared_license`). **Do not bump
   `PROVENANCE_SCHEMA_VERSION`** — the export gate compares `schema` equality
   (`gh:3234`) and tolerates extra keys, so additive fields are safe. Existing
   HF sidecars must be unchanged (no new keys for HF, so old sidecars and the
   gate behave identically). If you find a place the gate would choke on the new
   fields, STOP and report.
4. **Key identity**: call `qualified_dataset_key(source.provider, dataset_id)`
   before writing any non-HF dataset identity into state/staging/provenance, so
   a Kaggle `owner/dataset` cannot collide with an HF id. HF keeps the raw id.
   Also add the KAGGLE-1 carried item: make `qualified_dataset_key` **reject**
   an empty provider or one containing `:` with a loud `ValueError` (with a
   test). Keep HF passthrough byte-identical.

### 2.3 Acceptance criteria

- **B1. Pinned read works (fixture):** given a pinned `owner/dataset@version` +
  file, `KaggleSource` resolves that exact version and file, streams its rows
  through the existing pipeline, and yields harvested records — proven with a
  fake Kaggle client (no live network).
- **B2. Truthful pin evidence:** `open_stream` sets `pin_report["pinned"]=True`
  only when the configured version+file were the ones used; an unpinned/failed
  resolution reports `False` (and the existing export gate blocks unpinned
  provenance — verify it still does).
- **B3. Provenance:** a Kaggle harvest writes the additive provenance fields
  (provider, version, file, checksum, url, declared license or its absence);
  HF sidecars are byte-identical to pre-KAGGLE-2 (no new keys).
- **B4. Provider-qualified identity:** Kaggle ids are namespaced via
  `qualified_dataset_key`; an HF id and a Kaggle id that share a string do not
  collide in state; HF ids stay raw. (Includes the carried validation: empty/`:` provider raises.)
- **B5. Optional dependency:** module imports and the existing suite runs with
  `kagglehub`/`kaggle` absent; a missing dependency produces a clear per-dataset
  failure (existing status family), not a crash.
- **B6. Failures surfaced:** auth/access/format/failed-resolution map to
  existing transient/terminal statuses + `schema_json` signal; no new status
  code; Retry/backoff rules apply.
- **B7. Bounded cache:** downloads are cached by version+file; re-running the
  same version is idempotent; a newer version does not reuse the old file.
- **B8. No regression / no scope creep:** the full existing suite passes
  unchanged; HF default behavior identical; no catalog search; no live network
  in tests.

---

## 3. Binding context

### 3.1 Seams (at `203c030`)

| Concern | Symbol | Line |
|---|---|---|
| Provider protocol | `DatasetSource` | 5477 |
| HF impl | `HuggingFaceSource` | 5513 |
| Key helper | `qualified_dataset_key` | 5570 |
| Harvest entry | `harvest_category(..., source=None)` | 6078 / `source` at 6087 |
| Provenance write | `_write_staging_provenance` | 3113 |
| Provenance path | `_provenance_path` | 3103 |
| Export gate schema check | `gh:3234` and the gate (~7958) | — |
| Config keys | `CONFIG_HARVESTER_KEYS` 7268, `CONFIG_CATEGORY_KEYS` 7283 | — |
| Config validation | `validate_config` | 7329 |

Read `KAGGLE_IMPLEMENTATION_PLAN.md`, `handoffs/KAGGLE-1_coder_handoff.md` §2–§3,
and `tests/test_kaggle_source.py` (the seam's existing tests) first.

### 3.2 Invariants (hard)

- HF ids, ledgers, staging stems, and HF provenance remain byte-identical.
- The 11-status taxonomy is frozen; no 12th status. `TRUNCATED` stays a
  `schema_json` signal.
- `PROVENANCE_SCHEMA_VERSION` does not change; new fields are additive and
  non-HF only.
- Existing configs (the shipped `categories.yaml`, `configs/`) remain valid and
  harvest identically.

---

## 4. Current state

- Expected files: `gemma_dataset_harvester.py`, `pyproject.toml` (optional
  extra), a new test file (suggest `tests/test_kaggle_source_reads.py`), plus
  your report. If you must change `requirements.txt`, STOP and return
  `NEEDS-DECISION`.
- Byte-identical: everything else.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py tests/test_kaggle_source_reads.py
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,pyproject.toml,tests/test_kaggle_source.py,tests/test_kaggle_source_reads.py" --allow-untracked "handoffs/,qa_qc/reports/"
```

Expected: baseline 857 passed / 1 skipped plus your new tests, 0 failed;
pyflakes 0; `--help` ok; probe sentinel exit 0; tree audit PASS; EOL CR=0.

Then prove B5 by a scratch check: run the module import in a subprocess with a
`sys.meta_path` blocker for `kaggle`/`kagglehub` (a test should exist; also
show it in your notes).

---

## 6. Firsthand requirements (QAQC will reproduce)

- Confirm the pinned version+file resolved is exactly the configured one (fake
  client records the handle/version/path).
- Confirm `pin_report` truthfulness (pinned only when pinned).
- Confirm HF sidecars have no new keys (byte-compare a fixture sidecar before/after).
- Confirm the key helper rejects empty/`:` provider (carried item) and HF
  passthrough is byte-identical.
- Confirm absent-dependency path yields a statused failure, not a crash.
- Confirm cache idempotency and newer-version non-reuse.
- Attempt a **live** Kaggle pull ONLY if credentials exist; otherwise mark
  live as `NOT RUN (no Kaggle credentials)` — do not skip the fixture path.

---

## 7. Return contract

Write `qa_qc/reports/KAGGLE-2_coder_notes.md` (UTF-8, LF), incremental as you go.
End both it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-2 — Pinned Kaggle reads (second DatasetSource)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 203c030
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-2_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  B1 "<pinned read>"        MET | UNMET — <evidence>
  B2 "<truthful pin>"       MET | UNMET — <evidence>
  B3 "<provenance>"         MET | UNMET — <evidence>
  B4 "<qualified id>"       MET | UNMET — <evidence>
  B5 "<optional dep>"       MET | UNMET — <evidence>
  B6 "<failures surfaced>"  MET | UNMET — <evidence>
  B7 "<bounded cache>"      MET | UNMET — <evidence>
  B8 "<no regression>"      MET | UNMET — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<ids>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <...>
RISKS_FOR_AUDITOR:
  - <config-surface design choice, cache location, license-absence handling, live-not-run>
UNVERIFIED:
  - <claim — ASSERTED (not executed)>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 8. Fences

- Do not change HF ids, HF provenance, ledger keys, `SCHEMA_VERSION`,
  `PROVENANCE_SCHEMA_VERSION`, or the status taxonomy.
- Do not add `kagglehub`/`kaggle` to `requirements.txt`; use an optional extra in
  `pyproject.toml`.
- Do not implement catalog search or cross-provider reconciliation (later tasks).
- Do not run live network in tests; a live pull, if credentials exist, is
  evidence only, not a test.
- Do not touch `tests/conftest.py` or `tests/test_remediation_p0p1_iter4.py`.
- No commit/stash/checkout. Scratch/worktrees under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\`.

If KaggleHub/Kaggle APIs cannot support pinned file access as assumed (e.g. no
API for version+file resolution), STOP and return `NEEDS-DECISION` with the
evidence (API surface) rather than inventing a workaround.
