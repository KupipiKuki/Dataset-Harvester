# QA/QC Report — R-9, iteration 1

- Task: `R-9 | P1 | Harden main(): explicit yaml-missing error, config schema validation, per-category try/except, write manifest incrementally (always reflects completed categories) | H-5`
- Acceptance criteria (verbatim): "Killing category 5/7 still yields a manifest covering 1–4; missing PyYAML → clear `RuntimeError`; unknown `--category` fails before any work"
- Binding brief: REMEDIATION_PLAN.md §3 R-9 incl. the two [carried R-8 audit] bullets (manifest lists license per harvested dataset AND `LICENSE_BLOCKED` rows; validator rejects an explicitly-empty `license_allowlist` loudly; weigh per-record license stamping; explicit `HARVESTED_DUP_ONLY` position; per-status `records_saved` documentation; taxonomy frozen at 11).
- Repo: HEAD `5a2c295`, tree DIRTY: `gemma_dataset_harvester.py` (+594/−96), `tests/test_remediation_r9.py` (new, 22); `qa_qc/cycle_log.md` (+1, orchestrator's owner-decision note). `categories.yaml` **byte-identical** (fence respected). Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 232 passed (210 + 22) |
| 2 | byte-identity (r1–r5, r7, r8, `test_harvester.py`, probes, `categories.yaml`, `requirements.txt`) | **PASS** — all empty diffs |
| 3 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 |
| 4 | Probes | **PASS** — 2/13, only P2a/P2b, no flips |
| 5 | Scope | **PASS** — harvester + r9 test only (cycle_log is the orchestrator's) |
| 6 | Criteria (a) kill category 5/7, (b) PyYAML, (c) unknown `--category` | **PASS** |
| 7 | Validator matrix | **PASS** (one asymmetry flagged) |
| 8 | Manifest content incl. carried R-8 license directive | **PASS** |
| 9 | Counter primitive / schema frozen at 4 | **PASS** |
| 10 | Falsification at 5a2c295 | **PASS** — 22/22 fail |
| 11 | Coder report accuracy | **ONE FALSE CLAIM** (HfApi-guard ordering) — flag 1 |

**Overall: PASS.** All three acceptance criteria hold, the carried R-8 manifest directive is delivered (license on harvested *and* `LICENSE_BLOCKED` rows), the validator behaves as directed, and nothing outside the two expected files moved. Flags below are non-blocking; flag 1 is a report/doc accuracy item the auditor should correct.

---

## 1. Battery

```
> python -m pytest tests -q
232 passed in 8.55s            (harvester 3, r1 17, r2 22, r3 13, r4 18, r5 33, r7 40, r8 64, r9 22)

> git diff 5a2c295 -- tests/test_harvester.py tests/test_remediation_r1.py … r8.py \
      qa_qc/probe_findings.py categories.yaml requirements.txt
(empty)

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc      -> 0

> python qa_qc/probe_findings.py
[BUG-CONFIRMED] P2a, P2b
PROBES COMPLETE: 2/13 suspected defects confirmed.      (exit 1 expected; all eleven retired probes INFO)
```

`_KNOWN_STATUS_CODES` = exactly 11 (frozen taxonomy honoured: no new status was added for R-9; `staging_warnings`/purge flags ride `schema_json`, `SCHEMA_VERSION` still 4).

## 2. Acceptance criteria (firsthand, `R-9_iter1_verify.py`, 31/31 PASS)

| Criterion | Verdict | Evidence |
|---|---|---|
| "Killing category 5/7 still yields a manifest covering 1–4" | **PASS** | 7-category run with `harvest_category` raising at cat5: `run()` returned 1; manifest categories = cat1..cat7 with cat5 as `{"category":"cat5","error":"RuntimeError: …"}` (≤500 chars); cat6/cat7 completed after the failure. Instrumented `_atomic_write_json`: **every** incremental snapshot parsed as valid JSON and grew monotonically `[cat1] → [cat1..cat7]` (atomic temp+fsync+replace verified by code read). A process kill mid-category therefore leaves the last completed snapshot (covering 1–4). |
| "missing PyYAML → clear `RuntimeError`" | **PASS** | `gh.yaml = None` → `RuntimeError: 'PyYAML' package is required to read the configuration file; install it with 'pip install PyYAML' (see requirements.txt)` raised before any file read (a non-existent config path still produced this error). Fires first in the guard order. |
| "unknown `--category` fails before any work" | **PASS** | `ValueError: Unknown category 'nope' … (available: alpha)` with spies: `HfApi` constructions 0, `HarvesterStateDB` constructions 0, `open` calls 0, no state DB file, no output dir created. |

## 3. Validator matrix (firsthand)

```
[PASS] repo-shaped config valid; SHIPPED categories.yaml valid (canary)
[PASS] missing key names the exact path ('harvester.top_k')
[PASS] multiple wrong types ALL collected in one ConfigError (3 paths in one message)
[PASS] nested missing 'harvester.local_llm.api_key' names the nested path
[PASS] eval_holdout_ratio out of [0,1] rejected; license_missing_policy invalid rejected
[PASS] explicitly-empty allowlists rejected: [] / [""] / ["mit",""] / non-string item / "" / int
[PASS] MISSING license_allowlist stays valid (documented permissive default)
[PASS] dead keys seq_len/verifier tolerated (R-11 forward path)
```

Carried R-8 directive satisfied: "a present-but-empty allowlist must not silently widen to the permissive default" — all empty forms are `ConfigError`s.

## 4. Manifest content (carried R-8 audit amendment)

```
[PASS] per-dataset entries: dataset_id, category, rank_source, sha, last_modified, status,
       records_saved, quarantined, duplicates_skipped, license, updated_at (+ sparse purge flag)
[PASS] license present on the LICENSE_BLOCKED row (gpl-3.0) AND on HARVESTED rows (mit)
[PASS] counters match reality: keep{harvested=1}, blocked{license_blocked=1}, events{dup_only=1, harvested_empty=1}
[PASS] version_bump_purged_to_zero flags the zero-yield version bump only
[PASS] dup-only entry status HARVESTED_DUP_ONLY with per-dataset duplicates_skipped=1
[PASS] retention_policy family-scoped note (RETAINED list incl. LICENSE_BLOCKED / PURGED zero-yield)
[PASS] records_saved_semantics note (present-in-corpus; 0 for failures; DUP_ONLY explained)
[PASS] datasets section covers every attempted category (read-only state read)
[PASS] unattributable staging file surfaces as a staging_warnings entry (file-level, file left in place)
[PASS] run header: generated_at, config path, category_scope, harvester_version, state_schema_version, categories_failed
```

## 5. Counter primitive / schema

```
[PASS] record_result returns the STORED status: HARVESTED_EMPTY, HARVESTED_EMPTY, YIELD_EXHAUSTED (3rd escalates)
[PASS] 5th transient error returns ERROR_EXHAUSTED; DB row matches the return (no divergence, no double count)
[PASS] SCHEMA_VERSION still 4; v3 -> v4 migration still works (license column, data intact)
```

## 6. Falsification

Scratch worktree at `5a2c295` + the new r9 suite: **22 failed, 0 passed** — the suite genuinely encodes the new behaviour (including `test_record_result_returns_stored_status` and `test_category_rows_ordered_scoped_and_shaped`). Worktree removed.

## 7. Flags (non-blocking; for the auditor)

1. **Coder report claims a guard order the code does not implement.** The report states "(3) … HfApi guard now AFTER config validation (broken config reports ConfigError even without hub package)". The code order is: PyYAML guard → **HfApi guard** → `validate_config`. Observed: broken config + `HfApi=None` → `RuntimeError: huggingface_hub package is required` (not `ConfigError`). The `run()` docstring matches the code ("dependency guards … fire BEFORE any work"), so only the report (and the stated decision) is inaccurate. Acceptance is unaffected (PyYAML fires first; `--category` is validated before DB/network). Ask the auditor to either correct the report or move `validate_config` ahead of the hub guard.
2. **`version_bump_purged_to_zero` can over-report.** Observed: a dataset recorded `LICENSE_BLOCKED` at v1 (never staged anything) re-harvested at v2 with zero-yield rows gets `version_bump_purged_to_zero=true` although nothing existed to purge. Name/semantic suggests a real purge event; consider "zero_yield_on_version_change" or checking for prior staging.
3. **Validator asymmetry:** `license_missing_policy` is REQUIRED by `validate_config`, while `license_allowlist` is deliberately optional and `harvest_category` still carries a default for the policy. Decide one position (require both or default both) — R-11 (config wiring) or R-16 (validation).
4. **Decision (1) per-record license stamping skipped** — rationale (dataset-revision property, joinable via `source_dataset`+`sha`, avoids churning pinned record schema) is sound and documented in the manifest-contract block. **Auditor to ratify**; revisit R-6/R-16.
5. **Decision (2) `HARVESTED_DUP_ONLY` excluded from `datasets_harvested`** with its own `datasets_dup_only` counter — explicit position delivered (carried R-5 audit); manifests as "new rows this run" semantics. Fine.
6. **Decision (4) extra `error_exhausted` counter** beyond the brief's named list — symmetric with `yield_exhausted`; no conflict with the frozen taxonomy (counter, not status). Fine.
7. **Decision (5) per-dataset `duplicates_skipped` = latest-recording value** (this run for touched datasets, last harvest for skipped, 0 for pre-R-9 rows) — documented in the entry docstring; not strictly this-run for skipped rows. Fine, note it.
8. **Decision (6) missing config FILE still `FileNotFoundError`** — the row's "yaml-missing" is the PyYAML-package case (handled). A friendlier message for a missing path belongs to R-16's CLI polish.
9. **Staging warnings are file-level only** (line-level tears stay silent, fenced to R-6) and unattributable files are deliberately left in place — verified, documented.
10. **Minor robustness:** `_category_manifest_entries()` is called outside the per-category `try`; a corrupt-DB read error there would abort the run without rewriting the manifest. Also `_atomic_write_json` leaves a `.tmp` on a crashed write (same discipline as `_atomic_write_jsonl`, no sweeper for the output root). Both low-risk.

## 8. Doc accuracy

- Module docstring R-9 note matches behaviour; the carried R-7 qualification ("AST-based **in the built-in detector** … the hook's own behavior is delegated and unverified") was applied early at this touch — accurate.
- Taxonomy block gained per-status `records_saved` semantics and the documented-only `purge_on_empty_harvest` option (not implemented, as ruled) — accurate.
- Manifest contract block in the code matches the emitted keys/order and the retention/records notes.

## QA artifacts

- `qa_qc/reports/R-9_iter1_verify.py` — 31 checks, all PASS (exit 0)

VERDICT: PASS