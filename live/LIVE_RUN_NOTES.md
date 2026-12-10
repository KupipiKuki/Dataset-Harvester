# Live run notes

## 2026-11-29 — first smoke run (python, Gemma-4-31B Q4)

| Field | Value |
|---|---|
| Endpoint | `http://192.168.1.138:9931/v1` (llama.cpp router) |
| Model | `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL` (~11 tok/s; emits `reasoning_content`) |
| Command | `python gemma_dataset_harvester.py --config live/smoke_categories.yaml --timeout 240` |
| Preflight | **PASS** (config, `/models`, model listed, chat round-trip, `datasets`, paths, disk) |
| Result | exit 0; **9 checked, 2 harvested, 51 records (48 train / 3 eval), 130 quarantined, 2 license-blocked, 1 empty** |

Per-dataset outcome:

| Dataset | Status | Notes |
|---|---|---|
| `iamtarun/python_code_instructions_18k_alpaca` | HARVESTED | 50 saved, 8 quarantined |
| `jtatman/python-code-dataset-500k` | HARVESTED | 1 saved, 19 quarantined |
| `flytech/python-codes-25k` | HARVESTED_EMPTY | 103 quarantined — fenced code (finding 2) |
| `model-metadata/code_python_files` | LOAD_ERROR | re-eligible after backoff |
| `MatrixStudio/Codeforces-Python-Submissions` | GEMMA_ERROR | connect timeout (finding 1) |
| `angie-chen55/python-github-code` | GEMMA_ERROR | call timed out (finding 1) |
| `tomekkorbak/python-github-code` | GEMMA_ERROR | connect timeout (finding 1) |
| `codefuse-ai/CodeExercise-Python-27k` | LICENSE_BLOCKED | `cc-by-nc-sa-4.0` (expected) |
| `espejelomar/code_search_net_python_10000_examples` | LICENSE_BLOCKED | NC/ND excluded (expected) |

### Finding 1 — the endpoint went down mid-run

The three `GEMMA_ERROR` rows carry the transport error, not a model-output error:

- `angie-chen55/python-github-code`: `error_detail: "timed out"` (240 s per-call budget)
- `MatrixStudio/Codeforces-Python-Submissions`: `WinError 10060` (TCP connect failed)
- `tomekkorbak/python-github-code`: `WinError 10060`

Immediately after the run the endpoint was unreachable (`/health` timeout), and it
was still down on re-check. The harvester degraded correctly: the category
completed, the already-harvested datasets were committed, and the run exited 0.

Operational notes:

- `next_eligible_at` is set ~6 h out for those rows. **`GEMMA_ERROR` is not in
  `--recover`'s set** (that covers `YIELD_EXHAUSTED` / `ERROR_EXHAUSTED` /
  `EMPTY_DATASET` / `LICENSE_BLOCKED`). To retry sooner, delete those state rows
  (documented recovery lever) rather than waiting for the backoff.
- If the 31B stays the model of choice, use `--timeout 600` for the retry: the
  model emits reasoning before the answer and ~11 tok/s makes long schema calls
  slow, though the two `10060`s were connect failures, not generation timeouts.
- Check the router side for OOM/model reload/port loss before retrying.
  `unsloth/Inkling-2-Mini-GGUF:Q4_K_XL` is the alternative if the 31B is too heavy
  for this host.

### Finding 2 — fenced instruction data is quarantined

130 records were quarantined; **103 came from `flytech/python-codes-25k`**, and the
sampled `audit_failures` are all `SyntaxError: invalid syntax (<unknown>, line 1)`.
The records carry markdown fences in `full_code`:

```
```python
tasks = []
...
```
```

`python_ast_exec` executes the raw field, so the fence is a syntax error and the
dataset becomes `HARVESTED_EMPTY`. This is a **corpus-shape gap, not a transport
bug**: the verifier is doing its job, but the pipeline has no fence-stripping
normalization for instruction-style datasets.

Suggested future task (coder, not R-16): strip a single leading/trailing markdown
code fence before the AST/exec verifier (or add a configurable
`code_fence_policy`), with regression tests for ` ```python `, ` ``` `, and the
unfenced case. Decide whether to do this before the production run; it materially
affects yield from instruction datasets.

### What worked

Per-category budget (`max_chars 1200`), license gate (2 NC-SA blocked), manifest,
lockfile, staging/compaction, and 51 records landed with no crash. The failure
containment (GEMMA_ERROR per dataset, run continues) behaved exactly as designed.

## 2026-11-29 — retry after the endpoint recovered (31B, 900 s)

The four backoff rows were cleared from the smoke state DB (state rows only) and
the run repeated with `--timeout 900` once `/health` was green again. The preflight
and a JSON-mode schema call had both passed first.

**Result: exit 0; 9 checked, 4 skipped (settled rows), 3 harvested this run, 145
new records (135 train / 10 eval). Corpus now 196 records (183 train / 13 eval).**

| Dataset | Retry outcome |
|---|---|
| `MatrixStudio/Codeforces-Python-Submissions` | **HARVESTED** — 45 saved |
| `angie-chen55/python-github-code` | **HARVESTED** — 50 saved |
| `tomekkorbak/python-github-code` | **HARVESTED** — 50 saved |
| `model-metadata/code_python_files` | LOAD_ERROR — `No (supported) data files found` |

Reading:

- **Finding 1 is resolved as server availability, not model capability.** The same
  three datasets that failed with `WinError 10060`/timeout completed on the retry
  with the 31B at a 900 s budget. Keep `--timeout 600–900` on this host.
- `model-metadata/code_python_files` is a genuinely unusable repo (no supported
  data files). The `LOAD_ERROR` is correct and it will dead-letter normally.
- **Finding 2 is unchanged.** 130 quarantines remain, all fenced or invalid
  instruction code (`flytech` 103, `jtatman` 19, `iamtarun` 8);
  `flytech/python-codes-25k` stays `HARVESTED_EMPTY`. Fence stripping is the
  remaining production decision.


## 2026-11-30 - LIVE-1 fence re-run (0.9.0-live1, 31B, 900 s)

LIVE-1 is committed (`18b301d`): `normalize_row` now removes one wrapping
markdown fence before the raw-code slicing path, record construction and the
`python_ast` verifier (`_strip_code_fence`). This run measures the yield.

| Field | Value |
|---|---|
| Endpoint | `http://192.168.1.138:9931/v1` (llama.cpp router; `/health` green) |
| Model | `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL` |
| Preflight | **PASS** (config, `/models`, model listed, chat round-trip, `datasets` 5.2.0, paths, disk) |
| Command | `python gemma_dataset_harvester.py --config live/smoke_categories.yaml --timeout 900` |
| Version | `0.9.0-live1` |
| Result | exit 0; **9 checked, 6 skipped, 3 harvested, 51 new records (47 train / 4 eval), 51 duplicates skipped, 41 quarantined** |

Re-qualification: `HARVESTER_VERSION` is **not** an eligibility key
(`needs_harvest` keys on `(sha, last_modified)` + status). The three fence
rows were deleted explicitly (documented owner lever; state rows only):
`flytech/python-codes-25k`, `jtatman/python-code-dataset-500k`,
`iamtarun/python_code_instructions_18k_alpaca`. Deleting a row never deletes
staging: re-harvest re-stages the current version, and already-saved rows hit the
self-presence rewrite (51 duplicate skips, 0 new rows for `iamtarun`).

| Dataset | Before | After |
|---|---|---|
| `flytech/python-codes-25k` | `HARVESTED_EMPTY` - 0 saved / 103 q (103 scanned) | **`HARVESTED`** - 50 saved / **15 q** (65 scanned) |
| `jtatman/python-code-dataset-500k` | `HARVESTED` - 1 saved / 19 q (103 scanned, truncated) | `HARVESTED` - 2 saved / **18 q** (103 scanned, truncated) |
| `iamtarun/python_code_instructions_18k_alpaca` | `HARVESTED` - 50 saved / 8 q (60 scanned) | `HARVESTED` - 50 saved (self-presence) / 8 q (60 scanned) |
| `MatrixStudio/Codeforces-Python-Submissions` | `HARVESTED` - 45 saved / 0 q | skipped (settled) |
| `angie-chen55/python-github-code` | `HARVESTED` - 50 saved / 0 q | skipped (settled) |
| `tomekkorbak/python-github-code` | `HARVESTED` - 50 saved / 0 q | skipped (settled) |
| `codefuse-ai/CodeExercise-Python-27k` | `LICENSE_BLOCKED` | skipped (settled) |
| `espejelomar/code_search_net_python_10000_examples` | `LICENSE_BLOCKED` | skipped (settled) |
| `model-metadata/code_python_files` | `LOAD_ERROR` | skipped (backoff until 2026-11-30T05:17Z) |

Corpus: **196 -> 247 records (183/13 -> 230/17 train/eval)**.
Quarantine: **130 -> 41**. Fence attribution:

- **0** of the 41 quarantined records still carry a wrapping fence (checked at
  both ends of the first/last non-blank line). No corpus record starts with a
  fence, and no record from the three fence datasets contains a CR.
- The 89-record drop is **88 from `flytech` + 1 from `jtatman`**. Of the
  original "130 fenced" estimate, 89 were genuinely fence-wrapped; the other 41
  were already broken code, which the verifier is right to quarantine.
- `iamtarun`'s 8 were never fences: the sample is unindented code
  (`def contains_words(...):` followed by one-space indents). Its 8 are
  unchanged, which is correct.
- Remaining failures are genuine: `flytech` 11x "Is this intended to be part of
  the string?" (inner quoting bug), `jtatman` 9x `invalid syntax` line 1 +
  5x unterminated string. `jtatman` also stores prose-prefixed, unfenced code
  (`"Here is an example of a nested loop..."`) - outside the "one wrapping
  fence" contract.
- `MatrixStudio`'s 35 corpus records keep CR by design: an unfenced target is
  byte-identical (no newline normalization without a fence pair), so its hashes
  and split ownership do not move.

Reading: the fence defect is closed and the yield is material - `flytech` went
from empty to a full 50-record contribution, and the pipeline now judges the
code rather than the markdown. The residual lever is the deferred
`code_fence_policy` knob: prose preambles, loose/unbalanced fences and
whitespace-only bodies are out of scope for a single-pair strip. No further live
action is needed for LIVE-1.

## 2026-11-30 — LIVE-2 promoted production harvest (0.9.0-live1, 31B, 900 s)

First promoted run on `configs/production_categories.yaml` (top_k 20,
max 500/dataset). Preflight PASS. Scope per owner decision D-3:
`--category python`, then `--category power_systems`. Not java (unverified
freshness; `JAVA-1` gates it); QA categories deferred.

### Python — two passes

Pass 1: exit 0; 60 checked, 23 harvested, **9,396 new records (8,484 train /
912 eval)**, 2,712 quarantine events, 2,031 duplicates skipped, 6 rejected,
4 empty, 7 license-blocked, 6 load-error. The model server dropped late in the
run (HTTP 500 + `WinError 10060`), failing **14** datasets with `GEMMA_ERROR`.
Containment behaved: the category completed and the run exited 0.

Pass 2 (recovery): the 14 `GEMMA_ERROR` rows were deleted (documented lever;
`GEMMA_ERROR` is not in `--recover`), then the category re-ran. 42 settled rows
skipped; **10 harvested, 3,613 new records (3,243/370)**, 3,968 quarantine
events. No `GEMMA_ERROR` remains.

Final python state: 33 `HARVESTED`, 8 `HARVESTED_EMPTY`, 7 `LICENSE_BLOCKED`,
6 `REJECTED_BY_GEMMA`, 6 `LOAD_ERROR`. Corpus **13,009 records (11,727 train /
1,282 eval)**; quarantine queue **4,745** unique records.

### Power systems — a roster mismatch, not a pipeline defect

Pass 1: `datasets_checked: 0`. Root cause is the **query**, not the pipeline:
the Hub returns **zero** results for the phrase `"power systems grid"`.
`"power system"` returns 7, `"power grid"` 20, `"power systems"` 1.

Config fixed in both `categories.yaml` and `configs/production_categories.yaml`
(`power_systems: "power system"`; `electrical: "electrical engineering"` — the
latter query also returned 0). Pass 2: 4 checked, all rejected — the LLM
correctly saw numeric/grid time-series and repo metadata, not code or QA
(`Sheldon123z/power-system-datasets`, `Beifengdo/Power-System-Analysis`,
`airKlizz/system_metrics_power_usage`); 1 `LOAD_ERROR` needs `pdfplumber`.
**Zero records.** Hub search for this domain does not surface code corpora;
this is a roster/scope question (decision D-13), not a code defect.

### Findings

1. **Quarantine composition (python, 2,712 events).** 0 carry a *wrapping*
   fence — LIVE-1 holds at scale. **499** contain a fenced block *preceded by
   prose* (recoverable by extracting the first fenced block). **2,213** have no
   fence at all: prose-only or genuinely broken code, correctly quarantined.
   Proposal: `LIVE-3` (first-fenced-block extraction) with the usual cycle.
2. **`quarantined` counter vs queue depth.** 2,712 + 3,968 = 6,680 quarantine
   *events* across the two passes; the materialized `quarantine.jsonl` holds
   **4,745** unique records. Compaction dedups quarantine by
   `sha256(full_code)` (documented in `_compact_category`), so the per-dataset
   counter is an event count, not queue depth. Worth a manifest note (`DOC-2`).
3. **Zero-result discovery is silent.** A query that matches nothing produces
   `datasets_checked: 0`, `discovery_errors: []`, exit 0. Correct as "no data",
   but an operator-facing warning would have surfaced the power-systems query
   bug on the first run. Optional `LIVE-4`.
4. **Manifest scope is per run.** `harvest_manifest.json` covers the categories
   of the latest run only; the python evidence lives in this note and the state
   DB.
5. **Optional dependency.** `LOAD_ERROR ... install 'pdfplumber'` is a PDF
   dataset; the harvester degrades correctly.

Reading: the pipeline is production-ready for the verified python path —
13k records, leak-free splits, no `GEMMA_ERROR` left, 0/2,712 wrapped-fence
quarantines. The remaining yield lever is prose-prefixed code (`LIVE-3`), and
the remaining roster decision is power_systems (`D-13`).

## 2026-11-30 — LIVE-3 live re-run (0.9.0-live3, python only)

`LIVE-3` (commit `ac6efc2`) extracts the first fenced block when prose precedes
it. The six owning datasets were re-qualified (five `HARVESTED` rows deleted;
`jtatman/combined_coder_python` was already `HARVESTED_EMPTY`, count-capped), and
the python category re-ran. Exit 0; 60 checked, 47 settled, 6 harvested,
**753 new records (670 train / 83 eval)**.

| Measure | Before LIVE-3 | After | Delta |
|---|---|---|---|
| Corpus (python) | 13,009 (11,727 / 1,282) | **13,657 (12,302 / 1,355)** | **+648** |
| Quarantine queue | 4,745 | **4,539** | **−206** |
| Quarantine events with prose+fence | 691 | **69** | **−622** |
| Wrapping-fence quarantines | 0 | 0 | 0 |

Per owner:

| Dataset | Before | After |
|---|---|---|
| `jtatman/combined_coder_python` | `HARVESTED_EMPTY`, 0 saved / 225 q | **`HARVESTED`**, 70 / 19 q |
| `jtatman/python-code-dataset-500k` | `HARVESTED`, 11 / 225 q | `HARVESTED`, **500** (cap) / 18 q |
| `Programming-Language/codeagent-python` | `HARVESTED`, 52 / 214 q | `HARVESTED`, **140** / 34 q |
| `jean1/45k_python_code_chinese_instruction` | `HARVESTED`, 500 / 66 q | `HARVESTED`, 500 / **0 q** |
| `ananyarn/Algorithm_and_Python_Source_Code` | `HARVESTED`, 329 / 69 q | 329 / 68 q (the predicted ~1 drop) |
| `ronantakizawa/python-code-instructions-japanese` | `HARVESTED`, 359 / 90 q | 360 / 89 q |

Notes:

- The gains exceed the auditor's ~280-record estimate because the
  `HARVESTED_EMPTY` datasets (led by `jtatman/combined_coder_python`, whose 225
  quarantine events were not all in the 691-owner count) also recovered, and
  `jtatman/python-code-dataset-500k` filled to its 500 cap.
- `ananyarn` and `ronantakizawa` each lost one previously-harvested record: the
  auditor's real-corpus differential predicted exactly this class (2 stored
  records change to a body that fails parsing). Net corpus still +648; no
  corrupt record was harvested.
- Three datasets reached `YIELD_EXHAUSTED` (the zero-yield cap) and four remain
  `HARVESTED_EMPTY`; their residual records have no fence at all and are
  correctly quarantined.
- 69 prose+fence events remain in staging from datasets not re-qualified in this
  pass; a future re-qualification would recover them. 0 wrapping fences remain.

Reading: LIVE-3 is closed. The python corpus is **13,657 records** with a
**4,539**-record quarantine queue; the remaining yield work is the deferred
`code_fence_policy` (multi-line/docstring fences, whitespace bodies) and the
zero-result discovery warning (`LIVE-4`).

## 2026-11-30 — QA category passes (physics, chemistry, biology, electrical)

First promoted passes for the four science/QA categories, one category per run
(`--category <cat>`, `--timeout 900`), on `0.9.0-live6` after NEAR-2. All four
exited **0**; no discovery errors.

Each category uses a **passthrough** freshness verifier (`sympy_symbolic` /
`factual_qa`), the documented no-op, so **quarantine is 0 by construction** —
the schema gate (`REJECTED_BY_GEMMA`) and the license gate did the filtering.

| Category | Checked | Harvested | Rejected | License-blocked | Empty | Dup-only | Load-error | Corpus (train/eval) |
|---|---|---|---|---|---|---|---|---|
| physics | 60 | 13 | 10 | 5 | 0 | 0 | 32 | **4,519** (4,080 / 439) |
| chemistry | 60 | 17 | 10 | 3 | 0 | 0 | 30 | **4,292** (3,894 / 398) |
| biology | 60 | 17 | 5 | 3 | 1 | 0 | 34 | **3,745** (3,446 / 299) |
| electrical | 30 | 7 | 0 | 1 | 1 | 3 | 18 | **2,992** (2,713 / 279) |

Project corpus after these passes: **29,205 records** — python 13,657 + QA
15,548; the python quarantine queue stays at 4,539. `electrical` reported 4
cross-category duplicates skipped, so the global ledger is working across
categories.

### New finding — `LOAD_ERROR` is dominated by "Bad split" (92 datasets)

The loader requests `split="train"`. Across the four categories, **92 of 114
`LOAD_ERROR` rows** are `Bad split` (physics 24, chemistry 24, biology 29,
electrical 15): the dataset is readable but exposes a different split name (or a
config set). Smaller classes: "Config name is missing" (7), PDF (`pdfplumber`,
3), video (`torchcodec`, 1), one charmap decode error, one bad JSON, one cast
failure.

This is a **yield lever, not a transport bug**: the same fallback pattern that
worked for dataset versions (R-12 stream re-open) applies to split selection.
Proposal **LIVE-5**: on `Bad split`, retry the dataset with the first available
split (and, when configs are required, the first config), recording the chosen
split in the dataset entry; no status/taxonomy change. Estimated 0.5 dd; the
recovered datasets would be re-qualified by deleting their `LOAD_ERROR` rows.

Optional: install `pdfplumber` / `torchcodec` to unlock PDF/video datasets — a
deployment choice, not a code change.

Reading: the QA corpora are **unverified text** (passthrough freshness). They
are usable for language/QA specialists but must not be treated as
verifiable-answer data. The code path (python) retains the built-in AST check.

## 2026-11-30 — LIVE-5 re-qualification (0.9.0-live7)

The 121 `LOAD_ERROR` rows (114 QA + 6 python + 1 power_systems) were deleted and
the five configured categories re-ran, one per run, `--timeout 900`. All exited
**0**.

| Measure | Before | After |
|---|---|---|
| `LOAD_ERROR` rows | **121** | **23** |
| Corpus (all categories) | 29,205 | **30,237** (+1,032) |

Per category:

| Category | Corpus before → after | Harvested | Dup-only | Rejected | Load-error | Notes |
|---|---|---|---|---|---|---|
| python | 13,657 → **14,157** (+500) | 33 → 35 | 0 | 6 | 6 → 6 | 8 `HARVESTED_EMPTY` escalated to 7 `YIELD_EXHAUSTED`; quarantine 4,539 → 4,542 |
| physics | 4,519 → 4,519 (0) | 13 → 13 | 0 | 10 → 15 | 32 → **7** | recovered datasets were judged non-code/non-QA |
| chemistry | 4,292 → **4,304** (+12) | 17 → 20 | 0 → 22 | 10 | 30 → **5** | most recovered content already owned elsewhere |
| biology | 3,745 → **3,757** (+12) | 17 → 20 | 0 → 21 | 5 → 11 | 34 → **3** | one transient `GEMMA_ERROR` |
| electrical | 2,992 → **3,500** (+508) | 7 → 10 | 3 → 16 | 0 | 18 → **2** | |

Reading:

- **81% of the `LOAD_ERROR` population was recoverable** (98 of 121). The
  split/config fallback did its job; the remaining 23 are genuinely unusable —
  PDF-only (`pdfplumber`), video (`torchcodec`), no supported data files, or a
  cast/decode error. They are a deployment choice (optional decoders), not a code
  defect.
- **59 recovered datasets were `HARVESTED_DUP_ONLY`**: their content was already
  in the corpus via another dataset. That is the global dedup ledger working, not
  lost yield — the records were counted once.
- **11 recovered datasets became new `HARVESTED`** and added **1,032 records**
  (python +500, electrical +508, chemistry +12, biology +12; physics recovered
  only rejected/duplicate datasets).
- **9 harvested datasets used a non-`train` split** (python 1, chemistry 3,
  biology 3, electrical 2) — the recorded `schema_json.split` makes the choice
  auditable.
- Project corpus is now **30,237 records** across five categories (python 14,157;
  physics 4,519; chemistry 4,304; biology 3,757; electrical 3,500). Python
  quarantine queue: 4,542.

Reading: LIVE-5 is closed and the re-qualification is recorded. The corpus is
production-sized for the verified code path and the four QA categories. Remaining
work is the scheduled architectural/quality tasks (`SPLIT-1`, `NEAR-3`) and the
optional decoder deployment.

## 2026-12-08 — Kaggle pinned-read smoke (mirror of the HF smoke)

The Kaggle equivalent of the 2026-11-29 smoke: same category (`python`), same
limits (`top_k` 3, `max_samples_per_dataset` 50), same licence posture — but
**pinned** Kaggle reads instead of Hub search.

| Field | Value |
|---|---|
| Config | `live/smoke_categories_kaggle.yaml` + `live/smoke_kaggle_pins.yaml` |
| Endpoint / model | same as above |
| Command | `python gemma_dataset_harvester.py --config live/smoke_categories_kaggle.yaml --kaggle-config live/smoke_kaggle_pins.yaml --timeout 600` |
| Result | exit 0; **1 checked, 1 harvested, 50 records (45 train / 5 eval), 18 quarantined** |

Provenance sidecar (the part unique to Kaggle) is correct and complete:
`provider: kaggle`, `source_version: 2`, `source_file: train.csv`,
`source_checksum` (sha256 of the downloaded file), `source_url`,
`declared_license: other`, `revision_pinned_bulk: True` (so the export gate
accepts it), `schema: provenance.v2` (unbumped).

### Finding 3 — the timeout must be raised; the 60 s default fails the schema call

The first attempt used the default 60 s and recorded `GEMMA_ERROR: timed out`.
A single schema call measures **~35–60 s** (the 31B emits reasoning at ~11 tok/s),
so the default is unusable. `--timeout 600` works. This matches the 2026-11-29
recommendation ("use `--timeout 600` for the retry"). **There is no timeout key
in the config schema** — the budget is the CLI flag only.

### Finding 4 — Kaggle has no streaming API; a pinned file is downloaded whole

`KaggleSource.open_stream` downloads the pinned version+file into the kagglehub
cache before reading rows (there is no range/stream endpoint). Pinning a 1.9 GB
dataset therefore costs 1.9 GB per attempt, regardless of
`max_samples_per_dataset`. Choose small files for smokes.

### Finding 5 — kagglehub leaves a `N.complete` marker with no data file after a
### corrupted/duplicate download

Two datasets in the cache with **identical bytes but different handles**
(`thedevastator/glaive-python-code-qa-dataset` and
`prabhdeep123/pythonqa`, both 207,627,114 bytes) produced a download that
recorded `MD5 checksum mismatch` and left only a `1.complete` marker with no
`train.csv`. The harvester handled it correctly — a statused `LOAD_ERROR`, not a
crash — and clearing the cache entry lets a clean re-download succeed. Worth
knowing as a kagglehub behaviour, not a harvester defect.

### Finding 6 — schema-map verdicts are not reproducible on borderline data,
### and the dataset *name* biases them

The duplicate test pinned the same corpus twice under two handles. The same
bytes were **accepted** as `thedevastator/glaive-python-code-qa-dataset` and
**rejected** as `prabhdeep123/pythonqa` ("answers severely truncated; contains
non-Python content"). A controlled re-run with byte-identical rows and three
dataset names gave **accept / accept / reject** on the third
(`kaggle:some-neutral-name/qa`); one of the three flipped relative to the run
before it.

Reading: on borderline content (this corpus is genuine Stack-Overflow Q&A mixing
Python with Bash/AWS), the model's accept/reject is **unstable across calls** and
is nudged by the dataset id in the prompt. Two consequences:

- A harvested corpus depends on which handle the pin names, not only on the
  bytes — so **re-run verdicts are not comparable** for borderline datasets.
  Treat a single verdict as provisional; the quarantine/revise path and the
  `schema_json.reason` are the audit trail.
- The cross-provider duplicate path was **not exercised** by this pair, because
  the second handle was rejected before its rows were compared. A clean
  duplicate test needs an accepted second pin whose content overlaps an accepted
  first pin (same-category, same-schema), which this corpus could not provide in
  one pass.

### Cross-provider overlap, measured

The HF smoke corpus (288 distinct content hashes) and the Kaggle harvest (68)
share **0** hashes — Kaggle contributed unique content, not a mirror. The two
Kaggle handles, by contrast, are the same corpus (5,000/5,000 sampled rows
identical).
