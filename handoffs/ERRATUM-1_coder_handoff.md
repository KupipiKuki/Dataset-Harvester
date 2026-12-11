# Coder Handoff — `ERRATUM-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `4917f48`
> **Working tree at issue:** CLEAN

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: a docs-only erratum to the
2026-12-10 independent-audit handoff, plus a superseded banner on the root state
handoff. You do not verify your own work — an independent QAQC pass follows.

Rules:

- Read this handoff and the linked architect review **before** editing.
- Scope discipline: change only the two declared documents. No drive-by edits.
- Do not weaken, delete, or skip existing tests or probe assertions.
- No new dependencies. No source, test, probe, config, or workflow changes.
- Do not commit. Leave the tree dirty for verification.
- Do not edit `qa_qc/cycle_log.md` or other roles' reports. Your own report goes
  to `qa_qc/reports/ERRATUM-1_iter1_coder.md`.
- Every new/modified text file: UTF-8, LF only (CR = 0).

---

## 2. Objective

**Task:** correct the findings F-1, F-2, F-3 and the F-4 observations from the
architect review of `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`, so the handoff is
fit to serve as the audit basis for a context-free reader.

**Linked findings (binding input):**
`qa_qc/reports/HANDOFF-2026-12-10_architect_review.md` — read it in full. It is
READ-ONLY input; do not edit it.

**Acceptance criteria (verbatim — every one needs named evidence in your report):**

> **A1 (F-1).** In `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` §5.4 item 1, the AST
> rewrite of `test_module_has_no_kaggle_import_text` is attributed to **KAGGLE-2
> (deviation D2, commit `ef1dfbc`)**, not R14-FLAKE-1. The corrected text states
> that R14-FLAKE-1 (`41043e0`) touched only `tests/test_remediation_r14.py`. The
> existing justification (the substring ban became impossible once a guarded
> import was mandated; recorded, ratified) is preserved.
>
> **A2 (F-2).** §5.4 item 4 no longer asserts the unverifiable "officer audit"
> typo/correction event (no artifact exists anywhere in the repo). It keeps the
> documented fact: the KAGGLE-3 auditor pass was performed inline and recorded in
> the cycle-log entry rather than as a separate file (cycle log, KAGGLE-3 entry,
> final Evidence parenthetical).
>
> **A3 (F-3).** The §8.3 "Kaggle value uncertain" row no longer presents "low
> value, keep for option" as an owner judgement. It is reclassified as the
> issuing agent's assessment, states explicitly that **no owner ruling is
> recorded**, and cites the recorded facts: the 2026-12-07 live survey (Kaggle
> carries no prose/SE/PM/documentation corpora; cycle-log DESIGN RECORD
> 2026-12-07) and the 2026-12-08 pinned-read smoke (50 records, zero content-hash
> overlap with the HF smoke — real unique yield; commit `53ca89b`,
> `live/LIVE_RUN_NOTES.md`).
>
> **A4 (F-4.2).** The §8.3 "Single-copy ops tooling" row is corrected: the ops
> repo now exists locally AND on GitHub (`origin/master` in sync, verified
> 2026-12-10). The residual risk is stated precisely: one git lineage, no
> independent backup beyond GitHub; the private/internal corpus policy governs
> where further copies may go.
>
> **A5 (F-4.4).** The §8.1 "Test execution placement" bullet gains an attributed
> architect note (dated 2026-12-11, clearly NOT an owner decision): executing
> `unit_tests` is a deterministic check and therefore belongs in the harvester as
> a verifier under the division-of-judgement table (Corpus-Architect
> `docs/CONTRACT.md` §3); criteria selection and pass-rate interpretation stay
> with the Corpus Architect; executing untrusted harvested code introduces a
> **sandboxing requirement** that must be in the task design.
>
> **A6 (F-4.3).** The handoff surfaces the known biology eval-coverage
> constraint (new risk-table row or a short §8.4): 508 rows (500 biology, 8
> python) share an empty canonical key and all materialize in `train`; evaluation
> coverage must be checked when building the next generation. Cite
> `qa_qc/reports/OUTSTANDING_ITEMS_2026-12-05.md` §3.
>
> **A7.** A dated **"Errata (2026-12-11)"** section at the end of the handoff
> lists each correction (mapping to A1–A6 and findings F-1…F-4) and cites
> `qa_qc/reports/HANDOFF-2026-12-10_architect_review.md` as the authority. A
> one-line pointer near the top (after the header block, before §0) tells a fresh
> reader the errata exist. The original text remains recoverable from git history
> (`1ba06fe`); do not rewrite history.
>
> **A8.** Root `PROJECT_STATE_HANDOFF.md`: insert a superseded banner immediately
> after the title line and before the December 5 closeout paragraph, marking the
> document historical and pointing to `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`
> (with its 2026-12-11 errata) as the current state record. **No other line of
> the root document changes.**
>
> **A9.** Scope: exactly two modified files —
> `docs/PROJECT_STATE_HANDOFF_2026-12-10.md` and `PROJECT_STATE_HANDOFF.md` —
> plus your new report. Every other tracked file is content-identical to
> `4917f48`. CR = 0 in both modified files.
>
> **A10.** Battery unchanged (docs-only task; the battery proves corpus
> neutrality): pytest **990 passed, 1 skipped**; pyflakes exit 0; probe sentinel
> 0/13, exit 0.
>
> **A11.** Truthfulness: every corrected statement must be verified by you
> against repo evidence BEFORE writing it (commands/paths cited in your report).
> Introduce no new unsourced claims and no new owner decisions. Where a fact is
> an assessment rather than a record, label it as such.

---

## 3. Binding context

- The architect review (`qa_qc/reports/HANDOFF-2026-12-10_architect_review.md`)
  contains the verified evidence for every finding: commit stats for `41043e0`
  and `ef1dfbc`, the `git grep officer` result, the release hash re-verification,
  and the ops sync check. Re-run the cheap ones yourself; do not trust the review
  blindly either.
- Cycle-log anchors (line numbers at base `4917f48`; cite by content, not line):
  R14-FLAKE-1 "**Files:** `tests/test_remediation_r14.py` only (+78/-31)";
  KAGGLE-2 "**D2 — `test_module_has_no_kaggle_import_text` rewritten (same id)**";
  KAGGLE-3 final Evidence parenthetical "(The auditor pass for KAGGLE-3 was
  performed inline …)".
- Repo convention: canonical docs must be true; corrections to state documents
  are dated and attributed (precedent: the December 5 closeout banner on the root
  handoff). Historical evidence under `qa_qc/reports/` is never rewritten.
- The handoff being corrected was issued by an agent that doubled as
  orchestrator/auditor; the errata restore its fitness as an independent audit
  basis. Tone: factual, minimal, no editorializing.

---

## 4. Current state

- Expected files to change: `docs/PROJECT_STATE_HANDOFF_2026-12-10.md`,
  `PROJECT_STATE_HANDOFF.md` (banner only).
- New file: `qa_qc/reports/ERRATUM-1_iter1_coder.md` (your report).
- Files that must remain byte-identical: everything else tracked at `4917f48`
  (especially `gemma_dataset_harvester.py`, `tests/`, `qa_qc/probe_findings.py`,
  `qa_qc/cycle_log.md`, `categories.yaml`, `configs/`, the architect review).
- Probe mapping: none (no code change). Expected probe state: 0/13, sentinel
  exit 0, default exit 1.
- Falsification: N/A — no tests are added or changed. The QAQC gate verifies each
  corrected claim against repo evidence instead.

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
git status --porcelain
git diff --stat 4917f48
```

Expected: 990 passed / 1 skipped; pyflakes exit 0; sentinel 0/13 exit 0; default
probes 0/13 exit 1; scope = the two declared documents (+ your untracked report).

Also verify:

- EOL: CR = 0 in both modified files (byte scan, not eyeballing).
- Per-criterion evidence: for A1–A6 and A8, cite the command output, file, or
  cycle-log text you verified against. A bare "verified" is not evidence.

---

## 6. Return contract

Leave the tree dirty (no commit). Write `qa_qc/reports/ERRATUM-1_iter1_coder.md`
and end both it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: ERRATUM-1 — docs errata F-1..F-4 + superseded banner
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 4917f48
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/ERRATUM-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
  coverage:         N/A (docs-only)
CRITERIA:
  A1 .. A11         MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: 0 (docs-only task)
APPROACH:
  <3-6 sentences: finding -> correction mapping>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Rules: report observed values, not expected ones; `NOT RUN` needs a one-line
reason; `BLOCKED`/`NEEDS-DECISION` must say what decision is required.

---

## 7. Definition of done

- Every acceptance criterion A1–A11 is met with named evidence.
- The battery is green and unchanged (990/1, pyflakes 0, sentinel 0/13).
- No out-of-scope file is touched; CR = 0 in both modified files.
- The corrected handoff contains no false sentence and no unsourced owner claim.
