# LIVE-5 - iteration 2 - AUDITOR report

Repo: `O:\Data\Programming\Github\Dataset Harvester`
Base commit: `e5acc9b` (change uncommitted in the working tree; HEAD unchanged)
Auditor: final gate (read-only judgment layer above QAQC; no files other than this report written).
Inputs read: task brief (LIVE_WORK_PLAN.md row LIVE-5), `qa_qc/reports/LIVE-5_iter1_coder.md`
(incl. the Iteration-2 section), `qa_qc/reports/LIVE-5_iter1_qa.md` (incl. the Iteration-2
re-review), the changed code itself, `qa_qc/cycle_log.md` (LIVE-1/3/4, TEST-1, NEAR-2),
`COMPLETION_SUBPLAN.md` section 9, `pyproject.toml`.

## VERDICT: APPROVE

## 1. Evidence independently reproduced by the auditor

- `python -m pytest tests -q` -> **677 passed, 1 skipped** (3.14) - matches both reports.
- `python -m pytest tests/test_remediation_live5.py -q` -> **15 passed**;
  `python -m pyflakes gemma_dataset_harvester.py tests` -> clean.
- Tree audit (declared command) -> **PASS** (scope / byte-identity / EOL).
- Taxonomy direct check: `len(_KNOWN_STATUS_CODES) == 11`, `TRANSIENT_ERROR_STATUSES ==
  ("GEMMA_ERROR", "LOAD_ERROR")`, `HARVESTER_VERSION == "0.9.0-live7"`, `SCHEMA_VERSION == 6`.
- Auditor probe `live5_auditor_probe2.py` (9/9): reverse-order chain split-then-config
  succeeds within exactly 3 opens and returns (dev, c1); a third-open failure raises the
  LAST error at 3 opens; an unmatched second error raises at 2 opens; substring false
  positive + equal-to-current answer -> 1 open, original detail; false positive whose
  retry legitimately succeeds -> records the consumed split; config seam equal to the
  caller's config -> no retry; config seam raising -> original error stands; healthy
  path -> zero seam calls; non-string seam entries skipped, `config_name` forwarded.
- Auditor probe `live5_auditor_probe3.py`: workers=2 -> preview ran off-main, the resolved
  split was adopted, the bulk open (MainThread) used it without re-running the fallback,
  the record carries `split=test` and no `config` key.
- Code reading: `streaming=True` appears at exactly 2 call sites, BOTH inside
  `_open_dataset_stream` (L4259/4261) - one choke point, no open site bypasses it.

## 2. Findings

1. **[material->closed] Root cause eliminated, not probed around.** Both hard-coded
   `split="train"` sites now share `_open_dataset_stream` (gemma_dataset_harvester.py
   L4207); the retry machine keys off error CLASS + seam answer + current request shape,
   never off a dataset id. The iteration-2 hunk (config-aware split-seam call,
   L4284-4289) closes exactly the QAQC iter-1 defect (config-blind seam), and only it -
   the normalized diff vs the reconstructed iter-1 module is 5 lines (QA 9.1-A), and the
   targeted falsification (iter-1 module + 15-test file -> 1 failed / 14 passed) pins the
   new test to the real defect class. Live-verified 3/3 by QA 9.3.
2. **[material->closed] Stream integrity holds.** A record can only be written after a
   successful bulk open (L5047-5058: open failure -> LOAD_ERROR + `continue`); the preview
   failure tuple halves are `(None, None)` (L4364-4365, auditor P7); preview and bulk
   share the plan-item choice adopted on the COORDINATOR before the verdict phase
   (L4822-4826), and only the coordinator writes plan items (workers never mutate -
   audited L4327-4365 vs the R-14 thread map); the recorded signal follows the stream
   ACTUALLY consumed (`record_split/record_config` = the bulk open's own return,
   L5059-5063), so a mid-run hub shape change cannot produce a lie.
3. **[material->closed] Retry bounds.** `for _attempt in range(3)` with per-class
   `*_retry_used` flags makes the ceiling structural; every except-arm returns or raises,
   the trailing raise is unreachable (`pragma: no cover`). Equal-to-current names skip the
   retry; seam absent/raising re-raises the ORIGINAL error. Auditor probes 1 above confirm.
4. **[observation] Substring false positives are bounded and outcome-safe.** Worst case
   (auditor P4): one wasted metadata round-trip + one open that must SUCCEED to change
   anything; a succeeding alternate open is a legitimate stream and is recorded truthfully.
   Residual nuance: the failure-detail rule "last error stands" means a false-positive
   chain can record the RETRY's error text instead of the original (pinned by design in
   `test_failing_fallback_retry_records_retry_detail`) - consistent, documented, acceptable.
5. **[observation] Recording surface is inert to every consumer.**
   `_category_manifest_entries` (L5782-5831) is a fixed whitelist projection - `split`/
   `config` never reach the manifest (stronger than "passthrough" in the coder report);
   `record_result` (L1195-1218) keys eligibility on STATUS only, so the EMPTY_DATASET
   payload change (schema_map was always `json.dumps({})`-or-dict, never NULL) cannot
   alter version-stability or the attempts streak; the reintegration re-record (L3604)
   merges old payload keys, which correctly PRESERVES the split of the last full scan -
   truthful, same idiom as `rows_scanned`/`truncated`. The `schema_map_cache` stores only
   `parse_schema_map` output (L4941) - no cache contamination from recording keys. The
   corpus train/eval "split" vocabulary lives in `content_index.split` and shares no read
   path with `schema_json`. Pre-LIVE-5 rows: absent keys = "unknown/train", the established
   absence-tolerant idiom (R-9/R-12 precedent).
6. **[observation] Config-aware seam compatibility.** `get_dataset_split_names(path,
   config_name=None, ...)` - keyword exists across the declared `datasets>=2.19.0` range
   (verified live on 5.2.0); `get_dataset_config_names` is repo-only in both code and the
   real API. A legacy 1-positional seam double raises TypeError inside the guarded arm ->
   original error stands (QA J8). The split-only path is unchanged (auditor P6/P7: bare
   call while config is None).
7. **[observation] Test adequacy - two untested shapes, both externally verified.**
   The repo suite does NOT pin (a) the reverse-order chain (Bad split first, config error
   raised BY the split retry) - auditor probe P1/P2 is currently the only executable
   evidence for it; (b) a BULK-only open failure (preview OK, fresh open dead) showing the
   LOAD_ERROR payload carries no split/config - structurally guaranteed at L5053-5057
   (unchanged code path) but unpinned. Neither can regress into data loss or an unbounded
   retry; add pins on the next touch of this file (SUGGESTION S1).
8. **[observation] Three docstring claims are now false.** (i)
   tests/test_remediation_live5.py:24 "Pinned here (tests 1-14)" - the file holds 15 and
   the enumeration omits the config-aware chain (QA O6, unfixed). (ii)
   gemma_dataset_harvester.py:243-244 "(the `datasets` package is NOT imported anywhere in
   the test environment)" and (iii) the same claim at test file lines 34-35 / the
   `test_missing_seam` docstring's "this environment's import-time shape" - FALSE in both
   the dev venv and CI (`datasets>=2.19.0` is a declared dependency; CI-1 asserts the
   import; 5.2.0 installed here). Tests are safe because every LIVE-5 test monkeypatches
   both seams, but the stated rationale is wrong and could mislead a future test author
   into writing an unpatched "Bad split" double that hits the network in CI. Commit-gate
   directive D1 below.
9. **[observation] Scope/craft clean.** Diff = module + new test file + two version-literal
   pins (r6:434, r16:1076) + the two orchestrator-owned planning docs (declared). No
   assertion weakened; no taxonomy/status/schema-version change; falsification 15F/0P at
   `e5acc9b` run independently by coder and QAQC; tree audit PASS. Chooser naming, the
   sparse-flag idiom and the R-14 purity contract are respected.

## 3. Commit-gate directives (doc-only, apply with the commit)

- **D1**: fix the three inaccurate claims from finding 8: test header "tests 1-14" ->
  "tests 1-15" (+ one line naming the config-aware seam pin); module seam-import comment
  and test-file docstrings: replace "the `datasets` package is NOT imported anywhere in
  the test environment" with the truthful wording - e.g. "`datasets` IS a declared
  dependency and may be installed; LIVE-5 tests always monkeypatch both seams, so no
  test reaches the network". In `test_missing_seam_records_load_error_no_crash`, "this
  environment's import-time shape" -> "the no-`datasets` world, forced here explicitly".
- **D2**: the acceptance row's operator step (delete/back-off the 99 LOAD_ERROR rows and
  re-run the QA passes to show the recovery) remains OPEN by fence; carry it in the
  cycle log entry as LIVE-3 did.

## 4. Suggestions (non-blocking)

- **S1**: on the next touch of `tests/test_remediation_live5.py`, add pins for the
  reverse-order chain (split-then-config, incl. the config error raised BY the split
  retry) and for the bulk-only fresh-open failure (LOAD_ERROR carries no split/config).
- **S2**: final-report addendum: the residual limitation "one retry per class" means a
  dataset needing a SECOND split fallback after switching config (config A: Bad split ->
  split s1 -> config error -> config B whose s1 is also bad) still load-errors bounded;
  not present in the live population (99/121 rows match, 3/3 live probes resolve).
- **S3**: `live/LIVE_RUN_NOTES.md` should note the 22/121 non-LIVE-5 LOAD_ERROR rows
  (missing decoders / data files / cast errors) as the remaining load-error population -
  candidate follow-up, not LIVE-5 scope.

## 5. Cycle note

Iteration count 2 (QAQC FAIL F1 -> fix -> PASS). Auditor confirms F1 closure (root-cause,
not symptom: the seam call now matches the real API contract and the regression test
mimics that contract, so the class is pinned, not the probed ids). The cycle may mark
LIVE-5 DONE after D1/D2.