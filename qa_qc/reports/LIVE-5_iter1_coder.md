# LIVE-5 — iteration 1 — CODER report

Task: fall back to the first available split/config on `Bad split` /
`Config name is missing` stream-open failures (2026-11-30 QA passes lost
92 of 114 QA `LOAD_ERROR` rows to `Bad split`, plus 7 to
`Config name is missing`). Base commit `e5acc9b`.

## FILES CHANGED

- `gemma_dataset_harvester.py` — LIVE-5 seams + `_open_dataset_stream`
  choke point + `_preview_fetch` tuple extension + coordinator wiring
  (plan-item split/config, bulk open, schema_json signals) +
  `HARVESTER_VERSION` -> `0.9.0-live7` (+ docstring/comment).
- `tests/test_remediation_live5.py` — NEW, 14 regression tests
  (choosers, retry state machine, 3 end-to-end recoveries, 4 degradation
  shapes, healthy path, bulk reuse, EMPTY_DATASET surface, taxonomy pin).
- `tests/test_remediation_r6.py` — version literal :434 ->
  `0.9.0-live7` (the pinned manifest run-header check).
- `tests/test_remediation_r16.py` — version literal :1076 ->
  `0.9.0-live7`.
- `qa_qc/reports/LIVE-5_iter1_coder.md` — this report.

Nothing else was touched (tree audit byte-identity: the only changes are
the declared ones; see DEVIATIONS for the two parent-session planning
docs that were already modified before this iteration started).

## APPROACH

Root cause: both stream-open sites hard-coded `split="train"` (preview
worker + bulk open), so readable datasets that expose another split name
or require a config load-errored. Fix: one choke point
`_open_dataset_stream(loader, ds_id, split="train", config=None)` opens
the stream and, on a "bad split" / "config name is missing" error,
consults the optional module seams `hf_get_dataset_split_names` /
`hf_get_dataset_config_names` and retries ONCE per fallback class
(split-then-config order, hard ceiling of 3 opens per call), raising the
LAST exception when everything fails and degrading to the original
stream error when a seam is missing or raises. `_preview_fetch` returns
`(rows, error, split, config)`; the coordinator adopts the resolved
choice onto the plan item before the verdict phase and passes
`item.split`/`item.config` to the bulk open; the accepted-verdict and
EMPTY_DATASET recordings carry `"split"` (always) and `"config"` (only
when chosen) as informational schema_json signals, and LOAD_ERROR never
carries them (the bounded error detail stands). `name=` is passed to the
loader only when config is not None, so every existing test double's
`(ds_id, split, streaming)` signature keeps working.

## ACCEPTANCE CRITERIA (work-plan row LIVE-5)

1. "recovered datasets harvest" — `test_bad_split_falls_back_end_to_end`
   (loader raises `ValueError("Bad split: train. Available splits:
   ['test']")` for train, seam `["test"]` -> status HARVESTED, 1 dataset
   harvested), `test_config_missing_falls_back_end_to_end` (retry passes
   `name="default"` -> HARVESTED), `test_full_chain_config_then_split_
   harvested_records_both` (both classes in one dataset, 3 preview opens
   + bulk open, HARVESTED).
2. "the chosen split/config recorded in `schema_json`" — same tests
   assert `payload["split"] == "test"` / `payload["config"] ==
   "default"`; `test_empty_dataset_records_split_and_config_choice`
   pins the EMPTY_DATASET surface; `test_healthy_train_no_seam_call_
   no_name_kwarg` pins split="train", no "config" key. Recording is
   NEVER on LOAD_ERROR: `test_no_fallback_available_records_load_error_
   with_original_detail` asserts no "split"/"config" keys there.
3. "no fallback -> unchanged `LOAD_ERROR`" — the four degradation
   shapes: no fallback (`splits=[]`), failing retry (retry's detail
   recorded, not the original), missing seam (None), raising seam —
   all assert status LOAD_ERROR with the correct bounded detail and no
   crash (`test_no_fallback_available...`, `test_failing_fallback_
   retry_records_retry_detail`, `test_missing_seam_records_load_error_
   no_crash`, `test_raising_seam_records_load_error_no_crash`).
4. "tests" — 14 new tests, all red on the base module (FALSIFICATION
   below); full suite green.
5. "no status/taxonomy change" — `test_load_error_status_and_frozen_
   taxonomy_unchanged`: `_KNOWN_STATUS_CODES` still 11 codes,
   `TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR", "LOAD_ERROR")`, the
   no-fallback dataset records plain LOAD_ERROR and the recovered one
   plain HARVESTED. No new status, no taxonomy edit anywhere in the diff.
6. "live re-run shows the recovery" — operator step after APPROVE (the
   recovered datasets need their LOAD_ERROR rows deleted / backoff to
   pass before needs_harvest re-runs them). NOT executed here (fences:
   no live harvests).

## VERIFICATION

- `python -m pytest tests -q` -> **676 passed, 1 skipped in ~70s**
  (662 baseline + 14 new; the brief's "673 (662 + 11)" assumed 11 new
  tests — 14 landed, all green; see DEVIATIONS).
- `python -m pyflakes gemma_dataset_harvester.py tests
  qa_qc/probe_findings.py` -> **exit 0** (no output).
- `python qa_qc/probe_findings.py` -> **0/13 suspected defects
  confirmed, exit 1** (expected default-mode semantics: nonzero once
  every probe is fixed).
- `python qa_qc/probe_findings.py --expect-fixed` -> **SENTINEL: all
  probes fixed (0 confirmed) - exit 0**.
- `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,
  tests/test_remediation_r6.py,tests/test_remediation_r16.py" ...` ->
  FAIL only on the parent session's pre-existing `LIVE_WORK_PLAN.md` /
  `COMPLETION_SUBPLAN.md` edits (DEVIATIONS); with those two declared
  in --expect -> **TREE AUDIT: PASS (scope, byte-identity, eol)**.

## FALSIFICATION

- `git worktree add %TEMP%\live5-falsify e5acc9b` (base commit; base
  `tests/conftest.py` came with the worktree).
- Copied in ONLY `tests/test_remediation_live5.py`.
- `python -m pytest tests/test_remediation_live5.py -q` -> **14 failed,
  0 passed** (every new test red on the pre-fix module; each touches a
  LIVE-5 seam/helper that does not exist at `e5acc9b`).
- Worktree removed (`git worktree remove --force` + metadata prune;
  `git worktree list` shows only the main checkout). No stash used.

## NOTES FOR THE AUDITOR (flagged as requested)

- **Retry order/limit**: at most ONE retry per fallback class, checked
  split-class first on each failed attempt, hard ceiling THREE loader
  opens per `_open_dataset_stream` call (pinned by
  `test_open_dataset_stream_bounded_at_three_attempts`). One deliberate
  generalization: the spec sentence described split-then-config for a
  split-origin failure; the implementation applies the same per-class
  rule symmetrically, so a config-origin failure that is answered by a
  Bad-split error also gets its one split retry (still <= 3 opens, one
  retry per class either way). A fallback whose resolved name equals the
  already-tried one (`chosen != current_split` / `chosen_cfg !=
  current_config`) is not retried — it re-raises the original error.
- **Recording surface** (flag for ratification): split/config are
  INFORMATIONAL schema_json keys on the accepted-verdict
  (HARVESTED/HARVESTED_DUP_ONLY/HARVESTED_EMPTY) and EMPTY_DATASET
  recordings — "split" always, "config" only when a config was chosen
  (sparse-flag idiom), appended AFTER the verdict merge so a map cannot
  shadow them, and recorded from the values the consumed bulk stream
  actually used (`record_split/record_config`), not merely the preview
  choice. LOAD_ERROR carries neither key (error_detail stands). These
  keys are not statuses, change no re-eligibility, and are absent from
  the manifest-entry projection except via schema_json passthrough.
  EMPTY_DATASET's schema_json is therefore no longer None/{} for a
  license-note-free dataset (it now always carries "split") — no test
  pinned the old empty shape; flagged in case a downstream consumer
  treats schema_json presence as signal.
- **Bulk-open fallback honesty**: the bulk open goes through the same
  choke point, so if the hub starts refusing the preview-resolved shape
  mid-run (rare), the bulk open gets its own one-shot fallback and the
  schema_json records what was ACTUALLY consumed.
- **Purity**: `_open_dataset_stream` touches no DB/summary/log — the
  preview worker (pool thread when workers > 1) may run the seam calls;
  the plan-item adoption happens only on the coordinator thread.

## DEVIATIONS

1. **Test count / suite total**: 14 new tests (brief estimated 11, brief
   floor was ">= 10") -> suite is 676 passed + 1 skipped, not 673 + 1.
   Everything else in the battery matches the expected shapes.
2. **Tree audit --expect**: the brief's exact command FAILs on
   `LIVE_WORK_PLAN.md` and `COMPLETION_SUBPLAN.md` — both were ALREADY
   modified in the working tree before this iteration began (the parent
   session's planning-doc edits: the LIVE-5 task row and the
   "adopted, in cycle" note; visible in the spawn-time `git status`).
   They are outside my fences and I did not touch them. Re-running the
   audit with those two declared in --expect yields PASS (scope /
   byte-identity / eol). The auditor should either commit those parent
   docs with the LIVE-5 change or account for them in the audit command.
3. **`except Exception` on the seams**: per the brief (broader than the
   ImportError guard on `hf_load_dataset` — a broken partial install
   must degrade to the pre-LIVE-5 behavior, not crash at import).

## RISKS

- Real-hub `datasets` versions differ in error phrasing; the matcher is
  deliberately substring-based and case-insensitive on the two live
  messages ("bad split", "config name is missing" / "pick one among the
  available configs"). An unrelated error containing those substrings
  would trigger one extra bounded metadata lookup + retry and then
  raise the last error — worst case one wasted open, never a wrong
  harvest (the retry still has to SUCCEED to change the outcome).
- `get_dataset_split_names`/`get_dataset_config_names` on a large
  dataset costs one Hub metadata round-trip per failed open — bounded
  by the <= 3-open ceiling per dataset per phase (preview + bulk).
- No live harvest was run (fences); the "live re-run shows the
  recovery" acceptance stays an operator step after APPROVE (recovery
  needs the LOAD_ERROR rows deleted or their backoff elapsed).

## Iteration 2

QAQC FAILED iteration 1 with a live-verified defect: the split fallback
called `hf_get_dataset_split_names(ds_id)` REPO-ONLY. The real
`datasets` API (`get_dataset_split_names(path, config_name=None)`)
raises `ValueError: Config name is missing.` for config-set datasets,
so the config-missing population (the task's named second class, 7 live
rows; live-verified on `vidore/vidore_v3_physics` config `corpus` ->
`['test']` and `PhysicsWallahAI/JEE-Main-2025-Math` config `jan` ->
`['test']`) could never complete the config-then-split chain: the
config fallback opened `name=<cfg>, split='train'`, got `Bad split`,
then the split seam itself raised `Config name is missing.` -> caught ->
original error re-raised -> LOAD_ERROR.

### Diff hunks (module — the only code change)

1. `gemma_dataset_harvester.py` `_open_dataset_stream` docstring,
   attempt-plan step 2 — documents the CONFIG-AWARE split-metadata call
   (the bare ds_id call is kept only while no config is known).
2. `gemma_dataset_harvester.py` `_open_dataset_stream`, split-fallback
   block — the fix itself:

```python
-                    chosen = _choose_fallback_split(hf_get_dataset_split_names(ds_id))
+                    if current_config is not None:
+                        split_names = hf_get_dataset_split_names(
+                            ds_id, config_name=current_config
+                        )
+                    else:
+                        split_names = hf_get_dataset_split_names(ds_id)
+                    chosen = _choose_fallback_split(split_names)
```

   The surrounding degradation is unchanged: seam missing or raising ->
   `raise last_error` (LOAD_ERROR stands, never a crash).

3. `tests/test_remediation_live5.py`:
   - `_patch_seams`'s `split_seam` stub signature widened to the real
     API contract `(ds_id, config_name=None)` (behavior of every
     iter-1 stub unchanged — it answers the same list either way);
     no iter-1 assertion was touched, none weakened.
   - NEW `test_split_fallback_seam_is_config_aware` (test 15): a
     split-seam double that RAISES `ValueError("Config name is
     missing.")` when called without `config_name` and returns
     `["test"]` with it; drives the full chain no-name open (config
     error) -> config fallback `"corpus"` -> `name="corpus",
     split="train"` (Bad split) -> split seam WITH
     `config_name="corpus"` -> `"test"` -> `name="corpus",
     split="test"` (success). Asserts `split_seam_calls ==
     ["corpus"]` (the seam received the config, exactly once),
     `opens == [(None,"train"), ("corpus","train"), ("corpus","test"),
     ("corpus","test")]` (preview chain exactly 3 opens — the ceiling
     — plus the bulk reusing both choices), status HARVESTED, and
     schema_json `split="test"` + `config="corpus"`.

`HARVESTER_VERSION` stays `0.9.0-live7`: iteration 1's code was never
committed/shipped, so no additional bump is warranted (the r6:434 /
r16:1076 literals are untouched and still pass).

### Observed numbers (iteration 2)

- `python -m pytest tests -q` -> **677 passed, 1 skipped** (676 + 1).
- `& "$env:TEMP\venv311\Scripts\python.exe" -m pytest tests -q` ->
  **676 passed, 2 skipped** (same 678 collected; the extra skip is the
  pre-existing r15 3.12+ gate).
- `python -m pyflakes gemma_dataset_harvester.py tests
  qa_qc/probe_findings.py` -> **exit 0** (3.14 and the 3.11 venv both).
- `python qa_qc/probe_findings.py` -> **0/13 confirmed, exit 1**
  (expected default-mode semantics); `--expect-fixed` -> **exit 0**.
- Falsification at `e5acc9b` (fresh worktree, ONLY
  `tests/test_remediation_live5.py` copied in, base conftest) ->
  **15 failed / 0 passed**. Worktree removed; no stash.
- Tree audit with the orchestrator's `COMPLETION_SUBPLAN.md` +
  `LIVE_WORK_PLAN.md` declared -> **TREE AUDIT: PASS** (scope,
  byte-identity, EOL).
- No live harvests run. Nothing committed. Worked from the repo root.

## Commit-gate doc fixes

The auditor APPROVED with three false documentation claims (docstrings /
comments only — zero behavior change). Fixed hunks:

1. `gemma_dataset_harvester.py` seams comment (~:241-248) — the
   parenthetical "the `datasets` package is NOT imported anywhere in
   the test environment" replaced with the truthful rationale:

```python
-# names so the test suite can monkeypatch them (the `datasets` package
-# is NOT imported anywhere in the test environment).
+# names so the test suite can monkeypatch them (`datasets` may be
+# installed in the test environment; the LIVE-5 tests monkeypatch both
+# seams, so no test reaches the network).
```

2. `tests/test_remediation_live5.py` header (~:24-37) — "tests 1-14"
   -> "tests 1-15" with the extra pin named, and the "never imported"
   claim reworded:

```text
-Pinned here (tests 1-14): ... and the no-status/taxonomy-change rule.
+Pinned here (tests 1-15): ... and the no-status/taxonomy-change rule —
+plus the config-aware split-seam pin
+(`test_split_fallback_seam_is_config_aware`, test 15), which reproduces
+the real `get_dataset_split_names` contract that RAISES for a
+config-set dataset asked without `config_name`.

-No network access; the `datasets` package is never imported (the tests
-monkeypatch the module-level seams and pass dataset_loader doubles).
+No network access; `datasets` may be installed, but every test
+monkeypatches both LIVE-5 seams, so no test reaches the network.
```

3. `tests/test_remediation_live5.py` `_patch_seams` stub docstring
   (~:131) — the same false-claim class the grep gate forbids, fixed in
   the same pass: "(the `datasets` package is not imported in the test
   environment)" -> "(`datasets` may be installed in the test
   environment; monkeypatching these stubs is what keeps every test off
   the network)".

4. `tests/test_remediation_live5.py`
   `test_missing_seam_records_load_error_no_crash` docstring —
   "this environment's import-time shape" was false (the environment
   simply has no `datasets` installed OR has it; the doc must not claim
   the shape is the environment's):

```text
-The no-`datasets`-installed world (this environment's import-time
-shape, forced here explicitly): ...
+The no-`datasets`-installed world (not this environment's
+import-time shape; both seams are forced to None here explicitly): ...
```

Grep gate: no remaining claim that `datasets` is never imported / not
installed in the test environment, and no "tests 1-14" (the only
remaining "not installed" strings in the module refer to the unrelated
`dataset_freshness_auditor` package — pre-existing R-6/R-15 claims,
outside this task's fences).

### Observed numbers (commit-gate doc pass)

- `python -m pyflakes gemma_dataset_harvester.py tests
  qa_qc/probe_findings.py` -> **exit 0**.
- `python -m pytest tests -q` -> **677 passed, 1 skipped**.
- `& "$env:TEMP\venv311\Scripts\python.exe" -m pytest tests -q` ->
  **676 passed, 2 skipped** (pre-existing r15 3.12+ gate).
- Probes: default **0/13 confirmed, exit 1**; `--expect-fixed` ->
  **exit 0**.
- Git note: the orchestrator committed LIVE-5 as `9184832` ("live7, 15
  tests [audited; APPROVE, 2 iterations]") AFTER these doc edits landed
  in the working tree, so the commit already contains them (verified:
  the commit's module diff carries the "monkeypatch both seams"
  wording) and the working tree is clean relative to HEAD; this
  iteration's only uncommitted delta is this report section. No commit
  was made by the coder.
