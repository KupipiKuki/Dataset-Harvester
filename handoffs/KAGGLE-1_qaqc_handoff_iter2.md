# QAQC Handoff — `KAGGLE-1` (iteration 2)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-06 by the orchestrator
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `31c21df`
> **Working tree:** DIRTY — iteration 1 implementation plus the iteration-2 test
> (all uncommitted): `gemma_dataset_harvester.py` modified,
> `tests/test_kaggle_source.py` added/amended; evidence under `handoffs/`,
> `qa_qc/reports/`.

---

## 1. Your role

You are **QAQC**, iteration 2. **You passed iteration 1 on every criterion
A1–A5** (`qa_qc/reports/KAGGLE-1_iter1_qa.md`); the auditor then REJECTed for one
missing negative test, and the coder added exactly that one test. Your scope this
iteration is the **delta**, plus a regression re-run. Do not re-litigate A1–A5.

- Do not modify source or tests. Evidence only under `qa_qc/reports/`.
- FAIL with specifics if the delta does not close the reject item.

---

## 2. Reject item (verbatim, `qa_qc/reports/KAGGLE-1_iter1_audit.md` §9)

> 1. Add a test that harvests via a CUSTOM (non-HF) source and asserts the
>    resulting plan item's `provider` equals that source's provider id (e.g.
>    'kaggle'), so that hard-coding `provider='huggingface'` at gh:6432 fails
>    the suite. Acceptance: with the M6 mutation (provider hard-coded), the new
>    test fails; on the unmutated tree the full suite passes.

---

## 3. Coder's iteration-2 report (verbatim)

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: 31c21df
TREE_AT_RETURN: 2 modified, 21 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_coder_notes.md
BATTERY:
  pytest:           PASS 857 passed, 1 skipped (exit 0)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  scope:            CLEAN (tree_audit PASS: 2 tracked-mod = declared files, 21 untracked allowed)
  byte-identity:    CLEAN (598 checked, only the 2 declared files differ)
  eol:              CLEAN (23 text files, CR=0; test file CR count = 0)
CRITERIA:
  C1 "custom-source provider pinned (M6 caught)" — MET: new test
     tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
     asserts all captured plan items have provider == "kaggle" (lines 387-390);
     under M6 in scratch copy it fails with AssertionError ['huggingface'] while
     the other 18 pass; unmutated repo suite 857 passed / 1 skipped
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1: custom-source provider test) — CLOSED
    (test added + M6 falsification failed exactly on it)
FILES_CHANGED:
  - tests/test_kaggle_source.py — added 1 test
TESTS_ADDED: 1 # tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
FALSIFICATION:
  - M6 (provider='huggingface' hard-coded at gh:6432 in scratch copy):
    FAILED tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
    (AssertionError: ['huggingface']); 1 failed, 18 passed. Only the new test fails.
APPROACH: One test mirroring the existing recording-spy pattern (gh._HarvestPlanItem
  subclass) but driving harvest_category with a custom source whose provider is
  "kaggle". Asserts every captured plan item's provider is "kaggle" and never
  "huggingface". No production change.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Spy captures kwargs only; if provider ever becomes positional, both provider
    tests fail visibly (None recorded), not silently
UNVERIFIED: NONE
VERDICT: DONE
=== END RETURN ===
```

**Orchestrator verification already performed (reproduce):**
- `python -m pytest tests -q` → **857 passed, 1 skipped**.
- `python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py` → exit 0.
- `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"` → **PASS**.
- My own M6 run (scratch copy, `provider=source.provider` → `provider='huggingface'`)
  → **1 failed, 18 passed**, failing test = the new one.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"
git diff 31c21df --stat
```

Additional (firsthand):

1. Confirm the **only** change since iteration 1 is one added test function
   (`git diff`/read `tests/test_kaggle_source.py` around line 342). No production
   change, no other test edited.
2. **Reproduce M6 yourself** in a scratch copy: hard-code `provider='huggingface'`
   at `gh:6432`, run `tests/test_kaggle_source.py`; confirm the new test fails and
   **only** the new test fails (1 failed, 18 passed). Then confirm the repo file is
   unmutated (re-verify `gh:6432` reads `provider=source.provider`).
3. Confirm the new test is non-vacuous: the empty HF catalog means a misrouted
   discovery would harvest nothing and `seen` would be empty (assert at line 388
   guards it); check it exercises a real harvest (`datasets_harvested == 1`).
4. Regression: confirm the 18 iteration-1 tests still pass and A1–A5 still hold
   (nothing in the delta could reasonably change them, but re-run the file).

---

## 5. Verdict rules

**FAIL** if: any battery item fails; the M6 mutation is NOT caught by the new
test (or is caught by a different test than the intended one); the delta exceeds
one added test; the repo `gh:6432` is mutated; a prior A1–A5 criterion regressed;
EOL/scope drift; the coder overclaimed.

**PASS** only when the reject item is closed and no regression appears.

---

## 6. Return contract

Write `qa_qc/reports/KAGGLE-1_iter2_qa.md` (README §7.6 skeleton). Append and
paste the same block:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_iter2_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 "custom-source provider pinned (M6 caught)"  MET | UNMET — <evidence>
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1)  CLOSED | OPEN | PARTIAL — <evidence>
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <result>
FAILURES:
  1. <failure> — evidence — required change
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim>
VERDICT: PASS | FAIL
=== END RETURN ===
```

---

## 7. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/`, `qa_qc/*.py`, configs.
- Do not touch `tests/test_remediation_p0p1_iter4.py` (CRLF).
- Do not commit/stash/checkout. No live network.
- Fresh scratch copies/dirs under `C:\Users\jmc53\AppData\Local\Temp\opencode\`
  (stale `dh_kaggle1_falsify` dir has locked handles — avoid it).
