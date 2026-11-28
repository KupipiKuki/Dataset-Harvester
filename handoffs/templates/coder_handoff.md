# Coder Handoff — `{{TASK_ID}}` (iteration {{ITER}})

> **Execution mode:** {{MODE_A_REPO_ACCESS | MODE_B_CHAT_ONLY}}
> **Issued:** {{DATE}} by {{ORCHESTRATOR}}
> **Repo:** `{{REPO_PATH}}`
> **Base commit (HEAD):** `{{HEAD_SHA}}`
> **Working tree at issue:** {{CLEAN | DIRTY: list expected files}}

---

## 1. Your role

You are the **CODER**. Implement exactly **one** remediation task and its regression
tests. You do not verify your own work — an independent QAQC pass follows.

Rules:

- Read the task row, the linked findings, and the binding brief **before** editing.
- Scope discipline: change only what the task requires. No drive-by refactors.
- Do not weaken, delete, or skip existing tests or probe assertions.
- New dependencies require prior auditor approval; if unavoidable, stop and ask.
- Follow the module's existing style (stdlib-first, type hints, no framework
  migration unless the task is explicitly about it).
- Do not commit. Leave the tree dirty for verification.
- Do not edit `qa_qc/reports/` or `qa_qc/cycle_log.md` (orchestrator/QAQC owned).

---

## 2. Objective

**Task row (verbatim from `AUDIT_REPORT.md` §6):**

> {{TASK_ROW_VERBATIM}}

**Acceptance criteria (verbatim):**

> {{ACCEPTANCE_CRITERIA_VERBATIM}}

**Linked findings:** {{FINDING_IDS + SHORT_TEXT}}

---

## 3. Binding context

**Plan brief (`REMEDIATION_PLAN.md` §3, `{{TASK_ID}}`):**

{{PLAN_BRIEF_VERBATIM_OR_SUMMARY}}

**Carried audit items relevant to this task:**

{{CARRIED_ITEMS_FROM_CYCLE_LOG}}

**Prior-iteration feedback (omit on iteration 1):**

{{PRIOR_FAIL_OR_REJECT_VERBATIM + EVIDENCE_PATHS}}

---

## 4. Current state

- Expected files to change: {{EXPECTED_FILES}}
- Files that must remain byte-identical: {{FENCED_FILES}}
- Known open items: {{OPEN_ITEMS}}
- Probe mapping: {{PROBES}} — expected post-fix state: {{EXPECTED_PROBE_STATE}}

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
```

Expected: {{EXPECTED_RESULTS}}

Also verify:

- EOL: every modified text file has CR = 0.
- Scope: `git status --porcelain` matches {{EXPECTED_FILES}}.

---

## 6. Return contract

Leave the tree dirty (no commit). Append this block to the bottom of your chat
reply; if you wrote a working note, put it under `qa_qc/reports/` and repeat the
block there.

```
=== HANDOFF RETURN ===
TASK: {{TASK_ID}} — <title>
ROLE: CODER
ITERATION: {{ITER}}
MODE: A (repo access) | B (chat-only)
BASE_COMMIT: {{HEAD_SHA}}
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: <path written> | NONE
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
PRIOR_ITEMS:        # iteration >= 2 only, one line per prior FAIL/REJECT item
  - <F1|RC1|...>    CLOSED | OPEN | PARTIAL — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<test ids or line ranges>
APPROACH:
  <3-6 sentences: root cause -> fix mapping>
PROBES:
  - <probe id> EXPECTED <INFO|BUG-CONFIRMED> OBSERVED <...> — <line quoted>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <what to scrutinise, deferred decisions, migration concerns>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Rules: report observed values, not expected ones; `NOT RUN` needs a one-line
reason; `BLOCKED` and `NEEDS-DECISION` must say what decision is required.

If you are in **Mode B (chat-only)**, additionally return a unified diff or full
replacement files plus the exact commands the orchestrator must run, and mark
every unexecuted claim `ASSERTED (not executed)`.

---

## 7. Definition of done

- Every acceptance criterion is met and has named evidence.
- New regression tests pin the **invariant**, not just the probe input.
- The battery is green (or, in Mode B, the commands are provided and the patch is
  complete).
- No out-of-scope file is touched.
