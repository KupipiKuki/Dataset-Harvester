# R-16 iteration 1 — orchestrator verification

> **Artifact class:** orchestrator re-run, not QAQC evidence. Produced under
> `handoffs/README.md` §8.3. The QAQC return (`R-16_qaqc_return.md`) is a separate
> artifact and is not modified by this file.
>
> Raw logs are the source of truth: `qa_qc/reports/logs/R-16_iter1_*.log`, indexed
> by `qa_qc/reports/logs/R-16_iter1_manifest.json` (sha256 per log).

## 1. Provenance

| Field | Value |
|---|---|
| Date (UTC) | 2026-11-29T03:46:37Z |
| Machine | Windows-11-10.0.26300-SP0, AMD64 |
| Python | 3.14.6 (`C:\Users\jmc53\AppData\Local\Python\pythoncore-3.14-64\python.exe`) |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Base commit (R-16 base) | `c652532` |
| HEAD at run | `b80bc07` (3 workflow commits after the base; no R-16 content in them) |
| Working tree | DIRTY: 10 modified, 3 untracked — the R-16 change set |
| Driver | `qa_qc/reports/R-16_iter1_orchestrator_battery.py` (re-runnable) |
| Speed sampler | `qa_qc/reports/R-16_iter1_speed_samples.py` |
| Who ran | orchestrator, on the owner's machine |

`git diff --stat` vs HEAD = **10 files, 1165 insertions, 208 deletions**, which
matches the change set the handoff declared. The 26-file `git diff --stat c652532`
includes the three workflow commits and is not the R-16 scope.

## 2. Battery

| # | Command | Exit | Expected | Observed | Verdict | Log |
|---|---|---|---|---|---|---|
| 01 | `python -m pytest tests -q` | 0 | 609 passed, 1 skipped | 609 passed, 1 skipped in 66.76s | PASS | `logs/R-16_iter1_01_pytest.log` |
| 02 | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | 0 | exit 0, no output | exit 0, no output | PASS | `logs/R-16_iter1_02_pyflakes.log` |
| 03 | `python qa_qc/probe_findings.py` | 1 | 0/13, exit 1 | 0/13, exit 1 | PASS (expected state) | `logs/R-16_iter1_03_probes_default.log` |
| 04 | `python qa_qc/probe_findings.py --expect-fixed` | 0 | sentinel exit 0 | `SENTINEL: all probes fixed (0 confirmed) - exit 0` | PASS | `logs/R-16_iter1_04_probes_sentinel.log` |
| 05 | `python gemma_dataset_harvester.py --help` | 0 | CLI surface | 11 flags present incl. `--recover`, `--unlock` | PASS | `logs/R-16_iter1_05_help.log` |
| 06 | `git status --porcelain` | 0 | 10 M + 3 ?? | 10 M + 3 ?? | PASS | `logs/R-16_iter1_06_scope.log` |
| 07 | `git diff --stat c652532` | 0 | — | 26 files (includes workflow commits) | INFO | `logs/R-16_iter1_07_diff_stat_base.log` |
| 08 | `git diff --stat` | 0 | 1165/208 | 1165/208, 10 files | PASS | `logs/R-16_iter1_08_diff_stat_head.log` |
| 09 | `python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q` | 0 | 609 passed | 609 passed in 66.70s | PASS | `logs/R-16_iter1_09_coverage_run.log` |
| 10 | `python -m coverage report -m` | 0 | — | 1666 stmts, 22 miss, **99%** | PASS | `logs/R-16_iter1_10_coverage_report.log` |

Coverage missing lines: `210-211, 215-216, 220-221, 232-233, 238-239, 2687,
2725, 5253-5254, 5268-5269, 5280-5281, 5312-5313, 5806, 5810`.

## 3. The only failing gate: the R-14 speed leg

`tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup`
asserts a serial/parallel wall-clock ratio `>= 3.0`. On the R-16 tree it shows two
failure modes: a distinct ~2 s slow mode, and a thin margin near the threshold. At
the base commit it is tight and unimodal.

| Tree | Sample | Serial | Parallel | Ratio | Result | Source |
|---|---|---|---|---|---|---|
| `c652532` (worktree) | 1 | 19.41 s | 6.27 s | 3.10x | pass | terminal transcript |
| `c652532` (worktree) | 2 | 19.36 s | 6.25 s | 3.10x | pass | terminal transcript |
| `c652532` (worktree) | 3 | 19.24 s | 6.26 s | 3.07x | pass | terminal transcript |
| R-16 tree | 1 | 19.18 s | 8.40 s | **2.28x** | **FAIL** | `logs/R-16_iter1_11_speed_sample1.log` |
| R-16 tree | 2 | 19.15 s | 6.06 s | 3.16x | pass | `logs/R-16_iter1_11_speed_sample2.log` |
| R-16 tree | 3 | 19.17 s | 6.06 s | 3.16x | pass | `logs/R-16_iter1_11_speed_sample3.log` |
| R-16 tree (owner, independent) | — | 19.08 s | 8.05 s | **2.37x** | **FAIL** | owner terminal, pasted 2026-11-28 |
| R-16 tree (earlier orchestrator) | — | 19.19 s | 6.41 s | 2.99x | FAIL | terminal transcript, 2026-11-28 |
| R-16 tree (earlier orchestrator) | — | 19.18 s | 6.10 s | 3.15x | pass | terminal transcript, 2026-11-28 |
| R-16 tree (earlier orchestrator) | — | 19.08 s | 6.07 s | 3.14x | pass | terminal transcript, 2026-11-28 |

Reading of the evidence:

- **The serial leg is stable on both trees** (19.08–19.41 s). So this is not global
  CPU throttling or machine load: a throttled machine would slow both legs.
- **The base commit's parallel leg is remarkably tight** (6.25, 6.26, 6.27 s) —
  three samples inside 20 ms.
- **The R-16 parallel leg has a distinct slow mode**: normal samples land at
  6.06–6.41 s, the slow mode at 8.05–8.40 s, with no sample in between across the
  12 R-16 samples taken so far (7 in this table, plus 3.13x/3.11x from the
  iteration-2 runner run, plus the two 2026-11-28 samples below). The slow mode
  costs ~2.0 s and appears in 3 of 9 logged R-16 samples and 0 of 5 at the base
  commit.
- The **2.99x failure is a different event**: its parallel leg (6.41 s) is a
  normal-mode sample, so it failed on ordinary variance near the threshold, not
  on the slow mode. Two phenomena, one test: a genuine slow mode, and a thin
  margin in normal operation.
- The test's own simulation is unchanged between trees (`_SIM_LLM_MS = 550`,
  28 calls, workers=4), so the injected latency cannot explain the difference.

This is recorded as a **material observation, cause unidentified**. It is not
resolved by re-running until it passes; a passing re-run does not explain the slow
mode. Two candidate classes to eliminate, both introduced or touched by R-16:
the run lockfile, and the `.tmp` sweep / `ensure_ascii=False` writer path.

### 3.1 Tree hygiene note (added 2026-11-29)

`qa_qc/tree_audit.py` reports seven pre-existing tracked files whose working copies
have CRLF while their stored blobs are LF. Git reports them as unmodified and none is
an R-16 change; the local `.git/config` overrides the system `core.autocrlf=true` with
`false`, so the checkout keeps CRLF. Recorded as `INFO`, not a failure.

## 4. Reconciliation against the QAQC return

| QAQC return says | Observed here | Status |
|---|---|---|
| `ITERATION: 3` | This is the first R-16 gate; no prior QAQC report exists | mislabelled |
| `REPORT_PATH: NONE` | No evidence file was produced | non-compliant with §7.6 |
| `HEAD_AT_RETURN: ASSERTED` | `b80bc07` | not measured |
| `TREE_AT_RETURN: ASSERTED` | 10 modified, 3 untracked | not measured |
| `pytest: PASS — 609 passed` | True for the coverage run; the owner's plain run was 608 passed + 1 failed at 2.37x | contradicts its own `FLAGS_FOR_AUDITOR` line |
| `byte-identity: ASSERTED` | Not run | required check not performed |
| `eol: ASSERTED` | Not run | required check not performed |
| `FIRSTHAND 1-8, 10` — "code review confirms" | Not reproduced | §5 requires execution, not reading |
| `FIRSTHAND 9 falsification: ASSERTED` | Not run | required check not performed |
| `DISPOSITION 2: REQUIRE-CHANGE` + `VERDICT: PASS` | — | internally inconsistent |
| `DISPOSITION 6: ACCEPT — "--timeout help text accurately describes per-socket-operation"` | The shipped text says "per-call timeout in seconds for every Gemma chat-completion HTTP call" | **false claim** |
| `C1 "CI green on push": MET` | CI has never executed (no remote); only the workflow file is validated | overclaim |
| `FLAG: increase _SIM_LLM_MS from 0.55 to 1.2` | Changing the test's simulation is a test modification, outside QAQC authority | out of scope |

## 5. Disposition

1. The QAQC verdict is **not bookable**. Under `handoffs/README.md` §6 the local
   re-run governs, and the return is a static review with three required checks
   explicitly unexecuted, one disposition contradicting its own verdict, and one
   false statement about shipped text.
2. R-16 is **not approved** and must not be committed. No auditor handoff is
   issued.
3. QAQC iteration 2 is required, with the same task and the same acceptance
   criteria, plus an executed speed comparison against `c652532`.
4. The speed leg is **not** to be made green by editing the test, the threshold, or
   the simulation parameters. If iteration 2 confirms the slow mode is specific to
   the R-16 tree, it is an R-16 regression and goes back to the coder.

## 6. Signature

Verified by the orchestrator on 2026-11-29. Every PASS above is backed by a log in
`qa_qc/reports/logs/` whose sha256 is recorded in
`logs/R-16_iter1_manifest.json`. Rows marked "terminal transcript" were not
captured to a file and are labelled as such rather than presented as artifacts.
