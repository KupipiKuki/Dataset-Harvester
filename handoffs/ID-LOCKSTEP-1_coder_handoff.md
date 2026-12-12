# Coder Handoff — `ID-LOCKSTEP-1` (iteration 1) — CROSS-REPO

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repos:** `C:\Git\Dataset Harvester` (base `7d0997b`, baseline 1239/1) AND
> `C:\Git\Corpus Architect` (base `e2f2981`, baseline 59 passed)
> **Working trees at issue:** both CLEAN
> **Authority:** TOMB-1 auditor finding 1 (carried liability, cycle log):
> Python `$` accepts a trailing newline, so `REQ-…\n` and `REQ-…` are DISTINCT
> tombstone rows — a plain-id clear strands the newline row. Owner direction
> 2026-12-12: tighten in lockstep, boundary test on both sides.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task across TWO repos: the
request-id full-match lockstep. You do not verify your own work — an independent
QAQC pass follows. Work both repos; commit NEITHER (leave both dirty).

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip
existing tests except the §4 forced pins; no new dependencies; UTF-8/LF (CR=0);
never write to the harvester checkout's `harvested_datasets/` or
`harvester_state.db`; crafted fixtures only; no orphans/temp dirs.

---

## 2. Design decision (architect, binding)

**The load-bearing fix is the harvester's `fullmatch`.** The CA schema pattern
stays ECMA-`$` (portable JSON Schema); the CA documents the full-match contract
and pins the intent + the known Python-jsonschema `$` artifact. Rationale: the
harvester is where tombstone rows are created — `fullmatch` there closes the
hazard; a newline id arriving from the CA is then LOUDLY rejected by the
harvester (a safe failure), never stranded. Making the CA pattern `\Z` would
break ECMA portability for no safety gain (the harvester is the safety net).

**Acceptance criteria (verbatim — every one needs named evidence):**

> **A1 (harvester).** `_validate_request_id` (module ~10218) uses
> `_REQUEST_ID_RE.fullmatch(value)` instead of `.match(value)` — rejecting a
> trailing newline AND any partial match. The pattern constant
> `_REQUEST_ID_PATTERN` stays the shared spelling
> `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$` (fullmatch anchors both ends; the
> `$` is redundant but kept as the shared contract string). A comment notes the
> fullmatch enforcement + the ID-LOCKSTEP-1 lockstep + the TOMB-1 finding-1
> hazard it closes.
>
> **A2 (harvester boundary tests).** In `tests/test_request_tombstone.py`:
> `"REQ-2026-12-12-001\n"` rejected (rc 1, NO DB/lock file); the plain id
> accepted; leading/trailing whitespace rejected; an embedded newline rejected;
> the existing 13 malformed shapes still rejected.
>
> **A3 (harvester hazard closed).** A test proving the TOMB-1 finding-1 hazard
> is gone: open the plain id (one row); attempting to open the newline id is
> REJECTED (no second row); clearing the plain id removes it; no stranded
> newline row is possible.
>
> **A4 (harvester version).** `HARVESTER_VERSION` → `"0.9.0-idlock1"`. Forced
> pins per §4 — minimal literal/prose, every one listed, INCLUDING the standing
> PROSE sweep (`marker|build|pins here` + version tokens).
>
> **A5 (harvester battery).** Full suite green (1239 prior unweakened + new;
> exact counts); pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a
> gate); `--help` exit 0; tree_audit PASS; CR=0; falsification at `7d0997b`
> (worktree, never stash, removed).
>
> **B1 (CA schema).** `schemas/harvest_request.schema.json` request_id pattern
> STAYS `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$` (ECMA-portable). Its
> `description` gains a full-match contract note: the id must match the FULL
> string (no trailing newline/whitespace); the harvester enforces `fullmatch`
> (ID-LOCKSTEP-1); the Python `jsonschema` library's `$` accepts a trailing
> newline (a known artifact), so the CA implementation MUST enforce full-match
> / normalize ids before issuing.
>
> **B2 (CA boundary tests).** In `tests/test_schemas.py` (or a new declared
> test file): a test asserting the full-match INTENT via Python
> `re.fullmatch(pattern, ...)` — the newline id rejected, the plain id accepted;
> AND a test documenting the jsonschema artifact (jsonschema ACCEPTS the
> newline id with the `$` pattern — pinning the known divergence so a future
> jsonschema change that tightens `$` is noticed). Both behaviors pinned.
>
> **B3 (CA contract note).** `docs/HARVEST_HANDOFF.md` (the request_id section)
> gains a short note: the full-match contract, the harvester fullmatch safety
> net, the jsonschema `$` artifact, and the lockstep. Minimal; no other doc
> change.
>
> **B4 (CA battery).** CA suite green (59 prior + new; exact counts); both
> schemas compile; CR=0; existing schema tests unweakened.
>
> **C1 (lockstep).** The two repos' request_id patterns are literally identical
> (the shared spelling); the harvester enforces fullmatch; the CA documents the
> intent + artifact. A newline id cannot create a distinct harvester tombstone
> row.

---

## 3. Binding context

- Harvester: `_REQUEST_ID_PATTERN` module:10214, `_REQUEST_ID_RE` :10215,
  `_validate_request_id` :10218 (`.match` at :10222), called in the pre-work
  window for `--open-request`/`--clear-request`. The TOMB-1 tests
  (`tests/test_request_tombstone.py`) pin the 13 malformed shapes + the lever
  semantics; extend, don't weaken.
- CA: schema pattern at `schemas/harvest_request.schema.json:12`; the CA tests
  (`tests/test_schemas.py`, 59) validate samples via jsonschema
  Draft202012Validator. The CA is design-stage (no implementation yet) — the
  contract note guides the future CA wrapper.
- Python `$` vs `\Z` vs `fullmatch`: `.match` with `$` accepts a trailing
  newline; `fullmatch` requires the entire string; ECMA `$` (no `m`) means
  end-of-input (rejects newline) but Python jsonschema uses Python re `$`
  (accepts newline) — the artifact B2 pins.
- Version pins (harvester): grep `0.9.0-guard1` across tests/ + the prose sweep.
  Travelling present-tense prose moves with its pin; history prose stays.

---

## 4. Expected file set / forced-pin carve-out

**Harvester:** modified `gemma_dataset_harvester.py` (`_validate_request_id` +
comment + version bump + comment), `tests/test_request_tombstone.py` (boundary +
hazard tests + forced version pins); forced version-pin files (the grep set:
r6, r16, duplicate_report, defer_source, exclusion_durability, exec1a census,
exec1b, lever_guard? — enumerate); new
`qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md`.
**CA:** modified `schemas/harvest_request.schema.json` (description ONLY),
`tests/test_schemas.py` (boundary + artifact tests), `docs/HARVEST_HANDOFF.md`
(the note); new evidence may live in the harvester report (cross-repo task) or a
CA `qa_qc/reports/` note — declare it.
**Fenced byte-identical:** everything else in BOTH repos — harvester probes,
categories.yaml, configs, README, cycle log, .github, pyproject, requirements,
live/ configs, all other tests; CA README, LICENSE, .gitattributes,
attempt_record.schema.json, pyproject, ci.yml, .gitignore, other tests, cycle
log, docs/CONTRACT.md.

---

## 5. Mandatory battery (run in BOTH repos, report verbatim)

```powershell
# Harvester
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python gemma_dataset_harvester.py --help
# CA
python -m pytest tests -q
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
```

Plus: harvester falsification worktree at `7d0997b`; CR byte scan in both repos;
the newline-id CLI probe (rc 1, no DB); orphan/temp check.

---

## 6. Return contract

Leave BOTH trees dirty. Write `qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md`
(harvester); end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: ID-LOCKSTEP-1 — request-id full-match lockstep (harvester + CA)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7d0997b (harvester) / e2f2981 (CA)
HEAD_AT_RETURN: <harvester short HEAD> / <CA short HEAD>
TREE_AT_RETURN: harvester <n> modified/<n> untracked; CA <n> modified/<n> untracked
REPORT_PATH: qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md
BATTERY:
  harvester-pytest: PASS <n> passed, <n> skipped | FAIL
  harvester-pyflakes: PASS exit 0 | FAIL
  harvester-sentinel: PASS exit 0 | FAIL
  harvester-help:   PASS exit 0 | FAIL
  ca-pytest:        PASS <n> passed | FAIL
  ca-schemas:       PASS compile | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  A1 .. A5, B1 .. B4, C1   MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <repo:path> — <what changed>
FORCED_PINS:
  - <file:line> — <old> -> <new>   (every one, prose sweep included)
TESTS_ADDED: <n> harvester + <n> CA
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

- A1–A5, B1–B4, C1 met with named evidence; the newline hazard closed at the
  harvester; the CA contract + artifact documented and pinned; patterns
  identical; both batteries green; falsification proven; CR=0; no orphans.
