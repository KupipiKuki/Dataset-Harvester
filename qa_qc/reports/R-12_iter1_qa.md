# R-12 — Iteration 1 — QAQC Verification Report

**Task:** R-12 | P2 | Discovery: log/count `list_datasets` exceptions; abort category loudly if
all rank sources fail; re-open stream after LLM verdict; track `rows_scanned` and TRUNCATED flag
| M-3, M-4, M-5 | 1 dd | Simulated API failure produces logged warning + nonzero error count in
summary; truncation visible in state DB
**Verifier:** QAQC (independent of the coder; no source/test/probe file was modified)
**HEAD under test:** `8b48442c7d8438e7563d6b2465d4a823f0294f63` (tree DIRTY, expected)
**Date:** 2026-11-28

---

## 1. Verdict summary

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | Standing battery 1 — `pytest tests -q` | **PASS** | `336 passed in 11.65s` (313 pre-existing + 23 new r12) |
| 2 | Standing battery 2 — `pyflakes` module + tests + qa_qc | **PASS** | `exit=0`, zero findings |
| 3 | Standing battery 3 — frozen probes (13) | **PASS** | `PROBES COMPLETE: 0/13 suspected defects confirmed` — all 13 lines `[INFO]`, **0** `BUG-CONFIRMED`, **no regression flips** |
| 4 | Standing battery 4 — byte-identity wall | **PASS** | diff over 11 frozen paths = **EMPTY**; r7/r9 diffs = exactly the two declared adaptation hunks |
| 5 | Standing battery 5 — falsification (19F/4P) + deviation verification | **PASS** | 19F/4P reproduced in a scratch worktree at `8b48442`; 4 pins independently judged legitimate; 4-way deviation matrix executed |
| 6 | Standing battery 6 — own adversarial scripts | **PASS** | **38/38** own checks pass (`qa_qc/reports/R-12_iter1_verify.py`) |
| 7 | Standing battery 7 — scope / deps / headless import | **PASS** | `requirements.txt` byte-identical; no new third-party import; `import gemma_dataset_harvester` OK |
| 8 | Acceptance criterion (a) — `discovery_errors` per rank source; all-three-fail → loud abort | **PASS** | see §4 |
| 9 | Acceptance criterion (b) — preview closed before LLM; FRESH stream after; rows_scanned vs saved; TRUNCATED as schema_json signal, NOT a 12th status | **PASS** | see §4 |
| 10 | Acceptance criterion (c) — carried R-8 broaden `_list_datasets_enriched` fallback beyond TypeError | **PASS** | see §4 |
| 11 | Acceptance criterion (d) — carried R-9 `discovery_errors` list-counter surfaced per rank source in the manifest | **PASS** | see §4 |
| 12 | Acceptance criterion (e) — FENCE (print() stays; staging/compaction/schema-map/backoff/license/revision/categories.yaml/requirements.txt/probes untouched) | **PASS** | see §7 |
| 13 | Deviation #1 — `tests/test_remediation_r9.py` adaptation | **RATIFIED** | see §5 |
| 14 | Deviation #2 — `tests/test_remediation_r7.py` adaptation | **RATIFIED** | see §5 |

**No acceptance miss, no weakened assertion, no scope violation found.** 7 non-blocking flags are
recorded in §8 for the auditor.

---

## 2. Standing battery — commands run and raw output

### 2.1 `python -m pytest tests -q`
```
................................................                         [100%]
336 passed in 11.65s
```
Baseline before R-12 was 313 (R-10 HEAD); `tests/test_remediation_r12.py` adds 23 → 336. ✔

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`
```
exit=0 (0 = clean)
```
Zero findings. (My own QAQC scripts were included in this sweep and were cleaned of
unused-import findings before the final run.)

### 2.3 `python qa_qc/probe_findings.py` — per-probe lines (exit code ignored by mandate)
```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: ...
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: ...
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record: ...
[INFO] P2a decorated function sliced WITHOUT its decorator (semantics change): ...
[INFO] P2b async def functions are never harvested (only ast.FunctionDef checked): ...
[INFO] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool': ...
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping; raw json.loads crashes: ...
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run: needs_harvest=False
[INFO] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run: needs_harvest=False
[INFO] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run: needs_harvest=False
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: ...
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist in output files: ...
[INFO] P8 identical full_code with different headers lands in BOTH splits: ...

PROBES COMPLETE: 0/13 suspected defects confirmed.
```
**13/13 INFO, 0 BUG-CONFIRMED.** No probe that was previously `INFO` flipped to
`BUG-CONFIRMED` → **no regression**. (Exit code 1 is the probe file's normal sentinel and was
ignored per mandate.) The frozen probe file itself is byte-identical (§2.4).

### 2.4 Byte-identity wall
```
git diff 8b48442 -- categories.yaml requirements.txt qa_qc/probe_findings.py \
  tests/test_remediation_r1.py r3 r4 r5 r6 r8 r10 tests/test_harvester.py
→ EMPTY  (byte-identical)
```
`tests/test_remediation_r7.py` and `tests/test_remediation_r9.py` diffs = **exactly** the two
declared adaptation hunks, verified line-by-line in §5.

### 2.5 `git status --porcelain`
```
 M gemma_dataset_harvester.py
 M tests/test_remediation_r7.py
 M tests/test_remediation_r9.py
?? qa_qc/reports/R-12_iter1_capture.py     (QAQC artifact — mine)
?? qa_qc/reports/R-12_iter1_module.diff    (QAQC artifact — mine)
?? qa_qc/reports/R-12_iter1_verify.py      (QAQC artifact — mine)
?? tests/test_remediation_r12.py
```
**Exactly** the four expected paths plus the three `qa_qc/reports/R-12_iter1_*` artifacts I
created. No other file touched. `git diff --stat 8b48442`:
`gemma_dataset_harvester.py | 380 ++++…`, `tests/test_remediation_r7.py | 13 +-`,
`tests/test_remediation_r9.py | 5 +-`, `3 files changed, 369 insertions(+), 29 deletions(-)`
(the new r12 file is untracked, hence absent from the stat).

---

## 3. Falsification (scratch worktree at `8b48442`)

Scratch worktree created at `C:\Users\jmc53\AppData\Local\Temp\opencode\R12_scratch`
(`git worktree add --detach <path> 8b48442`), the new `tests/test_remediation_r12.py` copied in,
and the pre-fix module left untouched.

```
=== R-12 suite vs PRE-FIX module (8b48442) ===
19 failed, 4 passed in 1.78s
```
**The coder's 19F/4P claim reproduces exactly.**

### 3.1 The 4 both-sides pins — independently judged
| Pin | Pre-fix | My independent judgement |
|---|---|---|
| `test_enriched_non_contract_error_propagates` | PASS | **Legitimate both-sides fence.** Pre-R-12 `except TypeError` already propagated non-TypeErrors; the pin guards the R-8 broadening from over-broadening (a 429 must NOT be retried away). Correctly declared, not an R-12 gap. |
| `test_fence_r10_slicer_contract_untouched` | PASS | **Legitimate both-sides fence.** R-10 slicer surface; R-12 does not touch it (diff shows 0 occurrences of `slice_python_functions`). |
| `test_fence_r8_license_gate_still_pre_llm` | PASS | **Legitimate both-sides fence.** R-8 license gate still fires pre-LLM/pre-stream (diff shows 0 changes to `_license_allowed`/`_license_allowlist_from_config` — the one match is hunk-header context). |
| `test_fence_r5_backoff_matrix_unchanged` | PASS | **Legitimate both-sides fence.** `needs_harvest` / backoff matrix untouched (0 occurrences of `def needs_harvest`, `ERROR_BACKOFF` in the diff). |

None of the four falsely certifies R-12 behaviour — they are declared regression fences on
surfaces this task must not disturb. The 19 failures are all R-12-specific (M-3 discovery
capture/abort, M-4 stream discipline, M-5 rows_scanned/truncation, carried R-8 expand fallback).

### 3.2 Deviation-verification 4-way matrix (R-5/R-6 method)
| Module | r7/r9 test files | Result | Reading |
|---|---|---|---|
| ORIGINAL `8b48442` | ORIGINAL | **62 passed** | Baseline intact — the adaptations did not "fix" a pre-existing failure |
| NEW (R-12) | ORIGINAL | **2 failed** (r7 `test_row_loop_quarantines_iteritems_end_to_end`, r9 `test_run_manifest_per_dataset_entries_with_licenses_and_counters`) | The adaptations are **REQUIRED**, not cosmetic |
| ORIGINAL `8b48442` | ADAPTED | 1 failed (r9 key-order only), 61 passed | r9 pin is forward-looking (expected); **r7 adaptation is backward-compatible** — it passes on the old module too |
| NEW (R-12) | ADAPTED | **62 passed** | Adaptations are consistent with the new module |

Failure reasons in the ORIGINAL-files/NEW-module cell (the "right reason" test):
* **r9**: `At index 9 diff: 'rows_scanned' != 'license'` — the brief mandates `rows_scanned` on
  the per-dataset manifest entry, so the key-order pin must grow it.
* **r7**: `assert 0 == 1` on `res["quarantined"]` — the shared one-shot iterator was exhausted
  by the 2-row preview, so the post-R-12 bulk pass (which opens a **fresh** stream) received the
  *same exhausted* iterator and saw 0 rows. That double modelled exactly the pre-R-12
  resume-same-stream behaviour M-4 removes.

Scratch worktree removed and pruned afterwards; `git worktree list` shows only the main tree.

---

## 4. Acceptance-criteria audit

### (a) Discovery errors captured per rank source into summary `discovery_errors`; all-three-failed → category-level manifest error + no silent zero-candidate run

| Sub-criterion | Verdict | Evidence |
|---|---|---|
| Per-source failures captured into summary `discovery_errors` | PASS | `qa_qc/reports/R-12_iter1_capture.py` (A): `summary['discovery_errors'] = ['likes: RuntimeError: 429 Too Many Requests (simulated outage, sort=likes)']`, `len(...) = 1` |
| One failing source does **not** abort the category | PASS | own check `ii3`: `rc == 0`, `manifest["categories"][0]["discovery_errors"]` has exactly 1 entry prefixed `likes: ` |
| A source answering with **zero** results is a SUCCESS | PASS | own check `ii4`: `fetch_top_datasets(_API([]), …, errors_out=errs)` → `errs == {}`, `cands == []` |
| All-three-failed → **loud** abort (not a silent zero-candidate run) | PASS | own check `ii1`: `RuntimeError: all rank sources failed (downloads: …; likes: …; trending_score: …)` raised; `db.dataset_row(...) is None`; `db.category_rows(...) == []` |
| All-three-failed → **no** R-2 staging heal runs | PASS | own check `ii1`: `_migrate_legacy_tree` / `_reconcile_staging_versions` / `_compact_category` all instrumented → `heal calls = []` (the raise is **before** the staging-heal block, module lines 2944–2953 vs 2955–2964) |
| Category-level manifest error + nonzero error count + nonzero exit | PASS | own check `ii2`: `rc == 1`, `manifest["run"]["categories_failed"] == 1`, entry `set(entry) == {"category","error"}`, `manifest["datasets"] == []`, manifest file **exists** (incremental write) and parses as valid JSON |
| Manifest entry error bounded to 500 chars | PASS | own checks `iii1`/`iii3`: worst case (5000-char + unicode message × 3 sources) → manifest `error` length **438** ≤ 500; raw `RuntimeError` message length **254** ≤ 500 |
| Per-source strings bounded to 120 chars | PASS | own check `iii2`: `_describe_exception` ≤ 120 for empty / 5000-ASCII / 5000-unicode / newline-tab payloads |
| `fetch_top_datasets` pre-R-12 callers unaffected (`errors_out` optional) | PASS | own check `ii5`: `fetch_top_datasets(api,"p",top_k=5)` (no `errors_out`) → 1 candidate, no `TypeError` |

### (b) Preview iterator closed/discarded BEFORE the LLM call; FRESH stream opened after acceptance; rows scanned vs saved tracked; cap-binding → TRUNCATED as schema_json/column signal, NOT a 12th status; needs_harvest semantics unchanged for truncated datasets

| Sub-criterion | Verdict | Evidence |
|---|---|---|
| Preview closed **before** the LLM call | PASS | own check `i1` (loader whose generator registers `close()` **and** `GeneratorExit`): events `['open:open1','close:open1','genexit:open1','llm','open:open2','genexit:open2','close:open2']` → `close` strictly precedes `llm` |
| Preview closed on the **REJECTED** path | PASS | own check `i2`: events `['open:open1','close:open1','genexit:open1','llm']`; 1 loader call only; `datasets_rejected == 1` |
| Preview closed on the **SCHEMA_INVALID** path (SchemaMapError) | PASS | own check `i3`: `close:open1` before `llm`; 1 loader call |
| Preview closed on the **SCHEMA_INVALID** path (R-3 `target_col` missing) | PASS | own check `i4`: `close:open1` before `llm`; 1 loader call |
| Preview closed on the **EMPTY_DATASET** path | PASS | own check `i5`: events `['open:open1','genexit:open1','close:open1']`; row status `EMPTY_DATASET` |
| Bulk stream closed after the scan | PASS | own check `i6`: `close:open2` present |
| **FRESH** stream opened after acceptance (not resumed) | PASS | own check `i7`: both loader calls yield the identical row list → the bulk stream starts at **row 0**; module lines 3130–3146 open it only after the LLM verdict |
| FRESH re-read does not inflate `records_saved` | PASS | own check `i8`: 5 source rows → `records_saved == 5`, `rows_scanned == 5`, `duplicates_skipped == 0` (the preview rows are re-**examined**, not re-**saved**; no double-count, no phantom duplicates) |
| rows scanned vs saved tracked | PASS | own checks `vi1`/`vi3`: `rows_scanned == 7` with `records_saved == 0` (dropped rows counted); `rows_scanned == 3` with `records_saved == 3` |
| Cap-binding → TRUNCATED in the **state DB** | PASS | `R-12_iter1_capture.py` (B): state DB `schema_json` = `{"accept": true, …, "duplicates_skipped": 0, "rows_scanned": 7, "truncated": true}`; row `status = HARVESTED`, `records_saved = 1` |
| TRUNCATED also visible on the manifest entry | PASS | capture (B): `{"dataset_id": "org/low-yield", …, "status": "HARVESTED", "records_saved": 1, "quarantined": 0, "duplicates_skipped": 0, "rows_scanned": 7, "license": "mit", "updated_at": …, "truncated": true}` |
| **NOT a 12th status** (taxonomy frozen at 11) | PASS | own check `v1`: `len(gh._KNOWN_STATUS_CODES) == 11`; `"TRUNCATED" not in gh._KNOWN_STATUS_CODES`; module source contains **no** `"TRUNCATED"` / `'TRUNCATED'` status literal (only prose/flag key `truncated`) |
| `needs_harvest` semantics unchanged for truncated datasets | PASS | own check `v2` (truncated HARVESTED): `needs_harvest(same sha) == False`, `needs_harvest(sha2) == True` — identical to a non-truncated HARVESTED row |
| Truncation never fails a run | PASS | own check `iv7` (end-to-end through `run()`): `rc == 0`, manifest entry `status=HARVESTED rows_scanned=7 truncated=True` |
| Truncation edge: stream ends **exactly** at the cap → no flag | PASS | own checks `iv1` and `iv8` (low-yield catalog of exactly 7 rows, cap 7): `rows_scanned == 7`, `truncated` **absent** |
| Truncation edge: target met before the cap → no flag | PASS | own check `iv3`: `rows_scanned == 3`, `records_saved == 3`, `truncated` absent |
| Truncation edge: empty dataset → no flag, EMPTY_DATASET recorded | PASS | own check `iv4`: `status = EMPTY_DATASET`, payload has no `rows_scanned`/`truncated` |
| Truncation edge: `max_samples = 0` (cap == preview) | PASS | own checks `iv5`/`iv9`: `rows_scanned == 0`, `status = HARVESTED_EMPTY`, no flag, no crash |
| Probe raising a non-StopIteration → **not** truncated | PASS | own check `iv6`: the mid-stream `RuntimeError` propagates to the category (pre-existing class) and no `truncated` flag is written; where the probe itself raises, `truncated` is absent |
| Probe runs **before** the bulk close (closer-armed stream cannot fake StopIteration) | PASS | own check `iv10`: a stream whose `close()` poisons further iteration still yields `truncated is True` with `rows_scanned == 7` — proof the probe precedes the close (module lines 3294–3300 vs 3304) |
| Bulk-open failure after acceptance → LOAD_ERROR, category survives | PASS | own inline check: `loader calls = 2`, `status = LOAD_ERROR`, `attempts = 1`, `records_saved = 0`, `error_detail = "bulk open boom"`, category continues |
| Truncated + zero-yield interaction (HARVESTED_EMPTY) | PASS | own checks `v3`/`vi1`/`vi2`: `status = HARVESTED_EMPTY`, `rows_scanned = 7`, `truncated = True`, `needs_harvest(same sha) == True` — the zero-yield re-eligibility family is untouched (truncation is informational only) |

### (c) [carried R-8] `_list_datasets_enriched` fallback broadened beyond TypeError; non-expand errors still route into the M-3 machinery, not swallowed
* **PASS.** `_is_expand_fallback_exception` (module lines 2651–2676) accepts `TypeError`, the
  real `huggingface_hub.errors.BadRequestError`, and duck-typed `response.status_code == 400`
  / `.status_code == 400`; a 429/401/5xx/network error returns `False` and **propagates**.
* Module import guard verified independently: `qa_qc/reports/R-12_iter1_verify.py` check `vii1`
  blocks `huggingface_hub.errors` via a `sys.meta_path` blocker → the module still imports with
  `_HubBadRequestError is None`, TypeError still detected, duck-typed 400 still detected, 429
  correctly **not** detected.
* Non-contract errors reach the M-3 machinery: own check `ii3` (a 429 on `likes`) produced a
  `discovery_errors` entry rather than being swallowed; a plain-retry failure after the expand
  fallback lands in the same list (coder suite `test_enriched_fallback_failure_recorded_not_swallowed`,
  which fails pre-fix → passes post-fix).

### (d) [carried R-9] `discovery_errors` as list-counter surfaced per rank source in the manifest
* **PASS.** `summary["discovery_errors"]` is a **list** (the `staging_warnings` list-counter
  pattern, so `len()` is the count) of `"<source>: <Type>: <message>"` strings. `run()` appends
  the category summary verbatim to `manifest["categories"]`, so the list is surfaced **per rank
  source** in the manifest (own check `ii3`: `manifest["categories"][0]["discovery_errors"] ==
  ['likes: RuntimeError: 429 Too Many Requests …']`). The count is non-zero exactly when a
  source failed.

### Row criteria (AUDIT_REPORT.md §6) — verbatim mapping
| Row criterion | Verdict | Evidence |
|---|---|---|
| "Simulated API failure produces logged warning" | PASS | `run()` prints `WARNING 'python': 1 discovery rank source(s) failed: likes: RuntimeError: 429 Too Many Requests (simulated outage, sort=likes)` (module lines 3833–3844); `print()` retained (fence). |
| "… + nonzero error count in summary" | PASS | `summary['discovery_errors']` length 1 in the partial-failure run (capture A). |
| "truncation visible in state DB" | PASS | state-DB `schema_json` carries `"truncated": true` and `"rows_scanned": 7` (capture B). |

---

## 5. Deviation verification — the two mandated adaptations

The brief's fence permits test-file changes **only** via declared adaptations. Both are
minimal, intent-preserving, and forced by the binding brief.

### Deviation #1 — `tests/test_remediation_r9.py` (key-order pin gains `rows_scanned`) — **RATIFIED**
```diff
     # Stable key order on every per-dataset entry.
+    # R-12 mandated adaptation (documented deviation, R-5 precedent): the
+    # binding R-12 brief requires rows_scanned on the manifest entry; the
+    # key list gains it at its fixed position (after duplicates_skipped).
     assert list(harvested) == [
         "dataset_id", "category", "rank_source", "sha", "last_modified",
         "status", "records_saved", "quarantined", "duplicates_skipped",
-        "license", "updated_at",
+        "rows_scanned", "license", "updated_at",
     ]
```
* **Minimal?** Yes — 1 element added to the expected list, 3 comment lines added. The `+`/`-` line
  inventory for the file is exactly 4 changed lines (3 comment + 1 list line).
* **Intent preserved?** Yes — the pin is still an exact **equality** assertion over the key
  **order**; it is *strengthened*, not weakened (it now also pins the new key's position).
* **Mandated?** Yes — criterion (b)/(d) require `rows_scanned` on the manifest entry; without
  the adaptation the ORIGINAL file fails against the NEW module (verified §3.2, `At index 9
  diff: 'rows_scanned' != 'license'`).

### Deviation #2 — `tests/test_remediation_r7.py` (loader double → fresh-per-call) — **RATIFIED**
```diff
-    rows = iter([{"content": stale}, {"content": clean}])
+    # R-12 mandated adaptation (documented deviation, R-5/Item-D precedent):
+    # the double previously returned ONE shared one-shot iterator, which
+    # modeled the pre-R-12 resume-same-stream behavior M-4 removes; each
+    # loader call now models a FRESH stream — the real `datasets`
+    # contract (load_dataset(..., streaming=True) returns a new iterable
+    # per call) and the shape every other suite's double already uses.
+    # Test intent (stale row quarantined, clean row saved) is unchanged.
+    def loader(ds_id, split="train", streaming=True):
+        return iter([{"content": stale}, {"content": clean}])
+
     res = harvest_category(…, db, dataset_loader=loader)
```
* **Minimal?** Yes — the shared one-shot iterator is replaced by a fresh-per-call function; the
  call site changes from an inline lambda to `loader`. **No assertion line is touched** (the
  `+`/`-` inventory contains **zero** `assert` lines): `res["quarantined"] == 1` and
  `res["train_rows"] + res["eval_rows"] == 1` are byte-identical.
* **Intent preserved?** Yes — the test still asserts *iteritems quarantined, clean row saved*.
* **Mandated?** Yes — the ORIGINAL double fails against the NEW module (§3.2) precisely because
  the bulk pass now opens a FRESH stream, so a shared one-shot iterator models a contract the
  module no longer has. The double now matches the real `datasets` contract and every other
  suite's double.
* **Both-sides compatibility:** the ADAPTED r7 file also passes against the ORIGINAL module
  (61 passed / 1 failed, the single failure being the r9 forward-looking pin) — i.e. the r7
  adaptation is backward-compatible and does not mask anything.

**Both adaptations are ratified.** No assertion was weakened, no test intent was changed, and
each is provably required by the binding brief.

---

## 6. Adversarial matrix — own firsthand scripts

`qa_qc/reports/R-12_iter1_verify.py` — **38/38 PASS** (written from the brief, not from the
coder's suite; the coder's own tests were not reused). `qa_qc/reports/R-12_iter1_capture.py` —
acceptance evidence capture.

| Group | Check | Verdict | Detail |
|---|---|---|---|
| (i) Event-order stream discipline | i1 preview closed before LLM (accept) | PASS | `close:open1` < `llm` |
| | i2 preview closed on REJECTED path | PASS | 1 loader call; `datasets_rejected==1` |
| | i3 preview closed on SCHEMA_INVALID (SchemaMapError) | PASS | `close` < `llm` |
| | i4 preview closed on SCHEMA_INVALID (R-3 target_col) | PASS | `close` < `llm` |
| | i5 preview closed on EMPTY_DATASET | PASS | `close:open1` present |
| | i6 bulk stream closed after the scan | PASS | `close:open2` present |
| | i7 bulk re-opens at row 0 | PASS | both loader calls yield identical rows |
| | i8 no `records_saved` inflation from the fresh re-read | PASS | 5 rows → 5 records, 0 dups |
| (ii) All-three-fail | ii1 raise, no DB row, **no R-2 heal** | PASS | heal calls `[]` |
| | ii2 end-to-end `run()`: valid JSON manifest, `categories_failed==1`, `rc==1` | PASS | error entry `{category,error}`, len 268 |
| | ii3 partial failure → summary list, run continues `rc==0` | PASS | 1 entry |
| | ii4 zero-results source is a success | PASS | `errors_out == {}` |
| | ii5 pre-R-12 caller contract kept | PASS | 1 candidate |
| (iii) Bounds | iii1 worst-case 3×long+unicode → manifest error ≤ 500 | PASS | 438 chars |
| | iii2 `_describe_exception` ≤ 120 | PASS | 4 payload shapes |
| | iii3 raw all-fail RuntimeError ≤ 500 | PASS | 254 chars |
| (iv) Truncation edges | iv1 stream ends exactly at cap → no flag | PASS | `rows_scanned=2` (target met) |
| | iv2 low-yield stream longer than cap → flag + HARVESTED | PASS | `rows_scanned=7, records=1` |
| | iv3 target met before cap → no flag | PASS | `rows_scanned=3` |
| | iv4 empty dataset → EMPTY_DATASET, no flag | PASS | payload `{}` |
| | iv5 `max_samples=0` → no crash, no flag | PASS | `HARVESTED_EMPTY` |
| | iv6 probe raises → not truncated | PASS | flag absent |
| | iv7 truncation in the manifest entry (end-to-end) | PASS | `truncated=True`, `rc=0` |
| | iv8 low-yield stream ending exactly at cap → no flag | PASS | `rows_scanned=7`, no flag |
| | iv9 cap==preview edge (`max_samples=0`) | PASS | `rows_scanned=0` |
| | iv10 **probe before close** (closer-armed stream) | PASS | `truncated=True` survives |
| (v) Taxonomy / eligibility | v1 11 statuses; no `TRUNCATED` literal | PASS | `len==11` |
| | v2 needs_harvest unchanged for truncated HARVESTED (incl. sha change) | PASS | `False` / `True` |
| | v3 truncated HARVESTED_EMPTY stays re-eligible | PASS | `needs_harvest==True` |
| (vi) rows_scanned truthfulness | vi1 rows_scanned>0 & records_saved=0 → HARVESTED_EMPTY | PASS | R-3/R-5 zero-yield fires |
| | vi2 truncated + HARVESTED_EMPTY → backoff/attempt semantics apply | PASS | re-eligible |
| | vi3 rows_scanned truthful on a normal HARVESTED row | PASS | 3 / 3 |
| (vii) Import guard / scope | vii1 imports with `huggingface_hub.errors` blocked | PASS | `_HubBadRequestError is None` |
| | vii2 headless import; `requirements.txt` unchanged | PASS | `0.9.0-r10` |
| | vii3 no new third-party import (`httpx`/`requests`/`aiohttp`) | PASS | none |
| (viii) Scan-budget equivalence | viii1 examined-row ceiling, cap-bound case | PASS | **pre=7, post=7** (cap = 2·2+3 = 7) |
| | viii2 examined-row count, target met early | PASS | **pre=9, post=9** |
| | viii3 rows *pulled* from the loader (informational) | PASS | pre=7, post=11 — see flag F3 |

**Scan-budget claim verified numerically.** Against a pre-fix copy of the module
(`git show 8b48442:gemma_dataset_harvester.py`) with an identical mock catalog and identical
`max_samples_per_dataset`, the number of rows **examined** (i.e. fed to `normalize_row`) is
**identical pre/post**: 7 vs 7 (cap-bound) and 9 vs 9 (target met early). The coder's
"byte-identical examined-row ceiling" claim holds.

---

## 7. Fence compliance

| Fence item | Verdict | Evidence |
|---|---|---|
| `print()` stays (no `logging` migration — R-16) | PASS | `Select-String` for `^import logging|^from logging|logger\.|logging\.` → **0 hits**; 7 `print(` calls retained; the new WARNING uses `print()` |
| No change to staging/compaction internals | PASS | diff occurrences: `_migrate_legacy_tree` 0, `_reconcile_staging_versions` 0, `_compact_category` 0 |
| No change to the schema-map choke point | PASS | diff occurrences: `parse_schema_map` 0, `ask_gemma_schema_map` 0 |
| No change to the backoff matrix | PASS | diff occurrences: `def needs_harvest` 0, `ERROR_BACKOFF` 0; `needs_harvest` behaviour matrix re-verified in §4(b) |
| No change to the license gate | PASS | diff occurrences: `_license_allowed` 0; `_license_allowlist_from_config` 1 = **hunk-header context only**, not a modification |
| No change to the revision stage | PASS | diff occurrences: `revise_category` 0 |
| `categories.yaml` untouched | PASS | byte-identity wall EMPTY |
| `requirements.txt` untouched | PASS | byte-identity wall EMPTY; `git diff 8b48442 -- requirements.txt` EMPTY |
| Probe file untouched | PASS | byte-identity wall EMPTY; `qa_qc/probe_findings.py` byte-identical |
| No test file changed except the two declared adaptations | PASS | §5; `git status` shows only `r7`, `r9` (adapted) and the new `r12` |
| No new dependency | PASS | `requirements.txt` unchanged; the only new import is `huggingface_hub.errors.BadRequestError`, **guarded** by try/except ImportError; no `httpx`/`requests`/`aiohttp` |
| Taxonomy frozen at 11 | PASS | `len(_KNOWN_STATUS_CODES) == 11`; `TRUNCATED` is a sparse `schema_json` flag only |

---

## 8. Flags (non-blocking, for the auditor)

| # | Flag | Assessment |
|---|---|---|
| **F1** | `HARVESTER_VERSION` remains `0.9.0-r10` although R-12 changes the observable manifest surface (new `discovery_errors` summary key, new `rows_scanned` manifest key, new sparse `truncated` flag). | **Consistent with the repo's own pin** (R-6 pins the literal `0.9.0-r10`); the coder flagged it and routed the bump to R-16's charter. **Recommendation:** auditor may request the bump in R-16, together with the `print()` → `logging` migration. Not a R-12 defect. |
| **F2** | `_close_stream_best_effort` returns after the **first** callable closer it finds (`cleanup` then `close`). If an object exposes **both** and `cleanup()` raises, `close()` is never attempted. | Benign for the real surfaces (`datasets.IterableDataset` exposes `cleanup()`; generators expose `close()`; a plain list/iterator exposes neither). **Recommendation:** consider trying the next closer on failure — a 3-line hardening, suitable for R-16. |
| **F3** | Rows **pulled** from the loader rose (pre=7 → post=11 for `max_samples=2`): the preview consumes 3, the fresh bulk stream re-reads from row 0 (7) and the truncation probe consumes 1 more. The **examined** ceiling is unchanged (7 vs 7). | Inherent and unavoidable consequence of the mandated M-4 FRESH-stream re-open — the re-read is the point of the fix. **Recommendation:** note it in the operator docs (R-16) so a reviewer does not mistake it for a budget regression. |
| **F4** | `fetch_top_datasets` records the **primary** (snake_case `trending_score`) exception even when the camelCase retry failed for a different reason. | Documented by the coder and defensible (both attempts share one transport, so the primary error is the diagnostic one). **Recommendation:** accept as-is; optionally include the retry's exception type in a future refinement. |
| **F5** | Truncation has **no** per-run category counter (e.g. `datasets_truncated`); it is visible only via `schema_json` / the manifest entry. | The brief mandates "schema_json/column signal, NOT a 12th status" and explicitly scopes the counter question away; the coder routed it to R-16. **Recommendation:** an operator-visible aggregate counter would be a nice R-16 addition, but must not become a status. |
| **F6** | A non-StopIteration error raised **mid-bulk-scan** still propagates to the category (aborting the category) rather than being recorded per dataset. | **Pre-existing behaviour**, unchanged by R-12; the M-4 scope was to remove the idle-connection *cause*, not to re-route generic stream errors (which would need a new status — forbidden by the frozen taxonomy). **Recommendation:** leave to R-16. |
| **F7** | On the preview path, a non-StopIteration error raised while pulling the 3 preview rows leaves that stream un-closed (abandoned to the GC). | No LLM call occurs on that path, so M-4's invariant ("the preview stream never idles across the blocking Gemma call") is not violated — verified by check `i3`. **Recommendation:** a `try/finally` around the preview pull would be tidier; optional hardening, not an R-12 acceptance item. |

---

## 9. Spot-check quality assessment (root cause vs. probe-shaped fix)

* **M-3 root cause** was the bare `except Exception: continue` around every rank-source call.
  The fix replaces the swallow with a **structured capture** (`errors_out` dict → summary list →
  manifest), a **success-with-zero** distinction, and a **loud abort** when all three sources
  fail — not a special case on the probe's input. The error text is bounded by a named constant
  (`_DISCOVERY_ERROR_MAX_CHARS = 120`) and a named helper (`_describe_exception`), reusable and
  testable. ✔ genuine root-cause fix.
* **M-4 root cause** was idling the HTTP-range-backed preview iterator across the up-to-60 s
  Gemma call and then resuming it. The fix closes/discards the preview stream **before** the
  call and opens a **fresh** stream after acceptance, with a defensive `_close_stream_best_effort`
  helper. The re-yielded preview rows are explicitly reasoned about in-code (re-examined, not
  re-saved) — and I verified independently that there is **no `records_saved` inflation** and no
  phantom duplicate accounting. ✔ genuine root-cause fix.
* **M-5 root cause** was the cap silently binding the harvest below the configured target. The
  fix merges pull and examine into one counted loop (`rows_scanned`), then distinguishes
  *stream exhausted* / *target met* / *cap bound* with a one-row probe placed **before** the
  close — a correctness detail I verified adversarially with a closer-armed stream (`iv10`).
  The signal is a sparse `schema_json` flag, deliberately **not** a status, with the rejected
  alternative and both operator recovery paths documented at the decision site. ✔ genuine
  root-cause fix; the rejected alternative and the taxonomy freeze are both honoured.
* **No probe-input special-casing.** The predicates are generic (`TypeError`, HTTP-400
  contract, duck-typed `status_code`); no test fixture string, dataset id, or sort key is
  hard-coded to make a probe pass. The 19 pre-fix failures confirm the new tests genuinely
  discriminate the fix.
* **No swallowed exceptions that matter.** The only swallowed exceptions are (a) a closer that
  itself raises (teardown noise, documented) and (b) the truncation probe (documented, and
  deliberately conservative — it reports *not*-truncated when it cannot confirm extra rows).
* **No changed public behaviour beyond the task.** `fetch_top_datasets` gained only an optional
  keyword; the manifest entry gained only the brief-mandated keys; the status taxonomy, the
  backoff matrix, the license gate, the schema-map choke point and the staging/compaction
  internals are untouched (verified by diff-occurrence counts, §7).
* **No weakened or deleted existing assertions** — the only test-file edits are the two
  declared adaptations (§5), and the `+`/`-` line inventory of the r7/r9 diffs contains **zero**
  changed `assert` lines.

---

## 10. Conclusion

All standing battery items pass (336/336 pytest, 0 pyflakes findings, 13/13 probes `INFO` with
0 `BUG-CONFIRMED` and no regression flips, byte-identity wall EMPTY, falsification 19F/4P
reproduced, 38/38 own adversarial checks). Every acceptance criterion — the task row's
verbatim criteria and the binding REMEDIATION_PLAN §3 (a)–(e) — is met with direct evidence.
Both declared existing-test adaptations are minimal, intent-preserving, provably **required**
by the brief, and weaken no assertion; they are **ratified**. No scope violation. Seven
non-blocking flags are recorded for the auditor (F1 version pin, F2 closer fall-through,
F3 transport re-read cost, F4 trending exception selection, F5 no truncation counter, F6
pre-existing mid-scan error route, F7 preview teardown on error) — none blocks acceptance.

**Report artifacts:** `qa_qc/reports/R-12_iter1_verify.py` (38 adversarial checks),
`qa_qc/reports/R-12_iter1_capture.py` (acceptance evidence capture),
`qa_qc/reports/R-12_iter1_module.diff` (the module diff under review).

---

VERDICT: PASS
