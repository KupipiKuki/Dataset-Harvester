# External-Model Handoff Workflow

Canonical operating protocol for remediation and verification work now that the
in-harness subagent rig is archived (`archive/2026-11-28_remediation-cycle-rig/`).

The cycle **rules** are unchanged. Only the **transport** changed: instead of
spawning `coder` / `qaqc` / `auditor` subagents, the orchestrator writes a
self-contained handoff document, a human (or an external model with repo access)
executes it, and the result comes back as a report plus a verdict.

---

## 1. Why handoffs

In-harness subagents were convenient but limited by:

- model availability and tiering inside the harness;
- the need for three genuinely independent model families;
- context isolation (each iteration re-reads the repo anyway);
- tool/permission constraints;
- cost and latency of orchestration.

A handoff document is portable: it can be pasted into any capable model, run by a
human, or attached to a repo bundle. It is also auditable — the issued handoff is
the record of what was asked.

---

## 2. Roles

| Role | Who | Job | Independence |
|---|---|---|---|
| **Orchestrator** | in-harness agent or human | prepare handoffs, verify returns, bookkeeping, never edit source/tests | — |
| **Coder** | external model (or human) | implement exactly one task + regression tests | must not grade its own work |
| **QAQC** | external model | independent mechanical + firsthand verification, PASS/FAIL | **different family from coder** |
| **Auditor** | external model | read-only judgment gate, APPROVE/REJECT | third family preferred |

If only two models are available: coder and QAQC must differ; the auditor gate can
be performed by the orchestrator using the auditor template, and that substitution
must be recorded in the cycle log.

---

## 3. Handoff anatomy

Every handoff is self-contained and contains these seven sections, in this order:

1. **Header** — task ID, iteration, date, repo path, HEAD commit, working-tree state.
2. **Objective** — task row **verbatim** from `AUDIT_REPORT.md` §6 + acceptance
   criteria **verbatim**.
3. **Binding context** — the `REMEDIATION_PLAN.md` brief for the task, the relevant
   `qa_qc/cycle_log.md` carries, and the linked §3 findings.
4. **Current state** — expected changed files, known open items, prior-iteration
   feedback if any.
5. **Mandatory battery** — exact commands with expected results.
6. **Firsthand requirements** — what must be independently reproduced rather than
   trusted from the previous report.
7. **Output contract** — report format, evidence path, final verdict line.

Templates: `handoffs/templates/{coder,qaqc,auditor}_handoff.md`.

Naming for issued handoffs:

```
handoffs/R-<n>_<role>_handoff.md            # iteration 1
handoffs/R-<n>_<role>_iter<N>_handoff.md    # iteration >= 2
```

Issued handoffs are **immutable**. To change the ask, issue the next iteration file;
do not edit history.

---

## 4. Two execution modes

### Mode A — executor has repo access + shell

The model works directly in the repo, runs the battery, writes its report to the
path named in the handoff, and returns the report text plus the verdict line.

The orchestrator then **re-runs the critical battery itself** before bookkeeping.
Never accept "tests pass" without a local re-run.

### Mode B — executor is chat-only (no repo access)

The handoff must be accompanied by the relevant material: the changed files, the
task row, and (if needed) a bundle/archive. The model returns:

- a unified diff or full replacement files;
- the exact commands the orchestrator must run;
- an explicit list of claims it could **not** verify.

The orchestrator applies the patch, runs the battery, and records the evidence. In
the returned report, mark unverified claims as `ASSERTED (not executed)`; only the
orchestrator's runs count as evidence.

A chat-only coder must never be asked to "make the tests pass" without the test
files and the current source; otherwise it will guess.

---

## 5. Workflow state machine

```
                 ┌──────────────────────────────────────────────┐
                 │  Orchestrator: read task row + plan brief    │
                 │  + cycle log; confirm HEAD/tree state        │
                 └──────────────────────┬───────────────────────┘
                                        │ issue coder handoff
                                        ▼
                              ┌───────────────────┐
                              │  Coder executes   │
                              └─────────┬─────────┘
                                        │ returns report + files
                                        ▼
                 ┌──────────────────────────────────────────────┐
                 │  Orchestrator: check scope, re-run battery,  │
                 │  issue QAQC handoff with coder report        │
                 └──────────────────────┬───────────────────────┘
                                        ▼
                              ┌───────────────────┐
                     ┌────────┤  QAQC verifies    ├────────┐
                     │        └─────────┬─────────┘        │
                 FAIL│                  │PASS              │
                     ▼                  ▼                   │
        iteration++ (cap 3)      Auditor handoff           │
        → coder handoff                 │                   │
                     │                  ▼                   │
                     │        ┌───────────────────┐         │
                     │        │ Auditor judges    │         │
                     │        └─────────┬─────────┘         │
                     │        REJECT    │    APPROVE        │
                     └──────────────────┘         │          │
                                                  ▼          │
                                   Bookkeeping: commit,      │
                                   cycle log, §6 DONE row    │
                                                             │
                     cap exhausted ──► BLOCKED + escalate ◄───┘
```

Rules:

- **One task in flight.** No parallel coder work.
- **Cap = 3 iterations.** A QAQC FAIL or auditor REJECT consumes one.
- **On exhaustion:** write a `BLOCKED` entry in `qa_qc/cycle_log.md` with the full
  evidence trail and escalate to the owner (re-scope / raise cap / manual takeover).
- **Iteration ≥ 2** handoffs must include the prior FAIL/REJECT items **verbatim**
  and the evidence paths.

---

## 6. Orchestrator duties on return

Before any bookkeeping:

1. **Scope check** — `git status --porcelain` and `git diff --stat` against the
   stated base commit. Files outside the handoff's expected set are a finding.
2. **Re-run the battery** — pytest, pyflakes (CI scope), probes (`--expect-fixed`
   and per-line default), EOL audit.
3. **Falsification spot-check** — if new tests were added, verify a sample fails at
   the pre-fix commit in a `git worktree` (never `git stash`).
4. **Claim audit** — every assertion in the returned report must match the code or
   the observed output. Reports have misstated code before (R-9); docs have been
   rejected for false sentences (R-5, R-10).
5. **Then** commit, append the cycle-log entry, and mark the §6 row `✅ DONE`.

If the executor's evidence disagrees with the local re-run, the local run wins and
the QAQC verdict is treated as FAIL pending reconciliation.

---

## 7. Evidence conventions

- QAQC reports: `qa_qc/reports/R-<n>_iter<N>_qa.md` (created by QAQC).
- Auditor reports: `qa_qc/reports/R-<n>_iter<N>_audit.md` (created by auditor, or
  recorded by the orchestrator if the auditor is chat-only).
- Any one-off scripts the verifier writes go in `qa_qc/reports/` and must be
  UTF-8 / LF.
- The ledger is `qa_qc/cycle_log.md`. Every completed task gets an entry with
  iterations, files, probes retired, evidence paths, rulings, and carried items.
- Do **not** rewrite historical evidence. If a report is wrong, add a correction
  note in the cycle log.

---

## 8. Safety rails (binding)

- Orchestrator never edits source, tests, or probes. All code changes come from a
  coder execution.
- Never weaken or delete tests or probe assertions to get green.
- `qa_qc/probe_findings.py` assertions are frozen. Its default exit code is **not**
  a CI gate; use `--expect-fixed`.
- Dependency additions require auditor approval.
- Output-layout changes must check for live `harvested_datasets/` data first.
- Falsification uses `git worktree`; never `git stash` on a dirty tree.
- EOL discipline: every modified text file must have CR = 0, and
  `git hash-object` must equal the LF-normalized blob.
- Do not commit task work together with workflow/config changes.
- No 12th status. `TRUNCATED` is a `schema_json` signal.
- `ensure_ascii=False` may not be separated from the newline-exact readers.

---

## 9. Issuing a handoff — checklist

- [ ] Task is the next one in the plan order and no other task is in flight.
- [ ] HEAD and working-tree state recorded (commit hash + `git status`).
- [ ] Task row and acceptance criteria copied **verbatim**.
- [ ] Plan brief and all carried audit items pasted or referenced by section.
- [ ] Expected file set stated (so scope drift is detectable).
- [ ] Battery commands + expected results stated.
- [ ] Firsthand requirements listed (what not to trust).
- [ ] Output path and verdict line specified.
- [ ] Execution mode stated (repo access vs chat-only).
- [ ] Iteration ≥ 2: prior failures verbatim.

---

## 10. Current queue

| Task | State | Next handoff |
|---|---|---|
| **R-16** | implemented in the working tree, **ungated** | `handoffs/R-16_qaqc_handoff.md` |
| R-16 auditor | blocked on QAQC PASS | `handoffs/R-16_auditor_handoff.md` (issue only after PASS) |
| A-1 | not started | orchestrator-owned after R-16 commit |

The overall project state is in `PROJECT_STATE_HANDOFF.md`.
