# Live-run runbook

The test suite uses doubles; this is the path to a real Hub + real local-model
run. Do it in two stages: a **smoke** run (one small category, scratch output),
then a **promoted** run (real config) only after the smoke run is clean.

## 0. Prerequisites

- The local model server is up and OpenAI-compatible at the `local_llm.base_url`
  in the config (the current endpoint is the llama.cpp router at
  `http://192.168.1.138:9931/v1`).
- The configured model is available (`unsloth/gemma-4-31B-it-GGUF:Q4_K_XL` unless
  you change it; the router also offers `unsloth/Inkling-2-Mini-GGUF:Q4_K_XL`).
- `datasets` is installed (`python -m pip install "datasets>=2.19.0"`).
- Enough disk: the preflight requires 2 GB free by default.

## 1. Preflight (no harvest, no corpus writes)

```powershell
python live/preflight.py --config live/smoke_categories.yaml --chat
```

It checks, one line each: config parse and required keys; the `/models`
endpoint; that the configured model is listed; one tiny chat completion;
`datasets` import; output/state paths; free disk; and prints the license policy
and each category's `seq_len -> max_chars`. Exit 0 means the live path is
plumbing-ready. Fix any `FAIL` before proceeding; `INFO` lines are not blockers.

If the endpoint is not up, the failure is `http ... unreachable` — that is the
server, not the harvester.

## 2. Smoke run

```powershell
python gemma_dataset_harvester.py --config live/smoke_categories.yaml
```

Small by design: `top_k: 3`, `max_samples_per_dataset: 50`, one category,
outputs under `live_smoke/`. Watch the console for:

- discovery (`Completed '<category>'` with a summary dict),
- per-dataset status changes (no `GEMMA_ERROR` storm),
- a manifest written at `live_smoke/harvested_datasets/harvest_manifest.json`.

Then inspect:

```powershell
# what the state DB decided, per dataset
python gemma_dataset_harvester.py --config live/smoke_categories.yaml --list-deadletters

# the corpus that landed
Get-ChildItem live_smoke/harvested_datasets -Recurse -File |
  Select-Object FullName, Length
```

Success for a smoke run is **not** "many records". It is: the run finishes, each
dataset reaches a known status, at least one record lands, the manifest covers
the category, and no `GEMMA_ERROR`/`LOAD_ERROR` loop appears. A tiny corpus is a
pass.

## 3. If something goes wrong

| Symptom | Lever |
|---|---|
| A crashed run left a lock | `python gemma_dataset_harvester.py --config ... --unlock` |
| A dataset is stuck in a dead-letter status | `--recover <dataset_id> --category <cat>` |
| A cached schema verdict is wrong | `--clear-schema-cache --category <cat>` (or `--dataset`) |
| You want a fresh LLM verdict without clearing | `--no-schema-cache` |
| Start over cleanly | delete `live_smoke/` and re-run |

`--recover` deletes state rows only; it never deletes staging. `--list-deadletters`
is read-only.

## 4. Promote to a real run

Only after the smoke run is clean. The production profile is
`configs/production_categories.yaml` (owner decisions 2026-11-29/30): code
categories (python, java) get `seq_len: 300` → **1200 chars**; the four QA
categories stay at `seq_len: 256` → **1024 chars**. The shipped
`categories.yaml` remains at 256/1024 so the R-11 disclosure pin stays true — the
profile is a separate file and must be kept in sync if the template changes.

Two deliberate profile differences: `power_systems` is **excluded** (Hub search
returns numeric/grid data, not code — D-13), and `java` must not be run until
`JAVA-1` adds a built-in freshness check (D-2).

1. Run the preflight against the production config (drop `--chat` if you want
   zero model calls at preflight):

   ```powershell
   python live/preflight.py --config configs/production_categories.yaml
   ```

2. Run one category first, then inspect, then the rest:

   ```powershell
   python gemma_dataset_harvester.py --config configs/production_categories.yaml --category python
   ```

3. Check the manifest and the state DB as in §2, then run the remaining
   categories.

## 5. What the smoke run cannot prove

- CI on a remote: **done** — `origin/main` is
  `https://github.com/KupipiKuki/Dataset-Harvester`; the first push and the docs
  commit are both green (`CI_ACTIVATION.md`).
- The real `dataset_freshness_auditor`: not installed; the two-world battery uses
  a stub.
- Long-run throughput and streaming stability: one small run is a start, not a
  benchmark. The promoted run is `LIVE-2` (`COMPLETION_SUBPLAN.md`).
- The intermittent R-14 speed slow mode: **closed for monitoring** (3/3 local
  samples at 3.19-3.28x plus CI best-of-3 green); unrelated to the live path.
- **Java is not freshness-checked without the external package.** Both shipped
  configs list `java` with `verifier: java_static`, which passes as fresh when
  `dataset_freshness_auditor` is absent. `LIVE-2` excludes java; a built-in Java
  check (`JAVA-1`) is required before adding it. Do not run an all-category
  production config until then.
