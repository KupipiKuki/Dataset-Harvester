# HARDEN-1 iteration 1 - CODER report

## 1. Header

| Field | Value |
|---|---|
| Task | `HARDEN-1` - exclusion-ledger durability across view materialization |
| Role | CODER (implements one task + regression tests; does not self-verify) |
| Execution mode | A (repo access) |
| Handoff | `handoffs/HARDEN-1_coder_handoff.md` (binding) |
| Base commit | `6e038eb` (release package commit); HEAD at dispatch `d796f58` (handoff issue) |
| Tree at start | clean |
| Tree at end | dirty, NOT committed (see section 5) |
| Date | 2026-12-05 |
| Python | 3.14.6 (win32), pytest 9.2.0 |

## 2. Commands run + trimmed output

### 2.1 New file alone - `python -m pytest tests/test_exclusion_durability.py -v`

```
9 collected: all PASSED
test_compaction_excludes_retired_and_deferred_sources PASSED
test_excluded_duplicate_does_not_consume_dedup_slot PASSED
test_exclusion_scoped_to_dataset_category PASSED
test_exclusion_sets_read_once_and_ledgers_not_mutated PASSED
test_second_compaction_byte_stable_with_exclusions PASSED
test_revise_reintegration_of_excluded_source_is_not_materialized PASSED
test_valid_gate_stays_clean_after_retirement_recompaction PASSED
test_empty_ledgers_keep_existing_semantics PASSED
test_hardening_version_and_schema_pins PASSED
============================== 9 passed in 1.66s ==============================
```

### 2.2 Full battery - `python -m pytest tests/ -q`

```
835 passed, 1 skipped in 134.90s (0:02:14)
```

826 pre-existing passes + the 9 new tests; the skip is the suite's existing
collection-time skip. No test added or removed elsewhere (diff stat, s.5).

### 2.3 Battery without the known flake leg - `python -m pytest tests -q -m "not parallel_speed"`

```
834 passed, 1 skipped, 1 deselected in 101.63s (0:01:41)
```

### 2.4 The flake leg isolated - `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` (3 samples)

```
sample 1: FAILED  (1 failed in 26.84s)   - wall-clock ratio leg only
sample 2: FAILED  AssertionError: parallel speedup below the 3x acceptance: 2.95x; assert 2.953999803057808 >= 3.0  (1 failed in 29.78s)
sample 3: PASSED  (1 passed in 28.50s)
```

The only failing assertion across samples is the machine-load-sensitive 3x
wall-clock ratio (2.95x at the boundary); the functional seven-category
harvest legs are correct in every sample. Per the handoff this is the known
flake, judged per sample; the dedicated `-m "not parallel_speed"` run (2.3)
is fully green.

### 2.5 `python -m pyflakes gemma_dataset_harvester.py`

```
(no output) pyflakes exit: 0
```

Also clean on the new test file: `python -m pyflakes tests\test_exclusion_durability.py` exit 0.

### 2.6 `python gemma_dataset_harvester.py --help`

```
exit 0; output line-set IDENTICAL to the base module's --help
(base `6e038eb` module extracted via `git show` to a temp dir under the same
script filename; `Compare-Object` -> "HELP IDENTICAL")
```

### 2.7 `git status --porcelain`

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? tests/test_exclusion_durability.py
```

### 2.8 `git diff HEAD --stat`

```
 gemma_dataset_harvester.py     | 39 ++++++++++++++++++++++++++++++++++++++-
 tests/test_defer_source.py     |  6 +++---
 tests/test_duplicate_report.py |  2 +-
 tests/test_remediation_r16.py  |  7 +++++--
 tests/test_remediation_r6.py   |  2 +-
 5 files changed, 48 insertions(+), 8 deletions(-)
```

### 2.9 Exclusion-adjacent suites re-run together - `python -m pytest tests/test_remediation_near2.py tests/test_defer_source.py tests/test_retire_source.py tests/test_duplicate_report.py tests/test_remediation_r6.py tests/test_remediation_r16.py tests/test_exclusion_durability.py -q`

```
165 passed in 39.64s
```

## 3. Per-criterion table

| # | Criterion (abridged) | Verdict | Evidence |
|---|---|---|---|
| 1 | `_compact_category` loads retired/deferred sets for the category and excludes before dedup / split ownership / presence build / view writes; excluded absent from train/eval/revised; non-excluded identical | MET | `gemma_dataset_harvester.py:4033-4042` (set load + filter before `_record_content_sha`/dedup); tests `test_compaction_excludes_retired_and_deferred_sources` (views/revised/presence empty of excluded, no `content_index`/`canonical_owner` claims, staging bytes survive), `test_excluded_duplicate_does_not_consume_dedup_slot` (filter position before the dedup slot) - both PASSED 2.1, FAIL pre-fix 6.1 |
| 2 | `--revise` reintegration: excluded source's revised record staged but not materialized; staging/sidecars not deleted | MET | Revise path ends at the same choke point (`:4960`, was `:4923`); CLI-boundary test `test_revise_reintegration_of_excluded_source_is_not_materialized` - revised records present in corpus staging, absent from train/eval/revised, `org/fresh` unchanged, ledger byte-identical after the pass; PASS 2.1, FAIL pre-fix 6.1 |
| 3 | Scope `(dataset, category)`; retirement in one category does not exclude another | MET | Sets loaded via `list_retired_sources([category])`/`list_deferred_sources([category])`; test `test_exclusion_scoped_to_dataset_category` (physics excludes, chemistry keeps the same dataset's rows + presence) - PASS; falsified pre-fix (6.1: fails because physics re-materializes) |
| 4 | Exclusion sets read once per compaction (no per-row query); ledgers never mutated; presence rebuilt without excluded rows | MET | Two list calls hoisted above the staging loop (`:4028-4036`); test `test_exclusion_sets_read_once_and_ledgers_not_mutated` asserts exactly `[("retired", ["python"]), ("deferred", ["python"])]` calls and byte-identical ledger dumps before/after; presence rebuild exclusion asserted in tests 1 + 4; pre-fix the spy records ZERO calls (6.1) |
| 5 | Idempotent second compaction; gate stable for a valid fixture; staging/sidecars/quarantine/revised/state untouched except derived views/presence | MET | `test_second_compaction_byte_stable_with_exclusions` (all four views byte-stable, presence/ledgers/canonical_owner/content_index/staging identical, excluded absent); `test_valid_gate_stays_clean_after_retirement_recompaction` (retire CLI -> re-compact -> `--export-check` exit 0, contributors == {org/clean}, `view_failures_total` 0, `retired_sources` section carries (org/ghost, physics)) |
| 6 | Non-excluded behavior unchanged (NEAR-2 ownership, exact dedup, split assignment, revised view); no gate weakening | MET | Empty-ledger pin `test_empty_ledgers_keep_existing_semantics` (variant pairing, dedup collapse, count preserved, byte-stable); gate code untouched (diff 2.8: no change in the `--export-check` region); existing suites green 2.2/2.9 |
| 7 | `HARVESTER_VERSION` live12 -> live13; `SCHEMA_VERSION` stays 10; all literal pins updated; no assertion weakened | MET | `gemma_dataset_harvester.py:859` (`= "0.9.0-live13"`), `SCHEMA_VERSION = 10` unchanged; pins updated: `tests/test_remediation_r6.py:434`, `tests/test_duplicate_report.py:185`, `tests/test_defer_source.py:315` (+ header note :30), `tests/test_remediation_r16.py:1080` (+docstring); `grep 'live12"' tests\*.py` -> no hits; `test_hardening_version_and_schema_pins` PASS; every existing assertion kept verbatim except the literal move (diff review, s.5) |
| 8 | `--help`/CLI surface unchanged | MET | 2.6: Compare-Object base vs new help output -> "HELP IDENTICAL"; no argparse-region change in the diff (2.8) |

Note on the criterion-7 file list: `tests/test_retire_source.py` (named in the
handoff) contains **no** literal `HARVESTER_VERSION` pin at base - only
`gh.HARVESTER_VERSION` (dynamic, :108) and `SCHEMA_VERSION == 10` (:492, still
true). Verified by grep; nothing to update, so no edit was made (DEVIATIONS).

## 4. Firsthand checks

### 4.1 Choke-point coverage: every compaction call site is filtered

`grep '_compact_category(' gemma_dataset_harvester.py` -> definition :3984
plus exactly three callers: :4960 (`revise_category` end-of-pass), :6191 and
:7019 (`harvest_category` start-of- and end-of-category). All three read the
ledgers through the function itself; no bypass path materializes views.

### 4.2 Ledger read shape

`list_retired_sources(categories)` / `list_deferred_sources(categories)`
(`:1840`, `:1997`) filter `WHERE category IN (?)` - the category scoping
happens in the query, the dataset set in Python. Deferred rows carry exactly
one status today (`DEFER_STATUS_PENDING = "pending-verification"`, :8593, the
only writer/reader value); no rows are ever deleted (no `DELETE FROM
deferred_sources` exists), so every row is a live exclusion - the filter
takes all rows, matching the export-gate treatment (:8142/:8146 list them
unconditionally).

### 4.3 Quarantine view deliberately NOT filtered

The acceptance enumerates train/eval/revised + presence; both levers document
"staging, sidecars and the quarantine view untouched" (retire log :8483-8488).
The compaction quarantine loop is unchanged; `test_second_compaction_...`
snapshots `quarantine.jsonl` byte-stability rather than absence. Flagged in
RISKS_FOR_AUDITOR in case the auditor reads "never write a row" maximally.

### 4.4 Pre-fix re-materialization reproduced by hand before coding

Falsification worktree (section 6) confirms the defect exactly as briefed:
pre-fix compaction materialized `['org/normal', 'org/retired', 'org/deferred']`
where post-fix yields `['org/normal']`.

## 5. Scope / byte-identity / EOL / coverage

- Diff is 5 files + 1 new file (2.8). No probes, config, policy, workflow,
  `qa_qc` artifacts, candidate/release package, `harvested_datasets/`,
  `harvester_state.db` or snapshot files touched (2.7 porcelain lists only
  the six task files).
- Module diff: version constant + changelog comment, `_compact_category`
  docstring bullet, one hoisted set-build, one 2-line loop guard. No other
  function changed.
- Test diffs: four literal version strings `0.9.0-live12` -> `0.9.0-live13`
  (same assertion chains `x == gh.HARVESTER_VERSION == "..."`, no condition
  removed), one header-note rewrite in `test_defer_source.py` (comment), one
  docstring extension in `test_remediation_r16.py`. No test skipped, marked,
  deleted or relaxed.
- EOL/encoding audit (python byte check): `gemma_dataset_harvester.py`,
  `tests/test_exclusion_durability.py`, `tests/test_remediation_r6.py`,
  `tests/test_duplicate_report.py`, `tests/test_defer_source.py`,
  `tests/test_remediation_r16.py` -> all decode UTF-8, **CR=0**.
- No new dependencies (stdlib + existing pytest only).
- Tree left dirty; nothing committed (HEAD still `d796f58`).

## 6. Falsification results

### 6.1 Worktree at base + only the new test file

```
git worktree add %TEMP%\harden1_falsify 6e038eb
Copy-Item tests\test_exclusion_durability.py <worktree>\tests\
python -m pytest tests/test_exclusion_durability.py -v
-> 8 failed, 1 passed in 2.46s
```

Failed (right reason - re-materialization of excluded rows):
`test_compaction_excludes_retired_and_deferred_sources`
(`AssertionError: assert ['org/normal'...org/deferred'] == ['org/normal']`),
`test_excluded_duplicate_does_not_consume_dedup_slot`,
`test_exclusion_scoped_to_dataset_category`,
`test_exclusion_sets_read_once_and_ledgers_not_mutated` (zero ledger reads),
`test_second_compaction_byte_stable_with_exclusions`,
`test_revise_reintegration_of_excluded_source_is_not_materialized`
(revised view `Left contains 2 more items ... 'def legacy(df): ... df.items()'`),
`test_valid_gate_stays_clean_after_retirement_recompaction`,
`test_hardening_version_and_schema_pins` (live12 vs live13).

Passed pre-fix **by design**: `test_empty_ledgers_keep_existing_semantics` -
it pins that the change does NOT alter ledger-empty behavior, so it must hold
on both modules. The worktree was removed afterwards (`git worktree list` no
longer lists it; the `git worktree prune` permission errors visible in that
session belong to pre-existing admin dirs from earlier iterations - untouched).

## 7. Failures

None attributable to this change. The only red in the battery is the
`parallel_speed` wall-clock flake leg (2.4: 2/3 samples fail at the 3x
ratio bound, min observed 2.95x; 1/3 passes; the functional legs are green
and the `not parallel_speed` selection is 834 passed).

## 8. Open flags for the next role

- QAQC: re-run 2.4 a few times if the machine is loaded; the assertion is a
  timing bound, not behavior. All HARDEN-1 legs (2.1-2.3, 2.9) are
  deterministic.
- Version-pin precedent: `qa_qc/reports/*` historical build scripts and
  adversarial probes still carry `live12`/older literals; they are
  other-roles' historical artifacts, deliberately not edited.
- Scope boundary notes for the auditor in the RETURN block below.

=== HANDOFF RETURN ===
ROLE: CODER
TASK: HARDEN-1
ITERATION: 1
VERDICT: DONE
FILES_CHANGED: gemma_dataset_harvester.py (HARVESTER_VERSION live12->live13 + changelog comment; _compact_category: retired/deferred (dataset, category) exclusion sets read once, staging records filtered before dedup/split-ownership/presence/view writes; docstring); tests/test_remediation_r6.py (:434 pin); tests/test_duplicate_report.py (:185 pin); tests/test_defer_source.py (:315 pin + :30 header note); tests/test_remediation_r16.py (:1080 pin + docstring)
TESTS_ADDED: tests/test_exclusion_durability.py - 9 tests: retired+deferred+normal fixture (views/revised/presence/claims + staging survival), dedup-slot filter-position proof, (dataset,category) scoping, once-per-compaction ledger reads + read-only dumps, byte-stable second compaction, --revise reintegration CLI boundary, valid-gate fixture through retire+recompact+--export-check, empty-ledger NEAR-2 pin, live13/schema-10 pins
APPROACH: Single choke-point filter at the view-materialization boundary, exactly as briefed: `excluded_sources = retired|deferred dataset ids WHERE category = this category`, loaded once per `_compact_category` call, records skipped before the exact-content dedup slot is consumed (so excluded rows never materialize, never claim canonical/split ownership, never enter the presence rebuild, and never shadow a surviving duplicate). The revise path needs no own change - it ends in the same compaction. Quarantine view and staging/sidecar handling untouched; ledgers read-only; SCHEMA_VERSION stays 10; no CLI surface change.
PROBES: falsification worktree at 6e038eb + only the new file -> 8 failed / 1 passed, failure reasons are the re-materialization shape (`['org/normal'...org/deferred'] == ['org/normal']`) and zero ledger reads; full battery 835 passed 1 skipped / 834+1 skip+1 deselect / pyflakes exit 0 / --help byte-compared to base module help -> HELP IDENTICAL; CR=0+UTF-8 on all 6 touched files; grep 'live12"' tests -> no hits; _compact_category callers :4960/:6191/:7019 all covered
DEVIATIONS: (1) handoff criterion 7 names tests/test_retire_source.py as holding literal version pins - it holds none (only dynamic gh.HARVESTER_VERSION and the unchanged SCHEMA_VERSION==10 pin); verified by grep, no edit made. (2) "r16.py" interpreted as tests/test_remediation_r16.py (no root r16.py exists). (3) r14 parallel_speed leg failed 2 of 3 isolated samples (2.95x vs 3.0x bound) - reported per-sample as instructed, not suppressed.
RISKS_FOR_AUDITOR: (a) the quarantine view still materializes excluded datasets' queue records (intentional: acceptance lists train/eval/revised only and both levers documented quarantine-untouched) - read the objective's "never write a row" as corpus views + presence; (b) revise_category's harvested_datasets re-recording counts staging bytes of excluded datasets in present_counts/records_saved (unchanged behavior, outside the materialization boundary - HARDEN-1 explicitly scoped the materializer as the single choke point); (c) content_index/canonical_owner claims previously made by an excluded dataset survive by design (never purged invariant) - a formatting variant in a surviving record follows the old owner's split claim; (d) exclusion keys on the presence-row projection `str(rec.get("source_dataset") or "unknown")` - a hypothetical retirement literally recorded for dataset id "unknown" would filter sha-less-provenance rows identically (conservative direction).
UNVERIFIED: QAQC independent re-run and the auditor diff review; production-candidate behavior (fenced, never touched - all evidence is tmp_path fixtures); wall-clock flake frequency of the r14 leg beyond the 3 samples taken here.
=== HANDOFF RETURN ===
