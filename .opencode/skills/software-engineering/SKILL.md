---
name: Software Engineering Cycle
description: Drive one repo task at a time through architect -> coder -> qaqc -> auditor with issued handoffs, evidence, iteration caps, and bookkeeping. Use when asked to implement, verify, audit, or "run the cycle" on an engineering task, or to work the handoff queue.
---

# Software Engineering Cycle

In-harness transport for the repo's engineering protocol. `handoffs/README.md` is the
canonical rulebook (roles, evidence, execution modes, return blocks, safety rails).
This skill is the executable orchestration on top of it. **Portable handoffs remain
the task contract** — the rig executes them; it does not replace them.

Rules that never change regardless of transport: one task in flight, serial tasks,
max 3 iterations, the orchestrator never edits source/tests/probes, no test or probe
weakening, dependency additions need auditor approval, falsification via `git
worktree` (never `git stash`), EOL discipline (CR = 0), evidence under
`qa_qc/reports/`, ledger in `qa_qc/cycle_log.md`.

## Roster

The agent frontmatter is the source of truth; this table is the current record.

| Role | Agent ID | Model | Dispatch |
|---|---|---|---|
| Architect / orchestrator | `architect` (or the session agent) | inherits session model (currently `opencode-go/deepseek-v4.1-flash`, DeepSeek family) | subagent orchestrator |
| Coder (primary) | **not a subagent** | `zai-glm-5-3` (GLM 5.3; default) or `zai-glm-5-3-flash` (GLM 5.3 Flash; permitted via the same CLI, single-shot only) | **`qa_qc/vibe_coder.ps1`** (bounded write, **Mistral CLI only**) |
| QAQC | `qaqc` | `openai/gpt-6-luna` (GPT-6 Luna) | subagent (OpenCode credits) |
| Auditor | **not a subagent** | `mistral-large-4-0` (Mistral Large 4) | **`qa_qc/vibe_audit.ps1`** (read-only) |
| Secondary coder / gather | (spawned ad hoc) | `opencode-go/qwen3.8-flash` (Qwen3.8 Flash) | subagent |

**Roster (owner direction 2026-12-13, Mistral API depleted):** the Mistral API
connection is depleted, so every **Mistral-hosted** model — Mistral Large 4,
GLM 5.3, GLM 5.3 Flash, DeepSeek V4.1 Flash — is dispatched through the **`vibe`
CLI** (skill `mistral-cli`), not through an OpenCode provider. Four distinct
families: architect DeepSeek / coder GLM / QAQC OpenAI / auditor Mistral; the
architect must NOT absorb the auditor gate.

**GLM 5.3 / GLM 5.3 Flash are Mistral-CLI-only (owner direction 2026-12-15).**
Both are dispatched exclusively through the `vibe` CLI (skill `mistral-cli`):
`qa_qc/vibe_coder.ps1 -Model zai-glm-5-3` (default) or
`-Model zai-glm-5-3-flash`. Never route a GLM model through an OpenCode provider
— `opencode-go/glm-5.3-flash` is **forbidden**. The `coder` subagent fallback runs
`opencode-go/qwen3.8-flash` (non-GLM) and exists only for when the Mistral CLI
adapter cannot be used. Operational note: `zai-glm-5-3-flash` stays permitted via
the CLI, but it degenerated on its first real multi-step dispatch (repeated-token
tool-call args, 0 writes); use `zai-glm-5-3` for multi-step tool loops and Flash
only for single-shot probes.

**Vibe CLI dispatch (required for the coder and auditor).** Two repo adapters
implement the skill's contract (`qa_qc/vibe_coder.ps1`, `qa_qc/vibe_audit.ps1`).
Prompts and evidence live OUTSIDE the checkout
(`%TEMP%\opencode\vibe\<task>\`), so the tree stays clean and the receipt is
complete.

**The `mistral-cli` skill handles every Mistral-hosted interaction.** Before
dispatching any Mistral-hosted role (GLM 5.3 / GLM 5.3 Flash coder; Mistral Large
4 auditor; DeepSeek V4.1 Flash if used ad hoc), load the skill `mistral-cli` and
follow its headless contract, evidence rules and guardrails. The repo adapters
implement its recipes (`qa_qc/vibe_coder.ps1` = recipe 2 bounded write;
`qa_qc/vibe_audit.ps1` = recipe 1 read-only) and record the evidence the skill
requires: `prompt.md` + prompt SHA-256, pre/post `git status`, `export.json`,
`stdout.txt`, `stderr.txt`, and `gate.json`. Consume a run only on the skill's
terms: exit 0, `outcome: finished`, observed `active_model` equals the requested
id, the coder's path allowlist clean (external `git status --porcelain -uall`
check) or the auditor's `tree_unchanged: true`. Exit 3 / a time limit is
incomplete, never success. Never pass `--auto-approve` against a non-disposable
tree, and never route GLM 5.3 / GLM 5.3 Flash through an OpenCode provider.

```powershell
# Coder — bounded write. Requires a CLEAN checkout; fails closed unless every
# changed path matches -AllowPath, at least one path changed, exit 0,
# outcome=finished, and the observed active_model equals the requested id.
powershell -NoProfile -File qa_qc\vibe_coder.ps1 `
  -Repo "C:\Git\Corpus Architect" -PromptFile "$env:TEMP\opencode\vibe\coder-1\brief.md" `
  -AllowPath 'corpus_architect/**','tests/**','schemas/**','pyproject.toml' `
  -EvidenceDir "$env:TEMP\opencode\vibe\coder-1" -Model zai-glm-5-3

# Auditor — read-only. Enables only read_file (+ grep); proves the checkout was
# not modified by comparing a status+binary-diff hash before and after.
powershell -NoProfile -File qa_qc\vibe_audit.ps1 `
  -Repo "C:\Git\Corpus Architect" -PromptFile "$env:TEMP\opencode\vibe\audit-1\brief.md" `
  -EvidenceDir "$env:TEMP\opencode\vibe\audit-1" -Model mistral-large-4-0
```

Both write `export.json`, `stdout.txt`, `stderr.txt`, and a `gate.json` summary
(requested/observed model, outcome, stop_reason, cost, usage, session id, changed
paths, allowlist violations). Treat a run as usable only when `gate.json` reports
the model match, `outcome: finished`, exit 0, and (for the coder) no allowlist
violations; for the auditor, `tree_unchanged: true`. The alias collision in the
Vibe catalog means `zai-glm-5-3-flash` can resolve to the free variant — the
adapters compare the observed `active_model`, so a mismatch fails closed.

The sibling repo's `workflow.mistral_bridge` (`ncm-mistral`, read-only,
`ncm-qaqc`/`ncm-auditor`/`ncm-delivery`, aliases `mistral-large-4-0` /
`mistral-medium-3.5`) remains an alternative for read-only gates; it cannot host
a coder.

Cross-family independence coder != QAQC != auditor is the invariant worth preserving
when swapping models. Variant/tier is a cost-depth dial. QAQC and auditor may share a
provider as long as they are different model families.

**Cause for care (2026-12-13, API depletion and quota changes).** Earlier the
Alibaba plan was exhausted; the OpenCode monthly quota was then exhausted (credits
remain); and now the **Mistral API is depleted**, so the Mistral-hosted roles run
on the Vibe CLI subscription instead. The `mistral` OpenCode key was scoped
`APIKeyScope.vibe` and rejected its GLM entries; catalog-listed is not
dispatchable. Standing rule: no `alibaba-token-plan` dispatches until restored;
Mistral-hosted models go through `vibe`; **GLM 5.3 / GLM 5.3 Flash are
Mistral-CLI-only — never `opencode-go/glm-5.3-flash` or any OpenCode provider**.
Where genuine cross-family scepticism
matters (adversarial falsification on a high-blast-radius task), spawn an
independent checker from a family outside the four ad hoc and record it in the
task report. Lower-tier fetch/gather work may be pushed to
`opencode-go/qwen3.8-flash`; the architect audits the returned digest against the
repo before issuing handoffs.

If the same model must act as both coder and QAQC, the four compensations in
`handoffs/README.md` section 2.1 are mandatory and must be recorded.

## 1. Preflight (once per cycle session)

1. Confirm the repo and tree:
   `git rev-parse --short HEAD`, `git status --porcelain`.
2. Read `qa_qc/cycle_log.md` for the last completed task and any in-flight/BLOCKED
   entry. Confirm no other task is in flight.
3. Run the baseline battery and record it verbatim:
   `python -m pytest tests -q`; `python -m pyflakes gemma_dataset_harvester.py`;
   `python gemma_dataset_harvester.py --help`. If the baseline is already red, stop
   and surface it before any dispatch.
4. Resolve scope (section 2) and read every artifact the task names.
5. Confirm the task's fences: production tree, state DB, snapshots, configs, probes.

## 2. Scope resolution and the queue

Resolve, in this order:

1. **Explicit task ID** — if `handoffs/<ID>_coder_handoff.md` exists, that file is the
   contract; read it in full. Also read the operator/audit ruling it cites.
2. **Backlog row** — `AUDIT_REPORT.md` section 6 task row plus the binding brief in
   `REMEDIATION_PLAN.md`.
3. **Post-closure work** — `LIVE_WORK_PLAN.md`, `COMPLETION_SUBPLAN.md`, or the
   promotion-review report (`qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md`).
4. **Queue default** — the first not-DONE row in the active plan, or "next" in
   `handoffs/README.md` section 11.

Do not start a second task until the current one is committed or BLOCKED. Never
parallelize coder work in this repo (shared SQLite state, append-mode JSONL views,
single plan/report files).

If a task has no handoff, the architect writes one from
`handoffs/templates/coder_handoff.md`, including: objective and acceptance criteria
verbatim, binding context, expected file set, mandatory battery, firsthand
requirements, return contract, and fences. Issued handoffs are immutable; a changed
ask becomes the next iteration file.

## 3. Per-task protocol

### Step 0 — Architect dispatch

Before spawning the coder:

- Record `BASE_COMMIT` (the dispatch HEAD) and the clean/dirty state.
- Verify the handoff's expected file set and fences are still accurate against the
  current tree; note any drift in the cycle log rather than editing the handoff.
- Capture the current HEAD so the falsification worktree can be created later.

### Step 1 — Spawn `coder`

Use the template in section 6.1. The prompt must be self-contained: task ID, repo
path, handoff path, verbatim objective and acceptance criteria, battery, fences,
report path, and return contract. Include prior-iteration FAIL/REJECT items verbatim
when iteration >= 2.

The coder leaves the tree dirty. Do not commit its work.

### Step 2 — Architect return verification (before QAQC)

1. **Scope check** — `git status --porcelain` and `git diff --stat <BASE_COMMIT>`
   against the handoff's expected set. Files outside it are a finding.
2. **Re-run the battery** — never accept "tests pass" from the report. Run the
   handoff battery yourself; use `qa_qc/run_battery.py --task <ID> --iter <N> --base
   <BASE_COMMIT> --fast` when you want hashed logs + a manifest (drop `--fast` to
   include coverage). The architect's run governs.
3. **Falsification spot-check** — create a `git worktree` at the pre-fix commit, add
   the new test file (and the base `tests/conftest.py` if the test needs it), and
   confirm the new tests fail there for the right reason. Never `git stash`.
4. **Claim audit** — every assertion in the coder report must match the code or the
   observed output. Reports have misstated code before; docs have been rejected for
   false sentences.
5. **EOL / byte-identity** — CR = 0 on every modified text file; files declared
   untouched are content-identical to HEAD.

If the coder's evidence disagrees with the local re-run, the local run wins. Route a
scope or honesty failure back to the coder rather than repairing it yourself.

### Step 3 — Spawn `qaqc`

Use the template in section 6.2. Give QAQC the handoff, the coder's report, the
architect's observed scope/battery result, and the report path. QAQC must reproduce
the criteria firsthand and write `<ID>_iter<N>_qa.md`.

- `FAIL` -> increment iteration; if under cap, return to Step 1 with the failure list
  verbatim; else escalate (section 4).
- `PASS` -> Step 4.

### Step 4 — Spawn `auditor`

Use the template in section 6.3. Give the auditor the handoff, coder report, QAQC
report and dispositions, the changed-file list, and prior cycle context. The auditor
writes `<ID>_iter<N>_audit.md` and returns APPROVE/REJECT.

- `REJECT` -> increment iteration; if under cap, return to Step 1 with
  REQUIRED-CHANGES verbatim; else escalate.
- `APPROVE` -> Step 5.

### Step 5 — Bookkeeping (architect only)

1. Commit the task work: `git add -A` then
   `git commit -m "<ID>: <title> [audited]"`. Never mix a task commit with
   workflow/config changes.
2. Append a cycle-log entry with: iterations (QAQC fails, auditor rejects), files,
   evidence paths, verdicts, rulings, carries, and the gate numbers.
3. Mark the task row DONE in its plan/report (e.g. `AUDIT_REPORT.md` section 6,
   `LIVE_WORK_PLAN.md`, or the promotion-review queue). Do not otherwise rewrite
   history.
4. Report ~5 lines to the user: task, iterations, verdicts, gate numbers, next item.
5. Continue only if the user's scope implies it; otherwise stop.

## 4. Iteration cap and escalation

Cap = 3 coder iterations per task; a QAQC FAIL or auditor REJECT each consume one.

On exhaustion: stop the task, mark it BLOCKED in `qa_qc/cycle_log.md` with the full
evidence trail, present the blocker to the user, and ask whether to re-scope, raise
the cap, switch the coder model/variant, or take over manually. Do not start the
next task unless its scope is independent and the user's request implies it.

## 5. Evidence conventions

- Coder report: `qa_qc/reports/<ID>_iter<N>_coder.md` (or the path the handoff names).
- QAQC report: `qa_qc/reports/<ID>_iter<N>_qa.md`.
- Auditor report: `qa_qc/reports/<ID>_iter<N>_audit.md`.
- Architect verification: `qa_qc/reports/<ID>_iter<N>_orchestrator_verify.md`.
- Raw logs + manifest: `qa_qc/reports/logs/<ID>_iter<N>_<stamp>_<nn>_<slug>.log` and
  `..._manifest_<stamp>.json`, produced by `qa_qc/run_battery.py`. Never overwrite a
  run; never paraphrase output and delete the log.
- Each role returns the `=== HANDOFF RETURN ===` block from
  `handoffs/README.md` section 7 in both the chat reply and the evidence file; the two
  copies must be identical.
- Never rewrite historical evidence. A correction is a new artifact plus a cycle-log
  note.

## 6. Prompt templates

### 6.1 Coder

> Implement task {ID} in the repo at {repo_path}. Read the issued handoff
> `{handoff_path}` in full before editing — it is the binding contract (objective,
> acceptance criteria, binding context, expected files, battery, return contract,
> fences). Current dispatch base: {BASE_COMMIT}; recorded handoff base: {handoff
> base}. Working tree: {clean/dirty}. Objective: "{objective}". Acceptance criteria
> (verbatim): {criteria}. Fences: {fences}. Write your evidence file to
> {report_path} and end both it and your reply with the required
> `=== HANDOFF RETURN ===` block (ROLE: CODER; verdict DONE/BLOCKED/NEEDS-DECISION).
> Do not commit; leave the tree dirty for verification. {iteration >= 2: prior
> FAIL/REJECT items verbatim + evidence paths; do not redo accepted work.}

### 6.2 QAQC

> Verify task {ID}, iteration {N}, in the repo at {repo_path}. Read the handoff
> `{handoff_path}` and the coder's report `{coder_report_path}`. Acceptance criteria
> (verbatim): {criteria}. Architect-observed scope: {scope}; architect battery:
> {pytest/pyflakes/key lines}. Reproduce every criterion firsthand; do not trust the
> coder's claims. Run the handoff battery, the falsification check at {BASE_COMMIT},
> and the EOL/scope audit. Write `qa_qc/reports/{ID}_iter{N}_qa.md` and return the
> `=== HANDOFF RETURN ===` block (ROLE: QAQC; verdict PASS/FAIL). FAIL requires
> numbered failures with evidence and an acceptance-testable required change.

### 6.3 Auditor

> Audit task {ID}, iteration {N}, in the repo at {repo_path}. Handoff:
> `{handoff_path}`. Acceptance criteria (verbatim): {criteria}. Coder report:
> `{coder_report_path}`. QAQC report and dispositions: `{qa_report_path}`. Changed
> files: {list}. Read the changed code yourself; re-run targeted checks if useful.
> Judge root cause, data-integrity invariants, architectural coherence, new risk
> surface, and test adequacy. Write `qa_qc/reports/{ID}_iter{N}_audit.md` and return
> the `=== HANDOFF RETURN ===` block (ROLE: AUDITOR; verdict APPROVE/REJECT).
> REJECT requires numbered REQUIRED-CHANGES; do not reject for taste.

## 7. Hard fences

- The architect never edits `gemma_dataset_harvester.py`, `tests/`, or
  `qa_qc/probe_findings.py`; all changes come from a coder execution.
- Never weaken or delete tests/probe assertions to get green.
- Never write to the checkout's `harvested_datasets/`, `harvester_state.db`, or a
  named rollback snapshot. Candidate corpora stay in the operator workspace.
- Do not modify `configs/production_categories.yaml` or policy allowlists outside a
  task that explicitly names them.
- Falsification uses `git worktree`; never `git stash` on a dirty tree.
- Every new/modified text file is UTF-8 / LF (CR = 0).
- No dependency addition, output-layout change, or config/policy change without
  auditor approval and a cycle-log record.
- Do not commit task work together with workflow/config changes.

## 8. Current queue (2026-12-04)

| Item | State | Next action |
|---|---|---|
| **SRC-RETIRE-1** — `--retire-source` lever (views removal + `retired_sources` ledger + gate/report surfacing) | ✅ DONE `30a0311`; QAQC PASS, auditor APPROVE (0 required changes) | none — closed |
| **9-source retirement execution on the candidate** | ✅ executed — 532 rows removed, **31,647 remain**; gate exit 3 with 5 window misses | owner ruling on the 5 misses + 70 overlaps |
| **DUP-CHECK-1** — read-only duplicate audit (exact/target/header/near, per-source/cross-category) | ✅ DONE `34b9de3`; QAQC PASS, auditor APPROVE | run on the candidate; then the deferral |
| **DEFER-UNVERIFIED-1** — archive the 5 blocked sources + `deferred_sources` ledger | ✅ DONE `7820d11`; QAQC iter2 PASS, auditor APPROVE | execute on the candidate |
| **5-source deferral execution** — archive 2,310 rows, remove from views | ✅ executed 2026-12-05 — **29,337 remain**, gate exit 0 (0 blocked, 0 view failures) | evidence `qa_qc/reports/DEFER-UNVERIFIED-1_execution.md` |
| Promotion ruling — 68 train/eval question-header overlaps | ✅ accepted 2026-12-05 — 68 distinct + electrical boilerplate note; no filter | `qa_qc/reports/PROMOTION_RULING_2026-12-05.md` |
| **Promotion** — 29,337-row candidate | ✅ **APPROVED 2026-12-05** — auditor re-review APPROVE_PROMOTION; frozen DB `a46f5997…`, gate replay exit 0, refrozen fingerprint `6b3c169a…` | release packaging |
| **Release package R-2026-12-05** | ✅ **BUILT / VERIFIED** — 29,337 rows, 90 sources; zip `ddd286b7…`; SHA256SUMS 30/0; exclusions 9 retired/5 deferred | outstanding items review |
| **HARDEN-1** — exclusion-ledger durability at compaction | ✅ DONE `12b5e5d`; QAQC PASS, auditor APPROVE (iter2) | none — closed |
| **HARDEN-2** — archive-first deferral ordering + crash recovery | ✅ DONE `3bec7b6`; QAQC PASS, auditor APPROVE (0 required changes) | none — closed |
| **Read-only verification/reviews** — deferred/retired re-check, license, fingerprint docs | ✅ DONE 2026-12-05 — 5 deferred still have train splits; 8 retired still no train; license private-path recommended; docs recorded | `OUTSTANDING_ITEMS_2026-12-05.md` |
| **Publication** — package destination/access | ✅ **PUBLISHED private/internal (staged)** 2026-12-05 — zip `ddd286b7…` in `release/private/R-2026-12-05/`; no public corpus; final internal-store copy is an ops step | `PUBLICATION_RECORD_2026-12-05.md` |
| **Promotion review remediation** | ✅ approved — HOLD resolved; frozen DB recovered/verified, replay exit 0; header denominator corrected | none — closed |
| **Auditor re-review** | ✅ **APPROVE_PROMOTION** 2026-12-05 — required changes none | none — closed |
| **PRODUCTION_REQUALIFICATION handoff** | ✅ verified complete 2026-12-05 — final return `READY_FOR_PROMOTION_REVIEW`; 58 license decisions reconciled | none — closed |