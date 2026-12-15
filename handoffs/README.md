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

**Transport status (2026-12-13, third roster change).** The in-harness rig is
active (`.opencode/`; skill `software-engineering`). Handoffs remain the canonical
task contract. The **Mistral API is depleted**, so every Mistral-hosted model runs
through the **`vibe` CLI** (skill `mistral-cli`), not an OpenCode provider:
architect = session model (`opencode-go/deepseek-v4.1-flash`, DeepSeek family);
**primary coder = `zai-glm-5-3` (GLM 5.3; default) or `zai-glm-5-3-flash` (GLM
5.3 Flash; single-shot only) via `qa_qc/vibe_coder.ps1` (bounded write, GLM
family, Mistral CLI only — never `opencode-go/glm-5.3-flash` or any OpenCode
provider)**; **QAQC = `openai/gpt-6-luna` subagent (OpenAI family, OpenCode
credits)**; **auditor = `mistral-large-4-0` via `qa_qc/vibe_audit.ps1` (read-only,
Mistral family)**; secondary coder / gather = `opencode-go/qwen3.8-flash` subagent
(Qwen family). Four distinct families, each distinct from the architect; the
auditor gate is NOT absorbed by the architect.

Vibe CLI contract (verified 2026-12-13 with both adapters): the coder adapter
requires a CLEAN checkout, enables `read_file/grep/edit/write_file/powershell/bash`,
and fails closed unless every changed path matches `-AllowPath`, at least one path
changed, exit is 0, `outcome` is `finished`, and the observed `active_model`
equals the requested id. The auditor adapter enables only `read_file` (+ optional
`grep`) and proves the tree unchanged by comparing a status + binary-diff hash
before and after. Both write `export.json`, `stdout.txt`, `stderr.txt`, and
`gate.json`; prompts and evidence live OUTSIDE the checkout
(`%TEMP%\opencode\vibe\<task>\`). The alias collision in the Vibe catalog
(`zai-glm-5-3-flash-vibe-free` declares the same alias) is handled by comparing
the observed `active_model`. The sibling repo's read-only
`workflow.mistral_bridge` remains an alternative for audit/QAQC gates; it cannot
host a coder.

**The `mistral-cli` skill handles every interaction with Mistral-hosted models**
(GLM 5.3 / GLM 5.3 Flash coder, Mistral Large 4 auditor): load the skill and
follow its headless contract; `qa_qc/vibe_coder.ps1` / `qa_qc/vibe_audit.ps1`
implement its recipes 1 and 2 and record the skill's evidence set (prompt + hash,
pre/post git status, `export.json`, stdout, stderr, `gate.json`). Standing rule:
no `alibaba-token-plan` dispatches until restored;
Mistral-hosted models go through `vibe`; **GLM 5.3 / GLM 5.3 Flash are
Mistral-CLI-only** (never an OpenCode provider; the `coder` subagent fallback is
`opencode-go/qwen3.8-flash`, non-GLM); catalog-listed is not dispatchable.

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

### 2.1 When the same model must do both (recorded exception)

Model limits sometimes force one model to act as both coder and QAQC. That is
allowed **only** with all four compensations, and the substitution must be written
into `qa_qc/cycle_log.md`:

1. **The machine runs the gate, not the model.** The battery is executed by the
   human/orchestrator through `qa_qc/run_battery.py`; the model never reports a
   result it did not read from that output.
2. **Evidence is hashed.** Logs and the manifest are the record; a claim without a
   log line is a claim, not evidence.
3. **The orchestrator re-runs** and its run governs.
4. **Adversarial work is assigned explicitly.** The model must attack its own
   implementation with at least the negative cases named in the handoff, because
   the usual cross-family scepticism is absent.

Recorded as: `INDEPENDENCE SUBSTITUTION — coder and QAQC were the same model
(<id>); compensations 1-4 applied.` An unrecorded substitution is a process
defect, not a pass.

---

## 3. Handoff anatomy

Every handoff is self-contained and contains these eight sections, in this order:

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
7. **Return contract** — the exact return-handoff block the executor must paste
   back, plus the evidence-file path (§7 below). A handoff without a return
   contract is not issued.
8. **Fences** — what may not be touched, and the Mode B fallback.

Templates: `handoffs/templates/{coder,qaqc,auditor}_handoff.md`.

Naming for issued handoffs:

```
handoffs/R-<n>_<role>_handoff.md            # iteration 1
handoffs/R-<n>_<role>_iter<N>_handoff.md    # iteration >= 2
```

Issued handoffs are **immutable**. To change the ask, issue the next iteration file;
do not edit history.

---

## 4. Execution modes

### Mode A — executor has repo access + shell

The model works directly in the repo, runs the battery, writes its report to the
path named in the handoff, and returns the report text plus the verdict line.

The orchestrator then **re-runs the critical battery itself** before bookkeeping.
Never accept "tests pass" without a local re-run.

### Mode B — executor is chat-only, nothing executes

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

**Mode B can never produce a PASS verdict**, because no gate actually ran.

### Mode C — chat-only verifier, human executor

The model reasons; the human runs. This is the right mode when the model has no
repo access but a person does.

Flow:

1. The human runs the battery once:
   `python qa_qc/run_battery.py --task R-<n> --iter <N> --base <sha> [--speed N] [--extra "label=command"]`
2. The script writes the raw logs and the sha256 manifest, and prints a bounded
   **digest** (one line per command: exit code, gated flag, elapsed, key line; plus
   a failure excerpt and the log list).
3. The human pastes the digest. The model may ask for a named log if it needs more.
4. The model returns the handoff return block with `MODE: C` and
   `EXECUTED_BY: human`. It may **not** claim to have run anything itself.
5. For a bespoke check, the model supplies the script and the exact command; the
   human runs it through `--gate` (counts toward the exit code) or `--extra`
   (logged only), and the result joins the same manifest.

Rules:

- **A PASS is allowed in Mode C** — the checks did execute, by the human, and the
  output is hashed. It is not allowed in Mode B, where nothing ran.
- The model's verdict must be derivable from the digest lines it quotes. If it
  needs a number the digest does not carry, it asks for the log rather than
  estimating.
- The human is not a filter: paste the digest unedited, including failing lines.
- The orchestrator still re-runs the battery before bookkeeping.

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

## 7. Return handoff format (canonical)

Every execution returns **two things**: the evidence file on disk, and a
**return handoff** pasted in the chat reply. The return handoff is the
orchestrator's input — it must be complete, parseable, and honest. Paste it
verbatim inside the fences, and append the same block to the bottom of the
evidence file so chat and file can be diffed.

### 7.1 Envelope (identical for all three roles)

```
=== HANDOFF RETURN ===
TASK: R-<n> — <title>
ROLE: CODER | QAQC | AUDITOR
ITERATION: <n>
MODE: A (repo access) | B (chat-only)
BASE_COMMIT: <sha the handoff named>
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
<PRIOR_ITEMS>       # iteration >= 2 only; see 7.5
<ROLE BLOCK>        # one of 7.2 / 7.3 / 7.4
UNVERIFIED:
  - <claim> — ASSERTED (not executed)     # mode B, or anything not run
VERDICT: <role vocabulary, see 7.5>
=== END RETURN ===
```

Rules for every field:

- State the **observed** value, not the expected one. `NOT RUN` is a valid value
  and must carry a one-line justification.
- Evidence is a command-output line, a `file:line`, or a test id. The bare word
  "verified" is not evidence.
- If a measured number differs from the handoff's expected value, say so on the
  same line rather than silently reporting the expectation.
- The block must be self-sufficient: the orchestrator must be able to book,
  escalate, or reject without asking a follow-up question.

### 7.2 Coder block

```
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
```

### 7.3 QAQC block

```
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:        # only when the handoff asked for rulings
  - <item>          ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + why>
FAILURES:            # only when VERDICT is FAIL
  1. <failure> — evidence: <path:line / output> — required change: <acceptance-testable>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
```

### 7.4 Auditor block

```
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:    # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: A-1 | R-<n> | future>
BAND_CLOSURE:        # only when the handoff asks for it
  - P<n> status: <closed | not closed>
  - mandate discharged: <yes | no>
  - residual-risk classes: <list>
```

### 7.5 Iteration ≥ 2 and verdict vocabulary

Iteration ≥ 2 inserts, immediately before the role block:

```
PRIOR_ITEMS:
  - <F1|RC1|...>  CLOSED | OPEN | PARTIAL — <evidence>
```

One line per prior FAIL/REJECT item, quoted with the same id the previous report
used. A prior item may not be omitted.

| Role | Allowed verdicts | Meaning |
|---|---|---|
| Coder | `DONE` / `BLOCKED` / `NEEDS-DECISION` | `BLOCKED` and `NEEDS-DECISION` must say what decision is needed |
| QAQC | `PASS` / `FAIL` | `FAIL` requires at least one entry under `FAILURES` |
| Auditor | `APPROVE` / `REJECT` | `REJECT` requires at least one `REQUIRED-CHANGES` entry |

### 7.6 Evidence-file skeleton

The report file named in `REPORT_PATH` uses this section order, so the
orchestrator can find any claim without reading the whole file:

```
# <TASK_ID> iteration <N> — <ROLE> report
1. Header: task, role, mode, base commit, date, tree state
2. Commands run + trimmed output (one block per command)
3. Per-criterion table: criterion / verdict / evidence
4. Firsthand checks (one subsection per item)
5. Scope / byte-identity / EOL / coverage
6. Falsification results
7. Failures (QAQC) or findings (auditor)
8. Open flags for the next role
9. === HANDOFF RETURN === block (verbatim, identical to the chat reply)
```

A return that omits the block, or whose block disagrees with the file, is
returned to the executor for correction before any bookkeeping.

---

## 8. Evidence conventions

### 8.1 Artifact classes

Four artifact classes, never mixed:

| Class | Path | Written by | Content |
|---|---|---|---|
| QAQC report | `qa_qc/reports/R-<n>_iter<N>_qa.md` | QAQC | its own battery + firsthand results |
| Auditor report | `qa_qc/reports/R-<n>_iter<N>_audit.md` | auditor (or orchestrator, if chat-only) | judgment + rulings |
| Orchestrator verification | `qa_qc/reports/R-<n>_iter<N>_orchestrator_verify.md` | orchestrator | its own re-run, reconciled against the returned report |
| Raw command logs | `qa_qc/reports/logs/R-<n>_iter<N>_<stamp>_<nn>_<slug>.log` | whoever ran it | verbatim output + exit code |

A QAQC return never overwrites the orchestrator's artifact and vice versa. When
they disagree, both stay on disk and the disagreement is written down.

### 8.2 Raw logs (source of truth)

One file per command, UTF-8, **LF only**, no editing or trimming. Fixed header,
then the untouched output:

```
# command: <exact argv, one line>
# exit: <code>
# cwd: <absolute path>
# utc: <ISO-8601 Z>
# elapsed_s: <seconds>
# note: <what this command proves>
# --- raw output below, unedited ---
<verbatim stdout; a "--- stderr ---" section if stderr was non-empty>
```

Naming: `R-<n>_iter<N>_<stamp>_<nn>_<slug>.log`, `stamp` = `YYYYMMDDTHHMMZ`
(UTC), `nn` = execution order (`01`, `02`, …). The stamp makes repeat runs
additive instead of destructive — never overwrite a run. A machine-readable index
`R-<n>_iter<N>_manifest_<stamp>.json` records, per log, the command, exit code,
elapsed time and **sha256**, plus the environment (UTC, Python version, platform,
HEAD, base commit, whether coverage ran).

`qa_qc/run_battery.py` produces all of this in one invocation, including the
digest used by Mode C. Prefer it over hand-assembled commands.

Never paraphrase a command's output into the report and delete the log. The log
is what a later auditor re-hashes.

### 8.3 Orchestrator verification report

Fixed section order, so a reader can find any claim without reading the file:

```
# R-<n> iteration <N> — orchestrator verification
1. Provenance      table: date/UTC, machine, Python, repo, base commit, HEAD,
                   tree state, who ran, driver script paths
2. Battery         table: # | command | exit | expected | observed | verdict | log
3. Failing gate    only if something failed: the measurement table with every
                   sample, its source (log vs terminal transcript), and a reading
4. Reconciliation  table: what the returned report claimed | what was observed | status
5. Disposition     bookable / not bookable; what happens next; what must not be done
6. Signature       who verified when, and which rows are not file-backed
```

Rules:

- **Provenance is mandatory.** A verification without a machine, a commit and a
  timestamp is an anecdote.
- **Observed beats expected.** If the run produced something other than the
  handoff's expected value, that row says so; it does not repeat the expectation.
- **Unexecuted is stated, not implied.** Rows that were not run say `NOT RUN`;
  rows captured only in a terminal say `terminal transcript` and are never
  presented as artifacts.
- **Sample-count honesty.** A timing or flake judgement reports every sample
  taken, in order, including the ones that failed and the ones taken earlier in
  the session. One passing re-run is not a verdict.
- **No silent repair.** The orchestrator does not fix the returned report; it
  records the discrepancy and routes it.

### 8.4 Other conventions

- The reusable tools are `qa_qc/run_battery.py` (battery → logs + manifest + digest)
  and `qa_qc/tree_audit.py` (scope, byte-identity, EOL). Task-specific one-off scripts
  go in `qa_qc/reports/`.
- Any one-off scripts a verifier or the orchestrator writes go in `qa_qc/reports/`
  and must be UTF-8 / LF. A battery driver should be re-runnable and idempotent.
- The ledger is `qa_qc/cycle_log.md`. Every completed task gets an entry with
  iterations, files, probes retired, evidence paths, rulings, and carried items.
- Do **not** rewrite historical evidence. If a report is wrong, add a correction
  note in the cycle log and a new artifact; never edit the old one.

---

## 9. Safety rails (binding)

- Orchestrator never edits source, tests, or probes. All code changes come from a
  coder execution.
- Never weaken or delete tests or probe assertions to get green.
- `qa_qc/probe_findings.py` assertions are frozen. Its default exit code is **not**
  a CI gate; use `--expect-fixed`.
- Dependency additions require auditor approval.
- Output-layout changes must check for live `harvested_datasets/` data first.
- Falsification uses `git worktree`; never `git stash` on a dirty tree.
- EOL discipline: every modified or new text file must have CR = 0
  (`qa_qc/tree_audit.py` checks this). "Identical to HEAD" means git's content
  identity, not raw-byte equality: this checkout leaves some pre-existing files with
  CRLF, so raw hashes differ on files git correctly reports as unchanged.
- Do not commit task work together with workflow/config changes.
- No 12th status. `TRUNCATED` is a `schema_json` signal.
- `ensure_ascii=False` may not be separated from the newline-exact readers.

---

## 10. Issuing a handoff — checklist

- [ ] Task is the next one in the plan order and no other task is in flight.
- [ ] HEAD and working-tree state recorded (commit hash + `git status`).
- [ ] Task row and acceptance criteria copied **verbatim**.
- [ ] Plan brief and all carried audit items pasted or referenced by section.
- [ ] Expected file set stated (so scope drift is detectable).
- [ ] Battery commands + expected results stated.
- [ ] Firsthand requirements listed (what not to trust).
- [ ] Return contract stated: evidence path **and** the return-handoff block
      (§7), including the role's verdict vocabulary.
- [ ] Execution mode stated: **A** repo access / **B** chat-only, nothing executes /
      **C** chat-only verifier + human executor.
- [ ] Log capture stated: `qa_qc/run_battery.py` (one command → hashed logs +
      manifest + digest); bespoke checks via `--extra`.
- [ ] If coder and QAQC are the same model: the substitution and its four
      compensations (2.1) are repeated in the handoff.
- [ ] Iteration ≥ 2: prior failures verbatim.

---

## 11. Current queue

| Task | State | Next handoff |
|---|---|---|
| **R-16** | ✅ committed `12e46db`; QAQC 2 iterations PASS; auditor APPROVE (0 required changes) | none — closed |
| **A-1** | ✅ closure addendum appended (`AUDIT_REPORT.md` §8) | none — closed |
| **LIVE-1** | issued, **not started** — fence stripping before code verification | `handoffs/LIVE-1_coder_handoff.md`, or `/remediate LIVE-1` in the restored rig |
| **SRC-RETIRE-1** | ✅ committed `30a0311`; QAQC PASS (25/25 checks); auditor APPROVE (0 required changes) — `--retire-source` lever ready | none — closed |
| **9-source retirement execution** | ✅ executed 2026-12-04 on the candidate — 532 rows removed, **31,647 remain**; DB v9, 9 ledger rows; gate exit 3 with the 5 window misses | evidence `qa_qc/reports/SRC-RETIRE-1_execution.md`; next: 5-source ruling |
| **DUP-CHECK-1** | ✅ committed `34b9de3`; QAQC PASS (28/28 tests); auditor APPROVE (0 required changes) — read-only `--duplicate-report` ready | run on the candidate; then use the profile for the 5-source deferral |
| **DEFER-UNVERIFIED-1** | ✅ committed `7820d11`; QAQC iter2 PASS (FAIL-1 closed); auditor APPROVE (0 required changes) — recoverable archive + `deferred_sources` ledger ready | none — closed |
| **5-source deferral execution** | ✅ executed 2026-12-05 — 2,310 rows archived, **29,337 remain**; DB v10, 5 deferred + 9 retired; gate **exit 0** (0 blocked, 0 view failures) | evidence `qa_qc/reports/DEFER-UNVERIFIED-1_execution.md` |
| **Promotion ruling — 68 headers** | ✅ accepted 2026-12-05 — 68 distinct + electrical boilerplate note; no filter/dedupe | `qa_qc/reports/PROMOTION_RULING_2026-12-05.md` |
| **Candidate promotion** | ✅ **APPROVED 2026-12-05** — auditor re-review APPROVE_PROMOTION; frozen DB `a46f5997…`, gate replay exit 0, refrozen fingerprint `6b3c169a…` | release packaging |
| **Release package R-2026-12-05** | ✅ **BUILT / VERIFIED** — 29,337 rows, 90 sources; zip `ddd286b7…`; SHA256SUMS 30/0; exclusions 9 retired/5 deferred | outstanding items review |
| **HARDEN-1** — exclusion-ledger durability at compaction | ✅ DONE `12b5e5d`; QAQC PASS, auditor APPROVE (iter2) | none — closed |
| **HARDEN-2** — archive-first deferral ordering + crash recovery | ✅ DONE `3bec7b6`; QAQC PASS, auditor APPROVE (0 required changes) | none — closed |
| **Read-only verification/reviews** — deferred/retired re-check, license, fingerprint docs | ✅ DONE 2026-12-05 — three requalified sources and 1,310 eligible rows available as needed for a future generation. Two sources remain deferred, and eight retired sources still have no train split. | `OUTSTANDING_ITEMS_2026-12-05.md` |
| **Publication** — package destination/access | ✅ **PUBLISHED private/internal** 2026-12-05 — zip `ddd286b7…` copied to the designated internal store `O:\Data\Programming\Github\DatasetHarvester_Ops\PRODUCTION_REQUALIFICATION_2026-12-03\R-2026-12-05\` and re-hashed identical; no public corpus; access/terms recorded | `PUBLICATION_RECORD_2026-12-05.md` |
| **Promotion review remediation** | ✅ approved — HOLD resolved; frozen DB recovered/verified, logical identity, replay exit 0; header denominator corrected | none — closed |
| **Auditor re-review** | ✅ **APPROVE_PROMOTION** 2026-12-05 — required changes none | none — closed |
| **PRODUCTION_REQUALIFICATION handoff** | ✅ verified complete 2026-12-05 — final return `READY_FOR_PROMOTION_REVIEW`; 58 license decisions reconciled | none — closed |
| Post-cycle | next-generation biology evaluation coverage, module split, external auditor package | `OUTSTANDING_ITEMS_2026-12-05.md` |

The overall project state is in `PROJECT_STATE_HANDOFF.md`.
