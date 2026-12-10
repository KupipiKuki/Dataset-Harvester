# R14-FLAKE-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests |
| Role | QAQC (independent verifier; different model family from coder) |
| Mode | A (repo access + shell) |
| Base commit / HEAD | `907422f` (branch `codex/kaggle-source-plan`); no commits made |
| Date | 2026-12-05/06 (UTC) |
| Tree state | 1 modified tracked file (`tests/test_remediation_r14.py`); untracked = issued handoffs (2), coder notes, and QAQC evidence under `qa_qc/reports/` (see §5) |
| Report path | `qa_qc/reports/R14-FLAKE-1_iter1_qa.md` |
| Raw logs | `qa_qc/reports/logs/R14-FLAKE-1_iter1_20261205T000000Z_*.log` (UTF-8, LF) |
| Scratch worktree | `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_qaqc_r14_907422f` (clean `907422f`; used only for falsification; main tree never stashed/checked out) |

## 2. Commands run + trimmed output (one block per command)

All battery commands from handoff §4 were executed from the repo root; raw logs are
in `qa_qc/reports/logs/`.

1. `python -m pytest tests -q` (log `..._01_pytest_full.log`)
   ```
   838 passed, 1 skipped in 97.83s (0:01:37)
   EXIT=0
   ```
   Both R-14 tests included, no `--deselect`, no skip of them (the 1 skipped is a
   pre-existing suite-wide skip, unchanged from baseline).

2. `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` (log `..._02_pyflakes.log`)
   ```
   (no output)
   PYFLAKES_EXIT=0
   ```

3. `python -m pytest "tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup" "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical" -q` (log `..._09_targeted_r14.log`)
   ```
   R-14 sim: serial 18.86s vs parallel 5.74s -> ratio 3.28x (28 LLM calls @ 550ms, workers=4)
   2 passed in 26.99s
   exit=0
   ```

4. `python qa_qc/probe_findings.py --expect-fixed` (log `..._03_probes.log`)
   ```
   PROBES COMPLETE: 0/13 suspected defects confirmed.
   SENTINEL: all probes fixed (0 confirmed) - exit 0
   PROBES_EXIT=0
   ```

5. `python qa_qc/tree_audit.py --expect "tests/test_remediation_r14.py" --allow-untracked "handoffs/,qa_qc/reports/R14-FLAKE-1_coder_notes.md"` (log `..._15_tree_audit_exact.log`)
   - tracked scope: PASS (1 modified = the declared file); byte-identity over all
     571 tracked files: PASS (only the declared file differs from HEAD);
   - the command's narrow allow-list flags only this QAQC's own evidence artifacts
     under `qa_qc/reports/` (logs + 3 helper scripts), which the tasking
     explicitly permits QAQC to write there. With `--allow-untracked "handoffs/,qa_qc/reports/"`
     (log `..._16_tree_audit_wide.log`):
   ```
   [1] SCOPE          scope: PASS / untracked: PASS (25, all allowed)
   [2] BYTE-IDENTITY  checked 571 tracked file(s); the only changes are the 1 declared file(s) — PASS
   [3] EOL            checked 26 text file(s), 0 binary skipped — PASS
   TREE AUDIT: PASS   (exit 0)
   ```

6. `git status --porcelain` / `git diff 907422f --stat` (final state)
   ```
    M tests/test_remediation_r14.py
   ?? handoffs/R14-FLAKE-1_coder_handoff.md
   ?? handoffs/R14-FLAKE-1_qaqc_handoff.md
   ?? qa_qc/reports/R14-FLAKE-1_coder_notes.md
   ?? qa_qc/reports/R14-FLAKE-1_iter1_*.py  (3 QAQC helper scripts)
   ?? qa_qc/reports/logs/R14-FLAKE-1_iter1_*.log (19 raw logs)
    tests/test_remediation_r14.py | 109 ++++...+++++++------------
    1 file changed, 78 insertions(+), 31 deletions(-)
   ```

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| C1 real concurrency proven + deterministic bound, `gh.run()` end-to-end `--workers 1` vs `--workers 4` | **MET** | `tests/test_remediation_r14.py:1198-1199` still calls `timed_run(1)` / `timed_run(4)` through `gh.run([...,"--workers",str(workers)])` (line 1188); new asserts at lines 1224-1226: `parallel llm_max_in_flight > 1`, `serial == 1`, `parallel_wall < serial_wall`. Firsthand: instrumented run printed `QAQC in-flight max: serial=1 parallel=4` (log `..._11`); 5/5 runs passed (logs `..._05_speedup_r1..r5`), incl. one at ratio **2.99x < 3.0** (r4) — the ratio is no longer the gate. Forced-serial mutation (parallel leg `--workers 1`, both thread-count asserts removed) FAILED `assert 1 > 1` at the in-flight assert, exit 1 (log `..._12_wt_mutated`). |
| C2 byte-identity comparison deterministic (no path-length / PYTHONHASHSEED / listdir dependence), comparison not loosened | **MET** | Leg tags `w1`/`w4` (both 2 chars) drive every level: out dir `out-{tag}` (`_cfg`, line 342), yaml `sim-{tag}.yaml` (`_sim_config`, line 1155), state DB `state-sim-{tag}.yaml.db` (`_write_config`, line 355); staging globs wrapped in `sorted()` (lines 1292-1293); corpus files compared in a fixed-name tuple loop (deterministic by construction); manifest parsed and normalized; DB dumped as `SELECT rowid, *` physical order with times stripped. Structural body diff old-vs-new (after leg-name normalization, `qa_qc/reports/R14-FLAKE-1_iter1_bodydiff.py` output) shows **zero** comparison-code changes — only docstring/comment text and the renames. `PYTHONHASHSEED=0` → 1 passed (3.48s, log `..._07`); `PYTHONHASHSEED=12345` → 1 passed (2.41s, log `..._08`). |
| C3 no assertion deleted/weakened; docstrings truthful | **MET** | `git diff 907422f` + bodydiff: the only removed assertion is `assert ratio >= 3.0` (the replacement C1 mandates). Retained: `rc == 0` (1190), `llm_calls`/`loader_calls` == expected (1201-1204), thread-count asserts (1208-1209), manifest `workers == 4` (1232), and every comparison in the byte-identity test. Both docstrings and the module docstring were reworded to describe the in-flight proof and the equal-length layout; the task-row quote in the module docstring is labeled verbatim. |
| C4 full suite green with both tests, no deselect/skip | **MET** | `838 passed, 1 skipped in 97.83s`, exit 0 (§2.1). |
| C5 new/changed assertions fail pre-fix for the right reason (or unchanged parts named) | **MET** | In a clean `git worktree` at `907422f`: OLD test file — 2/2 passed this sitting (3.31x, 3.26x; log `..._06`), i.e. the old ratio pin is a lottery (coder measured a 2.14x FAIL and 13 samples 2.94-3.00x on the same machine; not all re-run by me). NEW test file copied into the same worktree (module untouched — only the test file differs): `2 passed in 27.88s` (log `..._10`), which is the expected "cannot fail pre-fix" part, since the module always dispatched concurrently and the fix is test-only. The new assertions' failure mode is concurrency loss, proven by the forced-serial mutation failing `assert 1 > 1` (log `..._12`), and post-fix the suite passes even a 2.99x sample (log `..._05_speedup_r4`) — the machine-speed dependence is removed. |

## 4. Firsthand checks (one subsection per handoff §4/§5 item)

- **Diff read (C3):** `git diff --text 907422f -- tests/test_remediation_r14.py` — 12 hunks, all reviewed above; no swallowed exceptions, no probe/fixture special-casing (the only `try/finally` added is the generic `_sim_llm` body, lines 326-332); no silent drops.
- **C1 positive determinism:** speedup test run 5x in the main tree — all passed, exit 0 each; printed ratios 3.27x / 3.20x / 3.29x / **2.99x** / 3.27x (logs `..._05_speedup_r1..r5`). In-flight maxima observed firsthand via an instrumented scratch copy (print inserted in the worktree only): `QAQC in-flight max: serial=1 parallel=4` (log `..._11`).
- **C1 non-vacuity (handoff §4.3):** in the `907422f` worktree, the NEW test file was mutated (probe `qa_qc/reports/R14-FLAKE-1_iter1_mutation_probe.py`): parallel leg's `gh.run` forced to `--workers 1` while keeping tag `w4` (decoupled via a `tag` parameter, avoiding the coder's invalid Mutation-0 tag collision), AND the two pre-existing thread-count asserts (lines 1208-1209) removed so only the new in-flight asserts remain. Result (log `..._12_wt_mutated.log`):
  ```
  R-14 sim: serial 18.90s vs parallel 18.82s -> ratio 1.00x ...
  >       assert parallel_stats["llm_max_in_flight"] > 1
  E       assert 1 > 1
  tests\test_remediation_r14.py:1222: AssertionError   (line 1224 in the pristine file; shifted by the 2 removed lines)
  FAILED ... 1 failed in 38.21s   exit=1
  ```
  Reproduced twice (an earlier run failed at the same assert at line 1223). This
  independently confirms the orchestrator's falsification. Variant with the
  thread-count asserts KEPT also fails, at line 1209: `assert 1 > 1` where
  `1 = len({'MainThread'})` (log `..._14`).
- **Counter correctness (§5):** `_Counters.add_llm` increments `llm_in_flight` and
  updates `llm_max_in_flight` under `self._lock` at call entry (lines 278-284);
  `_sim_llm` brackets its body in `try/finally` calling `llm_done()` (lines 326-332),
  so an exception cannot strand the counter. Sampling the max at entry under the
  lock provably observes the global maximum (the last entrant to any peak records
  it), so it can neither over- nor under-count. All 12 `_sim_llm(...)` call sites go
  through the same paired add/done path; no unpaired call site exists.
- **`parallel_wall < serial_wall` (§5):** it is a real relative check, not a
  triviality: under forced serial it is noise (observed 18.82s vs 18.90s, ratio
  1.00x) but it sits *after* the deterministic in-flight asserts, so a
  no-concurrency regression fails deterministically at line 1224 first. Under real
  concurrency the gap is structural (28 x 550ms GIL-releasing sleeps over 4 pool
  threads; observed ~3.2x, and 2.99x even under load), so it cannot fail when
  concurrency exists. It is not a fixed constant, so C1's "no second fixed
  wall-clock constant" is honored.
- **C2 equal-length at every level (§5):** verified against `_cfg` (line 342
  `out-{tag}`), `_sim_config` (line 1155 `name=f"sim-{tag}.yaml"`), `_write_config`
  (line 355 `state-{name}.db` -> `state-sim-w1.yaml.db` / `state-sim-w4.yaml.db`).
  With tags `w1`/`w4` every level is 2 chars — no level remains unequal-length.
  The shared `tmp_path` prefix is common to both legs, so it cannot differentiate
  them.
- **C2 determinism:** `PYTHONHASHSEED=0` and `PYTHONHASHSEED=12345` both pass
  (logs `..._07`, `..._08`).
- **C2 no loosening:** bodydiff (leg-name-normalized unified diff of old vs new
  test bodies) shows the byte-identity test's comparison code is byte-for-byte
  identical in structure: per-category jsonl via `read_norm`, sorted staging
  name+content, parsed-manifest equality, status-matrix non-vacuity guard,
  physical-rowid DB dump with `strip_times`. Only leg names/messages changed.
- **Coder-report inaccuracy noted (handoff §5):** the byte-identity docstring
  (line 1247) says "every listing that feeds a comparison is sorted"; the corpus
  comparison is actually a fixed-name loop over a hard-coded tuple (deterministic
  by construction, not a listing). The coder's own notes §4.2 states this
  correctly. Harmless; disposition ACCEPT as a flag, not a failure.

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** `git status --porcelain` — exactly 1 tracked modification,
  `tests/test_remediation_r14.py` (78+/31-, `git diff 907422f --stat`). Untracked
  files are only the issued handoff contracts (`handoffs/`), the coder's notes, and
  this QAQC's own evidence under `qa_qc/reports/` (permitted write area). No
  source, conftest, config, docs, or probe files touched. No commits.
- **Byte-identity:** tree_audit content-identity vs HEAD over all 571 tracked
  files: only the declared file differs. Additionally,
  `tests/test_remediation_p0p1_iter4.py` raw sha256 == HEAD blob sha256
  (`e07d6446...`, 22774 bytes) — untouched despite the CRLF checkout drift.
- **EOL:** modified test file CR=0 (66092 bytes, CR 0). All QAQC artifacts
  (report, 3 helper scripts, 19 logs) are UTF-8 LF, CR=0 — wide tree audit
  `eol: PASS` over 26 text files. (Note: the `907422f` blob of the test file
  itself is CRLF; the coder's rewrite is LF, which is what the EOL rule requires
  for modified files.)
- **Coverage:** N/A — test-only change; the suite itself is the check.

## 6. Falsification results (worktree `dh_qaqc_r14_907422f`, clean `907422f`)

| # | Experiment | Result |
|---|---|---|
| F1 | OLD test file at `907422f`, speedup test, 2 samples | 2/2 passed (3.31x, 3.26x) — the ratio lottery (log `..._06`); coder's 2.14x FAIL not re-observed this sitting but not needed |
| F2 | NEW test file copied into the same worktree (module byte-identical to `907422f`), targeted pair | `2 passed in 27.88s`, exit 0 (log `..._10`) — expected: fix is test-only, module always concurrent |
| F3 | Instrumented NEW copy (print in-flight maxima) | `QAQC in-flight max: serial=1 parallel=4`, 1 passed (log `..._11`) |
| F4 | Mutation: parallel leg forced `--workers 1`, tag `w4` kept, thread-count asserts REMOVED (only new in-flight asserts remain) | **FAILED** `assert parallel_stats["llm_max_in_flight"] > 1` → `assert 1 > 1`, ratio 1.00x, exit 1 (log `..._12`) — reproduced twice |
| F5 | Mutation variant: forced `--workers 1`, thread-count asserts KEPT | **FAILED** at line 1209 `assert len(...) > 1` → `assert 1 > 1` (`len({'MainThread'})`), exit 1 (log `..._14`) |

## 7. Failures

None. VERDICT: PASS.

## 8. Open flags for the next role (auditor)

1. Docstring line 1247 "every listing that feeds a comparison is sorted" is
   slightly overbroad (corpus comparison is a fixed-name tuple loop, deterministic
   by construction). Harmless; noted per handoff §5.
2. Coder return-block line citations drift by a few lines: the in-flight asserts
   are at `tests/test_remediation_r14.py:1224-1226` in the pristine file (the
   orchestrator's "line 1222" and the coder's "1219-1221" refer to mutated/shifted
   copies or the comment block). Substance unaffected.
3. The `parallel_speed` marker + CI best-of-3 leg (`tests/conftest.py:63-68`,
   `.github/workflows/ci.yml:100-115`) are now redundant for this test
   (deterministic assertions; a 2.99x sample passed). Retirement is fenced
   (conftest/CI out of scope) — auditor may rule.
4. `parallel_wall < serial_wall` remains a wall-clock comparison (relative, not
   fixed); it is gated behind the deterministic in-flight asserts. See §4.
5. Scratch worktree `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_qaqc_r14_907422f`
   left in place (contains only the restored NEW test copy + a copied log);
   it does not affect the main tree or the tree audit.

## 9. === HANDOFF RETURN === block (verbatim, identical to the chat reply)

=== HANDOFF RETURN ===
TASK: R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 907422f
HEAD_AT_RETURN: 907422f
TREE_AT_RETURN: 1 modified, 26 untracked (untracked = handoffs/ contracts + coder notes + QAQC evidence under qa_qc/reports/, incl. this report)
REPORT_PATH: qa_qc/reports/R14-FLAKE-1_iter1_qa.md
BATTERY:
  pytest:           PASS 838 passed, 1 skipped in 97.83s, exit 0 (log ..._01_pytest_full.log)
  pyflakes:         PASS exit 0 (module + tests + qa_qc/probe_findings.py; log ..._02)
  probes-sentinel:  PASS exit 0, 0/13 confirmed (log ..._03)
  targeted-r14:     PASS 2 passed in 26.99s (log ..._09); speedup test alone 5/5 passed, ratios 3.27/3.20/3.29/2.99/3.27x (logs ..._05_r1..r5)
  scope:            CLEAN — 1 tracked modified (tests/test_remediation_r14.py, 78+/31-); untracked only handoffs/ + coder notes + QAQC qa_qc/reports/ evidence. Exact handoff tree_audit command flags only those QAQC artifacts (narrow allow-list); with qa_qc/reports/ allowed: TREE AUDIT: PASS exit 0 (log ..._16)
  byte-identity:    CLEAN — 571 tracked files content-identical to HEAD except the declared one; tests/test_remediation_p0p1_iter4.py raw sha256 == HEAD blob
  eol:              CLEAN — CR=0 on modified test file and all 26 untracked text files (wide audit eol: PASS)
CRITERIA:
  C1 "real concurrency proven + deterministic bound"  MET — in-flight asserts at tests/test_remediation_r14.py:1224-1226; observed serial=1 parallel=4 (instrumented, log ..._11); forced-serial mutation with thread asserts removed FAILS `assert 1 > 1` exit 1 (log ..._12); 2.99x sample still passes (log ..._05_r4) so the ratio is no longer the gate; run() end-to-end --workers 1 vs 4 retained (lines 1198-1199)
  C2 "byte-identity comparison deterministic"         MET — equal-length w1/w4 at every level (out dir line 342, yaml line 1155, state DB line 355), sorted staging globs (1292-1293), bodydiff shows comparison code unchanged; PYTHONHASHSEED=0 and =12345 both pass (logs ..._07/..._08)
  C3 "no assertion weakened; docstrings true"         MET — only `assert ratio >= 3.0` removed (mandated by C1); thread/call-count/manifest asserts intact (1201-1209, 1232); docstrings reworded truthfully
  C4 "full suite green incl. both tests"              MET — 838 passed, 1 skipped, exit 0, no deselect/skip
  C5 "new assertions fail pre-fix for right reason"   MET — NEW test file at clean 907422f worktree passes (module unchanged, 2 passed in 27.88s, log ..._10 — the cannot-fail-pre-fix part); OLD test there is the wall-clock lottery (2/2 passed 3.31x/3.26x this sitting, log ..._06; coder measured 2.14x FAIL); new assertions' failure mode is concurrency loss, proven by forced-serial mutation FAIL `assert 1 > 1` (log ..._12), and post-fix a 2.99x sample passes — machine-speed dependence removed
FIRSTHAND:
  - battery reproduced end-to-end (all 7 handoff §4 commands)          PASS — outputs quoted in §2, raw logs in qa_qc/reports/logs/
  - diff read + structural bodydiff (C3/C2-no-loosening)               PASS — only ratio assert replaced; only leg names changed in byte-identity test (qa_qc/reports/R14-FLAKE-1_iter1_bodydiff.py)
  - _sim_llm/_Counters exception-safety and exactness                   PASS — inc at entry under lock, dec in finally (lines 278-288, 322-334); max sampled at entry is exact; all 12 call sites paired
  - speedup test x5 (positive determinism)                              PASS — 5/5 exit 0, incl. 2.99x sample (logs ..._05_r1..r5)
  - in-flight maxima observed firsthand                                PASS — serial=1 parallel=4 (log ..._11)
  - C1 non-vacuity mutation (workers forced 1, thread asserts removed) PASS (fails as required) — `assert 1 > 1` exit 1, ratio 1.00x (log ..._12), reproduced twice; keepthreads variant fails at line 1209 (log ..._14)
  - byte-identity under PYTHONHASHSEED=0 / =12345                      PASS — 1 passed each (logs ..._07/..._08)
  - equal-length layout verified against _cfg/_write_config/_sim_config PASS — w1/w4 both 2 chars at out dir, yaml, state DB; no unequal level
  - pre-fix OLD test at 907422f worktree (2 samples)                    PASS (2/2, 3.31x/3.26x — lottery confirmed; log ..._06)
  - NEW test file at 907422f worktree (module untouched)               PASS — 2 passed in 27.88s (log ..._10)
  - scope/byte-identity/EOL via tree_audit (exact + wide)              PASS — see BATTERY.scope/eol; p0p1_iter4 raw-byte identical to HEAD
DISPOSITIONS:
  - handoff §5 docstring inaccuracy ("every listing ... sorted")       ACCEPT — corpus comparison is a fixed-name tuple loop, deterministic by construction; harmless, coder notes state it correctly
  - parallel_speed marker / CI best-of-3 now redundant                  DEFER — fenced (conftest.py, .github/workflows/ci.yml out of scope); auditor to rule
FAILURES:
  (none)
FLAGS_FOR_AUDITOR:
  - coder return-block line citations drift: in-flight asserts are at lines 1224-1226 in the pristine file (orchestrator's "1222" / coder's "1219-1221" refer to shifted mutated copies); substance correct
  - parallel_wall < serial_wall (line 1226) is still a wall-clock check (noise under forced serial, 1.00x observed) but is gated behind the deterministic in-flight asserts and has a ~3x structural margin under real concurrency; not a fixed constant
  - scratch worktree left at C:\Users\jmc53\AppData\Local\Temp\opencode\dh_qaqc_r14_907422f (main tree untouched)
UNVERIFIED:
  - coder's 13-sample 2.94-3.00x pre-fix table — ASSERTED (not re-run in full); the relevant property (ratio no longer gates the test) was verified firsthand via the 2.99x passing sample and the 2 pre-fix samples I ran
VERDICT: PASS
=== END RETURN ===
