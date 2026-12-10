# KAGGLE-1 iteration 2 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first) |
| Role | QAQC (independent skepticism; different model family from coder) |
| Mode | A (repo access + shell) |
| Base commit | `31c21df` (HEAD unchanged: `31c21df14f74d60df152ac52c07db1534db8d00d`) |
| Date | 2026-12-06 (UTC) |
| Tree at return | 2 modified tracked (`gemma_dataset_harvester.py`, `tests/test_kaggle_source.py` [AM]); 39 untracked, all under allowed `handoffs/`, `qa_qc/reports/` (21 pre-existing + 18 new QAQC evidence files incl. this report) |
| Binding contract | `handoffs/KAGGLE-1_qaqc_handoff_iter2.md` |
| Scope of this iteration | The delta since iteration 1 (auditor REJECT item R1: missing custom-source provider negative test) plus a full regression re-run. A1–A5 not re-litigated. |
| Inputs | Handoff §2 reject item (verbatim from `qa_qc/reports/KAGGLE-1_iter1_audit.md` §9), coder's iter-2 return (handoff §3), `tests/test_kaggle_source.py`, `gemma_dataset_harvester.py` |

## 2. Commands run + trimmed output

Raw verbatim logs (UTF-8, LF) under `qa_qc/reports/logs/KAGGLE-1_iter2_20261206T0656Z_qaqc_*.log`:

| # | Command | Exit | Key output | Log |
|---|---|---|---|---|
| 01 | `python -m pytest tests -q` | 0 | `857 passed, 1 skipped in 96.08s` | `01_pytest_full.log` |
| 02 | `python -m pytest tests/test_kaggle_source.py -q` | 0 | `19 passed in 4.09s` | `02_pytest_kaggle_file.log` |
| 03 | `python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py` | 0 | (empty output — zero findings) | `03_pyflakes.log` |
| 04 | `python qa_qc/probe_findings.py --expect-fixed` | 0 | `PROBES COMPLETE: 0/13 suspected defects confirmed.` / `SENTINEL: all probes fixed (0 confirmed) - exit 0` | `04_probes_sentinel.log` |
| 05 | `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"` | 0 | `scope: PASS (2/2)`, `byte-identity: PASS (598 checked, only the 2 declared)`, `eol: PASS`, `TREE AUDIT: PASS` | `05_treeaudit.log` |
| 06/14 | `git status --porcelain` | 0 | 2 non-untracked entries (` M gemma_dataset_harvester.py`, `AM tests/test_kaggle_source.py`), rest `??` under allowed dirs | `06_gitstatus.log`, `14_gitstatus_final.log` |
| 07 | `git diff 31c21df --stat` | 0 | `gemma_dataset_harvester.py \| 202`, `tests/test_kaggle_source.py \| 632`, `2 files changed, 820 insertions(+), 14 deletions(-)` | `07_gitdiffstat.log` |
| 08 | `git diff -- tests/test_kaggle_source.py` (worktree vs iter-1 staged index) | 0 | single hunk `@@ -339,6 +339,57 @@`, +51/−0, exactly one added `def test_...` | `08_delta_testfile.log` |
| 09 | `python qa_qc/reports/KAGGLE-1_iter2_qa_mutate_m6.py <scratch>` | 0 | `occurrences of unmutated gh:6432 line: 1`; mutated scratch line 6432 reads `provider='huggingface'`; `repo gh:6432 still unmutated: True` | `09_mutate_m6.log` |
| 10 | M6 run: `python -m pytest tests/test_kaggle_source.py -q` in scratch copy `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_kaggle1_iter2_m6` | 1 | `FAILED tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest` — `AssertionError: ['huggingface']` at `tests/test_kaggle_source.py:389`; `1 failed, 18 passed in 2.89s` | `10_m6_scratch_pytest.log` |
| 11 | `python -m pytest tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest -q` (unmutated repo) | 0 | `1 passed in 0.29s` | `11_new_test_alone.log` |
| 12 | `python qa_qc/reports/KAGGLE-1_iter2_qa_nonvacuous.py` | 0 | see §4 item 4 | `12_nonvacuous.log` |
| 13 | `python qa_qc/probe_findings.py` (default, non-gate) | 1 | `PROBES COMPLETE: 0/13 suspected defects confirmed.` (default exit code is not a CI gate per README §9; the `--expect-fixed` gate at #04 exits 0) | `13_probes_default.log` |

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| C1 "custom-source provider pinned (M6 caught)" | **MET** | New test `tests/test_kaggle_source.py:342-390` harvests via `_CustomSource` (`provider = "kaggle"`) with an empty HF catalog (`_harvest(..., [], {}, ..., source=_CustomSource())`); asserts `datasets_harvested == 1` (:387), `seen` non-empty (:388), `all(p == "kaggle")` (:389), `"huggingface" not in seen` (:390). M6 mutation in scratch copy → **1 failed, 18 passed**, the ONLY failure being this test (`AssertionError: ['huggingface']`, log 10). Unmutated tree → file 19 passed (log 02), full suite 857 passed/1 skipped (log 01). Repo `gh:6432` reads `provider=source.provider` (grep, §4 item 3). |

## 4. Firsthand checks

1. **Delta since iteration 1 is exactly one added test — PASS.** The iter-1 staged index holds the 581-line test file (iter-1 QA log `KAGGLE-1_iter1_20261206T_qaqc_07_gitdiffstat.log`: `tests/test_kaggle_source.py | 581`, total `769 insertions(+), 14 deletions(-)`). `git diff -- tests/test_kaggle_source.py` (worktree vs that index) is a single hunk `@@ -339,6 +339,57 @@` with +51/−0 adding only `test_plan_items_record_custom_source_provider_during_harvest` — no existing test edited, weakened, or deleted (log 08, read in full). Production file untouched by the delta: `git diff 31c21df --numstat` gives harvester `188/14` (stat `202`, 12 hunks — identical to the iter-1 recorded values) and test file `632/0` (581+51); totals 820/14 = 769+51. No other tracked file differs (tree audit byte-identity, log 05).
2. **M6 reproduced by me in a fresh scratch copy — PASS.** Scratch `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_kaggle1_iter2_m6` (fresh; the stale `dh_kaggle1_falsify` dir was not touched). Mutation applied by `qa_qc/reports/KAGGLE-1_iter2_qa_mutate_m6.py`, which asserts the unmutated line occurs exactly once before replacing (log 09). Result (log 10): `1 failed, 18 passed in 2.89s`, short summary lists ONLY `FAILED tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest`, failure `E AssertionError: ['huggingface']` at line 389 — i.e., lines 387-388 (real harvest, non-empty capture) passed and the provider pin is what failed. This matches the reject item's acceptance test exactly ("with the M6 mutation the new test fails; on the unmutated tree the full suite passes").
3. **Repo file unmutated — PASS.** `grep` on `gemma_dataset_harvester.py`: line 6432 = `item = _HarvestPlanItem(ds_id, rank_source, sha, last_mod, provider=source.provider)`; no occurrence of `provider='huggingface')` anywhere in the file. The mutate script independently re-read the repo file post-mutation: `repo gh:6432 still unmutated: True`.
4. **New test is non-vacuous — PASS** (`qa_qc/reports/KAGGLE-1_iter2_qa_nonvacuous.py`, log 12), run against the unmutated repo in-process: custom source `discover()` called once, **empty HF api `list_datasets` called 0 times** (discovery is routed through `source.discover` at `gh:6288`, so a misrouted HF path with the empty catalog would harvest nothing and `seen` would be empty — the :388 guard), `open_stream` called 2x, `extract_license` 1x, `summary["datasets_harvested"] == 1` (a real harvest), captured plan-item providers `['kaggle']`, no `'huggingface'`. All six probe checks PASS, exit 0.
5. **Regression re-run — PASS.** `tests/test_kaggle_source.py`: 19 passed (the 18 iter-1 tests + the new one, log 02); full suite `857 passed, 1 skipped`, exit 0 (log 01) — same counts as the coder's and orchestrator's iter-2 runs and +1 passed vs iter-1's 856 (the new test). pyflakes exit 0 with empty output (log 03). Probes sentinel exit 0, 0/13 (log 04). Under M6 the other 18 tests still passed (log 10), confirming the mutation is caught only by the intended test.

## 5. Scope / byte-identity / EOL / coverage

- **Scope: CLEAN.** `git status --porcelain` (logs 06/14): exactly 2 non-untracked entries, both declared (`gemma_dataset_harvester.py`, `tests/test_kaggle_source.py`); all untracked files are under the allowed `handoffs/` and `qa_qc/reports/` (the 17 new ones are this QAQC's logs/scripts/report). `qa_qc/tree_audit.py --expect ...` → `scope: PASS (2/2)`, `TREE AUDIT: PASS` (log 05).
- **Byte-identity: CLEAN.** tree audit: `checked 598 tracked file(s); the only changes are the 2 declared file(s)` — no existing test, probe, or config file touched (log 05). `tests/test_remediation_p0p1_iter4.py` untouched (not in the changed set; CR-preserved per fence).
- **EOL: CLEAN.** tree audit `eol: PASS`. Direct byte check: `tests/test_kaggle_source.py` 22,948 bytes, CR count 0, LF 632; `gemma_dataset_harvester.py` 522,721 bytes, CR count 0. All QAQC-written evidence files are UTF-8/LF.
- **Coverage: N/A** (no coverage gate named in this handoff).

## 6. Falsification results

| Mutation | Where | Outcome |
|---|---|---|
| M6: `provider=source.provider` → `provider='huggingface'` at gh:6432 | scratch copy `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_kaggle1_iter2_m6` (repo untouched) | **1 failed, 18 passed** — only `test_plan_items_record_custom_source_provider_during_harvest` fails (`AssertionError: ['huggingface']`, test line 389). CAUGHT. Log 10. |
| Unmutated control | repo | 19 passed (file), 857 passed/1 skipped (suite). Logs 01/02/11. |

## 7. Failures

None. VERDICT is PASS, so no FAILURES entries.

## 8. Open flags for the next role

- The new test's spy captures `kwargs.get("provider")`; if the plan-build site ever passes `provider` positionally, both provider tests fail visibly (`None` recorded), not silently — noted by the coder, confirmed by reading the spy (tests/test_kaggle_source.py:353-356) and the call site (gh:6432, still keyword).
- Carried from iter-1 audit (observations, not this task's scope): `qualified_dataset_key` performs no validation on ':'/empty provider (`gh:5584-5586`) — owner KAGGLE-2; run() five-arg shape ratified.
- Scratch dir `C:\Users\jmc53\AppData\Local\Temp\opencode\dh_kaggle1_iter2_m6` left in place as evidence (contains the mutated copy + `m6_run.log`); the stale locked `dh_kaggle1_falsify` dir was avoided per the fence.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: 31c21df
TREE_AT_RETURN: 2 modified, 39 untracked (all untracked under allowed handoffs/, qa_qc/reports/)
REPORT_PATH: qa_qc/reports/KAGGLE-1_iter2_qa.md
BATTERY:
  pytest:           PASS 857 passed, 1 skipped (exit 0; tests/test_kaggle_source.py alone: 19 passed)
  pyflakes:         PASS exit 0 (gemma_dataset_harvester.py + tests/test_kaggle_source.py, zero findings)
  probes-default:   0/13 confirmed, exit 1 (non-gate default; README §9)
  probes-sentinel:  PASS exit 0 (0/13 confirmed, --expect-fixed)
  scope:            CLEAN (tree_audit PASS: 2 tracked-mod = declared files; untracked all allowed)
  byte-identity:    CLEAN (598 tracked checked, only the 2 declared files differ)
  eol:              CLEAN (tree audit PASS; test file CR=0/22,948 B; harvester CR=0/522,721 B)
  coverage:         N/A
CRITERIA:
  C1 "custom-source provider pinned (M6 caught)"  MET — new test tests/test_kaggle_source.py:342-390 (custom source provider="kaggle", empty HF catalog, asserts datasets_harvested==1 and all captured providers == "kaggle"); my M6 scratch run: 1 failed, 18 passed, ONLY the new test fails (AssertionError ['huggingface'] at :389); unmutated: 19 passed in file, 857/1 suite; repo gh:6432 still provider=source.provider
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1: custom-source provider test so hard-coded provider='huggingface' at gh:6432 fails the suite)  CLOSED — test added (+51/−0, single hunk, no other edit; harvester numstat unchanged 188/14 vs iter-1); M6 falsification reproduced firsthand in fresh scratch: 1 failed/18 passed, failing test = the new one; acceptance "unmutated tree full suite passes" holds (857/1)
FIRSTHAND:
  - delta-is-one-added-test        PASS — git diff (worktree vs iter-1 staged index) = one hunk +51/−0, one new test fn; harvester diff stat 202/12 hunks identical to iter-1 log; numstat 188/14 + test 632/0 vs 31c21df (iter-1: 202 + 581)
  - M6 reproduction in scratch     PASS — 1 failed, 18 passed; FAILED id = test_plan_items_record_custom_source_provider_during_harvest; AssertionError: ['huggingface'] at tests/test_kaggle_source.py:389 (logs/..._10_m6_scratch_pytest.log)
  - repo gh:6432 unmutated          PASS — grep line 6432 provider=source.provider; no provider='huggingface') in file; mutate script re-check True
  - new test non-vacuous            PASS — qa_qc/reports/KAGGLE-1_iter2_qa_nonvacuous.py exit 0: custom discover() called 1x, empty HF api list_datasets 0x, datasets_harvested==1, captured providers ['kaggle'] (log 12)
  - regression re-run               PASS — kaggle file 19 passed; full suite 857 passed/1 skipped exit 0; pyflakes 0; probes-sentinel 0/13 exit 0; tree audit PASS
FAILURES:
  NONE — verdict PASS
FLAGS_FOR_AUDITOR:
  - spy records kwargs.get("provider"); a future positional provider arg would fail both provider tests loudly (None), not silently — call site gh:6432 verified still keyword
  - carried iter-1 observations unchanged: qualified_dataset_key no ':'/empty validation (gh:5584-5586, owner KAGGLE-2); run() five-arg shape ratified
UNVERIFIED:
  - NONE — every claim above is backed by a log under qa_qc/reports/logs/KAGGLE-1_iter2_20261206T0656Z_qaqc_*.log
VERDICT: PASS
=== END RETURN ===
```
