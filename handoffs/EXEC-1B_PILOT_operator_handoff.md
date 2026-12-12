# Operator Handoff — `EXEC-1B PILOT` (post-commit, owner-reviewed)

> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester` (task committed `2970c55`, ledger `b1c39ea`)
> **Authority:** the binding pilot-first rail — owner acceptance 2026-12-12
> (cycle log OWNER DECISION + EXEC-1B entries); auditor PILOT_READINESS:
> "ready post-commit" (`qa_qc/reports/EXEC-1B_iter1_audit.md`).
> **Executor:** the owner, or the architect authorized by the owner to run
> against the owner's endpoint. **No production opt-in happens until this
> pilot is reviewed and the owner decides.**

---

## 1. Purpose

Measure the opt-in I/O-harness executor (`python_io_exec`) on the known
io_pairs source in a SCRATCH tree: pass rates, the conservative gate's
false-positive cost, timeouts, budget behavior, and the informational stats
surface. The shipped corpus carries 371 io_pairs records (all python,
MatrixStudio/Codeforces-Python-Submissions — EXEC-1A corrected census); the
pairs can be NOISY, so mismatches are legitimate fails, not defects.

## 2. Preconditions (check in order)

1. The owner's model server is up: `http://192.168.1.138:9931/v1`
   (llama.cpp router; model `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL`).
   If it dropped, restart it before proceeding — a mid-run drop is recoverable
   (idempotent re-run) but wastes the run.
2. Network access to huggingface.co (discovery + streaming).
3. `datasets` installed; ≥2 GB free disk (preflight checks).
4. Working tree at `2970c55` or later on `main`; the pilot config
   `live/pilot_exec1b_categories.yaml` present.
5. **Fence check:** the config's `output_dir`/`state_db` point ONLY at
   `./live_pilot_exec1b/` (gitignored scratch). Never edit them to production
   paths. Never write to the checkout's `harvested_datasets/` or
   `harvester_state.db`.

## 3. Commands (exact)

```powershell
# 1. Preflight — must print PREFLIGHT: PASS (one tiny chat call included)
python live/preflight.py --config live/pilot_exec1b_categories.yaml --chat

# 2. The pilot run — timeout 600 is REQUIRED (the 31B needs ~35-60 s/schema
#    call; the 60 s default fails it). Expect: one schema-map LLM call for the
#    Codeforces dataset (scratch DB = cold cache), then execution. Typical
#    wall time: minutes. Worst-case ceiling: 500 records x 10 s budget ~ 83 min
#    (coordinator-thread, opt-in only). Do not interrupt; if the server drops,
#    re-run the same command (version-stable skip semantics make it safe).
python gemma_dataset_harvester.py --config live/pilot_exec1b_categories.yaml --timeout 600

# 3. Export gate on the scratch corpus (provenance/licence/split verdicts)
python gemma_dataset_harvester.py --config live/pilot_exec1b_categories.yaml --export-check

# 4. Inventory
python gemma_dataset_harvester.py --config live/pilot_exec1b_categories.yaml --list-deadletters
Get-ChildItem live_pilot_exec1b -Recurse -File | Select-Object FullName, Length
```

Exit codes: 0 completed; 1 a category failed (inspect manifest/discovery
errors); 2 lock held (a previous run's lock — `--unlock` only if no run is
active). Troubleshooting levers: `live/README.md` §3.

## 4. What to measure (the review checklist)

Record each item with the actual numbers/paths in the pilot evidence note
(§5). The manifest is `live_pilot_exec1b/harvested_datasets/harvest_manifest.json`;
the per-dataset `schema_json` lives in the scratch state DB (`schema_json`
column) and sparsely on the manifest entry.

| # | Measurement | Where | Expectation / judgment |
|---|---|---|---|
| M1 | Run completed, statuses known | manifest, exit code | exit 0; no GEMMA_ERROR/LOAD_ERROR loop |
| M2 | `test_payload_census` | schema_json + manifest | io_pairs count > 0 for the Codeforces dataset; other candidates mostly absent (passthrough exercised) |
| M3 | `executed_test_stats` | schema_json + manifest | 7 keys, explicit zeros; `records_attempted` ≤ census io_pairs (duplicate-skipped rows never reach the verifier — the gap is expected, note it) |
| M4 | **Pass rate** | stats | `records_passed / records_attempted`; pair-level `pairs_matched / pairs_total`. No target number — this is the first measurement; noisy pairs fail legitimately |
| M5 | **Gate false-positive cost** | quarantine reasons | count `pre-gate:` reasons by class. WATCH LIST: `open` as a local name, `re.compile` (called or held in a variable). Sample 3-5 rejected programs and judge: legitimate rejection vs conservative-arm cost |
| M6 | Mismatch sample | quarantine reasons | sample 3-5 `io-exec: pair N output mismatch` records; confirm the pairs are genuinely noisy/wrong (expected) vs a harness normalization bug (a finding) |
| M7 | Timeouts / budget | stats `timeouts`, reasons | any record hitting the 10 s budget or 2 s pair timeout; note which programs (infinite loops are legitimate fails) |
| M8 | Hygiene | process/temp census | after the run: no orphan python children (`Get-Process python`), no leftover harness temp dirs; scratch tree contains only expected artifacts |
| M9 | Invariance | record inspection | records carry exactly the 7 legacy fields (no stats fields); taxonomy unchanged (no new statuses); SCHEMA_VERSION 11 |
| M10 | Export gate | `--export-check` report | accepted rows ALLOWED (provenance pinned); blocked/review entries explained |
| M11 | Wall time | console/manifest | actual vs the ~83 min ceiling; note the schema-call latency |
| M12 | Census↔stats consistency | M2 vs M3 | the attempted≤census relationship holds; stats absent for non-io candidates |

## 5. Evidence + decision gate

1. Write the pilot evidence note:
   `qa_qc/reports/EXEC-1B_PILOT_2026-12-12.md` (or the actual date) — the M1–M12
   numbers, the sampled quarantine reasons, the console log, and the manifest
   path. Keep the scratch tree for inspection until the decision is recorded.
2. **Owner decision (recorded in the cycle log):**
   - **(a) Approve production opt-in** — which categories, when (a separate
     owner-authorized run; the production config change is its own task);
   - **(b) Gate refinement first** — if M5 shows material conservative-arm
     cost (e.g. many good programs quarantined for `re.compile`), queue a
     refinement task BEFORE opt-in (the auditor's ruling: revisit at stage C
     only if the pilot shows material cost — this is that measurement);
   - **(c) Prioritize EXEC-1C** — if the residual-risk posture feels wrong in
     practice, strong isolation moves up the queue.
3. The architect appends the cycle-log entry (measurements + decision) and
   schedules the follow-up. **Nothing opts into production by default.**

## 6. Fences

- Scratch only (`./live_pilot_exec1b/`); never production paths; never commit
  the scratch corpus (gitignored).
- The executor is opt-in: this config is the ONLY place `python_io_exec` is
  enabled. Do not add it to `categories.yaml` or `configs/production_categories.yaml`.
- Residual risk stands as owner-accepted (blast-radius limitation, NOT a
  boundary): run on the owner's machine, review M5/M6 samples, keep the
  scratch tree until decided. The documented escape residuals (settrace
  route, hostile stdin, allowlist power, unreaped grandchildren) are stage-C
  targets, not pilot blockers.
- If anything looks like a HARNESS defect (M6 normalization bug, stats
  inconsistency, orphans, a gate escape NOT in the documented classes): STOP,
  preserve the scratch tree + evidence, and report to the architect — that is
  a new finding, not a pilot pass/fail judgment.
