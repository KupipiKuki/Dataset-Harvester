# Archived: in-harness remediation-cycle rig (2026-11-28)

This directory is a **verbatim archive** of the OpenCode subagent rig that drove the
remediation cycle from the baseline commit `0a9b8c6` through R-14 (`c652532`).

It was archived because the in-harness orchestration approach hit practical limits:
model availability/tiering, cross-family independence, context isolation between
iterations, tool restrictions, and cost. The workflow that replaces it is
**portable instruction handoffs** — see `handoffs/README.md` at the repo root.

Nothing here is active. `.opencode/` no longer contains any agents, commands, or
skills, so the harness will not discover or run them.

## Contents

```
agents/
  coder.md              implement one task + regression tests
  qaqc.md               independent verification, PASS/FAIL
  auditor.md            read-only judgment gate, APPROVE/REJECT
  remediation-lead.md   orchestrator persona
commands/
  remediate.md          /remediate command → remediation-lead
skills/
  remediation-cycle/
    SKILL.md            canonical cycle protocol (roster, templates, caps, bookkeeping)
```

## Why keep it

- **Provenance.** The cycle log, audit report, and plan reference this protocol. The
  original text is the record of the rules the project was remediated under.
- **Reuse.** The role prompts (missions, batteries, report/verdict formats) are the
  source material for `handoffs/templates/`. The wording is battle-tested: the
  QAQC and auditor formats in particular produced the rejections that caught real
  defects.
- **Restoration.** If in-harness orchestration becomes viable again, the rig can be
  restored exactly.

## Restore

From the repo root (PowerShell):

```powershell
New-Item -ItemType Directory -Force .opencode | Out-Null
Move-Item archive\2026-11-28_remediation-cycle-rig\agents   .opencode\agents
Move-Item archive\2026-11-28_remediation-cycle-rig\commands .opencode\commands
Move-Item archive\2026-11-28_remediation-cycle-rig\skills   .opencode\skills
```

Then update the model IDs in the agent frontmatter to whatever the harness currently
offers, and re-read `handoffs/README.md` for the differences between the two
workflows (the cycle rules themselves did not change).

## What did **not** change

The remediation rules remain binding regardless of transport:

- one task in flight; serial tasks
- max 3 iterations per task (a QAQC FAIL or auditor REJECT consumes one)
- orchestrator never edits source/tests/probes
- no test-weakening; probe assertions are frozen
- dependency additions need auditor approval
- falsification via `git worktree`, never `git stash` on a dirty tree
- EOL discipline (CR = 0, LF blobs)
- evidence under `qa_qc/reports/`; ledger in `qa_qc/cycle_log.md`

## Restored 2026-11-29 (post-closure live work)

A **copy** of this rig was restored to `.opencode/` to run the post-closure live
task `LIVE-1` (`LIVE_WORK_PLAN.md`). Only two assignments changed from the
2026-11-28 record:

- coder: `opencode-go/glm-5.3` → `opencode-go/glm-5.3-flash`
- auditor: `opencode-go/deepseek-v4.1-flash` → `opencode-go/qwen3.8-flash`
- QAQC unchanged: `opencode-go/minimax-m3.1-flash`
- orchestrator: unchanged (session model)

The archive below remains the verbatim 2026-11-28 record. The active copy also
gained one preflight line: post-closure IDs not in `AUDIT_REPORT.md` §6 are read
from `LIVE_WORK_PLAN.md`.
