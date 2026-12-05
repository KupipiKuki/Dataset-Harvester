# DUP-CHECK-1 iteration 1 — coder report

## 1. Header

| Field | Value |
| --- | --- |
| Task | DUP-CHECK-1 — read-only duplicate audit (`--duplicate-report` / `--duplicate-threshold`) |
| Role | CODER (Mode A, repo access) |
| Handoff | `handoffs/DUP-CHECK-1_coder_handoff.md` (binding) |
| Base commit | dispatch base `1d52093` (handoff records `98d807e` — the delta is the docs-only handoff commit; used the current tree per dispatch note) |
| Date | 2026-12-04 |
| Tree state after work | dirty, NOT committed: `M gemma_dataset_harvester.py`, `M tests/test_remediation_r6.py`, `M tests/test_remediation_r16.py`, `?? tests/test_duplicate_report.py`, `?? qa_qc/reports/DUP-CHECK-1_fixture_probe.py` + this report |

## 2. Commands run + trimmed output

### 2.1 Baseline (pre-edit)

```text
> git log --oneline -1        1d5209390021a31c821b04b68764402d0177d5ab
> python -m pytest tests/ -q --collect-only | tail: 769 tests collected in 1.49s
```

(No full baseline suite run before edits: the dispatch states a clean tree at
HEAD and the handoff pins the collection count at 769; the post-edit runs
below reconcile against it: 769 + 28 new = 797.)

### 2.2 Mandatory battery (after all edits)

```text
> python -m pytest tests/ -q
1 failed, 795 passed, 1 skipped in 163.69s (0:02:43)          PYTEST_EXIT=1
FAILED tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup

> python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
1 passed in 28.38s                                            ISOLATED_EXIT=0

> python -m pytest tests/ -q -m "not parallel_speed"
795 passed, 1 skipped, 1 deselected in 105.89s (0:01:45)      NOSPEED_EXIT=0

> python -m pyflakes gemma_dataset_harvester.py
PYFLAKES_EXIT=0                                                (no output)

> python gemma_dataset_harvester.py --help
HELP_EXIT=0 — usage line shows [--duplicate-report] [--duplicate-threshold
DUPLICATE_THRESHOLD]; full help entries present for both flags.

> python -m pytest tests/test_duplicate_report.py -v
28 passed in 21.33s                                          (all green, see §2.3)
```

The single full-suite red is the documented `r14 parallel_speed` wall-clock
flake: it failed inside the loaded suite run, passes in isolation (28.38 s)
and the `-m "not parallel_speed"` leg is fully green (795+1s, exit 0).
Samples reported honestly: this machine produced 1 red sample / 1 green
isolated sample.

### 2.3 New tests standalone

```text
> python -m pytest tests/test_duplicate_report.py -q
28 passed in 20.10s   (re-run: 28 passed in 21.33s with -v; per-test list:
help surface, CLI write+exit0, atomic-writer spy, threshold flag record,
bad-threshold x4 (0/-1/1.5 fail-loud before any file, abc argparse-exit),
four-classes counts, pair-split buckets, near above/below threshold,
near honesty block, per-category blocks, cross-category block, per-source
blocks, byte-identical repeat runs, subprocess PYTHONHASHSEED determinism,
--category scoping, unknown category fails before work, unparseable skip,
all-views-absent zero report, read-only byte proof (views/staging/
quarantine/state DB), state-DB-never-opened + network guard, lock refusal,
lock mode name, composes-with-nothing, bounded examples, 1,200-row bounded
growth + repeat determinism.)

> python -m pytest tests/test_remediation_r16.py -q -k "version or schema_version"
2 passed, 28 deselected in 0.46s     (live11 pin r16:1078)
(the r6:434 pin ran green inside the full-suite pass above)
```

## 3. Per-criterion table

| # | Criterion | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | Scan scoped views, atomic write (sibling .tmp + fsync + os.replace), one-line summary, exit 0; RUN_EXIT_LOCKED (2) with own lock mode `duplicate-report`; no harvest/network/LLM/state-DB writes | **MET** | `gemma_dataset_harvester.py:8893` (`_run_duplicate_report`: `_acquire_run_lock(lock_path, "duplicate-report")` → `RUN_EXIT_LOCKED` on refusal, `_atomic_write_json` (`:3452`) after the scan, one `LOG.info("Duplicate audit: ...")` line, return 0); tests `test_cli_writes_report_and_exits_zero`, `test_report_uses_the_atomic_json_writer` (spy asserts `_atomic_write_json` called exactly once with the report path; no `.tmp` survives), `test_lock_refusal_exits_locked_without_report` (rc==2, report absent, holder untouched), `test_lock_mode_is_duplicate_report` (`modes == ["duplicate-report"]`), `test_state_db_is_never_opened` (HarvesterStateDB + urlopen booby-trapped, run still exits 0), `test_all_views_absent_yields_zero_report` (state DB file never created) |
| 2 | Four classes with exact counts + bounded examples; near = MinHash/LSH over 4-token shingles at threshold (default 0.9), deterministic, reference `qa_qc/near_dup_measure.py`, candidate/bucket-cap honesty | **MET** | `:8337` `_dup_digest`, `:8353` `_near_signature` (blake2b(f"{k}\|{shingle}"), 64 hashes, 4-token shingles, <5-token fallback — same construction as the reference), banding 16×4 + bucket cap 60 at `build_duplicate_report` (`:8725`-ish LSH block), `_aggregate_exact_class` `:8444` / `_aggregate_near_class` `:8547`; tests `test_all_four_classes_on_hand_verified_fixture` (exact 1 pair / target 10 / header 4 / near 21 — all hand-derived, §4.1), `test_near_above_and_below_threshold` (MID estimate 0.953125 counted at 0.9, dropped at 1.0; LO estimate 0.296875 never), `test_near_candidate_and_bucket_honesty` (params + candidate/bucket/truncation fields), `test_examples_bounded_counts_exact` (13-row header group: pairs==78 exact, examples==10 capped) |
| 3 | Per category + per source minimum fields incl. 4-bucket pair split; totals; cross_category | **MET** | report assembled at `:8838`+ (categories block: `rows/train/eval/classes.<cls>.{groups,pairs,rows_with_duplicates,pair_split,examples}`; sources block: `rows/train/eval/rows_with_duplicates/internal/cross_source/unique_rows`; `totals`, `cross_category`); tests `test_pair_split_buckets` (all four buckets non-zero in the header class; exact numeric pins for all four classes), `test_per_category_blocks`, `test_per_source_blocks` (src_a internal/cross/unique pins), `test_cross_category_block` (target 4, near 6) |
| 4 | Deterministic byte-identical reports; threshold + version + scan block recorded; capped examples, exact counts | **MET** | no wall-clock fields (asserted in `test_deterministic_byte_identical_repeat_runs` — byte-equality across two CLI runs + key scan for generated_at/updated_at/started_at; content hashes are blake2b, lists sorted; `test_deterministic_under_hash_seed` proves cross-process stability under `PYTHONHASHSEED` via `-X hash_seed=12345`); report carries `threshold` (`:8852`), `harvester_version` (`:8851`, pinned live11 in `test_cli_writes_report_and_exits_zero`), `scan` (`:8911`) with `near.candidate_cap/buckets_skipped_over_cap/candidates_truncated` |
| 5 | Absent view = 0 rows; empty readable view = 0 rows; unparseable/non-object lines skipped and counted in scan | **MET** | absent short-circuit + `_scan_gate_view` reuse (`:8677`–`:8713` in `build_duplicate_report`; file-level `VIEW_MISSING` failures with `line=None` are not counted, line failures are); tests `test_unparseable_lines_skipped_and_counted` (`skipped_reasons == {"MALFORMED_JSONL":1,"NON_OBJECT_RECORD":1}`, rows unaffected), `test_per_category_blocks` (gamma rows==0), `test_all_views_absent_yields_zero_report` |
| 6 | `--category` scopes; report records scope; cross-category counts 0/N/A when scoped | **MET** | `scope.requested_category` / `scope.categories` (`:8854`), `cross_category.available` False + pairs all 0 (§4.1 semantics note); tests `test_category_scoping` (only alpha in categories, totals.rows 10, target pairs 6 = internal-only, cross 0/N/A), `test_scoped_unknown_category_fails_before_work` (ValueError before any DB/report write) |
| 7 | `--help` documents both flags; exits after writing; composes with nothing else | **MET** | parser `:9078` / `:9092`, dispatch `:9318` (returns immediately after `_run_duplicate_report`, like `--export-check`); battery §2.2 help output; tests `test_duplicate_flags_are_documented_in_help` (also the pre-fix regression proof), `test_composes_with_nothing_else` (`--revise --duplicate-report` runs only the audit; no manifest) |
| 8 | Read-only proof: views, state DB (if present), staging, quarantine bytes unchanged | **MET** | test `test_read_only_views_staging_quarantine_state_db`: sha256 per-file digest map before/after a CLI run — the ONLY new file is `duplicate_report.json`, every view/staging/quarantine/revised byte and the pre-populated state DB blob identical |

## 4. Firsthand checks

### 4.1 Views → rows mapping reproduced from `_scan_gate_view` (handoff §6)

Read `gemma_dataset_harvester.py:7502`-`:7573` directly: records are
`(1-based line, rec)` over the newline-exact split (`re.split(r"\r\n|\r|\n")`,
counting blank lines), a row is usable only with a non-blank `source_dataset`
and a non-sentinel `sha`; per-line failure reasons are MALFORMED_JSONL /
NON_OBJECT_RECORD / NONSTANDARD_NUMBER / PARSER_LIMIT / UNUSABLE_SOURCE_FIELD
/ UNUSABLE_REVISION_FIELD, and a missing file yields `{"line": None, "reason":
"VIEW_MISSING"}`. The audit reuses exactly this scanner (no second parser); it
maps "absent view = 0 rows" by skipping the file-level failure entries and
counting only line-level skips. `qa_qc/probe_findings.py` and
`qa_qc/near_dup_measure.py` were not modified (`git diff --stat` empty for both).

### 4.2 Hand-verified fixture (probe `qa_qc/reports/DUP-CHECK-1_fixture_probe.py`)

Probe output (verbatim, trimmed) — every count below was derived by hand from
the fixture table in the probe docstring BEFORE reading the report:

```text
estimates vs base: hi 1.0 | mid 0.953125 | lo 0.296875
exact_record: groups=1 pairs=1   rwd=2  split={ssss:1}
target:       groups=1 pairs=10  rwd=5  split={3,3,3,1}     (BASE rows: C(5,2)=10)
header:       groups=2 pairs=4   rwd=5  split={1,1,1,1}     ("# HP" trio + "# H1" twin)
near:         groups=1 pairs=21  rwd=7  split={10,5,5,1}    (10 target +5 HI +5 MID +1 HI/MID)
near pairs @ 1.0: 15 | @ 0.9/0.7/0.5: 21   (MID is the above/below witness, LO below-always)
alpha: rows=10 (train 7, eval 3) target 6 / near 15; beta: rows 2 all-zero; gamma: rows 0
cross_category: {exact_record:0, target:4, header:0, near:6}
sources: src_a rows 8 internal {1,6,1,15} cross {0,4,2,6} unique 1
         src_b rows 2 header internal 1 cross 2 unique 0; src_c rows 2 cross {0,4,0,6} unique 1
SCAN: rows 12, views_read 4, absent 2, empty 1, skipped 2 {MALFORMED_JSONL:1, NON_OBJECT_RECORD:1}
```

All matched the hand-computed expectations, including the full-record-vs-target
distinction (lines 1/5 exact twins; line 3 same code, different header -> target
only) and all four pair-split buckets. The test module pins the same tree
(gamma eval absent, beta eval present-empty → in the tests views_read 5, absent
1, empty 2).

### 4.3 >=1,000-row fixture (unbounded-growth check)

Probe, 1,200 rows × 25-line codes: `elapsed 19.95s/17.97s`, near 17581 ==
target 17581, candidates 17581, buckets_skipped 0, truncated False.
Test fixture (`test_near_dup_bounded_on_thousand_row_fixture`), 1,200 rows ×
6-line codes: builder run measured separately: `elapsed 3.42s`;
`candidates 18481, verified 17581, buckets_skipped_over_cap 3, truncated
False` — the bucket cap genuinely bites (shared-arithmetic shingles collide a
few band buckets past 60 members; every skipped bucket contains only low-
similarity cross-variant pairs, so verified == the exact target count).
Candidates stay linear-ish (18,481 << rows²/2 = 719,400). Production note: at
31,647 rows with ~175-shingle codes the reference-parameter hashing costs
roughly 8–10 minutes (same order as `qa_qc/near_dup_measure.py`).

## 5. Scope / byte-identity / EOL / coverage

- **Scope**: only the files in §1 changed. `git diff --stat`:
  `gemma_dataset_harvester.py | 695 +++...`, `tests/test_remediation_r16.py | 2 +-`,
  `tests/test_remediation_r6.py | 2 +-`; untracked: `tests/test_duplicate_report.py`,
  this report, the probe. No `qa_qc/` tooling change, no config change, no new
  dependencies (stdlib `hashlib/json/re/os` already imported; no `itertools`
  needed — pair loops are inline).
- **Fences**: `harvested_datasets/`, `harvester_state.db`, the ops candidate and
  `SNAP-20261203-PROD-BASE` were never referenced by any command (all fixtures in
  pytest `tmp_path`/session temp); `git status --porcelain` shows them untouched.
  `qa_qc/probe_findings.py` byte-identical (`git diff` empty).
- **EOL audit**: CR=0, LF-only on every new/modified text file —
  `gemma_dataset_harvester.py CR=0 LF=9523`, `tests/test_duplicate_report.py
  CR=0 LF=647`, `tests/test_remediation_r6.py CR=0 LF=1143`,
  `tests/test_remediation_r16.py CR=0 LF=1109`,
  `qa_qc/reports/DUP-CHECK-1_fixture_probe.py CR=0 LF=162`.
- **Version**: `HARVESTER_VERSION = "0.9.0-live11"` (`:818`) with changelog
  comment; schema stays `SCHEMA_VERSION = 9` (no DB change). Pins updated
  deliberately at `tests/test_remediation_r6.py:434` and
  `tests/test_remediation_r16.py:1078`.
- **Coverage**: not required by the handoff battery; not run.

## 6. Falsification results

`git worktree add %TEMP%\dupcheck-falsify 98d807e` + only
`tests/test_duplicate_report.py` copied in, never `git stash`:

```text
> pytest tests/test_duplicate_report.py -q            (at 98d807e)
27 failed, 1 passed in 14.29s        (exit 1)
targeted: test_duplicate_flags_are_documented_in_help FAILED,
test_cli_writes_report_and_exits_zero FAILED —
"python.exe -m pytest: error: unrecognized arguments: --duplicate-report"
(SystemExit 2 from argparse — the right reason)
> -v PASSED scan: the single pass is test_bad_threshold_fails_loud_before_work[abc]
— it merely expects an argparse SystemExit, which the unknown OPTION also
raises pre-fix. Every behavioral test (27/28) fails pre-fix; the two
help/flag-surface proofs fail for the documented reason.
> git worktree list → main checkout only (worktree dir deleted; the stale
.git/worktrees admin entries are a pre-existing Windows lock quirk on this
box — earlier tasks' worktrees show the same prune failure).
```

## 7. Findings / deviations (coder self-report)

1. **Near scoring is the MinHash coordinate-agreement ESTIMATE** (exactly the
   reference's `jaccard(a,b)`), not exact set Jaccard: the handoff names
   near-dup "an estimate" and pins the reference implementation; memory stays
   O(rows×64). Consequence documented in the report's `semantics` +
   `scan.near.note`: `near.pairs` is a lower bound (LSH recall ~0.999 at/above
   the threshold banding point, 1.0 for exact-code pairs; bucket-cap skips
   recorded). Firsthand artifact: the HI pair's estimate is exactly 1.0
   (signature collision of a 4-of-420-shingle change under 64 hashes — a
   true property of the estimator, reproduced in §4.2).
2. **Read model = the gate's `_scan_gate_view`**, so lines with nonstandard
   numbers / parser limits / unusable source-or-revision fields are ALSO
   skipped-and-counted (superset of criterion 5's "unparseable/non-object");
   attribution-free rows cannot be duplicated "per source" anyway. The scan
   block itemizes every reason.
3. **`groups` for the near class = connected components (union-find)** of the
   verified pair edges — equivalence groups are undefined for a similarity
   relation; documented in the function docstring.
4. **Per-source `internal`/`cross_source` are per class** (criterion 3's
   "per-class rows_with_duplicates plus internal and cross_source counts"
   read per-class for all three).
5. Classes overlap (every target pair is a near pair at 1.0; every
   exact_record pair is a target pair) — stated in report `semantics`
   ("must not be summed") and pinned by the fixture tests.
6. Missing/blank header participates in no header group; missing full_code
   groups as `""` (reference semantics). Both recorded in `semantics`.

No existing test was weakened: the two pins changed are the mandated literal
version strings. No new dependency. `--retire-source`/export-gate/policy/
config untouched.

## 8. Open flags for the next role (QAQC)

- The `r14 parallel_speed` leg's load-sensitivity means the full-suite battery
  may flip red/green between samples; the governing distinction is
  `-m "not parallel_speed"` (green) + isolated run (green) — both reported.
- `test_deterministic_under_hash_seed` spawns one subprocess (~1 s);
  `test_near_dup_bounded_on_thousand_row_fixture` is the slowest new test
  (~13 s for two full report runs); the whole file: ~21 s.
- The exact pre-fix falsification recipe (worktree at `98d807e`, only this
  file added) should reproduce: 27 failed / 1 passed (§6 for the exception).
- On the production candidate the architect will note `near` counts ≈
  `target` counts for exact-code families (LSH recall 1.0 there) and bucket-
  cap skips > 0 only for oversized same-signature buckets — the scan block
  distinguishes them.
- The report embeds `harvester_version` live11; a corpus scanned pre-fix has
  no comparable artifact (nothing to migrate).

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: DUP-CHECK-1 | ROLE: CODER | ITERATION: 1 | VERDICT: DONE
FILES_CHANGED: gemma_dataset_harvester.py (M: DUP-CHECK-1 audit section :8301-8925,
  two parser flags :9078/:9092, threshold validation :9196, dispatch :9318,
  HARVESTER_VERSION live10->live11 :818); tests/test_remediation_r6.py (M: :434
  pin); tests/test_remediation_r16.py (M: :1078 pin); tests/test_duplicate_report.py
  (new, 28 tests); qa_qc/reports/DUP-CHECK-1_fixture_probe.py (new, one-off probe);
  qa_qc/reports/DUP-CHECK-1_iter1_coder.md (this report)
TESTS_ADDED: tests/test_duplicate_report.py — 28 tests covering all four classes
  with hand-verified counts, all four pair-split buckets + cross-category,
  per-source internal/cross/unique, threshold above/below (mid 0.953125, lo
  0.296875, t=1.0 drop), determinism (repeat runs + PYTHONHASHSEED subprocess),
  --category scoping + absent/empty views, unparseable skip+scan count,
  read-only byte proof incl. state DB, never-opened/never-networked guards,
  lock refusal (rc 2, no report) + lock mode name, help surface, composition
  refusal, bounded examples (10) with exact counts (78), 1,200-row bounded-
  growth + repeat-determinism
APPROACH: reused _scan_gate_view as the sole read model (absent=0 rows,
  line-level skips itemized in scan.skipped_reasons); exact classes grouped by
  canonical-JSON/full_code/header with inclusion-exclusion pair splits (no pair
  enumeration, examples capped with early exit); near adapted from
  qa_qc/near_dup_measure.py into the module (blake2b per-permutation minhash,
  64/16x4/4-token/bucket-cap-60, coordinate-agreement estimate >= threshold,
  candidate cap 2M + truncation flags); report assembled from sorted scopes/
  categories/sources with union-find components as near groups; _atomic_write_json
  for the write; standalone lock-guarded action after --export-check
PROBES: qa_qc/reports/DUP-CHECK-1_fixture_probe.py — hand-derived fixture fully
  matched the report (exact 1, target 10 {3,3,3,1}, header 4 {1,1,1,1}, near 21,
  cross target 4/near 6, scan skips {MALFORMED:1, NON_OBJECT:1}); 1,200-row run
  3.42s (test shape) / ~18-20s (25-line codes), candidates 18481 verified 17581,
  bucket-cap skips 3, truncated False; falsification worktree at 98d807e: 27/28
  fail (argparse "unrecognized arguments: --duplicate-report"), the two help/flag
  proofs fail for the right reason
DEVIATIONS: (1) near scored by MinHash coordinate agreement (the reference's
  estimator), not exact set Jaccard — handoff calls near "an estimate", honesty
  fields recorded; (2) gate-read model also skips nonstandard-number/
  parser-limit/unusable-field lines (superset of criterion 5, counted per reason);
  (3) near `groups` defined as connected components; (4) per-source
  internal/cross_source reported per class. None contract-breaking.
RISKS_FOR_AUDITOR: HI-pair estimate 1.0 is a signature collision (416/420
  shingles intact — true near value, estimator artifact, documented); on
  production-scale long codes the audit costs minutes-to-~10 min (reference
  parameters, per-k blake2b); totals.categories counts config categories with
  zero rows (scope view, not row view); --revise + --duplicate-report resolves
  to the audit (branch order like --export-check) — intentional.
UNVERIFIED: production-candidate run (31,647 rows — architect, fenced here);
  read-only-filesystem behavior of the atomic write (not required); LSH recall
  for pairs in (threshold, ~0.9) band at threshold < 0.9 (intrinsic estimate
  property, flagged in scan.near.note)
BATTERY: pytest tests/ -q -> 1 failed(r14 parallel_speed flake; isolated PASS
  28.38s; -m "not parallel_speed" -> 795 passed 1 skipped 1 deselected exit 0),
  pyflakes exit 0, --help exit 0 (both flags listed), new file 28 passed
=== HANDOFF RETURN ===
```
