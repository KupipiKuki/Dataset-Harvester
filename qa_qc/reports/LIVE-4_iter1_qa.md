# LIVE-4 + DOC-2 — iteration 1 — QAQC verification report

Date: 2026-11-29
Base commit: `5412a79` ("live: LIVE-3 re-run recorded ...")
Verifier: QAQC gate (independent of the coder) — read-only w.r.t. source/tests;
the only files written by this gate are under `qa_qc/reports/`.
Task: **LIVE-4** (zero-candidate discovery warning) + **DOC-2**
(`quarantine_semantics` manifest note).

Verdict: **PASS** — 1 non-blocking documentation observation (O1).

---

## 1. Commands run (mandatory battery, exit codes captured)

| # | Command | Result | Exit |
|---|---------|--------|------|
| 1 | `python -m pytest tests -q` | `637 passed, 1 skipped in 58.92s` (final re-run; 69.47s→58.92s over two runs) | **0** |
| 1b | `python -m pytest tests/test_remediation_live4.py -v` | `6 passed in 0.59s` | **0** |
| 2 | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | no output | **0** |
| 3 | `python qa_qc/probe_findings.py` | 13/13 `INFO`, `PROBES COMPLETE: 0/13 suspected defects confirmed.` | **1** (expected — default mode) |
| 4 | `python qa_qc/probe_findings.py --expect-fixed` | `SENTINEL: all probes fixed (0 confirmed) - exit 0` | **0** |
| 5 | `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py,tests/test_remediation_r9.py" --allow-untracked "tests/test_remediation_live4.py,.github/,pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"` | scope PASS · byte-identity PASS · EOL PASS · `TREE AUDIT: PASS` | **0** |
| 6 | `python gemma_dataset_harvester.py --help` | 47 lines of usage, exit 0 | **0** |

Suite composition: 631 base tests + the 6 new `tests/test_remediation_live4.py`
tests = 637 passed, 1 skipped (the skip is the pre-existing
`freshness_auditor_world`/optional-dependency skip, unchanged).

Evidence scripts written by this gate (all under `qa_qc/reports/`, all
CR-free/LF):
`LIVE-4_iter1_shape_probe.py` (+ `_out.txt`), `LIVE-4_iter1_diag.py`
(+ `_out.txt`), `LIVE-4_iter1_r9_pin_check.ps1` (+ `_out.txt`),
`LIVE-4_iter1_r9_pin_diff.ps1` (+ `_out.txt`), `LIVE-4_iter1_slice_check.py`.

---

## 2. Acceptance-criteria table (C1–C6 + version/pins)

| Criterion | Verdict | Evidence |
|---|---|---|
| **C1** Zero candidates (all sources answer empty) → exactly ONE WARNING with category + query; `res["discovery_empty"] is True`; summary otherwise zeros; no exception | **MET** | `tests/test_remediation_live4.py::test_zero_candidates_warn_once_and_set_flag` PASSED (17 zero-counters pinned, `discovery_errors == []`). Independent probe (`LIVE-4_iter1_shape_probe.py` §A): `exactly ONE warning record :: n=1`; message (174 chars) `"WARNING 'power_systems': discovery returned ZERO candidates for search_query 'power systems grid' — check search_query against the Hub; the category harvests nothing this run"`; `discovery_empty is True`; `discovery_errors stays empty`; `datasets_checked == 0`; exactly one `ZERO candidates` console line; no exception raised (call returned normally). |
| **C2** Zero candidates + one source erroring → still warns (error rides the line), flag set, `discovery_errors` still lists that source | **MET** | `test_zero_candidates_partial_outage_still_warns` PASSED. Probe §C: `exactly ONE warning record :: n=1`; message contains `likes: RuntimeError: 429 Too Many Requests (simulated outage)`; `discovery_empty still set`; `discovery_errors[0].startswith("likes: RuntimeError: 429")`. |
| **C3** Non-empty candidates → no such warning, `"discovery_empty" not in res` | **MET** | `test_nonempty_candidates_no_warning_no_flag` PASSED (contrast leg first, so the negative is not vacuous — it fails at base). Probe §D: `'discovery_empty' absent from the normal summary`; console output of the non-empty run is `''` (no ZERO line). |
| **C4** All three sources failing → still raises (unchanged), flag never set | **MET** | `test_all_sources_fail_still_raises_without_warning` PASSED (contrast leg pins the 2-of-3 vs 3-of-3 boundary: at 2-of-3 the flag IS set, i.e. the LIVE-4 branch; at 3-of-3 the abort fires). Probe §D: `all-sources-failed still raises RuntimeError('all rank sources failed')` and `all-sources-failed emits NO warning`. Abort block verified at module `:4239-4248`, LIVE-4 branch at `:4270-4282` — i.e. the abort precedes the branch, so the flag cannot be set in the all-fail case. |
| **C5** Harvest manifest carries `quarantine_semantics` mentioning dedup/queue/events | **MET** | `test_harvest_manifest_carries_quarantine_semantics` PASSED (real `run()`; asserts `manifest["quarantine_semantics"] == gh._QUARANTINE_SEMANTICS_NOTE`, plus `events` / `work queue` / `dedup` / `sha256(full_code)` / `not queue depth` / `6,680` + `4,745`). Probe §E: `quarantine_semantics == _QUARANTINE_SEMANTICS_NOTE`. |
| **C6** Revise-mode manifest carries it too | **MET** | `test_revise_manifest_carries_quarantine_semantics` PASSED (`manifest["run"]["mode"] == "revise"` + identical note). |
| `HARVESTER_VERSION == "0.9.0-live4"` | **MET** | module `:698` `HARVESTER_VERSION = "0.9.0-live4"`; docstring `:187`; version comment block `:680-682`. |
| r6:434 / r16:1076 pins updated | **MET** | `tests/test_remediation_r6.py:434` → `... == gh.HARVESTER_VERSION == "0.9.0-live4"`; `tests/test_remediation_r16.py:1076` → `assert gh.HARVESTER_VERSION == "0.9.0-live4"`. Version-literal-only edits (diff hunks are one line each). |
| "nothing else semantically changed" | **MET** | Module diff reviewed hunk by hunk (7 hunks: docstring version line, version comment, `HARVESTER_VERSION`, logging comment (comment-only), the LIVE-4 branch, the note constant, the two manifest emissions). **Behavioural drift measured against the base module**: the base `5412a79` module was loaded side by side (`importlib` from `git show`) and driven with the identical fixture — `summary key sets identical to the BASE module :: new-only=[] base-only=[]` and `summary VALUES identical to the BASE module :: {}` (zero differences). No `raise` added, no exit-code change, no 11-status taxonomy change, no `discovery_errors` semantic change. |

---

## 3. Adversarial checks

### 3.1 Falsification (executed, not inherited)

`git worktree add $TEMP/opencode/live4-falsify-qa 5412a79` → copy **only**
`tests/test_remediation_live4.py` into it → run with the **base** conftest:

```
FAILED tests/test_remediation_live4.py::test_zero_candidates_warn_once_and_set_flag      E assert 0 == 1  (+ where 0 = len([]))
FAILED tests/test_remediation_live4.py::test_zero_candidates_partial_outage_still_warns E KeyError: 'discovery_empty'
FAILED tests/test_remediation_live4.py::test_nonempty_candidates_no_warning_no_flag      E KeyError: 'discovery_empty'
FAILED tests/test_remediation_live4.py::test_all_sources_fail_still_raises_without_warning E KeyError: 'discovery_empty'
FAILED tests/test_remediation_live4.py::test_harvest_manifest_carries_quarantine_semantics E KeyError: 'quarantine_semantics'
FAILED tests/test_remediation_live4.py::test_revise_manifest_carries_quarantine_semantics  E KeyError: 'quarantine_semantics'
6 failed in 1.78s
```

**Exact counts: 6 failed, 0 passed.** Failure modes are assertion/KeyError
failures on the missing fix (no collection noise, no NameError).
Cleanup: `git worktree remove --force` + `git worktree prune`;
`git worktree list` → only `main`; `git stash list` → empty; the repo
working tree is byte-identical to before the check. **No `git stash` was used.**

### 3.2 The `tests/test_remediation_r9.py` edit — ADDITIVE / PIN-PRESERVING (not a weakening)

Exact hunk (`git diff HEAD -- tests/test_remediation_r9.py`):

```diff
@@ -370,10 +370,12 @@ def test_run_category_failure_isolated_and_manifest_incremental(tmp_path, monkey
         # rows_scanned precedent): the manifest gains the scan_semantics
         # note key (R-12 audit (e) — surface rows_scanned/truncated so
         # consumers need no docstring archaeology) at its fixed end
-        # position.
+        # position. LIVE-4/DOC-2 adaptation (same precedent): the second
+        # note key quarantine_semantics (the event-vs-queue semantics
+        # note) extends that fixed end position.
         assert list(snap) == ["run", "categories", "datasets",
                              "retention_policy", "records_saved_semantics",
-                             "scan_semantics"]
+                             "scan_semantics", "quarantine_semantics"]
         assert len(snap["categories"]) == idx
         assert isinstance(snap["retention_policy"], str)
```

Judgement: **additive.** One string added to the expected list of an
**exact-equality** assertion (`assert list(snap) == [...]`); no assertion
deleted, no assertion loosened, no `in`/`>=`/`subset` softening; the two
neighbouring assertions (`len(snap["categories"]) == idx`,
`isinstance(snap["retention_policy"], str)`) are untouched; the comment is
extended in the same "documented adaptation" style the file already used for
the R-16 `scan_semantics` precedent.

Proof the pin is still **live** (scratch copy built OUTSIDE the repo, repo
untouched — `LIVE-4_iter1_r9_pin_check.ps1` / `_r9_pin_diff.ps1`):

* leg 1, module **as landed** → `test_run_category_failure_isolated_and_manifest_incremental` **PASSED** (exit 0);
* leg 2, both `"quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,` emission
  lines removed from the scratch module → **FAILED**, exit 1:

```
E  AssertionError: assert ['run', 'categories', 'datasets', 'retention_policy',
E  'records_saved_semantics', 'scan_semantics'] == ['run', 'categories', 'datasets',
E  'retention_policy', 'records_saved_semantics', 'scan_semantics', 'quarantine_semantics']
E    Right contains one more item: 'quarantine_semantics'
tests\test_remediation_r9.py:376: AssertionError
```

i.e. removing the DOC-2 note still breaks the r9 pin → the edit is a
**pin-preserving adaptation, not a weakening**. (Scratch dirs removed;
`git status` confirms the repo tree unchanged.)

### 3.3 Warning shape

`LIVE-4_iter1_shape_probe.py`:

* §A zero-candidate path: exactly **one** `LOG.warning` record (`levelno == WARNING`),
  message length **174** ≤ 800, **no raw `\n`/`\r`** inside the message,
  names the category (`power_systems`), names the **exact** query
  (`power systems grid`) and carries the `check search_query` hint;
  console output contains exactly **one** `ZERO candidates` line.
* §B pathological config (query = `"q\n" + "x"*2000`): still exactly one
  record, message **length 800** (truncated tail, not a second line), no raw
  newline survives, one console line → the R-16 newline/bound discipline holds.
* §C partial outage: the partial discovery error rides the **same** line
  (`"; partial discovery failures: likes: RuntimeError: 429 Too Many Requests (simulated outage)"`).

Operator-visible line (console format `"%(message)s"`):

```
WARNING 'python': discovery returned ZERO candidates for search_query 'q' — check search_query against the Hub; the category harvests nothing this run
```

### 3.4 Sparse flag / no leak

* zero path → `summary["discovery_empty"] is True` (and, through a real
  `run()`, `manifest["categories"][0]["discovery_empty"] is True`);
* normal (non-empty) path → `"discovery_empty" not in res`, and the base module
  has no such key either (key sets identical);
* all-sources-failed path → the call raises before the branch; **no warning
  record is emitted at all**;
* no leak: through a real `run()`, `no dataset entry carries discovery_empty`
  and `category summary of a normal run has no discovery_empty` (per-dataset
  manifest entries are built by `_category_manifest_entries` and never receive
  the category-summary key).

### 3.5 Manifest note — one definition, two emissions, identical text

```
5305: _QUARANTINE_SEMANTICS_NOTE = (          <- the ONLY definition
5874: "quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,   <- revise writer
5929: "quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,   <- harvest writer
```

`"quarantine_semantics"` appears exactly twice in the module; both emissions
reference the same constant, so the text is identical by construction.

Content audit against the DOC-2 requirement:

| Required element | Present? | Where |
|---|---|---|
| events vs queue | yes | "quarantined = this dataset's per-dataset freshness-failure **EVENTS**, summed in the category summary … The materialized quarantine.jsonl is the R-6 **WORK QUEUE**, not the event ledger" |
| the dedup key | yes | "_compact_category dedups it by **sha256(full_code)** (first owner wins)" |
| "not queue depth" | yes | "the counter is **NOT queue depth**" |
| the LIVE-2 anchor | yes | "LIVE-2 anchor: **6,680** quarantine events across the two production passes compacted to **4,745** unique records in quarantine.jsonl" |

Factual cross-check of the note against the code and the live notes:
* `summary["quarantined"] += 1` per quarantined record event (module `:4729`)
  and the per-dataset entry stores the per-dataset count (`:4903`) → the
  counter really is an **event** count;
* `_compact_category` dedups the quarantine staging set by content sha and
  writes `quarantine.jsonl` from it (`:2647-2664`, `sha256(full_code)` via
  `_record_content_sha`/`_content_sha256` `:2107`) → the file really is the
  **deduped work queue**;
* `live/LIVE_RUN_NOTES.md` finding 2 (LIVE-2): "2,712 + 3,968 = 6,680
  quarantine *events* … `quarantine.jsonl` holds **4,745** unique records.
  Compaction dedups quarantine by `sha256(full_code)`" → the anchor numbers
  and the dedup key are correct.

### 3.6 Scope — every changed file

```
$ git diff --name-only HEAD
gemma_dataset_harvester.py
tests/test_remediation_r16.py
tests/test_remediation_r6.py
tests/test_remediation_r9.py
$ git ls-files --others --exclude-standard
qa_qc/reports/LIVE-4_iter1_coder.md      (coder's report)
qa_qc/reports/NEAR-1_corpus_measurement.md (pre-existing, not this task)
tests/test_remediation_live4.py          (new test file — declared)
(+ this gate's own evidence files under qa_qc/reports/)
```

* `gemma_dataset_harvester.py` — in fence (LIVE-4 branch `:4250-4282`, note
  `:5305-5314`, writers `:5874`/`:5929`, logging comment `:729-736`,
  version `:187`/`:680-682`/`:698`).
* `tests/test_remediation_r6.py`, `tests/test_remediation_r16.py` — in fence
  (version literals only).
* `tests/test_remediation_live4.py` — in fence (new, 6 tests).
* **`tests/test_remediation_r9.py` — the only file outside the declared
  fence.** Judged **ADDITIVE / PIN-PRESERVING** (see §3.2): the manifest
  key-list pin necessarily gains the new top-level key, the pin stays an
  exact-equality assertion, and it demonstrably still fails if the DOC-2
  note is removed. The coder flagged this as deviation D1 and it is the
  minimal possible edit to the file. **Accepted** — no weakening.
* Nothing else. Tree audit (scope + byte-identity over all 411 tracked files
  + EOL) PASS. No `git stash` used, no worktree left behind.

---

## 4. Regression notes

* **Probes**: 13/13 print `INFO` in both modes; default exit **1**
  (expected — the pre-remediation semantics), `--expect-fixed` sentinel exit
  **0**. No probe flipped INFO → BUG-CONFIRMED. (Probe 6/7 exercise
  `harvest_category` with **non-empty** discovery, so the LIVE-4 branch does
  not perturb them.)
* **Suite**: 637 passed / 1 skipped (631 base + 6 new); the only difference
  from the base run is the new file. No existing test was edited except the
  two version literals and the additive r9 key.
* **Behavioural equivalence vs base** on the non-empty path: summary key set
  and every summary value identical to the base module (`VALUE DIFFS: {}`).
* **Exit codes**: unchanged — the zero-discovery `run()` still exits **0**
  (`rc=0`); the all-sources-failed path still raises the M-3 `RuntimeError`
  → `run()`'s per-category isolation → nonzero exit, as before.
* **Thread safety**: the LIVE-4 branch sits on the coordinator thread before
  any pool is created (module `:4270`, the pool phases start at `:4296+`);
  the R-14 print-safety contract is intact (the branch emits via `LOG`, not
  `print`, and never from a worker).

---

## 5. Non-blocking observations (no required change for this cycle)

* **O1 — stale module docstring (comment-only).** The coder amended the
  R-16 logging comment at `:729-736` (their deviation D3) because
  "library paths emit NOTHING" became false with the LIVE-4 warning. The
  **same claim is still made in the module docstring at `:163-166`**
  ("… library paths emit nothing (the R-14 coordinator/worker print-safety
  contract is preserved and strengthened: no thread class logs at all)"),
  and it is now equally false (`harvest_category` logs). The base file
  carried both statements (`git show 5412a79:gemma_dataset_harvester.py`,
  lines 164 and 730), so the coder's own D3 rationale applies to the
  docstring too. Suggested follow-up (one line, comment-only):
  *"library paths emit nothing but for the documented harvest_category
  LIVE-4 zero-candidate WARNING (coordinator thread, pre-pool)"*.
  Impact: documentation accuracy only — no behaviour, no criterion, no test.
* **O2 — the message body carries a literal `WARNING ` token.** The console
  format is `"%(message)s"` (the level name is dropped), so the explicit
  token keeps the severity visible in a captured log; the other
  `LOG.warning` call sites in the module (`:5827`, `:5851`) do not do this.
  Defensible, noted for consistency only.
* **O3 — the C3 fixture's non-empty path yields `HARVESTED_EMPTY`.**
  `slice_python_functions("def add(a, b): …")` returns `[]` for the
  3-line sample (`qa_qc/reports/LIVE-4_iter1_slice_check.py`), so the
  non-empty run checks 1 dataset but stores no record. The criterion is
  about the warning/flag, the test still pins `datasets_checked == 1`, and
  the **base module behaves identically** on that fixture — so the evidence
  is unaffected. Noted for the record.
* **O4 — note wording checked, not changed.** "quarantined = this dataset's
  per-dataset freshness-failure EVENTS, summed in the category summary" is
  accurate per `:4729` (summary += 1 per event) and `:4903` (per-dataset
  count).

### Note on this gate's own probe artifacts (transparency)

The first run of `LIVE-4_iter1_shape_probe.py` reported 3 failing checks of
*my own* probe, not of the deliverable: (a) the console handler is installed
by `run()` only, so my direct-call harness never wrote the line to the
captured stdout, and (b) the base module had not been given the canned LLM
double, so the two sides of the base/new comparison were different worlds
(`harvested_empty` 0 vs 1). Both were probe bugs; the corrected harness
(`_configure_console_logging()` inside the redirect; the same LLM double on
both module copies) passes every check, and the diagnosis is preserved in
`qa_qc/reports/LIVE-4_iter1_diag.py` / `_diag_out.txt` (base vs new
summaries are now identical: `VALUE DIFFS (base -> new): {}`).

---

## 6. Verdict

**VERDICT: PASS**

LIVE-4 (zero-candidate discovery warning) and DOC-2 (`quarantine_semantics`
manifest note) are correctly and completely implemented. The mandatory battery
is green end-to-end (637 passed / 1 skipped, pyflakes 0, 13/13 probes INFO
with the sentinel exit 0, tree audit PASS, `--help` exit 0). C1–C6 and the
version/pin requirements are each verified by direct execution, not by
re-reading the coder's report: exactly one sanitized, bounded, single-line
WARNING naming category + query + hint on the zero path (including the
partial-outage variant), a sparse `discovery_empty` flag that is present only
on that path and never leaks into per-dataset manifest entries, the M-3
all-sources-failed abort untouched, and one note constant emitted by both
manifest writers with accurate events-vs-queue/dedup-key/LIVE-2-anchor
content. Falsification was re-executed independently: 6 failed / 0 passed at
`5412a79`. The single out-of-fence file (`tests/test_remediation_r9.py`) is an
**additive, pin-preserving** adaptation — proven live by removing the DOC-2
emission in a scratch copy and watching the r9 pin fail — so it is not a
weakening and is accepted. One non-blocking documentation observation (O1:
the module docstring at `:163-166` still claims "library paths emit nothing",
the same claim the coder amended in the comment at `:729-736`) is recorded
for the next cycle.

Report path: `qa_qc/reports/LIVE-4_iter1_qa.md`
