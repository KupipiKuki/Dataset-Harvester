# QAQC Handoff — `EXEC-1B-BATCH` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester` (base `aa3fc19`, baseline 1243 passed / 1 skipped)
> **Working tree at issue:** DIRTY — 9 modified source/test files, no coder report.
> **Task:** EXEC-1B-BATCH — the one-child batched in-process `io_exec` driver
> (owner decision 2026-12-14; design record `handoffs/EXEC-1B-BATCH_design.md`).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify B1–B8 independently.
Skepticism, not repair. Write only under `qa_qc/reports/`; no commits; no task-file
edits; the CA repo READ-ONLY; tests offline; mutations on COPIES.

**Dispatch fact (disclosed):** the coder hit its 80-turn cap (outcome `turn_limit`,
exit 3) after landing the implementation and tests but **before writing its coder
report or the B8 mutant evidence**. There is no
`qa_qc/reports/EXEC-1B-BATCH_iter1_coder.md`. The architect verified the diff and
ran the instrument. Verify from the code, tests, and probe.

---

## 2. Binding inputs

- Contract: `handoffs/EXEC-1B-BATCH_coder_handoff.md` (B1–B8).
- Design: `handoffs/EXEC-1B-BATCH_design.md` (§3 architecture, §4 semantics, §5
  security).
- Changed set: `gemma_dataset_harvester.py`; `tests/test_exec1b_io_exec.py`; the
  version-pin test files (`test_defer_source.py`, `test_duplicate_report.py`,
  `test_exclusion_durability.py`, `test_exec1a_payload_census.py`,
  `test_remediation_r16.py`, `test_remediation_r6.py`, `test_request_tombstone.py`);
  the instrument under `qa_qc/reports/EXEC-1B-BATCH_iter1_qa_evidence/`.
  Everything else is fenced byte-identical.

---

## 3. The instrument (run it, then audit it)

```powershell
cd "C:\Git\Dataset Harvester"
python qa_qc/reports/EXEC-1B-BATCH_iter1_qa_evidence/probe_batch.py
```

28 checks: full pytest (**1266 passed / 1 skipped** = 1243 + 23 new test items),
pyflakes, version `0.9.0-exec1b2`, `--help` exit 0, fenced byte-identity vs
`aa3fc19`, CA repo clean, CR=0, no test function removed (27 changed — the forced
pins — 11 added test functions), version-pin files changed only the literal,
`EXEC1B_PAIR_TIMEOUT_SECONDS` removed, record budget 10.0, the exact
`_IO_EXEC_FORBIDDEN_ATTRS` set; one child per record + driver argv/timeout/stdin/cwd;
per-pair builtins isolation, stdio restore, sys.exit(0)/(1), argv+stdin per pair;
expected outputs never in `inputs.json`/driver/argv; pre-gate rejects all 12
frame/introspection attrs; batch timeout counts 1 + keeps partial stdout (1/2,
pair 1); zero budget → zero spawns/writes; malformed protocol → child-exit reason;
and the four B8 mutants on copies + pristine control (`[0,0,0,0]`).

Architect's run at issue: **28 passed, 0 failed**.

---

## 4. Hand-checks (required)

1. **Forced-pin adaptations are non-weakening.** Inspect the changed tests in
   `tests/test_exec1b_io_exec.py` vs `aa3fc19` (27 functions changed): each must
   preserve its v1 invariant in the batched shape — especially the timeout/no-orphan
   tests (now record-budget timeouts), the subprocess-call-shape test (driver argv,
   `stdin=DEVNULL`, `timeout == EXEC1B_RECORD_BUDGET_SECONDS`), the zero-budget
   test (zero writes now also pinned), and the `_RunSpy` JSONL-protocol helper.
   Confirm no test was deleted or skipped.
2. **Verdict parity.** Read `_io_exec_run_record` and confirm: all pairs match →
   `(True, [])`; any mismatch / non-zero exit / timeout / budget / pre-gate →
   `(False, reasons)`; stats keys unchanged; reason cap unchanged. The candidate
   runs only the pre-gated source, in fresh globals + a fresh `__builtins__` copy,
   with redirected stdio and `sys.argv = [candidate_path]`.
3. **Expected outputs never enter the child.** Confirm only pair INPUTS go into
   `inputs.json`, and the driver source is a fixed harness string. Re-run the
   probe's capture test or your own.
4. **The timeout/partial-stdout semantics.** Confirm `TimeoutExpired.stdout` is
   decoded and evaluated (completed pairs still match); `stats["timeouts"] == 1`;
   the first missing pair is the failure point; no orphan child survives.
5. **Gate hardening.** Confirm `_IO_EXEC_FORBIDDEN_ATTRS` is checked on every
   `ast.Attribute` (called or not) and that the pre-BATCH gate accepted the 12
   payloads (non-vacuity). Confirm `sys` remains allowlisted and legitimate
   programs still pass.
6. **Re-run the battery** and report observed values.

---

## 5. Adversarial probes

1. **Per-pair builtins poisoning via `__builtins__` subscript** (the gate permits
   the Name `__builtins__`; `builtins` the module is forbidden): confirm pair 2 is
   unaffected (fresh dict per pair).
2. **State leakage:** a pair that mutates `sys.stdout`/`sys.argv`/`sys.stdin`
   cannot affect the next pair; a pair that calls `sys.exit(0)`/`sys.exit(1)`/
   raises; a pair that returns without output.
3. **Protocol integrity:** a candidate that prints JSON lines to its own stdout
   must not be able to forge protocol frames (its stdout is a StringIO; the
   protocol rides the driver's real stdout, restored per pair).
4. **A candidate trying frame access** (`sys._getframe`, `gi_frame`, ...) is
   rejected by the pre-gate with zero execution and zero temp dir.
5. **The `--revise` / seam / stats wiring** is untouched; the v1 passthrough for
   non-io payloads is untouched; the pilot-first rail / security prose updated.
6. **Performance claim:** the spawn-count test pins ONE child per record; a
   synthetic 30-pair record timing (spy or real) is optional evidence (not a gate).

---

## 6. Verdict rules

PASS if the battery + probe reproduce, §4 hand-checks hold, B1–B8 are met, and no
material defect survives. FAIL for: a verdict change vs v1, expected outputs
reaching the child, a removed/weakened test, a forged-protocol path, a surviving
orphan, a non-zero-spawn zero-budget path, a fenced change, or a wrong version —
with a reproduction.

---

## 7. Return contract

Write `qa_qc/reports/EXEC-1B-BATCH_iter1_qa.md` (shell-write UTF-8/no BOM/LF if the
write tool is denied, or return the body in chat). End with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-BATCH — one-child batched in-process io_exec driver
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: aa3fc19
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-BATCH_iter1_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.9.0-exec1b2 | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PROBE:
  probe_batch.py:   PASS 28/28 | FAIL <n>
HAND_CHECKS:
  - forced-pin adaptations non-weakening — <yes/no + evidence>
  - verdict parity + driver isolation — <confirmed?>
  - expected outputs never in child — <confirmed?>
  - timeout partial stdout + no orphan — <confirmed?>
  - gate hardening non-vacuous + no over-reject — <confirmed?>
  - battery reproduced — <values>
CRITERIA:
  B1 .. B8          MET | UNMET — <one-line evidence each>
MUTANTS:
  (a) shared builtins — KILLED | SURVIVED
  (b) no frame-attr gate check — KILLED | SURVIVED
  (c) no zero-budget guard — KILLED | SURVIVED
  (d) expected outputs in inputs.json — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```
