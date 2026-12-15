# Coder Handoff — `EXEC-1C` (iteration 2, small)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-15 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `50a0754` (iteration-1 checkpoint)
> **Working tree at issue:** CLEAN
> **Baseline at issue:** **1294 passed / 1 skipped / 1 failed** — the one failure is
> `tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface`
> (an EXEC-1A structural pin: "exactly one `subprocess.run` call site").
> **Authority:** owner decision 2026-12-14 (WSL2 Ubuntu backend) +
> `handoffs/EXEC-1C_design.md` + `handoffs/EXEC-1C_coder_handoff.md` (C1–C8).

---

## 1. Your role

You are the **CODER**. Finish EXEC-1C: adapt the one structural pin the iteration-1
implementation legitimately breaks (without weakening it), run the full battery, run
the four C8 mutants on copies, and write the coder report. Iteration 1 landed the
code and `tests/test_exec1c_wsl.py` (29 passed); **no coder report or mutant
evidence exists yet** — iteration 1 hit its turn cap before the full suite.

Rules: no new code behavior except if a genuine bug is found (report it); do not
weaken/delete/skip tests; no commits; UTF-8/LF (CR=0); the CA repo READ-ONLY; no
orphan processes/temp dirs.

**Turn budget:** this is a small task — do the pin edit, run
`pytest tests/test_exec1a_payload_census.py -q` (seconds), run the four mutants on
copies with targeted `-k` tests, run the full suite ONCE (~2.5 min), then write the
report. Do not poll long commands.

---

## 2. The pin to adapt (precise, non-weakening)

`tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface`
currently asserts `len(subprocess_run_sites) == 1` and that the single site is
inside `_io_exec_run_record`. EXEC-1C adds **two** `subprocess.run` probes in
`_exec1c_preflight` (the fail-closed `bwrap --version` check and the `python3`
resolve check) — harness probes, never candidate execution. The pin must enumerate
the sanctioned surface **exactly** instead of counting 1:

- keep the single top-level `subprocess` import pin and every `exec`/`eval`/
  `compile` zero-execution assertion unchanged (the `re.compile` exception stays);
- replace the `len == 1` / single-site assertion with an exact map over
  `_enclosing_function(site)`:
  `{"_io_exec_run_record": 1, "_exec1c_preflight": 2}` — any site anywhere else
  (or an unexpected extra site in those functions) fails;
- update the docstring/comment to name the EXEC-1C preflight as the second
  sanctioned surface (EXEC-1B child spawn + EXEC-1C preflight probes).

This is a forced-pin adaptation: the structural guarantee is preserved and
tightened (an exact per-function census rather than a bare count).

---

## 3. Acceptance criteria

> **X1 — pin adapted.** `test_module_has_no_execution_surface` passes with the
> exact per-function census `{"_io_exec_run_record": 1, "_exec1c_preflight": 2}`,
> the single top-level `subprocess` import pin, and all zero-execution assertions
> intact. Enumerate any other forced pin you touch (expected: none).
>
> **X2 — full battery.** `python -m pytest tests -q` → **1295 passed, 1 skipped**
> (1266 baseline + 29 new `test_exec1c_wsl.py` tests); `python -m pyflakes
> gemma_dataset_harvester.py tests` exit 0; `--help` exit 0; version
> `0.10.0-exec1c`; CR=0 on changed files; CA repo clean.
>
> **X3 — C8 mutants on copies (outside the repo).** Each a valid program (py_compile
> guard), each killed by its intended test (pytest rc==1 + intended failure), plus a
> pristine control that passes all four:
> (a) drop `--unshare-all` from `_exec1c_bwrap_argv` → argv unit test red;
> (b) make `_exec1c_preflight` return a hard-coded python path without probing →
>     the preflight-failure unit test red;
> (c) remove the `{124, 137}` timeout mapping in `_io_exec_run_record` →
>     the timeout-mapping unit test red;
> (d) drop the `prlimit`/`--as`/`--nproc` args from the argv → argv unit test red.
>
> **X4 — coder report.** Write `qa_qc/reports/EXEC-1C_iter2_coder.md` covering the
> whole task (iter1 + iter2): battery values, the forced pin, the version pins, the
> integration tests (ran on this host), the four mutants, deviations, and the
> HANDOFF RETURN block.

---

## 4. Expected file set

- Modified: `tests/test_exec1a_payload_census.py` (the pin adaptation; version
  literal already updated in the checkpoint).
- Possibly `tests/test_exec1c_wsl.py` only if a genuine test bug is found (report
  it); no production change expected.
- New: `qa_qc/reports/EXEC-1C_iter2_coder.md` (+ optional evidence dir).
- Fenced: everything else; CA repo untouched.

---

## 5. Return contract

Leave the tree dirty. Write `qa_qc/reports/EXEC-1C_iter2_coder.md` and end it and
your chat reply with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend (iteration 2)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 50a0754
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1C_iter2_coder.md
BATTERY:
  pytest:           PASS 1295 passed, 1 skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.10.0-exec1c | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  X1 .. X4          MET | UNMET — <one-line evidence each>
FORCED_PINS:
  - test_module_has_no_execution_surface — <old invariant> -> <exact census>
MUTANTS:
  - (a) drop --unshare-all — KILLED by <test> | SURVIVED
  - (b) no preflight probe — KILLED by <test> | SURVIVED
  - (c) no 124/137 mapping — KILLED by <test> | SURVIVED
  - (d) no prlimit args — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
