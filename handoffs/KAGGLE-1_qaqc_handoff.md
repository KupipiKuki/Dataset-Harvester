# QAQC Handoff — `KAGGLE-1` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-06 by the orchestrator
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `31c21df`
> **Working tree at issue:** DIRTY — expected change set:
> `gemma_dataset_harvester.py` (modified), `tests/test_kaggle_source.py`
> (new, staged), plus untracked `handoffs/KAGGLE-1_coder_handoff.md`,
> `qa_qc/reports/KAGGLE-1_coder_notes.md`,
> `qa_qc/reports/KAGGLE-1_iter1_orchestrator_note.md`.

---

## 1. Your role

You are **QAQC**: independent verifier, different model family from the coder
(coder GLM-5.3-Flash; you Mistral Large 4). Skepticism, not repair.

- Do **not** modify source or tests.
- Evidence scripts/reports only under `qa_qc/reports/`.
- FAIL with specifics if anything is unmet.

---

## 2. Objective (verbatim from the coder handoff, §2.2)

> - **A1. Boundary exists and is used.** A `DatasetSource` protocol and an
>   `HuggingFaceSource` implementation exist; `harvest_category` obtains
>   discovery, stream-open, and license through the source. The HF source
>   delegates to the existing `fetch_top_datasets`, `_open_dataset_stream`, and
>   `_extract_dataset_license` — it does not reimplement them.
> - **A2. Zero behavioral drift.** The full existing suite passes unchanged. The
>   outputs (staging files, manifest entries, state-DB rows, provenance sidecars)
>   for an HF run must be unchanged. Existing direct callers that pass
>   `api=`/`dataset_loader=` (the whole suite) must keep working with no edits.
> - **A3. Key helper.** `qualified_dataset_key` exists, is unit-tested:
>   HF ids are returned unchanged; a non-HF provider yields a namespaced key
>   distinct from the raw id; the mapping is deterministic and injective for
>   reasonable ids; the HF raw id is **not** prefixed.
> - **A4. No Kaggle dependency needed.** The module imports with no Kaggle
>   packages installed, and there is a test proving the provider machinery is
>   constructed from injected seams / defaults without importing Kaggle.
> - **A5. Scope.** Only the module and a new test file change (plus your report).
>   No state-DB schema bump, no sidecar schema-version change, no ledger change.

Binding brief: `handoffs/KAGGLE-1_coder_handoff.md` §2–§3 (design, compatibility
contract, the §3.3 data-integrity invariant, and the §3.4 governance note that
`KAGGLE_IMPLEMENTATION_PLAN.md` is a living outline).

---

## 3. Coder's report (verbatim)

```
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
  pytest:           PASS 856 passed, 1 skipped (838 baseline + 18 new, 0 failed)
  pyflakes:         PASS exit 0 (gemma_dataset_harvester.py, tests/test_kaggle_source.py)
  probes-sentinel:  PASS exit 0 (0/13 confirmed, all fixed)
  help:             PASS exit 0 (usage printed)
  scope:            CLEAN (tree_audit scope PASS, 2/2 declared)
  byte-identity:    CLEAN (598 tracked files; only the 2 declared differ)
  eol:               CLEAN (0 CR bytes in all touched files)
CRITERIA:
  A1 "boundary exists and is used" — MET: DatasetSource (gh:5477) + HuggingFaceSource (gh:5513) delegate to fetch_top_datasets/_open_dataset_stream/_extract_dataset_license with call-time module-global resolution (tests test_source_delegates_discovery_to_module_global_at_call_time, test_source_open_stream_delegates_and_falls_back_to_module_default, test_source_extract_license_delegates); harvest_category routes discovery gh:6288, preview open gh:6014 (via _preview_fetch gh:5969), bulk open gh:6754, license gh:6449, plan-item provider gh:6432 through `source`
  A2 "zero drift" — MET: existing suite = 838 passed/1 skipped (run twice: on the wired module pre-test-file, then inside the final 856); test_hf_fixture_raw_ids... (test_hf_fixture_run_raw_ids_and_delegation) proves raw HF ids across state row/staging/sidecar/records with delegation counts fetch=1, open=2, license=1, plus a negative check that no "huggingface:" prefixed artifact/row exists; no summary/manifest key added
  A3 "key helper" — MET: qualified_dataset_key (gh:5570); HF passthrough/namespaced/deterministic/injective covered by 6 tests in tests/test_kaggle_source.py
  A4 "no kaggle dependency" — MET: test_module_imports_in_subprocess_without_kaggle (subprocess import with a kaggle-import blocker raising), test_harvest_and_provider_machinery_run_with_kaggle_blocked (full default-source harvest under a sys.meta_path block), test_module_has_no_kaggle_import_text (static text + vars(gh))
  A5 "scope" — MET: tree_audit scope/byte-identity/EOL all PASS; only gemma_dataset_harvester.py + tests/test_kaggle_source.py changed (+769/−14); no DB/sidecar/ledger/schema change
FILES_CHANGED:
  - gemma_dataset_harvester.py — provider boundary block (HF_PROVIDER, DatasetSource protocol, HuggingFaceSource, qualified_dataset_key) after _close_stream_best_effort; _HarvestPlanItem gains provider slot/kwarg; _preview_fetch takes the source; harvest_category signature + source-build + 4 call-site wirings; typing import gains Protocol
  - tests/test_kaggle_source.py — new file, 18 tests (A3/A4/A2/A1 per handoff §4 filename choice)
TESTS_ADDED: 18 # tests/test_kaggle_source.py (ids listed in qa_qc/reports/KAGGLE-1_coder_notes.md)
APPROACH:
  Seam first: DatasetSource protocol + a purely delegating HuggingFaceSource whose methods resolve every helper (and the hf_load_dataset fallback) at call time, so the suite's monkeypatching keeps working. Wiring: harvest_category builds the source from its own api/dataset_loader when source=None (the default path run() and the whole suite take) and routes discovery, preview open, bulk open, license, and the plan-item provider through it. Invariant preservation: qualified_dataset_key passes HF ids through unchanged and the pipeline never namespaces HF identities, proven end-to-end with delegation spies and raw-id checks across DB/staging/sidecar/records.
DEVIATIONS:
  - run() does NOT pass source= explicitly (handoff §2.1 says it should): the frozen r9 monkeypatch doubles of harvest_category take exactly 5 positional params (tests/test_remediation_r9.py:321,347; contract documented at tests/test_remediation_r14.py:106-110), so adding source= at the run() call site would raise TypeError in the existing suite; A2/§3.2 compatibility wins. Default construction covers run() identically.
RISKS_FOR_AUDITOR:
  - qualified_dataset_key's "<provider>:<id>" scheme collides in theory if an HF id ever contained ':' (impossible under Hub naming rules) or if a future provider's ids contain ':'; pinned as documented-out-of-scope in test_qualified_key_known_theoretical_collision_is_out_of_scope; an escaping revision would be a data migration.
  - The run() deviation above needs ratification (or a follow-up task if explicit passing is deemed binding and the r9 doubles may be updated).
  - KAGGLE-2 note: the pipeline still keys everything by the raw ds id; qualified_dataset_key is a helper for KAGGLE-2 to call, not yet wired into needs_harvest/staging (per task scope: no DB/ledger change).
UNVERIFIED:
  - None; every claim above was executed and its output recorded.
VERDICT: DONE
=== END RETURN ===
```

**Orchestrator verification already performed** (reproduce, do not trust):
- `python -m pytest tests -q` → **856 passed, 1 skipped**.
- `python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py` → exit 0.
- `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"` → **TREE AUDIT: PASS** (598 files; only the 2 declared differ).
- Falsification: I namespaced HF ids in a scratch copy
  (`return f"{provider}:{dataset_id}"` inside `qualified_dataset_key`) and ran
  `tests/test_kaggle_source.py` → **5 failed, 13 passed**, including
  `test_hf_fixture_run_raw_ids_and_delegation` and
  `test_module_imports_in_subprocess_without_kaggle`. The drift is caught.
- `test_custom_source_replaces_all_three_responsibilities` uses an `api` sentinel
  that would explode on the HF discovery path; it passes, so the boundary truly
  replaces all three responsibilities.
- **Deviation claim (auditor agrees, but RULE on it independently):** r9's
  `fake_harvest`/`snapshot_harvest` doubles at `tests/test_remediation_r9.py:321,347`
  take exactly five positional params; R-14's own module note
  (`tests/test_remediation_r14.py:106-110`) states run() must keep the exact
  five-arg call shape for that reason. Adding `source=` at the run() call site
  would break it.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"
git status --porcelain
git diff --stat 31c21df
```

Additional (firsthand):

1. **A1 independently:** read `harvest_category` and confirm the four call
   sites (discovery, preview open via `_preview_fetch`, bulk open, license) and
   the plan-item `provider=` actually go through `source`. Confirm
   `HuggingFaceSource` delegates rather than reimplements, and that its method
   resolves module globals at call time.
2. **A2 independently:** confirm the existing suite passes on the wired module
   **with no edits to any existing test** (`git diff 31c21df -- tests/` shows
   only the new file). Run your own drifted-HF mutation (as the orchestrator
   did) and confirm tests fail; then confirm the un-mutated tree passes.
3. **A3:** check `qualified_dataset_key` edge cases yourself — provider with a
   colon raises, empty provider raises, HF passthrough is unconditional,
   non-HF is injective for sampled ids.
4. **A4:** construct the module import in a subprocess with a `sys.meta_path`
   blocker for `kaggle`/`kagglehub` and confirm success; do not rely solely on
   the coder's test.
5. **The deviation:** rule ACCEPT or DEFER. Is "run() passes the HF source
   explicitly" satisfied *in effect* by default construction inside
   `harvest_category`? Is any existing behavior different? If you judge the
   deviation must be closed, say what the minimal change is (and whether it
   requires editing r9's doubles — a frozen test, which would itself need
   process approval).
6. **A5:** confirm no `SCHEMA_VERSION`/provenance-schema/ledger change
   (`git diff 31c21df -- gemma_dataset_harvester.py` shows none).

---

## 5. Firsthand requirements (do not trust the coder)

- Reproduce every battery line; quote real output.
- Read the diff for swallowed exceptions, silent drops, or behavior change
  beyond the task (e.g. does `_preview_fetch`'s new `source` parameter break the
  R-14 worker purity contract? Does the source get rebuilt per call and leak?).
- Confirm the new tests are not vacuous: at least one must fail if the wiring
  is removed (try deleting one `source.` call site in a scratch copy).
- Confirm the `provider` field is actually set from `source.provider` and not a
  hard-coded constant that would misattribute a custom source.

---

## 6. Verdict rules

**FAIL** if any of: a battery item fails; an acceptance criterion is unmet;
existing tests weakened/changed; the new tests are vacuous; scope drift; a
docstring/comment is false; EOL broken; the coder overclaimed.

**PASS** only when all clean. The run() deviation is a **disposition**, not an
automatic FAIL — rule on whether A1 is met in effect.

---

## 7. Return contract

Write `qa_qc/reports/KAGGLE-1_iter1_qa.md` (handoff `README.md` §7.6 skeleton).
Append and paste the same block:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  A1 "<criterion>"  MET | UNMET — <evidence>
  A2 "<criterion>"  MET | UNMET — <evidence>
  A3 "<criterion>"  MET | UNMET — <evidence>
  A4 "<criterion>"  MET | UNMET — <evidence>
  A5 "<criterion>"  MET | UNMET — <evidence>
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <result>
DISPOSITIONS:
  - run() deviation  ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + why>
FAILURES:
  1. <failure> — evidence — required change
FLAGS_FOR_AUDITOR:
  - <judgment call, not a failure>
UNVERIFIED:
  - <claim>
VERDICT: PASS | FAIL
=== END RETURN ===
```

---

## 8. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/`, `qa_qc/*.py`, configs.
- Do not touch `tests/test_remediation_p0p1_iter4.py` (CRLF).
- Do not commit/stash/checkout. No live network.
- Scratch copies/worktrees under `C:\Users\jmc53\AppData\Local\Temp\opencode\`.
  A stale worktree dir `dh_kaggle1_falsify` may exist with locked handles; ignore it,
  use a fresh scratch dir.
