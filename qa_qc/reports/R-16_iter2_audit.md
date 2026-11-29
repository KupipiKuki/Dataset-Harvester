# R-16 iteration 2 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI) |
| Role | AUDITOR (Architect/Auditor — final judgment gate, P3 band closure, and mandate discharge) |
| Iteration | 2 |
| Mode | A (repo access) |
| Executed by | model |
| Date | 2026-11-29 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Base commit | `c652532` |
| HEAD at return | `a682d76` |
| Working tree | 10 modified, 104 untracked (`10 files changed, 1165 insertions(+), 208 deletions(-)`; all untracked within allow-list) |
| Report path | `qa_qc/reports/R-16_iter2_audit.md` |

> **Path note:** `handoffs/R-16_auditor_handoff.md:164` contains a typo (`R-16_iter1_audit.md`), while §1 (:26), §6 `REPORT_PATH` (:178), and §8 (:245) specify `qa_qc/reports/R-16_iter2_audit.md`. Written to `qa_qc/reports/R-16_iter2_audit.md`.

---

## 2. Commands run + trimmed output

All commands below were executed directly by the Auditor in Mode A on `O:\Data\Programming\Github\Dataset Harvester` at HEAD `a682d76` (except coverage, both-world stub, and base-worktree falsification, which are cited from the orchestrator's hashed logs on the identical diff).

```text
# git rev-parse --short HEAD ; git diff --stat
a682d76
10 files changed, 1165 insertions(+), 208 deletions(-)

# python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(exit 0, no output)

# python qa_qc/probe_findings.py
PROBES COMPLETE: 0/13 suspected defects confirmed.
DEFAULT_EXIT=1

# python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENTINEL_EXIT=0

# python qa_qc/tree_audit.py --expect ".gitignore,README.md,gemma_dataset_harvester.py,qa_qc/probe_findings.py,requirements.txt,tests/conftest.py,tests/test_remediation_r14.py,tests/test_remediation_r15.py,tests/test_remediation_r6.py,tests/test_remediation_r9.py" --allow-untracked ".github/,pyproject.toml,tests/test_remediation_r16.py,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
tracked modified : 10 (expected 10)  scope: PASS
untracked        : 103 (all allowed)  untracked: PASS  [104 after writing this report]
checked 270 tracked file(s); the only changes are the 10 declared file(s)  byte-identity: PASS
checked 113 text file(s), 0 binary skipped  eol: PASS
TREE AUDIT: PASS

# python -m pytest tests -q (sandboxed)
2 failed, 607 passed, 1 skipped in 90.87s (0:01:30)
# The 2 sandbox failures were localhost HTTPServer/ThreadingHTTPServer tests blocked by sandbox network isolation:
#   FAILED tests/test_harvester.py::test_end_to_end_harvest_quarantine_and_update_tracking
#   FAILED tests/test_remediation_r14.py::test_per_call_timeout_records_gemma_error_no_wedge

# python -m pytest tests/test_harvester.py::test_end_to_end_harvest_quarantine_and_update_tracking tests/test_remediation_r14.py::test_per_call_timeout_records_gemma_error_no_wedge -q (unsandboxed)
..                                                                       [100%]
2 passed in 2.10s
# Combined auditor-executed suite result: 609 passed, 1 skipped (matching QAQC 20261129T1649Z and orchestrator 20261129T1731Z).

# AST/source audit on gemma_dataset_harvester.py (5,810 lines)
AST print() calls: []
# Zero live .splitlines() calls remain in gemma_dataset_harvester.py (comments/docstrings only).
```

Cited from orchestrator hashed logs on identical working-tree diff (`qa_qc/reports/R-16_iter2_orchestrator_verify.md`):
- Coverage (`20261129T1731Z`): `1666 stmts / 22 missed / 99%`
- Both-world stub (`20261129T1740Z`): `610 passed` with stub `dataset_freshness_auditor` importable
- Strict falsification (`20261129T1740Z`): `27 failed / 3 passed` at `c652532`

---

## 3. Per-criterion table

| Criterion (verbatim) | Verdict | Evidence |
|---|---|---|
| C1 "CI green on push" | **MET (static + local-equivalent)** | `.github/workflows/ci.yml` is parse-valid; every step's command (pyflakes, matrix 3.11/3.13/3.14, `--expect-fixed` sentinel, coverage >=85%, both-world stub leg, best-of-3 speed leg) mirrors commands executed green locally; workflow header (`:3-6`) explicitly discloses the offline repo limit. Owner-side push activation pending remote. |
| C2 "no print() in library code" | **MET** | Direct AST scan of `gemma_dataset_harvester.py` returns `AST print() calls: []`; `tests/test_remediation_r16.py::test_no_print_calls_in_library_code` PASSED; `pyflakes` exit 0. |
| C3 "concurrent second instance exits with clear message" | **MET** | `_acquire_run_lock` (`gemma_dataset_harvester.py:5258-5305`) uses atomic `os.open(..., os.O_CREAT \| os.O_EXCL \| os.O_WRONLY)`; a held lock exits `RUN_EXIT_LOCKED` (2) with one line naming holder `mode`, `pid`, `started_at`, lock path, and `--unlock` guidance while doing zero work; pinned by `test_second_instance_against_held_lock_exits_clearly` and QAQC firsthand gate 89. |

---

## 4. Rulings, Orchestrator Flags, and Review Dimensions

### 4.1 Requested rulings (`handoffs/R-16_auditor_handoff.md` §3, 1–10)

1. **Lockfile semantics — ACCEPT.**
   Atomic `os.O_CREAT | os.O_EXCL | os.O_WRONLY` creation at `<state_db>.lock` (`_acquire_run_lock`, `gemma_dataset_harvester.py:5258-5305`), exit `RUN_EXIT_LOCKED` (2) with one clear refusal line and zero work before `HfApi()` or DB creation, `finally` release across all exit paths (`:5607`, `:5794`), 7-day age-based stale replacement (`RUN_LOCK_STALE_AFTER_SECONDS = 7 * 24 * 3600`, wisely avoiding Windows `os.kill(pid, 0)` which fires `CTRL_C_EVENT`), idempotent `--unlock`, and shared locking across harvest, `--revise`, and mutating recovery actions. The documented 1:1 `output_dir <-> state_db` scope assumption is honest and sound for a single-operator local tool.

2. **Logging migration — ACCEPT.**
   Zero `print()` calls in `gemma_dataset_harvester.py` (AST-verified). One module logger `LOG = logging.getLogger("gemma_dataset_harvester")` with `propagate = False` (`:729-730`) and a single stdout `StreamHandler` (`"%(message)s"`) rebound to `sys.stdout` on every `run()` entry (`_configure_console_logging`, `:734-747`), keeping the console surface byte-comparable and thread/library paths silent. `_sanitize_single_line` (`:3515-3530`) collapses `[\r\n]+` to `" / "` and bounds length before console logging, category summaries, or manifest serialization — sufficient to prevent newline log injection from crafted server bodies.

3. **`ensure_ascii=False` pairing — ACCEPT.**
   `_atomic_write_jsonl` (`:2194`) writes record lines with `ensure_ascii=False`. All three line-splitting readers (`_read_jsonl:2132`, `_read_jsonl_strict:2898`, `_quarantine_torn_lines:2948`) use newline-exact `re.split(r"\r\n|\r|\n", ...)`, and `_first_record:2159` iterates the file object (universal newlines only, never splitting on U+2028/U+0085/U+2029/`\f`). Zero live `.splitlines()` calls remain in `gemma_dataset_harvester.py`. `_atomic_write_json` (manifest) and `schema_json` retain `ensure_ascii=True` and are consumed via whole-text `json.loads`. Content hashes remain text-based, preventing split reshuffling.

4. **Recovery CLI safety — ACCEPT.**
   `--recover`, `--clear-schema-cache`, `--no-schema-cache`, and `--list-deadletters` (`:5457-5608`) are lock-guarded (`mode="recovery"`), idempotent, scoped (`--category`, `--dataset`), and never delete staging files or `content_index`. `--no-schema-cache` bypasses reads while still storing fresh verdicts to heal poisoned rows. No path destroys provenance or staging.

5. **Purge-flag vs scan scalars — ACCEPT.**
   `version_bump_purged_to_zero` is gated on pre-purge `_has_superseded_corpus_staging` (`:2218-2236`, `:4628`, `:4714-4720`) so zero-to-zero transitions never flag a purge, and is cleared via `payload.pop("version_bump_purged_to_zero", None)` on a positive reintegration re-record (`:3261`). Meanwhile, `rows_scanned` and `truncated` persist from the dataset's latest harvest scan, with `final_payload.pop("truncated", None)` (`:4688`) guaranteeing provenance independence. The distinction is clearly documented in `_SCAN_SEMANTICS_NOTE` (`:5099-5114`) and surfaced in every manifest. Pass-2b recount (`:3217-3226`) also closes both +1 `records_saved` over-count edges.

6. **CI design — ACCEPT.**
   `.github/workflows/ci.yml` covers lint (`pyflakes`), a `3.11 / 3.13 / 3.14` matrix executing both freshness worlds (reusing `tests/test_remediation_r15.py::_write_stub_package`), the probe sentinel wired to `--expect-fixed` (exit 0 iff 0/13 confirmed) in every matrix cell, `--fail-under=85` coverage gate, and a best-of-3 `parallel_speed` leg — with zero network use at test time and an honest header disclosure (`:3-6`) that push execution cannot be verified offline. Does not give false confidence.

7. **Dependency ranges — ACCEPT.**
   Runtime dependencies (`huggingface_hub>=0.23.0,<2.0.0`, `datasets>=2.19.0`, `PyYAML>=6.0.1` in `requirements.txt` and `pyproject.toml`) are cleanly separated from `[project.optional-dependencies].dev` (`pytest>=8.0.0`, `pyflakes>=3.0.0`, `coverage>=7.6.0`), with `requires-python = ">=3.11"`. The dual-range `huggingface_hub` fallbacks (1.x `trending_score` + `expand=["cardData",...]` live-verified on 1.33.0; 0.x `trendingScore` + `TypeError`/`BadRequestError` double-tested in `test_remediation_r15.py`) are real, and `<2.0.0` is an honest ceiling. `datasets>=2.19.0` is backed by a dated CPython 3.14.6 install record (`datasets 5.2.0` / `pyarrow 26.0.1`, `pyproject.toml:23-30`).

8. **Module split — ACCEPT (recorded deferral).**
   `gemma_dataset_harvester.py` is 5,810 lines. Deferring the architectural split (revision stage / observability / state DB) to a dedicated future task is the right call: splitting inside an ops-baseline task would create unnecessary churn against 609 tests and 13 frozen probes. Routed to the A-1 residual-risk ledger.

9. **Open disposition items (D1–D7) — ACCEPT.**
   All 7 QAQC iter-2 dispositions (`R-16_iter2_qa.md` §7) are verified accurate and evidence-backed: D1 module split DEFER; D2 L-7 `server_close()` explicit DROP; D3 probe diff additive + CR=0 + 13 assertions untouched; D4 sentinel unit-pin gap ACCEPT via recorded decision; D5 `datasets` 3.14.6 documentary record ACCEPT; D6 `--timeout` help wording accurately quotes `"per-call timeout ... the repair retry gets its own equal budget"` and matches `:1392`, `:1417`, `:1431`, `:707`; D7 physical rowid-order DB comparison pin confirmed landed at `test_remediation_r14.py:1295,:1309`.

10. **Mandate discharge — ACCEPT (P3 closed; remediation mandate discharged).**
    With R-16 verified, bands P0–P3 are complete, probe tally is 0/13 (sentinel exit 0), test coverage is 99%, and all data-integrity invariants hold. Formal closure completes upon R-16 commit and the orchestrator-owned A-1 addendum recording the 9 residual-risk classes below.

### 4.2 Orchestrator flags adjudicated (`handoffs/R-16_auditor_handoff.md` §3.1)

- **Falsification method — CLOSED.**
  While QAQC's `conftest`-copy run (`0 passed / 0 failed / 30 error`) shared one setup root cause (`SCHEMA_CACHE_READS_ENABLED` absent at `c652532`), the orchestrator's strict run (test file only with base `conftest.py`, log `84`) yields **27 failed / 3 passed** (`27 >= 6`). The 3 passing tests (`test_logging_surface_preserves_console_lines`, `test_reintegration_re_record_records_saved_single_record`, `test_purge_own_tmp_branch_still_covers_crash_leftovers`) are legitimate regression guards, not broken feature detectors. Adequately falsified; no coder change required.
- **Speed wording — CARRY A-1.**
  The ~2.0 s slow mode did not reproduce in QAQC iter-2 (3.16–3.19x vs base 3.15–3.22x), orchestrator re-run (3.14–3.24x vs base 3.14–3.17x), or auditor suite run (passed). QAQC's `"environmental"` label overstates causation; the accurate record is **"not reproduced; tree-specificity neither confirmed nor refuted"**. Not a blocker for R-16; carried to A-1. `_SIM_LLM_MS`, the 3.0 threshold, and the worker count remain untouchable.

### 4.3 Review dimensions (`handoffs/R-16_auditor_handoff.md` §4)

1. **Root cause vs symptom:** Operational defect classes (concurrent writers, silent newline record splitting under `ensure_ascii=False`, CR/LF console injection, crash-torn `.tmp` accumulation across staging/manifest, sticky unrecoverable dead-letters/cache rows, and unpinned `run()`-seam leaks) are fixed structurally rather than patched for tested inputs.
2. **Data-integrity invariants:** Staging atomicity, compaction determinism, `content_index` split ownership, `content_category` derived cache, license audit trail, and `--revise` work-queue semantics are strengthened (`ensure_ascii=False` + newline-exact readers, pass-2b present-in-corpus recount, pre-purge gating, `.tmp` sweeps).
3. **Architectural coherence:** Fully consistent with R-9 manifest contracts (11-status freeze preserved; `scan_semantics` appended), R-13 cache + `--no-schema-cache` re-hydration through `parse_schema_map`, R-14 coordinator/worker seams (suite-wide `conftest.py` snapshot + cross-file witness), and R-15 two-world CI legs. Does not corner A-1 or future module splitting.
4. **New risk surface:** `O_CREAT|O_EXCL` lockfile + 7-day stale policy + `--unlock` are well-bounded; `--recover` / `--clear-schema-cache` never delete staging; `--no-schema-cache` still heals via `store_schema_map`; `_sanitize_single_line` bounds and flattens exception strings; `<2.0.0` `huggingface_hub` ceiling prevents silent 2.x breakage.
5. **Test adequacy:** The 30 tests in `tests/test_remediation_r16.py` (plus updated pins in `r6`/`r9`/`r14`/`r15`) test negative and boundary cases: held lock refusal + no-work proof, stale lock replacement, `--unlock` idempotence, `--revise` and `--recover` lock sharing, CR/LF hostile exception injection, zero-to-zero purge precision, reintegration flag clearance + scan scalar persistence, `x.np.bool` parity, U+2028/U+0085 round-trip, cross-file `records_saved` dedup, and cross-file seam witness.
6. **Craft:** `README.md`, `pyproject.toml`, `.github/workflows/ci.yml`, and module docblocks are truthful, well-scoped, and self-documenting.

---

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** CLEAN — `git diff --stat` vs HEAD `a682d76` = `10 files changed, 1165 insertions(+), 208 deletions(-)` (`.gitignore`, `README.md`, `gemma_dataset_harvester.py`, `qa_qc/probe_findings.py`, `requirements.txt`, `tests/conftest.py`, `tests/test_remediation_r14.py`, `tests/test_remediation_r15.py`, `tests/test_remediation_r6.py`, `tests/test_remediation_r9.py`). All untracked files within the allow-list (`.github/`, `pyproject.toml`, `tests/test_remediation_r16.py`, `qa_qc/reports/`, ignored `qwen-filesystem-mcp-reference.md`).
- **Byte-identity:** CLEAN — `tree_audit.py` checked 270 tracked files; only the 10 declared files differ from HEAD (7 pre-existing CRLF checkout-drift files reported as `INFO`).
- **EOL:** CLEAN — `tree_audit.py` checked all modified/untracked text files with CR = 0.
- **Coverage:** `99% (1666 stmts / 22 missed)` per orchestrator hashed log `20261129T1731Z` on the identical working-tree diff (>=85% gate).

---

## 6. Falsification results

- **QAQC gate 90 (`R-16_iter2_falsify.py`):** copied `tests/test_remediation_r16.py` + R-16 `tests/conftest.py` onto `c652532` worktree -> `0 passed / 0 failed / 30 error` (all 30 failed in setup on missing `gh.SCHEMA_CACHE_READS_ENABLED`).
- **Orchestrator strict gate 84 (`R-16_iter2_orchestrator_falsify.py`):** copied `tests/test_remediation_r16.py` only onto `c652532` worktree (base `conftest.py`) -> **27 failed / 3 passed** (`27 >= 6`), confirming 27 distinct feature-level failures and 3 valid regression guards. Adjudicated CLOSED.

---

## 7. Findings

Zero material findings (`REQUIRED-CHANGES: NONE`). Six non-blocking observations recorded:

1. `[observation] .github/workflows/ci.yml:73,78` — The `test` matrix legs run `pytest tests -q` without `-m "not parallel_speed"`, so the wall-clock R-14 speed test runs single-shot in all 6 matrix legs in addition to the dedicated best-of-3 `speed` job. Stricter rather than false confidence, though runner jitter could flake matrix legs once CI is active.
2. `[observation] gemma_dataset_harvester.py:5561-5577` — `--list-deadletters` queries all categories without filtering by `args.category` and omits `--category {cat}` from its recovery hint when `--category` is passed (read-only, non-destructive).
3. `[observation] gemma_dataset_harvester.py:5620-5653` — `_apply_verifier_strategies`, `RUN_PARALLEL_SETTINGS` assignment, and the absent `license_missing_policy` warning execute just before `_acquire_run_lock`; moving lock acquisition first avoids a pre-refusal warning on configs omitting `license_missing_policy`.
4. `[observation] gemma_dataset_harvester.py:3530` — `_sanitize_single_line` collapses CR/LF (blocking line-faking) but does not strip ANSI/other C0 control characters (acceptable for a single-operator local CLI).
5. `[observation] README.md:10` — Mentions Python `3.11/3.13` while `.github/workflows/ci.yml:61` runs `3.11/3.13/3.14` (superset; minor doc sync).
6. `[observation] handoffs/R-16_auditor_handoff.md:164` — Typo `R-16_iter1_audit.md` vs `qa_qc/reports/R-16_iter2_audit.md` in §1/:26, §6/:178, and §8/:245.

---

## 8. Open flags, suggestions, and residual-risk classes for A-1

### Suggestions
- Add `-m "not parallel_speed"` to the `.github/workflows/ci.yml` `test` matrix legs once CI is active so the best-of-3 `speed` job is the sole timing gate — **owner: future**
- Filter `--list-deadletters` by `target_cats` when `--category` is passed — **owner: future**
- Acquire the run lock before seam setup and the `license_missing_policy` warning in `run()` — **owner: future**
- Add a dedicated unit test pinning `qa_qc/probe_findings.py --expect-fixed` inverted exit semantics (D4) — **owner: future**
- Optional `--timeout` help precision (`"applied as urlopen's socket timeout"`, D6) and `README.md` CI matrix `3.11/3.13/3.14` sync — **owner: future**
- Execute a dedicated architectural module split for the 5,810-line `gemma_dataset_harvester.py` (D1) — **owner: future**
- Record all 9 residual-risk classes (including speed-leg status and D2 `server_close()` explicit drop) in the A-1 audit closure addendum — **owner: A-1**

### Band closure & residual-risk classes for A-1
- **P3 status:** closed (pending R-16 commit)
- **Mandate discharged:** yes
- **Residual-risk classes (9):**
  1. MinHash near-dup (`C-4` remainder, including decorated-variant split-flip)
  2. External auditor contracts (`dataset_freshness_auditor` real package absent; stub + canary only)
  3. Concurrency scope (`<state_db>.lock` 1:1 `output_dir <-> state_db` layout assumption + shared `HfApi` thread-safety assumption)
  4. Python-version behavior (`3.11`/`3.13` remote CI untested; local verification on `3.14.6` only)
  5. Legacy corpus migration (`ensure_ascii=False` non-ASCII byte-diff on re-materialization, lazy pre-R-8 license backfill, claimless legacy split reshuffle)
  6. Module size (5,810-line monolith deferred split)
  7. Live-harvest evidence (doubles-only suite; live Hub/LLM throughput & streaming re-measure pending)
  8. CI-never-run (no remote exists; owner push activation pending)
  9. Speed-leg intermittent slow mode (not reproduced in iter-2 QAQC, orchestrator, or auditor runs; tree-specificity neither confirmed nor refuted)

---

## 9. Return handoff

```
=== HANDOFF RETURN ===
TASK: R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI)
ROLE: AUDITOR
ITERATION: 2
MODE: A (repo access)
EXECUTED_BY: model
BASE_COMMIT: c652532
HEAD_AT_RETURN: a682d76
TREE_AT_RETURN: 10 modified, 104 untracked
REPORT_PATH: qa_qc/reports/R-16_iter2_audit.md
BATTERY:
  pytest:           PASS 609 passed, 1 skipped (607 passed + 1 skipped sandboxed; 2 localhost-HTTP tests passed unsandboxed in 2.10s)
  pyflakes:         PASS exit 0 (no output)
  probes-default:   0/13 confirmed, exit 1 (expected post-fix state)
  probes-sentinel:  PASS exit 0 (SENTINEL: all probes fixed (0 confirmed) - exit 0)
  scope:            CLEAN (10 tracked modified = declared set; 1165+, 208-; all untracked allowed)
  byte-identity:    CLEAN (270 tracked checked; only the 10 declared modified; 7 pre-existing CRLF checkout-drift INFO)
  eol:              CLEAN (CR = 0 in all modified/untracked text files)
  coverage:         99% (1666 stmts / 22 missed — orchestrator hashed log 20261129T1731Z on identical diff; not re-run by auditor)
CRITERIA:
  C1 "CI green on push"                     MET (static + local-equivalent) — .github/workflows/ci.yml parse-valid; all commands locally green; workflow header discloses offline limit; push activation pending remote
  C2 "no print() in library code"           MET — AST scan of gemma_dataset_harvester.py returns 0 print() calls; test_no_print_calls_in_library_code PASSED; pyflakes exit 0
  C3 "concurrent second instance exits with
      a clear message"                      MET — O_CREAT|O_EXCL lock exits 2 (RUN_EXIT_LOCKED) with one line naming holder mode/pid/started_at + lock path + --unlock guidance and zero work (test_second_instance_against_held_lock_exits_clearly + QAQC gate 89)
RULINGS:
  - 1 lockfile semantics     ACCEPT — O_CREAT|O_EXCL at <state_db>.lock, exit 2 no-work, finally release, 7-day age stale replacement, idempotent --unlock, shared with --revise/recovery; sound for single-operator local tool
  - 2 logging migration      ACCEPT — 0 print() calls, stdout StreamHandler rebound per run(), workers/library silent, _sanitize_single_line collapses CR/LF on console and manifest; sufficient against newline log injection
  - 3 ensure_ascii pairing   ACCEPT — _atomic_write_jsonl ensure_ascii=False paired atomically with newline-exact re.split readers (_read_jsonl, _read_jsonl_strict, _quarantine_torn_lines) and file-iteration _first_record; 0 live .splitlines() calls remain
  - 4 recovery CLI safety    ACCEPT — --recover/--clear-schema-cache/--no-schema-cache/--list-deadletters are lock-guarded, idempotent, scoped, and never delete staging or provenance
  - 5 purge-flag vs scalars  ACCEPT — version_bump_purged_to_zero gated on pre-purge _has_superseded_corpus_staging and cleared on positive reintegration re-record while rows_scanned/truncated persist; documented in manifest scan_semantics
  - 6 CI design              ACCEPT — 3.11/3.13/3.14 matrix, both freshness worlds, --expect-fixed sentinel in every cell, >=85% coverage gate, best-of-3 speed leg, no network, honest offline disclaimer; no false confidence
  - 7 dependency ranges      ACCEPT — runtime vs dev split clean; huggingface_hub>=0.23.0,<2.0.0 dual-range fallbacks real and tested; datasets>=2.19.0 backed by dated CPython 3.14.6 install record; Python >=3.11 defensible
  - 8 module split           ACCEPT — 5,810-line monolith deferral to a dedicated future architectural task accepted; out of R-16 acceptance scope and high churn risk if bundled
  - 9 disposition items      ACCEPT — D1-D7 QAQC iter-2 rulings verified accurate and evidence-backed (D1 defer, D2 explicit drop, D3 additive probe diff/CR=0, D4 recorded decision, D5 documentary record, D6 verified --timeout help, D7 landed physical rowid-order pin)
  - 10 mandate discharge     ACCEPT — P3 closed and original audit remediation mandate discharged (pending R-16 commit and orchestrator-owned A-1 closure addendum)
FLAGS_ADJUDICATED:
  - falsification method     CLOSED — orchestrator strict run (base conftest) yields 27 failed / 3 passed at c652532 (>=6 required); the 3 passing tests are legitimate regression guards; no coder change required
  - speed wording            CARRY A-1 — ~2.0s slow mode not reproduced in iter-2 QAQC, orchestrator, or auditor runs; accurate status is "not reproduced; tree-specificity neither confirmed nor refuted"; _SIM_LLM_MS, 3.0 threshold, and worker count remain untouchable
FINDINGS:
  1. [observation] .github/workflows/ci.yml:73,78 — test matrix legs run pytest without `-m "not parallel_speed"`, executing the wall-clock test single-shot 6x per push in addition to the best-of-3 speed job (stricter, not false confidence)
  2. [observation] gemma_dataset_harvester.py:5561-5577 — --list-deadletters queries all categories without filtering by args.category and omits --category from the hint when args.category is set (read-only, non-destructive)
  3. [observation] gemma_dataset_harvester.py:5620-5653 — seam setup and license_missing_policy warning run just before _acquire_run_lock; moving lock acquisition first avoids a pre-refusal warning on configs omitting license_missing_policy
  4. [observation] gemma_dataset_harvester.py:3530 — _sanitize_single_line collapses CR/LF but does not strip ANSI/other C0 control chars (acceptable for local operator tool)
  5. [observation] README.md:10 — states CI Python 3.11/3.13 while ci.yml:61 runs 3.11/3.13/3.14 (superset)
  6. [observation] handoffs/R-16_auditor_handoff.md:164 — typo R-16_iter1_audit.md vs qa_qc/reports/R-16_iter2_audit.md in §1, REPORT_PATH, and §8
REQUIRED-CHANGES: NONE
SUGGESTIONS:
  - Add `-m "not parallel_speed"` to the ci.yml test matrix legs once CI is active so the best-of-3 speed job is the sole timing gate — future
  - Filter --list-deadletters by target_cats when --category is passed — future
  - Acquire the run lock before seam setup and the license_missing_policy warning in run() — future
  - Add a unit test pinning qa_qc/probe_findings.py --expect-fixed inverted exit semantics (D4) — future
  - Optional --timeout help precision ("applied as urlopen's socket timeout", D6) and README.md CI matrix 3.11/3.13/3.14 sync — future
  - Execute a dedicated architectural module split for the 5,810-line gemma_dataset_harvester.py (D1) — future
  - Record all 9 residual-risk classes (including speed-leg status and D2 server_close() explicit drop) in the A-1 audit closure addendum — A-1
BAND_CLOSURE:
  - P3 status: closed
  - mandate discharged: yes
  - residual-risk classes for A-1: MinHash near-dup (C-4 remainder incl. decorated-variant split-flip); external auditor contracts (dataset_freshness_auditor real package absent, stub+canary only); concurrency scope (<state_db>.lock 1:1 layout assumption + shared HfApi thread-safety assumption); Python-version behavior (3.11/3.13 remote CI untested, local 3.14.6 only); legacy corpus migration (ensure_ascii=False non-ASCII byte-diff, lazy pre-R-8 license backfill, claimless legacy split reshuffle); module size (5,810-line monolith deferred split); live-harvest evidence (doubles-only suite, live throughput/streaming re-measure pending); CI-never-run (no remote yet, owner push activation pending); speed-leg intermittent slow mode (not reproduced, tree-specificity neither confirmed nor refuted)
UNVERIFIED:
  - GitHub Actions execution on push — ASSERTED (not executed; no remote exists; workflow statically valid and local command equivalents executed green)
  - Independent auditor coverage re-run — ASSERTED (not executed; orchestrator hashed log 20261129T1731Z verified 99% / 1666 stmts / 22 missed on identical diff)
  - Independent auditor both-world stub and base-worktree falsification re-runs — ASSERTED (not executed; orchestrator hashed logs 20261129T1740Z verified both-world 610 passed and strict falsify 27 failed / 3 passed at c652532)
VERDICT: APPROVE
=== END RETURN ===
```
