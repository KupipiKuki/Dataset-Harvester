# Coder Handoff — `EXEC-1B` (iteration 3 — FINAL under the cap)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `8fb5f9e`
> **Working tree at issue:** DIRTY — iterations 1–2 delivery + evidence
> **Budget:** iteration 3 of 3. A further QAQC FAIL or auditor REJECT exhausts
> the cap → BLOCKED + owner escalation. The fix is small and precisely
> specified; no implementation rework beyond RC5.

---

## 1. Your role

You are the **CODER**, iteration 3. QAQC's full gate returned **FAIL** with one
blocking finding (FAILURES-1), verified firsthand by the architect. Fix exactly
that. Everything else — B1–B12 mechanics, RC1–RC4, pins, stats semantics,
invariance — was verified clean and is FENCED.

---

## 2. Prior-iteration FAIL item (verbatim from `qa_qc/reports/EXEC-1B_iter2_qa.md`)

> **FAILURES-1:** The pre-gate's forbidden-call rule is call-site based, so a
> bare-Name ALIAS of a forbidden builtin (`h = __import__`, `e = eval`,
> `x = exec`, `f = open`, ...) passes the gate and reaches the full capability
> inside the child (os/subprocess import, arbitrary eval/exec, a real file
> write by the child, PID-attributed) — an escape class NOT in the module's
> enumerated residual-risk list (module :3349-3353). **Required change:** in
> `_io_exec_gate_reason` (module :3317-3392) reject a bare `ast.Name` whose id
> is in `_IO_EXEC_FORBIDDEN_CALLS`, and reject an `ast.Attribute` reference
> (call or not) whose attr is in `_IO_EXEC_FORBIDDEN_CALLS`; add regression
> tests pinning "pre-gate: " + zero spawns + zero mkdtemp + the victim file NOT
> created for the aliased `__import__`/`eval`/`open` payloads; keep the RC4
> no-over-rejection control green; re-state the residual-class enumeration so
> the documented list stays truthful.

**Architect verification (firsthand):** `_io_exec_gate_reason` returns None
(passes) for `h = __import__\nh('os')`, `e = eval\ne('2**10')`,
`f = open\nf('x.txt','w')`; the legitimate `print(input().upper())` also
passes. QAQC proved the child-side capabilities incl. a real file write.

**Architect adjudications (binding):**
- The FAIL is UPHELD. QAQC's classification is concurred: the gate docstring's
  enumeration is authoritative; a bare-Name alias is not "runtime string
  assembly". The top security block's loose phrase does not cover it.
- The fix is REQUIRED regardless of classification: a trivial alias reaching
  a file write is not an acceptable v1 residual when a two-arm gate change
  closes it.

---

## 3. Required change (RC5 — exact scope)

1. **Gate arm (a):** in `_io_exec_gate_reason`, reject ANY `ast.Name` node
   whose `id` is in `_IO_EXEC_FORBIDDEN_CALLS` (Load or Store context —
   conservative: a user variable named `open` is rejected too; document the
   expanded false-positive class). Bounded reason, e.g.
   `"pre-gate: reference to forbidden callable '<id>' (alias-safe)"`.
2. **Gate arm (b):** reject ANY `ast.Attribute` reference (called or not)
   whose `attr` is in `_IO_EXEC_FORBIDDEN_CALLS` — extends RC4(b) from
   Attribute-Calls to all attribute references (covers `h.eval` aliasing).
3. **Regression tests** in `tests/test_exec1b_io_exec.py`: the aliased
   `__import__`/`eval`/`exec`/`open` payloads (bare-Name and attribute-form
   aliases) → `"pre-gate: "` reason + ZERO spawns + ZERO mkdtemp + the victim
   file NOT created; the RC4 no-over-rejection control (legitimate allowlisted
   program) stays green; the happy path unaffected.
4. **Truthful documentation:** re-state the residual-class enumeration in the
   gate docstring (~:3349-3353) and the "interpreter-level code-creation
   surface" comment (~:3178-3180) so they match the post-fix behavior; document
   the expanded false-positive class (variables/methods named like forbidden
   builtins are rejected — a quarantine reason, never a compromise). The
   remaining owner-accepted classes (object-graph walks without literal
   dunders, hostile pair stdin, allowlist power, unreaped grandchildren) stay
   enumerated honestly.
5. **Nothing else.** No harness/budget/stats/seam changes; no other test edits.

**Fenced byte-identical:** every file except `gemma_dataset_harvester.py`
(the gate function + the two comment/docstring regions ONLY) and
`tests/test_exec1b_io_exec.py` (additions ONLY — no existing test altered).
All iteration-2 states of all other files stand, including the amended exec1a
pin, the forced pins, probes, configs, README, cycle log, CA repo.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python gemma_dataset_harvester.py --help
git status --porcelain
```

Expected: **1087 prior green + the new RC5 tests** (exact count reported);
pyflakes 0; sentinel 0/13 exit 0; help exit 0; CR = 0; NO orphan
processes/temp dirs; the architect's alias probe payloads now all rejected
while `print(input().upper())` still passes.

Plus ONE mutation proof on a COPY under `qa_qc/reports/`: remove gate arm (a)
→ the aliased-`__import__` test FAILS; honest tree green. Quote verbatim.

---

## 5. Return contract

Write `qa_qc/reports/EXEC-1B_iter3_coder.md`; end it and your chat reply with
the identical block (ROLE: CODER; ITERATION: 3; BASE_COMMIT: 8fb5f9e):

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 3: RC5 alias fix)
ROLE: CODER
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 8fb5f9e
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter3_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - FAILURES-1 (RC5)   CLOSED | OPEN | PARTIAL — <arms + tests + M-proof + probe outputs>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <remaining evasion classes; false-positive class>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.
