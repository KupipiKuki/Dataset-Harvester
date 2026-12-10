# Coder Handoff — `KAGGLE-3` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-07 by the orchestrator (auditor role)
> **Repo:** `C:\Git\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `ef1dfbc`
> **Working tree at issue:** CLEAN

---

## 1. Your role

You are the **CODER**. Implement exactly this task and its tests. QAQC and the
auditor follow; you do not grade your own work.

- Read §2 and §3 before editing.
- Do not weaken, delete, skip, or xfail existing tests.
- Do not commit. Leave the tree dirty.
- UTF-8/LF only (CR = 0); leave `tests/test_remediation_p0p1_iter4.py` untouched.
- Kaggle credentials ARE available in this environment (`KAGGLE_API_TOKEN`);
  live pulls work. Do **not** put credentialed live calls in the test suite —
  tests stay offline with fakes. Live use is for your own smoke evidence only.

---

## 2. Objective

**Cross-provider duplicate attribution.** Kaggle rows already flow through the
existing dedup + export gate (KAGGLE-2 made them ingestible). What is missing is
**knowing where duplicates came from** — so a pilot can measure *unique Kaggle
yield vs Hugging Face* and prove a Kaggle mirror cannot inflate corpus yield.

This task changes **no dedup behaviour**. It adds attribution only.

### 2.1 Target design (decided; implement to this shape)

1. **Provider-of-id helper** — one canonical function, e.g.
   `provider_of_dataset_id(dataset_id: str) -> str`:
   - a `kaggle:`-prefixed id → `"kaggle"` (Kaggle ids are minted by
     `qualified_dataset_key(KAGGLE_PROVIDER, handle)`, `gh:5868`);
   - every other id → `"huggingface"` (HF ids are the raw hub id);
   - defensively: use the SAME provider parsing the qualified-key scheme uses
     (do not hard-code a second list of prefixes — if `qualified_dataset_key`
     grows a provider, this must follow).
   It is a pure function; unit-test it, including an id containing a colon that
   is NOT a provider prefix (e.g. `"weird:literal"` must resolve sanely — decide
   the rule and document it).

2. **Per-category duplicate attribution.** In `harvest_category`, where a
   duplicate is detected (`gh:7572` presence hit, `gh:7608` global-claim hit),
   the ORIGINAL owner's dataset id is already available
   (`presence["first_source_dataset"]` / `claim["first_source_dataset"]`). Use
   it to attribute the skipped row to the owner's provider.
   - Add a summary counter structure, e.g.
     `summary["duplicate_sources"] = {"huggingface": 0, "kaggle": 0, "<other>": 0}`
     or a bounded dict keyed by `provider_of_dataset_id(owner_id)`, counting
     SKIPPED duplicate rows per owning provider.
   - `duplicates_skipped` and `cross_category_duplicates` keep their EXACT
     current semantics and values — attribution is additional, never a
     re-count. (Existing tests must pass unchanged.)

3. **Per-dataset attribution where meaningful.** Each dataset entry already
   carries `duplicates_skipped` (its own skip count). Additionally, for a
   **Kaggle** dataset, record how many of ITS rows were skipped as duplicates of
   another provider's content, e.g. a bounded `duplicate_of_provider` tally on
   the dataset's schema_json payload or the manifest entry. Keep it a
   list/dict of bounded ints — never an unbounded field.

4. **Manifest surfacing.** The category summary already reaches the manifest.
   Ensure `duplicate_sources` is present and deterministic. Keys are provider
   names; values ints. Do not add a top-level manifest key — it rides the
   existing category summary (R-9 contract: manifest entries are a fixed key
   whitelist; if the summary already passes through, confirm it does).

### 2.2 Acceptance criteria

- **D1. No behaviour change.** Full existing suite passes unchanged. For any
  HF-only fixture, `duplicates_skipped`, `cross_category_duplicates`,
  `train_rows`, `eval_rows`, `datasets_dup_only`, staging files and the export
  gate are **byte-identical** to `ef1dfbc` (prove with a fixture diff, as
  KAGGLE-2 did for provenance).
- **D2. Provider attribution correct.** When a Kaggle dataset's rows duplicate
  content first owned by an HF dataset, the category summary attributes those
  skipped rows to `"huggingface"` (the OWNER's provider, not the reader's); and
  vice-versa (HF dataset rows duplicating Kaggle-owned content attribute to
  `"kaggle"`).
- **D3. Per-dataset attribution.** A Kaggle dataset that contributes 0 new rows
  because it mirrors HF records its duplicate-of-provider tally; a Kaggle
  dataset with unique rows records 0.
- **D4. Split integrity preserved.** Cross-provider duplicates never enter the
  corpus twice and never cross train/eval: the existing `content_index` split
  ownership still wins. Prove with a test that a Kaggle row duplicating an HF
  TRAIN row does not create an EVAL row (and vice-versa).
- **D5. Provider helper robust.** `provider_of_dataset_id` returns
  `"huggingface"` for raw hub ids, `"kaggle"` for `kaggle:` ids, and has a
  documented, tested rule for other colon-bearing ids. It must not raise on
  any string a legitimately stored `source_dataset` could hold (the state DB
  historically contains ids like `unknown`).
- **D6. Scope.** Only `gemma_dataset_harvester.py` + a new test file (+ your
  report) change. No schema bump, no ledger change, no sidecar schema change,
  no new status code.

---

## 3. Binding context

### 3.1 Seams (at `ef1dfbc`)

| Concern | Symbol | Line |
|---|---|---|
| Dedup — presence hit | `lookup_category_occurrence(...)` → `first_source_dataset` | 7572 / def 1609 |
| Dedup — global claim | `lookup_content(...)` → `first_source_dataset` | 7608 / def 1530 |
| Claim (first writer) | `claim_content(...)` | 1546 |
| Revise-path dup | same presence/claim idiom | 4848 / 4859 |
| Kaggle id minting | `qualified_dataset_key(KAGGLE_PROVIDER, handle)` | 5868 |
| Category summary dict | `harvest_category` summary | ~6850 |
| Per-dataset payload | `dup_count`, `schema_json` | ~8350 |
| Provider constants | `HF_PROVIDER`, `KAGGLE_PROVIDER` | — |

Read `KAGGLE_IMPLEMENTATION_PLAN.md` (living outline), `handoffs/KAGGLE-2_coder_handoff.md`
§2–§3, and `tests/test_kaggle_source_reads.py` (the KAGGLE-2 fixture style).

### 3.2 Invariants (hard)

- `duplicates_skipped` / `cross_category_duplicates` values and semantics are
  unchanged; attribution is additive.
- HF-only behaviour byte-identical to `ef1dfbc`.
- The 11-status taxonomy is frozen; no 12th status.
- No schema/ledger/sidecar/`PROVENANCE_SCHEMA_VERSION` change.
- Cross-provider duplicates never enter the corpus twice nor cross splits.

---

## 4. Current state

- Expected files: `gemma_dataset_harvester.py`, a new test file (suggest
  `tests/test_cross_provider_dedup.py`), plus your report.
- Byte-identical: everything else.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_cross_provider_dedup.py" --allow-untracked "handoffs/,qa_qc/reports/"
```

Expected: baseline **907 passed / 1 skipped** + your new tests, 0 failed;
pyflakes 0; `--help` ok; probe sentinel exit 0; tree audit PASS; CR=0.

Also prove D1: a small fixture harvested on `ef1dfbc` vs on your tree produces
identical `duplicates_skipped`/`train_rows`/`eval_rows` and staging bytes
(worktree comparison; scratch only).

Optionally (live evidence, NOT a test): using the real `KAGGLE_API_TOKEN` in this
environment, pull one pinned Kaggle dataset and one HF dataset with overlapping
content if you can find one cheaply, and record the observed
`duplicate_sources` in your notes. If no cheap overlap exists, say so — do not
force it.

---

## 6. Firsthand requirements (QAQC will reproduce)

- D1 fixture byte-identity vs `ef1dfbc`.
- D2 both directions (Kaggle-reads-HF-dup and HF-reads-Kaggle-dup attribution to
  the OWNER).
- D3 per-dataset tally for a zero-yield mirror.
- D4 split integrity (no cross-split leak, no double entry).
- D5 helper robustness incl. `unknown` and a non-provider colon id.
- Confirm `duplicates_skipped`/`cross_category_duplicates` unchanged numerically.

---

## 7. Return contract

Write `qa_qc/reports/KAGGLE-3_coder_notes.md` (UTF-8, LF), incremental. End both
it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 "no behaviour change"        MET | UNMET — <evidence>
  D2 "provider attribution"       MET | UNMET — <evidence>
  D3 "per-dataset attribution"    MET | UNMET — <evidence>
  D4 "split integrity preserved"  MET | UNMET — <evidence>
  D5 "provider helper robust"     MET | UNMET — <evidence>
  D6 "scope"                      MET | UNMET — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<ids>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <...>
RISKS_FOR_AUDITOR:
  - <attribution rule for odd ids, manifest placement, live-smoke result or not-run>
UNVERIFIED:
  - <claim — ASSERTED (not executed)>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 8. Fences

- Do not change dedup behaviour, counters' semantics, HF ids, ledgers, schema,
  `PROVENANCE_SCHEMA_VERSION`, or the status taxonomy.
- Do not add credentialed live calls to tests; tests stay offline.
- Do not touch `tests/conftest.py` or `tests/test_remediation_p0p1_iter4.py`.
- No commit/stash/checkout. Scratch/worktrees under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\`.

If the "owner provider" cannot be recovered from an existing row without a
schema change you consider necessary, STOP and return NEEDS-DECISION with the
smallest change you'd need.
