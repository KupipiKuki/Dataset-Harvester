# QAQC Handoff — `KAGGLE-3` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-07 by the orchestrator
> **Repo:** `C:\Git\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `ef1dfbc`
> **Working tree:** DIRTY by design — `gemma_dataset_harvester.py` modified;
> untracked `tests/test_cross_provider_dedup.py`, `handoffs/KAGGLE-3_*.md`,
> `qa_qc/reports/KAGGLE-3_coder_notes.md`.

---

## 1. Your role

You are **QAQC**: independent verifier, different family from the coder (coder
GLM-5.3-Flash, you Mistral Large 4). Skepticism, not repair.

- Do not modify source or tests. Evidence only under `qa_qc/reports/`.
- FAIL with specifics if anything is unmet.
- This task went through **two coder iterations**: iteration 2 corrected a
  semantic defect the auditor found in iteration 1 (see §2.2). Verify the
  corrected behaviour, not iteration 1's.

---

## 2. Objective

### 2.1 Criteria (verbatim from the coder handoff §2.2)

> - **D1. No behaviour change.** Full existing suite passes unchanged. For any
>   HF-only fixture, `duplicates_skipped`, `cross_category_duplicates`,
>   `train_rows`, `eval_rows`, `datasets_dup_only`, staging files and the export
>   gate are **byte-identical** to `ef1dfbc` (prove with a fixture diff).
> - **D2. Provider attribution correct.** When a Kaggle dataset's rows duplicate
>   content first owned by an HF dataset, the category summary attributes those
>   skipped rows to `"huggingface"` (the OWNER's provider, not the reader's); and
>   vice-versa.
> - **D3. Per-dataset attribution.** A Kaggle dataset that contributes 0 new rows
>   because it mirrors HF records its duplicate-of-provider tally; a Kaggle
>   dataset with unique rows records 0.
> - **D4. Split integrity preserved.** Cross-provider duplicates never enter the
>   corpus twice and never cross train/eval: the existing `content_index` split
>   ownership still wins. Prove a Kaggle row duplicating an HF TRAIN row does not
>   create an EVAL row (and vice-versa).
> - **D5. Provider helper robust.** `provider_of_dataset_id` returns
>   `"huggingface"` for raw hub ids, `"kaggle"` for `kaggle:` ids, and has a
>   documented, tested rule for other colon-bearing ids. Must not raise on any
>   string a stored `source_dataset` could hold (incl. `unknown`).
> - **D6. Scope.** Only `gemma_dataset_harvester.py` + a new test file (+ report).
>   No schema bump, no ledger change, no sidecar schema change, no new status.

### 2.2 Iteration-2 correction (the reject, now fixed)

Iteration 1 counted the **global-claim** branch in `duplicate_sources`, but that
branch **stages** the row (it enters the corpus). Iteration 2 removed that
increment, so the counter must now satisfy **`sum(duplicate_sources) ==
duplicates_skipped`** exactly. Verify that invariant, not the old composition.

---

## 3. Coder's iteration-2 report (verbatim)

```
=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: ef1dfbc0332ccf7a28d9cc659db1d84d360d07e6
TREE_AT_RETURN: 1 modified, 4 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_coder_notes.md
BATTERY:
  pytest:           PASS 934 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS (exit 0)
  scope:            CLEAN (tree_audit PASS; 4 untracked all allowed)
  byte-identity:    CLEAN (649 tracked files vs HEAD: only gemma_dataset_harvester.py differs)
  eol:              CLEAN (tree_audit eol PASS, 5 text files, CR=0)
CRITERIA:
  C1 "duplicate_sources counts skips only"  MET — increment removed: only attribution sites left are gemma_dataset_harvester.py:7661 (same-scan) and :7681 (presence); claim branch :7725-7735 is a comment explaining the NOT-attribution; tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing asserts sum(duplicate_sources)==duplicates_skipped with the claim branch firing and fails when the increment is restored
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1)  CLOSED — gh:7727 increment removed; invariant test added, offline, and falsified both ways
FILES_CHANGED:
  - gemma_dataset_harvester.py — removed the duplicate_sources increment at the global-claim branch; rewrote that comment; aligned two adjacent documentation comments.
  - tests/test_cross_provider_dedup.py — NEW invariant test; adjusted the two claim-branch D2 tests whose assertions pinned the rejected semantics (their cross_category_duplicates / staging / D4 assertions unchanged).
  - qa_qc/reports/KAGGLE-3_coder_notes.md — §4.3 rewritten; Iteration 2 section appended.
TESTS_ADDED: 1  # tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing
FALSIFICATION:
  - restore gh:7727 increment (scratch) → 3 failed, 24 passed, exit 1; removed again → 27 passed, full suite 934 passed/1 skipped.
DEVIATIONS:
  - Adjusted TWO existing claim-branch tests (their duplicate_sources assertions pinned the rejected semantics; other assertions unchanged).
  - Updated two adjacent harvester COMMENT blocks (summary seed, dup_of_provider cross-reference) — comments only.
RISKS_FOR_AUDITOR:
  - Iteration-1 D1 digest VALUES for duplicate_sources no longer hold (value deltas only under the corrected composition; key set and every other byte identical).
  - Live smoke NOT RUN.
UNVERIFIED: none
VERDICT: DONE
=== END RETURN ===
```

**Orchestrator verification already performed (reproduce, do not trust):**
- `python -m pytest tests -q` → **934 passed, 1 skipped**.
- `python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py` → exit 0.
- Falsification (restore the claim-branch increment in a scratch copy) → **3 failed, 24 passed**, including the invariant test (`{'huggingface': 2} != {'huggingface': 0}`).
- D1 re-check (real two-dataset fixture with a cross-dataset duplicate, base `ef1dfbc` worktree vs head): **every counter identical except `duplicate_sources`; staging bytes byte-identical**.
- I read the two adjusted claim-branch tests: their `cross_category_duplicates`, `train_rows`/`eval_rows`, and D4 split assertions are unchanged and stronger; only the `duplicate_sources` assertion moved to the corrected composition.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "tests/test_cross_provider_dedup.py,handoffs/,qa_qc/reports/"
git diff ef1dfbc --stat
```

NOTE: `tree_audit` takes an **untracked new test file** under `--allow-untracked`
(not `--expect`); iteration 1's notes contained a PASS with the wrong shape —
confirm which you run.

Additional (firsthand):

1. **D1** — build your own two-dataset HF-only fixture with a cross-dataset
   duplicate on both `ef1dfbc` (worktree) and HEAD; confirm every counter EXCEPT
   `duplicate_sources` is equal and staging bytes identical.
2. **`sum(duplicate_sources) == duplicates_skipped`** on a fixture where the
   claim branch fires; then restore the increment in a scratch copy and confirm
   the invariant test fails.
3. **D2** both directions (owner's provider, never the reader's).
4. **D3** zero-yield Kaggle mirror tally vs unique Kaggle dataset (0).
5. **D4** both split directions (no double, no cross-split leak) — read the
   test and confirm the fixture would actually catch a leak.
6. **D5** hostile ids: `unknown`, `weird:literal`, `a:b:c`, a `kaggle:` id, and
   a raw hub id.
7. **Deviations** — read the two adjusted claim-branch tests; confirm no
   non-`duplicate_sources` assertion was weakened, and the comment-only module
   edits are accurate.

---

## 5. Verdict rules

**FAIL** if any battery item fails; a criterion is unmet; the
`sum(duplicate_sources) == duplicates_skipped` invariant is not pinned or not
true; a non-`duplicate_sources` assertion was weakened; scope drift beyond the
declared set; HF-only behaviour differs from `ef1dfbc`; EOL broken; the coder
overclaims.

**PASS** only when all clean.

---

## 6. Return contract

Write `qa_qc/reports/KAGGLE-3_iter1_qa.md` (UTF-8, LF only). Append and paste
the same block:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 "<criterion>"  MET | UNMET — <evidence>
  ... D2..D6
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <result>
DISPOSITIONS:
  - iteration-2 correction  ACCEPT | REQUIRE-CHANGE — <ruling>
  1. <failure> — evidence — required change
FLAGS_FOR_AUDITOR:
  - <judgment call, not a failure>
UNVERIFIED:
  - <claim>
VERDICT: PASS | FAIL
=== END RETURN ===
```

---

## 7. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/`, `qa_qc/*.py`, configs.
- Do not touch `tests/test_remediation_p0p1_iter4.py` (CRLF).
- No commit/stash/checkout. No credentialed live calls in any check.
- Scratch/worktrees under `C:\Users\jmc53\AppData\Local\Temp\opencode\`.
