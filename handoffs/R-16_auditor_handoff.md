# Auditor Handoff — R-16 (iteration 1)

> **Execution mode:** Mode A preferred (repo access + shell). If chat-only, see §9.
> **Issued:** 2026-11-28 — **do not execute until QAQC returns `VERDICT: PASS`.**
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `c652532`
> **Working tree:** DIRTY — the R-16 change set (see the QAQC handoff §3).
> **Precondition:** `handoffs/R-16_qaqc_handoff.md` executed and PASSED.

---

## 1. Your role

You are the **ARCHITECT/AUDITOR** — the final judgment gate for R-16, and the
authority that closes the P3 band and rules on whether the original audit's
remediation mandate is discharged.

Read-only: you judge, you do not fix.

- No source/test edits.
- You may write `qa_qc/reports/R-16_iter1_audit.md`.
- Use `git diff`, re-run the battery, and read the code yourself.

---

## 2. Inputs

**Task row (verbatim):**

> R-16 | **P3** | Repo baseline: `git init`, `.gitignore`, `pyproject.toml` with
> tested dependency ranges, GitHub Actions CI (pytest + pyflakes, py 3.11/3.13),
> `logging` migration, `ensure_ascii=False`, run lockfile, quarantine rotation |
> L-1–L-5, L-8, Opt-9/10 | 1.5 dd

**Acceptance criteria (verbatim):**

> CI green on push; no `print()` in library code; concurrent-run second instance
> exits with clear message

**Binding brief:** `REMEDIATION_PLAN.md` §3 R-16 and the carried lists in
`qa_qc/cycle_log.md` (R-6, R-8, R-10, R-11, R-12, R-13, R-14, R-15).

**QAQC report:** `qa_qc/reports/R-16_iter1_qa.md`

**Change set:** `git diff c652532` plus the three untracked files
(`pyproject.toml`, `.github/workflows/ci.yml`, `tests/test_remediation_r16.py`).

**Prior context:** `qa_qc/cycle_log.md` (R-10 through R-15 are the immediate
neighbours; R-6/R-9 define the patterns R-16 extends).

---

## 3. Rulings requested

Rule each explicitly; do not leave one unanswered.

1. **Lockfile semantics.** Held → exit 2 with one clear line, no work; release on
   all exit paths; 7-day stale auto-replace; `--unlock` force-clear; `--revise`
   shares the lock. Is the posture correct for a single-operator local tool?
2. **Logging migration.** Console surface preserved; zero `print()` in library
   code; bounded exception text newline-sanitized on console **and** manifest. Is
   the sanitization sufficient against crafted server bodies?
3. **`ensure_ascii=False` pairing.** The change must be atomic with the
   newline-exact readers (R-10's landmine: U+2028/U+0085/U+2029 otherwise split
   records). Verify no reader was missed and no record-corruption path remains.
4. **Recovery CLI safety.** `--recover` / `--clear-schema-cache` /
   `--no-schema-cache` / `--list-deadletters`: idempotent, staging-preserving,
   lock-aware, scoped. Any path that destroys provenance or staging?
5. **Purge-flag vs scan scalars.** `version_bump_purged_to_zero` gated on pre-purge
   staging existence and cleared on a positive reintegration re-record;
   `rows_scanned` / `truncated` persist. Is the distinction coherent and documented?
6. **CI design.** Matrix 3.11/3.13/3.14; both freshness worlds; probe sentinel;
   coverage gate ≥85%; best-of-3 speed leg; no network. Is it honest about what it
   can and cannot prove offline? Is the sentinel wired to the correct exit mode?
7. **Dependency ranges.** `huggingface_hub>=0.23.0,<2.0.0` (dual-range with tested
   fallbacks); `datasets>=2.19.0`; Python `>=3.11`. Are the ranges defensible and
   are the fallbacks real?
8. **Module split.** The module is **5,810 lines**. Accept a recorded plan/deferral,
   require a split, or accept the monolith with rationale. (R-6 audit item (d).)
9. **Open disposition items.** Rule on the seven items in
   `handoffs/R-16_qaqc_handoff.md` §6 after reading QAQC's rulings.
10. **Mandate discharge.** With R-16 landed, is the original audit's remediation
    mandate discharged? Enumerate the named/routed residual-risk classes for the
    A-1 addendum (MinHash near-dup, external auditor contracts, concurrency scope,
    Python-version behavior, legacy corpus migration, module size, live-harvest
    evidence, CI-never-run).

---

## 4. Review dimensions (in order)

1. **Root cause vs symptom** — do the ops items fix the operational defect class
   (silent corruption, concurrent-run collision, unrecoverable dead letters), or
   only the tested inputs?
2. **Data-integrity invariants** — staging, compaction, provenance, splits, license
   audit trail, revision queue. Strengthened or weakened?
3. **Architectural coherence** — consistent with R-9's manifest contract, R-13's
   cache, R-14's seams, R-15's two-world battery. Does it corner A-1 or any future
   work?
4. **New risk surface** — lockfile races, `--unlock` misuse, log injection, temp
   sweep deleting live files, cache-bypass semantics, dependency ceiling.
5. **Test adequacy** — do the 30 tests pin invariants (not just happy paths)?
   Negative cases for lock contention, stale lock, corrupt temp, unicode separators?
6. **Craft** — README truthfulness, docstrings, naming, the module's organization.

---

## 5. Verdict rules

**REJECT** only for material problems: a false canonical claim, an invariant
weakening, a destructive recovery path, a missed reader in the `ensure_ascii`
change, or a CI design that would give false confidence.

Every rejection must list concrete, acceptance-testable **REQUIRED-CHANGES**.

Do not reject for taste; record those as SUGGESTIONS routed to A-1 or a named
future task.

---

## 6. Return contract

Write `qa_qc/reports/R-16_iter1_audit.md` using the skeleton in
`handoffs/README.md` §7.6, append this block to it, and paste the same block in
your chat reply:

```
=== HANDOFF RETURN ===
TASK: R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access) | B (chat-only)
BASE_COMMIT: c652532
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/R-16_iter1_audit.md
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
  C1 "CI green on push"                     MET | UNMET — <evidence>
  C2 "no print() in library code"           MET | UNMET — <evidence>
  C3 "concurrent second instance exits with
      a clear message"                      MET | UNMET — <evidence>
RULINGS:            # one line per §3 item, 1-10
  - 1 lockfile semantics     ACCEPT | REQUIRE-CHANGE — <one-line ruling>
  - 2 logging migration      ACCEPT | REQUIRE-CHANGE — <ruling>
  - 3 ensure_ascii pairing   ACCEPT | REQUIRE-CHANGE — <ruling>
  - 4 recovery CLI safety    ACCEPT | REQUIRE-CHANGE — <ruling>
  - 5 purge-flag vs scalars  ACCEPT | REQUIRE-CHANGE — <ruling>
  - 6 CI design              ACCEPT | REQUIRE-CHANGE — <ruling>
  - 7 dependency ranges      ACCEPT | REQUIRE-CHANGE — <ruling>
  - 8 module split           ACCEPT | REQUIRE-CHANGE — <ruling>
  - 9 disposition items      ACCEPT | REQUIRE-CHANGE — <ruling>
  - 10 mandate discharge     ACCEPT | REQUIRE-CHANGE — <ruling>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: A-1 | R-16 | future>
BAND_CLOSURE:
  - P3 status: <closed | not closed>
  - mandate discharged: <yes | no>
  - residual-risk classes for A-1: <list>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Rules: report observed values; `REJECT` requires at least one
`REQUIRED-CHANGES` entry; taste-only items go under `SUGGESTIONS` with an owner.
Do not leave any `RULINGS` line unanswered.

---

## 7. Fences

- No source/test edits.
- Do not rewrite the QAQC report or historical evidence.
- Do not commit.
- The taxonomy stays frozen at 11 statuses; `TRUNCATED` remains a `schema_json`
  signal.

---

## 8. Mode B (chat-only) note

Set `MODE: B` and `REPORT_PATH: NONE`, use the same `=== HANDOFF RETURN ===` block,
and list anything you could not inspect under `UNVERIFIED`. The orchestrator will
run the battery and reconcile; its run is authoritative.

---

## 9. Why this handoff is separate

R-16 is the last task of the backlog and the gate that closes P3. It is deliberately
split into two handoffs:

1. QAQC (`handoffs/R-16_qaqc_handoff.md`) — mechanical + firsthand verification.
2. Auditor (this file) — judgment + band closure + mandate discharge.

Issuing the auditor handoff before QAQC PASS would waste the judgment layer on a
change set that may still move.
