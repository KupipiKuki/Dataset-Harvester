# Auditor Handoff — `{{TASK_ID}}` (iteration {{ITER}})

> **Execution mode:** {{MODE_A_REPO_ACCESS | MODE_B_CHAT_ONLY}}
> **Issued:** {{DATE}} by {{ORCHESTRATOR}}
> **Repo:** `{{REPO_PATH}}`
> **Base commit (HEAD):** `{{HEAD_SHA}}`
> **Precondition:** QAQC verdict is **PASS**. Do not issue this handoff on FAIL.

---

## 1. Your role

You are the **ARCHITECT/AUDITOR** — the final judgment gate. You are read-only:
you judge, you do not fix.

QAQC has already verified tests and acceptance criteria mechanically. Your job is
the layer above: root cause, invariants, architectural coherence, new risk, test
adequacy, craft.

- No source/test edits.
- You may write `qa_qc/reports/{{TASK_ID}}_iter{{ITER}}_audit.md`.
- Use `git diff`, re-run tests/probes, and read the code yourself.

---

## 2. Inputs

**Task row and acceptance criteria (verbatim):**

> {{TASK_ROW_VERBATIM}}
>
> {{ACCEPTANCE_CRITERIA_VERBATIM}}

**Linked findings:** {{FINDING_IDS + TEXT}}

**Coder report:** {{CODER_REPORT}}

**QAQC report:** `qa_qc/reports/{{TASK_ID}}_iter{{ITER}}_qa.md`

**Changed files:** {{CHANGED_FILES_OR_DIFF_COMMAND}}

**Prior cycle context:** `qa_qc/cycle_log.md` (entries for this task and its
neighbours).

---

## 3. Review dimensions (weigh in this order)

1. **Root cause vs symptom** — does the fix eliminate the defect *class*, or only
   the probed input? Would an adjacent malicious/unlucky input still break it?
2. **Data-integrity invariants** — leak-free splits, freshness, provenance,
   idempotent re-harvest, atomic staging/compaction. Strengthened or weakened?
3. **Architectural coherence** — consistent with the plan and prior remediated
   tasks? Does it corner a later task? Does it pre-judge a deferred decision?
4. **New risk surface** — swallowed exceptions, silent drops, unbounded growth,
   prompt injection, license policy, performance, Windows hazards.
5. **Test adequacy** — do the tests pin the invariant, including negative cases?
6. **Craft** — naming, dead code, comments/docstrings matching behavior.

---

## 4. Verdict rules

**REJECT** only for material problems:

- root-cause gap;
- invariant weakening;
- incoherence that will cost later tasks;
- missing negative tests for the fixed defect class;
- a false canonical doc/comment sentence;
- a report claim contradicted by the code.

Every rejection must list **REQUIRED-CHANGES** that are concrete and
acceptance-testable.

Do **not** reject for taste. Record non-blocking observations under SUGGESTIONS.

---

## 5. Return contract

Write `qa_qc/reports/{{TASK_ID}}_iter{{ITER}}_audit.md` using the skeleton in
`handoffs/README.md` §7.6, append this block to it, and paste the same block in
your chat reply:

```
=== HANDOFF RETURN ===
TASK: {{TASK_ID}} — <title>
ROLE: AUDITOR
ITERATION: {{ITER}}
MODE: A (repo access) | B (chat-only)
BASE_COMMIT: {{HEAD_SHA}}
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/{{TASK_ID}}_iter{{ITER}}_audit.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
  coverage:         <n>% (<stmts> stmts / <missed> missed) | N/A
CRITERIA:
  C1 "<criterion>"  MET | UNMET — <one-line evidence>
  ...
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: A-1 | R-<n> | future>
BAND_CLOSURE:       # only when the handoff asks for it
  - P<n> status: <closed | not closed>
  - mandate discharged: <yes | no>
  - residual-risk classes: <list>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Rules: report observed values; `REJECT` requires at least one
`REQUIRED-CHANGES` entry; taste-only items go under `SUGGESTIONS` with an owner.

In **Mode B (chat-only)**, `REPORT_PATH` is `NONE` and anything you could not
inspect is marked `UNVERIFIED`; the orchestrator completes the check.
