# EXEC-1B PILOT — evidence note + review (2026-12-12)

**Run:** owner-executed per `handoffs/EXEC-1B_PILOT_operator_handoff.md`;
architect-reviewed read-only against the scratch tree (`live_pilot_exec1b/`).
Review script: `qa_qc/reports/EXEC-1B_PILOT_review.py` (output captured below).
Task commit `2970c55`; pilot package `5efc45d`. Config:
`live/pilot_exec1b_categories.yaml` (scratch only; production untouched).

## M1–M12 measurements

| # | Item | Observed | Verdict |
|---|---|---|---|
| M1 | Run completed | exit 0, categories_failed 0, version 0.9.0-exec1b, schema 11, llm_timeout 600; 7 checked / 6 harvested / 1 REJECTED_BY_GEMMA (the synthetic variant); no GEMMA_ERROR/LOAD_ERROR loop; 7 cold-cache schema calls succeeded | PASS |
| M2 | Census | per-dataset `test_payload_census` present; Codeforces family all io_pairs (433/480/560/481/578); the mlfoundations processed variant = 16 spec / 0 io_pairs | PASS |
| M3 | Stats + consistency | `executed_test_stats` 7 keys explicit zeros; attempted ≤ census io_pairs on every dataset (433≤433, 255≤480, 247≤560, 63≤481, 552≤578); ABSENT for the spec-only dataset (sparse idiom correct) | PASS |
| M4 | Pass rates | original MatrixStudio: **204/433 = 47.1%** records, 9495/14235 = 66.7% pairs; f_z variant: **500/552 = 90.6%**, 96.7% pairs; "correct": 194/255 = 76.1%; emp variant: **2/63 = 3.2%**. The executor discriminates quality across variants — exactly the signal the CA needs | MEASURED |
| M5 | Gate FP cost | 40 pre-gate reasons / 334 quarantine records: 19 unparseable (legitimate), 5 direct open() (legitimate), 4+1 os (legitimate), 3+1 eval (legitimate), **3 `import time` + 1 operator + 1 array + 1 tkinter (allowlist gaps)**, **1 re.compile (watch-list hit)**, 0 open-as-local. Conservative-arm FP cost LOW; allowlist expansion candidates: time, operator, array | PASS (low FP) |
| M6 | Mismatch samples | "Color Stripe": expected `3 BACBABCB` got `3 ACBCABAB` etc. — pattern strongly suggests **any-valid-answer problems**: strict comparison is a LOWER BOUND, not a harness bug. No normalization defect observed (symmetric rstrip verified in the gate tests) | PASS (semantics noted) |
| M7 | Timeouts/budget | 64 timeouts (original dataset); reasons show budget exhaustion after N/M pairs (e.g. 187/271) and late-pair micro-timeouts (`timed out after 0.17s` = min(2.0, remaining) cascade) — legitimate v1 budget semantics; spawn overhead dominates | MEASURED |
| M8 | Hygiene | 0 orphan python processes; 0 leftover harness temp dirs post-run | PASS |
| M9 | Invariance | train records exactly the 7 legacy fields; quarantine adds only audit_failures (existing convention); user_version 11; no new statuses | PASS |
| M10 | Export gate | exit 3: all 6 datasets **REVIEW/LICENSE_MISSING** (1115 rows) — the Codeforces family declares no license; the gate correctly requires owner review (same class as the shipped release's 53 missing-license sources). Not a harness defect | GATE WORKING |
| M11 | Wall time | 13:15:01 → 14:18:00 ≈ **63 min** for ~1550 io attempts / ~50,587 pair executions ≈ 75 ms/pair — per-pair subprocess spawn is the cost driver; near the ceiling estimate | MEASURED |
| M12 | Census↔stats | consistent everywhere (M3); passthrough exercised (spec-only dataset: 16 saved, 0 quarantined, no stats key) | PASS |

Reason-class totals (per reason, records may carry several): mismatch 2023,
crash/exit-1 600 (legitimate runtime failures on specific inputs), pre-gate 40,
timeout/budget 11 + the per-pair micro-timeouts inside the 600; bounded-reason
suppression markers observed ("+40 more bounded reasons suppressed") — the
reason-cap discipline working. Quarantine view 334 unique records vs 451
quarantine events (dedup of duplicate content — expected).

**Discovery bonus finding:** top_k 3 surfaced **7 Codeforces-family datasets**
(mirrors/variants); 982 cross-dataset duplicates correctly attributed
(`duplicate_sources: huggingface 982`) — mirror inflation prevented, and the
variant quality spread (3.2%–90.6%) is now measurable evidence for source
selection.

## Findings (none are harness defects)

- **F1 — server model naming:** the endpoint now lists the model by its GGUF
  file path, not the `unsloth/...:Q4_K_XL` alias; preflight's /models name check
  FAILed while the chat endpoint accepted the alias (7/7 schema calls). Pilot
  config updated to the listed ID for reproducibility (this note's commit).
- **F2 — SyntaxWarning noise:** static `ast.parse` of payloads with invalid
  escape sequences (`"\*"`, `"\s"`) emits `<unknown>:N SyntaxWarning` — harmless
  (analysis, not execution) but noisy. Polish candidate: suppress SyntaxWarning
  around the static parse calls.
- **F3 — any-valid-answer lower bound:** strict pair comparison undercounts
  passes on problems admitting multiple correct outputs. Inherent to v1's
  documented semantics; the CA should treat min_test_pass_rate on such corpora
  as a lower bound. Special-judge handling is a future design question, not a fix.
- **F4 — spawn cost:** ~75 ms/pair; batching all pairs of a record into ONE
  child would cut the 63-min wall time dramatically. Refinement candidate.
- **F5 — allowlist gaps:** time/operator/array are common competitive-programming
  stdlib modules; 5 legitimate programs quarantined for them. Expansion
  candidate (with the gate's conservative posture unchanged).
- **F6 — license REVIEW:** the Codeforces family needs the owner's license
  decision before any export (private/internal posture as with the shipped 53).

## Decision gate (owner)

- **(a) Approve production opt-in** — after F5/F2 refinements (recommended
  first) and the F6 license review; which categories/when is the owner's call.
- **(b) Refine first** — queue EXEC-1B-REFINE: allowlist expansion (time,
  operator, array), SyntaxWarning suppression, optional pair-batching (F4).
  Small, cycle-run.
- **(c) Prioritize EXEC-1C** — no escape incident occurred in the pilot (all
  gate rejections were legitimate/documented classes); the residual posture
  stands as accepted. Stage C remains queued per the D→B→C program.

**Architect recommendation:** record the pilot as **PASS (measurement
complete)**; queue **(b) EXEC-1B-REFINE** (F2+F5, optionally F4) as the next
harvester task; the F6 license review and any production opt-in are owner
decisions; stage C stays queued. The trailing-newline lockstep and
LEVER-GUARD-1 remain queued before the CA wrapper.
