# QAQC Handoff — `R14-FLAKE-1` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-05 by the orchestrator
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `907422f`
> **Working tree at issue:** DIRTY — expected change set: `tests/test_remediation_r14.py` (modified), plus untracked `handoffs/R14-FLAKE-1_coder_handoff.md` and `qa_qc/reports/R14-FLAKE-1_coder_notes.md`.

---

## 1. Your role

You are **QAQC**: an independent verifier. The coder is a different model
(GLIM-5.3-Flash class); your job is skepticism, not repair.

- You must **not** modify source or test files.
- You may write evidence scripts/reports only under `qa_qc/reports/`.
- Judge the code and the evidence, not the coder's confidence.
- When in doubt, FAIL with specifics.

---

## 2. Objective (verbatim)

> **C1.** `test_full_seven_category_run_parallel_speedup` still proves *real* concurrency — specifically, that the parallel leg's LLM calls arrive on **more than one worker thread** while the serial leg's arrive on exactly one — and still exercises `gh.run()` end-to-end with `--workers 1` vs `--workers 4`. The wall-clock assertion must be replaced with a deterministic bound that **cannot pass when there is no concurrency** and **cannot fail when there is concurrency**. Do not simply lower `3.0` to a number that happens to pass; a second fixed wall-clock constant with the same properties is not acceptable.
>
> **C2.** `test_serial_vs_parallel_outputs_byte_identical` is deterministic: the comparison must not depend on the absolute length of the per-leg directory, on `PYTHONHASHSEED`, or on `os.listdir` order. Make the helper that builds the per-leg directories produce the **same-length** relative layout for both legs ... and sort file listings before comparing. The comparison must still be a real byte-for-byte comparison of corpus and staging files and a real parsed-manifest comparison; do not loosen what is compared.
>
> **C3.** No existing assertion is deleted or weakened. Test names and docstrings stay truthful (update a docstring if its sentence is no longer true ...). New docstrings must describe what is actually asserted.
>
> **C4.** The full suite is green with BOTH tests included (no `--deselect`, no skip). `python -m pytest tests -q` → 0 failed.
>
> **C5.** Each new/changed assertion must **fail for the right reason** on the pre-fix commit. Prove this: in a `git worktree` at `907422f`, apply your test file, and show the new test fails there in the exact way the defect predicts (or explain, with evidence, which parts are unchanged and therefore cannot fail pre-fix).

Binding brief: `handoffs/R14-FLAKE-1_coder_handoff.md` §2 (defect evidence) and §3 (R-14 invariant: concurrency proof + byte-identical output; speedup number is an acceptance *measurement*, not an invariant).

---

## 3. Coder's report (verbatim)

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

**Orchestrator verification already performed** (do not trust it; reproduce):
- `python -m pytest tests -q` → **838 passed, 1 skipped**.
- `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` → exit 0.
- `python qa_qc/probe_findings.py --expect-fixed` → exit 0.
- `python qa_qc/tree_audit.py --expect "tests/test_remediation_r14.py" --allow-untracked "handoffs/,qa_qc/reports/R14-FLAKE-1_coder_notes.md"` → **TREE AUDIT: PASS**.
- Falsification mutation I ran (worktree copy of the NEW test, parallel leg forced to `--workers 1`, then the two older thread-count asserts removed): the **new** assertion alone fails with `assert parallel_stats["llm_max_in_flight"] > 1` → `assert 1 > 1` at `tests/test_remediation_r14.py:1222`.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python -m pytest "tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup" "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical" -q
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "tests/test_remediation_r14.py" --allow-untracked "handoffs/,qa_qc/reports/R14-FLAKE-1_coder_notes.md"
git status --porcelain
git diff 907422f --stat
```

Additional (firsthand):

1. Read the diff (`git diff -- tests/test_remediation_r14.py`). Confirm C3: the only removed assertion is `assert ratio >= 3.0`; no other assertion deleted, skipped, or weakened; every docstring that names the ratio threshold is corrected.
2. **C1 determinism (positive):** run the speedup test **5 times**; report each pass and the printed `in-flight max serial/parallel` if visible.
3. **C1 non-vacuity (negative):** in a scratch copy of the test under `qa_qc/reports/`, or a `git worktree` copy, force the parallel leg's `gh.run` to `--workers 1` **and remove** the two pre-existing thread assertions (`len(...llm_thread_names...) == 1` / `> 1`) so only the new in-flight assertion remains. Confirm the test FAILS. (The orchestrator did this at line 1222; reproduce it.)
4. **C2 determinism:** run the byte-identity test twice with `PYTHONHASHSEED=0` and `PYTHONHASHSEED=12345`.
5. **C2 no loosening:** compare the pre-fix and post-fix bodies line by line; confirm the compared artifacts are identical in kind (per-category jsonl via `read_norm`, sorted staging set, parsed manifest, status-matrix guard, physical-rowid DB dump with times stripped). The only intended change is the leg *names* and the equal-length layout.
6. **C5 pre-fix reason:** note that the *old* test at `907422f` is a wall-clock lottery — the orchestrator observed it **pass 6/6** on the current machine (3.06–3.18x) in one sitting, which does not mean the fix is unnecessary; the defect evidence is the 13-sample table in the handoff (2.94–3.00x on the same machine idle). Judge whether the new assertions *remove* the machine-speed dependence, not whether the old test failed this particular time.

---

## 5. Firsthand requirements (do not trust the coder)

- Reproduce every battery line; quote real output.
- Independently read `_sim_llm` and `_Counters.add_llm`/`llm_done`: is the in-flight increment/decrement exception-safe (increment at entry, decrement in `finally`)? Could it over- or under-count?
- Confirm `parallel_wall < serial_wall` cannot pass when there is no concurrency in the *module* sense (i.e., it is a real relative check, not a triviality), while being robust to ambient load.
- Confirm the "equal-length at every level" claim against `_cfg` and `_write_config`: the tag drives the out dir and state-DB name, and `_sim_config` names the yaml `sim-<tag>.yaml` — all two-char tags. State whether any level is still unequal-length.
- I already found one small inaccuracy in the coder report: §4.2 says "Every listing that feeds a comparison is sorted", but the corpus-file comparison is a fixed-name loop over a hard-coded tuple (deterministic by construction, so harmless). Note it; it is not, by itself, a FAIL — decide based on whether it misleads.
- Verify scope, byte-identity, EOL per §4.

---

## 6. Verdict rules

**FAIL** if any of:

- a battery item fails;
- an acceptance criterion is unmet;
- an existing test/assertion was weakened/deleted/skipped beyond the mandated ratio replacement;
- the new C1 assertion can pass without concurrency, or C2 remains hash-seed/order dependent;
- scope drift beyond `tests/test_remediation_r14.py` (plus allowed untracked);
- a docstring sentence is false;
- EOL discipline is broken.

**PASS** only when all of the above are clean.

---

## 7. Return contract

Write `qa_qc/reports/R14-FLAKE-1_iter1_qa.md` using the skeleton in `handoffs/README.md` §7.6, then append this block and paste the same block in your chat reply:

```
=== HANDOFF RETURN ===
TASK: R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 907422f
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/R14-FLAKE-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  targeted-r14:     PASS | FAIL <test ids>
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 "<criterion>"  MET | UNMET — <one-line evidence>
  C2 "<criterion>"  MET | UNMET — <one-line evidence>
  C3 "<criterion>"  MET | UNMET — <one-line evidence>
  C4 "<criterion>"  MET | UNMET — <one-line evidence>
  C5 "<criterion>"  MET | UNMET — <one-line evidence>
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - <item>          ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + why>
FAILURES:           # only when VERDICT is FAIL
  1. <failure> — evidence: <path:line / output> — required change: <acceptance-testable>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Rules: report observed values, not expected ones; `NOT RUN` needs a one-line reason; `FAIL` requires at least one `FAILURES` entry.

---

## 8. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/`, `qa_qc/*.py`, configs, or docs.
- **Do not touch** `tests/test_remediation_p0p1_iter4.py` (CRLF vs repo blob → any edit fails the tree audit).
- Do not `git commit`, `git stash`, or `git checkout` the working tree.
- Falsification worktrees under `C:\Users\jmc53\AppData\Local\Temp\opencode\`. A baseline worktree already exists at `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_base_907422f` (clean `907422f`); you may reuse or make your own.
- Do not run any live network harvest.
