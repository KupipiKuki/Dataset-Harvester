# P0/P1 remediation (report 2026-12-02) - QA/QC audit of implemented code

Repo: `O:\Data\Programming\Github\Dataset Harvester`
Commit under test: `bcccb3b` (main) - "P0/P1 remediations (report 2026-12-02)"
Reference: `docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md` (reviewed 2026-12-02, base `0fe4f13`, harvester `0.9.0-live7`)
Environment: Windows (win32), CPython 3.14.6, Datasets 5.2.0, huggingface_hub 1.33.0, pytest 9.2.0, pyflakes 4.1.0 - identical to the report's stated review environment.

## VERDICT: PASS (with observations)

Every implemented item matches the report's change/acceptance text, the commit's quantitative
claims reproduce exactly, and the report's live evidence was independently reproduced. The
remediations fail closed where the report demands it: the current 30,237-record corpus is
correctly NOT exportable until requalified - intended behavior, not a regression.

## 1. Battery independently re-run

| Check | Result | Commit claim | Match |
|---|---|---|---|
| `pytest tests -q -m "not parallel_speed"` | **703 passed, 1 skipped, 1 deselected** (~45 s) | "suite 704 green" (703 + 1 skip) | yes |
| `pytest tests/test_remediation_p0.py tests/test_remediation_p1.py -q` | **25 passed** | "25 new tests" | yes |
| Falsification: the 25 new tests against pre-remediation code (`bcccb3b~1` code in a throwaway worktree) | **23 failed, 2 passed**; the 2 passes are behavior-preservation guards (internal-bug-stays-loud, cache-hit-on-identical-inputs), expected to pass on old code | - | tests are load-bearing, not vacuous |
| `pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | clean | clean | yes |
| `qa_qc/probe_findings.py --expect-fixed` | **0/13 confirmed, exit 0** | 0/13 | yes |
| `coverage run ... -m pytest` + `report --fail-under=85` | **98%** statement coverage (2057 stmts, 47 missed) | CI gate >= 85% | yes |
| Skip reason | `test_remediation_r15.py:402` auditor canary (`dataset_freshness_auditor` absent) - pre-existing, same as prior cycles | - | ok |

## 2. Item-by-item against the report

- **P0-1 revision pinning - implemented as specified.** `_open_dataset_stream` passes
  `revision=` on every open attempt and on both metadata seams (signature-probed via
  `inspect.signature`, so pre-P0 loader doubles keep working); the bulk open must resolve the
  same (split, config) as the schema decision or the dataset records `LOAD_ERROR` with a
  "restarting qualification" detail and stages nothing (`test_bulk_shape_mismatch_...`);
  `provenance.v1` sidecar per (dataset, revision) written atomically with staging (revision,
  split, split_role, config, `source_row_locator`, `transform_version`, scan counts,
  optional `probe_error`) and purged with superseded versions
  (`test_provenance_sidecar_written_and_superseded_purged`, `test_revision_reaches_both_preview_and_bulk_opens`).
- **P0-2 split-role policy - implemented as specified.** `SPLIT_ROLE_POLICY` defaults
  (train aliases `train`/`training`; holdout `test`/`validation`/`val`/`dev`/`eval`/`evaluate`/`holdout`),
  config-overridable, DEFAULT-BOTH in `categories.yaml` and `configs/production_categories.yaml`.
  Fallback chooser refuses holdout names (holdout-only source -> no fallback -> `LOAD_ERROR`);
  pre-bulk guard withholds holdout-shaped canonical streams; unknown roles (`filedata`) allowed
  but flagged via the sparse `split_role` payload signal.
  **Live reproduction:** joining the published train views to state on (category, source, sha)
  yields exactly the report's **25 held-out rows (12 test / 10 dev / 3 validation)** and
  **449 `filedata` rows** - the pre-remediation corpus still contains them (re-export is a
  release action); new harvests cannot add them, and the export gate blocks them
  (`HOLDOUT_SPLIT` precedes even an explicit allow decision - evaluation-protection precedence).
- **P0-3 strict export gate - implemented and verified live.** Ran
  `python gemma_dataset_harvester.py --config configs/production_categories.yaml --export-check`:
  **98/98 contributors BLOCKED, all `LEGACY_PROVENANCE`, 30,237 rows considered, exit 3**
  (physics 13/13, matching the commit note). Verdict order in `build_export_gate_report`:
  STATE_MISSING -> REVISION_STALE -> LEGACY_PROVENANCE -> HOLDOUT_SPLIT -> per-revision explicit
  decision (`license_decisions` ledger, schema v7, `--decide-license`) -> missing/custom/ambiguous
  -> REVIEW (blocks) -> allowlist -> POLICY_RESOLVED. Note: the production allowlist still contains
  `other`, but `_license_review_kind` classifies `other` as `custom` BEFORE the allowlist check,
  so custom licenses still require review - ordering neutralizes the permissive entry as required.
  Live state DB confirms schema v7 with 0 decisions recorded.
- **P1-5 stream isolation - implemented as specified.** Mid-scan expected read errors
  (`OSError`/`EOFError`/`ValueError`/`RuntimeError` on the `next()` pull only) -> `LOAD_ERROR`
  with `phase=scan` + `rows_scanned`, stream closed, previous contribution kept, category
  continues; non-expected errors stay loud at category level; truncation-probe errors recorded
  as `probe_error` instead of a silently "untruncated" verdict; preview stream closed in a
  `finally` on all paths.
- **P1-7 composite cache fingerprint - implemented as specified.** `v2:` keys compose version +
  sorted columns + union of observed feature types + resolved split/config + model + SHA-256 of
  the prompt text. Live DB: 231 legacy column-array keys, 0 v2 keys - exactly the designed
  one-time re-consultation on the next run; identical-input cache hits preserved (tested).
- **P1-6 partial - as claimed.** Java commented out of the production roster pending JAVA-1;
  README leakage guarantee narrowed to the tested split invariants and cross-references the
  report and `--export-check`.
- **Deferred items genuinely absent, as the commit documents:** no generation-directory/pointer
  machinery (compaction still rewrites the four JSONL views - P1-4 open); QA dedup still
  target-only hashing (P1-6 core open); `live/preflight.py` untouched (P2 open); optimization
  plan untouched.

## 3. Observations (non-blocking)

1. **Revision pinning is signature-probed, not enforced.** A loader without a `revision` kwarg
   silently proceeds unpinned while the sidecar still records the discovery SHA. With
   `datasets` >= 2.19 (installed 5.2.0) `load_dataset` accepts `revision`, so production is
   pinned and the bulk shape-gate catches split/config drift; only a same-shape content change
   behind an amnesiac loader would slip. Suggest a startup probe of the real loader or a
   docstring caveat.
2. **The release gate is doing its job, but the corpus is fully blocked.** All 98 contributors
   are `LEGACY_PROVENANCE`; no `--decide-license` review has been performed yet
   (`license_decisions` empty). Promotion requires the re-harvest/requalification pass from the
   report's delivery order step 1, plus review of the 449 `filedata`-role rows.
3. **Process hygiene:** `qa_qc/cycle_log.md` has no entry for this 2026-12-02 cycle (every prior
   cycle has one); the commit message is currently the only record. The `--export-check` run
   wrote `harvested_datasets/export_gate_report.json` (gitignored, designed output); the tracked
   tree is clean.

## 4. Bottom line

The implemented remediations are faithful to the report, fail closed where required, are guarded
by 25 non-vacuous tests (23 fail on pre-remediation code), and the full battery (703 passed + 1
skipped, pyflakes clean, probes 0/13, 98% coverage) reproduces green on the report's stated
environment. Remaining release blockers are operational, not code: requalify the legacy corpus
under the new provenance/license gate and resolve the `filedata`-role review before any promotion.
