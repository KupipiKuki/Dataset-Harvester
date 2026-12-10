# Coder Handoff — `KAGGLE-3` (iteration 2)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-07 by the orchestrator (auditor role)
> **Repo:** `C:\Git\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `ef1dfbc`
> **Working tree:** DIRTY — iteration-1 implementation is in place
> (`gemma_dataset_harvester.py` modified; `tests/test_cross_provider_dedup.py`,
> `handoffs/KAGGLE-3_coder_handoff.md`, `qa_qc/reports/KAGGLE-3_coder_notes.md`
> untracked). **Do not revert it.** Iteration 2 changes one thing.

---

## 1. Your role

You are the **CODER**, iteration 2. Iteration 1 was **auditor REJECT** for one
semantic defect in the new `duplicate_sources` counter. Everything else in
iteration 1 was verified sound (933 passed / 1 skipped; D1 byte-identity vs
`ef1dfbc`; D2/D3/D4/D5/D6 all held; D4's split-integrity test independently
read and confirmed non-vacuous). Do not rework anything except the item below.

---

## 2. Reject item (verbatim from the auditor)

> **REQUIRED-CHANGE 1.** `duplicate_sources` must count **rows that did NOT
> enter the corpus** only. Remove the increment at the global-claim branch
> (`gemma_dataset_harvester.py:7727`), because on that branch the row IS staged
> (`pending_records.append`, `saved_count += 1`, `train_rows`/`eval_rows`
> incremented at gh:7735-7741). Counting it makes `sum(duplicate_sources)`
> include rows that WERE added, so it cannot be used as a "unique yield"
> measure — the task's stated purpose. After the change:
> `sum(duplicate_sources) == duplicates_skipped` exactly (same-scan repeats +
> presence hits are the only skip branches).
>
> Acceptance: a test proves `sum(summary["duplicate_sources"]) ==
> summary["duplicates_skipped"]` on a fixture where the claim branch fires
> (cross-category owned content staged into this category), AND that test fails
> if the gh:7727 increment is restored.

---

## 3. Why (evidence)

- Task purpose (plan, verbatim): *"Compare targets across providers so a Kaggle
  mirror cannot inflate corpus yield."* The pilot number must be *rows not
  added*.
- The claim branch (gh:7708-7729) stages the row: `pending_records.append(rec)`,
  `handled_shas.add`, `train_rows`/`eval_rows`, `saved_count += 1`.
- Your own FLAGS named this: "sum(duplicate_sources) == duplicates_skipped +
  claim_hits, not duplicates_skipped alone."
- Keep the attribution at the **same-scan** (gh:7659) and **presence**
  (gh:7676) branches — both are true skips.

## 4. Scope

- Change **only** the `duplicate_sources` composition (remove the gh:7727
  increment) and update the comment there to say why the branch is NOT
  attributed (staged, not skipped — so `duplicate_sources` stays a skip count).
- Add/adjust **one test** pinning `sum(duplicate_sources) == duplicates_skipped`
  with the claim branch exercised; it must fail if the increment is restored.
- Update `qa_qc/reports/KAGGLE-3_coder_notes.md` §4.3 (composition) to the new
  invariant. Do not rewrite other sections.
- Do **not** change `duplicate_of_provider` (per-dataset Kaggle tally): that
  tally is read from the reader dataset's own rows and is correct as-is; leave
  it.

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "tests/test_cross_provider_dedup.py,handoffs/,qa_qc/reports/"
```

Expected: **933 passed / 1 skipped** (or 934 if you add a separate test),
0 failed; pyflakes 0; probe sentinel exit 0; tree audit PASS; CR=0.
(Note the corrected `tree_audit` form: an untracked new test file must be in
`--allow-untracked`, not `--expect` — your iteration-1 flag was right.)

Prove the falsification: in a scratch copy, restore the gh:7727 increment and
show the new/updated test fails; remove it again and show the suite passes.

---

## 6. Return contract

Append an "Iteration 2" section to `qa_qc/reports/KAGGLE-3_coder_notes.md`.
End both it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 "duplicate_sources counts skips only"  MET | UNMET — <evidence>
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1)  CLOSED | OPEN | PARTIAL — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<ids>
FALSIFICATION:
  - restore gh:7727 increment → <failing test ids>
APPROACH:
  <2-3 sentences>
DEVIATIONS: NONE | <...>
RISKS_FOR_AUDITOR:
  - <...>
UNVERIFIED:
  - <...>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 7. Fences

- Change only `duplicate_sources` composition + one test + the notes §4.3.
- Do not touch `duplicate_of_provider`, dedup behaviour, counters'
  `duplicates_skipped`/`cross_category_duplicates` semantics, HF ids, ledgers,
  schema, or the status taxonomy.
- Tests stay offline. Do not touch `tests/conftest.py` or
  `tests/test_remediation_p0p1_iter4.py`.
- No commit/stash/checkout. Scratch under
  `C:\Users\jmc53\AppData\Local\Temp\opencode\`.
