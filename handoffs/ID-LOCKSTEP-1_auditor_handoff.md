# Auditor Handoff — `ID-LOCKSTEP-1` (iteration 1) — CROSS-REPO

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repos:** `C:\Git\Dataset Harvester` (base `7d0997b`) AND
> `C:\Git\Corpus Architect` (base `e2f2981`)
> **Precondition:** QAQC verdict is **PASS**
> (`qa_qc/reports/ID-LOCKSTEP-1_iter1_qa.md`, harvester; CA evidence declared there).

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate, read-only, across BOTH repos.
QAQC verified A1–A5/B1–B4/C1 firsthand (independent CLI probe, base-vs-fixed
hazard reproducer in a worktree, falsification, the CA jsonschema artifact
measured on 4.26.0, pattern identity). Your job: the judgment layer, the six
QAQC flags, and the lockstep's coherence for the CA wrapper.

- No edits to any task file in either repo. Write only
  `qa_qc/reports/ID-LOCKSTEP-1_iter1_audit.md` (harvester) + evidence scripts
  under `qa_qc/reports/`.
- Never WRITE to the harvester checkout's `harvested_datasets/` or
  `harvester_state.db`; crafted fixtures only; no orphans/temp dirs.

**Roster:** coder Qwen3.8 Flash / QAQC MiniMax M3.1 Flash / auditor you,
DeepSeek V4.1 Flash — three families; the architect (Qwen4 Max) shares the
coder's family, so this gate is not absorbed.

---

## 2. Inputs

**Task:** the request-id full-match lockstep (TOMB-1 finding 1). Contract:
`handoffs/ID-LOCKSTEP-1_coder_handoff.md` (design decision, A1–A5/B1–B4/C1).
Reports: coder `qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md`; QAQC
`..._iter1_qa.md` (PASS, 6 flags). Authority: cycle log TOMB-1 finding 1.

**Changed files:** harvester `git diff 7d0997b -- gemma_dataset_harvester.py
tests/` (validator fullmatch + comments + version 0.9.0-idlock1; 8 test files:
4 new boundary/hazard tests + 16 forced pins); CA `git diff e2f2981` (schema
description-only; 4 new tests; HARVEST_HANDOFF.md §2 note). Handoff diff =
issue commit.

**Architect design decision (do not re-litigate; flag with evidence if you
disagree):** the harvester `fullmatch` is the load-bearing fix; the CA pattern
stays ECMA-`$` (portable) with a full-match contract note + tests pinning the
intent AND the jsonschema `$` artifact. A newline id from the CA is loudly
rejected by the harvester (safe failure), never stranded. The CA pattern must
NOT become `\Z` (portability); the redundant `$` under fullmatch is the shared
contract string, not dead-anchor cleanup fuel.

---

## 3. Review dimensions

1. **The hazard is closed.** `fullmatch` rejects the trailing newline (and any
   partial match); a newline id cannot create a distinct tombstone row nor be
   stranded (QAQC's base-vs-fixed reproducer). The pre-work validation order is
   intact (request-id validation before any DB/lock). The 13 pre-existing
   malformed shapes still rejected.
2. **The lockstep design.** Patterns literally identical; harvester enforces
   fullmatch; CA documents the full-match contract + the jsonschema artifact +
   the harvester safety net. Judge the design soundness: is the CA's
   documented-intent approach (vs tightening the pattern) correct given the
   harvester is the safety net?
3. **The six QAQC flags — rule on each:**
   (a) the CA artifact pin is version-dependent by design (jsonschema>=4,<5; a
       tightening 4.x turns the CA suite red). Acceptable permanent alarm, or
       pin jsonschema==4.26.0 / a separate task?
   (b) the redundant `$` is the shared contract string — must NOT be cleaned to
       `\Z`. Confirm.
   (c) the rejection message echoes the raw id verbatim → a newline id yields a
       two-line stderr (pre-existing message construction, unchanged). A
       strictly single-line stderr is a separate hardening item — carry?
   (d) module:942 history prose stays guard1; only :970 moved. Confirm.
   (e) stray temp files from another session (hygiene, no tree effect).
   (f) a pre-existing 2026-12-04 stash (no stash taken by this task). Confirm
       no stash used.
   Also: the coder report's three stale line-number/count citations (claim-audit
   note, no criterion affected).
4. **No regression / scope.** Harvester guard/executor/census untouched; CA
   attempt_record schema + other tests untouched; the only harvester behavior
   change is the fullmatch rejection; forced pins minimal; prose sweep clean.
5. **Coherence for the CA wrapper.** The harvester surface (tombstone +
   one-action guard + full-match ids) is now firm and locked; the CA wrapper's
   one-lever-per-invocation + full-match-id rails inherit cleanly. The CA
   implementation must normalize/validate ids before issuing (the contract note
   says so).
6. **Craft.** Minimal diffs, truthful notes/comments, the version annotation.

---

## 4. Verdict rules

REJECT only for material problems: the newline hazard still reachable, a false
canonical sentence, a weakened test, a behavior change beyond the fullmatch
rejection, a lockstep divergence. Numbered REQUIRED-CHANGES. Taste/wording/
carries → SUGGESTIONS with an owner. APPROVE means done to audit standard.

---

## 5. Return contract

Write `qa_qc/reports/ID-LOCKSTEP-1_iter1_audit.md`; end it and your chat reply
with the identical block:

```
=== HANDOFF RETURN ===
TASK: ID-LOCKSTEP-1 — request-id full-match lockstep (harvester + CA)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7d0997b (harvester) / e2f2981 (CA)
HEAD_AT_RETURN: <harvester HEAD> / <CA HEAD>
TREE_AT_RETURN: harvester <n> modified/<n> untracked; CA <n> modified/<n> untracked
REPORT_PATH: qa_qc/reports/ID-LOCKSTEP-1_iter1_audit.md
BATTERY:
  harvester-pytest: PASS <n> passed, <n> skipped | FAIL
  harvester-pyflakes: PASS exit 0 | FAIL
  harvester-sentinel: PASS exit 0 | FAIL
  ca-pytest:        PASS <n> passed | FAIL
  ca-schemas:       PASS compile | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  A1 .. A5, B1 .. B4, C1   MET | UNMET — <one-line evidence each>
FINDINGS:
  1. [material|observation] <repo:file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: architect | next task | owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
