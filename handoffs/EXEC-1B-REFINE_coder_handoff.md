# Coder Handoff — `EXEC-1B-REFINE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `85b85e3`
> **Working tree at issue:** CLEAN
> **Baseline at issue:** 1103 passed / 1 skipped (EXEC-1B gate)
> **Authority:** pilot evidence note `qa_qc/reports/EXEC-1B_PILOT_2026-12-12.md`
> findings F2/F5; owner direction 2026-12-12 (cycle log PILOT CLARIFICATION +
> EXEC-1B-REFINE entry). **F4 (pair-batching) is OUT of scope** — queued
> separately as EXEC-1B-BATCH; do not touch the harness call shape/timeout
> semantics that the 61 executor tests pin.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** small refinement task: the
pilot's two cheap findings. You do not verify your own work — an independent
QAQC pass follows.

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip
existing tests except the §4 forced pins; no new dependencies (`warnings` is
stdlib); no commits; UTF-8/LF (CR = 0); never write to the checkout's
`harvested_datasets/` or `harvester_state.db`; crafted fixtures only; no
orphan processes/temp dirs.

---

## 2. Objective

**Acceptance criteria (verbatim — every one needs named evidence):**

> **R1 (F5 — allowlist expansion).** `_IO_EXEC_IMPORT_ALLOWLIST` gains exactly
> `time`, `operator`, `array` (the pilot's measured gaps: 5 legitimate programs
> quarantined for them). `tkinter` deliberately stays OUT (GUI capability
> unneeded — document the decision in the allowlist comment). The gate's
> conservative posture is otherwise unchanged. New tests: a program importing
> each of the three passes the gate; deterministic happy-path executions for
> `operator` (e.g. `import operator; print(operator.add(2,3))` with pair
> input "" / output "5") and `array` (e.g. `import array; print(sum(array.array('i',[1,2])))`
> → "3") run through the real harness and pass; `time` gate-pass only (no
> sleep in the suite). The existing rejection fixtures and the no-over-rejection
> controls stay green.
>
> **R2 (F2 — SyntaxWarning suppression).** The STATIC analysis calls —
> `ast.literal_eval` and `ast.parse` in `classify_test_payload`, and
> `ast.parse` in `_io_exec_gate_reason` — run inside
> `warnings.catch_warnings()` with `simplefilter("ignore", SyntaxWarning)` so
> invalid-escape payloads (`"\*"`, `"\s"`) no longer leak
> `<unknown>:N SyntaxWarning` to the console. SUPPRESSION ONLY: verdicts,
> classifications, and gate reasons are byte-identical before/after for every
> input (the warning never changed outcomes). No global warning filter; the
> context manager is local to each call site (or one shared helper). New tests:
> invalid-escape payloads through both the classifier and the gate record ZERO
> SyntaxWarnings in a `warnings.catch_warnings(record=True)` context, and the
> verdicts match the pre-suppression behavior.
>
> **R3 (no behavior change beyond R1/R2).** Harness call shape, budget/timeout
> semantics, stats, census, seam wiring, verdict logic, invariance (surface-sha,
> taxonomy 11, SCHEMA_VERSION 11) all unchanged. The 1103 prior tests stay
> green except the §4 forced pins.
>
> **R4.** `HARVESTER_VERSION` → `"0.9.0-exec1b1"`. Forced pins per §4 — minimal
> literal/prose substitutions, every one listed.
>
> **R5.** Battery: full suite green (1103 prior + new; exact counts); pyflakes 0
> on module+tests+probe; sentinel 0/13 exit 0; default probes 0/13 exit 1 (not
> a gate); `--help` exit 0; tree_audit scope/byte-identity/EOL PASS; CR = 0;
> no orphans/temp dirs.
>
> **R6.** Falsification: the new tests fail at the base `85b85e3` for the right
> reasons (allowlist rejections / warning leakage), worktree-only, never
> git stash, removed after.
>
> **R7.** Documentation: the allowlist comment names the three additions + the
> tkinter decision + the pilot provenance (2026-12-12); the suppression sites
> carry a brief comment (static analysis noise, not behavior). The gate
> docstring's residual-risk statement stays truthful and unchanged in substance.

---

## 3. Binding context

- Pilot measurements (evidence note M5): pre-gate reasons included 3×
  `import time`, 1× operator, 1× array, 1× tkinter; watch-list FP cost was low
  (1 re.compile, 0 open-as-local). The expansion closes the measured gaps
  without relaxing the conservative arms (RC4/RC5 stay verbatim).
- The SyntaxWarnings observed in the pilot console (`<unknown>:4/5`) come from
  the STATIC parse calls (ast's default filename), not the executor child
  (whose stderr is captured). `ast.literal_eval` also compiles internally and
  can emit them — cover both primitives.
- `warnings` is not currently imported by the module (verify); adding the
  import is stdlib-safe and does not touch the exec1a zero-execution pin
  (which forbids subprocess/exec/eval/compile surfaces, not warnings).
- The exec1b test file pins the allowlist behavior and the gate reasons; grep
  for any exact allowlist-set pin (`git grep -n "ALLOWLIST\|allowlist" tests/`)
  — an exact-set pin the expansion forces is a §4 forced pin; enumerate it.
- Version pins: grep `0.9.0-exec1b` across tests/ (the usual files: r6, r16,
  duplicate_report, defer_source, exclusion_durability, request_tombstone,
  exec1a census, exec1b). Present-tense prose travels with its pin (the
  standing rule); history prose stays.

---

## 4. Expected file set / forced-pin carve-out

- Modified: `gemma_dataset_harvester.py` (allowlist + comment; the static-parse
  suppression sites; version bump + its comment), `tests/test_exec1b_io_exec.py`
  (additions + any forced allowlist-set pin).
- Forced-pin files (version literals + travelling prose ONLY): the grep set
  from §3 — enumerate every one (file:line, old → new).
- New: `qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md`.
- Fenced byte-identical: everything else — probes, categories.yaml, configs,
  README, cycle log, .github, pyproject, requirements, live/ configs, the CA
  repo, all other tests beyond the forced pins.

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
python qa_qc/tree_audit.py --expect "<declared modified>" --allow-untracked "<report>"
git status --porcelain
git diff --stat 85b85e3
```

Plus: falsification worktree at `85b85e3`; CR byte scan; orphan/temp-dir check;
a console-noise proof (run the classifier/gate over an invalid-escape payload
in a fresh interpreter with `-W error::SyntaxWarning`-style strictness or a
recorded-warnings probe — zero leakage).

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md`; end
it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (allowlist expansion + warning suppression)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 85b85e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  R1 .. R7          MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
FORCED_PINS:
  - <file:line> — <old> -> <new>   (every one)
TESTS_ADDED: <n>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason.

---

## 7. Definition of done

- R1–R7 met with named evidence; the three imports pass and execute; zero
  warning leakage; verdicts byte-identical; harness untouched.
- Battery green apart from the new tests and forced pins; falsification proven;
  CR = 0; no orphans.
