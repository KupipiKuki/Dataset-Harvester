# R-16 iteration 2 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI) |
| Role | QAQC (independent verifier; does not repair code) |
| Iteration | 2 |
| Mode | C — chat-only verifier + human executor |
| Executed by | human (owner), via `qa_qc/run_battery.py` |
| Independence | SUBSTITUTION — coder and QAQC are the same model; compensations 1–4 applied (handoff §1.1) |
| Base commit | `c652532` |
| HEAD at return | `e8fd64e` (`.git/refs/heads/master` = `e8fd64e9e8752013cdd30a262e7d424b5ce05b60`; manifest `head`) |
| Date (UTC) | 2026-11-29T16:49:54Z (governing run stamp `20261129T1649Z`) |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Python / platform | 3.14.6 / Windows-11-10.0.26300-SP0 (AMD64) |
| Working tree | DIRTY — 10 tracked modified (the §3 set), 67 untracked files (all within the §5 allow-list) |
| Manifest | `qa_qc/reports/logs/R-16_iter2_manifest_20261129T1649Z.json` |
| Report path | `qa_qc/reports/R-16_iter2_qa.md` (this file) |

**Compensations honoured (§1.1):** (1) the machine ran every gate through
`run_battery.py` / `tree_audit.py` — this report quotes only lines read from the
hashed logs; (2) evidence is hashed — every claim cites a log path whose sha256 is
in the manifest; (3) the orchestrator re-runs the battery and its run governs
(before any bookkeeping); (4) the adversarial duty was performed — the verifier
script `R-16_iter2_firsthand_test.py` attacks the implementation with negative
edges the shipped r16 tests do not pin (failure-path lock release, fresh-lock with
dead pid, staging byte-preservation under recovery, REJECTION-v1 zero-to-zero,
deeper codemod chains, live-record sweep survival, U+2029 round-trip, 3-way dedup,
seam witness).

**Mode C deviation (recorded):** unlike pure chat-only Mode C, the verifier had
filesystem-MCP **read** access to the repo and read the named logs directly from
disk (not transcribed from a chat paste), and **wrote this report** under
`qa_qc/reports/` (the §11 fence). Execution remained human; no source, test, probe,
or orchestrator artifact was modified. Compensation 3 (orchestrator re-run) still
governs.

**Governing run:** `20261129T1649Z`. An earlier iter-2 run (`20261129T0611Z`) is
retained on disk; its firsthand gate had 2 failures caused by auditor-script
fixture bugs (see §7 process disclosure). It is **not** cited as verdict evidence.

---

## 2. Commands run + trimmed output

All commands below were executed by the human in one `run_battery.py` invocation
(plus the four bespoke `--gate`/`--extra` scripts). Verbatim output lives in the
named logs (source of truth, README §8.2); full sha256 per log is in the manifest
and indexed below. `gated=True` rows count toward the battery exit code.

| # | slug | exit | gated | secs | key line (quoted from log) |
|---|---|---|---|---|---|
| 01 | pytest | 0 | ✓ | 81.1 | `609 passed, 1 skipped in 72.08s (0:01:12)` |
| 02 | pyflakes | 0 | ✓ | 0.8 | `(no output)` |
| 03 | probes-default | 1 | — | 3.0 | `PROBES COMPLETE: 0/13 suspected defects confirmed.` |
| 04 | probes-sentinel | 0 | ✓ | 2.9 | `SENTINEL: all probes fixed (0 confirmed) - exit 0` |
| 05 | help | 0 | ✓ | 2.7 | `usage: gemma_dataset_harvester.py [-h] [--config CONFIG] ...` |
| 06 | scope | 0 | ✓ | 0.1 | `M .gitignore` (10 tracked modified; untracked all allowed) |
| 07 | diff-head | 0 | ✓ | 0.1 | `10 files changed, 1165 insertions(+), 208 deletions(-)` |
| 08 | diff-base | 0 | ✓ | 0.1 | `29 files changed, 4315 insertions(+), 214 deletions(-)` |
| 09 | coverage-run | 0 | ✓ | 81.7 | `609 passed, 1 skipped in 76.54s (0:01:16)` |
| 10 | coverage-report | 0 | ✓ | 0.5 | `TOTAL 1666 22 99%` |
| 51 | speed1 | 0 | — | 30.5 | `serial 19.14s vs parallel 6.05s -> ratio 3.16x` |
| 52 | speed2 | 0 | — | 30.7 | `serial 19.19s vs parallel 6.07s -> ratio 3.16x` |
| 53 | speed3 | 0 | — | 30.6 | `serial 19.10s vs parallel 5.99s -> ratio 3.19x` |
| 61 | base_speed1 | 0 | — | 29.8 | `serial 19.06s vs parallel 6.05s -> ratio 3.15x` |
| 62 | base_speed2 | 0 | — | 29.3 | `serial 19.09s vs parallel 5.94s -> ratio 3.22x` |
| 63 | base_speed3 | 0 | — | 28.4 | `serial 19.01s vs parallel 5.90s -> ratio 3.22x` |
| 86 | extra_evidence | 0 | — | 1.0 | `=== R-16 iter2 disposition evidence ===` |
| 87 | extra_probe-diff | 0 | — | 0.0 | `diff --git a/qa_qc/probe_findings.py ...` |
| 88 | gate_tree-audit | 0 | ✓ | 26.2 | `TREE AUDIT: PASS` |
| 89 | gate_firsthand | 0 | ✓ | 5.3 | `12 passed in 3.35s` |
| 90 | gate_falsify | 0 | ✓ | 5.0 | `FALSIFY: PASS — 30 granular failures/errors at c652532 (>= 6 required)` |
| 91 | gate_bothworld | 0 | ✓ | 77.6 | `BOTHWORLD: PASS — suite green WITH stub dataset_freshness_auditor importable` |

**FAILING GATED COMMANDS: none.** (Digest, governing run.)

Trimmed decisive output (verbatim key lines):

```text
# 01 pytest
609 passed, 1 skipped in 72.08s (0:01:12)

# 03 probes-default (exit 1 is the EXPECTED post-fix state; all 13 lines [INFO])
PROBES COMPLETE: 0/13 suspected defects confirmed.

# 04 probes-sentinel
SENTINEL: all probes fixed (0 confirmed) - exit 0

# 88 tree-audit
[1] SCOPE        tracked modified : 10 (expected 10)  scope: PASS
                 untracked        : 67 (all allowed)  untracked: PASS
[2] BYTE-IDENTITY checked 270 tracked file(s); the only changes are the 10 declared file(s)  byte-identity: PASS
[3] EOL          checked 77 text file(s), 0 binary skipped  eol: PASS
TREE AUDIT: PASS

# 10 coverage-report
gemma_dataset_harvester.py    1666     22    99%   210-211, 215-216, 220-221, 232-233, 238-239, 2687, 2725, 5253-5254, 5268-5269, 5280-5281, 5312-5313, 5806, 5810
TOTAL                         1666     22    99%

# 89 firsthand
12 passed in 3.35s

# 90 falsify
# pytest exit: 1
# counts: 0 passed / 0 failed / 30 error
FALSIFY: PASS — 30 granular failures/errors at c652532 (>= 6 required)
# worktree removed: True

# 91 bothworld
IMPORT-TIME FLAG: True
610 passed in 68.81s (0:01:08)
BOTHWORLD: PASS — suite green WITH stub dataset_freshness_auditor importable
```

The single pytest skip is the freshness-auditor `importorskip` canary: it executes
for real in the both-world gate (609 + 1 = **610 passed** with the stub importable;
`ci.yml` stub leg reuses `tests/test_remediation_r15.py::_write_stub_package`).

### Log index (sha256, from the manifest)

```text
R-16_iter2_20261129T1649Z_01_pytest.log            a8d5b10baed2028a2757c946f005452f2a2d9870a90e73e7431e65ba4e4caefa
R-16_iter2_20261129T1649Z_02_pyflakes.log          67f988d954ff9c48367b0d20fab9d8a8f25be112cf6d418488af78903089d704
R-16_iter2_20261129T1649Z_03_probes-default.log    90e459a5c329d3e9cb57eadd4da2bd5d65acab8345b2e46a6810dc304542370d
R-16_iter2_20261129T1649Z_04_probes-sentinel.log   38331da10beb782d83fb592e0547dcbcba39a20ea38ef8a9329de66bbd13f932
R-16_iter2_20261129T1649Z_05_help.log              6a1eae5684469288a885a3b65fdc649a49784b5e434b88545ec413e7dcc2b3fc
R-16_iter2_20261129T1649Z_06_scope.log             34edbebf53a2101a247cdef588a4ca98f852b564b718a0e6077077541e1641a4
R-16_iter2_20261129T1649Z_07_diff-head.log         29ae39ef774e3c8031d143f6e4dddbcf01bff2b301ce6db5b0deb6a46319868c
R-16_iter2_20261129T1649Z_08_diff-base.log         5bc28d452038313cf37f5e587a9d2f990f18462bcd826723af5985516c1d8ecf
R-16_iter2_20261129T1649Z_09_coverage-run.log      abf895acc5f77b4263e4b47dbe2838c62d7ea594283d9b013cf4437937ec76d2
R-16_iter2_20261129T1649Z_10_coverage-report.log   1bcffe3a8f8fbe62b59cb8b38c03aab108a70bb1fe82822100dd6abf34aedbe0
R-16_iter2_20261129T1649Z_51_speed1.log            885f7ad560b18bc746d07d64a034e90ef505e78c39b5440afd57b27d6ae4f29d
R-16_iter2_20261129T1649Z_52_speed2.log            11067f86dc88b8ca919414c09500d4b8d6293180abf080275c66979082fd4f35
R-16_iter2_20261129T1649Z_53_speed3.log            a6acf69a76a632d9f2c91925102a069cb41d0d2b9d55ce61d45e7248867429fc
R-16_iter2_20261129T1649Z_61_base_speed1.log       cccf0862ad0b5bbf23ce95ce7825d01612dde937b61201d4baf17b61cf8ddf35
R-16_iter2_20261129T1649Z_62_base_speed2.log       db9c89902bd307a1bbe1481892f57440a8fbfad5b0ad27833b345b0f7b7a43d2
R-16_iter2_20261129T1649Z_63_base_speed3.log       66e6f19da41e10ffae71043461f62fd1f29c7e60c36548c9d890ff1939b31202
R-16_iter2_20261129T1649Z_86_extra_evidence.log    8af9b7e5af0d1ba102a6b926d964c8abedfc0f33311485785525f87297eebf73
R-16_iter2_20261129T1649Z_87_extra_probe-diff.log  09c2ba3d14767377775259fe92747471de69d7c442c67ec1498c14fdeb49b00f
R-16_iter2_20261129T1649Z_88_gate_tree-audit.log   71bd61392cd2ad18e22f41b33cb8f1c4a4e13b347fc470681ee8e77cce41ee52
R-16_iter2_20261129T1649Z_89_gate_firsthand.log    6113f378fc3cc7db3890e371c5873795a7d0c722ffba7fccaa726e348a962b4f
R-16_iter2_20261129T1649Z_90_gate_falsify.log      fdfb593a9df07f9f1050d7acd300ec72a23663f53e0ecd45987ef1e02ca13403
R-16_iter2_20261129T1649Z_91_gate_bothworld.log    590a1df1e0c9e625256dc14d6e574563ed9516b3cdbb8d9cf4e6178e9e5f1f31
```

---

## 3. Per-criterion table

| Criterion (verbatim) | Verdict | Evidence |
|---|---|---|
| C1 "CI green on push" | **MET (static + local-equivalent)** | `.github/workflows/ci.yml` is parse-valid; every step's exact command (pyflakes, matrix 3.11/3.13/3.14, `--expect-fixed` sentinel, coverage ≥85, both-world stub leg, speed best-of-3) mirrors a battery line executed green here. The workflow header itself records "CI-green-on-push is not verifiable from this offline repo". **No remote/push execution is claimed** (none exists). Residual is owner-side activation (§8 flag). |
| C2 "no print() in library code" | **MET** | `tests/test_remediation_r16.py::test_no_print_calls_in_library_code` PASSED in the full suite (log 01, 609 passed); pyflakes clean (log 02). |
| C3 "concurrent second instance exits with clear message" | **MET** | Firsthand `test_fresh_lock_with_dead_pid_still_refuses` + `test_exit_code_matrix` (log 89): second instance exits `2` (`RUN_EXIT_LOCKED`) with one line naming holder pid/mode/started + lock path + `--unlock` guidance, and does no work (`HfApi` never constructed; no state DB created). Shipped `test_second_instance_against_held_lock_exits_clearly` PASSED (log 01). |

---

## 4. Firsthand checks (all ten, executed)

Verifier script: `qa_qc/reports/R-16_iter2_firsthand_test.py` (12 adversarial tests,
gate 89, **12 passed**). Shipped pins: `tests/test_remediation_r16.py` (30 functions,
executed in the full suite, log 01). Items 9–10 are separate gates (90, 91).

### 4.1 Lockfile matrix — PASS
- Verifier (log 89): `test_lock_released_on_failure_exit_path` — all rank sources fail → `run()` rc **1** and the lock is still released (`not lock_path.exists()`); `test_fresh_lock_with_dead_pid_still_refuses` — a FRESH lock whose holder pid (999999) is dead still refuses (age-based, not pid-based), rc **2**, lock content unchanged, no state DB; `test_exit_code_matrix` — 0 success / 1 failure / 2 held, `--unlock` removes and is idempotent (rc 0 twice).
- Shipped (log 01): `test_second_instance_against_held_lock_exits_clearly`, `test_lock_released_after_run_and_second_run_proceeds`, `test_stale_lock_auto_replaced_with_warning`, `test_unlock_flag_force_removes_lock`, `test_revise_mode_shares_the_lock` — all PASSED.

### 4.2 Recovery CLI — PASS
- Verifier (log 89): `test_recover_preserves_staging_bytes_and_is_idempotent` — drives a dataset to `YIELD_EXHAUSTED`, then `--recover org/dead --category python` prints `RECOVERED org/dead: deleted 1 state row(s)`, staging tree **sha256-identical** before/after (non-vacuity guard `assert before`), `needs_harvest` True again, second `--recover` prints "nothing to do" (idempotent); `test_readonly_recovery_ops_preserve_staging_bytes` — `--list-deadletters` inventories the `YIELD_EXHAUSTED` row and `--clear-schema-cache` clears 1 cache row, both preserving staging bytes; `test_exit_code_matrix` — recover-no-rows and empty list-deadletters are rc 0.
- Shipped (log 01): `test_recover_requalifies_dead_letter_rows`, `test_recover_under_held_lock_exits_locked`, `test_list_deadletters_inventories_rows`, `test_clear_schema_cache_and_no_schema_cache_levers` — PASSED. Help (log 05) documents `--recover`/`--category`/`--dataset` scoping and "never deletes staging".

### 4.3 .tmp sweep — PASS
- Verifier (log 89): `test_sweep_removes_torn_tmp_but_preserves_live_staging` — plants torn `*.jsonl.tmp` in staging + quarantine and a `*.jsonl.corrupt.tmp`, plus a LIVE corpus-staging record for an out-of-set dataset; after `harvest_category`, every `*.tmp` in both dirs is gone, the live record **survives** (materialized into train/eval by compaction, or intact in staging), and torn content never materializes as a record.
- Shipped (log 01): `test_sweep_removes_crash_tmp_files_both_classes`, `test_run_sweeps_crash_torn_manifest_tmp`, `test_dataset_revision_tmp_sweep_helper_exists`, `test_purge_own_tmp_branch_still_covers_crash_leftovers` — PASSED.

### 4.4 Purge-flag matrix — PASS
- Verifier (log 89): `test_zero_to_zero_via_rejection_v1_never_flags_purge` — v1 `REJECTED_BY_GEMMA` (no staging ever) → v2 accepted-but-all-oversize with `--no-schema-cache` (fresh verdict) → `HARVESTED_EMPTY`, version changed, **no** `version_bump_purged_to_zero` in `schema_json`.
- Shipped (log 01): `test_version_bump_zero_to_zero_never_flags_purge`, `test_reintegration_clears_purge_flag_keeps_scan_scalars` — PASSED (reintegration re-record clears the flag; `rows_scanned`/`truncated` persist).

### 4.5 ensure_ascii=False round-trip — PASS
- Verifier (log 89): `test_u2029_record_round_trips_staging_and_compaction` — a record carrying raw U+2029 (and U+0085 / U+2028) is written via `_atomic_write_jsonl`: raw UTF-8 bytes present, no `\u2029` escape, `splitlines()` would shred it (>1 line); `_read_jsonl` returns exactly **one** record equal to the original; after `_compact_category`, train+eval materialize exactly one byte-identical record.
- Shipped (log 01): `test_unicode_record_round_trips_staging_and_compaction` (U+2028 + U+0085), `test_strict_reader_and_corrupt_hygiene_newline_exact` — PASSED. `ensure_ascii=False` is paired with the newline-exact readers (README §9 rail).

### 4.6 Codemod parity guard — PASS
- Verifier (log 89): `test_codemod_skips_deeper_attribute_chains` — `o.a.b.np.bool` and `x.numpy.int` are **not** rewritten (`revised == nested`, `rules == []`, `check_freshness` True); plain `np.int` **is** rewritten (`np.int->int`, freshness False).
- Shipped (log 01): `test_codemod_skips_attribute_position_qualifiers` — PASSED.

### 4.7 Seam witness — PASS
- Verifier (log 89): `test_seam_sticky_within_run` — a real `run(--workers 4 --no-schema-cache)` with a verifier-carrying config leaves `RUN_PARALLEL_SETTINGS["workers"]==4`, `FRESHNESS_STRATEGIES["python"]=="passthrough"`, `SCHEMA_CACHE_READS_ENABLED is False` within the test; `test_seam_witness_direct_caller_sees_serial_baseline` — a later direct `fetch_top_datasets` sees the import-time baseline (`workers==1`, defaults restored, cache True) and constructs **no** `ThreadPoolExecutor`.
- Shipped cross-file pair (log 01): `test_run_owned_seams_rewritten_stickily_within_the_test`, `test_witness_direct_caller_sees_serial_baseline_after_run` — PASSED.

### 4.8 records_saved re-record — PASS
- Verifier (log 89): `test_records_saved_dedup_three_sharing_datasets` — three datasets share identical content; after `revise_category`, `revised_records==1` and the re-recorded `org/ccc` row has `records_saved==1` (shared content materializes once).
- Shipped (log 01): `test_reintegration_re_record_records_saved_single_record`, `test_recount_dedups_cross_file_content` — PASSED.

### 4.9 Falsification (≥6) — PASS
Gate 90; see §6.

### 4.10 Both-world battery — PASS
Gate 91: `IMPORT-TIME FLAG: True`, **610 passed** with the contract-plausible stub
`dataset_freshness_auditor` importable on `PYTHONPATH` (reuses r15's
`_write_stub_package`). `BOTHWORLD: PASS`.

---

## 5. Scope / byte-identity / EOL / coverage

**Scope (logs 06, 07, 88).** Tracked modified = exactly the 10 §3 files:
`.gitignore`, `README.md`, `gemma_dataset_harvester.py`, `qa_qc/probe_findings.py`,
`requirements.txt`, `tests/conftest.py`, `tests/test_remediation_r14.py`,
`tests/test_remediation_r15.py`, `tests/test_remediation_r6.py`,
`tests/test_remediation_r9.py`. `git diff --stat` vs HEAD = **10 files, 1165
insertions, 208 deletions** (matches §3 verbatim). Untracked (67 files) all within
the §5 allow-list: `.github/`, `pyproject.toml`, `tests/test_remediation_r16.py`,
`qa_qc/reports/` (evidence), `qwen-filesystem-mcp-reference.md` (pre-existing owner
file, ignored). `git diff --stat c652532` = 29 files / 4315+ / 214− spans the
workflow commits and is **not** R-16 scope drift (§3).

**Byte-identity (log 88).** 270 tracked files checked; the only content changes are
the 10 declared files. PASS. 7 pre-existing files carry CRLF checkout drift but are
content-identical to HEAD (INFO, not a task change): `Dataset_Harvester_planning
reference.md`, `qa_qc/reports/R-10_iter1_verify.py`, `R-10_iter3_verify.py`,
`R-12_iter1_module.diff`, `R-13_iter1_probe_out.txt`, `R-13_iter1_verify_out.txt`,
`R-9_iter1_verify.py`.

**EOL (log 88).** 77 modified/untracked text files checked, CR = 0 in every one.
PASS.

**Coverage (logs 09, 10).** 99% (1666 stmts / 22 missed), ≥85% gate. Missing lines:
`210-211, 215-216, 220-221, 232-233, 238-239, 2687, 2725, 5253-5254, 5268-5269,
5280-5281, 5312-5313, 5806, 5810` (import fallbacks, lockfile edge branches, and
main-guard/exit paths).

---

## 6. Falsification results

**Method (gate 90, `R-16_iter2_falsify.py`).** Temporary `git worktree` at `c652532`;
copied the untracked `tests/test_remediation_r16.py` and the R-16 `tests/conftest.py`
into it (per §5.2); ran `python -m pytest tests/test_remediation_r16.py -q` against
the **unmodified** base module; removed the worktree (`worktree removed: True`).

**Result.** pytest exit **1**; counts **0 passed / 0 failed / 30 error**; 30 granular
per-test ids (≥6 required). The module **imported** and the file **collected** (30
items) — this is not an import/collection failure. Every error is at individual test
**setup**: the copied R-16 autouse conftest fixture `_restore_run_owned_seams` reads
`gh.SCHEMA_CACHE_READS_ENABLED`, which does not exist on the base module →
`AttributeError: module 'gemma_dataset_harvester' has no attribute
'SCHEMA_CACHE_READS_ENABLED'` (`tests/conftest.py:121`). `AttributeError` traceable to
missing R-16 behaviour is explicitly acceptable under §5.2.

Quoted failure ids (≥6):
```text
ERROR tests/test_remediation_r16.py::test_no_print_calls_in_library_code
ERROR tests/test_remediation_r16.py::test_second_instance_against_held_lock_exits_clearly
ERROR tests/test_remediation_r16.py::test_stale_lock_auto_replaced_with_warning
ERROR tests/test_remediation_r16.py::test_recover_requalifies_dead_letter_rows
ERROR tests/test_remediation_r16.py::test_version_bump_zero_to_zero_never_flags_purge
ERROR tests/test_remediation_r16.py::test_codemod_skips_attribute_position_qualifiers
ERROR tests/test_remediation_r16.py::test_unicode_record_round_trips_staging_and_compaction
ERROR tests/test_remediation_r16.py::test_witness_direct_caller_sees_serial_baseline_after_run
```
`FALSIFY: PASS — 30 granular failures/errors at c652532 (>= 6 required)`.

**Transparency note (§8 flag):** the 30 errors share one root cause (the R-16 seam
fixture referencing a base-absent attribute). They are granular, per-test, and
traceable to missing R-16 surface, satisfying §5.2; the shared root cause is recorded
rather than hidden.

---

## 7. Dispositions and failures

### Dispositions (handoff §8 — ruling + evidence)

1. **Module split plan — DEFER.** Module is **5810 lines** (log 86 D1). No split-plan
   document exists; the filename/heading scan hits only workflow prose
   (`handoffs/*`, `PROJECT_STATE_HANDOFF.md`, `qa_qc/cycle_log.md`,
   `REMEDIATION_PLAN.md`, `R-16_qaqc_return.md`). A split is an architectural task
   outside R-16's acceptance criteria; recorded deferral to a future task. Not an
   unmet required change.

2. **L-7 `server_close()` — ACCEPT (explicit drop recorded, the §8.2 alternative).**
   `tests/test_harvester.py`: `HTTPServer` at :131, `serve_forever` on a
   `daemon=True` thread at :133, `server.shutdown()` at :218; **no** `server_close()`
   (log 86 D2). `shutdown()` stops the serve loop; the daemon thread and socket are
   released at process exit; the suite is green twice (plain + coverage) with no
   observed leak. This is test hygiene, not an R-16 acceptance criterion, and QAQC is
   fenced from editing tests. The drop is recorded here, resolving iteration 1's
   REQUIRE-CHANGE+PASS contradiction (F6). Optional future hygiene task flagged.

3. **Probe EOL / assertion stability — ACCEPT.** `git diff -U0 -- qa_qc/probe_findings.py`
   (logs 87, 86 D3) has three hunks: a +13-line exit-code docstring, the `REPO` argv
   line replaced by a 5-line block that strips `--expect-fixed` and **preserves the
   default** `REPO` semantics, and a +9-line sentinel exit. **No hunk touches the 13
   probe checks** (the single removed line is the argv assignment, not a probe
   assertion). EOL CR=0 confirmed by tree-audit (log 88). Additive-only except the
   semantics-preserving argv refactor.

4. **Sentinel test coverage — ACCEPT (recorded decision, §8.4 "acceptable with a
   recorded decision").** No unit test pins the inverted `--expect-fixed` exit
   semantics (log 86 D4: "(no test pins --expect-fixed exit semantics)"). The
   semantics are exercised by execution: this battery's `probes-sentinel` gate
   (exit 0, log 04) and `probes-default` (exit 1, 0/13, log 03), and CI runs
   `--expect-fixed` in every matrix cell (`ci.yml`). Decision: no dedicated pin
   required for R-16; a future hygiene test is recommended (§8 flag).

5. **`datasets` evidence — ACCEPT (documentary record, §8.5 option).**
   `pyproject.toml:23-30` records a dated (2026-11-28) live install on CPython
   **3.14.6**: `datasets 5.2.0` with `pyarrow 26.0.1` (cp314 wheels); the `>=2.19.0`
   floor is kept and no ceiling pinned (log 86 D5). The battery itself ran on 3.14.6
   (manifest). The record is specific, dated, and falsifiable; accepted. Optional
   future CI artifact capture flagged.

6. **`--help` wording — ACCEPT.** Actual shipped text (log 05, verbatim):
   > `--timeout TIMEOUT  R-14: per-call timeout in seconds for every Gemma`
   > `chat-completion HTTP call; the repair retry gets its own equal budget (default: 60.0).`

   Verified against the implementation (log 86 D6): `urlopen(req, timeout=timeout)`
   at `gemma_dataset_harvester.py:1392`; the initial call (:1417) and the repair retry
   (:1431) **both** pass `timeout=timeout` → "the repair retry gets its own equal
   budget" is exactly true; default `GEMMA_TIMEOUT_SECONDS = 60.0` (:707, :5451).
   "Per-call" is the operator-facing name for the timeout applied to each call; the
   module's own comments (:690-692, :1354, :3550-3551) disclose that it is urlopen's
   **socket-level (per-socket-operation)** bound. The help makes no wall-clock-total
   claim, and its retry-budget/default claims are true. Iteration 1's error (F7) was
   **misquoting** the text as "per-socket-operation", not the shipped wording itself.
   Optional precision improvement flagged (§8), not required.

7. **Order-insensitive DB comparison grep pin — ACCEPT (landed).**
   `tests/test_remediation_r14.py` pins a **physical rowid-order** comparison:
   header :32-46 ("PHYSICAL row order (SELECT rowid, *, NO sorting)"),
   `SELECT rowid, * FROM {table}` at :1295, divergence message "(physical rowid
   order; first divergence: ...)" at :1309; the r11 grep-acceptance pin lives at
   `tests/test_remediation_r11.py:959-1072` (log 86 D7). Iteration 1's DEFER ("not
   explicitly pinned") is contradicted by the shipped text; corrected here.

### Failures

**NONE.** Every gated command exited 0; every firsthand item and disposition is
executed, clean, and internally consistent. No §9 FAIL trigger is present.

### Process disclosure (adversarial duty, compensation 4)

The earlier iter-2 run `20261129T0611Z` (manifest retained on disk) returned
**2 failed / 10 passed** on the firsthand gate (log
`R-16_iter2_20261129T0611Z_89_gate_firsthand.log`). Both failures were **bugs in the
verifier's own fixtures**, not R-16 defects:
- `test_recover_preserves_staging_bytes_and_is_idempotent` drove the dead-letter with
  `RAW_MAP`, whose 4-line slicing window silently drops a 2–3 line record →
  `HARVESTED_EMPTY`, no quarantine staging, so the byte-preservation assert was
  vacuous. Corrected to drive with `CONTENT_MAP` (generic path → genuine quarantine),
  with a non-vacuity guard added to the sibling read-only test.
- `test_sweep_removes_torn_tmp_but_preserves_live_staging` asserted a live `.jsonl`
  file *stays in staging* after a full category pass; staging is a transient intake
  that compacts into train/eval, so the file is legitimately consumed. Corrected to
  assert the live **record survives** (the real no-data-loss contract).

The corrected script (`R-16_iter2_firsthand_test.py`) is **12/12 green** in the
governing run `20261129T1649Z`. This is the adversarial duty working as intended: the
script attacked the implementation and exposed its own wrong assumptions, which were
corrected against the shipped semantics. No R-16 code was implicated or modified.

---

## 8. Open flags for the next role (auditor)

### Prior-item reconciliation (iteration 1 → iteration 2)

| Prior item | Status | Evidence |
|---|---|---|
| F1 no evidence file (REPORT_PATH NONE) | CLOSED | this report + hashed logs/manifest `R-16_iter2_manifest_20261129T1649Z.json` |
| F2 byte-identity ASSERTED | CLOSED | tree-audit gate executed, byte-identity PASS (log 88) |
| F3 EOL ASSERTED | CLOSED | tree-audit gate executed, EOL PASS CR=0 (log 88) |
| F4 falsification ASSERTED | CLOSED | falsify gate executed, 30 granular errors at c652532 (log 90) |
| F5 firsthand answered by code review | CLOSED | 12 adversarial tests executed (log 89) + shipped r16 suite (log 01); items 9/10 via gates 90/91 |
| F6 REQUIRE-CHANGE + PASS inconsistency | CLOSED | D2 resolved via explicit drop record (ACCEPT); no REQUIRE-CHANGE remains |
| F7 false --timeout rationale | CLOSED | D6 quotes the actual shipped help text (log 05) and rules on real implementation sites |
| F8 C1 marked MET while CI never ran | CLOSED | C1 now claims static validity + local equivalents only; no CI execution asserted |

### Flags (judgment calls, explicitly not failures)

- **Speed slow-mode history.** The §6 slow mode (2.28–2.37x, parallel 8.05–8.40s) did
  **not** reproduce in this run on either tree (R-16 3.16/3.16/3.19x, base
  3.15/3.22/3.22x; 0/3 fail each). No change to the test, the 3.0 threshold,
  `_SIM_LLM_MS`, or the worker count was made or proposed (ratified parameters). If
  the slow mode recurs, the §6 measurement table is the baseline.
- **Falsification root cause.** The 30 base errors share one root cause (the copied
  R-16 conftest seam fixture → `AttributeError` at setup). Granular per-test,
  import/collection OK → satisfies §5.2; recorded for transparency.
- **D4 sentinel pin gap.** No unit test pins the inverted exit semantics; recorded
  decision accepts CI + battery execution for R-16; recommend a future hygiene pin.
- **D6 optional precision.** The `--timeout` help could add "applied as urlopen's
  socket timeout" for extra precision; judgment call, not a required change.
- **D2 drop.** `server_close()` absence recorded as an explicit drop; optional future
  test-hygiene task.
- **C1 residual.** Actual push / GitHub Actions execution awaits a remote (owner-side
  activation); not claimed here.
- **Mode C deviation.** Verifier had filesystem-MCP read access (logs read directly
  from disk) and wrote this report under `qa_qc/reports/`; execution remained human;
  orchestrator re-run still governs (compensation 3).

### Speed leg — every sample, in order (§6.2)

Taken via the §5 prescribed `--speed 3 --speed-base 3` (this tree ×3, then `c652532`
worktree ×3), same machine conditions, `-q -s` so the ratio prints on a pass;
28 LLM calls @ 550ms, workers=4 per sample.

| Tree | # | serial (s) | parallel (s) | ratio | result | log |
|---|---|---|---|---|---|---|
| R-16 | 1 | 19.14 | 6.05 | 3.16x | PASS | 51 |
| R-16 | 2 | 19.19 | 6.07 | 3.16x | PASS | 52 |
| R-16 | 3 | 19.10 | 5.99 | 3.19x | PASS | 53 |
| c652532 | 1 | 19.06 | 6.05 | 3.15x | PASS | 61 |
| c652532 | 2 | 19.09 | 5.94 | 3.22x | PASS | 62 |
| c652532 | 3 | 19.01 | 5.90 | 3.22x | PASS | 63 |

**Ruling: environmental (historical slow mode not reproduced).** Both trees are tight
and overlapping (parallel 5.90–6.07s; serial stable 19.01–19.19s); the §6 slow mode is
absent. No R-16-specific regression is demonstrated; the speed leg is not failed.

### UNVERIFIED

- GitHub Actions execution on push — no remote exists; C1 rests on static validity +
  local-equivalent gates (owner-side activation pending). This is not a required
  battery check of this iteration; nothing else is left unexecuted.

---

## 9. Return handoff

```
=== HANDOFF RETURN ===
TASK: R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI)
ROLE: QAQC
ITERATION: 2
MODE: C (chat-only verifier + human executor; verifier read logs via filesystem MCP and wrote this report under qa_qc/reports/)
EXECUTED_BY: human
INDEPENDENCE: SUBSTITUTION (coder and QAQC same model; compensations 1-4 applied)
BASE_COMMIT: c652532
HEAD_AT_RETURN: e8fd64e
TREE_AT_RETURN: 10 modified, 67 untracked (all within §5 allow-list; tree-audit count)
REPORT_PATH: qa_qc/reports/R-16_iter2_qa.md
BATTERY:
  pytest:           PASS 609 passed, 1 skipped (72.08s)
  pyflakes:         PASS exit 0, no output
  probes-default:   0/13 confirmed, exit 1 (expected post-fix state)
  probes-sentinel:  PASS exit 0 (SENTINEL: all probes fixed)
  tree-audit:       PASS exit 0 (scope / byte-identity / EOL all PASS)
  scope:            CLEAN (10 tracked modified = §3 set; untracked all allowed)
  byte-identity:    CLEAN (270 tracked checked; only the 10 declared changed)
  eol:              CLEAN (77 text files, CR=0; 7 pre-existing CRLF checkout-drift INFO)
  coverage:         99% (1666 stmts / 22 missed)
  falsification:    0 passed / 0 failed / 30 error at c652532 — PASS (>=6 granular; import+collection OK)
CRITERIA:
  C1 "CI green on push"                     MET (static + local-equivalent) — ci.yml valid; every CI step's command executed green locally; no remote/push claimed (workflow header records offline limit)
  C2 "no print() in library code"           MET — test_no_print_calls_in_library_code PASSED (battery); pyflakes clean
  C3 "concurrent second instance exits with
      a clear message"                      MET — firsthand rc2 + one line naming holder/pid/mode/started + lock path + --unlock guidance; no work done (HfApi never constructed)
PRIOR_ITEMS:
  - F1 no evidence file (REPORT_PATH NONE)        CLOSED — this report + hashed logs/manifest (R-16_iter2_manifest_20261129T1649Z.json)
  - F2 byte-identity ASSERTED                     CLOSED — tree-audit gate executed, byte-identity PASS (log 88)
  - F3 EOL ASSERTED                               CLOSED — tree-audit gate executed, EOL PASS CR=0 (log 88)
  - F4 falsification ASSERTED                     CLOSED — falsify gate executed, 30 granular errors at c652532 (log 90)
  - F5 firsthand answered by code review          CLOSED — 12 adversarial tests executed (log 89) + shipped r16 suite (log 01); items 9/10 via gates (logs 90/91)
  - F6 REQUIRE-CHANGE + PASS inconsistency        CLOSED — D2 resolved via explicit drop record (ACCEPT); no REQUIRE-CHANGE remains
  - F7 false --timeout rationale                  CLOSED — D6 quotes actual shipped help text (log 05) and rules on real implementation sites
  - F8 C1 marked MET while CI never ran           CLOSED — C1 now claims static validity + local equivalents only; no CI execution asserted
SPEED_LEG:
  - R-16 samples:   3.16x, 3.16x, 3.19x -> 0 fail
  - c652532 samples: 3.15x, 3.22x, 3.22x -> 0 fail
  - ruling: environmental (historical slow mode not reproduced) — both trees tight and overlapping (parallel 5.90-6.07s); §6 slow mode (8.05-8.40s) absent; ratified parameters untouched
FIRSTHAND:
  - 1 lockfile matrix        PASS — rc1 failure-path release; fresh dead-pid lock rc2 no-work; 0/1/2 matrix; --unlock idempotent (logs 89, 01)
  - 2 recovery CLI           PASS — recover deletes state row, staging sha256 identical, idempotent; read-only ops preserve bytes; held-lock refusal (logs 89, 01, 05)
  - 3 .tmp sweep             PASS — torn .tmp/.corrupt.tmp removed in both dirs; live record survives compaction; torn content never materializes (logs 89, 01)
  - 4 purge-flag matrix      PASS — REJECTION-v1 zero-to-zero never flags purge; reintegration clears flag, scan scalars persist (logs 89, 01)
  - 5 ensure_ascii round-trip PASS — raw U+2029/U+0085/U+2028 one record staging->compaction->re-read byte-identical (logs 89, 01)
  - 6 codemod parity guard   PASS — o.a.b.np.bool / x.numpy.int untouched; plain np.int rewritten (logs 89, 01)
  - 7 seam witness           PASS — within-run sticky (workers 4/passthrough/cache off); later direct caller sees workers==1 baseline, no pool (logs 89, 01)
  - 8 records_saved re-record PASS — 3-way shared content dedups to records_saved==1; revised_records==1 (logs 89, 01)
  - 9 falsification (>=6)    PASS — 30 granular setup errors at c652532, AttributeError on missing R-16 surface (log 90)
  - 10 both-world battery    PASS — 610 passed with stub dataset_freshness_auditor importable (log 91)
DISPOSITIONS:
  - 1 module split plan      DEFER — 5810 lines confirmed; no split-plan doc; out of R-16 acceptance scope; recorded deferral to future architectural task (log 86 D1)
  - 2 L-7 server_close()     ACCEPT — explicit drop recorded (§8.2 alternative): shutdown() at test_harvester.py:218 stops daemon serve_forever thread (:133); socket released at process exit; suite green twice; not an R-16 criterion (log 86 D2)
  - 3 probe EOL/assertions   ACCEPT — diff -U0 additive except semantics-preserving REPO argv refactor; 13 probe checks untouched; CR=0 (logs 87, 86 D3, 88)
  - 4 sentinel test coverage ACCEPT — recorded decision: no dedicated exit-semantics pin required for R-16; sentinel exercised by CI + this battery (sentinel exit 0 / default exit 1); future pin recommended (logs 86 D4, 04, 03; ci.yml)
  - 5 datasets evidence      ACCEPT — dated documentary record: datasets 5.2.0 / pyarrow 26.0.1 cp314 wheels on CPython 3.14.6 (2026-11-28); battery ran on 3.14.6 (log 86 D5; manifest)
  - 6 --help wording         ACCEPT — actual text: "per-call timeout in seconds for every Gemma chat-completion HTTP call; the repair retry gets its own equal budget (default: 60.0)"; retry budget verified at :1417/:1431, default 60.0 at :707; socket-level mechanism disclosed in module comments :690-692/:3550-3551; iter-1 misquote corrected (logs 05, 86 D6)
  - 7 DB-order grep pin      ACCEPT — landed: physical rowid-order comparison, SELECT rowid * NO sorting (test_remediation_r14.py:1295/:1309, header :32-46); r11 grep acceptance :959-1072 (log 86 D7)
FAILURES:            # none — VERDICT is PASS
FLAGS_FOR_AUDITOR:
  - Speed slow-mode (2.28-2.37x) from §6 history did not reproduce in this run (both trees 0/3 fail); no test/threshold/_SIM_LLM_MS/worker changes made or proposed; if it recurs, the §6 table is the baseline.
  - Falsification's 30 base errors share one root cause: the copied R-16 conftest autouse fixture hits AttributeError (SCHEMA_CACHE_READS_ENABLED) at each test's setup. Import and collection succeeded; errors are granular per-test and traceable to missing R-16 surface — satisfies §5.2; noted for transparency.
  - D4: no unit test pins the sentinel's inverted exit semantics; recorded decision accepts CI+battery execution for R-16; recommend a future hygiene pin.
  - D6: optional precision — help could add "applied as urlopen's socket timeout"; judgment call, not a required change.
  - D2: server_close() drop recorded; optional future test-hygiene task.
  - C1 residual: actual push/CI execution awaits a remote (owner-side activation); not claimed here.
  - Mode C deviation: verifier had filesystem-MCP read access (logs read directly from disk, not transcribed) and wrote this report under qa_qc/reports/; execution remained human; orchestrator re-run still governs (compensation 3).
  - Process disclosure: earlier iter-2 run 20261129T0611Z had 2 firsthand failures caused by auditor-script fixture bugs (RAW_MAP slicing dropped the quarantine payload; sweep asserted file location instead of record survival). Corrected against shipped semantics; governing run 20261129T1649Z is 12/12 green. No R-16 defect implicated.
UNVERIFIED:
  - GitHub Actions execution on push — no remote exists; C1 rests on static validity + local-equivalent gates (owner-side activation pending). Not a required battery check of this iteration.
VERDICT: PASS
=== END RETURN ===
```
