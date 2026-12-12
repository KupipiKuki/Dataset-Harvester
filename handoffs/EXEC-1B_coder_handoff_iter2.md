# Coder Handoff — `EXEC-1B` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `e920b9d`
> **Working tree at issue:** DIRTY — iteration-1 delivery + evidence
> **Budget:** iteration 2 of 3. No implementation rework is needed — the
> iteration-1 delivery met B1–B12 except the one adjudicated collision.

---

## 1. Your role

You are the **CODER**, iteration 2. Iteration 1 returned NEEDS-DECISION on one
fenced-file collision; the architect has adjudicated it (RC1 below) and added
one required hardening (RC4). Apply exactly the adjudicated changes. Do not
redo accepted work.

---

## 2. Architect adjudications (binding)

> **RC1 — APPROVE the prepared amendment (report §7).** In
> `tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface`:
> keep assertion (a) (no exec/eval/compile Name-calls) and assertion (b)
> (only re.compile attr-calls) EXACTLY as-is; replace the module-wide
> subprocess-import ban with: `import subprocess` allowed exactly once at
> module top level, AND every `subprocess.run` Attribute-call site pinned to
> exactly one, whose enclosing function is `_io_exec_run_record` (AST walk
> with enclosing-function tracking). Update the test docstring to name the
> EXEC-1B sanctioned surface. **Issuer defect recorded:** the iteration-1 §4
> fence list named this file byte-identical while B3 mandates subprocess.run —
> the fence should have anticipated the stage-A→B evolution. Standing drafting
> rule henceforth: fence lists say "fenced except forced pins and adjudicated
> amendments".
>
> **RC2 — ACCEPT** the iteration-1 exec1a version-pin edits (3 lines: 2
> literals + 1 travelling docstring word, zero assertion changes): the §4
> carve-out sentence "any test pinning HARVESTER_VERSION" is unconditional and
> governs over the flat fence list (the TOMB-1/EXEC-1A adjudication pattern).
>
> **RC3 — ACCEPT** `import time` (module:292): stdlib monotonic clock for the
> B3 budget; not an execution surface.
>
> **RC4 — REQUIRED hardening (new, from your own flag 2):** close the two
> cheapest known gate escapes, without claiming boundary status:
> (a) the pre-gate REJECTS any `ast.Attribute` access whose attr is `modules`
>     (covers `sys.modules[...]` — the subscript escape to `nt`/loaded modules;
>     conservative: any object's `.modules`);
> (b) the pre-gate REJECTS Attribute-form Calls whose attr is in the forbidden
>     call set (`exec, eval, compile, __import__, open, getattr, setattr,
>     delattr, vars, globals, locals, breakpoint`) — covers `obj.eval(...)`
>     where obj is user data. Document the false-positive class (a legitimate
>     user method named e.g. `open` is rejected — acceptable for the v1
>     opt-in heuristic) and that the remaining evasion classes (object-graph
>     walks, runtime string assembly, hostile stdin, allowlist power) remain
>     owner-accepted residual risk for stage C.
> New tests in `tests/test_exec1b_io_exec.py`: the `sys.modules['nt']` payload
> and an `obj.eval(...)` payload each → pre-gate rejection, ZERO spawns, no
> file; a legitimate allowlisted program still passes (no over-rejection of
> the happy path).

---

## 3. Expected file set (iteration 2)

- Modified: `gemma_dataset_harvester.py` (RC4 gate hardening + its docstring
  ONLY), `tests/test_exec1a_payload_census.py` (RC1 amendment ONLY — the
  version pins as they now stand stay), `tests/test_exec1b_io_exec.py` (RC4
  tests ONLY).
- New: `qa_qc/reports/EXEC-1B_iter2_coder.md`.
- **Fenced byte-identical:** everything else — all other test files (including
  the iteration-1 forced pins as they now stand), probes, categories.yaml,
  configs, README, cycle log, .github, pyproject, requirements, the CA repo.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python gemma_dataset_harvester.py --help
git status --porcelain
```

Expected: FULL suite green — the iteration-1 collision resolved (1083 prior
passes + the fixed pin + the new RC4 tests; report exact counts); pyflakes 0;
sentinel 0/13 exit 0; help exit 0; CR = 0; no orphan processes/temp dirs.

Plus TWO mutation proofs on COPIES under `qa_qc/reports/`:
- (M-pin) add a second `subprocess.run` call site outside `_io_exec_run_record`
  → the amended exec1a pin FAILS; honest tree green.
- (M-gate) remove the RC4(a) modules rejection → the new sys.modules test
  FAILS; honest tree green.

---

## 5. Return contract

Write `qa_qc/reports/EXEC-1B_iter2_coder.md`; end it and your chat reply with
the identical block (ROLE: CODER; ITERATION: 2; BASE_COMMIT: e920b9d):

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 2)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: e920b9d
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - RC1 (pin amendment)   CLOSED | OPEN — <the amended arms + M-pin proof>
  - RC2 (version pins)    CLOSED — accepted as-is
  - RC3 (import time)     CLOSED — accepted as-is
  - RC4 (gate hardening)  CLOSED | OPEN — <rejection tests + M-gate proof>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <remaining evasion classes; anything new>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.
