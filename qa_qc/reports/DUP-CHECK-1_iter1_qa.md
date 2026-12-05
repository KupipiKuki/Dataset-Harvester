# DUP-CHECK-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
| --- | --- |
| Task | DUP-CHECK-1 — read-only duplicate audit (`--duplicate-report` / `--duplicate-threshold`) |
| Role | QAQC (Mode A, repo access) |
| Handoff | `handoffs/DUP-CHECK-1_qaqc_handoff.md` (binding) |
| Base commit | dispatch base `1d52093`; HEAD at verification `2e34fc5` (docs-only commits in between — `git diff 1d52093 HEAD --stat` is the QAQC handoff file itself, 144 insertions, so falsification at the recorded base `98d807e` is equivalent) |
| Date | 2026-12-04 |
| Tree state | dirty, uncommitted: `M gemma_dataset_harvester.py`, `M tests/test_remediation_r6.py`, `M tests/test_remediation_r16.py`, `?? tests/test_duplicate_report.py`, `?? qa_qc/reports/DUP-CHECK-1_fixture_probe.py`, `?? qa_qc/reports/DUP-CHECK-1_iter1_coder.md`, `?? qa_qc/reports/DUP-CHECK-1_iter1_orchestrator_verify.md` + this report and its two one-off scripts |
| Provider substitution | the configured `mistral` integration rejects its key (`Invalid API Key`); this execution ran `opencode/glm-5.3-flash` — the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence from the coder (Qwen) is intact; the intended roster stays in the agent frontmatter. |

## 2. Commands run + trimmed output (all run by QAQC this session)

```text
> python -m pytest tests/ -q
796 passed, 1 skipped in 136.57s          FULL_EXIT=0

> python -m pytest tests -q -m "not parallel_speed"
795 passed, 1 skipped, 1 deselected in 106.96s   NOSPEED_EXIT=0   (release-gate split)

> python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
1 passed in 26.50s                        SPEED_EXIT=0

> python -m pytest tests/test_duplicate_report.py -v
28 passed in 14.77s                       DUP_EXIT=0   (every test listed PASSED)

> python -m pyflakes gemma_dataset_harvester.py
(no output)                               PYFLAKES_EXIT=0

> python gemma_dataset_harvester.py --help
HELP_EXIT=0 — usage line: [--duplicate-report] [--duplicate-threshold
DUPLICATE_THRESHOLD]; full help entries for both flags (lines 69-82 of the
captured help).

> python qa_qc/reports/DUP-CHECK-1_iter1_qa_probe.py
QAQC-PROBE OK — all hand-derived expectations matched (fixture rows 9,
exact 1/1, target 10, header 3, near 11; determinism, read-only, lock,
scoping, composition, threshold sensitivity all verified against the
reference MinHash).                 QA_PROBE_EXIT=0

> python qa_qc/reports/DUP-CHECK-1_fixture_probe.py
PROBE_EXIT=0 — estimates hi 1.0 / mid 0.953125 / lo 0.296875; exact 1/1/2,
target 1/10/5, header 2/4/5, near 1/21/7; scan rows 12, views_read 4,
absent 2, empty 1, skipped 2 {MALFORMED_JSONL:1, NON_OBJECT_RECORD:1};
BIG: rows=1200 elapsed=15.90s near=target=candidates=17581, no skips,
truncated=False

> git status --porcelain / git diff HEAD --stat
 M gemma_dataset_harvester.py | 695 +++++++++++...++
 M tests/test_remediation_r16.py | 2 +-
 M tests/test_remediation_r6.py | 2 +-
 3 files changed, 696 insertions(+), 3 deletions(-)
(+ untracked task/evidence files listed in §1; no deletions:
 git diff HEAD --diff-filter=D --name-only is empty)
```

r14 `parallel_speed` samples across the three roles: coder 1 red (in-suite)
/ green isolated; architect green / green; **QAQC green (in-suite, this
session) / green isolated**. Two independent in-suite greens plus three
isolated greens on a test that also failed on the unmodified baseline in a
prior task: machine-load flake, not a regression.

## 3. Per-criterion table

| # | Criterion | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | Scan scoped views; atomic write (sibling .tmp + fsync + os.replace); one-line summary; exit 0; RUN_EXIT_LOCKED (2) with own lock mode; no harvest/network/LLM/state-DB | **MET** | `build_duplicate_report` (`gemma_dataset_harvester.py:8667`) calls `_scan_gate_view` (`:8700`); `_run_duplicate_report` (`:8893`) acquires `_acquire_run_lock(lock_path, "duplicate-report")` (`:8908`, returns `RUN_EXIT_LOCKED`), writes via `_atomic_write_json` (`:8918` — sibling `.tmp` + flush + fsync + `os.replace`, `:3468-3472`), one `LOG.info("Duplicate audit: ...")` line (`:8920`), releases the lock in `finally` (`:8931-8932`). Dispatch `:9318` returns immediately (standalone family, after `--export-check` at `:9313`). Probe: lock refusal rc=2 + no report + holder bytes untouched; success run exits 0 and the lock file no longer exists; `test_state_db_is_never_opened` booby-traps `HarvesterStateDB` and `urlopen`. |
| 2 | Four classes, exact counts, bounded examples; near = MinHash/LSH at threshold, honest caps | **MET** | exact_record keyed on `_canonical_record_json` (`:8719`, `:8778`), target on `full_code` (`:8779`), header on non-blank header (`:8718`, `:8780`), near via `_near_signature`/LSH (`:8353`, `:8727-8756`). My probe reproduced exact 1/1/2 {1,0,0,0}, target 1/10/5 {3,3,3,1}, header 1/3/3 {1,0,2,0}, near 2/11/7 {3,4,3,1} — all hand-derived BEFORE running, near estimates taken from the independent reference `qa_qc/near_dup_measure.py` (Y/Y2 = 0.90625, Y/YLO = 0.421875). `test_examples_bounded_counts_exact` pins 78 exact pairs with 10 capped examples. |
| 3 | Per category + per source minimum fields incl. 4-bucket split; totals; cross_category | **MET** | categories block `:8784-8798` (rows/train/eval + per-class groups/pairs/rows_with_duplicates/pair_split/examples); sources block `:8800-8823` (rows/train/eval, per-class rows_with_duplicates, internal, cross_source, unique_rows); totals `:8825-8879`; cross_category `:8835-8843`. My probe pinned all four buckets for every class and the cross-category block {exact 1, target 4, header 2, near 4}. |
| 4 | Deterministic byte-identical; threshold + version + scan block; capped examples | **MET** | Probe: two in-process runs byte-identical, plus a `-X hash_seed=98765` subprocess byte-identical; no wall-clock field in the document (the report embeds no record content — only `key_digest` refs). `threshold` `:8849`, `harvester_version` `:8848`, `scan` `:8880-8889` with `near.candidate_cap/buckets_skipped_over_cap/candidates_truncated`. `test_deterministic_byte_identical_repeat_runs` + `test_deterministic_under_hash_seed` pin both. |
| 5 | Absent = 0 rows; empty readable = 0 rows; unparseable/non-object skipped + counted | **MET** | `:8694-8725`: absent view → `absent_views += 1` and continue (0 rows); `empty_views` counted when `not found and st_size == 0`; line-level `_scan_gate_view` failures counted per reason, file-level failures (`line=None`, e.g. VIEW_MISSING) excluded from skipped lines but the view contributes 0 rows. Probe scan: rows 9, views_read 4, absent 2, empty 1, skipped 2 {MALFORMED_JSONL:1, NON_OBJECT_RECORD:1}. |
| 6 | `--category` scopes; scope recorded; cross-category 0/N/A when scoped | **MET** | `scope.requested_category/categories` `:8850-8853`; `cross_category.available = len(cats_all) > 1` `:8836`. Probe scoped run: rows 7, categories ["m"], available False, all cross pairs 0, target pairs 6 (= all internal to m). Unknown category fails at `:9219` before any work (`test_scoped_unknown_category_fails_before_work`: no report, no state.db file). |
| 7 | Help documents both flags; exits after writing; composes with nothing else | **MET** | Parser `:9077-9097`; threshold validation `:9196-9199` raises ValueError for 0/-1/1.5 and argparse SystemExit for `abc`, before any file write. Probe composition: `--revise --duplicate-report` → audit runs, `harvest_manifest.json` absent; `--export-check --duplicate-report` → export gate ran (exit 3, `export_gate_report.json` written) and the audit did NOT run (no "Duplicate audit:" line; the deleted report was not recreated) — `--export-check` wins. |
| 8 | Read-only: views, state DB, staging, quarantine bytes unchanged | **MET** | Probe: sha256 digest of every file in the fixture tree (views, staging, quarantine, revised) plus the pre-populated state DB blob before/after — the ONLY new file is `duplicate_report.json`; `test_read_only_views_staging_quarantine_state_db` pins the same. |

## 4. Firsthand checks

```
FIRSTHAND:
  - read model (`build_duplicate_report` uses `_scan_gate_view`; absent=0,
    empty=0, skips counted per reason; no state DB open; no network/LLM)
                  PASS — code read at :8667-8932; `test_state_db_is_never_opened`
                  booby-trap passes; probe scan counts match hand derivation
  - four classes on my OWN fixture (different from the coder's: twin across
    categories, 5-row target group, 3-row header group, near above/below
    threshold, all four split buckets) — counts/groups/rows_with_duplicates/
    buckets verified by hand, near estimates from the reference impl
                  PASS — qa_qc/reports/DUP-CHECK-1_iter1_qa_probe.py, exit 0
  - per-source `internal`/`cross_source` are PAIR counts,
    `rows_with_duplicates`/`unique_rows` are ROW counts, matching the
    `build_duplicate_report` docstring (:8685-8687)
                  PASS — probe pins srcA int {1,6,1,6} / cross {0,4,2,4} /
                  rwd {2,4,2,4} / unique 0 and srcC unique 2 (see DISPOSITIONS)
  - near honesty: MinHash params (64/16×4/4-token/blake2b/bucket-cap-60)
    recorded, coordinate-agreement estimate, candidate cap 2M, bucket-cap
    skips, `candidates_truncated`, `near` documented as a lower bound
    (scan.near.note) while exact/target/header are exact
                  PASS — probe near block + semantics; reference construction
                  is byte-identical (`f"{k}|{shingle}"`, digest_size=8);
                  `test_near_candidate_and_bucket_honesty` + the 1,200-row
                  test (buckets_skipped_over_cap == 3 — the cap bites)
  - determinism: repeat run + `PYTHONHASHSEED` subprocess, byte-identical,
    no wall-clock fields
                  PASS — probe (hash_seed=98765) + both dedicated tests
  - scoping/absent/empty/unparseable
                  PASS — probe scoped run + scan block; all-views-absent test
  - read-only digest (views, staging, quarantine, revised, state DB)
                  PASS — probe: only `duplicate_report.json` appears; DB
                  blob byte-identical
  - lock: held → rc 2 + no report + holder untouched; success releases;
    lock mode `duplicate-report`
                  PASS — probe + `test_lock_mode_is_duplicate_report`
  - composition: `--revise` + audit runs audit only (no manifest);
    `--export-check` + audit → export-check wins, audit does not run
                  PASS — probe (both orders exercised)
  - falsification at 98d807e with only the new test file
                  PASS — 27 failed / 1 passed (see §6); the failing reason
                  is argparse "unrecognized arguments: --duplicate-report"
  - pins/version: two literal-only diffs (live10→live11), SCHEMA_VERSION=9
    unchanged, `qa_qc/probe_findings.py` and `qa_qc/near_dup_measure.py`
    0-line diffs, no test deleted/skipped/xfail
                  PASS
  - EOL/byte-identity: CR=0 on gemma_dataset_harvester.py (LF=9523),
    tests/test_duplicate_report.py (647), test_remediation_r6.py (1143),
    test_remediation_r16.py (1109), DUP-CHECK-1_fixture_probe.py (162),
    and my two probe scripts
                  PASS
```

## 5. Scope / byte-identity / EOL / coverage

- Scope is exactly the expected set: `gemma_dataset_harvester.py` (+695/−3:
  audit section `:8278-8932`, two flags `:9078/:9092`, threshold validation
  `:9196`, dispatch `:9318`, `HARVESTER_VERSION` live11 `:818`), the two
  version pins (one line each, literal-only), plus untracked task/evidence
  files. No deletions, no config changes, no `qa_qc/` tooling change
  (`git diff HEAD -- qa_qc/` = 0 lines; both reference/probe files tracked
  and byte-identical). No new dependency (stdlib only).
- Fences respected: all fixtures ran under `%TEMP%`; `harvested_datasets/`,
  `harvester_state.db`, the ops candidate and the snapshot were never
  referenced. The falsification worktree was removed (directory deleted;
  the stale `.git/worktrees` admin entry hits the same pre-existing Windows
  permission quirk both prior reports documented — main tree unaffected,
  `git worktree list` shows only the main checkout plus the architect's
  earlier stale entry).
- Coverage: not required by the handoff battery; not run.

## 6. Falsification results

`git worktree add %TEMP%\dupcheck1-qaqc-falsify 98d807e` + only
`tests/test_duplicate_report.py` copied in (never `git stash`):

```text
> python -m pytest tests\test_duplicate_report.py -q --rootdir=<wt>
27 failed, 1 passed in 6.31s            FALSIFY_EXIT=1
```

- Failure reason (sampled): `SystemExit: 2` from argparse —
  `python.exe -m pytest: error: unrecognized arguments: --duplicate-report`
  — the flag genuinely does not exist pre-fix. The two explicit pre-fix
  regression proofs (`test_duplicate_flags_are_documented_in_help`,
  `test_cli_writes_report_and_exits_zero`) both fail there.
- The single pre-fix pass is `test_bad_threshold_fails_loud_before_work[abc]`:
  it expects `SystemExit` (argparse float-parse rejection) and pre-fix gets
  a `SystemExit` for the *unknown flag* instead. Post-fix it does real work
  (argparse rejects `abc`; 0/-1/1.5 raise `ValueError` — those three
  variants DO fail pre-fix because they expect `ValueError` and get
  `SystemExit`). Ruling: **not vacuous** — the pre-fix pass is an
  unavoidable artifact of a CLI-boundary test that expects `SystemExit`,
  it masks nothing (27/28 fail, including both flag-surface proofs), and
  the coder and architect identified the same test with the same ruling.

## 7. Failures (QAQC)

None — verdict PASS.

## 8. Open flags for the next role (DISPOSITIONS + FLAGS_FOR_AUDITOR)

```
DISPOSITIONS:
  - exact_record provenance scope (sha/harvested_at included; cross-revision
    copies appear only as target/near)
                  ACCEPT — `semantics.exact_record` states "the whole stored
                  row" and `classes_overlap` states the consequence; this is
                  the useful semantic for a promotion review (identical
                  provenance = true record duplicate; differing provenance is
                  caught by target/near)
  - missing/non-string full_code groups as "" in `target`
                  ACCEPT — documented in `semantics.target`; degenerate-input
                  rule, no live effect on the candidate (every row has a
                  string full_code)
  - pair-vs-row count naming (internal/cross_source = pairs;
    rows_with_duplicates/unique_rows = rows)
                  ACCEPT — definitions are exact and match the canonical
                  docstring; see FLAGS item 1 for the residual operator-
                  readability concern
  - near as a lower bound (LSH recall + bucket cap + candidate cap)
                  ACCEPT — scan.near records candidate_pairs,
                  candidate_cap, buckets_skipped_over_cap,
                  candidates_truncated, verified_pairs and the note; the
                  1,200-row test proves the cap bites and verified == the
                  exact target count there
  - zero-row configured categories in totals.categories
                  ACCEPT — scope view; category blocks carry rows=0 (my
                  probe's `q` category and the test's `gamma`)
  - composition precedence (--revise runs the audit; --export-check wins)
                  ACCEPT — verified firsthand in the probe, both directions
  - 31,647-row performance
                  DEFER — not testable here (candidate fenced); this
                  session's 1,200-row probe sample: 15.90s with 25-line
                  codes (coder 17.97-19.95s, architect 13.3s); hashing cost
                  is linear in rows; the architect runs the candidate audit
                  after the auditor gate
FLAGS_FOR_AUDITOR:
  - The report JSON has no per-source legend distinguishing PAIR counts
    (`internal`, `cross_source`) from ROW counts (`rows_with_duplicates`,
    `unique_rows`) — the distinction lives in the canonical docstring and
    is inferable (pairs ≤ C(rows,2)), but an operator reading only
    duplicate_report.json could misread it. Candidate cheap fix for a
    future iteration: one sentence in `semantics` (e.g. a
    "source_blocks" key). Explicitly not a failure.
  - base/HI MinHash estimate is exactly 1.0 despite one changed token (a
    64-hash signature collision on a 420-shingle set) — a true property of
    the estimator, disclosed by the coder, reproduced here (probe
    "estimates vs base: hi 1.0"); it means `near` can also *overestimate*
    similarity of near-threshold pairs, which the lower-bound note covers
    only for LSH misses. Observation, not a defect: at the promotion scale
    the conservative direction (counting a true duplicate pair as a
    duplicate) is the safe one for review triage.
  - The stale `.git/worktrees/dupcheck1-qaqc-falsify` admin entry (and the
    architect's earlier `dup_check_base_98d807e` entry) could not be
    pruned — pre-existing Windows permission quirk, unrelated to this task.
```

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: DUP-CHECK-1 | ROLE: QAQC | ITERATION: 1 | VERDICT: PASS
FIRSTHAND:
  - battery (full suite 796p/1s FULL_EXIT=0; release-gate split 795p/1s/1
    deselected NOSPEED_EXIT=0; isolated r14 1p/26.50s SPEED_EXIT=0; new
    tests 28p/14.77s; pyflakes 0; --help exit 0 with both flags; coder
    probe exit 0; git status/diff scope clean)  PASS
  - read model = _scan_gate_view (:8700), absent=0/empty=0, skips counted
    per reason, no state DB/network/LLM (booby-trap test)  PASS
  - independent fixture probe (my own tree + reference MinHash estimates
    from qa_qc/near_dup_measure.py): exact 1/1/2 {1,0,0,0}, target 1/10/5
    {3,3,3,1}, header 1/3/3 {1,0,2,0}, near 2/11/7 {3,4,3,1}, cross-cat
    {1,4,2,4}, per-source pair/row counts, scan 9 rows / 4-2-1 views /
    2 skips — ALL hand-derived expectations matched (one initial probe
    mismatch was my own table error: (R3,R5) is a same-source near pair,
    srcB internal.near = 1)  PASS
  - determinism (repeat + PYTHONHASHSEED 98765 subprocess, byte-identical,
    no wall-clock), read-only digest (only duplicate_report.json appears;
    state DB blob identical), lock (rc 2 + no report + holder untouched;
    released on success; mode duplicate-report), scoping (rows 7, cross
    0/N/A), composition (--revise runs audit, no manifest; --export-check
    wins, audit does not run), threshold sensitivity (10 @1.0, 10 @0.95,
    11 @0.90625 inclusive)  PASS
  - falsification at 98d807e worktree + only the new test file: 27 failed /
    1 passed; reason = argparse "unrecognized arguments: --duplicate-report"
    (SystemExit 2); the pass is test_bad_threshold_fails_loud_before_work[abc]
    (expects SystemExit, gets the unknown-flag one pre-fix) — not vacuous,
    masks nothing, same ruling as coder+architect  PASS
  - pins literal-only (live10→live11), schema v9 unchanged, probe_findings
    + near_dup_measure 0-line diffs, no deletions/skips/xfail, CR=0 on all
    new/modified files  PASS
  - r14 samples: coder 1 red in-suite / green isolated; architect green /
    green; QAQC green in-suite / green isolated — documented machine-load
    flake, not a regression; release-gate split green
PROVIDER_SUBSTITUTION: opencode/glm-5.3-flash executed in place of
  mistral/zai-glm-5-3-flash (same GLM-5.3-Flash family; mistral key
  rejected); independence from the coder (Qwen) intact
DISPOSITIONS: exact_record provenance scope ACCEPT; full_code ""-grouping
  ACCEPT; pair-vs-row naming ACCEPT (flag below); near lower-bound honesty
  ACCEPT; zero-row categories ACCEPT; composition precedence ACCEPT;
  31,647-row performance DEFER (architect, fenced)
FLAGS_FOR_AUDITOR: report JSON lacks a per-source pair/row legend
  (docstring-only; cheap semantics fix for a future iteration); base/HI
  estimate exactly 1.0 is a disclosed 64-hash signature collision (safe
  direction for review triage); stale .git/worktrees admin entries from
  falsification worktrees are a pre-existing box quirk
EVIDENCE: qa_qc/reports/DUP-CHECK-1_iter1_qa_probe.py (exit 0),
  qa_qc/reports/DUP-CHECK-1_iter1_qa_calc.py, this report
=== HANDOFF RETURN ===
```
