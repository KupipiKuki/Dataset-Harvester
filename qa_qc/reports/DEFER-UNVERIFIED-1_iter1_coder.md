# DEFER-UNVERIFIED-1 iteration 1 — CODER report

## 1. Header

- Task: `DEFER-UNVERIFIED-1` — recoverable deferral lever (`--defer-source`
  + `deferred_sources` ledger + `deferred/` archive + gate section) for the
  five blocked/unverified sources.
- Role: CODER (implementation + regression tests + evidence).
- Execution mode: A (repo access).
- Base: handoff records `941b520`; dispatched HEAD `fede8b9` (docs-only
  handoff-commit delta — implemented against the current tree).
- Date: 2026-12-05 (UTC).
- Tree state after work: DIRTY, not committed (per contract):

```
 M gemma_dataset_harvester.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_near2.py
 M tests/test_remediation_r13.py
 M tests/test_remediation_r15.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_retire_source.py
?? qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md
?? tests/test_defer_source.py
```

## 2. Commands run + trimmed output

### 2.1 Baseline collect (before any edit)

```
python -m pytest tests/ -q --collect-only
-> 797 tests collected in 0.87s
```

(Handoff expected 796 at `941b520`; observed 797 on the current tree —
see DEVIATIONS.)

### 2.2 Full battery — `python -m pytest tests/ -q`

```
825 passed, 1 skipped in 122.85s (0:02:02)        [run 1]
825 passed, 1 skipped in 137.62s (0:02:17)        [run 2, -rs]
```

The single skip is pre-existing and environment-gated:
`SKIPPED [1] tests\test_remediation_r15.py:402: could not import
'dataset_freshness_auditor'` (importorskip design; not a weakening).
Collected total = 826 = 797 baseline + 29 new.

### 2.3 Battery without the known flake leg — `-m "not parallel_speed"`

```
824 passed, 1 skipped, 1 deselected in 99.72s (0:01:39)
```

### 2.4 The flake leg isolated — `python -m pytest tests/test_remediation_r14.py -q -k parallel_speed`

```
1 passed, 21 deselected in 27.53s
```

(Also passed inside both full runs above — samples: full run 1 PASS,
full run 2 PASS, isolated PASS.)

### 2.5 `python -m pyflakes gemma_dataset_harvester.py`

```
(no output) exit code 0
```

`pyflakes tests/test_defer_source.py gemma_dataset_harvester.py` also 0.

### 2.6 `python gemma_dataset_harvester.py --help`

Exit code 0; the four flags are documented (usage lines):

```
[--duplicate-report [PATH]]
[--defer-source DATASET_ID]
[--defer-note RATIONALE]
[--deferred-by IDENTITY]
```

### 2.7 `python -m pytest tests/test_defer_source.py -v`

```
collected 29 items
...all PASSED...
29 passed in 4.57s
```

## 3. Per-criterion table

| # | Criterion (condensed) | Verdict | Evidence |
|---|---|---|---|
| 1 | Views stripped byte-verbatim, atomically, all revisions; archive `<cat>/deferred/<slug>@<sha>__<stamp>.jsonl` (train then eval, file order, raw bytes); provenance with counts/line-map/sha/bytes/profile/identity/note/UTC/status/verification_attempts; slug safety + assert under `deferred/` | MET | `gemma_dataset_harvester.py:8319` (`_strip_dataset_view_rows`), `:8599` (`_defer_archive_path` incl. under-`deferred/` guard), `:8573` (dot-collapsing slug); tests `test_defer_moves_all_rows_and_archives_them_byte_exact`, `test_defer_provenance_line_map_points_at_the_original_lines`, `test_defer_archive_integrity_matches_ledger_and_sidecar`, `test_defer_slug_path_safety_keeps_archives_under_deferred` (6 adversarial ids incl. `..`, `a/b/../c`, `c:\d`, `\|`, whitespace) all PASS |
| 2 | `deferred_sources` ledger with all named fields, PK (dataset_id, category), schema v9→v10 safe on fresh + existing DBs | MET | `gemma_dataset_harvester.py:1253` (CREATE TABLE), `:1869/:1979/:1991` (set/get/list), `:779` (`SCHEMA_VERSION = 10`); tests `test_defer_ledger_fields_are_complete` (PK text + every field + UTC parse), `test_fresh_db_carries_the_deferred_sources_ledger`, `test_existing_v9_db_migrates_in_place` (drop table + user_version=9 → reopen → table back, retired+state rows intact, CLI works), `test_ledger_validators_fail_loud` |
| 3 | `--export-check`: deferred dataset no longer a contributor; top-level `deferred_sources` section (scoped, key always present, archive/evidence); gate exits 0 when it was the only blocker; gate logic unchanged | MET | `gemma_dataset_harvester.py:7992` + `:8136` (section), verdict machinery untouched (diff adds no gate-logic lines); tests `test_export_check_drops_deferred_contributor_and_adds_section`, `test_gate_exits_zero_only_after_the_deferral` (3→0, real revision `502570...`, archive bytes == removed blob), `test_defer_and_retire_sections_are_independent` |
| 4 | Idempotent 0-row no-op (no rewrite/archive/ledger change); re-materialization → NEW archive (distinct stamp), ledger updated, old archive kept, `deferral_history` chains prior sha | MET | `gemma_dataset_harvester.py:8700`-area no-op branch + history chain in `_run_defer_source`; tests `test_defer_is_idempotent_no_archive_or_ledger_churn` (deferred/ listing + ledger dict identical), `test_rematerialization_new_archive_ledger_update_history_chain` (third event chains BOTH priors), `test_defer_state_known_but_viewless_records_zero_row_event` |
| 5 | Staging, sidecars, quarantine, revised, state rows untouched; fully-deferred view emptied, never deleted | MET | tests `test_defer_moves_all_rows_and_archives_them_byte_exact` (`eval.jsonl` exists, b""), `test_export_check_drops_deferred_contributor_and_adds_section` (staging+sidecar+state survive); firsthand §4.1 byte-diff proves only 2 views changed |
| 6 | Lock mode `defer-source`; RUN_EXIT_LOCKED(2) under held lock with nothing moved/created; exits after action; note/by required, validated before any lock/DB/archive work | MET | `gemma_dataset_harvester.py:8659` (`_run_defer_source` validation order), `:10027` (standalone dispatch); tests `test_defer_refuses_under_a_held_harvest_lock` (no DB file, no deferred/, then proceeds after release), `test_defer_lock_mode_is_defer_source` (modes == ["defer-source"]), `test_defer_requires_note_and_identity`, `test_defer_requires_nonblank_dataset_id`, `test_defer_is_offline_no_hub_client` |
| 7 | `--duplicate-report PATH` optional input: validate DUP-CHECK-1 schema/mode + `sources[dataset_id]`; store block as duplicate_profile; absent → null + note; invalid/missing-source → loud failure, no view/archive/ledger change | MET | `gemma_dataset_harvester.py:8619` (`_load_defer_duplicate_profile`, pre-lock); tests `test_duplicate_report_valid_block_stored_everywhere`, `test_duplicate_report_absent_stores_null_with_note` (column is SQL NULL), `test_duplicate_report_invalid_or_missing_source_fails_loud` (6 variants × nothing touched), `test_duplicate_report_path_alone_is_refused`, `test_duplicate_report_bare_flag_with_defer_is_refused`, `test_bare_duplicate_report_still_runs_the_audit` |
| 8 | `--help` documents all four flags; action read-only apart from views/archive/ledger/report | MET | §2.6 output; test `test_defer_flags_are_documented_in_help`; firsthand file-diff shows writes confined to views + `deferred/*` + `export_gate_report.json` + state DB |
| 9 | live11→live12, SCHEMA_VERSION 9→10, deliberate pins updated without weakening | MET | `gemma_dataset_harvester.py:851` + `:779`; pins: near2:223/226 (→10), r13:878 (→10), r15:1403-1406 (table set + `deferred_sources`), r16:1078 (→live12), r6:434 (→live12), plus `test_retire_source.py:491` (→10) and `test_duplicate_report.py:185` (→live12) — the last two were NOT in the handoff's five-file list but literal-pin the same constants (see DEVIATIONS); full suite green (§2.2) |

## 4. Firsthand checks

### 4.1 Fixture tree → defer → exact change-set (`qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py`)

Clean gate + staging + pinned sidecar + quarantine.jsonl + revised.jsonl +
a prior SRC-RETIRE-1 row, then deferring `CodeT5SmallCAPS/CAPS_Python`.
Observed (full stdout retained in the script run):

```
PRE gate rc: 0 | contributors: ['CodeT5SmallCAPS/CAPS_Python', 'iamtarun/...'] | deferred_sources key present: True
changed files: ['python\\eval.jsonl', 'python\\train.jsonl']
added files:  ['python\\deferred\\CodeT5SmallCAPS_CAPS_Python__22731b252a@70d4...715__20261205T052521701637Z.jsonl', '...jsonl.provenance.json']
removed files: []
LEDGER row: {... 'revision': '70d4d73872f42366c00cddbc578259ad386ea715', 'rows_deferred_train': 1, 'rows_deferred_eval': 1,
  'archive_sha256': '2cd474efd68e...880ceb29', 'archive_bytes': 323, 'duplicate_profile': None, 'status': 'pending-verification'}
staging + sidecar + quarantine + revised bytes: UNTOUCHED
POST gate rc: 0 | contributors: ['iamtarun/...'] | deferred: ['CodeT5SmallCAPS/CAPS_Python'] | retired still: ['org/already-retired']
```

Only views + archive + sidecar + ledger changed; the report changed only
on the explicit `--export-check` re-run.

### 4.2 Re-materialization proven

Same script, after a fake compaction re-added rows:

```
archives after re-materialization: ['...__20261205T052521701637Z.jsonl', '...__20261205T052521766353Z.jsonl']
NEW archive bytes == re-materialized rows: True
deferral_history now: ['2cd474efd68e']
RE-MATERIALIZATION: second archive created, first preserved, ledger upserted, history chained
FIRSTHAND: ALL PASS
```

First archive + first sidecar verified byte-identical to their pre-event
contents; the ledger still holds ONE row pointing at the new archive.

### 4.3 Views→contributor mapping and the retire byte filter reproduced

Reproduced against the fixture, not trusted from the handoff: pre-defer
gate groups `CodeT5SmallCAPS/CAPS_Python` as a contributor; post-defer it
is gone while its state row/staging/sidecar remain (tests
`test_export_check_drops_deferred_contributor_and_adds_section`,
`test_gate_exits_zero_only_after_the_deferral`). The refactor keeps
`_retire_strip_view_rows` delegating to the shared core; the entire
41-test retire+duplicate-report suite passes unchanged
(`41 passed in 23.52s`).

## 5. Scope / byte-identity / EOL / coverage

- Scope: 8 files modified, 2 added (module, new tests, 7 test files incl.
  the two extra pin re-pins, 1 firsthand script, this report). No
  config, probe, or workflow changes; `git diff --stat`:
  `756 insertions(+), 36 deletions(-)`.
- Fences: checkout `harvested_datasets/`, `harvester_state.db`, the ops
  candidate and `SNAP-20261203-PROD-BASE` untouched (all test/firsthand
  I/O under `%TEMP%`/`tmp_path`; `git status` shows no such paths).
- EOL audit: CR=0 in every new/modified text file (probed byte counts,
  all 0 — module, both new files, all six touched test files).
- Byte-identity of survivors: proven per §3/1 and §4.1 (the retire
  discipline reused via the shared core, not re-implemented).

## 6. Falsification results

`git worktree add %TEMP%\defer-falsify 941b520 --detach`, copied ONLY
`tests/test_defer_source.py` into it (never `git stash`):

- Pre-fix module contains zero occurrences of `defer-source`
  (Select-String count 0).
- `python -m pytest tests/test_defer_source.py -q` →
  **28 failed, 1 passed in 9.93s**, failing for the right reason:
  `error: unrecognized arguments: --defer-source org/defer ...` and the
  usage block absent of the flags; the schema/table tests fail on
  `user_version`/missing attribute.
- The single pass is `test_bare_duplicate_report_still_runs_the_audit`
  — by design (it guards the DUP-CHECK-1 flag reshape, not the new
  lever). The help test fails pre-fix. Requirement "at least one test
  fails pre-fix" satisfied 28× over.
- Worktree checkout removed afterwards (`git worktree list` shows it
  gone; `.git/worktrees` admin-dir prune hit the repo's pre-existing
  Windows "Permission denied" pattern shared by seven older task
  worktrees — checkout itself deleted).

## 7. Failures

None open. Red surfaces fixed during implementation (fixture mkdir
parents, gate fixture missing empty `eval.jsonl` → VIEW_MISSING, slug
`..` substring surviving `_sanitize_dataset_id` — fixed in the module,
not by relaxing the test).

## 8. Open flags for the next role

1. **Flag-shape change**: `--duplicate-report` moved from `store_true`
   to `nargs="?" const=True` to serve BOTH the bare-flag audit
   (DUP-CHECK-1 contract, 41 suite tests green) and the DEFER input-PATH
   form this handoff's command specifies; standalone PATH without
   `--defer-source` is refused loudly pre-work. QAQC may want to probe
   argparse edge combos.
2. **Two pin files beyond the handoff's list** (`test_retire_source.py`,
   `test_duplicate_report.py`) — literal `== 9`/`live11` pins re-pinned
   deliberately; zero assertions removed/weakened.
3. **Counts**: baseline 797 (not 796), 29 new tests (not 28) → 826
   collected, 825 passed + 1 pre-existing environment skip. The handoff's
   "824 = 796 + 28" arithmetic did not match the tree.
4. Crash-window ordering: archive + sidecar are written BEFORE the view
   rewrite and ledger upsert; a crash between steps can orphan an
   additive archive (no data loss; a re-defer completes the event). Same
   non-transactional multi-file shape as SRC-RETIRE-1, documented in the
   module block comment.
5. Compaction re-materialization boundary inherited from retirement:
   a later harvest can re-add rows; the operator re-defers (new archive,
   chained history). Hardening compaction against the ledger remains
   out of scope (same ruling as SRC-RETIRE-1).
6. `revision` (not `sha`) is the ledger column name, per this handoff's
   field list — deliberate divergence from the retire ledger's `sha`.

=== HANDOFF RETURN ===
ROLE: CODER
TASK: DEFER-UNVERIFIED-1 (iteration 1)
VERDICT: DONE
BASE: fede8b9 (handoff base 941b520 + docs-only delta)
FILES_CHANGED: gemma_dataset_harvester.py (+720/-16 area: module docstring, SCHEMA_VERSION 10, HARVESTER_VERSION live12, deferred_sources table + set/get/list, shared _strip_dataset_view_rows core, _run_defer_source + helpers, gate report section, CLI flags + dispatch + pre-work validations); tests/test_remediation_near2.py; tests/test_remediation_r13.py; tests/test_remediation_r15.py; tests/test_remediation_r16.py; tests/test_remediation_r6.py; tests/test_retire_source.py (pin re-pin only); tests/test_duplicate_report.py (pin re-pin only)
TESTS_ADDED: tests/test_defer_source.py — 29 tests, all PASS (`collected 29 items`, `29 passed in 4.57s`)
BATTERY (observed): pytest tests/ -q -> 825 passed, 1 skipped (pre-existing r15 importorskip); -m "not parallel_speed" -> 824 passed, 1 skipped, 1 deselected; r14 parallel_speed isolated -> 1 passed; pyflakes gemma_dataset_harvester.py -> exit 0, silent; --help -> exit 0, shows --defer-source DATASET_ID / --defer-note RATIONALE / --deferred-by IDENTITY / --duplicate-report [PATH]
ACCEPTANCE: criteria 1-9 MET with evidence in qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md §3
PROBES: firsthand fixture script qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py -> FIRSTHAND: ALL PASS (only views changed, archive+sidecar added under deferred/, ledger+report updated, staging/sidecar/quarantine/revised/state byte-untouched; re-materialization -> second archive, first preserved, history chained). Falsification: worktree at 941b520 + only the new test file -> 28 failed, 1 passed, failing on unknown-flag/unrecognized-arguments for the right reason. EOL audit: CR=0 in all 10 touched text files. Scope: git status clean of config/probe/fence paths; candidate untouched.
DEVIATIONS: (1) handoff expected 796 baseline + 28 new = 824; observed baseline 797 and wrote 29 tests -> 826 (825 passed + 1 pre-existing skip); (2) two extra literal-version pins updated beyond the handoff's five-file list (test_retire_source.py:491, test_duplicate_report.py:185) — without them the suite is red; no assertion weakened; (3) --duplicate-report reshaped to nargs="?" to carry the handoff's PATH form while keeping DUP-CHECK-1's bare-flag form byte-for-byte working (PATH-without-defer and bare-flag-with-defer refused pre-work); (4) defer of a state-known but viewless dataset records a 0/0 event with an EMPTY archive (mirrors the retirement precedent); (5) archive slug additionally collapses dot-runs (a raw ".." survives _sanitize_dataset_id) to satisfy the "no raw '..'" letter while keeping the injective hash suffix.
RISKS_FOR_AUDITOR: multi-file per-category action is atomic per file, not transactional across files (crash window leaves an additive orphan archive — no row loss); compaction can re-materialize rows and the operator must re-defer (new archive, chained deferral_history) — hardening compaction against the ledger stays out of scope per the SRC-RETIRE-1 precedent; the --duplicate-report flag-shape change touches DUP-CHECK-1's CLI surface (41 retire/dup tests green).
UNVERIFIED: execution against the live ops candidate and the five real sources (fence: operator executes post-QA; the candidate was never touched); a future verification/--restore pass consuming the archive (explicitly out of scope); the real candidate duplicate_report_candidate.json ingestion (fence — only schema-identical fixtures were ingested).
TREE: dirty, uncommitted, ready for independent QAQC.
