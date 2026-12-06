# Coder Handoff — `R14-FLAKE-1` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-05 by the orchestrator (auditor role)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `907422f`
> **Working tree at issue:** CLEAN

---

## 1. Your role

You are the **CODER**. Implement exactly this one task and its regression changes.
You do not verify your own work — an independent QAQC pass follows, then an auditor
gate.

Rules:

- Read section 3 (binding context) before editing anything.
- Scope discipline: only `tests/test_remediation_r14.py` may change. Do not touch
  `gemma_dataset_harvester.py`, `tests/conftest.py`, `qa_qc/`, or any other file.
- Do not weaken, delete, skip, or xfail existing tests or probe assertions.
- Do not add dependencies.
- Do not commit. Leave the tree dirty for verification.
- Every file you touch must be UTF-8 and LF only (CR = 0).
- **Leave `tests/test_remediation_p0p1_iter4.py` byte-identical.** It is CRLF in
  the working tree and LF in the repo blob; `qa_qc/tree_audit.py` compares raw bytes
  against HEAD, so any edit to it makes the audit FAIL. Do not touch it.

---

## 2. Objective

### 2.1 The defect (measured, not assumed)

Two tests in `tests/test_remediation_r14.py` are environment-fragile. Both are
real failures at this base commit in a clean `git worktree` at `907422f`, with no
other changes on disk:

**Defect A — brittle wall-clock speedup assertion.**

`tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup`
(line ~1189) asserts:

```python
assert ratio >= 3.0, f"parallel speedup below the 3x acceptance: {ratio:.2f}x"
```

where `ratio = serial_wall / parallel_wall` is a **wall-clock** ratio of two
`gh.run()` invocations with latency-injected fakes.

Observed on this machine (Windows, Python 3.14.6, 236 CPU/threads), captured via
`Start-Process ... -WindowStyle Hidden` so no console is attached:

| sample | serial (s) | parallel (s) | ratio |
|---|---|---|---|
| 1 | 19.83 | 6.70 | 2.96x |
| 2 | 19.84 | 6.76 | 2.94x |
| 3 | 19.82 | 6.66 | 2.98x |
| 4 | 19.77 | 6.59 | 3.00x |
| 5 | 19.73 | 6.66 | 2.96x |
| earlier samples (session) | ~19.8 | 6.73 / 6.67 / 6.77 / 6.70 | 2.95 / 2.97 / 2.94 / 2.97 |

13 samples, **all below 3.0**; the clean-worktree baseline reproduces it (2.94 /
2.97 / 2.94). The parallel leg genuinely runs concurrently — the test's own
thread-count assertion (`len(parallel_stats["llm_thread_names"]) > 1`) passes — but
the fixed 3.0 threshold is not reachable on hardware where ~80ms of per-call
overhead eats the fourth leg's gain.

**Defect B — path-length- and order-dependent "byte-identical" comparison.**

`tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical`
asserts the serial (`workers=1`) and parallel (`workers=4`) runs produce byte-
identical outputs. The latent fragility:

1. Each leg runs in its own run-owned `tmp_path` subdirectory
   (`out-w1/`, `out-w4/` plus run-specific scratch). The absolute directory prefix
   has a **different length per leg and per pytest run** (pytest's
   `test_..._<pid-number>` dir grows), because of the `pytest-of-<user>\\\\pytest-<N>` segment and pid.
2. Any code path whose iteration order depends on a `str`/`bytes` hash can flip when
   the prefix length changes (`PYTHONHASHSEED` is randomized). It also changes the
   relative lengths of strings that may be embedded in the compared artifacts — and
   the two legs' paths are **not the same length**.
3. `os.listdir` order is filesystem-dependent and is not sorted by the test before
   comparing file sets.

This passed in the current full run, but it is not deterministic: the same test
can flip on another machine, another run counter, or a different hash seed. This
is the class of task that will change manifest/ordering code next, so pin it now.

### 2.2 Acceptance criteria

- **C1.** `test_full_seven_category_run_parallel_speedup` still proves *real*
  concurrency — specifically, that the parallel leg's LLM calls arrive on **more
  than one worker thread** while the serial leg's arrive on exactly one — and
  still exercises `gh.run()` end-to-end with `--workers 1` vs `--workers 4`.
  The wall-clock assertion must be replaced with a deterministic bound that
  **cannot pass when there is no concurrency** and **cannot fail when there is
  concurrency**. Do not simply lower `3.0` to a number that happens to pass; a
  second fixed wall-clock constant with the same properties is not acceptable.
- **C2.** `test_serial_vs_parallel_outputs_byte_identical` is deterministic: the
  comparison must not depend on the absolute length of the per-leg directory, on
  `PYTHONHASHSEED`, or on `os.listdir` order. Make the helper that builds the
  per-leg directories produce the **same-length** relative layout for both legs
  (for example, identical-length leg names such as `w1`/`w4` — both are two chars
  — used at every level), and sort file listings before comparing. The
  comparison must still be a real byte-for-byte comparison of corpus and staging
  files and a real parsed-manifest comparison; do not loosen what is compared.
- **C3.** No existing assertion is deleted or weakened. Test names and docstrings
  stay truthful (update a docstring if its sentence is no longer true, e.g. if it
  names a ratio threshold). New docstrings must describe what is actually
  asserted.
- **C4.** The full suite is green with BOTH tests included (no `--deselect`, no
  skip). `python -m pytest tests -q` → 0 failed.
- **C5.** Each new/changed assertion must **fail for the right reason** on the
  pre-fix commit. Prove this: in a `git worktree` at `907422f`, apply your test
  file, and show the new test fails there in the exact way the defect predicts (or
  explain, with evidence, which parts are unchanged and therefore cannot fail
  pre-fix).

---

## 3. Binding context

### 3.1 What R-14 actually guarantees (do not over- or under-claim)

R-14's ratified contract (agent docs / `handoffs/README.md`) is: a `--workers N`
run does the preview/LLM phases concurrently and produces output
**byte-identical** to the serial baseline, and the parallel path is **faster**
when the LLM (or any injected latency) dominates. The speedup number is an
*acceptance measurement*, not a data-integrity invariant. Therefore:

- Concurrency must remain *proven* (thread count > 1 in the parallel leg).
- The data-integrity invariant is *byte-identity*, and that is the invariant
  that must be made deterministic. The speedup check must remain a genuine
  "parallelism helps" check, but expressed without a fixed wall-clock ratio.

A correct approach for C1 is to compare the *simulated work time* (the sum of
injected latency is fixed and known) against actual elapsed time: the parallel
leg, for `workers=4` and N independent calls, should complete in roughly
`ceil(N/4)` call-slots, i.e. elapsed `<<` serial elapsed. Assert
`parallel_wall <= serial_wall * 0.6` (or similar) only if you can justify it as a
bound derived from the injected parameters (28 LLM calls at 550ms, workers=4 →
ideal ~2s, serial ~19.8s; observed ~6.7s). A far better option is to remove the
wall-clock dependence entirely by recording, in the test double, the **maximum
number of concurrent in-flight LLM calls** and asserting it is `> 1` in the
parallel leg and `== 1` in the serial leg, plus (optionally) that total elapsed
time is below a generous ceiling that cannot be reached serially. Pick one, and
justify it in a comment.

### 3.2 Constraints from the repo

- Tests build fakes and inject them (`gh.HfApi`, `gh.hf_load_dataset`,
  `gh.ask_gemma_schema_map`) — the module is not imported for the real network.
  Keep using the same seam-injection pattern; do not add new module globals.
- The suite runs under `filterwarnings`/hermetic seams set up in
  `tests/conftest.py`; read it before writing the helper. Do not edit conftest.
- `pytest-xdist` is not in the dependency set (it is not used); run the suite
  serially.

### 3.3 Prior-art and files to read first

- `tests/test_remediation_r14.py` (the two target tests and `_sim_*` helpers and
  the `_Counters`/`_Catalog`/`_sim_loader`/`_sim_llm` doubles).
- `tests/conftest.py` (hermetic seams).
- `qa_qc/tree_audit.py` (how scope/byte-identity/EOL are checked — read the
  byte-identity rule: raw bytes vs HEAD blob).
- `handoffs/README.md` §7.6 (evidence-file format) and §7.2 (coder block).

---

## 4. Current state (expected file set)

| File | Must/should change? |
|---|---|
| `tests/test_remediation_r14.py` | **yes** — the only test file you may edit |
| `gemma_dataset_harvester.py` | **no** — byte-identical |
| `tests/conftest.py`, `qa_qc/*`, configs, docs | **no** |
| `tests/test_remediation_p0p1_iter4.py` | **no** — see EOL warning in §1 |

If you believe a source change is genuinely required to make C1/C2 hold, **stop
and say so** with a precise diagnosis; do not edit the module this iteration.

---

## 5. Mandatory battery (run before reporting)

Run from the repo root, capture raw output:

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py
python -m pytest "tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup" "tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical" -q
python qa_qc/probe_findings.py --expect-fixed
```

Expected:

- full suite: **0 failed** (baseline was 837 passed, 1 skipped, 1 known-fail; after
  your fix: 0 failed with the R-14 tests included).
- pyflakes: exit 0.
- the two targeted tests: pass.
- probe sentinel: `all probes fixed (0 confirmed) - exit 0`.

Then verify:

- **EOL:** every file you touched has CR = 0. Check with:
  `python -c "import pathlib;b=pathlib.Path('tests/test_remediation_r14.py').read_bytes();print('CR',b.count(b'\r'))"`,
  plus any helper report you wrote under `qa_qc/reports/`.
- **Scope:** `git status --porcelain` shows only `tests/test_remediation_r14.py`
  modified (and your report file under `qa_qc/reports/` untracked).

---

## 6. Firsthand requirements (what QAQC will reproduce)

QAQC will:

1. Re-run the full battery independently.
2. Read the diff and confirm C3 (no assertion deleted/weakened, docstrings true).
3. Execute your falsification worktree at `907422f` and confirm your new tests
   fail there for the predicted reason (C5), or that the parts that cannot are
   named.
4. Independently verify C2's determinism: run the byte-identical test twice with
   `PYTHONHASHSEED` set to two different values (`PYTHONHASHSEED=0` and
   `PYTHONHASHSEED=12345`) and confirm both pass.
5. Verify C1: temporarily force the parallel leg to serial (e.g. monkeypatch or a
   copy of the test with `workers=1` for the "parallel" leg, in the QAQC scratch
   dir) and confirm your speedup/concurrency assertion **fails** — i.e. it cannot
   pass without concurrency.

Make these reproducible for QAQC.

---

## 7. Return contract

Write your working note (commands + trimmed output + reasoning) to
`qa_qc/reports/R14-FLAKE-1_coder_notes.md` (UTF-8, LF; that file may be untracked).
Do not edit other roles' reports or `qa_qc/cycle_log.md`.

End both that file and your chat reply with this block, identical:

```
=== HANDOFF RETURN ===
TASK: R14-FLAKE-1 — Deterministic R-14 speedup + byte-identity tests
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 907422f
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/R14-FLAKE-1_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  targeted-r14:     PASS | FAIL <test ids>
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 "<real concurrency proven + deterministic bound>"  MET | UNMET — <evidence>
  C2 "<byte-identity comparison deterministic>"         MET | UNMET — <evidence>
  C3 "<no assertion weakened; docstrings true>"         MET | UNMET — <evidence>
  C4 "<full suite green incl. both tests>"              MET | UNMET — <evidence>
  C5 "<new assertions fail pre-fix for right reason>"   MET | UNMET — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<test ids or line ranges>
APPROACH:
  <3-6 sentences: root cause -> fix mapping>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 8. Fences

- **Do not edit** `gemma_dataset_harvester.py`, `tests/conftest.py`, any
  `qa_qc/*.py`, any `configs/`, `categories.yaml`, or other docs.
- **Do not touch** production tree `harvested_datasets/`, `harvester_state.db`, or
  any rollback snapshot.
- **Do not edit** `tests/test_remediation_p0p1_iter4.py` (CRLF-vs-blob hazard).
- Do not run any live network harvest. This is an offline test task.
- Do not `git commit`, `git stash`, or `git checkout` on the working tree.
- Falsification must use `git worktree` under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\` — never `git stash` on a dirty
  tree.

If the fix cannot be done within these fences, return `BLOCKED` with the exact
reason.
