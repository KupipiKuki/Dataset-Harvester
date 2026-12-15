---
name: Remediation Cycle
description: Execute remediation tasks from AUDIT_REPORT.md through a coder→qaqc→auditor subagent cycle with iteration caps, evidence logs, and backlog status updates. Use when asked to run remediation, fix an R-task, work through audit findings, or start the dev cycle.
---

# Remediation Cycle — coder → qaqc → auditor

Drives `AUDIT_REPORT.md` section-6 tasks (R-1…R-16) to completion through three
role subagents, with hard iteration caps and an evidence trail. The orchestrating
agent (normally `remediation-lead`, but any primary agent may follow this skill)
never edits code itself.

## Roster

Current assignment lives in the agent frontmatter (`.opencode/agents/*.md`) — that
is the source of truth; edit one line there to swap a model. For non-remediation or
post-closure work, prefer the general `software-engineering` skill, which carries the
same rules plus handoff-issued tasks. Current roster (owner-updated 2026-12-15;
the `software-engineering` skill is the living record — the table below mirrors
it):

| Role | Agent ID | Model | Dispatch |
|---|---|---|---|
| Coder | **not a subagent** | `zai-glm-5-3` (GLM 5.3; default) or `zai-glm-5-3-flash` (GLM 5.3 Flash; single-shot only) | `qa_qc/vibe_coder.ps1` (bounded write, **Mistral CLI only**) |
| QAQC | `qaqc` | `openai/gpt-6-luna` | subagent (OpenCode credits) |
| Auditor | **not a subagent** | `mistral-large-4-0` | `qa_qc/vibe_audit.ps1` (read-only, Mistral CLI) |
| Architect / Orchestrator | `architect` (or the session agent) | inherits session model | orchestrator |

**GLM 5.3 / GLM 5.3 Flash are Mistral-CLI-only** (skill `mistral-cli`): never
`opencode-go/glm-5.3-flash` or any OpenCode provider. The `coder` subagent
fallback is `opencode-go/qwen3.8-flash` (non-GLM). Cross-family independence
coder != QAQC != auditor is the invariant worth preserving when swapping;
variant/tier is a cost-depth dial. For third-family scepticism spawn an ad hoc
checker outside the four and record it, per `software-engineering`.

All Mistral-hosted interactions are handled by the **`mistral-cli` skill** (Vibe
CLI headless) through the repo adapters (`qa_qc/vibe_coder.ps1` recipe 2,
`qa_qc/vibe_audit.ps1` recipe 1): load that skill and follow its headless
contract and evidence rules before dispatching.

## Preflight (once per cycle session)

1. Read `AUDIT_REPORT.md` section 6; resolve scope: explicit task IDs, a priority
   band (all not-DONE tasks of that priority, in R-order), or `next`.
   If the requested ID is not in section 6 (a post-closure live task), read
   `LIVE_WORK_PLAN.md` for its task row and the matching
   `handoffs/<ID>_coder_handoff.md` for the binding brief.
   Then read `REMEDIATION_PLAN.md` §2–§3: it defines the execution order,
   dependencies, and the binding per-task brief (carried auditor addenda, traps,
   fences). Every coder spawn must include the plan's brief for its task.
2. Read `qa_qc/cycle_log.md` for prior state (DONE / BLOCKED / in-flight tasks).
3. Baseline: run `python -m pytest tests -q` and `python qa_qc/probe_findings.py`;
   record results. If the baseline is already red, stop and surface it to the user.
4. If the directory is not a git repo: `git init`, add a `.gitignore`
   (`__pycache__/`, `*.db`, `harvested_datasets/`, `.pytest_cache/`), and commit the
   baseline. Local only — never push. Commit after every APPROVED task so auditors
   and later iterations can diff.

## Probe → task mapping (for QAQC interpretation)

P1a/P1b/P1c→R-1 · P4→R-1 · P6→R-3 · P7→R-2 · P8→R-4 · P5→R-5 · P3→R-7 ·
P2a/P2b→R-10. Probes not mapped to the current task are expected to remain
`BUG-CONFIRMED` until their own task runs. Note `probe_findings.py` exits 0 only
while ALL defects reproduce — after the first fix lands, a nonzero exit code is
the NORMAL state; judge per-probe lines only.

## Cycle protocol (per task, serial)

Iteration counter starts at 1; cap = 3. A QAQC FAIL or auditor REJECT each consume
an iteration. Subagents run in fresh context — every prompt must be
self-contained. Use these templates:

### Step 1 — spawn `coder`

> Implement remediation task {ID} from AUDIT_REPORT.md section 6 of the repo at
> {repo_path}. Task: "{full task row text}". It fixes findings: {full text of the
> linked section-3 findings}. Acceptance criteria: {verbatim criteria list}.
> Read AUDIT_REPORT.md and the findings yourself before editing.
> {if iteration > 1: "Your previous attempt was rejected. Mandatory fixes:
> {verbatim FAILED items / REQUIRED-CHANGES}. QAQC evidence:
> {qa_qc/reports/... path(s)}. Do not redo work already accepted."}
> Report per your system prompt's report format.

### Step 2 — spawn `qaqc` (after coder goes idle)

> Verify remediation task {ID} (iteration {N}) in repo {repo_path}. Acceptance
> criteria (verbatim): {list}. Coder's completion report: {paste coder's final
> message}. Probes mapped to this task: {probe IDs} — these must now print INFO;
> all other probes may still print BUG-CONFIRMED. Write your evidence report to
> qa_qc/reports/{ID}_iter{N}_qa.md and end with VERDICT: PASS or VERDICT: FAIL.

- FAIL → increment iteration; if ≤ cap, go to Step 1 with the failure list;
  else go to Escalation.
- PASS → Step 3.

### Step 3 — spawn `auditor`

> Audit remediation task {ID} (iteration {N}) in repo {repo_path}. Task row and
> acceptance criteria: {verbatim}. Linked findings: {section-3 IDs + text}.
> Coder report: {paste}. QAQC report(s): {paths}. Changed files: {list or
> "see git diff HEAD~1"}. Prior cycle context: qa_qc/cycle_log.md.
> End with VERDICT: APPROVE or VERDICT: REJECT per your system prompt.

- REJECT → increment iteration; if ≤ cap, go to Step 1 with REQUIRED-CHANGES;
  else Escalation.
- APPROVE → Step 4.

### Step 4 — bookkeeping

1. Commit (git): `git add -A && git commit -m "R-{n}: {task title} [audited]"`.
2. Append to `qa_qc/cycle_log.md`:

   ```
   ## R-{n} — {title} — DONE {YYYY-MM-DD}
   - iterations: {N} (qaqc fails: {a}, auditor rejects: {b})
   - files: {changed files}
   - probes retired: {probe IDs now INFO}
   - evidence: qa_qc/reports/{ID}_iter*_qa.md; auditor verdict summary: {1-2 lines}
   - auditor suggestions carried forward: {any [observation]/SUGGESTIONS items}
   ```
3. Update the task's row in `AUDIT_REPORT.md` section 6: prefix the Task cell
   with `✅ DONE {date} —`. Do not otherwise edit the report.
4. Report ~5 lines to the user (task, iterations, verdicts, probes retired),
   then continue with the next task in scope, or stop if scope is complete.

## Escalation (iteration cap exhausted or cycle-level breakage)

Mark the task `BLOCKED` in `qa_qc/cycle_log.md` with the full evidence trail
(all QAQC reports + auditor findings), stop work on that task, present the
blocker analysis to the user, and ask whether to: re-scope the task, raise the
iteration cap, switch the coder model tier via the Mistral CLI (`-Model
zai-glm-5-3` / `zai-glm-5-3-flash`), or take it over
manually. Continue with the next in-scope task only if the user's original scope
implies it and the blocker is task-local.

## Safety rails

- One coder at a time; never parallelize tasks in this repo (shared SQLite state,
  append-mode JSONL outputs, single AUDIT_REPORT.md).
- Orchestrator never edits source/tests/probes — route everything through `coder`.
- Never weaken or delete existing tests or probe assertions to get green; if the
  coder's report suggests it, treat as automatic QAQC FAIL context.
- R-2 (output versioning) changes the on-disk layout: before starting it, check
  whether `harvested_datasets/` exists with real data and ask the user about
  migration; the coder must include a migration note in that task's report.
- Dependency additions require auditor approval — flag them in the cycle log.
- If `AUDIT_REPORT.md` section 6 shows all tasks DONE: run the full battery once
  more, then draft a short closure summary (findings retired, residual
  suggestions) and offer to append it to the report as an addendum.
