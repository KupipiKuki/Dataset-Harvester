# Coder Handoff — `TOMB-1` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `5e005ae`
> **Working tree at issue:** DIRTY — iteration-1 delivery + QAQC evidence
> **Iteration budget:** 2 of 3.

---

## 1. Your role

You are the **CODER**, iteration 2. Iteration 1 met all ten criteria T1–T10 on
QAQC's firsthand evidence, but QAQC returned **FAIL** on one narrow finding:
two present-tense prose sentences your version bump made false. Fix exactly
that. Do not redo accepted work — the module, README, new test file, and all 15
forced pins are ACCEPTED and fenced this iteration except the two sentences below.

---

## 2. Prior-iteration FAIL item (verbatim from `qa_qc/reports/TOMB-1_iter1_qa.md`)

> **F1** — `tests/test_exclusion_durability.py:563-566` and
> `tests/test_defer_source.py:30-31` carry present-tense version/schema
> sentences that this bump made false ("HARVESTER_VERSION is the live14 marker;
> SCHEMA_VERSION stays 10" above assertions now pinning "0.9.0-tomb1"/11;
> "SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here" while that file now
> pins 11/tomb1) — evidence: `git show 7820d11/12b5e5d/3bec7b6` shows BOTH lines
> were moved at every prior bump (HARDEN-2 moved them to live14; its auditor's
> "git grep live13 -> history prose only" covered module:848/:8346 + r16:1079,
> NOT these two), so the coder's "same precedent as HARDEN-2 ('historical
> prose')" classification (report §4.4/§8-flag-4) is true only for r16:1082 and
> overclaims for the other two — **required change:** reword exactly those two
> sentences to the current constants (tomb1 / schema 11) under an explicit §4
> carve-out extension; **acceptance test:** `git grep -n "live14" tests/`
> returns only the r16 version-map sentence, no present-tense sentence in
> tests/ names a stale version/schema, `python -m pytest tests -q` stays
> **1023 passed / 1 skipped**, tree_audit stays PASS, CR=0.

**Architect adjudication:** the FAIL is upheld — "canonical docs must be true"
is the repo standard (R-5/R-10 precedent). The iteration-1 handoff §4 carve-out
is hereby EXTENDED to cover exactly these two present-tense sentences (issuer
wording gap: the carve-out said "version-literal pins" and did not name the
prose that travels with them; QAQC's git-history evidence shows both lines move
at every bump). The r16 version-map sentence (`test_remediation_r16.py:1072-1086`)
is genuine history prose and stays UNCHANGED (HARDEN-2 precedent; completeness
suggestion carried, not required).

---

## 3. Required change (exact scope)

1. `tests/test_exclusion_durability.py` — the docstring of
   `test_hardening_version_and_schema_pins` (lines ~563-566): reword the
   present-tense version/schema sentence to the current constants
   (`0.9.0-tomb1`, schema 11, TOMB-1 adds the request_tombstones table).
   Preserve the HARDEN-1/2 historical explanation as history (it is true as
   history); only the present-tense claim changes. Minimal edit.
2. `tests/test_defer_source.py` — module docstring item 9 (lines ~30-31):
   reword to the current constants (schema 11 / tomb1; the version literal
   moves with every bump). Preserve the surrounding items untouched.
3. Nothing else. No assertion changes. No module/README/new-test changes.

**Fenced byte-identical this iteration:** `gemma_dataset_harvester.py`,
`README.md`, `tests/test_request_tombstone.py`, all other test files (including
the 15 forced pins as they now stand), probes, configs, cycle log, prior evidence.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
git grep -n "live14" tests/
git status --porcelain
```

Expected: 1023 passed / 1 skipped; pyflakes 0; sentinel 0/13 exit 0;
`git grep live14 tests/` returns ONLY the r16 version-map sentence; scope = the
two files; CR = 0 in both.

---

## 5. Return contract

Write `qa_qc/reports/TOMB-1_iter2_coder.md`; end it and your chat reply with the
identical block (ROLE: CODER; ITERATION: 2; BASE_COMMIT: 5e005ae):

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (iteration 2: F1 prose fix)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 5e005ae
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  live14-grep:      PASS only r16 version-map | FAIL <other hits>
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - F1    CLOSED | OPEN | PARTIAL — <the two reworded sentences quoted + grep output>
FILES_CHANGED:
  - <path> — <what changed>
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.
