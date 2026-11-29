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

