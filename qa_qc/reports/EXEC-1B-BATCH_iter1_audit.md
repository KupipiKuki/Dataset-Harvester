> Persisted 2026-12-14 by the Architect from the read-only `vibe_audit.ps1` dispatch
> (Mistral Large 4, `mistral-large-4-0`; evidence `%TEMP%\opencode\vibe\EXEC-1B-BATCH-audit-1b\evidence`;
> `tree_unchanged: true`, `outcome: finished`, exit 0). A prior audit dispatch
> (`EXEC-1B-BATCH-audit-1`) hit its 40-turn cap polling the full probe; this run
> used a tightened read-first brief.

All evidence gathered. The tree is unchanged by my audit (9 modified tracked files ΓÇö exactly the enumerated set, 0 untracked; CA repo clean). Here is the complete report body.

---

# AUDIT REPORT ΓÇö EXEC-1B-BATCH iteration 1 (AUDITOR, read-only)

**Base:** `aa3fc19` ┬╖ **HEAD at return:** `32fa0f3` ┬╖ **Tree:** 9 modified tracked files (exactly `gemma_dataset_harvester.py` + `tests/test_exec1b_io_exec.py` + the 7 forced version-pin files), 0 untracked ┬╖ **CA repo** (`C:\Git\Corpus Architect`): clean.

## Method
Read the binding contract, design record, QAQC report, probe source, and coder handoff B1ΓÇôB8 in full; read the entire harness block of `gemma_dataset_harvester.py` (lines 3190ΓÇô4000: posture prose, constants, gate, driver source, `_io_exec_run_record`, `_freshness_io_exec`); diffed vs `aa3fc19`; AST-compared test functions; re-ran only short targeted commands (pyflakes, `--help`, version import, `pytest -k` subset ΓÇö 28 passed in 7.5 s). Full suite and probe NOT re-run per execution rules; their QAQC-observed results (1266 passed / 1 skipped; probe 28/28) are cited as QAQC evidence.

## Findings per dimension

- **B1/B2 ΓÇö MET.** One `subprocess.run` per record with argv `[sys.executable, "-I", "-B", driver.py, candidate.py, inputs.json]`, `capture_output=True`, `timeout=EXEC1B_RECORD_BUDGET_SECONDS`, `cwd=work_dir`, `env=_io_exec_child_env()`, `stdin=DEVNULL` (`gemma_dataset_harvester.py:3821-3829`). `inputs.json` is written as `json.dump([pair_input for pair_input, _ in pairs], handle)` (line 3818) ΓÇö inputs only; expected outputs stay in the parent. `_IO_EXEC_DRIVER_SOURCE` (3672ΓÇô3747) is a fixed harness string: per-pair fresh globals with `"__builtins__": dict(builtins.__dict__)`, `sys.argv=[candidate_path]`, StringIO stdin/stdout/stderr, `exec(compile(...))`, `SystemExit` (NoneΓåÆ0, intΓåÆcode, otherΓåÆ1 + bounded stderr), `BaseException`ΓåÆcode 1 + bounded traceback, restore in `finally`, one JSONL line `{"index","returncode","stdout","stderr"}` on the **real** stdout (captured as `real_stdout` before any exec) + flush, `g = None`. Probe spy observed `calls=1` with the exact shape; `test_batch_one_child_per_record_and_driver_argv` pins it.
- **B3 ΓÇö MET.** `EXEC1B_PAIR_TIMEOUT_SECONDS` removed (import check: `hasattr` False; only prose mentions). Budget 10.0. Zero/negative-budget guard at line 3791 sits **before** `mkdtemp` (line 3804) ΓåÆ zero writes, zero spawns, reason names `0/N` + budget. `TimeoutExpired` keeps `exc.stdout` decoded `utf-8, errors="replace"`, `timeouts += 1`; the evaluation loop takes the first pair without a result as the failure point (`timed out after k/N (pair k has no result)` vs `child exited rc after k/N`). `subprocess.run` kills/reaps ΓÇö `test_timeout_leaves_no_orphan_child` does a real process census asserting no `candidate.py` process survives.
- **B4 ΓÇö MET.** Protocol parse ignores malformed lines, non-dicts, bool/non-int/out-of-range indices, and shape-missing results. Per-pair in-order evaluation: missing ΓåÆ fail+break; `returncode != 0` ΓåÆ bounded `exited` reason (stderr/expected/got); mismatch ΓåÆ `output mismatch`; match ΓåÆ `pairs_matched += 1`. All-match ΓåÆ `(True, [])`. Same 7 `EXEC1B_STAT_KEYS`, same `EXEC1B_MAX_REASONS=10` cap. Unicode decode `errors="replace"` is byte-identical to the v1 harness (base line 3644) ΓÇö stdout Unicode semantics unchanged. Verdict parity: v1 failed a record on any pair fail; batch fails on any missing/mismatch/exit/timeout/budget/gate ΓÇö identical verdicts.
- **B5 ΓÇö MET, load-bearing and non-vacuous.** `_IO_EXEC_FORBIDDEN_ATTRS` is exactly the 12-name frozenset (verified by import: `len == 12`); the gate arm `if node.attr in _IO_EXEC_FORBIDDEN_ATTRS:` (line 3574) fires on **every** `ast.Attribute` regardless of receiver or call, with bounded `pre-gate: frame/introspection attribute access '.X' is forbidden`. Base `aa3fc19` has no such arm (grep of base source: zero hits) ΓåÆ the 12 payloads passed the pre-BATCH gate, so the arm is non-vacuous; QAQC compared each against base test assertions. `sys` stays allowlisted; legitimate-program controls (`test_rc4/rc5_*_do_not_over_reject`, `test_allowed_imports_pass_the_gate`, `test_real_child_observes_isolated_interpreter_flags`) pass ΓÇö no over-rejection. Posture prose names the co-residence residual, keeps the heuristic-not-a-boundary statement, and points to EXEC-1C.
- **B6 ΓÇö MET.** AST comparison of `tests/test_exec1b_io_exec.py` vs base: **removed = []**, **changed = 27**, **added = 11** (the 11 `test_batch_*` functions, all read in full ΓÇö each pins its BATCH invariant). Spot-read the adapted forced pins (`test_timeout_with_tiny_budget_fails`, `test_timeout_leaves_no_orphan_child`, `test_budget_exhaustion_names_pairs_completed_and_never_spawns`, `test_subprocess_call_shape_env_and_cwd`, `test_real_child_observes_isolated_interpreter_flags`, gate zero-execution tests): invariants retained in batched shape, no skip/delete/weakening. `_RunSpy`/`_proto` build the JSONL protocol from a per-pair spec ΓÇö test double only; production code reads only `proc.stdout`. QAQC suite: 1266 passed / 1 skipped (1243 baseline + 23 items). My targeted re-run: 28 passed, 0 failed.
- **B7 ΓÇö MET.** Version `0.9.0-exec1b2` re-verified by import; pyflakes rc=0 (re-run); `--help` rc=0 (re-run); pin-file diffs are literal-only `0.9.0-idlock1` ΓåÆ `0.9.0-exec1b2` (verified via `git diff`); fenced paths (`docs`, README, `categories.yaml`, `configs`, `live*`, `qa_qc/cycle_log.md`, `.github`, `pyproject.toml`, `requirements.txt`) diff vs base = 0 lines; CR bytes = 0 in all 9 changed files (`tr -cd '\r'` byte count); CA repo clean. Removed `import time` is safe ΓÇö no `time.*` module usage remains (only `datetime.`). Diff hunks confined to line ~289, the version/prose block, and the harness block 3173ΓÇô3933; seam/registry/`--revise`/passthrough logic untouched.
- **B8 ΓÇö MET (QAQC evidence + anchor verification).** All four mutant anchors verified present verbatim in the current source (`"__builtins__": dict(builtins.__dict__),` 3700; `if node.attr in _IO_EXEC_FORBIDDEN_ATTRS:` 3574; `if EXEC1B_RECORD_BUDGET_SECONDS <= 0:` 3791; `json.dump([pair_input for pair_input, _ in pairs], handle)` 3818). `probe_batch.py` applies mutants on copies in a `TemporaryDirectory`; QAQC output: pristine control exit codes `[0,0,0,0]`, each mutant rc=1 killed by its intended named test. Not re-executed by me per the execution rules.
- **Design coherence + residuals ΓÇö RULED.** Co-residence/forged protocol: the candidate's `sys.stdout` is a per-pair `StringIO` during exec; the protocol rides the driver's real stdout captured before any exec and restored in `finally` ΓÇö no forged-protocol path exists within the gate-allowed surface (`os`/`open`/dunders/`sys.__stdout__` all rejected; residual is the documented heuristic class). `sys.exit`/raise semantics per spec. Timeout losing later pairs leaves the verdict unchanged (record fails either way; completed pairs still evaluate from partial stdout ΓÇö probe observed `1/2`, `timeouts: 1`, `pairs_matched: 1`). Unicode stdout identical to v1. Missing coder report is disclosed in the handoff (turn cap); evidence is code + tests + probe ΓÇö acceptable, noted as an observation. `--revise`/seam/passthrough untouched.

**Findings:** none material. Observations: (1) no coder report exists (disclosed turn-cap) ΓÇö the audit relied on source, test diffs, and the independent QAQC probe, all consistent; (2) the frame-attr gate remains a name-based heuristic ΓÇö runtime-assembled attribute names are the documented, owner-accepted residual pending EXEC-1C.

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-BATCH ΓÇö one-child batched in-process io_exec driver
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: aa3fc19
HEAD_AT_RETURN: 32fa0f3
TREE_AT_RETURN: 9 modified, 0 untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS 1266 passed, 1 skipped (QAQC-observed; auditor re-ran targeted subset: 28 passed in 7.5s)
  pyflakes:         PASS exit 0 (auditor re-ran: rc=0)
  version:          PASS 0.9.0-exec1b2 (auditor re-verified via import)
  help:             PASS exit 0 (auditor re-ran: rc=0)
  ca-untouched:     PASS clean
  scope:            CLEAN (9 modified = enumerated set; fenced diff 0 lines)
  eol:              CLEAN (CR bytes 0 in all 9 changed files)
CRITERIA:
  B1 B2 B3 B4 B5 B6 B7 B8  MET ΓÇö one child/record + inputs-only inputs.json + fixed driver (src 3821-3829, 3672-3747, 3818); per-pair fresh globals/builtins/stdio/exit semantics; 10s sole budget, partial stdout, zero-budget pre-spawn, no orphan; verdict parity + 7 stat keys + reason cap + malformed-line tolerance; exact 12-name frame-attr gate, non-vacuous vs base, no over-reject; removed=[] changed=27 added=11 tests; version/pyflakes/help/fences/CR/CA clean; four mutants killed on copies with pristine control
INVARIANTS:
  one-child-plus-input-secrecy HOLDS ΓÇö probe capture: inputs.json == ["abc"], secret absent from inputs/driver/argv; source line 3818 inputs-only
  verdict-parity                 HOLDS ΓÇö all-match (True,[]); any missing/exit/mismatch/timeout/budget/gate fails; utf-8 errors=replace identical to v1 (base :3644)
  timeout-partial-no-orphan      HOLDS ΓÇö TimeoutExpired keeps exc.stdout, timeouts==1, first-missing-pair reason "1/2 (pair 1 has no result)"; subprocess.run kill/reap + census test
  gate-hardening-non-vacuous     HOLDS ΓÇö 12-name set exact; base aa3fc19 has no attr arm (payloads passed pre-BATCH); sys allowlisted; legitimate controls green
MUTATIONS:
  (a) shared builtins ΓÇö KILLED (QAQC probe: test_batch_per_pair_builtins_isolation rc=1; anchor verified at src line 3700)
  (b) no frame-attr gate check ΓÇö KILLED (QAQC probe: test_batch_gate_rejects_frame_introspection_attributes rc=1; anchor at 3574)
  (c) no zero-budget guard ΓÇö KILLED (QAQC probe: test_batch_zero_or_negative_budget_zero_spawns_zero_writes[0.0] rc=1; anchor at 3791)
  (d) expected outputs in inputs.json ΓÇö KILLED (QAQC probe: test_batch_expected_outputs_never_enter_the_child rc=1; anchor at 3818)
FINDINGS:
  1. [observation] handoffs/EXEC-1B-BATCH_coder_handoff.md ┬º4 ΓÇö no coder report exists (disclosed 80-turn cap); audit evidence is the code, the test diffs, and the independent QAQC probe, which are mutually consistent.
REQUIRED-CHANGES:
  (none ΓÇö VERDICT is APPROVE)
SUGGESTIONS:
  - none
UNVERIFIED:
  - full pytest suite 1266 passed / 1 skipped and probe 28/28 ΓÇö ASSERTED from QAQC report qa_qc/reports/EXEC-1B-BATCH_iter1_qa.md (not re-executed by the auditor per the execution rules; auditor re-ran only the 28-test targeted subset, which passed)
VERDICT: APPROVE
=== END RETURN ===
```