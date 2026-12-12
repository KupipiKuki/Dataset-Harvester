# Auditor Handoff — `TOMB-1` (iterations 1–2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `5d78312`
> **Precondition:** QAQC iteration 2 verdict is **PASS**
> (`qa_qc/reports/TOMB-1_iter2_qa.md`; iteration 1 FAILed on F1, closed in
> iteration 2 and re-verified).
> **Budget:** iteration 2 of 3. A REJECT here sends iteration 3 (final) to the
> coder; judge to audit standard.

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate, read-only. QAQC verified the
battery and all ten criteria mechanically across two iterations; your job is
the layer above: architectural coherence, invariant safety, the prose-truth
rulings, test adequacy, and the carried flags.

- No edits to any task file. Write only `qa_qc/reports/TOMB-1_iter1_audit.md`
  (one report covering both iterations) + evidence scripts under `qa_qc/reports/`.
- The CA repo (`C:\Git\Corpus Architect`) is read-only context.

**Roster:** coder Qwen3.8 Flash / QAQC MiniMax M3.1 Flash / auditor you,
DeepSeek V4.1 Flash — three families; the architect (Qwen4 Max) shares the
coder's family, which is why this gate is not absorbed.

---

## 2. Inputs

**Task:** the request tombstone per CA CONTRACT §9a — the harvester keeps open
request ids and NOTHING else about the request; forgets on clear. Two-column
`request_tombstones` table (schema v11), three CLI levers
(`--open-request`/`--clear-request`/`--list-requests`), CA-pattern id validation
pre-work, idempotent open/clear, lock-guarded writes, read-only list, harvest
path untouched, `0.9.0-tomb1`, 15 forced pins, README block, 33 new tests.

**Contracts:** `handoffs/TOMB-1_coder_handoff.md` (T1–T10) and
`handoffs/TOMB-1_coder_handoff_iter2.md` (F1 verbatim + extended carve-out).

**Reports:** coder `qa_qc/reports/TOMB-1_iter1_coder.md` (DONE, 1 deviation
flagged) and `..._iter2_coder.md` (DONE, FLAG-1 raised); QAQC
`..._iter1_qa.md` (**FAIL**: F1 only; T1–T10 all MET; dispositions ACCEPT) and
`..._iter2_qa.md` (**PASS**: F1 closed, reconstruction-proven minimal scope).

**Changed files:** `git diff 1433e05 -- gemma_dataset_harvester.py README.md
tests/` (11 files: module +236, README +17, 9 test files — 15 literal pins +
the r15 set element + the two F1 prose blocks) + new
`tests/test_request_tombstone.py` (33 tests). The handoff diffs are the
architect's issue commits.

**Architect adjudications on record (do not re-litigate; flag with evidence if
you disagree):**
- r15 table-set pin ACCEPTED (forced by T1; issuer §4 wording gap recorded).
- Concurrent-writer probe ACCEPTED (pre-v11: bounded busy-timeout, no
  corruption; already-v11: clean read; identical to `--list-deadletters`).
- FLAG-1 ACCEPTED: `defer_source:14/:476` "(schema v10)" introduction tags +
  version-relative claims are true as written; r16 version-map history stays.
- F1 FAIL upheld in iteration 1 ("canonical docs must be true"); the two
  sentences reworded and verified true clause-by-clause in iteration 2.

---

## 3. Review dimensions (weigh in this order)

1. **The ownership invariant.** Is §9a enforced structurally (exactly two
   columns; no request facet can land in the harvester) and operationally
   (clear forgets; nothing else touches the table)? Does the harvest path's
   non-coupling hold by construction, not just by test?
2. **Migration and state safety.** v10→v11 additive migration on populated
   DBs (QAQC built a genuine base-module fixture): byte-preservation,
   idempotency, the locked/unlocked lever semantics, and the concurrent-writer
   behavior (bounded busy-timeout; the first lock-bypassing DB opener — judge
   the precedent argument).
3. **Prose-truth rulings.** F1's two sentences now true; FLAG-1's introduction
   tags true; **the new QAQC flag to rule on:** `test_defer_source.py:490-492`
   "bumps to v10" over the absolute `== 11` pin at :510 — QAQC classified it
   migration-step history prose (never moved at any prior bump, unlike F1's
   lines; R-13 D1/r5/r8 floor-pin convention). Rule: history prose (accept) or
   stale present-tense claim (material → REQUIRED-CHANGE). Also the
   completeness-only flags: near2:219-221 enumeration stops at v10; r16
   version map omits tomb1.
4. **CLI/operator coherence.** Lever family consistency with
   `--recover`/`--list-deadletters` (exit codes, lock mode, logging style,
   pre-work validation window); the trailing-newline id acceptance (Python `$`
   semantics; CA's validator accepts identically — mirror or tighten? owner
   call); malformed-id traceback surfacing (established pre-work ValueError
   window).
5. **Test adequacy.** 33 tests: migration fresh/populated, two-column pin,
   idempotency, malformed rejection (no DB file), lock matrix, subprocess
   end-to-end, help; falsification 32/1 at base (the 1 = the deliberate T6
   no-change guard); QAQC 5/5 mutations. Any load-bearing surface unpinned?
6. **Coherence for the next tasks.** EXEC-1 (test-execution verifier) and the
   CA CLI-wrapper loop inherit this surface: does the tombstone give the CA a
   firm open/clear contract? Any decision here that pre-judges EXEC-1?

---

## 4. Verdict rules

REJECT only for material problems: an invariant weakened, a false canonical
sentence (per your prose ruling), a migration/atomicity defect, an ungoverned
state surface, a load-bearing test gap. Numbered, acceptance-testable
REQUIRED-CHANGES. Taste/completeness → SUGGESTIONS with an owner. APPROVE means
the task is done to audit standard and may be marked DONE.

---

## 5. Return contract

Write `qa_qc/reports/TOMB-1_iter1_audit.md`; end it and your chat reply with
the identical block:

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: 1433e05
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter1_audit.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  T1 .. T10         MET | UNMET — <one-line evidence each>
  F1                CLOSED | OPEN — <evidence>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: architect | future task | owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
