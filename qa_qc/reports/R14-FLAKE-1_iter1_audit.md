# R14-FLAKE-1 iteration 1 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests |
| Role | AUDITOR (read-only judgment gate) |
| Mode | A (repo access + shell) |
| Base commit | `907422f` (`codex/kaggle-source-plan`) |
| Date | 2026-12-06 |
| HEAD at return | `907422f` (no commits) |
| Tree at return | 1 modified (`tests/test_remediation_r14.py`), 26 untracked (handoffs, coder notes, QAQC evidence + logs) |
| Inputs | `handoffs/R14-FLAKE-1_coder_handoff.md`, `handoffs/R14-FLAKE-1_qaqc_handoff.md`, `qa_qc/reports/R14-FLAKE-1_coder_notes.md`, `qa_qc/reports/R14-FLAKE-1_iter1_qa.md`, the diff |

## 2. Decision I had to make myself

The only contestable design point is the retained `assert parallel_wall < serial_wall`
(`tests/test_remediation_r14.py:1226`): a wall-clock comparison inside a task whose
entire purpose was to remove wall-clock dependence. C1 permitted a *deterministic*
bound ("cannot fail when there is concurrency"); a relative wall check is not, in
isolation, deterministic. So the question is whether that line is **guarded** — i.e.
whether it can ever be the assertion that fails when concurrency is present.

I tested it rather than reading the prose:

| Probe | Setup | First assertion to fire |
|---|---|---|
| P1 (`audit_guard_probe.py`) | parallel leg forced serial (tag held `w4`), all asserts present | `assert len(parallel_stats["llm_thread_names"]) > 1` at line 1210 |
| P2 (`audit_guard_probe2.py`) | thread-count asserts removed, parallel forced serial, in-flight + wall kept | **`assert parallel_stats["llm_max_in_flight"] > 1` → `assert 1 > 1`**, ratio 1.00x, exit 1 |

P2 is decisive: with the serial run measuring 18.90s vs 18.86s (ratio 1.00x), the
**in-flight** assert fires first. The wall bound at 1226 is never evaluated without
concurrency already proven by a deterministic check. It is therefore *guarded*, not
an independent gate — it can only turn red if a genuinely concurrent run is slower
than a serial one, a condition the fake's fixed 550ms sleep cannot produce
(~3x structural margin, observed 2.9–3.3x across ~20 samples from three separate
runners). This is an acceptable "non-vacuity residue", not a flake reintroduction.
I record it as a SUGGESTION (drop the wall line to a print; the in-flight asserts
already carry C1) with owner `R14-FLAKE-1-refinement`, not a required change.

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| C1 concurrency proven + deterministic bound | **MET** | In-flight overlap asserts at `tests/test_remediation_r14.py:1224-1225` are lock-guarded and exception-safe (`_Counters.add_llm` inc/gate at :322-326, `llm_done` dec, `_sim_llm` dec in `finally` at :278-290); serial `== 1` / parallel `> 1` are exact counts. Wall bound guarded (P2 above). |
| C2 byte-identity deterministic | **MET** | `_cfg` `out-{tag}` (:342), `_sim_config` `sim-{tag}.yaml` (:1155), `_write_config` `state-{name}.db` (:355) — all driven by two-char tags `w1`/`w4`, equal length at every level. Staging globs sorted (:1292-1293); corpus comparison is a fixed-name tuple loop (deterministic). QAQC ran both hash seeds; comparison bodies unchanged vs pre-fix. |
| C3 no assertion weakened | **MET** | Diff removes exactly `assert ratio >= 3.0`; all other asserts intact (`git diff` lines 1201-1232 unchanged except the three new ones). Docstrings reworded to describe the in-flight proof. One minor prose inaccuracy ("every listing sorted") corrected by the coder's own notes and flagged/ACCEPTED by QAQC — the affected comparison is a fixed tuple loop, so the sentence is loose but not false about behavior. |
| C4 suite green incl. both tests | **MET** | My re-run this session: `838 passed, 1 skipped`; QAQC: `838 passed, 1 skipped in 97.83s`. No deselect/skip. |
| C5 new asserts fail pre-fix for right reason | **MET** | New assertions' failure mode is concurrency loss, proven by P2 and QAQC `..._12` (both reduce to `assert 1 > 1`). The "cannot-fail-pre-fix" residual (the new file also passes at `907422f` because the module always dispatched concurrently) is correctly labelled by both coder and QAQC. |

## 4. Firsthand checks

- Diff read in full; no source/conftest/config touched. `git status --porcelain`:
  one tracked modified file; untracked are handoffs + evidence.
- `qa_qc/tree_audit.py` at issue: **PASS** (571 files content-identical to HEAD
  except the declared one; EOL CR=0). `tests/test_remediation_p0p1_iter4.py` raw
  bytes untouched.
- Two independent mutation probes (P1, P2) executed this session.
- QAQC's evidence file (`R14-FLAKE-1_iter1_qa.md`) and mutation probe
  (`R14-FLAKE-1_iter1_mutation_probe.py`) read; its tag-decoupling matches mine.

## 5. Scope / EOL / coverage

- Scope CLEAN; EOL CLEAN; coverage N/A (test-only change).

## 6. Falsification results

Both probes fail the test for the reason the task predicts (loss of concurrency),
not for an environmental reason. The serial leg in P2 measured 18.90s vs 18.86s —
i.e. the *old* fixed `>= 3.0` ratio would have failed here with real concurrency
absent, which is exactly the state the new assertions must catch, and they do.

## 7. Findings

1. `[observation]` `tests/test_remediation_r14.py:1226` — `assert parallel_wall < serial_wall`
   is a relative wall-clock check. It is **guarded** by the in-flight asserts
   (:1224-1225), so it cannot be the gate for a correctly-concurrent run; but it is
   still the only ambient-load-sensitive line left in the test. Non-blocking.
2. `[observation]` `qa_qc/reports/R14-FLAKE-1_iter1_qa.md` header says "197 log
   files"; on disk there are 21 logs + 4 report/script files = 26 untracked
   (git status). Transcription artifact in the QA return; not a code or evidence
   defect.
3. `[observation]` The `parallel_speed` marker and a CI best-of-3 re-run leg (if
   present) are now redundant for this test. `conftest.py` / `.github/` are out of
   this task's scope; DEFER to a config task.

## 8. Open flags for the next role

- The wall-bound guard is the only thing to re-check if the speedup test is ever
  edited again: keep it *after* the in-flight asserts.
- Roster: coder is served from the same `mistral` provider as QAQC, so for
  KAGGLE-* tasks I will use `alibaba-token-plan/qwen3.8-flash` for third-family
  adversarial spot checks where independence matters.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 907422f
HEAD_AT_RETURN: 907422f
TREE_AT_RETURN: 1 modified, 26 untracked
REPORT_PATH: qa_qc/reports/R14-FLAKE-1_iter1_audit.md
BATTERY:
  pytest:           PASS 838 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13)
  targeted-r14:     PASS
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
  coverage:         N/A
CRITERIA:
  C1 "concurrency proven + deterministic bound"  MET — in-flight overlap asserts
     at :1224-1225, exception-safe lock counters; wall bound guarded (probe P2)
  C2 "byte-identity deterministic"               MET — equal-length w1/w4 at
     :342/:355/:1155, sorted staging globs, corpus fixed-name loop, both seeds
  C3 "no assertion weakened"                     MET — only ratio assert removed
  C4 "suite green incl. both tests"              MET — 838 passed, 1 skipped
  C5 "new asserts fail pre-fix, right reason"    MET — loss of concurrency ⇒
     assert 1 > 1 (P2), not machine speed
FINDINGS:
  1. [observation] tests/test_remediation_r14.py:1226 — relative wall bound is
     guarded by :1224-1225; non-blocking.
  2. [observation] qa_qc/reports/R14-FLAKE-1_iter1_qa.md header says 197 logs;
     on disk 21 logs (26 untracked total). Transcription artifact.
  3. [observation] parallel_speed marker / CI best-of-3 now redundant for this
     test; config task owns retirement.
SUGGESTIONS:
  - Drop :1226 to a print (in-flight asserts already carry C1); guarded today,
    so optional. — owner: R14-FLAKE-1-refinement
  - Retire the parallel_speed marker / CI best-of-3 leg scheduled once. — owner: future config task
UNVERIFIED: NONE
VERDICT: APPROVE
=== END RETURN ===
```
