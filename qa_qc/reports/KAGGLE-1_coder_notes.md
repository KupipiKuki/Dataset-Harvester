# KAGGLE-1 — CODER notes (iteration 1, retry)

Task: introduce a dataset-source provider boundary (`DatasetSource` protocol +
`HuggingFaceSource`), route `harvest_category`'s discovery / preview-open /
bulk-open / license calls through it, add `qualified_dataset_key`, carry
`provider` on `_HarvestPlanItem`, add `tests/test_kaggle_source.py`. Zero
behavioral drift for HF (A2), no Kaggle dependency (A4).

Base: HEAD `31c21df`, branch `codex/kaggle-source` (verified via
`git rev-parse --short HEAD`). Tree at start: clean except untracked
handoff + orchestrator note. No commit made; the new test file is staged
(`git add`, not a commit) so the tree audit's tracked-modified scope sees it.

## Approach

- New provider block inserted after `_close_stream_best_effort`, before
  `class _HarvestPlanItem` (module has no `from __future__ import
  annotations`, so annotations must resolve at def time):
  `HF_PROVIDER` (5474), `DatasetSource` protocol (5477),
  `HuggingFaceSource` (5513), `qualified_dataset_key` (5570).
  No registry, no dispatch table — the caller passes `source=`.
- `HuggingFaceSource` is pure delegation: `discover → fetch_top_datasets`,
  `open_stream → _open_dataset_stream` (loader falls back to the
  `hf_load_dataset` module global when not injected),
  `extract_license → _extract_dataset_license`. Every helper name is
  resolved inside the method bodies at call time (never at import), so
  monkeypatching `gh.hf_load_dataset` / `gh.fetch_top_datasets` /
  `gh._open_dataset_stream` / `gh._extract_dataset_license` keeps working.
- `harvest_category` (def 6078): trailing keyword `source: Optional[DatasetSource]
  = None`; when None builds `HuggingFaceSource(api, loader)` from its own
  arguments (6129) after the existing loader guard. All four call sites
  routed through the source: discovery 6288, plan-item provider 6432,
  license 6449, preview open via `_preview_fetch(source, item)`
  (5969/6014), bulk open 6754. `api`/`dataset_loader` parameters and the
  loader guard are unchanged; positional callers unaffected.
- `_HarvestPlanItem`: `provider` slot + `__init__` kwarg (default
  `HF_PROVIDER`), set from `source.provider` at the plan-build site.
  No DB / sidecar / ledger / summary change (deliberately no summary key —
  manifest bytes must stay identical for A2).
- `qualified_dataset_key("huggingface", id)` returns the raw id unchanged
  (data-integrity invariant, handoff §3.3); any other provider returns
  `<provider>:<id>`.

## DEVIATION from handoff §2.1 (run() does NOT pass source explicitly)

Handoff §2.1 says "run() passes the HF source explicitly". It cannot:
`tests/test_remediation_r14.py:106-110` documents that run() must keep the
exact 5-arg `harvest_category` call because `tests/test_remediation_r9.py`
(321, 347) monkeypatches `harvest_category` with 5-parameter doubles
(`fake_harvest(category, cat_cfg, global_cfg, api, state_db)`). Adding
`source=` at the run() call site would raise TypeError in those frozen
tests (no-weakening rule). A2/§3.2 compatibility wins; the default
`source=None` path covers run() with identical behavior (same api object,
same call-time seams). Flagged for auditor ratification.

## Incremental log

- Read handoff + plan; read all named seams (fetch_top_datasets def 5308,
  _HarvestPlanItem 5445, _open_dataset_stream 5659, _preview_fetch 5813,
  harvest_category 5921, discovery 6116, plan build 6261, license 6276,
  preview phase 6305, bulk open 6580, run() call site 10435 — pre-edit
  line numbers at 31c21df).
- Python 3.14.6 → `typing.Protocol` available; added `Protocol` to the
  typing import.
- Smoke test (inline python): HuggingFaceSource delegates discover/open/
  extract with call-time module-global resolution (patching the four
  module seams after source construction is picked up) — OK.
- Wired all four call sites; pyflakes clean; ran existing suite
  mid-implementation: **838 passed, 1 skipped** (exact baseline — zero
  drift from the refactor itself).
- Wrote `tests/test_kaggle_source.py` (18 tests, see TESTS ADDED below);
  fixed two self-inflicted defects (a mangled comment causing a
  SyntaxError; an injectivity test pair using an HF id containing ':',
  which Hub naming forbids — moved to an explicitly documented
  theoretical-collision test instead).
- Full battery re-run with the new file: all green (below).

## Mandatory battery — observed results

```
python -m pytest tests -q
  → 856 passed, 1 skipped in 106.84s  (baseline 838 + 18 new; 0 failed)
  (pre-test-file run on the wired module alone: 838 passed, 1 skipped)

python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py
  → (no findings) exit 0

python gemma_dataset_harvester.py --help
  → usage: gemma_dataset_harvester.py [-h] [--config CONFIG] ... exit 0

python qa_qc/probe_findings.py --expect-fixed
  → "PROBES COMPLETE: 0/13 defects confirmed" / "SENTINEL: all probes fixed
     (0 confirmed) - exit 0"  → exit 0

python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" \
       --allow-untracked "handoffs/,qa_qc/reports/"
  → scope PASS (tracked modified 2/2), byte-identity PASS (598 files,
    only the 2 declared changed), EOL PASS → TREE AUDIT: PASS, exit 0
```

EOL audit: tree audit [3] PASS covers every modified/untracked text file;
direct byte check: gemma_dataset_harvester.py / tests/test_kaggle_source.py /
qa_qc/reports/KAGGLE-1_coder_notes.md each contain 0 CR bytes.
`git status --porcelain`: ` M gemma_dataset_harvester.py`, `A  tests/test_kaggle_source.py`,
untracked: handoff + orchestrator note (pre-existing) + this report. Nothing
committed; no stash/checkout used.

`tests/test_remediation_p0p1_iter4.py: byte-identical (covered by the
byte-identity PASS over all 598 tracked files).

## Tests added (18, in tests/test_kaggle_source.py)

A3 helper: test_qualified_key_hf_passthrough_unchanged,
test_qualified_key_hf_passthrough_is_unconditional,
test_qualified_key_namespaced_for_non_hf_provider, test_qualified_key_deterministic,
test_qualified_key_injective_for_reasonable_ids,
test_qualified_key_known_theoretical_collision_is_out_of_scope.
A1/seam: test_huggingface_source_provider_id_and_defaults,
test_source_delegates_discovery_to_module_global_at_call_time (call-time
resolution proof), test_source_open_stream_delegates_and_falls_back_to_module_default
(call-time fallback + exact call shape), test_source_extract_license_delegates,
test_harvest_plan_item_carries_provider_default_and_kwarg,
test_plan_items_record_source_provider_during_harvest (spy subclass on
gh._HarvestPlanItem), test_custom_source_replaces_all_three_responsibilities
(non-HF source drives the whole loop; HF seams untouched — api sentinel
would explode the pipeline if mis-wired).
A2: test_hf_fixture_run_raw_ids_and_delegation (HF fixture run with
delegation spies: fetch×1, open×2 (preview+bulk), license×1; raw id proven
through state row, staging file, provenance sidecar, record
source_dataset; negative check that no `huggingface:`-prefixed artifact or
DB row exists);
test_explicit_huggingface_source_matches_default_run.
A4: test_module_has_no_kaggle_import_text, test_harvest_and_provider_machinery_run_with_kaggle_blocked
(sys.meta_path blocker + full default-source harvest + provider machinery),
test_module_imports_in_subprocess_without_kaggle (subprocess import with a
kaggle-blocking finder; asserts kagglehub import raises and the module +
provider machinery work).

## First-hand notes for QAQC

- HF-run before/after comparison: outputs are produced by the identical
  helpers (pure delegation); the only new module state is the `provider`
  field on in-memory plan items — never persisted in this task.
- kaggle-absence simulation: in-process blocker fixture (`blocked_kaggle`)
  plus a subprocess proof; both green.
- run() call site intentionally untouched (see DEVIATION above).

=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: 31c21df
TREE_AT_RETURN: 1 modified + 1 added (staged, not committed), 3 untracked (handoff, orchestrator note, this report)
REPORT_PATH: qa_qc/reports/KAGGLE-1_coder_notes.md
BATTERY:
  pytest:           PASS 856 passed, 1 skipped (838 baseline + 18 new; 0 failed)
  pyflakes:         PASS exit 0 (gemma_dataset_harvester.py, tests/test_kaggle_source.py)
  probes-sentinel:  PASS exit 0 (0/13 confirmed, SENTINEL all fixed)
  help:             PASS exit 0 (usage printed)
  scope:            CLEAN (tree_audit scope PASS, 2/2 declared)
  byte-identity:    CLEAN (598 tracked files; only the 2 declared differ)
  eol:              CLEAN (0 CR bytes in all touched files)
CRITERIA:
  A1 "boundary exists and is used" — MET: DatasetSource (gh 5477) + HuggingFaceSource (5513); harvest_category routes discovery (6288), preview open (6014 via _preview_fetch 5969), bulk open (6754), license (6449) through `source`; HuggingFaceSource delegates to fetch_top_datasets/_open_dataset_stream/_extract_dataset_license via call-time module globals (test_source_delegates_discovery_to_module_global_at_call_time, test_source_open_stream_delegates_and_falls_back_to_module_default... pass)
  A2 "zero drift" — MET: existing suite 838 passed/1 skipped unchanged (run mid-implementation on wired module, and again within the 856 total); test_hf_fixture_run_raw_ids_and_delegation... (tests/test_kaggle_source.py) proves raw HF ids in state row / staging / sidecar / records with fetch=1, open=2, license=1 delegation counts; no summary/manifest key added
  A3 "key helper" — MET: qualified_dataset_key (gh 5570); HF passthrough + namespaced + deterministic + injective covered by 6 tests in tests/test_kaggle_source.py
  A4 "no kaggle dependency" — MET: test_module_imports_in_subprocess_without_kaggle (subprocess import + machinery with kaggle imports raising), test_harvest_and_provider_machinery_run_with_kaggle_blocked (full default-source harvest under meta_path block), test_module_has_no_kaggle_import_text (static + vars(gh))
  A5 "scope" — MET: tree_audit scope/byte-identity/EOL all PASS; only gemma_dataset_harvester.py + tests/test_kaggle_source.py changed; no DB/sidecar/ledger/schema change (diff = +769/−14 across the two files)
FILES_CHANGED:
  - gemma_dataset_harvester.py — provider boundary block (HF_PROVIDER, DatasetSource protocol, HuggingFaceSource, qualified_dataset_key) after _close_stream_best_effort; _HarvestPlanItem gains provider slot/kwarg; _preview_fetch takes source; harvest_category signature + source build + 4 call-site wirings; typing import gains Protocol
  - tests/test_kaggle_source.py — new; 18 tests (A3/A4/A2/A1 coverage per handoff §4 filename choice)
TESTS_ADDED: 18 # tests/test_kaggle_source.py (ids listed above in this report)
APPROACH:
  Seam first: DatasetSource protocol + delegating HuggingFaceSource resolving every helper at call time. Wiring: harvest_category builds the source from its own api/dataset_loader when source=None (default path used by run() and the whole suite) and routes discovery, preview open, bulk open, and license through it; _preview_fetch now receives the source. Invariant preservation: qualified_dataset_key passes HF ids through unchanged and the pipeline never namespaces HF identities; proven by an end-to-end fixture run with delegation spies and raw-id checks across DB/staging/sidecar/records.
DEVIATIONS:
  - run() does NOT pass source= explicitly (handoff §2.1): r9's frozen 5-parameter harvest_category monkeypatch doubles (tests/test_remediation_r9.py:321,347; contract documented at tests/test_remediation_r14.py:106-110) would raise TypeError; A2/§3.2 compatibility wins; default construction covers run() identically.
RISKS_FOR_AUDITOR:
  - qualified_dataset_key's "<provider>:<id>" scheme collides in theory if an HF id ever contained ':' (impossible under Hub naming rules) or if a future provider's ids contain ':'; pinned as documented-out-of-scope in test_qualified_key_known_theoretical_collision_is_out_of_scope; a future escaping revision would be a data migration.
  - run() deviation above needs ratification (or an architect-issued test-change task if explicit passing is deemed binding).
  - KAGGLE-2 note: the pipeline still keys everything by the raw ds id; qualified_dataset_key is a helper for KAGGLE-2 to call, not yet wired into needs_harvest/staging (per task scope — no DB/ledger change).
UNVERIFIED:
  - None; every claim above was executed and its output recorded.
VERDICT: DONE
=== END RETURN ===

---

## Iteration 2 — CODER (2026-12-06)

Auditor REJECT on iter-1 for exactly one missing negative test (REQUIRED-CHANGE 1:
hard-coding `provider='huggingface'` at gh:6432 was invisible because only the
default HF source was exercised). Iteration 2 is test-coverage only; no production
code changed (`gh:6432` verified still `provider=source.provider` at return).

### Change

- `tests/test_kaggle_source.py`: added ONE test
  `test_plan_items_record_custom_source_provider_during_harvest` (after
  `test_plan_items_record_source_provider_during_harvest`, line 342). It harvests
  via `_harvest(..., source=_CustomSource())` where `_CustomSource.provider ==
  "kaggle"` (same recording-Spy subclass of `gh._HarvestPlanItem` pattern as the
  default-source test; empty api catalog so discovery must come from the custom
  source), then asserts every captured plan item's provider == `"kaggle"` and
  that `"huggingface"` never appears.

### Battery (verbatim, run in repo root)

- `python -m pytest tests/ -q` -> `857 passed, 1 skipped in 95.80s` (exit 0)
- `python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py`
  -> no output, `pyflakes-exit=0`
- `python qa_qc/probe_findings.py --expect-fixed` -> `0/13 confirmed; SENTINEL
  ... exit 0` (probes-exit=0)
- `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"`
  -> scope PASS (2 tracked-modified, 21 untracked all allowed), byte-identity PASS
  (598 checked), EOL PASS (23 text files, 0 CR); `treeaudit-exit=0`; explicit
  CR count on tests/test_kaggle_source.py = 0
- File run alone: `python -m pytest tests/test_kaggle_source.py -q` -> 19 passed
  (18 iter-1 + 1 new)

### Falsification (M6) — scratch copy only, repo untouched

- Scratch: `C:\Users\jmc53\AppData\Local\Temp\opencode\kaggle1_iter2_falsify\`
  (copies of `gemma_dataset_harvester.py` + `tests/conftest.py` +
  `tests/test_kaggle_source.py`; copy hash-verified identical to repo before mutation).
- Mutation applied to the scratch copy only, gh line 6432:
  `provider=source.provider` -> `provider='huggingface'`.
- `python -m pytest tests/test_kaggle_source.py -q` in the scratch dir ->
  `1 failed, 18 passed`; the single failure is
  `tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest`
  with `AssertionError: AssertionError: ['huggingface']` captured provider list at
  scratch tests/test_kaggle_source.py:389. The default-source provider test still
  passes under M6 (its source already is huggingface) — exactly the coverage gap the
  auditor named, now closed by this test alone.
- First mutation attempt dropped the closing paren (SyntaxError at import): scratch
  re-copied pristine and re-mutated correctly; repo file never modified (gh:6432
  re-read post-run: `provider=source.provider` intact). Scratch dir deleted.

=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: 31c21df
TREE_AT_RETURN: 2 modified, 21 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_coder_notes.md
BATTERY:
  pytest:           PASS 857 passed, 1 skipped (exit 0)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  scope:            CLEAN (tree_audit PASS: 2 tracked-mod = declared files, 21 untracked allowed)
  byte-identity:    CLEAN (598 checked, only the 2 declared files differ)
  eol:              CLEAN (23 text files, CR=0; test file CR count = 0)
CRITERIA:
  C1 "custom-source provider pinned (M6 caught)" — MET: new test
     tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
     asserts all captured plan items have provider == "kaggle" (lines 387-390);
     under M6 in scratch copy it fails with AssertionError ['huggingface'] while
     the other 18 pass; unmutated repo suite 857 passed / 1 skipped.
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1: custom-source provider test) — CLOSED
    (test added + M6 falsification failed exactly on it)
FILES_CHANGED:
  - tests/test_kaggle_source.py — added 1 test
    (test_plan_items_record_custom_source_provider_during_harvest, after the
    default-source provider-spy test); no other change to the file
TESTS_ADDED: 1 # tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
FALSIFICATION:
  - M6 (provider='huggingface' hard-coded at gh:6432 in scratch copy):
    FAILED tests/test_kaggle_source.py::test_plan_items_record_custom_source_provider_during_harvest
    (AssertionError: ['huggingface']); 1 failed, 18 passed. Only the new test fails.
APPROACH: One test mirroring the existing recording-spy pattern (gh._HarvestPlanItem
  subclass) but driving harvest_category with a custom source whose provider is
  "kaggle", discovered from an empty api catalog so the custom source must drive
  discovery. Asserts every captured plan item's provider is "kaggle" and never
  "huggingface". No production change.
DEVIATIONS: NONE (scratch-copy first mutation attempt had a syntax slip; redone
  pristine before any assertion run — recorded above, no repo impact)
RISKS_FOR_AUDITOR:
  - M6 falsification run in a scratch copy under C:\Users\jmc53\AppData\Local\Temp\opencode\
    (now deleted); repo file untouched (gh:6432 re-verified post-run).
  - The Spy captures kwargs only; if a future refactor passes provider
    positionally the spy would record None and both provider tests would fail
    (visible, not silent).
UNVERIFIED: NONE
VERDICT: DONE
=== END RETURN ===
