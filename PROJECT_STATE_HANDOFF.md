# Project State & Handoff — Gemma Local Dataset Harvester

> **Superseded — historical record (2026-12-11).** This document is the 2026-11-29 state record; its figures (6,440-line module, schema v6, 677 tests) are stale against the current tree. The current state record is [`docs/PROJECT_STATE_HANDOFF_2026-12-10.md`](docs/PROJECT_STATE_HANDOFF_2026-12-10.md), carrying dated **errata of 2026-12-11** (its §12) from the independent architect review (`qa_qc/reports/HANDOFF-2026-12-10_architect_review.md`). Banner added under ERRATUM-1; no other line of this document was changed.

**December 5, 2026 update — project closeout.** `R-2026-12-05` is complete for the approved private/internal release with **29,337 rows across 90 sources and 5 categories**. The export gate exited 0 with zero blocked contributors and zero view failures. The release records 9 retirements and 5 deferrals. The verified package (ZIP `ddd286b7…`) is published to `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\R-2026-12-05\`. The prior promotion hold, both hardening tasks, and the comment cleanup are closed. The owner confirmed that the three requalified sources are eligible for admission and their 1,310 eligible rows may be used as needed in a future generation. Check biology evaluation coverage when building that generation. The snapshot and roadmap below are the historical November 29 record. [Publication record](qa_qc/reports/PUBLICATION_RECORD_2026-12-05.md) · [Completeness review](qa_qc/reports/PROJECT_COMPLETENESS_REVIEW_2026-12-05.md) · [Outstanding items](qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md)

| Field | Value |
|---|---|
| Document date | 2026-11-29 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Branch | `main`, tracking `origin` — `https://github.com/KupipiKuki/Dataset-Harvester` (public, Apache-2.0; CI active, see `CI_ACTIVATION.md`) |
| HEAD | **`9184832`** + this docs commit — LIVE-1/2/3/4, DOC-1/2, CI-1, META-1, TEST-1, NEAR-1/2 closed; remote/CI active |
| Plan | **`COMPLETION_SUBPLAN.md`** — all decisions adopted; remaining: `SPLIT-1` (next session), `NEAR-3`, four QA passes |
| CI | **green on push** — latest run `46356554924`: lint + test (3.11/3.13/3.14) + speed all success |
| Working tree | clean except `qwen-filesystem-mcp-reference.md` (owner file, untracked) |
| Module | `gemma_dataset_harvester.py`, 6,440 lines, `HARVESTER_VERSION = "0.9.0-live7"`, `SCHEMA_VERSION = 6` |
| Tests | **677 passed, 1 skipped** (3.14); 676/2 on 3.11 |
| Probes | **0/13 confirmed**; `--expect-fixed` exits 0 |
| Bands | P0 ✅ · P1 ✅ · P2 ✅ · P3 ✅ · A-1 ✅ · **LIVE-1…4 ✅** · **NEAR-2 ✅** — audit backlog closed; live defects and the formatting near-dup class closed |
| Cycle transport | **in-harness rig restored** (`.opencode/`); portable handoffs remain canonical. Coder `opencode-go/glm-5.3-flash` · QAQC `opencode-go/minimax-m3.1-flash` · Auditor `opencode-go/qwen3.8-flash` |

> **State:** R-16 was committed (`12e46db`) and the cycle closed (`e1f3c40`).
> **LIVE-1 is closed** (`18b301d`; QAQC PASS, auditor APPROVE, 0 required
> changes) and its live re-run is recorded (`1d26399`): quarantine **130 → 41**,
> corpus **196 → 247**, and `flytech/python-codes-25k` is now `HARVESTED`
> (50 records). No open defect is known; what remains is owner decisions and
> deferred optional work (§8).

---

## 0. Session resume (fresh session, 2026-11-30)

**Read this first.** Then `LIVE_WORK_PLAN.md` (LIVE-1 row marked DONE) and
`live/LIVE_RUN_NOTES.md`.

1. **Verify the baseline**

   ```powershell
   git log -1 --oneline
   git status --porcelain
   python -m pytest tests -q                       # expect 677 passed, 1 skipped
   python qa_qc/probe_findings.py --expect-fixed   # expect exit 0
   ```

2. **The audit backlog is closed; the post-closure plan is `COMPLETION_SUBPLAN.md`.**
   All 12 owner decisions were adopted 2026-11-30 (§3.1). Remaining work, in
   order: Wave 0 (`DOC-1`, `CI-1`), Wave 1 (`META-1`), Wave 2 (`LIVE-2`
   production harvest: python then power_systems), Wave 3 (`NEAR-1`, then
   `SPLIT-1`), Wave 4 (`TEST-1`, `HYG-1`). Java is excluded from `LIVE-2`; a
   built-in Java check (`JAVA-1`) is the entry condition for ever adding the java
   category. New live findings get a row in `LIVE_WORK_PLAN.md` and a
   `handoffs/<ID>_coder_handoff.md`; run the cycle (coder GLM-5.3-Flash → QAQC
   MiniMax M3.1 Flash → auditor Qwen3.8 Flash; orchestrator commits only on
   APPROVE).

3. **Live endpoint (owner's server)**
   - `http://192.168.1.138:9931/v1`, model
     `unsloth/gemma-4-31B-it-GGUF:Q4_K_XL` (~11 tok/s; reasons before answering).
   - `python live/preflight.py --config live/smoke_categories.yaml --chat` must print
     `PREFLIGHT: PASS`.
   - The server dropped once mid-run; use `--timeout 600–900` and check `/health`
     before a run.

4. **Re-qualifying a fence-era or error row:** `HARVESTER_VERSION` is **not** an
   eligibility key. `HARVESTED` rows are version-stable and need
   `--recover <dataset_id>` / a DELETEd state row; `HARVESTED_EMPTY` is
   COUNT-CAPPED and already re-eligible. Deleting a state row never deletes
   staging; re-harvest re-stages and the self-presence rewrite preserves the corpus.

**Open items:** **`SPLIT-1`** (module split, next dedicated session),
**`NEAR-3`** (approximate ownership for the 60 token-differing pairs), the
external auditor package (stub kept), the R-14 speed residual (closed for
monitoring), the future `code_fence_policy` knob (prose preambles / loose
fences / docstring fences), and the 23 residual `LOAD_ERROR` rows (optional
`pdfplumber`/`torchcodec` decoders). The git remote and CI are **activated**
(`origin/main`, green on push). None block a run.

**Corpus (local, `harvested_datasets/` + `harvester_state.db`):** 30,237 records
across five categories — python 14,157, physics 4,519, chemistry 4,304,
biology 3,757, electrical 3,500. Python quarantine queue 4,542. `power_systems`
is empty by decision (D-13); java is gated (`JAVA-1`).

**Do not:** edit source/tests/probes as the orchestrator; weaken tests; change the
speed test/threshold/`_SIM_LLM_MS`; commit `live_smoke/` or `harvester_state.db`.

### How to use the rest of this document

§1–§3 = where the project is. §6 = cycle status (complete). §7 = risk register.
§8 = resolved owner decisions. §9 = operating manual (rig + handoffs).

---

## 1. Executive summary

The harvester was audited on 2026-11-27 (`AUDIT_REPORT.md`: 24 findings — 4 Critical, 6 High, 6 Medium, 8 Low) and has since been remediated through a coder→QAQC→auditor cycle with three independent model families. **Every defect the audit could empirically demonstrate is now fixed and regression-pinned.** The probe script, which confirmed 13/13 defects at baseline, now reports **0/13**, and the same file is byte-stable as a regression sentinel (`--expect-fixed`).

What exists now, end-to-end:

- **Discovery** with per-rank-source error capture, a loud all-fail abort, and parallel rank-source/preview/schema-map phases (`--workers`, `--timeout`).
- **Versioned, atomic staging + compaction** with per-record `sha`/`harvested_at`, superseded-version purge, and version-stable skip semantics.
- **Leak-free splits** by content hash (header-independent), with a cross-category dedup ledger.
- **License capture and a pre-LLM allowlist gate** (`LICENSE_BLOCKED`), with the owner-mandated narrowed default (NC/ND excluded).
- **AST-based freshness auditing** (decorator-inclusive, async-aware, tokenizer-exact line model) with a unified `DEPRECATED_SYMBOLS` source of truth.
- **A revision stage** (`--revise`): quarantine is a drained work queue — deterministic codemods → re-audit → reintegration as fresh content, with `revision_log` provenance and `revised.jsonl`.
- **A retry/backoff/dead-letter state machine** (11-status frozen taxonomy) with a shared consecutive-failure streak.
- **A hardened `run()`**: schema-validated config, per-category isolation, atomically rewritten incremental manifest with per-dataset entries, counters, and retention/scan semantics notes.
- **A schema-map cache** keyed by column fingerprint + category (skips the LLM when columns are unchanged).
- **R-16 ops baseline** (committed `12e46db`): packaging (`pyproject.toml`), CI workflow, logging migration, `ensure_ascii=False` paired with newline-exact readers, run lockfile (exit code 2), `.tmp` sweep, operator recovery CLI (`--recover`, `--clear-schema-cache`, `--no-schema-cache`, `--list-deadletters`, `--unlock`), probe sentinel, and the carried precision fixes.
- **LIVE-1 fence normalization** (committed `18b301d`): `normalize_row` strips exactly one wrapping markdown fence (optional language tag; blanks outside the pair ignored; byte-identical when unfenced; CRLF→LF only on strip) before the raw-code slicer, record construction, and the `python_ast` verifier. Live effect: quarantine 130 → 41, corpus 196 → 247, `flytech/python-codes-25k` `HARVESTED_EMPTY` → `HARVESTED`.
- **NEAR-2 canonical split ownership** (committed `002177d`, schema v6; fix `7970e19`): a tokenize-based canonical key ignores comments/whitespace/indentation but preserves string and token content; a global `canonical_owner` table routes each record's split through its first-seen owner. Formatting near-duplicate leaks 9 → 0, no record loss. Keys are **per-interpreter** (PEP 701 f-strings: 253 records / ~1.85% key differently on 3.11 vs 3.14; the production runtime is 3.14 and the DB is environment-local). The 60 token-differing residual is scheduled as NEAR-3.
- **LIVE-5 split/config fallback** (committed `9184832`): one opener owns every stream open and falls back to the first available split and/or config (config-aware, ≤3 opens), recording the choice in `schema_json`. Live re-qualification: `LOAD_ERROR` **121 → 23** (81% recovered), corpus **29,205 → 30,237 (+1,032)**.

**Remaining work: none required.** R-16 (`12e46db`) and the A-1 addendum (`e1f3c40`) discharged the remediation mandate; LIVE-1 (`18b301d`) closed the first live defect and its re-run is recorded (`1d26399`). What remains is the owner-decision list (§8) and optional deferred work (§0).

---

## 2. Verification snapshot

Run these from the repo root. Expected values are what the current tree produces.

```powershell
# 1. Full suite
python -m pytest tests -q
# → 677 passed, 1 skipped
#   STATUS (2026-11-30): the bimodality did not reproduce after R-16.
#   3/3 local samples at 3.19-3.28x and CI best-of-3 green (run 46328096542).
#   Closed with monitoring per COMPLETION_SUBPLAN D-7; the test, the 3.0
#   threshold and _SIM_LLM_MS stay untouched. History: base c652532
#   3.10/3.10/3.07; R-16 tree 3/8 samples at 2.28-2.99x. See §7 #13.

# 2. Lint (the CI-gated scope — NOT all of qa_qc/, whose historical
#    artifact scripts carry unused imports by design)
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
# → exit 0

# 3. Probe sentinel (the only CI-safe probe mode)
python qa_qc/probe_findings.py --expect-fixed
# → PROBES COMPLETE: 0/13 suspected defects confirmed.
#   SENTINEL: all probes fixed (0 confirmed) - exit 0

# 4. Default probe mode (audit-era semantics — NEVER gate on this)
python qa_qc/probe_findings.py
# → 0/13, exit 1 (expected once defects are fixed)

# 5. CLI surface
python gemma_dataset_harvester.py --help

# 6. CI (remote: origin/main, public)
#    First push run 46328096542: lint + test (3.11/3.13/3.14) + speed all green.
#    https://github.com/KupipiKuki/Dataset-Harvester/actions
```

Coverage was **99%** at R-14 and re-measured **99%** at the R-16 gate (1666 statements / 22 missed). Re-measure with:

```powershell
python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q
python -m coverage report -m
```

> ⚠️ Line-ending discipline is a standing gate: all modified text files currently have **CR = 0**. The coder agent has twice silently flipped LF files to CRLF on Windows (R-11 harness record). If you touch files, re-check `CR == 0` and `git diff --numstat` scale.

---

## 3. Repository & working-tree state

### 3.1 Commit chain

| Commit | Task | Note |
|---|---|---|
| `0a9b8c6` | baseline | pre-remediation; 3 tests; probes 13/13 |
| `e606b43` | R-1 | `parse_schema_map` choke point |
| `1831c91` | R-3 | zero-yield guard / `HARVESTED_EMPTY` / `YIELD_EXHAUSTED` |
| `2927d05` | R-4 | content-hash split ownership + cross-category ledger |
| `9dd7bb2` | R-2 | versioned staging + atomic compaction — **P0 closed** |
| `47a5e98` | plan | `REMEDIATION_PLAN.md` |
| `6b5a897` | R-5 | retry/backoff state machine, `ERROR_EXHAUSTED`, `HARVESTED_DUP_ONLY` |
| `5908aac` | R-7 | AST freshness detection, unified `DEPRECATED_SYMBOLS`, strategy seam |
| `731d7de` | config | user roster swap to `opencode-go` |
| `5a2c295` | R-8 | license capture + allowlist gate, `LICENSE_BLOCKED`, schema v4 |
| `a617432` | R-9 | hardened `run()`/`main()`, validation, incremental manifest, counters |
| `4ca534c` | MICRO-1 | narrow default license allowlist (exclude NC/ND) — owner ruling |
| `1fc57b5` | R-6 | revision stage — **P1 closed** |
| `8b48442` | R-10 | slicer decorators/async/tokenizer-exact rows — **probe tally 0/13** |
| `2902a06` | R-12 | discovery errors, stream re-open, `rows_scanned`/`truncated` |
| `053c96b` | R-13 | schema-map cache (column fingerprint), schema v5 |
| `0c3b654` | R-11 | `seq_len→max_chars`, verifier→freshness wiring, full-schema validator |
| `2ce1cf4` | R-15 | test expansion, injectable auditor flag, hub-1.33 doubles — coverage 99% |
| `c652532` | R-14 | parallel discovery/schema-mapping — **P2 closed** |
| `12e46db` | R-16 | repo/CI/ops baseline — **P3 closed, mandate discharged** |
| `e1f3c40` | A-1 | audit-closure addendum |
| `18b301d` | LIVE-1 | fence stripping before verification — first live defect closed |
| `1d26399` | live | LIVE-1 re-run recorded (quarantine 130→41, corpus 196→247) |
| `7793cfa` | remote | adopt `main` as the default branch; keep the Apache-2.0 `LICENSE` from the initial commit; push to GitHub |

### 3.2 Historical: the R-16 delivery (committed in `12e46db`)

Tracked changes at the R-16 gate (`git diff --stat`, 1,165 insertions / 208 deletions):

| File | Δ | Content |
|---|---|---|
| `gemma_dataset_harvester.py` | +918/−154 | logging migration, lockfile, recovery CLI, `ensure_ascii=False` + newline-exact readers, `.tmp` sweep, purge-flag gating/clearance, codemod parity guard, scan semantics, cache levers, seam hygiene, version bump |
| `README.md` | +95/−3 | operational contract: run notes, record budget, lockfile/exit codes, recovery, license defaulting, `ensure_ascii` migration note |
| `requirements.txt` | +11/−2 | runtime-only; `huggingface_hub>=0.23.0,<2.0.0`; dev tools removed |
| `qa_qc/probe_findings.py` | +27/−1 | `--expect-fixed` sentinel mode (default mode semantics preserved) |
| `tests/conftest.py` | +48/−2 | suite-wide seam snapshot/restore (`RUN_PARALLEL_SETTINGS`, `FRESHNESS_STRATEGIES`, `SCHEMA_CACHE_READS_ENABLED`), `parallel_speed` marker, conftest wording fix |
| `tests/test_remediation_r14.py` | +26/−27 | post-R-14 measured-truth reword; shim cleanup |
| `tests/test_remediation_r15.py` | +26/−17 | `records_saved` pin update for the re-record fix |
| `tests/test_remediation_r6.py` | +1/−1 | version literal pin moved to `0.9.0-r16` |
| `tests/test_remediation_r9.py` | +7/−1 | stale prose first-touch pass |
| `.gitignore` | +6 | `.coverage`, `coverage/`, `stub-site/`, `*.egg-info/` |

At that time these were untracked (all committed in `12e46db`):

| File | Content |
|---|---|
| `pyproject.toml` | packaging + tested dependency ranges + dev extras; long decision block (hub dual range, `datasets` py3.14 verification, Python floor 3.11) |
| `.github/workflows/ci.yml` | lint job (3.13), test matrix 3.11/3.13/3.14 with **both freshness worlds**, probe sentinel, coverage gate ≥85%, best-of-3 speed leg |
| `tests/test_remediation_r16.py` | 30 test functions covering the R-16 charter (list in §5.2) |

Gate result: QAQC iteration 2 PASS (governing run `20261129T1649Z`, 22/22 manifest hashes recomputed) and auditor APPROVE with 0 required changes; evidence in `qa_qc/reports/R-16_iter2_{qa,orchestrator_verify,audit}.md`.

---

## 4. System state (what the product does now)

### 4.1 Pipeline

```
run(argv)
  ├─ dependency guards (PyYAML, HfApi for harvest)     ← guards precede config validation (R-9 record)
  ├─ config load + validate_config (exact key paths, collect-all)
  ├─ --category membership (fails before any DB/network)
  ├─ lockfile (<state_db>.lock; second instance → exit 2)
  ├─ per-category try/except → manifest rewritten atomically after EVERY category
  │    harvest_category:
  │      discovery (parallel rank sources) → needs_harvest → license gate
  │      → preview stream → schema map (cache → LLM misses, parallel)
  │      → fresh bulk stream → row loop → normalize/slice → staging
  │      → compaction (atomic) → presence/claims → summary counters
  └─ --revise: offline quarantine drain (codemods → re-audit → reintegrate → revised.jsonl)
```

### 4.2 Storage layout

```
<output_dir>/<category>/
  train.jsonl / eval.jsonl / quarantine.jsonl / revised.jsonl   (materialized)
  .staging/…                                                    (versioned per-dataset staging)
  .staging/…/<name>.corrupt                                     (torn-line hygiene, R-6/R-16)
<state_db>            SQLite, PRAGMA user_version = 6
<state_db>.lock       run lockfile (pid/mode/start time; 7-day stale auto-replace)
harvest_manifest.json  run header + per-category summaries + per-dataset entries + notes
```

### 4.3 Status taxonomy — **frozen at 11**

| Family | Statuses | Semantics |
|---|---|---|
| Terminal (version-stable skip) | `HARVESTED`, `HARVESTED_DUP_ONLY`, `REJECTED_BY_GEMMA`, `LICENSE_BLOCKED`, `YIELD_EXHAUSTED`, `ERROR_EXHAUSTED` | skipped until `(sha, last_modified)` changes; no timer |
| Zero-yield, count-capped | `HARVESTED_EMPTY`, `SCHEMA_INVALID` | immediately re-eligible; cap 3 → `YIELD_EXHAUSTED` |
| Transient, backoff | `GEMMA_ERROR`, `LOAD_ERROR` | 6 h → 12 h → 24 h; 5th failure → `ERROR_EXHAUSTED` |
| Other | `EMPTY_DATASET` | version-stable |

Rules that must not be broken: one shared consecutive-failure streak; any `(sha, last_modified)` change re-enables everything; non-failure outcomes reset the streak; `TRUNCATED` is a `schema_json` signal, **never** a 12th status.

### 4.4 Schema

`SCHEMA_VERSION = 6`. Migrations are `user_version`-gated and idempotent:

- v2: versioned staging/compaction
- v3: `next_eligible_at` (R-5)
- v4: `license` column (R-8)
- v5: `schema_map_cache` table (R-13)
- v6: `canonical_owner` table (NEAR-2)

### 4.5 CLI

```
--config PATH          --category NAME        --revise
--workers N            --timeout SECONDS
--recover DATASET_ID   --list-deadletters     --dataset DATASET_ID
--clear-schema-cache   --no-schema-cache      --unlock
```

Exit codes: `0` all attempted categories completed / action succeeded; `1` at least one category failed; `2` lock held.

### 4.6 Config surface

`categories.yaml` `harvester:` block: `top_k`, `max_samples_per_dataset`, `eval_holdout_ratio`, `output_dir`, `state_db`, `local_llm{model,base_url,api_key}`, `license_allowlist`, `license_missing_policy`, plus optional `seq_len` / `verifier`. Unknown keys are **hard-rejected** at any of four levels (deliberate M-2 dead-config guard). Shipped `seq_len: 256` → `max_chars = 1024` per category (deliberate tightening from 1200).

Default license allowlist (owner-mandated, NC/ND excluded):
`mit, apache-2.0, bsd-*, cc-by, cc-by-3.0, cc-by-4.0, cc-by-sa, cc-by-sa-*, cc0-*, public-domain, unlicense, other`

### 4.7 Process-global seams

`RUN_PARALLEL_SETTINGS`, `FRESHNESS_STRATEGIES`, `SCHEMA_CACHE_READS_ENABLED`. All are written only by `run()`; `tests/conftest.py` snapshots and restores them suite-wide (R-16, binding R-14 carry). Never mutate them mid-pool; workers must receive resolved values per category.

---

## 5. Backlog status

### 5.1 Closed bands

- **P0** (R-1, R-3, R-4, R-2): closed at audit standard.
- **P1** (R-5, R-7, R-8, R-9, R-6 + MICRO-1): closed. H-1b/H-2/H-3/H-4/H-5/M-6 dead at the invariant level; revision stage demonstrated end-to-end.
- **P2** (R-10, R-11, R-12, R-13, R-14, R-15): closed. Probe tally 0/13, coverage 99% (at R-14), dead config eliminated, 3.26× parallel speedup with byte-identical-modulo-order outputs.

### 5.2 P3 — R-16: DONE (audited, committed `12e46db`)

Task row: *"Repo baseline: `git init`, `.gitignore`, `pyproject.toml` with tested dependency ranges, GitHub Actions CI (pytest + pyflakes, py 3.11/3.13), `logging` migration, `ensure_ascii=False`, run lockfile, quarantine rotation | L-1…L-5, L-8, Opt-9/10 | 1.5 dd | CI green on push; no `print()` in library code; concurrent-run second instance exits with clear message."*

**Gate status: DONE.** QAQC iteration 1 returned PASS but was rejected as an
incomplete gate; iteration 2 returned PASS and was booked. Auditor iteration 2
returned **APPROVE with zero required changes**, closing P3 and discharging the
remediation mandate. R-16 is committed at **`12e46db`** with its full evidence trail.

| Artifact | Path |
|---|---|
| QAQC report (iteration 2) | `qa_qc/reports/R-16_iter2_qa.md` |
| Orchestrator verification | `qa_qc/reports/R-16_iter2_orchestrator_verify.md` (22/22 hashes; independent re-run) |
| Auditor report | `qa_qc/reports/R-16_iter2_audit.md` (APPROVE, 0 required changes) |
| Raw evidence | `qa_qc/reports/logs/` + the three manifests |

Final gate at R-16: **609 passed, 1 skipped** (661 after NEAR-2); **99%** coverage (1666 stmts then / 1712 now, 22 missed);
probes **0/13** (default exit 1, sentinel exit 0); tree audit PASS.

**Two flags, both adjudicated:** (1) falsification method — **CLOSED**; the
orchestrator's strict run gives 27 failed / 3 passed at `c652532`, and the three
passing tests are legitimate regression guards. (2) speed wording — **CARRY A-1**;
the slow mode did not reproduce, tree-specificity is neither confirmed nor refuted,
and `_SIM_LLM_MS`, the 3.0 threshold and the worker count remain untouchable.

**Durable rulings:** D1 module split DEFERRED; D2 `server_close()` explicit DROP;
D4 sentinel unit pin not required (CI + battery execute it); D5 `datasets` documentary
record accepted; D6 `--timeout` help truthful; D7 DB-order pin landed. Six
non-blocking auditor observations are recorded in `AUDIT_REPORT.md` §8.7.

Evidence present in the working tree (test names from `tests/test_remediation_r16.py`):

| Requirement | Evidence |
|---|---|
| No `print()` in library code | `test_no_print_calls_in_library_code` (permanent AST guard) |
| Console surface preserved | `test_logging_surface_preserves_console_lines` |
| Exception text newline-sanitized | `test_exception_text_is_newline_sanitized_on_console_and_manifest`, `test_describe_exception_flattens_newlines` |
| Run lockfile | `test_second_instance_against_held_lock_exits_clearly`, `test_lock_released_after_run_and_second_run_proceeds`, `test_stale_lock_auto_replaced_with_warning`, `test_unlock_flag_force_removes_lock`, `test_revise_mode_shares_the_lock` |
| Operator recovery | `test_recover_requalifies_dead_letter_rows`, `test_recover_under_held_lock_exits_locked`, `test_list_deadletters_inventories_rows`, `test_clear_schema_cache_and_no_schema_cache_levers` |
| Purge-flag precision | `test_version_bump_zero_to_zero_never_flags_purge`, `test_reintegration_clears_purge_flag_keeps_scan_scalars` |
| Codemod parity guard | `test_codemod_skips_attribute_position_qualifiers` |
| `.tmp` sweep | `test_sweep_removes_crash_tmp_files_both_classes`, `test_run_sweeps_crash_torn_manifest_tmp`, `test_purge_own_tmp_branch_still_covers_crash_leftovers` |
| Observability | `test_summary_carries_max_chars_and_freshness_strategy` |
| License default visibility | `test_license_missing_policy_absent_warns_present_never` |
| Cache reason cap | `test_parse_schema_map_reason_capped` |
| Seam hygiene (binding) | `test_run_owned_seams_rewritten_stickily_within_the_test`, `test_witness_direct_caller_sees_serial_baseline_after_run` |
| `records_saved` re-record fix | `test_reintegration_re_record_records_saved_single_record`, `test_recount_dedups_cross_file_content` |
| `ensure_ascii=False` + readers | `test_unicode_record_round_trips_staging_and_compaction`, `test_strict_reader_and_corrupt_hygiene_newline_exact` |
| Version bump | `test_harvester_version_bumped` |

Packaging/CI: `pyproject.toml` and `.github/workflows/ci.yml` present; CI is **green on push** (`origin/main`, runs `46328096542` and `46328352807`; lint + test 3.11/3.13/3.14 + speed).

### 5.3 A-1 — DONE 2026-11-29

The closure addendum is `AUDIT_REPORT.md` **§8**. It records band closures, ratified
semantics, the probe sentinel status, every per-task ratification from R-10 through
R-16, the nine residual-risk classes, the open owner decisions, and the closure
evidence. `REMEDIATION_PLAN.md` §3 A-1's content list is satisfied.

### 5.4 Disposition items — **all resolved at the R-16 gate**

This list was written before the R-16 QAQC/auditor gates. Every item below was
ruled on there (see `qa_qc/cycle_log.md`, R-16 entry: "prior items: F1-F8 all
CLOSED" and durable rulings D1-D7). Kept for the record with its resolution:

1. **Module split plan** — **resolved**: `MODULE_SPLIT_PLAN.md` exists (design A/B,
   staged execution); the split is deferred by owner decision D-5
   (`COMPLETION_SUBPLAN.md` §3) to after the first production harvest. Module is
   **6,440 lines** at this HEAD.
2. **L-7 second half** (`server_close()`) — **resolved: explicit DROP** (durable
   ruling D2): `shutdown()` stops the serve loop, the thread is a daemon, the
   socket is released at process exit, and the suite is green in both worlds.
   Optional test-hygiene task only.
3. **Probe EOL byte-stability** — **resolved**: the probe file is LF (CR=0) and
   its 13 assertions are untouched; the `--expect-fixed` diff is argv handling +
   the final exit block only.
4. **Probe sentinel test coverage** — **resolved: deferred optional pin** (durable
   ruling D4). Now scheduled as `TEST-1` (owner decision D-10).
5. **`datasets` verification** — **resolved**: documentary record in
   `pyproject.toml` (live install on CPython 3.14.6, `datasets 5.2.0`). CI also
   installs it on 3.11/3.13/3.14; `CI-1` adds an explicit import assertion.
6. **`--help` wording** — **resolved: truthful as shipped** (durable ruling D6):
   the timeout is per socket operation; the help text says "per-call timeout",
   which was accepted as accurate.
7. **Order-insensitive DB comparison pin** — **resolved: landed** (durable ruling
   D7: DB-order pin present; `SELECT rowid, * FROM`).

---

## 6. Cycle status — COMPLETE (2026-11-29)

The ordered steps below were executed; each is marked done. The only remaining
items are the owner-driven post-cycle decisions in Step 5.

### Step 1 — QAQC gate for R-16 (iteration 2) — ✅ DONE

Issue `handoffs/R-16_qaqc_iter2_handoff.md`. Because model limits force the same
model to act as coder and QAQC, this runs under the recorded **independence
substitution** (`handoffs/README.md` §2.1; cycle log `INDEPENDENCE SUBSTITUTION`):
the machine runs the gate, evidence is hashed, the orchestrator re-runs, and the
model must perform the specified adversarial cases. The owner executes every
command (**Mode C**, chat-only verifier + human executor). Iteration 1
(`qa_qc/reports/R-16_qaqc_return.md`) returned PASS but was rejected as an
incomplete gate; the reasons are in the iteration-2 handoff §4 and
`qa_qc/reports/R-16_iter1_orchestrator_verify.md`. The condensed brief:

> Verify remediation task R-16, iteration 2, in `O:\Data\Programming\Github\Dataset Harvester`. HEAD is the commit containing `handoffs/R-16_qaqc_iter2_handoff.md`; tree DIRTY with the R-16 delivery (10 modified files; new `.github/`, `pyproject.toml`, `tests/test_remediation_r16.py`). Write `qa_qc/reports/R-16_iter2_qa.md`; end with `VERDICT: PASS` or `VERDICT: FAIL`.
>
> One command runs the battery, writes hashed logs + a manifest, and prints a digest:
> `python qa_qc/run_battery.py --task R-16 --iter 2 --base c652532 --speed 3`.
> Add `--extra "tree-audit=python qa_qc/tree_audit.py --expect ... --allow-untracked ... --ignore-untracked ..."` for the scope/byte-identity/EOL gate (exact arguments in handoff §5.1).
>
> Task row and acceptance criteria: `AUDIT_REPORT.md` §6 R-16. Binding brief: `REMEDIATION_PLAN.md` §3 R-16 and the carried lists in `qa_qc/cycle_log.md` for R-6, R-8, R-10, R-11, R-12, R-13, R-14, R-15.
>
> Mandatory: full pytest (609 passed, 1 skipped, except the speed leg — see below); pyflakes exit 0; probes 0/13 with the default exit 1 and `--expect-fixed` exit 0; tree audit PASS; coverage ≥85% with exact missing lines; falsification of ≥6 R-16 tests against `c652532` in a worktree.
>
> Speed leg: sample **≥3 times on the R-16 tree and ≥3 on `c652532`, alternating**. Report every sample. Slow mode = parallel 8.05–8.40 s (2.28–2.37x); thin margin = 2.99x at ~6.41 s. If the slow mode reproduces at `c652532` it is environmental; if it is R-16-only, FAIL. Do **not** edit the test, the 3.0 threshold or `_SIM_LLM_MS`.
>
> Firsthand, not trust-the-coder (all ten, executed): lockfile matrix (held/steal/`--unlock`/`--revise`/exit 2), recovery CLI (idempotent, never deletes staging, scoping), `.tmp` sweep, purge-flag matrix, `ensure_ascii=False` round-trip with the newline-exact readers (raw U+2028 survives as one record), codemod parity guard (`x.np.bool` untouched), cross-file seam witness, `records_saved` re-record, falsification, both-world battery with the stub `dataset_freshness_auditor` package.
>
> Rule on the seven open disposition items in `PROJECT_STATE_HANDOFF.md` §5.4, quoting the shipped text where a rationale depends on it. Flag, don't fail, on judgment calls.

### Step 2 — Auditor gate for R-16 + **final band-closure / mandate-discharge ruling** — ✅ DONE

QAQC returned `VERDICT: PASS`; the auditor was issued `handoffs/R-16_auditor_handoff.md`
and returned **APPROVE with zero required changes**, closing P3 and discharging the
mandate. The rulings requested were:

1. Lockfile semantics and exit code 2; `--unlock` force-clear posture.
2. Logging migration fidelity (console surface preserved; no `print()`; newline sanitization).
3. `ensure_ascii=False` + reader conversion as an atomic change (R-10's landmine).
4. Recovery CLI safety (idempotent, staging-preserving, lock-aware).
5. Purge-flag gating/clearance vs scan-scalar persistence.
6. CI design: both freshness worlds, probe sentinel, coverage gate, de-flake leg, 3.11/3.13/3.14 matrix, no network.
7. Dependency ranges: hub dual range + `<2.0.0` ceiling; `datasets` floor; Python floor.
8. Module split: accept a plan, require a split, or accept the monolith with a recorded rationale (5,810 lines).
9. **Mandate discharge**: with R-16 landed, state whether the original audit's remediation mandate is discharged, and enumerate the named/routed residual-risk classes for A-1.

### Step 3 — Bookkeeping — ✅ DONE (`12e46db`)

The standing protocol was executed:

- Commit R-16 alone: `R-16: repo/CI/ops baseline — logging, lockfile, recovery CLI, sentinel, packaging, CI (L-1..L-5, L-8, Opt-9/10) [audited, N iterations]`.
  The commit must include the R-16 evidence: `qa_qc/reports/R-16_*` and
  `qa_qc/reports/logs/`, plus the battery/sampler scripts.
- Append the R-16 entry to `qa_qc/cycle_log.md` (iterations, files, probes, evidence paths, rulings, carries, open items).
- Mark the §6 row `✅ DONE <date>` in `AUDIT_REPORT.md`, recording any deviations (e.g. module split deferred, L-7 dropped).
- If the gate forces changes to R-14/R-15/R-6/R-9 test files, ensure the diff is still confined to the sanctioned lines and re-run the full battery.

### Step 4 — A-1 closure addendum — ✅ DONE (`AUDIT_REPORT.md` §8)

Orchestrator-owned, no subagent needed (but may be reviewed). Appended to `AUDIT_REPORT.md` per `REMEDIATION_PLAN.md` §3 A-1. It includes:

- Band-closure verdicts for P0/P1/P2/P3.
- Ratified semantics: `records_saved` = present-in-corpus; `train_rows`/`eval_rows` = new-this-run; `duplicates_skipped` = latest-recording; `rows_scanned`/`truncated` describe the last scan.
- 0/13 milestone with the unmodified probe assertion surface.
- Per-task ratifications from R-10, R-11, R-12, R-13, R-14, R-15, R-16 (the cycle log entries are the source of truth).
- Deferred items: MinHash near-dup, legacy split reshuffle, module split, `datasets` evidence, live-harvest re-measure, single-process concurrency scope.

### Step 5 — Post-cycle (owner-driven, optional)

See §8. The main candidates: run a first live harvest, decide the record budget (1024 vs 1200), decide the module split, and decide whether to install the external `dataset_freshness_auditor` package for a green-with-auditor CI leg.

---

## 7. Residual risk register

| # | Risk | Class | Owner / status |
|---|---|---|---|
| 1 | MinHash near-duplicate (paraphrase) detection absent | corpus quality | audit-optional; **owner decision**, deferred |
| 2 | External `audit_python_record` / `revise_python_record` contracts unverified against the real package | correctness | R-15 two-world battery covers stubs; real-package leg needs install |
| 3 | Concurrency scope: harvest/revise are single-process by design; threads only inside discovery/schema-map | ops | lockfile now prevents concurrent processes; intra-process threads are constrained |
| 4 | Shared `HfApi` used by up to 3 discovery threads | ops | assumption disclosed in module docs; per-thread clients optional |
| 5 | Python-version-dependent behavior (3.12 tokenization, decorator anchoring) | portability | CI matrix 3.11/3.13/3.14; pins exist for 3.14 |
| 6 | Legacy pre-R-16 corpora byte-diff on re-materialization for non-ASCII records | migration | documented; no live corpus existed at change time |
| 7 | Pre-fix historical attribution limits (append-era records) | provenance | documented at R-2; one-time |
| 8 | Module is 6,440 lines; plan on file, split not executed | maintainability | **decided/deferred** (D-5): `MODULE_SPLIT_PLAN.md` design B runs as `SPLIT-1` after the first production harvest |
| 9 | Live-harvest behavior of the full catalog | integration | **partially closed**: 3 live runs on python (smoke, 31B retry, LIVE-1 re-run) — 247 records, exit 0; full-catalog behavior is the `LIVE-2` production run |
| 10 | CI execution | ops | **closed 2026-11-30**: green on push twice (`46328096542`, `46328352807`); remote `origin/main` |
| 11 | `datasets` compatibility evidence is documentary, not test-pinned | ops | **closing**: CI installs it on 3.11/3.13/3.14 (`-e ".[dev]"`); `CI-1` adds an explicit import + version print |
| 12 | Coverage figure | quality | **measured after NEAR-2: 99% (1712 stmts / 22 missed)**; residue is defensive/entry-point only |
| 13 | **R-14 speed leg: the ~2.0 s slow mode did not reproduce in QAQC iteration 2, the orchestrator re-run, or the auditor run.** Both trees were tight and overlapping; 0/3 fail each. Earlier R-16-only samples (2.28/2.37x, parallel 8.05–8.40 s) remain unexplained | correctness / perf | **carried to A-1** (auditor ruling). Not disproven; three warm-session samples per tree cannot exclude an intermittent mode. Not to be fixed by editing the test, the 3.0 threshold or `_SIM_LLM_MS`. **2026-11-30: 3/3 local samples 3.19-3.28x and CI best-of-3 green; closed for monitoring per D-7** |
| 14 | Seven pre-existing tracked files have CRLF in the working tree while their blobs are LF (git reports them clean; `core.autocrlf` is overridden to false locally). They are not R-16 changes | hygiene | recorded as INFO by `qa_qc/tree_audit.py`; a future repo-wide `--renormalize` is optional, not part of R-16 |

---

## 8. Owner decisions — resolved 2026-11-29

| # | Decision | Resolution | Where it lives |
|---|---|---|---|
| 1 | Record budget | **Per-category**: code (python, java, power_systems) at `seq_len: 300` → **1200 chars**; QA (physics, chemistry, biology, electrical) at 256 → **1024 chars** | `configs/production_categories.yaml`; the shipped `categories.yaml` stays 256/1024 so the R-11 disclosure pin stays true |
| 2 | Module split | **Accept the plan and defer the split** until after live validation | `MODULE_SPLIT_PLAN.md` |
| 3 | First live harvest | **Python only, small** (`top_k: 3`, max 50) via the smoke config; promote only after it is clean | `live/README.md`, `live/smoke_categories.yaml` |
| 4 | External auditor package | **Keep the stub.** The built-in Python AST freshness check covers the live code path; the external `dataset_freshness_auditor` is an optional hook and would have to be built to the documented contract. Java has no built-in fallback (A-1 #2) | `docs/FRESHNESS_AUDITOR_CONTRACT.md` |
| 5 | Near-duplicate policy | **Defer MinHash** until a real corpus exists; exact-content dedup (R-4) stays | A-1 #1 |
| 6 | License posture | **Confirmed unchanged**: NC/ND excluded; permissive/cc-by/cc-by-sa accepted; missing → allow + warning | `categories.yaml`, `configs/production_categories.yaml` |
| 7 | Repo hosting / CI | Local repository exists; **remote pending owner** (they will create it and update). Activation checklist ready | `CI_ACTIVATION.md` |

Still open after the live validation: the module split execution, MinHash (if the
corpus warrants it), the external auditor package (if external audit/revise is
needed), and the speed-leg residual (A-1 #9).

---

## 9. Cycle operating manual

### 9.1 Roster (current)

Transport is **external-model handoffs** — see `handoffs/README.md`. The in-harness
rig is archived at `archive/2026-11-28_remediation-cycle-rig/`.

| Role | Who | Independence |
|---|---|---|
| Orchestrator | in-harness agent or human | prepares handoffs, re-runs the battery, bookkeeping; never edits source/tests |
| Coder | external model (or human) | must not grade its own work |
| QAQC | external model | **different family from the coder** |
| Auditor | external model | third family preferred |

Roster/model changes are **workflow config**, committed separately from task work.
If only two models are available, the orchestrator may perform the auditor gate with
the auditor template; record the substitution in `qa_qc/cycle_log.md`.

### 9.2 Commands

```powershell
# Issue a handoff (copy from the template, fill every placeholder)
handoffs/templates/coder_handoff.md    -> handoffs/R-n_coder_handoff.md
handoffs/templates/qaqc_handoff.md     -> handoffs/R-n_qaqc_handoff.md
handoffs/templates/auditor_handoff.md  -> handoffs/R-n_auditor_handoff.md

# Verification (orchestrator re-runs this on every return; local run wins)
# One command runs the whole gate, writes hashed logs + a manifest, and prints a
# bounded digest (the Mode C paste). Use --speed N for the R-14 leg, --fast to
# skip coverage, --extra "label=command" for bespoke checks:
python qa_qc/run_battery.py --task R-n --iter N --base <sha> --speed 3
# Scope + byte-identity + EOL in one command (exit 0 = pass):
python qa_qc/tree_audit.py --expect "<comma-separated declared files>" \
    --allow-untracked "<task new files, evidence dirs>" \
    --ignore-untracked "<pre-existing owner files>"

# The individual commands, if you want them by hand:
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed

# Falsification (worktree — NEVER git stash on a dirty tree)
git worktree add ..\prefix <pre-fix-commit>
# run new tests there; expect failures with the right semantics
git worktree remove ..\prefix

# Commit (selective: task work never rides with workflow/config changes)
git add <the task's files only>
git -c user.name="Remediation Cycle" -c user.email="cycle@local" commit -m "R-n: <title> [findings] [audited, N iterations]"
```

### 9.3 QAQC battery (standing)

1. Full pytest; new tests must be substantive.
2. pyflakes on module + tests + `qa_qc/probe_findings.py`.
3. Probes: per-line judgement only. **Never gate on the default-mode exit code.**
4. Byte-identity of every suite/probe/config file not in the expected change list
   (`qa_qc/tree_audit.py`: git content identity vs HEAD, not raw bytes).
5. Scope: exactly the expected files.
6. **EOL audit**: CR = 0 in every modified/new text file (`qa_qc/tree_audit.py`).
7. Firsthand adversarial scripts in `qa_qc/reports/` (do not trust the coder's report).
8. Falsification against the pre-fix commit via worktree.
9. Deviation ratification: minimal, intent-preserving, mandated by the handoff.
10. Truthfulness sweep is **task-scoped**: re-audit every claim in the task's diff, including regions written in earlier iterations.

### 9.4 Hard-won pitfalls

- **Probe exit codes are inverted from intuition.** Default mode exits 0 only while *all* defects reproduce. Use `--expect-fixed` in CI.
- **Coder reports can misstate the code.** The R-9 report claimed a guard ordering the code did not implement; the auditor corrected the record. Verify claims against the diff.
- **Canonical docs must be true.** R-5 and R-10 were rejected for false doc-block/docstring sentences. Fresh prose gets the same standard as inherited prose.
- **Silent data loss is never "cosmetic".** R-10's `splitlines()` form-feed loss was ordered fixed immediately, not deferred.
- **Windows coder agents flip LF→CRLF.** Check every modified file; restore binary-first if needed.
- **Global seams leak across tests.** `conftest.py` now snapshots/restores all three; do not bypass it.
- **Session continuity is gone; the handoff must carry the context.** There is no
  resumed session to lean on. Iteration ≥2 handoffs must quote the prior FAIL/REJECT
  items verbatim and name the evidence paths, or the new executor starts blind.
- **Issued handoffs are immutable.** To change the ask, issue the next iteration
  file; never edit a handoff that has already been executed.
- **The orchestrator's local re-run is authoritative.** Executor reports have
  misstated code and docs before; "tests pass" is a claim, not evidence.
- **Max 3 iterations per task.** Exhaustion → BLOCKED entry + owner escalation.

### 9.5 Escalation

If a task exhausts 3 iterations: stop, write a BLOCKED entry in `qa_qc/cycle_log.md` with the full evidence trail, and surface the decision to the owner (re-scope, manual takeover, or accept-with-risk).

---

## 10. File map

| Path | Role |
|---|---|
| `gemma_dataset_harvester.py` | the entire pipeline (6,440 lines) |
| `categories.yaml` | category roster + harvester config (validated; unknown keys rejected) |
| `AUDIT_REPORT.md` | findings, optimizations, §6 backlog of record |
| `REMEDIATION_PLAN.md` | binding per-task briefs + carried auditor addenda + band criteria |
| `qa_qc/cycle_log.md` | ledger: per-task iterations, rulings, carries, harness records |
| `qa_qc/probe_findings.py` | 13 original-defect probes; `--expect-fixed` sentinel |
| `qa_qc/reports/` | QAQC evidence per iteration (scripts + reports) |
| `tests/conftest.py` | freshness-world pin + seam snapshot/restore |
| `tests/test_harvester.py` | original fenced suite (3 tests) |
| `tests/test_remediation_r{1..16}.py` | per-task regression suites |
| `pyproject.toml` | packaging, dependency ranges, dev extras |
| `.github/workflows/ci.yml` | CI: lint, matrix tests, sentinel, coverage, speed |
| `README.md` | operator contract (run notes, recovery, budgets) |
| `handoffs/README.md` | canonical external-handoff protocol (roles, modes, state machine, return format, rails) |
| `handoffs/templates/*.md` | coder / QAQC / auditor handoff templates |
| `handoffs/R-*_*_handoff.md` | issued, immutable handoffs (the record of what was asked) |
| `archive/2026-11-28_remediation-cycle-rig/` | archived in-harness skill + agents + command (inactive) |
| `Dataset_Harvester_planning reference.md` | original product brief (context only) |

Key code anchors (line numbers drift; search by name):

- Status taxonomy: `TERMINAL_STATUSES`, `ZERO_YIELD_STATUSES`, `TRANSIENT_ERROR_STATUSES`, `_KNOWN_STATUS_CODES`
- Versioning: `SCHEMA_VERSION`, `HARVESTER_VERSION`
- Freshness: `DEPRECATED_SYMBOLS`, `check_freshness`, `FRESHNESS_STRATEGIES`
- Slicer: `slice_python_functions`
- Revision: `revise_category`, `_codemod_rules`, `_apply_token_edits`
- State: `HarvesterStateDB`, `record_result`, `dataset_row`, `category_rows`
- Run: `run`, `main`, `validate_config`, `_atomic_write_json`
- Manifest: `_category_manifest_entries`, `_STATUS_SUMMARY_KEYS`, `_RECORDS_SAVED_NOTE`

---

## 11. Fences / do-not list

- **Do not** add a 12th status. `TRUNCATED` is a `schema_json` signal.
- **Do not** weaken or delete tests to make a gate pass. Deviations must be minimal, intent-preserving, and ratified.
- **Do not** edit `qa_qc/probe_findings.py` assertions. It is the regression sentinel.
- **Do not** rewrite QAQC artifacts in `qa_qc/reports/`; they are historical evidence.
- **Do not** commit task work together with workflow/handoff config.
- **Do not** edit an issued handoff; issue the next iteration file instead.
- **Do not** accept an executor's "tests pass" without re-running the battery locally.
- **Do not** use `git stash` for falsification on a dirty tree; use a worktree.
- **Do not** gate CI on the default probe exit code.
- **Do not** add dependencies without auditor approval (libcst was declined; the swap point is `_codemod_rules()`).
- **Do not** flip `ensure_ascii=False` without the newline-exact readers in the same change.
- **Do not** parallelize across processes without the lockfile; do not parallelize harvest/compaction.

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **present-in-corpus** | `records_saved` semantics: records that exist in the materialized corpus for this dataset |
| **new-this-run** | `train_rows` / `eval_rows`: rows staged by this run only |
| **version-stable skip** | a terminal status is not retried until `(sha, last_modified)` changes |
| **zero-yield family** | `HARVESTED_EMPTY` / `SCHEMA_INVALID`; count-capped at 3, no timer |
| **backoff family** | `GEMMA_ERROR` / `LOAD_ERROR`; 6/12/24 h, dead-letter at 5 |
| **streak** | one shared consecutive-failure counter across datasets |
| **drained queue** | quarantine staging after `--revise`: only still-stale records remain |
| **reintegration** | a revised record entering the corpus as new content (new sha256 → normal claim/split path) |
| **sentinel** | `probe_findings.py --expect-fixed`: exits 0 only if all 13 probes are INFO |
| **band** | P0/P1/P2/P3 grouping of the backlog |

---

## Appendix A — Commit chain (full)

```
c652532 R-14  parallel discovery/schema-mapping — P2 CLOSED
2ce1cf4 R-15  test expansion, injectable auditor flag, coverage 99%
0c3b654 R-11  config wiring: seq_len→max_chars, verifier→freshness, validator
053c96b R-13  schema-map cache (column fingerprint), schema v5
2902a06 R-12  discovery errors, stream re-open, rows_scanned/truncated
8b48442 R-10  AST slicer: decorators, async, tokenizer-exact rows — 0/13
1fc57b5 R-6   revision stage — P1 CLOSED
4ca534c MICRO-1  narrow license allowlist (owner ruling)
a617432 R-9   hardened run()/main(), incremental manifest, counters
5a2c295 R-8   license capture + allowlist gate, LICENSE_BLOCKED, schema v4
5908aac R-7   AST freshness detection, unified DEPRECATED_SYMBOLS
731d7de config  roster swap to opencode-go
6b5a897 R-5   retry/backoff state machine
47a5e98 plan  REMEDIATION_PLAN.md
9dd7bb2 R-2   versioned staging + atomic compaction — P0 CLOSED
2927d05 R-4   content-hash split ownership + dedup ledger
1831c91 R-3   zero-yield guard
e606b43 R-1   parse_schema_map choke point
0a9b8c6 baseline
```

## Appendix B — Evidence artifacts

Per-task QAQC evidence lives in `qa_qc/reports/` (reports + runnable scripts + captured outputs). The most recent are `R-14_iter3_qa.md` and its companion scripts; earlier tasks have `R-n_iterM_qa.md` plus verify/falsify scripts. The cycle log cites the specific evidence paths per task.

## Appendix C — Environment facts

- Windows, PowerShell; repo on `O:\`; temp workspace `C:\Users\jmc53\AppData\Local\Temp\opencode`.
- CPython 3.14.6 in use; CI matrix declares 3.11/3.13/3.14.
- `huggingface_hub` 1.33.0 installed; `datasets` 5.2.0 verified importable on 3.14.6.
- `dataset_freshness_auditor` and `datasets` are **not** required by the test suite (all tests use doubles); the external auditor package is absent, so the built-in freshness path is the tested one.
- Remote: `origin/main` = `https://github.com/KupipiKuki/Dataset-Harvester` (public, Apache-2.0); local `main` == remote; CI green on push.
