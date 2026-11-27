# QA/QC Report — R-4, iteration 1

- Task: `R-4 | P0 | Split ownership by sha256(full_code) via SQLite index; dedup duplicate content across datasets/categories | C-4`
- Acceptance criteria (verbatim): "Probe P8 fails-to-reproduce: same code + different headers always lands in the same split; cross-dataset exact duplicates counted and skipped"
- Repo: `O:\Data\Programming\Github\Dataset Harvester`, HEAD `1831c91` (R-1 + R-3), working tree DIRTY (3 expected files + QA artifacts written by me under `qa_qc/reports/`)
- Verifier: DeepSeek V4.1 Flash 1017 (independent of coder; no source/test edits made)

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 47 passed |
| 2 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 findings |
| 3 | `probe_findings.py` per-probe mapping | **PASS** — P8 INFO, retired probes still INFO, 7/13 tally, probe file unmodified |
| 4 | Scope | **PASS** — only the 3 expected files |
| 5 | Item D (R-3 test deviation) | **PASS** — legitimate, minimal, load-bearing |
| 6 | Firsthand invariant checks (a)–(g) | **PASS** for (a)–(g) |
| 7 | Firsthand extra checks (h2)–(h4) | **FAIL** — cross-category content is never deduplicated inside the destination category |
| 8 | Acceptance criterion 2 ("cross-dataset exact duplicates counted and skipped") | **FAIL** (partially met: same-category only) |

**Overall: FAIL** — one concrete acceptance gap (see §F-1). Everything else is clean; the R-3 test deviation is justified.

---

## Commands run (evidence)

### 1. Full suite

```
> python -m pytest tests -v
...
tests/test_remediation_r3.py::test_successful_harvest_records_harvested_and_resets_streak PASSED [ 57%]
tests/test_remediation_r4.py::<14 tests> PASSED [ 72%..100%]
============================= 47 passed in 1.73s ==============================
```

Byte-identity of untouched tests:

```
> git diff 1831c91 -- tests/test_harvester.py tests/test_remediation_r1.py
(empty)
```

### 2. Lint

```
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc
pyflakes-exit=0
```

### 3. Probes (judged per line, not exit code)

```
[INFO] P1a ... string 'false' schema yields 1
[INFO] P1b ... parsed accept=False
[INFO] P1c ... header_col=None; normalize_row treats 'null' like None: True
[BUG-CONFIRMED] P2a  (R-2 territory)
[BUG-CONFIRMED] P2b  (R-2 territory)
[BUG-CONFIRMED] P3
[INFO] P4  ... choke point parsed fenced reply
[BUG-CONFIRMED] P5 GEMMA_ERROR / LOAD_ERROR / EMPTY_DATASET (R-5)
[INFO] P6  ... status/records=('SCHEMA_INVALID', 0), needs_harvest_on_rerun=True
[BUG-CONFIRMED] P7 ... total_records=2, stale_v1=1 (R-2, expected)
[INFO] P8  ... header 'variant None' -> train, header 'variant 0' -> eval, same code   <-- R-4 fixed
PROBES COMPLETE: 7/13 suspected defects confirmed.   (exit 1, expected)
```

- P8 → INFO (R-4 target) ✔
- P1a/P1b/P1c/P4/P6 remain INFO (no regression) ✔
- P2a/P2b/P3/P5×3/P7 remain BUG-CONFIRMED (7/13) ✔
- `git diff 1831c91 -- qa_qc/probe_findings.py` → empty (no probe tampering) ✔
- Note: P8's detail line prints `'variant None'` for the never-assigned side — that is the probe's own formatting of the unset sentinel and is expected when the split is constant; it is INFO correctly because only one side is ever assigned.

### 4. Scope

```
> git status --porcelain --untracked-files=all
 M gemma_dataset_harvester.py
 M tests/test_remediation_r3.py
?? tests/test_remediation_r4.py
?? qa_qc/reports/R-4_iter1_verify.py            (verifier artifact)
?? qa_qc/reports/R-4_iter1_dup_dataset_probe.py (verifier artifact)

> git diff --numstat 1831c91
105  3  gemma_dataset_harvester.py
  8  1  tests/test_remediation_r3.py
```

Scope is exactly the expected set. (Coder's "~+95/−18" is inaccurate — the real diff is +105/−3 — but nothing outside the expected files changed, so this is a reporting nit only.)

### 5. Item D — the R-3 test deviation (checked hardest)

(a) Diff to `tests/test_remediation_r3.py` is exactly one hunk, 8+/1−, and only changes how the output is read:

```diff
-    out = (tmp_path / "out-success" / "physics" / "train.jsonl").read_text(encoding="utf-8")
+    out = "".join(
+        (tmp_path / "out-success" / "physics" / f"{side}.jsonl").read_text(encoding="utf-8")
+        for side in ("train", "eval")
+    )
     assert "short text" in out
     record = [json.loads(line) for line in out.splitlines() if line][0]
     assert "attempts" not in record
```

All other assertions in the test (`HARVESTED`, `saved == 1`, `attempts == 0`, `datasets_harvested == 1`, `needs_harvest is False`, "attempts" invisible in output) are untouched. No assertion removed.

(b) Bucket boundary crossing recomputed independently (record content `"short text"`, `header == ""`, ratio 0.25):

| key | digest prefix | bucket | side @0.25 |
|---|---|---|---|
| old `sha256(header + "\n" + full_code)` | `65e1ad49…` | **0.397975** | train |
| new `sha256(full_code)` | `22549d1b…` | **0.134104** | eval |

The record legitimately moves sides; the deviation is not assertion-dodging.

(c) Intent still pinned: record is present in the category output (`"short text" in out`), exactly one JSON line is parsed, and no `attempts` key leaks into the record — identical intent to the original.

(d) Base-module replay via a scratch worktree (`git worktree add $env:TEMP\r4_base 1831c91`, edited test copied in, worktree removed afterwards — repo tree untouched):

```
=== A: base module + ORIGINAL r3 test (whole file) ===
13 passed in 0.75s
=== B: base module + EDITED r3 test (whole file) ===
13 passed   [edited test green pre-fix]
```

(e) Falsification in the same scratch worktree (no repo file modified):

```
=== C: base module + edited test but read ("eval",) only  ===
E  AssertionError: assert 'short text' in ''
1 failed        -> reading only the new side fails on the old module: the side really changes
=== D: base module + edited test with wrong content string  ===
E  assert 'short text MUTATED-NEVER-WRITTEN' in '{"domain": "physics", "header": "", "full_code": "short text", ...}'
1 failed        -> the assertion is load-bearing, not vacuous
```

Cross-check against the current module: the **original** (1831c91) R-3 test run against the working-tree module fails with
`AssertionError: assert 'short text' in ''` on `train.jsonl` (record is now in `eval.jsonl`). So the hardcoded `train.jsonl` read genuinely had to be made split-agnostic; the coder's change is minimal and honest.

### 6. Firsthand invariant checks — `python qa_qc/reports/R-4_iter1_verify.py`

```
[PASS] (a) 500 header variants constant split @ratio=0.0/0.05/0.1/0.25/0.5/1.0  (sides={False}/{True} resp.)
[PASS] (a) header absent from split key (dict without header works)
[NOTE] bucket(CODE_A)=0.357782
[PASS] (b) ratio 0.25 -> 1.0 -> 0.0 leaves each content on its original side  (4/4 unchanged)
[PASS] (b) no duplicate appends across the two re-harvests (per-content copies [1,1,1,1])
[PASS] (b) cross-category write obeys owner split under flipped ratio (python sides={shaA: ['eval']})
[PASS] (c) one physical copy + duplicates_skipped==1
[PASS] (c) owner metadata intact (first_dataset=org/first, first_category=python, split=train)
[PASS] (c) partial-overlap dataset writes only its unique record (records=org/a,org/b; dups=1)
[PASS] (d) cross-category content in both dirs on the owner's split (physics==python sides for both codes)
[PASS] (d) cross-category writes do not steal ownership (first_category=physics)
[PASS] (e) quarantined content leaves no index entry
[PASS] (e) same content fresh in another category (java) can still claim normally (claim first_category=java)
[PASS] (f) claim survives reopen and is immutable (INSERT OR IGNORE keeps owner)
[PASS] (f) legacy DB migrates (attempts column + content_index; old row preserved; full harvest works)
[PASS] (g) no content sha in both train and eval (4 distinct contents, 4 rows, dups=3)
[PASS] (g) every written record's split matches its claim
[PASS] (h) within-dataset dup rows not double-counted (A,A,B -> saved=2, physical=2)
[NOTE] (h2) cross-category dedup: python records=[('org/py1','def add…'), ('org/py2','def add…')] dups=0, cross_cat=2
[FAIL] (h2) same content from 2 datasets inside the 2nd category writes once, skips once  (physical=2, dups=0)
[FAIL] (h3) repeated cross-category re-harvest does not append the same content again (physical=2)
[FAIL] (h4) within-dataset duplicate rows in a foreign category write once, skip once (physical=2, cross_cat=2)
FAILURES: 3
```

(My first pass also flagged (e) — that was a bug in **my** script: I hashed `full_code` with its trailing newline, but `normalize_row` strips it. Corrected; the product code is fine here.)

---

## Per-criterion table

| Acceptance criterion | Verdict | Evidence |
|---|---|---|
| "same code + different headers always lands in the same split" | **PASS** | Probe P8 → INFO; 500 header variants constant at ratios 0.0/0.05/0.1/0.25/0.5/1.0; `is_eval_holdout` at `gemma_dataset_harvester.py:616-627` hashes only `_content_sha256(record["full_code"])` (line 611-613); the only occurrence of "header" near the split logic is the docstring (grep). Cross-category writes also reuse the owner's split (`:831-837`), so a code body cannot straddle train/eval even when it appears under a second category. |
| "cross-dataset exact duplicates counted and skipped" | **FAIL** (same-category ✔, cross-category ✘) | Same-category: `(c)` one physical copy, `duplicates_skipped==1`, owner intact ✔. Cross-category: `(h2)` two datasets with identical content in the second category produce **2 identical rows** in `python/train.jsonl`, `duplicates_skipped==0`, `cross_category_duplicates==2`; `(h4)` even a single dataset's duplicate rows in a foreign category are written twice; `(h3)` a re-harvest appends the copy a second time. Root cause at `:809-841`: the skip branch requires `claim["first_category"] == category`, and the cross-category branch (`:831`) writes unconditionally without any per-category occurrence check; `content_index` records only a global `first_category`, so "already written into *this* category" is unrepresentable. |

## Root-cause / quality spot checks

- `is_eval_holdout` — header fully removed from the key; ratio semantics (`bucket < ratio`) unchanged; `_content_sha256` is a single shared helper. ✔
- Row-loop ordering — dedup lookup (`:807-808`) is strictly before `check_freshness` (`:823`); quarantine path (`:824-829`) `continue`s before any `claim_content`, so quarantined rows never claim (verified (e), and by re-quarantining the same stale row twice). ✔
- `counted_shas` — reset per dataset (`:790`), so no cross-dataset inflation; same-category idempotent branch only increments when `first_source_dataset == ds_id` and the sha is new in this run; totals match physical rows in (b), (c), (h). ✔
- `claim_content` uses `INSERT OR IGNORE` + PK, so a stored split can never be overwritten by a later ratio/owner (verified (b), (f)). ✔
- Concurrency: lookup-then-insert is not atomic, so two simultaneous harvest processes could each claim a different split for the same content and double-write. L-8 is a known open item; **flag only**, no action required for R-4.
- Minor perf note: `claim_content` commits per record (fsync per row) and `lookup_content` issues one SELECT per normalized record; acceptable for current volumes, worth batching if harvest size grows. Not a defect.
- Interaction worth noting for R-2: because dedup precedes freshness, content already claimed is never re-audited, so a record that later becomes stale is silently re-confirmed rather than quarantined. Consistent with the append/no-versioning status quo that R-2 owns; no action here.

## Regression notes

- P1a/P1b/P1c/P4/P6 stayed INFO; P2a/P2b/P3/P5×3/P7 stayed BUG-CONFIRMED (expected owners: R-2, R-5). No probe flipped INFO → BUG-CONFIRMED.
- `tests/test_harvester.py` and `tests/test_remediation_r1.py` are byte-identical to `1831c91`.
- `qa_qc/probe_findings.py` unmodified.
- R-3 test deviation: only the split-file read line changed; base-module replay green; falsification proves the assertion is still load-bearing.

---

## Failure detail and required change

### F-1 (blocking) — exact duplicates are not skipped once the owning category differs

Reproduce (`qa_qc/reports/R-4_iter1_verify.py` checks h2/h3/h4):

```python
# physics claims CODE_B (owner split = train)
run(cfg, db, "physics", {"org/phys": rows(CODE_B)})
# python receives the same content from two different datasets
run(cfg, db, "python", {"org/py1": rows(CODE_B), "org/py2": rows(CODE_B)})
```

Result: `physical_python_records=2`, `duplicates_skipped=0`, `cross_category_duplicates=2` — two byte-identical rows in `python/train.jsonl`. Re-harvesting `org/py` after an upstream sha bump appends a third (`h3`). This is precisely the "exact duplicate content across datasets" that C-4 must count and skip, and it grows without bound across re-harvests.

Required change (dedup must be keyed by `(content_sha256, category)`, not only globally):

1. Add a per-category occurrence ledger alongside the existing global ownership table, e.g.
   ```sql
   CREATE TABLE IF NOT EXISTS content_category (
       content_sha256 TEXT NOT NULL,
       category TEXT NOT NULL,
       first_source_dataset TEXT NOT NULL,
       first_seen_at TEXT NOT NULL,
       PRIMARY KEY (content_sha256, category)
   )
   ```
   with a helper `claim_category_occurrence(content_sha, category, dataset_id) -> bool` implemented as `INSERT OR IGNORE` + `cursor.rowcount == 1` (returns `True` only for the first occurrence in that category). `content_index` stays the global split owner.
2. In the row loop, after `check_freshness` passes and before writing:
   - `first_in_category = claim_category_occurrence(...)`
   - if `not first_in_category`: `summary["duplicates_skipped"] += 1`; count toward `saved_count` only under the existing idempotent rule (`first_source_dataset == ds_id and content_sha not in counted_shas`); `continue` (no write, no second `cross_category_duplicates` increment).
   - otherwise write, using `claim["split"]` when the content is owned by another category (increment `cross_category_duplicates`), else the computed split.
3. Add tests for the three missing scenarios (they must be green after the fix and are currently red):
   - `physics` owns X, then `python` harvests X from two datasets → exactly 1 python row, `duplicates_skipped == 1`, `cross_category_duplicates == 1`;
   - one dataset with duplicate rows in a foreign category → exactly 1 row;
   - repeated cross-category re-harvest after a sha change → still exactly 1 row in the destination category.
4. Existing R-4 tests do not encode the buggy behaviour (each cross-category test uses one dataset per category), so no test weakening is needed — only additions.

## Judgment calls (1)–(4), (6) — assessment for the auditor

- **(1) cross-category policy / "known limitation"**: the "write once per category" policy is fine, but the coder labelled the *missing dedup* inside the destination category as a limitation of the policy. It is not: it is a missing feature, and it breaks the second half of the acceptance criterion. → **FAIL (F-1 above)**. Recommended policy remains write-with-owner-split, deduped per category.
- **(2) counter naming** (`duplicates_skipped`, `cross_category_duplicates`): clear and used consistently; after F-1 they should distinguish "skipped in this category" from "written here under a foreign owner". OK as designed, verify after the fix.
- **(3) all-duplicate dataset → `HARVESTED_EMPTY` → `YIELD_EXHAUSTED` dead-letter**: **confirmed** by `qa_qc/reports/R-4_iter1_dup_dataset_probe.py`:
  ```
  run 1: mirror HARVESTED_EMPTY, saved=0, attempts=1, needs_harvest=True
  run 2: mirror HARVESTED_EMPTY, saved=0, attempts=2, needs_harvest=True
  run 3: mirror YIELD_EXHAUSTED,  saved=0, attempts=3, needs_harvest=False
  run 4: mirror YIELD_EXHAUSTED  (permanently skipped; corpus rows unchanged)
  ```
  A healthy dataset consisting entirely of content owned by another dataset is dead-lettered after 3 runs. This is a new false negative introduced by R-4 and is an R-3/R-5 semantics conflict → **flag for auditor**, recommend a `HARVESTED_DUP_ONLY` (or duplicate-aware zero-yield exemption) rather than counting duplicate-skips as zero-yield attempts for R-5/R-9. Not an R-4 acceptance criterion, so not a blocking item here.
- **(4) `records_saved` semantics** ("records present in corpus", not "rows written this run"): demonstrated in (b)/(h) — a re-harvest that writes nothing still records `saved=1` when the dataset owns the content. Coherent and keeps `needs_harvest`/R-3 statuses sane, but it is a semantic change of a persisted column → **flag for auditor** to record in the audit report; document it in the module docstring so R-2/R-5 don't misread it.
- **(6) append-mode / quarantine duplication deferred to R-2**: accepted as scope discipline; P7 remains BUG-CONFIRMED, so the deferral is honest. Flag only.

## QA artifacts

- `qa_qc/reports/R-4_iter1_verify.py` — 22 independent invariant checks (exit 1 while F-1 is open)
- `qa_qc/reports/R-4_iter1_dup_dataset_probe.py` — all-duplicate dataset dead-letter probe
- Scratch worktree `%TEMP%\r4_base` removed after the Item D replay (`git worktree list` shows only the main tree)

VERDICT: FAIL