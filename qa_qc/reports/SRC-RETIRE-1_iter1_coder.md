# SRC-RETIRE-1 iteration 1 — coder report

## 1. Header

| Field | Value |
| --- | --- |
| Task | SRC-RETIRE-1 — `--retire-source` operator CLI lever + `retired_sources` ledger + export-gate surfacing |
| Role | CODER (Mode A, repo access) |
| Handoff | `handoffs/SRC-RETIRE-1_coder_handoff.md` (binding), operator ruling `qa_qc/reports/PRODUCTION_REQUALIFICATION_operator_report.md` §6.2 |
| Base commit | dispatch base `8bb744c` (HEAD at work start; handoff records `3509e73` — docs-only delta, used current tree per dispatch note) |
| Date | 2026-12-04 (UTC timestamps in probe output show 2026-12-05T01Z) |
| Tree state after work | dirty, NOT committed: `M gemma_dataset_harvester.py`, `M tests/test_remediation_{near2,r13,r15,r16,r6}.py`, `?? tests/test_retire_source.py`, `?? qa_qc/reports/SRC-RETIRE-1_fixture_probe.py` + this report |

## 2. Commands run + trimmed output

### 2.1 Baseline battery (pre-edit, to characterize the environment)

```text
> python -m pytest tests/ -q          # run 1 (no edits yet)
1 failed, 754 passed, 1 skipped in 96.68s
FAILED tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup
> python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
1 passed in 25.35s                    # passes in isolation -> wall-clock flake under suite load
```

The r14 speedup test measures simulated 4-worker vs serial wall-clock ratio and is
load-sensitive; it failed inside the full suite on the UNMODIFIED tree and passes in
isolation (observed twice, baseline and after the change).

### 2.2 Mandatory battery (after all edits)

```text
> python -m pytest tests/ -x -q
........................................................................ [ 93%]
.................................................                        [100%]
768 passed, 1 skipped in 103.72s (0:01:43)
PYTEST_EXIT=0

> python -m pyflakes gemma_dataset_harvester.py
PYFLAKES_EXIT=0                        # no output

> python gemma_dataset_harvester.py --help
HELP_EXIT=0
  [--retire-source DATASET_ID]
  [--retire-note RATIONALE]
  [--retired-by IDENTITY]
  --retire-source DATASET_ID   ... (full help entries present)
```

Test arithmetic: baseline suite = 756 collected (754+1f+1s); now 769 collected
(768+1s) = +13 (`tests/test_retire_source.py`).

### 2.3 New tests standalone + targeted pins

```text
> python -m pytest tests/test_retire_source.py -q
13 passed in 2.63s

> python -m pytest tests/test_remediation_r15.py::test_migration_v4_to_v5_preserves_every_field_full_compare tests/test_remediation_r14.py -q
23 passed in 30.86s
```

## 3. Per-criterion table

| # | Criterion | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | CLI removes every (dataset, category) row from train/eval views, atomic temp+rename, other rows byte-for-byte incl. line endings | **MET** | `gemma_dataset_harvester.py:8058` (`_retire_strip_view_rows`: (content,terminator) segment filter, `open(tmp,"wb")` + fsync + `os.replace`), `:8128` (`_run_retire_source`); `tests/test_retire_source.py::test_retire_removes_all_rows_preserving_everything_else_byte_exact` (mixed CRLF/LF, unterminated tail, blank, torn line, raw U+2028 payload — survivor bytes asserted equal to the original minus retired segments, across BOTH revisions); probe §4.1 below (real writer CRLF file) |
| 2 | `retired_sources` ledger (dataset, category, revision at retirement, rows removed per view, retired_by, note, retired_at UTC) + schema migration safe on fresh + existing DB | **MET** | `gemma_dataset_harvester.py:752` (`SCHEMA_VERSION = 9`, docstring at `:726` documents the deliberate v8→v9 bump + why), `:1179` (table, PK (dataset_id,category), NOT NULL retired_by/note), `:1665`/`:1733`/`:1753` (set/get/list); tests `test_fresh_db_carries_the_retired_sources_ledger`, `test_existing_v8_db_migrates_in_place` (DROP + user_version=8 → reopen → table back, version 9, data intact, CLI retires on the migrated DB), `test_ledger_validators_fail_loud` |
| 3 | Subsequent `--export-check` no longer counts the retired dataset as a contributor; report surfaces the retirement with rationale | **MET** | `gemma_dataset_harvester.py:7735` (report key), `:7875` (population from the ledger, scoped categories), `:8239` (console line); test `test_export_check_drops_retired_contributor_and_surfaces_the_ledger`: pre rc=0 contributors `["org/keep","org/retire"]` → post rc=0 contributors `["org/keep"]`, `retired_sources[0]` carries sha/counts/note/retired_by; probe output §4.1 |
| 4 | Idempotent: re-retiring succeeds as a 0-row no-op without corrupting the ledger | **MET** | `gemma_dataset_harvester.py:8159` (no-op branch: existing ledger row + 0 removed → no rewrite, no ledger touch); tests `test_retire_is_idempotent_no_ledger_churn` (views byte-identical, ledger row incl. retired_at equal to the first event, count==1) and `test_ledger_re_records_after_a_re_materialization` (a re-retirement that DOES remove rows re-records — one row, fresh counts) |
| 5 | Staging not deleted; quarantine view untouched | **MET** | The lever touches only `train.jsonl`/`eval.jsonl`: `gemma_dataset_harvester.py:8155-8156`; test 1 asserts staging file + provenance sidecar + `quarantine.jsonl` + `revised.jsonl` bytes unchanged; gate test asserts staging/sidecar/state row still present after retirement |
| 6 | Run-lock discipline (distinct lock mode), exits after retirement, composable with nothing else | **MET** | `gemma_dataset_harvester.py:8146` (`_acquire_run_lock(lock_path, "retire-source")`), dispatch `:8623` returns after the action; tests `test_retire_refuses_under_a_held_harvest_lock` (RUN_EXIT_LOCKED, refusal names pid 4242, nothing removed, DB not created, lock released after success), `test_retire_requires_note_and_identity` (flag validation before any lock/DB work), `test_retire_sweep_all_categories_records_only_where_present` (no --category sweeps configured categories, records only where the dataset is actually present) |

## 4. Firsthand checks

### 4.1 Fixture probe (handoff §6 — "reproduce the gate claims yourself")

`qa_qc/reports/SRC-RETIRE-1_fixture_probe.py` (one-off per fence §8, temp dir outside
the checkout) — output verbatim (trimmed):

```text
PROBE newline discipline: train.jsonl raw bytes end b'r": "# d"}\r\n'
PROBE pre-retirement contributors: ['org/drop', 'org/keep'] (rows_considered=3, retired_sources=[])
RETIRED org/drop [physics] revision shaD: removed 1 train + 1 eval row(s) from the exported views ...
PROBE post train records: ['org/keep']; eval empty=True exists=True
PROBE ledger row: {"dataset_id": "org/drop", "category": "physics", "sha": "shaD", "rows_removed_train": 1,
  "rows_removed_eval": 1, "retired_by": "probe-identity", "note": "probe: upstream train split removed",
  "retired_at": "2026-12-05T01:13:28.025969+00:00"}
PROBE post-retirement contributors: ['org/keep']; retired_sources: ['org/drop']
PROBE idempotent: rc=0 ledger unchanged=True
PROBE-OK ... ; PROBE_EXIT=0
```

Confirmed firsthand by reading `_run_export_check`/`build_export_gate_report`
(`gemma_dataset_harvester.py:8211/:7667-7876`) and with the probe: contributors are
grouped from the MATERIALIZED views only (`:7751-7767`), so a dataset with zero view
rows
contributes nothing; the emptied-but-present view is valid to the strict scanner
(an empty readable view is valid — `VIEW_MISSING` only when the file is gone, hence
the lever empties, never deletes). Also confirmed: on this Windows checkout the
writer emits CRLF view lines, and the filter preserved them verbatim.

### 4.2 Binding-context line numbers re-derived (handoff's were stale)

`_run_export_check` is at `:8211` (handoff said ~7786 — shifted by the ~470 lines this
task added above it plus the dispatch delta); `_recovery_delete_dataset_rows` at
`:7378`; `SCHEMA_VERSION` at `:752` (pre-edit 726). Pre-edit positions matched the
dispatch's ~7786/~7186 notes.

## 5. Scope / byte-identity / EOL / coverage

- **Scope**: production-data fences respected — `harvested_datasets/`,
  `harvester_state.db`, `configs/production_categories.yaml`, the ops candidate dir and
  `SNAP-20261203-PROD-BASE` were never referenced by any command run here (all fixtures
  in pytest `tmp_path` / session temp). `git status`: exactly the files in §1.
- **Files changed** (`git diff --stat`): `gemma_dataset_harvester.py` +484/−~13,
  5 test-pin files (11/6/6/5/2 lines), 2 new files (554 + 94 lines).
- **EOL/encoding audit** (§8.2 discipline): CR=0 and UTF-8 decodable on ALL eight
  new/modified text files — observed: `gemma_dataset_harvester.py: CR=0 LF=8830`,
  `tests/test_retire_source.py: CR=0 LF=554`, near2 `CR=0 LF=562`, r13 `CR=0 LF=1117`,
  r15 `CR=0 LF=2165`, r16 `CR=0 LF=1109`, r6 `CR=0 LF=1143`, probe `CR=0 LF=94`.
- **ensure_ascii=False pairing preserved**: the lever never re-serializes JSONL lines —
  it filters raw byte segments, so the reader/writer contract is untouched; no second
  record write path was added (the byte-verbatim writer exists solely because reuse of
  `_atomic_write_jsonl` would re-serialize (losing foreign-line bytes) and
  `_atomic_write_lines` would normalize terminators — both violate criterion 1's
  byte-for-byte requirement; the temp+fsync+os.replace discipline and `.tmp` sibling
  naming are identical to those helpers).
- **Pins updated deliberately (allowed by handoff §3 + dispatch)**:
  `SCHEMA_VERSION == 8`→`9` at `tests/test_remediation_near2.py:223,226` and
  `tests/test_remediation_r13.py:878`; `HARVESTER_VERSION == "0.9.0-live9"`→`"0.9.0-live10"`
  at `tests/test_remediation_r16.py:1078` and `tests/test_remediation_r6.py:434`;
  r15's migrated-table SET gained `"retired_sources"` (`test_remediation_r15.py:1403-1406`).
  No assertion was weakened, removed, or xfailed; every updated pin still pins exactly
  (the table-diff test remains an exact-set equality, extended by the new ledger).
- **Coverage**: no coverage tool was requested by the handoff battery; the 13 tests
  exercise every new function (`_retire_strip_view_rows`, `_run_retire_source`,
  `set/get/list_retired_sources`, the report section, the CLI flags/dispatch) and each
  of the six acceptance criteria (table §3).

## 6. Falsification results

1. **Pre-fix binary red**: with `git stash push -- gemma_dataset_harvester.py` (test
   file untracked, original module from HEAD), `pytest tests/test_retire_source.py -q`
   → **`13 failed in 3.27s`** (argparse `unrecognized arguments: --retire-source`,
   missing `retired_sources` table, `SCHEMA_VERSION==9` pin). After `git stash pop` the
   same 13 pass. Regression proof satisfied (dispatch + handoff §6).
2. **Emptying-vs-deleting**: probe shows `eval.jsonl` `exists=True` with empty bytes
   post-retirement and the gate still scans it cleanly (no VIEW_MISSING failure).
3. **No-op path**: blank/unmatched views are not rewritten
   (`test_retire_never_rewrites_when_nothing_matches` — undecodable byte run survives
   byte-identical and cannot be attributed to the dataset).
4. **Required-evidence flags**: `test_retire_requires_note_and_identity` — blanks/None
   raise `ValueError` before any lock file or DB file is created (asserted).

## 7. Failures

None outstanding. One pre-existing environment flake observed:
`test_remediation_r14.py::test_full_seven_category_run_parallel_speedup` failed in the
first two full-suite runs (before and after the change) and passed in isolation and in
the final `-x` battery run — wall-clock ratio test, machine-load sensitive, unrelated
to this change (fails identically on the unmodified baseline).

## 8. Open flags for the next role

1. **Compaction boundary (documented, deliberately out of scope)**: a LATER harvest's
   `_compact_category` rebuilds the views from staging and would re-materialize a
   retired dataset's rows (staging is preserved by criterion 5). The ruling's order is
   retire → check → promote, and the ledger re-record test (§3 #4,
   `test_ledger_re_records_after_a_re_materialization`) covers the re-retirement
   semantics. Hardening compaction to consult `retired_sources` is a scope decision for
   the auditor/architect, not this handoff.
2. **Ledger no-op semantics chosen**: an idempotent re-retirement (0 rows removed,
   existing ledger row) leaves the ledger COMPLETELY untouched (original event's
   counts/retired_at survive); a re-retirement that removes rows re-records the fresh
   event (upsert). Documented at `gemma_dataset_harvester.py:8159-8165` (lever branch)
   and `set_retired_source`'s docstring (`:1665-1689`, upsert note at `:1683`).
3. **HARVESTER_VERSION bump** (live9→live10): made per the constant's own R-9 contract
   ("bumped per remediation task that changes observable behavior") so a gate report
   carrying `retired_sources` is not stamped with a code state that lacked it; pins
   updated with it. Not explicitly requested by the handoff — flagged as a deliberate
   decision.
4. **Retirement does not itself fail the gate** (post-retire `--export-check` exits 0
   when all survivors resolve): the ruling excludes sources rather than blocking on
   them; the report section makes the exclusion visible. If the auditor prefers an
   informational non-zero, that is a policy call outside the stated criteria.
5. Candidate execution (the 9 real retirements) is the operator's step per §4 of the
   handoff — this task only ships the lever + evidence chain.

## 9. === HANDOFF RETURN === block

```text
=== HANDOFF RETURN ===
TASK: SRC-RETIRE-1
ROLE: CODER
MODE: A (repo access)
BASE_COMMIT: 8bb744c (dispatch base; handoff recorded 3509e73 — docs-only delta)
VERDICT: DONE
FILES_CHANGED:
  - gemma_dataset_harvester.py — SCHEMA_VERSION 8->9 (retired_sources ledger, additive-table migration documented), HARVESTER_VERSION live9->live10, retired_sources table + set/get/list_retired_source methods, _retire_strip_view_rows + _run_retire_source, --retire-source/--retire-note/--retired-by CLI flags + standalone dispatch, export-gate report retired_sources section + console line
  - tests/test_remediation_near2.py — SCHEMA_VERSION literal pins 8->9 (docstring updated)
  - tests/test_remediation_r13.py — SCHEMA_VERSION literal pin 8->9
  - tests/test_remediation_r15.py — migrated-table exact-set pin extended with "retired_sources"
  - tests/test_remediation_r16.py — HARVESTER_VERSION pin live9->live10
  - tests/test_remediation_r6.py — HARVESTER_VERSION pin live9->live10
TESTS_ADDED: tests/test_retire_source.py — 13 tests: help-surface pre-fix regression proof; byte-exact view-row removal (mixed CRLF/LF, torn/blank/unterminated/U+2028 survivors, both revisions) + staging/sidecar/quarantine/revised untouched; no-match never rewrites; idempotent no-op (views+ledger untouched); re-materialization re-record; export-check contributor drop + report section (valid ALLOWED fixture both sides); sweep-without-category records only where present; state-known/viewless records 0/0; held-lock RUN_EXIT_LOCKED (nothing removed, DB untouched) + lock release; required --retire-note/--retired-by before any lock/DB work; fresh-DB + existing-DB v8->v9 migration incl. CLI use after migration; ledger validators.
APPROACH: Standalone lock-guarded operator action in the --recover/--decide-license family (mode "retire-source", exits after itself). Views are the contributor authority — the lever filters the materialized train/eval files at the RAW-BYTE level (content+terminator segments per the newline-exact reader model; a row retires exactly when its JSON object's str(source_dataset) equals the id, the gate's own grouping key; unparseable/undecodable/other-source lines are preserved verbatim) and empties, never deletes, a fully-retired view. Atomic sibling-.tmp + fsync + os.replace per the _atomic_write_* discipline. The retirement event lands in a new retired_sources ledger (schema v8->v9 via the established CREATE-TABLE-IF-NOT-EXISTS additive migration; PK (dataset, category), NOT NULL retired_by/note; revision-at-retirement from the state row, view-row fallback). The export-gate report gains a top-level retired_sources section (scoped categories) plus a console line; the gate itself is unchanged (read-only ledger surfacing).
PROBES:
  - qa_qc/reports/SRC-RETIRE-1_fixture_probe.py (exit 0): firsthand fixture DB/output tree reproducing views->contributor mapping, CRLF byte discipline of the real writer, ledger contents, report section, idempotency (handoff §6 requirement — not trusted from the handoff's line numbers)
  - Mandatory battery (observed): pytest tests/ -x -q -> 768 passed, 1 skipped, exit 0; pyflakes gemma_dataset_harvester.py -> exit 0, silent; --help -> exit 0, lists --retire-source/--retire-note/--retired-by
  - Falsification: new tests vs pre-fix module (git stash) -> 13 failed, exit 1
  - EOL audit: CR=0 + UTF-8 on all 8 new/modified text files (counts in report §5)
DEVIATIONS:
  - Chose SCHEMA_VERSION bump (v8->v9) over version-held additive — matches the v7/v8 precedent and the handoff's first alternative; documented at gemma_dataset_harvester.py:726-751.
  - Bumped HARVESTER_VERSION (live9->live10) per the constant's R-9 contract (report surface now code-dependent); 2 test pins updated deliberately.
  - View rewrite is a NEW byte-verbatim atomic writer (_retire_strip_view_rows) rather than reuse of _atomic_write_jsonl/_atomic_write_lines: both existing writers would alter surviving-line bytes (re-serialization / terminator normalization), violating criterion 1's byte-for-byte + line-ending clause. Same temp+fsync+os.replace discipline, same .tmp sibling naming — flagged honestly against "do not invent a second write path".
  - --retire-note/--retired-by REQUIRED (non-blank): an exclusion without attributable rationale is not evidence; ledger columns are NOT NULL accordingly.
  - Dispatch placement: retire runs as a standalone action inside the P0-3 group (before --export-check) — combining flags follow the established silent-precedence convention (like --recover + --export-check today); no new composition guard was added.
RISKS_FOR_AUDITOR:
  - Compaction can re-materialize retired rows on a FUTURE harvest (staging is deliberately preserved per criterion 5); the ruling's order is retire -> check -> promote and the gate report surfaces the ledger for cross-checking. Compaction-side ledger enforcement was NOT in the acceptance criteria and needs an owner decision if wanted.
  - test_remediation_r14 wall-clock speedup test is machine-load flaky (failed in two full-suite runs on BOTH baseline and modified trees; passed in isolation and in the final -x battery).
  - Idempotent re-retirement leaves the ledger untouched by design; only a re-retirement that removes rows re-records.
UNVERIFIED:
  - Execution against the real ops candidate tree and the 9 ruled-out sources (operator step post-QA; forbidden to the coder by fence §8).
  - End-to-end behavior on Linux CRLF-vs-LF writer output (tests assert per-platform writer bytes; the filter is terminator-agnostic by construction — observed on win32 only).
=== END HANDOFF RETURN ===
```
