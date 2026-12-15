# Auditor Handoff — `EXEC-1B-BATCH` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester` (base `aa3fc19`, version 0.9.0-exec1b2)
> **Reference (READ-ONLY):** `C:\Git\Corpus Architect` — must stay UNTOUCHED.
> **Precondition:** QAQC iteration 1 is **PASS** (`qa_qc/reports/EXEC-1B-BATCH_iter1_qa.md`).
> **Dispatch:** `qa_qc/vibe_audit.ps1 -Model mistral-large-4-0` (read-only; read_file +
> grep + bash for a read-only battery).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna — distinct
families). Read-only final gate for the batched in-process `io_exec` driver. Do not
repair; return APPROVE or REJECT with numbered findings.

**Write fallback:** read-only dispatch. Return the full report body in chat; the
architect persists it as `qa_qc/reports/EXEC-1B-BATCH_iter1_audit.md`. You may run
`python -m pytest tests -q`, `python -m pyflakes ...`, `--help`, and the probe
read-only; the adapter proves the tracked tree unchanged.

---

## 2. Inputs + decisions

- Design: `handoffs/EXEC-1B-BATCH_design.md` (§3 architecture, §4 semantics, §5
  security).
- Contract: `handoffs/EXEC-1B-BATCH_coder_handoff.md` (B1–B8).
- QAQC: `qa_qc/reports/EXEC-1B-BATCH_iter1_qa.md` (PASS) + the probe
  `qa_qc/reports/EXEC-1B-BATCH_iter1_qa_evidence/probe_batch.py`.
- Owner decision 2026-12-14: **batched in-process driver** (accepted semantic
  changes: 2 s per-pair timeout → 10 s record budget; candidate shares the child
  process with the fixed driver, mitigated by gate hardening + expected outputs in
  the parent + per-pair fresh globals/builtins/stdio).
- **No coder report** (the coder hit its 80-turn cap after landing the code and
  tests); the evidence is the code, the tests, and the probe.

**Changed files (vs `aa3fc19`):** `gemma_dataset_harvester.py`,
`tests/test_exec1b_io_exec.py`, the 7 forced version-pin test files
(`test_defer_source.py`, `test_duplicate_report.py`, `test_exclusion_durability.py`,
`test_exec1a_payload_census.py`, `test_remediation_r16.py`, `test_remediation_r6.py`,
`test_request_tombstone.py`). Everything else byte-identical.

---

## 3. Review dimensions

1. **B1/B2 — the batched driver.** One child per record:
   `[python, -I, -B, driver.py, candidate.py, inputs.json]`, `capture_output`,
   `timeout=EXEC1B_RECORD_BUDGET_SECONDS`, `cwd=work_dir`, scrubbed env, `DEVNULL`
   stdin. Fixed driver source; **inputs.json carries pair inputs only** (expected
   outputs never enter the child). Driver: per-pair fresh globals + fresh
   `__builtins__` copy, `sys.argv=[candidate_path]`, redirected stdio/argv restored
   in `finally`, `SystemExit`/`BaseException` handling, JSONL `{index, returncode,
   stdout, stderr}` on the child's real stdout, flushed per pair.
2. **B3 — timeout/budget.** `EXEC1B_PAIR_TIMEOUT_SECONDS` removed; the 10 s record
   budget is the sole bound; `TimeoutExpired` keeps partial stdout, counts
   `timeouts == 1`, and evaluates completed pairs; the first missing pair is the
   failure point; zero/negative budget fails pre-spawn with zero writes/zero spawns;
   no orphan child on timeout.
3. **B4 — verdict parity + stats.** Same verdict as v1 per-pair for every fixture
   (all match → fresh; any mismatch/exit/timeout/budget/pre-gate → quarantine);
   same 7 stats keys; same reason cap; malformed protocol lines ignored; protocol
   indices validated.
4. **B5 — gate hardening.** `_IO_EXEC_FORBIDDEN_ATTRS` (12 frame/introspection
   names) checked on every `ast.Attribute` (called or not) with a bounded
   `pre-gate:` reason; non-vacuous (pre-BATCH gate accepted the payloads);
   legitimate programs still pass; the security-posture prose names the
   co-residence residual risk; the heuristic-not-a-boundary statement stands.
5. **B6 — test integrity.** 1266 passed / 1 skipped (1243 baseline + 23 new test
   items); 27 changed test functions are the enumerated forced pins — each keeps
   its v1 invariant in the batched shape (no deletion, skip, or weakening); 11 new
   test functions cover the BATCH behavior; the `_RunSpy` JSONL protocol helper is
   a test double only.
6. **B7 — version/fences.** `0.9.0-exec1b2`; forced version pins only the literal;
   docs/README/categories/configs/live_*/cycle log/.github/pyproject/requirements
   byte-identical; CA repo clean; CR=0; `--help` exit 0; pyflakes 0.
7. **B8 — falsification.** The four mutants (shared builtins; no frame-attr gate
   check; no zero-budget guard; expected outputs in inputs.json) are valid
   programs and killed by the intended tests; pristine control green.
8. **Design coherence + residual risks.** Rule on: co-residence (candidate shares
   the child with the driver — can a candidate print forged protocol JSON to its
   own stdout? its stdout is a StringIO; the protocol rides the driver's real
   stdout); `sys.exit`/raise semantics; the timeout losing later pairs (verdict
   unchanged); Unicode stdout semantics vs v1; `BaseException` catch; the missing
   coder report; `--revise`/seam/passthrough untouched.

---

## 4. Verdict rules

**APPROVE** only if the batched driver is correct and isolated as designed,
verdict parity holds, expected outputs never enter the child, the timeout/budget
semantics hold with no orphan, the gate hardening is load-bearing and
non-over-rejecting, no prior test is weakened, the fences are clean, and no
material defect survives. **REJECT** for: a verdict change, expected outputs in
the child, a forged-protocol path, a surviving orphan, a weakened/deleted test, a
fenced change, or a wrong version. Numbered REQUIRED-CHANGES for a REJECT;
taste/carries → SUGGESTIONS.

---

## 5. Return contract

Return the full report body in chat (the architect persists it). End with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-BATCH — one-child batched in-process io_exec driver
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: aa3fc19
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.9.0-exec1b2 | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  B1 B2 B3 B4 B5 B6 B7 B8  MET | UNMET — <one-line evidence each>
INVARIANTS:
  one-child-plus-input-secrecy HOLDS | FAILS — <evidence>
  verdict-parity                 HOLDS | FAILS — <evidence>
  timeout-partial-no-orphan      HOLDS | FAILS — <evidence>
  gate-hardening-non-vacuous     HOLDS | FAILS — <evidence>
MUTATIONS:
  (a) shared builtins — KILLED | SURVIVED
  (b) no frame-attr gate check — KILLED | SURVIVED
  (c) no zero-budget guard — KILLED | SURVIVED
  (d) expected outputs in inputs.json — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```
