# R14-FLAKE-1 iteration 1 — CODER report

## 1. Header

| Field | Value |
|---|---|
| Task | R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests |
| Role | CODER (iteration 1) |
| Mode | A (repo access + shell) |
| Base commit | `907422f` (`codex/kaggle-source-plan`, tree CLEAN at issue) |
| Date | 2026-12-05 |
| HEAD at return | `907422f` (no commits made) |
| Tree at return | 1 modified (`tests/test_remediation_r14.py`), 1 untracked (`handoffs/R14-FLAKE-1_coder_handoff.md`) |
| Report path | `qa_qc/reports/R14-FLAKE-1_coder_notes.md` |

## 2. Commands run + trimmed output

### 2.1 Pre-fix defect reproduction (clean tree at `907422f`, OLD test file)

```
PS> python -m pytest "tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup" -q -s
R-14 sim: serial 18.99s vs parallel 8.86s -> ratio 2.14x (28 LLM calls @ 550ms, workers=4)
>       assert ratio >= 3.0, f"parallel speedup below the 3x acceptance: {ratio:.2f}x"
E       AssertionError: parallel speedup below the 3x acceptance: 2.14x
E       assert 2.14334169734105 >= 3.0
tests\test_remediation_r14.py:1189: AssertionError
FAILED tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup
1 failed in 28.26s
```

Two further samples of the SAME code, same session: `1 passed in 26.05s`
(ratio 3.32x, serial 18.86s / parallel 5.67s) and `1 passed in 24.75s`
(ratio 3.31x, serial 18.84s / parallel 5.69s). Plus one earlier sample
`1 passed in 24.94s` (ratio not printed). The ratio is a wall-clock lottery:
observed 2.14x / 3.32x / 3.31x on identical code — matching the handoff's
13-sample table (2.94–3.00x, all below the line on that machine).

### 2.2 Post-fix targeted pair (main tree, new test file)

```
PS> python -m pytest "tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup" "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical" -q -s
R-14 sim: serial 18.92s vs parallel 5.73s -> ratio 3.30x (28 LLM calls @ 550ms, workers=4)
2 passed in 26.91s
```

Stability: two further runs — `2 passed in 29.27s`, `2 passed in 28.98s`.
Three consecutive passes (26.91s / 29.27s / 28.98s).

### 2.3 Observed in-flight maxima (probe: print-line patch in a temp copy,
repo file untouched)

```
R-14 sim: serial 19.20s vs parallel 6.06s -> ratio 3.17x (28 LLM calls @ 550ms,
workers=4 | in-flight max serial 1 parallel 4)
1 passed in 31.07s
```

### 2.4 Hash-seed determinism (§6 item 4)

```
PS> $env:PYTHONHASHSEED="0"; python -m pytest "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical" -q
1 passed in 2.02s
PS> $env:PYTHONHASHSEED="12345"; python -m pytest "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical" -q
1 passed in 2.54s
```

Both seeds pass. (Ran against the FINAL test file — after all edits below.)

### 2.5 Full suite

```
PS> python -m pytest tests -q
........................................................................ [ 85%]
........................................................................ [ 94%]
...............................................................          [100%]
838 passed, 1 skipped in 104.24s (0:01:44)
```

0 failed; both R-14 tests included. Baseline was 837 passed + 1 known-fail
(the flaky speedup test) — it now passes deterministically.

### 2.6 Battery

```
PS> python -m pyflakes gemma_dataset_harvester.py
(no output) — exit 0
PS> python gemma_dataset_harvester.py --help
usage: gemma_dataset_harvester.py [-h] [--config CONFIG] [--category CATEGORY]
                                  [--revise] [--workers WORKERS]
                                  [--timeout TIMEOUT] [--recover DATASET_ID]
PS> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
```

### 2.7 EOL + scope

```
PS> python -c "import pathlib;b=pathlib.Path('tests/test_remediation_r14.py').read_bytes();print('CR',b.count(b'\r'))"
CR 0
PS> git status --porcelain
 M tests/test_remediation_r14.py
?? handoffs/R14-FLAKE-1_coder_handoff.md
```

(The untracked handoff file is the issued contract, present before this session.)

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| C1 concurrency proven exactly + deterministic bound | **MET** | `tests/test_remediation_r14.py:1212-1218` (assertions); observed in-flight maxima serial 1 / parallel 4 (§2.3); forced-serial mutation FAILS `assert 1 > 1` (§6.3); full suite green (§2.5) |
| C2 byte-identity comparison deterministic | **MET** | `tests/test_remediation_r14.py:1258-1267` (equal-length `w1`/`w4` layout at every level); `PYTHONHASHSEED=0` and `=12345` both pass (§2.4) |
| C3 no assertion weakened/deleted; docstrings truthful | **MET** | diff (git): only the ratio assert replaced (mandated by C1), all others intact; both docstrings reworded to name the new assertions; test name unchanged |
| C4 full suite green with both tests included | **MET** | `838 passed, 1 skipped in 104.24s` (§2.5) |
| C5 new assertions fail for the right reason pre-fix | **MET** | OLD test at `907422f`: FAILS with `2.14x` (§2.1 — the defect, live); NEW test file applied to the same `907422f` worktree (module byte-identical to HEAD): `2 passed in 26.94s` — the new assertions hold wherever the module behaves correctly, and their failure mode is concurrency-loss, not machine speed (§6.3) |

## 4. Firsthand checks

### 4.1 C1 — the deterministic concurrency proof (design + measurement)

The retired pin asserted a fixed wall-clock **ratio** (`serial/parallel >= 3.0`)
between two `gh.run()` invocations. Measured on this machine: 2.14x–3.32x on
IDENTICAL code (§2.1) — the threshold fails when ambient load stretches the
parallel leg (sample 1: parallel 8.86s vs the usual ~5.7s) and passes when it
does not. The parallel leg was genuinely concurrent the whole time (its own
thread-count assertion held in every sample), so the pin conflated "is
concurrent" with "concurrent enough to hit a number on this hardware".

The replacement asserts the in-flight **overlap count** recorded by the sim LLM
double under its lock:

- `llm_max_in_flight` is incremented at call entry (`add_llm`) and decremented
  in a `finally` (`llm_done`), so an exception can never strand the counter;
  the maximum is sampled at entry time, which provably observes the global
  maximum (any simultaneous peak includes a last entrant).
- The parallel leg (`--workers 4`, 28 independent calls at 550 ms) **must**
  overlap >= 2 in flight — observed **4** (§2.3). This cannot pass when there
  is no concurrency: with the "parallel" leg's `gh.run` forced to
  `--workers 1` (scratch copy, leg identity/tag unchanged), the assertion
  fails `assert 1 > 1` (§6.3).
- The serial leg (`--workers 1`, inline on the coordinator) **must** observe
  exactly 1 — asserted `== 1`, so the check also fires if the serial leg ever
  overlaps.
- Retained: the thread-name assertions (`> 1` distinct worker threads
  parallel / `== 1` serial) — the forced-serial mutation trips them too
  (`assert 1 > 1`, §6.2 first detector when the in-flight assert sits later in
  the body).
- End-to-end "parallelism helps" is kept as a strict relative bound
  `parallel_wall < serial_wall` — same-process back-to-back legs, ~3x gap at
  these injected latencies (observed 5.73s vs 18.92s, §2.2), so it cannot
  flake the way a fixed ratio threshold did.

### 4.2 C2 — the byte-identity fix

The legs' relative layout is now **equal-length at every level**: leg tags
`w1`/`w4` (two chars each) drive the output dir (`out-w1`/`out-w4`), the yaml
name (`sim-w1.yaml`/`sim-w4.yaml`) and the state-DB name
(`state-sim-w1.yaml.db`/`state-sim-w4.yaml.db`) — the old `serial`/`par` tags
made the legs' path strings differ in length, so any path-bearing artifact
could differ between the legs by length alone. Every listing that feeds a
comparison is sorted (staging globs via `sorted(...)`; corpus files compared
per-file in fixed name order; DB tables in rowid order). Nothing compared is
loosened: per-category jsonl via `read_norm`, sorted staging name+content,
parsed-manifest equality, the status-matrix non-vacuity guard, and the
physical-rowid DB dump (SELECT rowid, * — NO sorting) are all unchanged.

Verified deterministic under `PYTHONHASHSEED=0` and `PYTHONHASHSEED=12345`
(§2.4).

## 5. Scope / byte-identity / EOL / coverage

- Scope: `git status --porcelain` → only `tests/test_remediation_r14.py`
  modified (§2.7). No source, conftest, config, or docs edits. No dependency
  additions. No commits.
- Byte-identity: `tests/test_remediation_p0p1_iter4.py` untouched
  (CRLF-vs-blob hazard honoured).
- EOL: touched file `CR 0` (§2.7); this report file written UTF-8, LF only.
- Coverage: N/A (test-only change; the suite itself is the coverage check).

## 6. Falsification results

Worktree at `907422f` under `C:\Users\jmc53\AppData\Local\Temp\opencode\`
(`git worktree add ... 907422f`; no stash):

1. **OLD test file (HEAD's `tests/test_remediation_r14.py`)** — speedup test:
   FAILED `AssertionError: parallel speedup below the 3x acceptance: 2.14x`
   (§2.1) — the defect, live in a clean worktree. (One sample passed at
   3.29x — the lottery itself.)
2. **NEW test file applied to the same worktree** (module untouched —
   `git status --porcelain` in the worktree shows only the test file): both
   target tests `2 passed in 26.94s`. The new assertions hold on the
   pre-fix/HEAD module — expected, since the fix is test-only and the module
   has always dispatched concurrently; nothing in the module changed.
3. **Non-vacuity (§6 item 5), mutation probes on scratch copies** (repo
   module imported via PYTHONPATH, never modified):
   - Mutation A — parallel leg's `gh.run` forced to `--workers 1` (leg
     identity `w4` kept): FAILED at the pre-existing thread-name assert
     (`assert 1 > 1`), and with the in-flight assert reordered first:
     FAILED `assert parallel_stats["llm_max_in_flight"] > 1` →
     `assert 1 > 1` — the new assertion cannot pass without concurrency.
   - Mutation 0 (first attempt) — `timed_run(4)` → `timed_run(1)`: FAILED
     `assert 0 == 28` — **invalid mutation**, discarded: changing the leg's
     worker count also changes its tag (`f"w{workers}"` → `w1`), colliding
     both legs onto the same state DB / out dir; the "parallel" leg then
     re-harvested the serial leg's DB (skip-driven, 0 LLM calls). Not
     evidence about concurrency; superseded by Mutation A.

## 7. Failures (QAQC) or findings (auditor)

None to report.

## 8. Open flags for the next role

- `test_full_seven_category_run_parallel_speedup` keeps the
  `parallel_speed` marker (conftest registers it; CI's best-of-3 de-flake
  leg may select it). The new assertions make the marker's timing-sensitivity
  rationale obsolete for THIS test — the auditor may wish to retire the
  marker/best-of-3 leg now that the flake mechanism is gone. Not done here
  (conftest and workflow config are fenced).
- The speedup test still prints the wall-clock ratio as a diagnostic
  (`tests/test_remediation_r14.py:1213-1217`); it is informational only
  (asserted nowhere).

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 907422f
HEAD_AT_RETURN: 907422f
TREE_AT_RETURN: 1 modified, 1 untracked
REPORT_PATH: qa_qc/reports/R14-FLAKE-1_coder_notes.md
BATTERY:
  pytest:           PASS 838 passed, 1 skipped (0 failed)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (all probes fixed (0 confirmed))
  targeted-r14:     PASS 2 passed in 26.91s (x3 consecutive)
  scope:            CLEAN (only tests/test_remediation_r14.py modified)
  byte-identity:    CLEAN (p0p1_iter4 untouched; report file LF/UTF-8)
  eol:              CLEAN (CR 0 on every touched file)
CRITERIA:
  C1 "real concurrency proven + deterministic bound"  MET — in-flight maxima
     serial 1 / parallel 4 observed (tests/test_remediation_r14.py:1219-1221);
     forced-serial mutation FAILS `assert 1 > 1` (§6.3)
  C2 "byte-identity comparison deterministic"         MET — equal-length w1/w4
     layout at every level (tests/test_remediation_r14.py:1258-1267);
     PYTHONHASHSEED 0 and 12345 both pass (§2.4)
  C3 "no assertion weakened; docstrings true"         MET — git diff shows only
     the ratio assert replaced (mandated by C1); docstrings reworded
  C4 "full suite green incl. both tests"              MET — 838 passed, 1 skipped
     in 104.24s (§2.5)
  C5 "new assertions fail pre-fix for right reason"   MET — OLD test FAILS at
     907422f with `2.14x` (§2.1); NEW test file passes there (module unchanged,
     §6.2); forced-serial mutation FAILS (§6.3)
FILES_CHANGED:
  - tests/test_remediation_r14.py — C1: _Counters gains llm_in_flight /
    llm_max_in_flight (thread-safe) + llm_done(); _sim_llm brackets its body in
    try/finally; the speedup test's `assert ratio >= 3.0` replaced by the
    in-flight overlap assertions + strict `parallel_wall < serial_wall`
    (comments justify the bound). C2: byte-identity test's legs renamed to
    equal-length tags w1/w4 at every level (out dir, yaml name, state-DB name)
    with all listings sorted; no comparison loosened; docstrings updated
TESTS_ADDED: 0  # no new test functions; two existing tests rewritten in place
APPROACH:
  Defect A: the speedup pin asserted a fixed wall-clock ratio between two
  run() legs; measured 2.14x-3.32x on identical code (13 handoff samples
  2.94-3.00x, all below the line) — a hardware-speed lottery, red with real
  concurrency intact. Fix: assert the in-flight overlap count (exact counts
  recorded under the sim's lock: parallel >= 2, serial == 1) plus a strict
  relative wall bound that keeps "parallelism helps" without a fixed
  threshold. Defect B: the byte-identity legs' paths differed in length
  (serial/par tags), so any path-bearing artifact could differ by length and
  order-sensitive comparisons could flip with PYTHONHASHSEED; fix: equal-length
  leg names (w1/w4) at every level + sorted listings, comparisons unchanged.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - The parallel_speed marker + CI best-of-3 leg are now redundant for this
    test (deterministic assertions); retirement is fenced (conftest/config).
  - `parallel_wall < serial_wall` is a wall-clock comparison (relative, not
    fixed): ~3x observed gap, chosen as the deterministic residue of the
    retired ratio pin.
UNVERIFIED:
  - None
VERDICT: DONE
=== END RETURN ===
```
