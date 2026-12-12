# Coder Handoff — `TOMB-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `1433e05`
> **Working tree at issue:** CLEAN
> **Baseline battery at issue (architect-run):** 990 passed / 1 skipped; pyflakes 0; sentinel 0/13 exit 0.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the request tombstone —
the harvester-side surface decided in Corpus-Architect `docs/CONTRACT.md` §9a.
You do not verify your own work — an independent QAQC pass follows.

Rules:

- Read this handoff in full before editing. Read CA CONTRACT §9a (at
  `C:\Git\Corpus Architect\docs\CONTRACT.md`, READ-ONLY) for the ownership rule.
- Scope discipline: change only what the task requires. No drive-by refactors.
- Do not weaken, delete, or skip existing tests or probe assertions — EXCEPT
  the forced version-literal pins pre-approved in §4.
- No new dependencies. No config-surface changes.
- Do not commit. Leave the tree dirty. UTF-8/LF (CR = 0) everywhere.
- Never write to the checkout's `harvested_datasets/` or `harvester_state.db`;
  tests use tmp paths only.

---

## 2. Objective

**The decided contract (CA CONTRACT §9a, owner 2026-12-10):** the harvester
knows only that a request was received and is open, and **forgets it once the
Corpus Architect clears the work**. All request state (ask, handoff, protocol,
verdict, outcome) lives in the Corpus Architect. The harvester keeps a **request
tombstone** (open request ids) and nothing else about the request. Per-dataset
harvest state (`needs_harvest` etc.) is NOT request state and is untouched.

**Acceptance criteria (verbatim — every one needs named evidence):**

> **T1.** New SQLite table `request_tombstones` with EXACTLY two columns:
> `request_id TEXT PRIMARY KEY` and `opened_at TEXT NOT NULL` (ISO-8601 UTC).
> No other column may exist — the tombstone must be structurally incapable of
> storing the ask, protocol, verdict, or outcome. `SCHEMA_VERSION` bumps
> 10 → **11**; the migration is `PRAGMA user_version`-gated and idempotent
> (fresh DB and existing v10 DB with populated state/ledgers: every existing
> row, table, and ledger byte-preserved; only `user_version` and the new table
> change).
>
> **T2.** Three CLI levers, following the existing operator-lever pattern
> (`--recover`, `--list-deadletters`):
> `--open-request REQUEST_ID` records the tombstone; `--clear-request
> REQUEST_ID` deletes it; `--list-requests` prints the open ids (sorted, with
> `opened_at`) or a clear empty message. All three appear in `--help`.
>
> **T3.** Request-id validation: exactly the CA schema pattern
> `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$`. Malformed ids are rejected loudly
> (bounded error message, non-zero exit, NO DB write), for both open and clear.
>
> **T4.** Idempotency: opening an already-open id is a no-op that preserves the
> original `opened_at` (message says so); clearing an absent id is a no-op with
> a clear message, exit 0. Neither ever touches dataset state rows, staging,
> ledgers, or the materialized views.
>
> **T5.** Lock discipline: `--open-request` / `--clear-request` write the DB and
> are lock-aware — a held run lock → exit 2 with the clear locked message
> (same semantics as `--recover` under a held lock). `--list-requests` is
> read-only and works under a held lock. After release, the levers proceed.
>
> **T6.** The harvest path is unchanged: no coupling between tombstones and
> `harvest_category`/discovery/statuses; the frozen 11-status taxonomy gains
> nothing; `run()`'s harvest behavior, config validation, and manifest are
> byte-identical in behavior when no tombstone lever is used. The levers are
> actions in `run()`/`main()` like the existing recovery levers.
>
> **T7.** `HARVESTER_VERSION` bumps to `"0.9.0-tomb1"`. Forced version-literal
> pin updates are pre-approved per §4 — minimal literal substitutions only,
> every one listed in your report.
>
> **T8.** `README.md`: the three levers added to the CLI/recovery documentation,
> minimal and truthful (one short block; no other README change).
>
> **T9.** New regression suite `tests/test_request_tombstone.py` covering at
> minimum: migration on a fresh DB; migration on a populated v10 fixture
> (rows/ledgers preserved — compare before/after); the exact two-column surface
> (PRAGMA table_info pin); open + re-open idempotency (`opened_at` preserved);
> malformed-id rejection for open and clear (no DB write); clear + clear-absent
> idempotency; clear never touches dataset state/staging; list (populated,
> empty, sorted); the lock matrix (open/clear under held lock exit 2, list
> under held lock works, post-release proceeds); a real-CLI subprocess
> end-to-end (open → list → clear → list empty, tmp DB); `--help` surface.
> Tests must fail at the base commit for the right reason (symbols/flags
> absent — ImportError/collection error or unrecognized-argument, per the
> KAGGLE-3 precedent).
>
> **T10.** Battery: full suite green — **990 prior tests unweakened** (only the
> §4 forced literal pins may differ) plus the new suite (report exact counts);
> pyflakes exit 0 on module + tests + probe; sentinel 0/13 exit 0; default
> probes 0/13 exit 1 (per-line judgement, not a gate); `--help` exit 0;
> `qa_qc/tree_audit.py` scope/byte-identity/EOL PASS; CR = 0 in every
> new/modified file.

---

## 3. Binding context

- CA CONTRACT §9a is the authority: "the harvester keeps a request tombstone
  (open request ids) and nothing else about the request". The two-column
  surface is the structural enforcement of that rule — pin it.
- The CA request schema (`C:\Git\Corpus Architect\schemas\harvest_request.schema.json`,
  read-only) defines the id pattern T3 mirrors.
- Operator-lever precedents in the module: `--recover` (lock-aware, idempotent,
  staging-preserving), `--list-deadletters` (read-only inventory),
  `--clear-schema-cache`, `--unlock`. Follow their placement in `run()`/`main()`,
  their exit-code semantics (0 success / 1 failure / 2 lock held), and their
  logging style (no `print()` in library code — the R-16 AST guard test applies).
- Migration precedent: the v2…v10 `user_version`-gated idempotent migrations in
  `HarvesterStateDB`. v11 follows the same shape.
- Version pins: `HARVESTER_VERSION` is pinned in `tests/test_remediation_r6.py`,
  `tests/test_remediation_r16.py`, `tests/test_exclusion_durability.py`;
  `SCHEMA_VERSION == 10` in `tests/test_retire_source.py`,
  `tests/test_remediation_near2.py`, `tests/test_remediation_r13.py`,
  `tests/test_exclusion_durability.py` (and possibly more — grep exhaustively:
  `git grep -n "live14\|SCHEMA_VERSION == 10\|user_version.*10" tests/`).
- The HANDOFF-1 lesson applies: this handoff does NOT fence "all existing tests
  byte-identical"; the forced-pin carve-out is explicit in §4.

---

## 4. Expected file set / forced-pin carve-out

- Modified: `gemma_dataset_harvester.py`, `README.md`.
- New: `tests/test_request_tombstone.py`,
  `qa_qc/reports/TOMB-1_iter1_coder.md` (your report).
- **Forced-pin carve-out (pre-approved, minimal literal substitutions ONLY):**
  any test file pinning `HARVESTER_VERSION == "0.9.0-live14"` → `"0.9.0-tomb1"`
  or `SCHEMA_VERSION == 10` / `user_version == 10` → `11`, where the bump forces
  it. Known: `test_remediation_r6.py`, `test_remediation_r16.py`,
  `test_exclusion_durability.py`, `test_retire_source.py`,
  `test_remediation_near2.py`, `test_remediation_r13.py`. Grep for others;
  list EVERY touched pin (file:line, old → new) in your report. No other edit
  to any existing test is permitted.
- Fenced byte-identical: `qa_qc/probe_findings.py`, `categories.yaml`,
  `configs/`, `qa_qc/cycle_log.md`, all other tests, `.github/`, `pyproject.toml`,
  `requirements.txt`, the CA repo (read-only).

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
python qa_qc/tree_audit.py --expect "<your declared modified files>" --allow-untracked "<new test, report>"
git status --porcelain
git diff --stat 1433e05
```

Plus: falsification — `git worktree add ..\tomb1-base 1433e05`, copy the new
test file there, run it, confirm it fails for the right reason (never
`git stash`); remove the worktree. EOL byte scan (CR = 0) on every new/modified
file.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/TOMB-1_iter1_coder.md`; end it and
your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 1433e05
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0, lists the 3 levers | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  T1 .. T10         MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
FORCED_PINS:
  - <file:line> — <old literal> -> <new literal>   (every one)
TESTS_ADDED: <n>  # tests/test_request_tombstone.py:<ids>
APPROACH:
  <3-6 sentences: contract -> surface mapping>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only; `NOT RUN` needs a reason; BLOCKED/NEEDS-DECISION must say
what decision is required.

---

## 7. Definition of done

- Every criterion T1–T10 met with named evidence; the tombstone is structurally
  two columns; the harvest path is untouched; forced pins enumerated.
- Battery green and unchanged apart from the new suite and forced pins.
- Falsification proven at the base; no out-of-scope file touched; CR = 0.
