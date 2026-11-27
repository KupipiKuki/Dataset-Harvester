# R-3 — Iteration 1 — QA/QC Verification

**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**Task:** R-3 (P0) — Never record `HARVESTED` with `records_saved == 0` when preview was non-empty; new `HARVESTED_EMPTY`/`SCHEMA_INVALID` statuses with capped re-eligibility (fixes C-3).
**Acceptance criteria (verbatim):** "Probe P6 scenario: dataset remains re-eligible; unit test asserts status ≠ `HARVESTED` on zero yield"
**Baseline:** `e606b43` (R-1 approved + committed). Working tree dirty/uncommitted with R-3 changes; no new commits (`git log --oneline -1` → `e606b43`).
**Verifier:** DeepSeek V4.1 Flash 1017 (different model family from coder; no source-edit permission used).

---

## 1. Battery results

### 1.1 Full test suite — `python -m pytest tests -v`

```
platform win32 -- Python 3.14.6, pytest-9.2.0, pluggy-1.7.0
collected 33 items
tests/test_harvester.py:: 3 tests PASSED
tests/test_remediation_r1.py:: 17 tests PASSED
tests/test_remediation_r3.py:: 13 tests PASSED
============================= 33 passed in 1.45s ==============================
```

**Pre-existing suites untouched:**

```
git diff e606b43 -- tests/test_harvester.py tests/test_remediation_r1.py
(no output)
```

3 + 17 = 20 pre-existing tests unchanged and green; 13 new R-3 tests are additive.

### 1.2 Pyflakes — `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`

```
(no output)
PYFLAKES_EXIT=0
```

Zero findings. Re-run after this iteration's QA check scripts were added: still 0 (one unused import in my own `R-3_iter1_observe.py` was fixed in the QA artifact, not coder code).

### 1.3 Probes — `python qa_qc/probe_findings.py`

```
[INFO] P1a ... bool schema yields 1 record(s); string 'false' schema yields 1
[INFO] P1b ... parsed accept=False (must be literal False to reject)
[INFO] P1c ... choke-point header_col=None (must be None); normalize_row treats 'null' like None: True
[BUG-CONFIRMED] P2a decorated function sliced WITHOUT its decorator (semantics change)
[BUG-CONFIRMED] P2b async def functions are never harvested (only ast.FunctionDef checked)
[BUG-CONFIRMED] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' in a docstring
[INFO] P4 ... choke point parsed fenced reply: accept=True, target_col='content'
[BUG-CONFIRMED] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap)
[BUG-CONFIRMED] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap)
[BUG-CONFIRMED] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run (no backoff/cap)
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: status/records=('SCHEMA_INVALID', 0), needs_harvest_on_rerun=True
[BUG-CONFIRMED] P7 ... total_records=2, stale_v1=1, records carry sha/version=False
[BUG-CONFIRMED] P8 ... header 'variant 0' -> train, header 'variant 14' -> eval, same code

PROBES COMPLETE: 8/13 suspected defects confirmed.
LASTEXITCODE=1   <-- expected: nonzero once a fix lands; judged per-probe lines only
```

| Probe | Required now | Observed | Verdict |
|---|---|---|---|
| P6 (this task) | INFO, detail `('SCHEMA_INVALID', 0)`, needs_harvest True | exactly that | OK |
| P1a, P1b, P1c, P4 (R-1, committed) | INFO | INFO | OK (no regression) |
| P2a, P2b, P3, P5×3, P7, P8 (8 assertions) | BUG-CONFIRMED | all BUG-CONFIRMED | OK |

8/13 = exactly the assertions owned by later tasks. **No probe flipped INFO → BUG-CONFIRMED.**

### 1.4 Probe integrity — `qa_qc/probe_findings.py` byte-identical to `e606b43`

```
git hash-object qa_qc/probe_findings.py     -> e8fc411636eecec317ebfd2038226e6a1d5f591e
git rev-parse e606b43:qa_qc/probe_findings.py -> e8fc411636eecec317ebfd2038226e6a1d5f591e
git diff e606b43 -- qa_qc/probe_findings.py -> (empty)
```

P6 retired from the code fix alone; no probe was edited.

### 1.5 Scope check

```
git status --porcelain:
 M gemma_dataset_harvester.py
?? tests/test_remediation_r3.py
(+ untracked QA artifacts qa_qc/reports/R-3_iter1_verify.py, R-3_iter1_observe.py, this report)

git diff --stat e606b43:
 gemma_dataset_harvester.py | 118 +++++++++++++++++++++++++++++++++++++++++--
 1 file changed, 113 insertions(+), 5 deletions(-)
```

Exactly the two expected files; no other source/test/config/probe file touched. Nothing committed.

---

## 2. Firsthand verification (my own scripts, not the coder's tests)

`qa_qc/reports/R-3_iter1_verify.py` → `FAILURES: 0` (exit 0). Full output kept there; summary:

```
=== 1. P5 fence: error statuses never increment attempts / escalate ===
[PASS] 1.  15x alternating GEMMA_ERROR/LOAD_ERROR/EMPTY_DATASET: attempts stay 0, always re-eligible, never YIELD_EXHAUSTED
[PASS] 1b. 5x harvest_category LOAD_ERROR: attempts==0, status LOAD_ERROR, re-eligible
=== 2. Migration of a legacy (pre-R-3) database ===
[PASS] 2a. attempts column added by migration :: columns=[...,'updated_at','attempts']
[PASS] 2b. legacy rows preserved with attempts defaulted to 0 :: [('org/err','GEMMA_ERROR: HTTP 500',0,0,None,0,'shaE'),('org/old','HARVESTED',5,2,'{"a":1}',0,'shaOld')]
[PASS] 2c. legacy HARVESTED still skipped at same version, re-eligible after change
[PASS] 2d/2e. post-migration upsert works; zero-yield streak counts 0 -> 1 -> 2
[PASS] 2f/2g. reopening already-migrated DB is a no-op; no data loss
=== 3. Cap semantics (record_result) ===
[PASS] 3a(i).  2 zero-yield recordings (mixed statuses) -> attempts 1,2, both re-eligible
[PASS] 3a(ii). 3rd consecutive -> YIELD_EXHAUSTED (attempts 3), needs_harvest False
[PASS] 3c1/3c2/3c3. sha change resets to 1; intervening HARVESTED resets to 0; streak restarts at 1
[PASS] 3d. last_modified-only change re-eligibilises and resets the streak
=== 4. harvest_category paths ===
[PASS] 4e.  non-string target_col (123) -> SCHEMA_INVALID, no crash, re-eligible (row=('SCHEMA_INVALID',0,1))
[PASS] 4e2. detail stashed in schema_json ({"reason": "target_col 123 not present in dataset rows (available: content)"})
[PASS] 4f.  all rows oversize -> HARVESTED_EMPTY, records_saved 0, re-eligible, datasets_harvested 0
[PASS] 4f2. harvest path reaches YIELD_EXHAUSTED after 3 zero-yield runs, 4th run skipped (skipped=1)
[PASS] 4g.  hallucinated target_col: re-validation fires BEFORE the row loop (rows_consumed=3, not 10)
[PASS] 4h.  non-zero yield -> HARVESTED, attempts 0, datasets_harvested 1, terminal at same version
[PASS] 4i.  REJECTED_BY_GEMMA untouched: attempts 0, terminal at same version
```

### 2.1 Baseline falsification (proves the new test is not tautological)

Extracted the `e606b43` module into `%TEMP%\r3_baseline_qaqc\` (no repo mutation), ran the new test file against it, and ran the P6 scenario directly:

```
$ python -m pytest tests/test_remediation_r3.py -q      # against e606b43 module
13 failed in 0.95s        # every new test fails on the pre-fix code

Baseline P6 scenario, same monkeypatched map as the probe:
BASELINE P6 row (status, records_saved) = ('HARVESTED', 0)
BASELINE needs_harvest on rerun = False
```

Current code on the identical scenario: `('SCHEMA_INVALID', 0)`, `needs_harvest=True`. The asserted status change is real, not a restatement of the new code.

---

## 3. Acceptance-criteria audit

| # | Criterion (verbatim) | Verdict | Evidence |
|---|---|---|---|
| 1 | "Probe P6 scenario: dataset remains re-eligible" | **PASS** | Probe line: `[INFO] P6 ... status/records=('SCHEMA_INVALID', 0), needs_harvest_on_rerun=True`. Firsthand repro §2 4g (only 3 preview rows consumed → guard fires pre-row-loop) and §2 4e (non-string target_col variant). Baseline module on the same scenario gives `('HARVESTED', 0)` / `needs_harvest=False`. |
| 2 | "unit test asserts status ≠ `HARVESTED` on zero yield" | **PASS** | `tests/test_remediation_r3.py:122` `assert status != "HARVESTED"` (P6 hallucinated-column path; also `:123` asserts `== "SCHEMA_INVALID"`), and `:163` `assert status != "HARVESTED"` for the all-rows-dropped path (`HARVESTED_EMPTY` at `:162`). Both tests, plus their re-eligibility and `datasets_harvested == 0` assertions, pass on the current tree and fail on `e606b43` (§2.1), so they are non-tautological. Re-ran individually: green. |

Task-row sub-requirements (beyond the two acceptance bullets):
- `HARVESTED_EMPTY` + `SCHEMA_INVALID` statuses exist and are produced: §2 4e/4f, plus `SCHEMA_INVALID` from R-1's `SchemaMapError` path (`gemma_dataset_harvester.py:672-681`).
- Capped re-eligibility: `MAX_ZERO_YIELD_ATTEMPTS = 3`, `attempts` column, escalation to terminal `YIELD_EXHAUSTED` (§2 3a, 4f2), reset on version change (§2 3c1/3d) — verified firsthand.

---

## 4. Root-cause spot checks

1. **Guard placement — before row consumption.** `harvest_category` order: literal-bool accept gate (`:687`) → target_col re-validation against `preview_keys` (`:694-715`, `continue` on failure) → row loop (`:719-747`) → status selection (`:753`). Proven empirically: a 10-row counting loader was advanced only 3 times (preview) when `target_col` was hallucinated (§2 4g).
2. **Single recording site for `HARVESTED`.** `grep '"HARVESTED"'` → only `:753` `harvest_status = "HARVESTED" if saved_count > 0 else "HARVESTED_EMPTY"`. No other path can record `HARVESTED` at zero yield (the `EMPTY_DATASET`/`LOAD_ERROR`/`GEMMA_ERROR`/`REJECTED_BY_GEMMA`/`SCHEMA_INVALID` paths all `continue` earlier).
3. **Status strings bounded, detail in `schema_json`.** `SCHEMA_INVALID` (14), `HARVESTED_EMPTY` (15), `YIELD_EXHAUSTED` (15) — all ≤ 64. Failure detail is a capped `reason` (`[:120]`/`[:200]` slices, `[:500]` total) stored in `schema_json`, not concatenated into `status` (§2 4e2).
4. **No probe special-casing.** The new validation is generic: `not isinstance(target_col, str) or target_col not in preview_keys`. Nothing references "code"/"content" or the probe's dataset id.
5. **No swallowed exceptions / no bare except in the diff.** The diff adds no `try`/`except`; the only new error path records `SCHEMA_INVALID` and `continue`s.
6. **Counter assertion not weakened.** `tests/test_harvester.py:195` still `assert res1["datasets_harvested"] == 2` (`:208` `== 0`, `:214` `== 1`), file byte-identical to `e606b43`, and the test passes — both datasets in that fixture genuinely save rows, so the semantic change is invisible there.
7. **`__init__` migration safety.** New-table DDL includes `attempts`; `_ensure_attempts_column` PRAGMA-guards the `ALTER` so reopening a migrated DB is a no-op (verified §2 2f). Old rows read `attempts=0` (SQLite default backfill) and the `ON CONFLICT` upsert now writes `attempts` (verified §2 2b/2d).
8. **P5 fence holds.** Error statuses are deliberately excluded from `ZERO_YIELD_STATUSES`, so `attempts` stays 0 and `needs_harvest` keeps returning True; 15 alternating error recordings + 5 `harvest_category` load-failure runs never escalate (§2 1/1b), and the three P5 probe lines still print BUG-CONFIRMED.

---

## 5. Scope check result

- Files changed vs `e606b43`: `gemma_dataset_harvester.py` (modified, +113/−5) and `tests/test_remediation_r3.py` (new). **No extra files.**
- `qa_qc/probe_findings.py`, `tests/test_harvester.py`, `tests/test_remediation_r1.py`: byte-identical to `e606b43`.
- Nothing committed; HEAD still `e606b43`.
- My QA artifacts under `qa_qc/reports/` only (`R-3_iter1_verify.py`, `R-3_iter1_observe.py`, this report); no source edits made.

---

## 6. Regression notes / design judgments flagged for the auditor (non-blocking)

1. **Streak reset by error statuses (coder flag a).** An intervening `GEMMA_ERROR`/`LOAD_ERROR`/`EMPTY_DATASET` resets `attempts` to 0, so a dataset that strictly alternates `SCHEMA_INVALID` and `GEMMA_ERROR` never exhausts. This is a deliberate P5 fence (R-5 owns error backoff) but mildly loosens "capped" for the mixed case. Acceptable; R-5 should add the unified `attempts`/`next_eligible_at` matrix (the R-1 auditor note already asks R-5 to include `SCHEMA_INVALID`).
2. **Version identity = `(sha, last_modified)` (coder flag b).** Superset of the task text's "unchanged sha": a `last_modified`-only change resets the streak and re-enables harvest. Documented in code and covered by test; observed in §2 3d.
3. **`datasets_harvested` counter semantics (coder flag c).** Now counts only non-zero-yield harvests. Manifest summary therefore reports 0 for an all-zero-yield category, which is the honest signal; the pre-existing `== 2` assertion is unchanged and still green. Suggest R-9 add explicit `schema_invalid` / `harvested_empty` counters so those outcomes surface in the manifest (still invisible today).
4. **Direct recording of `YIELD_EXHAUSTED` resets `attempts` to 0 (coder flag d).** Harmless: unreachable from `harvest_category` (needs_harvest gates it) and the status still gates re-eligibility.
5. **All-rows-quarantined datasets are retried up to 3× per version (observed side effect).** `qa_qc/reports/R-3_iter1_observe.py`: status goes `HARVESTED_EMPTY`(attempts 1) → `HARVESTED_EMPTY`(2) → `YIELD_EXHAUSTED`(3), and because `quarantine.jsonl` is append-only the same record is written **3 times** (measured: 3 lines for 1 record). This is the literal consequence of the required rule (records_saved == 0 must not be `HARVESTED`), bounded at 3 per version, and quarantine has no dedup anywhere today. Not a criterion violation; worth a dedup note for R-2/R-5.
6. **`YIELD_EXHAUSTED` has no operator override.** Recovery requires an upstream version change or manual DB edit. Consistent with "capped re-eligibility", but operators fixing a local LLM should be documented as needing to clear the row (R-5/R-16 doc item).
7. **Minor:** the bounded reason string sorts `preview_keys`; a custom loader returning mixed-type dict keys would raise `TypeError` inside `sorted()`. Pre-existing pattern from R-1 (`_coerce_column_name`'s `sorted(columns)`); not reachable from HF Arrow rows (column names are always strings). No action needed for R-3.

No material root-cause doubt: the defect is fixed at the recording site, guarded generically, verified against the pre-fix module, and the probe retires without touching the probe.

---

## 7. Verdict

All battery items pass, both acceptance criteria are met with firsthand evidence, scope is exactly the two expected files, probe integrity is byte-identical, the P5 fence is intact, and no existing assertion was weakened.

VERDICT: PASS