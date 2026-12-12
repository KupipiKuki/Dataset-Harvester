# Coder Handoff — `EXEC-1B-REFINE` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `a120f14`
> **Working tree at issue:** DIRTY — iteration-1 delivery + report
> **Budget:** iteration 2 of 3. Iteration 1's R1–R7 implementation is ACCEPTED;
> this iteration fixes ONLY the prose-truth items the architect's verification
> found (the coder's "history/non-literal" classification is REJECTED for two
> of them, with evidence below).

---

## 1. Architect verification finding (binding)

The architect swept `tests/` for present-tense version prose
(`Select-String "marker|build|pins here"`) and read each hit against its
assertion. Five sentences describe the CURRENT code state and are stale or
imprecise at `0.9.0-exec1b1`:

| # | File:line | Current text | Assertion below | Ruling |
|---|---|---|---|---|
| P1 | `tests/test_exclusion_durability.py:563` | "HARVESTER_VERSION is the **exec1a marker**" | `== "0.9.0-exec1b1"` (:567) | **FALSE** — F1 class; must move with the pin |
| P2 | `tests/test_defer_source.py:30` | "SCHEMA_VERSION 11 / HARVESTER_VERSION **exec1a pins here**" | `== "0.9.0-exec1b1"` (:320) | **FALSE** — F1 class; must move with the pin |
| P3 | `tests/test_exec1a_payload_census.py:703` | "the code-state marker is the **EXEC-1B build**" | `== "0.9.0-exec1b1"` (:706) | present-tense, imprecise — tighten to the current marker |
| P4 | `tests/test_exec1b_io_exec.py:837` | "the code-state marker is the **EXEC-1B build**" | `== "0.9.0-exec1b1"` (:840) | same — tighten |
| P5 | `tests/test_request_tombstone.py:176` | "the code-state marker is the **EXEC-1B build**" | `== "0.9.0-exec1b1"` (:178) | same — tighten |

**Adjudications:**
- P1/P2: the iteration-1 report's "history/non-literal prose" classification is
  REJECTED — these are present-tense claims about the current marker, directly
  contradicted by the assertions beneath them (the exact TOMB-1 F1 class).
  They were missed by EXEC-1B's literal-only pin sweep (a process finding,
  recorded in the ledger); the fix lands here under the standing
  travelling-prose rule.
- P3/P4/P5: "EXEC-1B build" is a build-family claim, arguably true for
  `exec1b1`, but present-tense prose travels with its pin: tighten each to
  name the current marker precisely (e.g. "the exec1b1 build" / "the
  EXEC-1B-REFINE build (exec1b1)"). Minimal one-line rewords; the surrounding
  docstrings stay.
- The parenthetical history in P1's docstring ("TOMB-1 adds the
  request_tombstones table; HARDEN-1/2 …") is TRUE history and stays.
- The r16 version map and genuine migration-step prose stay untouched.

**Required change:** reword exactly P1–P5 (five lines, minimal substitutions).
Nothing else. All iteration-1 work (allowlist, suppression, tests, pins) is
accepted and fenced except these five lines.

---

## 2. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
git status --porcelain
```

Expected: 1111 passed / 1 skipped (unchanged); pyflakes 0; sentinel 0/13 exit 0;
CR = 0 in the four touched files; scope = the four files only. Plus a re-sweep:
`Select-String -Path tests\*.py -Pattern "marker|build|pins here"` — no
present-tense sentence names a stale version/marker (history prose and
pytest-marker vocabulary excepted).

---

## 3. Return contract

Write `qa_qc/reports/EXEC-1B-REFINE_iter2_coder.md`; end it and your chat reply
with the identical block (ROLE: CODER; ITERATION: 2; BASE_COMMIT: a120f14):

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (iteration 2: P1-P5 prose truth)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: a120f14
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - P1 .. P5        CLOSED | OPEN — <the reworded line quoted, each>
  - re-sweep        CLEAN | <remaining hits with classification>
FILES_CHANGED:
  - <path> — <what changed>
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.
