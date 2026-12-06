# KAGGLE-1 iteration 1 — QAQC report

## 1. Header

- Task: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
- Role: QAQC (Mistral Large 4; coder was GLM-5.3-Flash — different family)
- Mode: A (repo access + shell)
- Base commit / HEAD: `31c21df` (`git rev-parse --short HEAD` → `31c21df`, branch `codex/kaggle-source-plan`)
- Date: 2026-12-06 (UTC)
- Tree at verification: ` M gemma_dataset_harvester.py`, `A  tests/test_kaggle_source.py` (staged), untracked under `handoffs/` and `qa_qc/reports/` only
- Python 3.14.6, pytest 9.2.0, pyflakes 4.1.0, Windows (win32)
- Evidence scripts written by QAQC (read-only wrt source/tests): `qa_qc/reports/KAGGLE-1_iter1_qa_firsthand.py`, `qa_qc/reports/KAGGLE-1_iter1_qa_mutate.py`
- Raw logs: `qa_qc/reports/logs/KAGGLE-1_iter1_20261206T_qaqc_01..12_*.log` (UTF-8, LF, CR=0)

## 2. Commands run + trimmed output

| # | Command | Exit | Key output | Log |
|---|---------|------|-----------|-----|
| 01 | `python -m pytest tests -q` | 0 | `856 passed, 1 skipped in 104.22s` | 01_pytest |
| 02 | `python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py` | 0 | (empty — zero findings) | 02_pyflakes |
| 03 | `python gemma_dataset_harvester.py --help` | 0 | `usage: gemma_dataset_harvester.py [-h] [--config CONFIG] ...` | 03_help |
| 04 | `python qa_qc/probe_findings.py --expect-fixed` | 0 | `PROBES COMPLETE: 0/13 suspected defects confirmed.` / `SENTINEL: all probes fixed (0 confirmed) - exit 0` | 04_probes |
| 05/12 | `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_kaggle_source.py" --allow-untracked "handoffs/,qa_qc/reports/"` | 0 | `scope: PASS (2/2)`, `byte-identity: PASS (598 tracked, only the 2 declared differ)`, `eol: PASS (20 text files, CR=0)` → `TREE AUDIT: PASS` | 05, 12 |
| 06 | `git status --porcelain` | — | ` M gemma_dataset_harvester.py` / `A  tests/test_kaggle_source.py` / 18 untracked (handoffs + qa_qc/reports only) | 06_gitstatus |
| 07 | `git diff --stat 31c21df` | — | `gemma_dataset_harvester.py \| 202 +++...`, `tests/test_kaggle_source.py \| 581 +++...` — `2 files changed, 769 insertions(+), 14 deletions(-)`; `git diff 31c21df -- tests/` shows ONLY the new file | 07_gitdiffstat |
| 08 | `python qa_qc/reports/KAGGLE-1_iter1_qa_firsthand.py` | 1* | see §4 (*exit 1 only because the two §4.3-edge-case checks report the observed non-raising behavior; all acceptance-relevant lines PASS) | 08_firsthand |
| 09 | `python qa_qc/reports/KAGGLE-1_iter1_qa_mutate.py` | 0 | see §6 | 09_mutate |
| 10 | `python -m pytest tests -q` in `git worktree` @ `31c21df` (pre-fix, no new file) | 0 | `838 passed, 1 skipped in 99.51s` — confirms the 838+1 baseline firsthand (838 + 18 new = 856) | 10_base_pytest |

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 boundary exists and is used | MET | `DatasetSource(Protocol)` gh:5477, `HuggingFaceSource` gh:5513 (pure delegation: 5540→`fetch_top_datasets`, 5556-5564→`_open_dataset_stream` with call-time `hf_load_dataset` fallback, 5567→`_extract_dataset_license`); `harvest_category(..., source=None)` gh:6087, default build gh:6129-6130; call sites discovery gh:6288 `source.discover(`, preview gh:6479 `_preview_fetch(source, item)` → gh:6014 `source.open_stream(`, license gh:6449 `source.extract_license(`, bulk open gh:6754 `source.open_stream(`, plan-item `provider=source.provider` gh:6432 |
| A2 zero behavioral drift | MET | Full suite 856 passed/1 skipped (log 01); pre-fix baseline reproduced at 838 passed/1 skipped in a clean worktree @31c21df (log 10); `git diff 31c21df -- tests/` = only the new file (no existing test edited/weakened); fixture test proves raw HF ids in state row/staging/sidecar/records with delegation counts fetch=1, open=2, license=1 and no `huggingface:`-prefixed artifact; QAQC's own `run()` e2e (log 08): state row `('org/run-effect-ds','HARVESTED')`, `prefixed=0`, rc=0 |
| A3 key helper | MET | `qualified_dataset_key` gh:5570; firsthand (log 08): HF passthrough (`microsoft/wiki_text`, `squad`, unconditional even for `weird:literal`), non-HF namespaced (`kaggle:owner/ds` ≠ raw), deterministic, injective on a 7-pair sample incl. `kaggle-b` vs `kaggle:b`; 6 dedicated tests |
| A4 no Kaggle dependency | MET | QAQC's own subprocess `sys.meta_path` blocker (not the coder's test): module imports, `HuggingFaceSource().provider == "huggingface"`, key helper works → `QAQC-A4-SUBPROCESS-OK`, rc=0 (log 08); static scan: no `import kaggle`/`from kaggle`/`kagglehub` text, no `kaggle*` names in `vars(gh)` |
| A5 scope | MET | tree_audit PASS (scope 2/2, byte-identity 598 files, EOL CR=0); diff hunks (12) confined to the typing import, the provider block, `_HarvestPlanItem.provider`, `_preview_fetch` signature, `harvest_category` signature+build+4 call sites; no `SCHEMA_VERSION`/provenance/ledger change (`SCHEMA_VERSION = 10` gh:779 untouched; the only diff lines mentioning schema/ledger are inside the new docstring) |

## 4. Firsthand checks

1. **A1 call sites (code read + runtime):** all four responsibilities observed going through `source` at runtime — QAQC's `run()` e2e wrapped `gh.HuggingFaceSource` in a recording subclass: exactly 1 construction inside `harvest_category` with `kwargs={'api': <_API>, 'loader': <injected>}`, and delegation spies counted `{'fetch': 1, 'open': 2, 'license': 1}`; `HuggingFaceSource` methods resolve module globals at call time (gh:5540, 5556, 5567 read; also proven by tests patching after construction). `_preview_fetch` keeps its purity contract (no DB/summary/print; try/except/finally close unchanged — diff hunk @@ -5854 only swaps the open call). Source is built once per `harvest_category` call (gh:6129-6130), not per call site — no rebuild/leak.
2. **A2 drift mutation:** scratch-copy mutation M5 (drop HF passthrough in `qualified_dataset_key`, i.e. `return f"{provider}:{dataset_id}"` unconditionally) → `5 failed, 13 passed` (log 09): `test_qualified_key_hf_passthrough_unchanged`, `..._unconditional`, `..._theoretical_collision...`, `test_hf_fixture_run_raw_ids_and_delegation`, `test_module_imports_in_subprocess_without_kaggle` — matches the orchestrator's 5/13 claim exactly. Un-mutated control: 18 passed.
3. **A3 edge cases (own script, log 08):** passthrough/namespacing/determinism/injectivity PASS. NOTE: provider with a colon does NOT raise — `qualified_dataset_key("kaggle:x","ds")` returns `'kaggle:x:ds'`; empty provider returns `':ds'`. The qaqc handoff §4.3 phrasing anticipated raising; the verbatim A3 only requires injectivity "for reasonable ids", which the docstring qualifies ("provider ids without ':'") and the coder pinned as documented-out-of-scope in `test_qualified_key_known_theoretical_collision_is_out_of_scope`. Recorded as FLAG, not a failure.
4. **A4 (own blocker, log 08):** subprocess with an independent `sys.meta_path` finder raising ImportError for every `kaggle*` import: `kaggle`/`kagglehub` imports raise, then `import gemma_dataset_harvester` succeeds and provider machinery works → `QAQC-A4-SUBPROCESS-OK`, rc=0.
5. **run() deviation:** `run()` calls `harvest_category(cat, categories[cat], global_cfg, api, state_db)` — exactly 5 positional args, no `source=` (gh:10609). r9 doubles verified: `tests/test_remediation_r9.py:321` `def fake_harvest(category, cat_cfg, global_cfg, api, state_db):` and `:347` same shape; pinned contract at `tests/test_remediation_r14.py:106-110` ("run() must keep calling harvest_category with its EXACT five-arg shape"). Adding `source=` there would TypeError those frozen tests → violates A2. QAQC runtime proof that A1 holds in effect for run(): see §4.1 — run() → harvest_category(source=None) → builds `HuggingFaceSource(api, loader)` from its own args → all four call sites route through it; outputs raw-id keyed, rc=0. **Ruling: ACCEPT.**
6. **A5:** diff contains no schema/ledger/sidecar change (see §3); tree_audit byte-identity over all 598 tracked files PASS.
7. **Provider attribution:** gh:6432 is `provider=source.provider` (not a constant); QAQC firsthand: custom source with `provider = "kaggle"` driving a full harvest → plan items observed with `providers=['kaggle']` (log 08).

## 5. Scope / byte-identity / EOL

- `git status --porcelain` (log 06): exactly the declared change set plus allowed untracked dirs; nothing committed, no stash/checkout on the dirty tree (falsification used `git worktree add` into `Temp\opencode\`, removed afterwards; `git worktree list` back to the pre-existing set).
- `git diff --stat 31c21df` (log 07): 2 files, +769/−14 — the 2 declared files only.
- tree_audit final (log 12): scope PASS, byte-identity PASS (598 files; `tests/test_remediation_p0p1_iter4.py` among the untouched), EOL PASS (20 text files CR=0, incl. all QAQC artifacts).

## 6. Falsification results (log 09, script `KAGGLE-1_iter1_qa_mutate.py`, scratch `Temp\opencode\dh_kaggle1_qa_mut`)

| Mutation (scratch copy of module) | Result | Caught by |
|---|---|---|
| Control: un-mutated copy | 18 passed, rc=0 | — |
| M1 discovery reverted to direct `fetch_top_datasets(api, ...)` | 1 failed, 17 passed | `test_custom_source_replaces_all_three_responsibilities` |
| M2 bulk open reverted to direct `_open_dataset_stream(loader, ...)` | 1 failed, 17 passed | same |
| M3 license reverted to direct `_extract_dataset_license(...)` | 1 failed, 17 passed | same |
| M4 preview rewired to a fresh HF source instead of the injected `source` | 1 failed, 17 passed | same |
| M5 `qualified_dataset_key` namespaces HF ids | 5 failed, 13 passed | the 5 ids listed in §4.2 |
| M6 plan-item provider hardcoded to `HF_PROVIDER` | **18 passed — NOT caught** | none (see FLAGS) |
| Pre-fix: `git worktree` @ `31c21df` + new test file | rc=2, 1 collection error | test module imports `HuggingFaceSource`/`qualified_dataset_key` at top level; pre-fix module lacks both (verified: `class HuggingFaceSource` / `def qualified_dataset_key` absent at 31c21df) — fails for the right reason |

The four `source.` call-site wirings are each load-bearing (M1–M4); the HF-integrity invariant is guarded end-to-end (M5).

## 7. Failures

None. VERDICT: PASS.

## 8. Open flags for the next role

- **FLAG 1 (test-coverage gap, not a code defect):** mutating gh:6432 to a hard-coded `provider=HF_PROVIDER` is not caught by any of the 18 tests (M6 green). Code is correct (proven firsthand: custom source → plan-item provider `'kaggle'`); a future test asserting `provider == custom_source.provider` on plan items would close the gap.
- **FLAG 2 (§4.3 phrasing vs behavior):** `qualified_dataset_key` does not raise on a colon-bearing or empty provider (`'kaggle:x:ds'`, `':ds'`); A3 verbatim is still met and the theoretical collision is pinned as out-of-scope by a test. Auditor may decide whether KAGGLE-2 should add validation before Kaggle ids flow through.
- **FLAG 3 (deviation ratified):** run() does not pass `source=` explicitly; ACCEPTed above because the frozen r9 five-arg doubles make explicit passing a TypeError (A2 wins) and default construction is behavior-identical (proven at runtime). If the architect still wants the literal §2.1 shape, it requires a process-approved edit of the frozen r9 doubles — not a coder-side change.
- Pre-existing stale `git worktree` metadata under `.git/worktrees/` has locked handles (incl. `dh_kaggle1_falsify`); `git worktree prune` cannot delete them on this machine. QAQC's own scratch worktrees were deregistered and their dirs deleted; the main tree was never stashed/checked out.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: KAGGLE-1 — Dataset-source provider boundary (Hugging Face wrapped first)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 31c21df
HEAD_AT_RETURN: 31c21df
TREE_AT_RETURN: 1 modified + 1 staged-added (gemma_dataset_harvester.py, tests/test_kaggle_source.py); 19 untracked, all under handoffs/ and qa_qc/reports/
REPORT_PATH: qa_qc/reports/KAGGLE-1_iter1_qa.md
BATTERY:
  pytest:           PASS 856 passed, 1 skipped, exit 0 (log 01; pre-fix worktree baseline reproduced: 838 passed, 1 skipped, log 10; new file alone 18 passed)
  pyflakes:         PASS exit 0, zero findings (gemma_dataset_harvester.py, tests/test_kaggle_source.py; log 02)
  probes-sentinel:  PASS exit 0, 0/13 confirmed, "SENTINEL: all probes fixed (0 confirmed) - exit 0" (log 04)
  help:             PASS exit 0, usage printed (log 03)
  scope:            CLEAN (tree_audit scope PASS 2/2; git status = declared set only; logs 06/07/12)
  byte-identity:    CLEAN (598 tracked files checked, only the 2 declared differ; tests/test_remediation_p0p1_iter4.py untouched; log 12)
  eol:              CLEAN (20 untracked/modified text files, CR=0 incl. all QAQC artifacts; log 12)
CRITERIA:
  A1 "boundary exists and is used"  MET — DatasetSource gh:5477 + HuggingFaceSource gh:5513 (pure delegation, call-time globals); harvest_category routes discovery gh:6288, preview open gh:6014 via _preview_fetch(source,item) gh:6479, bulk open gh:6754, license gh:6449, plan-item provider=source.provider gh:6432; runtime-proven through run() (fetch=1, open=2, license=1)
  A2 "zero drift"  MET — 856 passed/1 skipped; baseline 838/1 reproduced at 31c21df in a worktree; no existing test edited; raw HF ids proven across DB/staging/sidecar/records; no prefixed artifacts (log 08 + test_hf_fixture_run_raw_ids_and_delegation)
  A3 "key helper"  MET — gh:5570; firsthand passthrough/namespaced/deterministic/injective PASS (log 08); 6 tests; colon/empty provider do not raise (FLAG 2, A3 verbatim still met)
  A4 "no kaggle dep"  MET — QAQC's own subprocess meta_path blocker: import OK + machinery OK, rc=0 (log 08); no kaggle import text, no kaggle* module vars
  A5 "scope"  MET — tree_audit PASS; 12 diff hunks all in the provider seam; no SCHEMA_VERSION/provenance/ledger/sidecar change
FIRSTHAND:
  - A1 four call sites read + runtime spied  PASS — gh:6288/6014/6449/6754/6432; run() e2e built 1 HuggingFaceSource from own api/loader, counts fetch=1 open=2 license=1, raw-id row, prefixed=0 (log 08)
  - non-vacuity mutations M1-M4 (each source. call site removed in scratch)  PASS — each caught by test_custom_source_replaces_all_three_responsibilities (log 09)
  - HF-namespacing mutation M5  PASS — 5 failed/13 passed, ids match orchestrator's run (log 09)
  - pre-fix worktree @31c21df + new tests  PASS — rc=2 collection error; symbols absent at base (log 09)
  - A3 edge cases own script  PASS for A3 verbatim; colon/empty provider do NOT raise (FLAG 2) — log 08
  - A4 own subprocess blocker  PASS — QAQC-A4-SUBPROCESS-OK rc=0 (log 08)
  - provider attribution custom source  PASS — plan items got 'kaggle' from source.provider (log 08); hardcode mutation M6 NOT caught by tests (FLAG 1)
  - A5 schema/ledger scan of diff  PASS — none (SCHEMA_VERSION=10 untouched at gh:779)
DISPOSITIONS:
  - run() deviation  ACCEPT — A1 is met in effect: run()'s 5-arg call (gh:10609) reaches harvest_category(source=None) which builds HuggingFaceSource from its own api/loader and routes all four sites through it (runtime-proven, log 08); explicit source= at the run() call site would TypeError the frozen r9 five-arg doubles (tests/test_remediation_r9.py:321,347; pinned at tests/test_remediation_r14.py:106-110), violating A2; test_explicit_huggingface_source_matches_default_run proves explicit==default equivalence
FAILURES:
  (none)
FLAGS_FOR_AUDITOR:
  - FLAG 1: no test catches a hard-coded plan-item provider (mutation M6 stayed green); code correct at gh:6432, gap is test coverage only
  - FLAG 2: qualified_dataset_key does not raise on colon/empty provider ('kaggle:x:ds', ':ds') — handoff §4.3 phrasing anticipated raising; A3 verbatim met; collision pinned out-of-scope by test_qualified_key_known_theoretical_collision_is_out_of_scope
  - FLAG 3: literal §2.1 "run() passes the HF source explicitly" remains unmet by design; closing it requires a process-approved edit of frozen r9 doubles, not a coder change
  - pre-existing locked .git/worktrees metadata (incl. dh_kaggle1_falsify) cannot be pruned on this machine; QAQC scratch worktrees were removed cleanly
UNVERIFIED:
  - none material; all battery lines and firsthand items above were executed and logged (qa_qc/reports/logs/KAGGLE-1_iter1_20261206T_qaqc_01..12_*.log)
VERDICT: PASS
=== END RETURN ===
```
