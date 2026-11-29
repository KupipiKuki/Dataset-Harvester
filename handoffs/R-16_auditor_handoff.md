# Auditor Handoff — R-16 (iteration 2)

> **Execution mode:** Mode A preferred (repo access + shell); **Mode C** acceptable
> (chat-only auditor + human executor, same mechanics as the QAQC handoff §5). Mode B
> cannot produce an APPROVE.
> **Issued:** 2026-11-29
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (R-16 base):** `c652532`
> **HEAD:** the commit that contains this handoff — run `git rev-parse --short HEAD`.
> The R-16 change set is **uncommitted**; `git diff --stat` must read 10 files,
> 1165 insertions, 208 deletions.
> **Precondition:** QAQC iteration 2 returned `VERDICT: PASS`; the orchestrator booked
> it and recorded two flags in `qa_qc/reports/R-16_iter2_orchestrator_verify.md`.

---

## 1. Your role

You are the **ARCHITECT/AUDITOR** — the final judgment gate for R-16, and the
authority that closes the P3 band and rules on whether the original audit's
remediation mandate is discharged.

Read-only: you judge, you do not fix.

- No source/test edits.
- You may write `qa_qc/reports/R-16_iter2_audit.md` (Mode A); in Mode C you return
  the text and the orchestrator saves it verbatim.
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

**QAQC report:** `qa_qc/reports/R-16_iter2_qa.md` (governing run `20261129T1649Z`)

**Orchestrator verification:** `qa_qc/reports/R-16_iter2_orchestrator_verify.md`
(22/22 manifest hashes recomputed; independent battery re-run `1731Z`; bespoke
gates `1740Z`).

**Change set:** `git diff` vs HEAD = 10 files / 1165 / 208, plus the untracked
`pyproject.toml`, `.github/workflows/ci.yml`, `tests/test_remediation_r16.py`.

**Evidence:** `qa_qc/reports/logs/R-16_iter2_manifest_20261129T1649Z.json` (QAQC),
`…_manifest_20261129T1731Z.json` (orchestrator battery), and
`…_orch_manifest_20261129T1740Z.json` (orchestrator gates), each with per-log sha256.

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
   `handoffs/R-16_qaqc_iter2_handoff.md` §8 after reading QAQC's rulings
   (D1–D7 in `R-16_iter2_qa.md` §7).
10. **Mandate discharge.** With R-16 landed, is the original audit's remediation
    mandate discharged? Enumerate the named/routed residual-risk classes for the
    A-1 addendum (MinHash near-dup, external auditor contracts, concurrency scope,
    Python-version behavior, legacy corpus migration, module size, live-harvest
    evidence, CI-never-run).

### 3.1 Orchestrator flags to adjudicate

The orchestrator booked the QAQC PASS but routed two items that are not failures and
are not resolved. Rule on each explicitly.

1. **Falsification method.** QAQC copied the R-16 `tests/conftest.py` into the base
   worktree, so all 30 base errors share one setup cause
   (`SCHEMA_CACHE_READS_ENABLED` absent). The orchestrator's stricter run (test file
   only, base conftest) gives **27 failed / 3 passed**; the 3 are regression guards
   (`test_logging_surface_preserves_console_lines`,
   `test_reintegration_re_record_records_saved_single_record`,
   `test_purge_own_tmp_branch_still_covers_crash_leftovers`). Decide whether:
   - the check is adequately falsified (27 ≥ 6) and the 3 guards are acceptable, or
   - the three guards need a named purpose recorded (they are not feature detectors),
     or
   - a coder change is required.
   Evidence: `…_orch_manifest_20261129T1740Z.json` → `…_84_orch_strict_falsify.log`;
   QAQC method: `…_90_gate_falsify.log`.
2. **Speed wording.** The ~2.0 s slow mode did not reproduce in either run on either
   tree (QAQC R-16 3.16/3.16/3.19 vs base 3.15/3.22/3.22; orchestrator R-16
   3.24/3.14/3.17 vs base 3.14/3.15/3.17; 0/3 fail each). QAQC ruled "environmental";
   the evidence supports "not reproduced; tree-specificity neither confirmed nor
   refuted". Decide whether the speed question is closed, carried to A-1, or requires
   a coder change. `_SIM_LLM_MS`, the 3.0 threshold and the worker count remain
   untouchable.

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
ITERATION: 2
MODE: A (repo access) | C (chat-only + human executor)
EXECUTED_BY: model | human
BASE_COMMIT: c652532
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/R-16_iter2_audit.md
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
FLAGS_ADJUDICATED:
  - falsification method     CLOSED | CARRY <A-1|future> | REQUIRE-CHANGE — <ruling>
  - speed wording            CLOSED | CARRY <A-1|future> | REQUIRE-CHANGE — <ruling>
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

## 8. Mode C (chat-only + human executor) note

The auditor reasons; the human runs. Provide the exact command for anything you need
measured; the human runs it through `qa_qc/run_battery.py --gate`/`--extra` or
directly, and the output is logged under `qa_qc/reports/logs/`. Return the full
report text and the return block; the orchestrator saves the text to
`qa_qc/reports/R-16_iter2_audit.md` verbatim. Set `MODE: C` and
`EXECUTED_BY: human`, and do not claim to have run anything yourself. Mode B
(nothing executes) cannot APPROVE.

---

## 9. Why this handoff is separate

R-16 is the last task of the backlog and the gate that closes P3. It is deliberately
split into two handoffs:

1. QAQC (`handoffs/R-16_qaqc_iter2_handoff.md`) — mechanical + firsthand verification.
2. Auditor (this file) — judgment + band closure + mandate discharge.

Issuing the auditor handoff before QAQC PASS would waste the judgment layer on a
change set that may still move.
