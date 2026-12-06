# Coder Handoff — `KAGGLE-1` (iteration 2)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-06 by the orchestrator (auditor role)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `31c21df`
> **Working tree at issue:** DIRTY — the iteration-1 implementation is still in
> place (uncommitted): `gemma_dataset_harvester.py` modified,
> `tests/test_kaggle_source.py` staged-added. **Do not revert it.** Iteration 2
> extends it; it is not a fresh start.

---

## 1. Your role

You are the **CODER**, iteration 2. Iteration 1 was **auditor REJECT** for one
missing negative test (below). The QAQC pass otherwise **PASSED** every
acceptance criterion — so do not rework the design. Close exactly the one item.

- Do not weaken, delete, skip, or xfail existing tests.
- Do not commit. Leave the tree dirty.
- UTF-8/LF only (CR = 0); leave `tests/test_remediation_p0p1_iter4.py` untouched.

---

## 2. Prior-iteration item (verbatim from `qa_qc/reports/KAGGLE-1_iter1_audit.md` §9)

> REQUIRED-CHANGES:
> ```
>   1. Add a test that harvests via a CUSTOM (non-HF) source and asserts the
>      resulting plan item's `provider` equals that source's provider id (e.g.
>      'kaggle'), so that hard-coding `provider='huggingface'` at gh:6432 fails
>      the suite. Acceptance: with the M6 mutation (provider hard-coded), the new
>      test fails; on the unmutated tree the full suite passes.
> ```

**Evidence and reasoning (auditor §2, §7.1):**
- `gemma_dataset_harvester.py:6432` builds `_HarvestPlanItem(..., provider=source.provider)`.
- `tests/test_kaggle_source.py:319` (`test_plan_items_record_source_provider_during_harvest`)
  exercises only the **default** HF source, whose provider is already
  `"huggingface"`, so hard-coding `provider='huggingface'` is invisible.
- Auditor mutation M6 (`provider=source.provider` → `provider='huggingface'`) →
  **18 passed**. Undetected.
- The custom-source test (`test_custom_source_replaces_all_three_responsibilities`)
  asserts DB status but **not** the plan item's provider.
- Why it matters: KAGGLE-2 reads `item.provider` to write provider-qualified
  provenance; a regression would silently label foreign rows `huggingface`.

---

## 3. What to do (minimal)

Add **one** test (to `tests/test_kaggle_source.py`) that:
1. Harvests a category through `harvest_category(..., source=<custom source>)`
   where the custom source's `provider` is a non-default value (e.g. `"kaggle"`).
2. Captures the plan items (e.g. by monkeypatching `gh._HarvestPlanItem` with a
   recording subclass, as the existing test does) **and** asserts that every
   captured provider equals the custom source's provider id (`"kaggle"`), not
   `"huggingface"`.

Keep it consistent with the existing file's helpers (`_harvest`, `_rows`,
`_DS`, `CODE_A`) and style. Do **not** modify production code — the code at
`gh:6432` is already correct; this is a test-coverage change only.

Also: while you are here, make sure the custom-source test does not regress;
run the full file.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"
```

Expected: **857 passed, 1 skipped** (856 + your 1 new test), 0 failed;
pyflakes exit 0; probe sentinel exit 0; tree audit PASS; EOL CR = 0.

**Falsification you must perform and report:** in a scratch copy, change
`gh:6432` to `provider='huggingface'` (the M6 mutation) and run
`tests/test_kaggle_source.py` — your new test (and only the intended one(s))
must **fail**. Then restore the scratch copy; the repo file is unchanged.

---

## 5. Return contract

Append to `qa_qc/reports/KAGGLE-1_coder_notes.md` (do not rewrite the
iteration-1 sections; add an "Iteration 2" section) and end your chat reply with:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_coder_notes.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 "custom-source plan-item provider pinned (M6 now caught)"  MET | UNMET — <evidence>
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1)  CLOSED | OPEN | PARTIAL — <evidence>
FILES_CHANGED:
  - tests/test_kaggle_source.py — <what was added>
TESTS_ADDED: 1  # tests/test_kaggle_source.py::<test id>
FALSIFICATION:
  - M6 (provider hard-coded) → <failing test ids / pass count>
APPROACH:
  <2-4 sentences>
DEVIATIONS: NONE | <...>
RISKS_FOR_AUDITOR:
  - <...>
UNVERIFIED:
  - <...>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

---

## 6. Fences

- Change **only** `tests/test_kaggle_source.py` (plus your report). No production
  code change — if you believe one is needed, stop and return NEEDS-DECISION.
- Do not touch `tests/conftest.py`, `tests/test_remediation_p0p1_iter4.py`,
  configs, docs, or other tests.
- No commits, no stash, no checkout, no live network.
- Scratch copies under `C:\Users\jmc53\AppData\Local\Temp\opencode\`.
