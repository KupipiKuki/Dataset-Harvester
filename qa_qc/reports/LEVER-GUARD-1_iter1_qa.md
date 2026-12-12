# LEVER-GUARD-1 iteration 1 — QAQC report

## 1. Header

- **Task:** LEVER-GUARD-1 — one-action lever guard (Part A) + FLAG-1/2/3
  micro-fixes (Part B), criteria L1–L10.
- **Role:** QAQC (MiniMax M3.1 Flash — a different model family from the
  coder, Qwen3.8 Flash) · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Binding inputs read in full:** `handoffs/LEVER-GUARD-1_qaqc_handoff.md`
  (the gate contract), `handoffs/LEVER-GUARD-1_coder_handoff.md` (L1–L10,
  preserve list, L5 adjudication),
  `qa_qc/reports/LEVER-GUARD-1_iter1_coder.md` (coder report verbatim,
  including the CONSUMPTION_MAP), `handoffs/README.md` §7.6 (skeleton).
- **BASE_COMMIT:** `95430cf` · **HEAD at return:** `84ded81`
  (`git rev-parse --short HEAD` observed).
- **Tree at return:** 10 modified (module, README, 8 test files) + 6 untracked
  (`tests/test_lever_guard.py`, the coder report, my 3 probe scripts under
  `qa_qc/reports/`, and this report).
- **Fences honored:** no source/test/probe/config file modified by me; no
  commits; no write to the checkout's `harvested_datasets/` (entries still
  dated 12/7/2026) or `harvester_state.db` (LastWriteTime 12/2/2026 11:37:28
  AM — unchanged); crafted fixtures only, all in throw-away temp dirs; both
  falsification worktrees removed; CA repo untouched; no orphan temp dirs.
- **Verdict:** **FAIL** — one numbered failure (F1), L7 header-claim clause.
  Everything else (the guard itself, the preserve list, the L5 adjudicated
  update, the FLAG-1 wrap, FLAG-2/3 wording, docs, pins, battery, hygiene) is
  clean and independently reproduced.

---

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q`

```
1235 passed, 1 skipped in 149.91s (0:02:29)
```

Matches the architect-observed 1235/1 and the coder's claim. Arithmetic
reconciliation (observed, not copied): `tests/test_lever_guard.py` collects
**122** tests, `tests/test_exec1b_io_exec.py` collects **71** (2 of them new),
the full suite is 1235 ⇒ 1235 − 124 new = **1111 prior** (the base count),
0 removed, 1 changed (the L5 adjudicated update, still one test).

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)  PYFLAKES_EXIT=0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed` (sentinel — the gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENT_EXIT=0
```

### 2.4 `python qa_qc/probe_findings.py` (default — per-line judgement, not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
DEFAULT_EXIT=1
```

All 13 lines INFO (no defect reproduces); the non-zero default exit is the
inverted pre-remediation assertion, per handoff §4.

### 2.5 `python gemma_dataset_harvester.py --help`

```
HELP_EXIT=0
```

Renders the new truthfulness text (observed):
`--workers ... Harvest mode only: the pre-work lever guard refuses it with any
action lever.` · `--timeout ... Harvest mode only: the pre-work lever guard
refuses it with any action lever.` · `--duplicate-threshold ... Consumed by the
bare audit only (the pre-work lever guard refuses it elsewhere).` · all six
"combine with nothing else" levers now read "(the pre-work lever guard
enforces this: conflicting flags refuse loudly before any work)".

### 2.6 `git status --porcelain`

```
 M README.md
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_exec1a_payload_census.py
 M tests/test_exec1b_io_exec.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_request_tombstone.py
?? qa_qc/reports/LEVER-GUARD-1_iter1_coder.md
?? qa_qc/reports/lg1_probe_lever_matrix.py
?? qa_qc/reports/lg1_probe_preserve_list.py
?? qa_qc/reports/lg1_probe_static_ast_sites.py
?? qa_qc/reports/LEVER-GUARD-1_iter1_qa.md
?? tests/test_lever_guard.py
```

(The last three probe scripts and this report are QAQC evidence files under
`qa_qc/reports/`; no task file was touched by me.)

### 2.7 `git diff --stat 95430cf`

```
 README.md                               |  18 +
 gemma_dataset_harvester.py              | 324 +++++++++++++++--
 handoffs/LEVER-GUARD-1_coder_handoff.md | 262 ++++++++++++++++++++++++++++++
 handoffs/LEVER-GUARD-1_qaqc_handoff.md  | 612 ++++++++++++++++++++++++++++++++
 tests/test_defer_source.py              |   4 +-
 tests/test_duplicate_report.py          |  16 +-
 tests/test_exclusion_durability.py      |   4 +-
 tests/test_exec1a_payload_census.py     |   6 +-
 tests/test_exec1b_io_exec.py            |  57 ++-
 tests/test_remediation_r16.py           |   2 +-
 tests/test_remediation_r6.py            |   2 +-
 tests/test_request_tombstone.py         |   6 +-
 12 files changed, 1254 insertions(+), 59 deletions(-)
```

The two `handoffs/` hunks are the dispatch-issue commits `e26dcf4` and
`84ded81` themselves (issue of this handoff), not task edits — confirmed by
`git diff --stat HEAD` showing only the ten task files.

### 2.8 `python qa_qc/tree_audit.py` (scope / byte-identity / EOL)

```
[1] SCOPE
  tracked modified : 10 (expected 10)          scope: PASS
  untracked        : 5 (all allowed)           untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 882 tracked file(s); the only changes are the 10 declared file(s)
                                              byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 15 text file(s), 0 binary skipped    eol: PASS
=== VERDICT ===  TREE AUDIT: PASS
```

### 2.9 CR byte-scan (independent of tree_audit)

```
CR README.md: 0 · CR gemma_dataset_harvester.py: 0 · CR tests/test_defer_source.py: 0
CR tests/test_duplicate_report.py: 0 · CR tests/test_exclusion_durability.py: 0
CR tests/test_exec1a_payload_census.py: 0 · CR tests/test_exec1b_io_exec.py: 0
CR tests/test_remediation_r16.py: 0 · CR tests/test_remediation_r6.py: 0
CR tests/test_request_tombstone.py: 0 · CR tests/test_lever_guard.py: 0
CR qa_qc/reports/LEVER-GUARD-1_iter1_coder.md: 0 · CR qa_qc/reports/lg1_probe_*.py: 0
TOTAL_CR 0
```

### 2.10 Module diff hunk map (16 hunks — matches the coder's §5.2 map)

```
@@ -939,10 +939,22 @@  version block / LEVER-GUARD-1 annotation
@@ -2928,12 +2940,15 @@  FLAG-3 comment (classify_test_payload)
@@ -3498,7 +3513,14 @@  FLAG-1 wrap (_io_exec_parse_pairs)
@@ -10187,6 +10209,204 @@  guard section (+204 lines)
@@ -12452,6 +12672,23 @@  run() docstring
@@ -12464,21 +12701,25 @@  --workers / --timeout
@@ -12489,7 +12730,9 @@  --recover help
@@ -12534,7 +12777,9 @@  --open-request help
@@ -12547,7 +12792,8 @@  --clear-request help
@@ -12589,7 +12835,9 @@  --duplicate-report help
@@ -12598,10 +12846,13 @@ --duplicate-threshold help
@@ -12674,7 +12925,8 @@  --retire-source help
@@ -12717,7 +12969,9 @@  --defer-source help
@@ -12797,6 +13051,14 @@  guard call site
@@ -12994,16 +13256,12 @@ kaggle subsumption
@@ -13011,16 +13269,12 @@ discovery subsumption
```

Guard call site vs. the work boundary (observed line numbers):

```
13061: _lever_guard(args)
13073: _configure_console_logging()
13075: cfg = validate_config(yaml.safe_load(Path(args.config).read_text(...)))
13132: if not _acquire_run_lock(lock_path, mode):      <- first lock
13286: if not _acquire_run_lock(lock_path, "revise" ...): <- harvest/revise lock
```

The guard fires **before** the console handler, **before** the config read and
**before** every lock acquisition.

---

## 3. Per-criterion table

| # | verdict | evidence |
|---|---|---|
| **L1** | MET | `_ACTION_LEVERS` (module:10233) = exactly the 14 flags (pinned by `test_action_set_pinned`). My **own** 12-combination CLI matrix (§4.1): all 12 exit **rc 1**, every message a bounded single line naming the conflicting flags, and **nothing executed** — the temp dir held only `cfg.yaml` before and after (no state DB, no `.lock`, no `out/`, no report). The three TOMB-1 auditor probes are included verbatim and all refuse (§4.1 rows 1–3). Guard at module:13061, before the config read (13075) and both locks (13132/13286). |
| **L2** | MET | 6 knob forms × 8 actions refuse with `"<knob> is a harvest-mode flag; it cannot be combined with the action lever <action> (LEVER-GUARD-1)"` — "harvest-mode flag" substring preserved (the two pre-existing tests matching it are zero-diff and green, §4.4). Presence tracking verified independently: `DEFAULT_HARVEST_WORKERS=1`, `GEMMA_TIMEOUT_SECONDS=60.0`, `DUP_THRESHOLD_DEFAULT=0.9`; an explicit `--workers 1` / `--timeout 60` / `--duplicate-threshold 0.9` still refuses (§4.2). `_SuppliedFlagAction` verified in isolation: defaults unchanged (1, 60.0, 0.9), explicit-default values land in the supplied set, the set does not accumulate across parses (fresh namespace per `parse_args`). Harvest mode keeps all knobs: manifest `workers=3 llm_timeout=9.5`, `RUN_PARALLEL_SETTINGS` stamped, `--no-schema-cache` flipped `SCHEMA_CACHE_READS_ENABLED` (§4.6). |
| **L3** | MET | The consumption map was **re-derived from the helper bodies by me**, not copied (§4.3): every one of the 12 modifiers matches the code, including the two interpretive edges — `--list-deadletters` + `--category` **ALLOWED** (the query is unscoped but `args.category` is consulted at module:13152 for the recover-hint suffix) and `--decide-split-role` + `--category` **REFUSED** (its `target_cats` parameter is never read in the body at 11026–11074). Dead modifiers refuse: my own 13-case dead-modifier CLI matrix (§4.3) all rc 1 with "… is not consumed by …". |
| **L4** | MET | My **own** 24-leg preserve-list CLI probe: **24/24 PASS** (§4.4) — 12 execution legs rc 0 / documented rc 3, 12 refusal legs rc 1 with the original message and nothing created. Includes the subsumed `--revise --kaggle-config` / `--revise --discovery-config` refusals (same "harvest-mode flag" substring), the PATH-without-defer guard, defer+bare, the missing retire/defer inputs, the malformed request id, workers<1, timeout≤0, threshold out of range. `--list-requests` still creates no `.lock`. The full prior suite is green except the L5 update. |
| **L5** | MET | `tests/test_duplicate_report.py:546-560` now expects `pytest.raises(ValueError, match="one action lever")` and asserts **neither** `duplicate_report.json` **nor** `harvest_manifest.json` is written (the two "not exists" assertions are preserved, the expectation is strengthened). The docstring documents the deviation (R-12 precedent, architect-adjudicated). It is the **only** changed behavioral expectation in the whole tree (§4.7). Falsified at base: `Failed: DID NOT RAISE ValueError` with the base console showing the audit silently running alone (§6). |
| **L6** | MET | Bare = action, PATH = input: my CLI run `--defer-source … --duplicate-report rep.json` **passed the guard** and reached `_run_defer_source` (module:13209) with the PATH as an input — one action, not two. The defer+bare carve-out message is **byte-identical** to the in-helper one (both concatenate to `"--defer-source takes a PATH with --duplicate-report (the bare flag form runs the standalone audit — it is not an input)"`) and now fires earlier. The PATH-without-defer guard is unchanged and still first (§4.5). |
| **L7** | **UNMET** | FLAG-1(a) is delivered: the `_io_exec_parse_pairs` wrap (module:3513–3523) is **idiom-identical** to the three REFINE sites (2954/2973/3434 — `with warnings.catch_warnings(): warnings.simplefilter("ignore", SyntaxWarning)` inside the existing `try`, `_PAYLOAD_PARSE_ERRORS` handling byte-identical), the two zero-leak tests reach the site directly *and* through `_freshness_io_exec`→`_io_exec_run_record` with the non-vacuity A/B probe, verdict+pairs unchanged, and the base fails with `assert [<class 'SyntaxWarning'>] == []`. FLAG-2 (test comment scoped to the suppression + the 4-reason R1 note) and FLAG-3 (precise ast.parse / literal_eval wording) are delivered. **BUT the binding sub-clause "The module header claim (~939-941, …) becomes TRUE for every static site" is NOT met**: `grep` finds **six** static ast sites, and two of them still leak — module:2499 `slice_python_functions()` and module:3071 `_python_deprecation_reasons()` (measured 1 SyntaxWarning each, §4.8). The change also **introduced two new false sentences** asserting the claim holds "for every static site" (module:950-951 and `tests/test_exec1b_io_exec.py:1155-1159`). See **FAILURES F1**. |
| **L8** | MET | README.md:109–126 adds exactly one "One action lever per invocation (LEVER-GUARD-1)" paragraph (+18 lines, the only README change). Every claim in it is true as written and independently confirmed (mutual exclusivity, bare-vs-PATH, pre-work refusal with no config read / lock / DB, harvest knobs refused with any action, dead modifiers refused, "enforcement, not advice"). Six lever help strings + `--workers`/`--timeout`/`--duplicate-threshold` + the `run()` docstring state the enforcement truthfully. `_SuppliedFlagAction` does **not** break `--help` (exit 0, text renders) or the manifest stamping (verified end-to-end, §4.6). |
| **L9** | MET | `HARVESTER_VERSION = "0.9.0-guard1"` (module:957) + the bump comment (942-956). **16** travelling pins, all minimal 1:1 substitutions — 8 literals (`defer_source:320`, `duplicate_report:185`, `exclusion_durability:567`, `exec1a:706`, `exec1b:840`, `r16:1087`, `r6:434`, `tombstone:178`) + 8 prose (`defer_source:30`, `exclusion_durability:563`, `exec1a:30`, `exec1a:703`, `exec1b:36`, `exec1b:837`, `tombstone:31`, `tombstone:176`). Scoped sweep `git grep -n 'exec1b1' -- '*.py' '*.md' ':!handoffs' ':!qa_qc'` → **only `gemma_dataset_harvester.py:936`** (the historical EXEC-1B-REFINE annotation). `git grep '0\.9\.0'` over README/configs/pyproject/requirements → only `pyproject.toml:55 version = "0.9.0"` (the packaging version, correctly untouched — the module comment states pyproject owns packaging metadata). |
| **L10** | PASS (battery) | Full suite 1235/1 exit 0; pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate); help exit 0; tree_audit PASS (scope 10/10, byte-identity 882 files, EOL 15 files); CR = 0; no orphan temp dirs; falsification at `95430cf` in a worktree (never stash) reproduced for the right reasons and the worktrees removed. The L10 battery is green; the FAIL is L7-specific (§3, §4.8, §7). |

---

## 4. Firsthand checks

### 4.1 L1 — my OWN multi-action CLI matrix (`qa_qc/reports/lg1_probe_lever_matrix.py`)

Real CLI subprocesses, each in a throw-away temp dir containing ONLY a crafted
config; the probe asserts rc, single-line bounded message and **created
files**. Observed (all rows: `rc=1`, `created=NONE`, single-line, bounded):

```
  1 NONE  L1 auditor probe A: --open-request REQ-2026-12-12-001 --defer-source org/x --defer-note n --deferred-by b
      msg: one action lever per invocation: --open-request + --defer-source are mutually exclusive
           actions — run() would silently drop or silently co-fire them (LEVER-GUARD-1); drop all but one
  1 NONE  L1 auditor probe B: --open-request REQ-2026-12-12-001 --clear-request REQ-2026-12-12-002
      msg: one action lever per invocation: --open-request + --clear-request are mutually exclusive actions — …
  1 NONE  L1 auditor probe C: --list-requests --workers 1        (workers == DEFAULT_HARVEST_WORKERS)
      msg: --workers is a harvest-mode flag; it cannot be combined with the action lever --list-requests (LEVER-GUARD-1)
  1 NONE  L1 own: --recover org/x --revise
  1 NONE  L1 own: --unlock --export-check
  1 NONE  L1 own: --list-requests --clear-request REQ-2026-12-12-003
  1 NONE  L1 own: --recover org/x --clear-schema-cache --list-deadletters      (three actions)
      msg: one action lever per invocation: --recover + --clear-schema-cache + --list-deadletters are mutually exclusive actions — …
  1 NONE  L1 own: --decide-license org/x --decide-split-role org/x --decision allow --decision-split train
  1 NONE  L1 own: --retire-source org/x --defer-source org/y --retire-note n --retired-by b --defer-note n2 --deferred-by b2
  1 NONE  L1 own: --duplicate-report --export-check
  1 NONE  L1 own: --recover org/x --duplicate-report
  1 NONE  L1 own: --clear-schema-cache --revise
```

`created=NONE` means the temp dir still contained only `cfg.yaml` — no
`harvester_state.db`, no `harvester_state.db.lock`, no `out/` tree, no report
file. Nothing was executed.

### 4.2 L2 — knob × action matrix, explicit-default presence tracking, harvest mode

From the same probe (all rc 1, `created=NONE`):

```
  1 NONE  --list-requests --timeout 60        (timeout == GEMMA_TIMEOUT_SECONDS)
           msg: --timeout is a harvest-mode flag; it cannot be combined with the action lever --list-requests (LEVER-GUARD-1)
  1 NONE  --unlock --workers 1                 (workers == DEFAULT_HARVEST_WORKERS)
  1 NONE  --export-check --duplicate-threshold 0.9   (== DUP_THRESHOLD_DEFAULT)
           msg: --duplicate-threshold is not consumed by --export-check (it belongs to --duplicate-report) — …
  1 NONE  --revise --no-schema-cache
  1 NONE  --recover org/x --kaggle-config k.yaml
  1 NONE  --recover org/x --discovery-config d.yaml
  1 NONE  --revise --kaggle-config k.yaml       (formerly a post-config raise)
  1 NONE  --revise --discovery-config d.yaml   (formerly a post-config raise)
```

Independent `_SuppliedFlagAction` probe (defaults + presence, run outside the
module's own tests):

```
defaults: 1 60.0 0.9 | supplied: None
explicit defaults: 1 60.0 0.9 | supplied: ['duplicate_threshold', 'timeout', 'workers']
partial: 4 timeout: 60.0 | supplied: ['workers']
DEFAULTS: 1 60.0 0.9
```

Harvest mode keeps the knobs (independent end-to-end run, no monkeypatching of
the module's own seams beyond the two stubs required for an offline harvest):

```
HARVEST_RC 0
RUN_PARALLEL_SETTINGS {'workers': 3, 'llm_timeout': 9.5}
manifest.run.workers 3 llm_timeout 9.5 version 0.9.0-guard1
SCHEMA_CACHE_READS_ENABLED False
```

### 4.3 L3 — the consumption map, re-derived by me from the helper bodies

I read each helper myself (line numbers = the delivered tree):

| helper | what it reads | map entry it justifies |
|---|---|---|
| `classify_test_payload` (2887) | static ast only | — (not a lever helper) |
| `_run_decide_license` (10968) | `args.decision` (10973), `args.decision_sha` (10979/10997), `args.decided_by` / `args.decision_note` (11003-11004), `target_cats` loops (10984/10997) | `--decision`, `--decision-sha`, `--decision-note`, `--decided-by`, `--category` |
| `_run_decide_split_role` (11026) | `args.decision` (11037), `args.decision_split` (11039), `args.decided_by`/`args.decision_note` (11059-11060); **`target_cats` appears ONLY in the signature (11027) — never read in the body** | `--decision`, `--decision-split`, `--decision-note`, `--decided-by`; **NOT** `--category`, **NOT** `--decision-sha` |
| `_run_retire_source` (11255) | `args.retire_note` (11266), `args.retired_by` (11267), `for cat in target_cats` (11280) | `--retire-note`, `--retired-by`, `--category` |
| `_run_defer_source` (11630) | `args.defer_note` (11642), `args.deferred_by` (11643), `args.duplicate_report` as a **PATH input** (11650-11660), `target_cats` (11669); `duplicate_threshold` NOT read | `--defer-note`, `--deferred-by`, `--category`, PATH shape; **NOT** `--duplicate-threshold` |
| `_run_export_check` (11882) | `target_cats` → `build_export_gate_report` (11898); no other args | `--category` |
| `_run_duplicate_report` (12567) | `args.duplicate_threshold` (12587), `requested_category=args.category` + `target_cats` (12587-12588) | `--duplicate-threshold`, `--category` |
| recovery block (13125-13191) | `--list-deadletters` query is **unscoped**, but `args.category` is consulted at **13152** for the recover-hint suffix (`+ (f" --category {cat}" if args.category is None else "")`) → advisory consumption; `--recover` → `_recovery_delete_dataset_rows(state_db, args.recover, target_cats)` (13155); `--clear-schema-cache` → `_recovery_clear_schema_cache(state_db, target_cats, args.dataset)` (13167); `--open-request`/`--clear-request` → ids only (13184-13187) | `--category` for recover / clear-schema-cache / list-deadletters; `--dataset` only for clear-schema-cache |
| `--unlock` (13090) / `--list-requests` (13115) | no scoping modifier at all | `--category` NOT consumed |
| `--revise` (13302 branch) | `for cat in target_cats` (13329) | `--category` |
| harvest mode | `for cat in target_cats` (13400) + `RUN_PARALLEL_SETTINGS["workers"/"llm_timeout"]` (13240-13241) + `SCHEMA_CACHE_READS_ENABLED` (13291) + the kaggle/discovery loaders (13260/13273) | `--category` + the five knobs |

**The two interpretive edges, confirmed firsthand:**

* `--list-deadletters` + `--category` → **ALLOWED**. The query at 13138-13141
  has no category predicate; `args.category` is read only at 13152 to
  *suppress* the `--category {cat}` hint suffix. The architect accepted the
  advisory reading; I confirm the site and that no verdict/scope changes.
* `--decide-split-role` + `--category` → **REFUSED**. `target_cats` is
  genuinely unread in the helper body (verified by reading 11026–11074 and by
  the grep in §4.8's method). My CLI run: `rc 1`, `--category is not consumed
  by --decide-split-role …`.

My own dead-modifier CLI matrix (all rc 1, `created=NONE`):

```
--list-requests --category qa_cat        -> --category is not consumed by --list-requests (it belongs to --clear-schema-cache + --decide-license + --defer-source + --duplicate-report + --export-check + --list-deadletters + --recover + --retire-source + --revise) — …
--unlock --category qa_cat                -> --category is not consumed by --unlock — …
--decide-split-role … --category qa_cat   -> --category is not consumed by --decide-split-role — …
--decide-split-role … --decision-sha abc  -> --decision-sha is not consumed by --decide-split-role (it belongs to --decide-license) — …
--open-request … --dataset org/x          -> --dataset is not consumed by --open-request (it belongs to --clear-schema-cache) — …
--export-check --dataset org/x            -> --dataset is not consumed by --export-check — …
--recover org/x --retire-note n           -> --retire-note is not consumed by --recover (it belongs to --retire-source) — …
--recover org/x --defer-note n            -> --defer-note is not consumed by --recover (it belongs to --defer-source) — …
--recover org/x --decision allow          -> --decision is not consumed by --recover — …
--recover org/x --decision-split train    -> --decision-split is not consumed by --recover (it belongs to --decide-split-role) — …
```

### 4.4 L4 — my OWN preserve-list probe (`qa_qc/reports/lg1_probe_preserve_list.py`)

**24/24 PASS.** Execution legs (rc as observed) and refusal legs (rc 1, the
original message, **no DB / no `.lock` / no output tree**):

```
PASS L4 recover+category                                        rc=0  db=True
PASS L4 clear-schema-cache+dataset+category                     rc=0  db=True
PASS L4 list-deadletters+category                                rc=0  db=True
PASS L4 defer-source+category+notes (+dup PATH)                  rc=0  db=True
PASS L4 defer-source sweep WITHOUT category                     rc=0  db=True
PASS L4 retire-source+category+notes                            rc=0  db=True
PASS L4 duplicate-report(bare)+category+threshold               rc=0  out=True
PASS L4 revise+category                                         rc=0  out=True db=True
PASS L4 list-requests (lock-free)                               rc=0  db=True  lock=False
PASS L4 unlock                                                  rc=0
PASS L4 export-check+category (empty corpus -> RUN_EXIT_EXPORT_BLOCKED=3)  rc=3
PASS L4 revise+kaggle (subsumed raise)   rc=1  msg='--kaggle-config is a harvest-mode flag; it cannot be combined with the action lever --revise (LEVER-GUARD-1)'
PASS L4 revise+discovery (subsumed raise) rc=1  msg='--discovery-config is a harvest-mode flag; it cannot be combined with the action lever --revise (LEVER-GUARD-1)'
PASS L4 duplicate-report PATH alone      rc=1  msg='--duplicate-report PATH is the DUP-CHECK-1 input for --defer-source; the standalone audit takes the bare flag (no path).'
PASS L4 defer + BARE duplicate-report    rc=1  msg='--defer-source takes a PATH with --duplicate-report (the bare flag form runs the standalone audit — it is not an input)'
PASS L4 retire-source missing --retire-note   rc=1  msg='--retire-source requires a non-blank --retire-note "<rationale>"'
PASS L4 retire-source missing --retired-by   rc=1  msg='--retire-source requires a non-blank --retired-by "<identity>"'
PASS L4 defer-source missing --defer-note    rc=1  msg='--defer-source requires a non-blank --defer-note "<rationale>"'
PASS L4 defer-source missing --deferred-by  rc=1  msg='--defer-source requires a non-blank --deferred-by "<identity>"'
PASS L4 malformed request id  rc=1  msg='--open-request: "not-a-req" is not a valid request id - expected the Corpus Architect pattern ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$ (REQ-YYYY-MM-DD-NNN)'
PASS L4 workers < 1           rc=1  msg='--workers must be an integer >= 1, got 0'
PASS L4 timeout <= 0          rc=1  msg='--timeout must be a positive number of seconds, got 0.0'
PASS L4 duplicate_threshold out of range  rc=1  msg='--duplicate-threshold must be in (0, 1], got 2.0'
PASSED 24/24
```

Two probe rows initially looked red and were **probe artifacts, not defects**,
re-verified and corrected in the probe: (a) the defer + dup-PATH leg needs a
real DUP-CHECK-1 report on disk (a missing file correctly raises
`--duplicate-report: cannot read rep.json` — and the traceback proves the
guard passed the pair through to `_run_defer_source` at module:13209);
(b) `--export-check` on an empty corpus returns **3** = `RUN_EXIT_EXPORT_BLOCKED`
(module:10037) — the documented export-gate exit, pre-existing and unrelated
to the guard.

The two subsumed-raise test files are **untouched and green**:

```
git diff HEAD --stat -- tests/test_kaggle_source_reads.py tests/test_discovery_filter.py   -> (empty: ZERO diff)
tests/test_kaggle_source_reads.py:457-458  with pytest.raises(ValueError, match="harvest-mode flag"):
tests/test_discovery_filter.py:812-813      with pytest.raises(ValueError, match="harvest-mode flag"):
python -m pytest tests/test_kaggle_source_reads.py tests/test_discovery_filter.py tests/test_exec1b_io_exec.py -q
    -> 177 passed
```

### 4.5 L6 — dual shape and the two pre-work guards

* Bare = action: `--duplicate-report` (True) is the 14th action; PATH (str) is
  not (module:10317 `"--duplicate-report": args.duplicate_report is True`).
* PATH + `--defer-source` is **one** action — my CLI run passed the guard and
  reached `_run_defer_source` (module:13209) with `args.duplicate_report ==
  "report.json"` as an input.
* The defer+bare carve-out message is byte-identical to the in-helper one:
  in-helper (11653-11658) `"--defer-source takes a PATH with --duplicate-report (the bare"
  " flag form runs the standalone audit — it is not an input)"`; guard
  (10338-10343) `"--defer-source takes a PATH with --duplicate-report (the"
  " bare flag form runs the standalone audit — it is not an"
  " input)"` — same concatenated string.
* PATH-without-defer: module:13040-13044 unchanged (no diff hunk) and still
  fires **before** the guard — my run `--recover org/x --duplicate-report
  report.json` produced the DUP-CHECK-1-input message, not the lever message.

### 4.6 L8 — docs, help, `_SuppliedFlagAction` side effects

* README:109-126 — one paragraph, +18 lines, the only README change
  (`git diff --stat` → `README.md | 18 +`). Every claim in it was checked
  against observed behaviour (mutual exclusivity, bare-vs-PATH, "before any
  work (no config read, no lock, no DB file)", harvest knobs refused with any
  action, dead modifiers refused, "enforcement, not advice").
* `--help` exit 0 and the new strings render (§2.5).
* `run()` docstring (module:12672-12693) states the enforcement truthfully:
  "two or more refuse, instead of one being silently dropped or the recovery
  block silently co-firing them … BEFORE the config read, before any lock,
  before any DB file — nothing is executed".
* `_SuppliedFlagAction` side effects spot-checked: `--help` unaffected;
  manifest stamping unaffected (`workers=3`, `llm_timeout=9.5`,
  `harvester_version=0.9.0-guard1`); `vars(args)` is never used in the module
  (`Select-String 'vars\(args\)'` → no hits), so the new private namespace
  attribute cannot leak into any manifest/state copy.

### 4.7 L9 — the 16 forced pins and the prose sweep

See §3 L9 for the enumeration and the sweep. Additional check: no test file
outside the declared set was touched (`tree_audit` byte-identity over 882
tracked files), and the new test file contains **no** version token at all
(`Select-String 'exec1b1|0\.9\.0'` in `tests/test_lever_guard.py` → no hits).

### 4.8 L7 — FLAG-1/2/3 and the header claim (**the failure**)

**FLAG-1(a) — the wrap.** Delivered and idiom-identical:

```
module:2952-2954  with warnings.catch_warnings(): / simplefilter("ignore", SyntaxWarning) / literal = ast.literal_eval(text)   [classify_test_payload]
module:2972-2974  with warnings.catch_warnings(): / simplefilter("ignore", SyntaxWarning) / tree = ast.parse(text)               [classify_test_payload]
module:3433-3435  with warnings.catch_warnings(): / simplefilter("ignore", SyntaxWarning) / tree = ast.parse(full_code)         [_io_exec_gate_reason]
module:3521-3523  with warnings.catch_warnings(): / simplefilter("ignore", SyntaxWarning) / literal = ast.literal_eval(text)   [_io_exec_parse_pairs]  <- NEW
```

All four are inside the pre-existing `try:` with the `except
_PAYLOAD_PARSE_ERRORS:` handling unchanged; there is no global
`warnings.filterwarnings` anywhere (`Select-String 'filterwarnings|simplefilter'`
→ exactly the 4 local `simplefilter` lines).

**The zero-leak tests** reach both required paths and are non-vacuous:
`test_guard_flag1_parse_pairs_leaks_no_syntax_warning` (direct
`_io_exec_parse_pairs`, `pairs == [("a\\*", "b\\s")]`, zero warnings) and
`test_guard_flag1_run_record_leaks_no_syntax_warning` (full
`_freshness_io_exec`→`_io_exec_run_record` path, verdict unchanged, zero
warnings); each calls `_raw_ast_emits_syntax_warning` as the A/B non-vacuity
probe. At the base the same tests fail with
`AssertionError: assert [<class 'SyntaxWarning'>] == []` (§6).

**FLAG-2** — the test comment (test_exec1b_io_exec.py:1082-1092) is now scoped
to the suppression and names the R1 allowlist change as a separate deliberate
behavior change (4 gate reasons). **FLAG-3** — module:2943-2951 now says
"ast.parse builds the tree (CPython 3.14 warns while folding a string constant
with an invalid escape) and ast.literal_eval compiles the text in eval mode".
Both are accurate.

**The header-claim clause — NOT met.** `grep` of every `ast.parse` /
`ast.literal_eval` in the delivered module finds **six** static sites, not
four:

```
module:2499  tree = ast.parse(source_code)   in slice_python_functions()        <- UNSUPPRESSED
module:2955  literal = ast.literal_eval(text) in classify_test_payload()        <- suppressed
module:2974  tree = ast.parse(text)            in classify_test_payload()        <- suppressed
module:3071  tree = ast.parse(full_code)       in _python_deprecation_reasons()  <- UNSUPPRESSED
module:3435  tree = ast.parse(full_code)       in _io_exec_gate_reason()         <- suppressed
module:3523  literal = ast.literal_eval(text)  in _io_exec_parse_pairs()         <- suppressed (FLAG-1)
```

Measured leaks (`qa_qc/reports/lg1_probe_static_ast_sites.py`, Python 3.14.6):

```
site1 classify_test_payload literal_eval (module:2955): warnings=0
site2 classify_test_payload ast.parse (module:2974):     warnings=0
site3 io_exec gate ast.parse (module:3435):              warnings=0
site4 _io_exec_parse_pairs literal_eval (module:3523):   warnings=0
RESIDUAL _python_deprecation_reasons (ast.parse):        warnings=1
RESIDUAL slice_python_functions (ast.parse):             warnings=1
TOTAL_WARNINGS=2
RAW ast.parse(invalid-escape) warnings=1 (category=SyntaxWarning)
UNSUPPRESSED static ast sites: module:2499, module:3071
```

Both residuals are the same class the F2 suppression was born in; the
EXEC-1B-REFINE iter-1 QAQC already measured them ("module:3056/2487 leak the
same class outside the io_exec flow", `qa_qc/reports/EXEC-1B-REFINE_iter1_qa.md`
§8 FLAG-1) and recommended the header sentence be scoped ("would be more
precise as 'the three payload-analysis ast.parse / ast.literal_eval calls'").

Consequently the **two sentences this change introduced are false**:

* `gemma_dataset_harvester.py:950-951` — "the FOURTH static ast site
  (_io_exec_parse_pairs' ast.literal_eval) now suppresses its SyntaxWarning
  locally like the other three (**the claim above holds for every static
  site**)". The claim above is module:939-941 "the static ast.parse /
  ast.literal_eval calls suppress their SyntaxWarning locally" — false for
  module:2499 and module:3071.
* `tests/test_exec1b_io_exec.py:1155-1159` — "EXEC-1B-REFINE left
  _io_exec_parse_pairs' ast.literal_eval unwrapped (audit FLAG-1: the module
  header claim read as if every static site suppressed locally). **The wrap
  below makes the claim true for EVERY static site**" — same falsehood.

**No test pins the claim** (mutation proof M3, §6): wrapping the two residual
sites leaves all **193** collected tests (122 guard + 71 exec1b) green, i.e.
the false sentence is invisible to the suite.

### 4.9 Battery hygiene and truthfulness sweep of the ENTIRE module diff

* No `print(` in any added line (grep of `^+` lines → no hits); no bare
  `except:`/`pass`/`TODO` in any added line; no global warning filter.
* No probe special-casing: the module and the new test file contain no
  reference to `probe_findings` / `qa_qc` paths (the `probe` hits in the
  module are pre-existing, unrelated code and comments).
* The guard is validation-only: it composes messages from fixed flag names,
  touches no file, takes no lock, opens no DB — proven by the `created=NONE`
  columns of §4.1/§4.2/§4.3 (no state DB, no `.lock`, no output tree after
  every refusal) and by the guard's position at module:13061 (before
  `_configure_console_logging` 13073, the config read 13075, and both
  `_acquire_run_lock` sites 13132/13286).
* The recovery block is untouched — `git diff HEAD -- gemma_dataset_harvester.py`
  has **no** hunk between module 13125 and 13191; the co-firing branches stay
  byte-identical, they simply stop being reachable for multi-action input.
* No `skip`/`xfail` in `tests/test_lever_guard.py`.
* The deleted post-config raises (`args.revise and args.kaggle_config` /
  `args.discovery_config`) are subsumed by the guard; the message substring
  "harvest-mode flag" is preserved (verified in §4.4).

---

## 5. Scope / byte-identity / EOL / coverage

* **Scope:** 10 tracked modified = the declared set (module, README, 8 test
  files). Untracked: `tests/test_lever_guard.py`, the coder report, my 3
  probe scripts, this report — all under the allowed set. **CLEAN.**
* **Byte-identity:** `tree_audit` compared 882 tracked files against HEAD;
  only the 10 declared files differ. **CLEAN.** (In particular
  `qa_qc/probe_findings.py`, `categories.yaml`, `configs/`, the cycle log,
  `.github/`, `pyproject.toml`, `requirements.txt` and the CA repo are
  byte-identical.)
* **EOL:** CR = 0 in all 15 modified/new text files (independent byte scan +
  `tree_audit` §3). **CLEAN.**
* **Coverage:** N/A — the handoff's battery does not require a coverage run
  and the repo has no configured coverage gate.

---

## 6. Falsification results

**Worktree at the base `95430cf`** (`git worktree add … 95430cf` — never
`git stash`; the coder's and my worktrees were removed afterwards and
`git worktree list` no longer shows them).

Copied `tests/test_lever_guard.py`, `tests/test_duplicate_report.py`,
`tests/test_exec1b_io_exec.py` into the base worktree and ran them:

```
115 failed, 79 passed in 37.66s
```

(the 79 passes are the `test_exec1b_io_exec.py` tests that do not touch the
guard; the 11 base-passes inside `test_lever_guard.py` are exactly the
absence-proof / no-regression cases: `test_path_shape_is_not_two_actions`,
`test_harvest_category_not_dead`, the 5 preserve-integration legs and the 5
existing-guard-ordering legs — correct that they pass at both trees.)

Right-reason spot checks at the base:

```
test_multi_action_refuses_pre_work_nothing_executed[…]
    E  FileNotFoundError: [Errno 2] No such file or directory: '…\no_such_config.yaml'
    (the base has NO pre-work refusal — it reads the config)
test_duplicate_report.py::test_composes_with_nothing_else
    E  Failed: DID NOT RAISE ValueError
    captured log: "Duplicate audit: 12 row(s), 3 source(s), 3 category(ies) … -> …\duplicate_report.json"
    (the pinned silent drop — the defect class itself)
test_exec1b_io_exec.py::test_guard_flag1_parse_pairs_leaks_no_syntax_warning
    E  AssertionError: assert [<class 'Synt…ntaxWarning'>] == []   (2 warnings)
```

**Mutation proofs on COPIES** (a detached worktree at `84ded81` with the
dirty working-tree module + tests copied in — the checkout was never
mutated):

```
M1  remove the multi-action check (`if len(actions) > 1:` -> `if False:`)
    -> 10 failed, 112 passed
       (all 9 test_multi_action_refuses_pre_work_nothing_executed params +
        test_defer_bare_duplicate_report_keeps_its_message)
M2  remove the FLAG-1 wrap (unwrap `ast.literal_eval` in _io_exec_parse_pairs)
    -> 2 failed, 69 passed
       (test_guard_flag1_parse_pairs_leaks_no_syntax_warning,
        test_guard_flag1_run_record_leaks_no_syntax_warning — SyntaxWarning assertion)
M3  (extra) wrap the two residual static sites module:2499 + module:3071
    -> 193 passed, 0 failed
       (the header claim's truth is pinned by NO test; the false sentence is invisible)
honest tree (mutation worktree before any mutation): 122 passed
```

Both required mutations fail the correct test. The M3 result is the
acceptance-testable evidence for FAILURE F1.

**Cleanup:** `git worktree remove --force` on both worktrees (exit 0); neither
directory remains; `git worktree list` shows only the pre-existing
(earlier-task) worktrees, which are out of scope. Temp-dir census after all
runs: no `lg1*` leftovers; the one scratch dir I created was removed.

---

## 7. Failures

**F1 — L7: the module-header claim is not true for every static site, and this
change added two sentences asserting that it is (false canonical comment
sentences + report overclaim).**

* **Evidence:**
  * `gemma_dataset_harvester.py:939-941` (pre-existing, unchanged) — "the
    static ast.parse / ast.literal_eval calls suppress their SyntaxWarning
    locally (console noise only, zero verdict change)".
  * `gemma_dataset_harvester.py:950-951` (**new in this change**) — "the
    FOURTH static ast site (_io_exec_parse_pairs' ast.literal_eval) now
    suppresses its SyntaxWarning locally like the other three (**the claim
    above holds for every static site**)".
  * `tests/test_exec1b_io_exec.py:1155-1159` (**new in this change**) — "The
    wrap below **makes the claim true for EVERY static site**".
  * `qa_qc/reports/lg1_probe_static_ast_sites.py` (observed, Python 3.14.6):
    six static ast sites — module:2499 (`slice_python_functions`) and
    module:3071 (`_python_deprecation_reasons`) are UNSUPPRESSED and each
    leaks **1** `SyntaxWarning` on an invalid-escape payload
    (`TOTAL_WARNINGS=2`); the four wrapped sites leak 0.
  * The binding clause is explicit — `handoffs/LEVER-GUARD-1_coder_handoff.md`
    L7(a): "The module header claim (~939-941, 'the static
    ast.parse/ast.literal_eval calls suppress their SyntaxWarning locally')
    **becomes TRUE for every static site**", and
    `handoffs/LEVER-GUARD-1_qaqc_handoff.md` §5 item 7: "the module header
    claim (~939) now true for EVERY static site (**grep all
    literal_eval/parse sites**)". The grep finds six sites, two unsuppressed.
  * The EXEC-1B-REFINE iter-1 QAQC already flagged this exact sentence
    (`qa_qc/reports/EXEC-1B-REFINE_iter1_qa.md` §8 FLAG-1/FLAG-2:
    "module:939-940 … would be more precise as 'the three payload-analysis
    ast.parse / ast.literal_eval calls'"; "module:3056/2487 leak the same
    class outside the io_exec flow") — the recommended remedy (scope the
    sentence) was not applied; instead a stronger, false assertion was added.
  * The coder's report overclaims: `qa_qc/reports/LEVER-GUARD-1_iter1_coder.md`
    §3 L7 — "header claim (module:936-941) **now true for every static site**"
    — contradicted by the probe output above; §4.6 repeats "its claim is now
    TRUE for every static site post-FLAG-1".
  * Materiality: console polish only (no verdict/reason/stat change), and no
    test pins the claim (mutation M3: 193/193 still green with the two
    residual sites wrapped). It is nonetheless a **false canonical comment
    sentence** and a **false acceptance criterion** under the handoff's own
    verdict rules.
* **Required change (acceptance-testable):** make the module-header claim
  true — either
  1. **wrap the two residual static sites** in the same local idiom
     (`with warnings.catch_warnings(): warnings.simplefilter("ignore",
     SyntaxWarning)`) — `gemma_dataset_harvester.py:2499` in
     `slice_python_functions()` and `gemma_dataset_harvester.py:3071` in
     `_python_deprecation_reasons()` — keeping their existing
     `except SyntaxError` handling byte-identical; **and** add a zero-leak
     assertion reaching both sites (invalid-escape `source_code` /
     `full_code` ⇒ zero `SyntaxWarning`, with the `_raw_ast_emits_syntax_warning`
     non-vacuity probe), or
  2. **scope the claim** — rewrite module:939-941 to name the payload-analysis
     sites only (the remedy the EXEC-1B-REFINE iter-1 QAQC FLAG-2 recommended:
     "the four payload-analysis ast.parse / ast.literal_eval calls"), and
     delete/reword the two new false assertions at module:950-951 and
     `tests/test_exec1b_io_exec.py:1155-1159` ("holds for every static site" /
     "makes the claim true for EVERY static site").
     Either way the delivered text must not claim more than the code does.
  * **Acceptance test:** `python qa_qc/reports/lg1_probe_static_ast_sites.py`
    must report `TOTAL_WARNINGS=0` **or** the module header and the test
    comment must name a site set that matches the code; and
    `python -m pytest tests -q` must stay green (1235+/1, plus any test added
    under option 1).
  * The coder report's L7 evidence line must be corrected to state what the
    code does (the overclaim is itself part of the failure).

*(No other failure. L1–L6 and L8–L10 are MET; the guard, the preserve list,
the L5 adjudicated update and the FLAG-1 wrap itself are correct.)*

---

## 8. Open flags for the next role / architect

1. **The three flagged decisions — all ACCEPT** (see the return block).
   Rationale for each is in §4.3 (edges) and §4.2 (presence tracking).
2. **Consumption-map scope note (non-blocking).** The map's `--category`
   entry includes `--list-deadletters` on an **advisory-only** use
   (module:13152 — the category only suppresses the `--category {cat}` hint
   suffix; the dead-letter query at 13138-13141 is unscoped). The architect
   accepted this reading; the map constant and the README wording both say
   "consumes", which is true but softer than "scopes". If the owner prefers
   the stricter reading, one dict entry + one test parametrization changes.
3. **`--duplicate-threshold` is refused outside the bare audit** (presence
   tracking), which is stricter than L3's minimum list — inside L3's general
   rule, accepted by the architect, and consistent with the map
   (`--duplicate-threshold` → `--duplicate-report` only). No existing test
   uses the flag outside the bare audit. A one-line dict change would relax it.
4. **The two post-config `revise`+kaggle/discovery raises were DELETED**
   (subsumed by the pre-work guard). The two pre-existing tests are zero-diff
   and green because the "harvest-mode flag" substring survives in the new
   message. Accepted by the architect; confirmed firsthand (§4.4).
5. **The prose-sweep claim is scoped.** The coder's return block says
   "git grep 'exec1b1' → only gemma_dataset_harvester.py:936"; literally the
   grep also hits `handoffs/*.md` and `qa_qc/reports/*.md` (workflow history
   artifacts, which the coder's §4.6 explicitly classifies as kept). The
   **code + tests** surface is clean (scoped grep → module:936 only). Not a
   failure — an observation on report wording.
6. **README wording (observation).** "the `--decision*` flags only with the
   two decide levers" is a necessary-condition statement; `--decision-sha` is
   in fact owned by `--decide-license` only. True as written, slightly loose.
7. **Residual console noise (non-blocking, but it is the F1 substrate):** the
   two residual `SyntaxWarning` sites are reachable in production paths
   (`_python_deprecation_reasons` is the python freshness path;
   `slice_python_functions` is the raw-code-file row slicing). If F1 is
   dispositioned as "scope the sentence", the residual leak remains — the
   owner may want it wrapped later (the architect's cycle-log carry was
   scoped to the io_exec site only).

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard + FLAG-1/2/3 micro-fixes
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 95430cf
HEAD_AT_RETURN: 84ded81
TREE_AT_RETURN: 10 modified, 6 untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter1_qa.md
BATTERY:
  pytest:           PASS 1235 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  L1  MET — my own 12-combo CLI matrix: all rc 1, bounded single-line messages naming the conflict, created=NONE (no DB/lock/out); 3 auditor probes included; guard module:13061 before config read (13075) and both locks (13132/13286)
  L2  MET — 6 knobs x actions refuse ("harvest-mode flag" + knob + action); explicit-default values refused via presence tracking (defaults 1/60.0/0.9 verified in isolation); harvest keeps knobs (manifest workers=3 llm_timeout=9.5, SCHEMA_CACHE_READS_ENABLED=False)
  L3  MET — map re-derived by me from the helper bodies (decide_license 10968, decide_split_role 11026 [target_cats unread], retire 11255, defer 11630, export_check 11882, duplicate_report 12567, recovery block 13125-13191 incl. the advisory args.category at 13152, unlock 13090, list_requests 13115, revise 13329, harvest 13400); 13-case dead-modifier CLI matrix all rc 1
  L4  MET — my own 24-leg preserve-list CLI probe 24/24 PASS (12 execution legs incl. list-requests lock-free; 12 existing loud refusals with message+order preserved); subsumed-raise test files ZERO diff and green (177 passed)
  L5  MET — test_duplicate_report.py:546-560 expects the refusal, both "not exists" assertions kept, deviation documented in the docstring; base fails DID NOT RAISE with the audit silently running alone; sole behavioral change
  L6  MET — bare=action/PATH=input (PATH+defer reached _run_defer_source at 13209 as an input); defer+bare message byte-identical to the in-helper string; PATH-without-defer guard unchanged (13040-13044) and still first
  L7  UNMET — FLAG-1 wrap (module:3521-3523) idiom-identical to 2954/2973/3434 and the 2 zero-leak tests reach both the direct site and the run_record path with non-vacuity A/B, but the binding clause "the module header claim becomes TRUE for every static site" is not met: module:2499 (slice_python_functions) and module:3071 (_python_deprecation_reasons) still leak 1 SyntaxWarning each (TOTAL_WARNINGS=2), and the change added two false sentences (module:950-951, test_exec1b_io_exec.py:1155-1159) — see FAILURES 1
  L8  MET — README.md:109-126 one-action note (only README change, +18) and every clause true as observed; six lever helps + workers/timeout/threshold helps + run() docstring truthful; --help exit 0 and new text renders; manifest workers=3/llm_timeout=9.5 stamped; vars(args) never used in the module
  L9  MET — HARVESTER_VERSION module:957 == "0.9.0-guard1"; 16 minimal pins (8 literals + 8 prose); scoped sweep leaves only module:936; pyproject 0.9.0 (packaging) correctly untouched
  L10 PASS (battery) — 1235/1 exit 0; pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate); help 0; tree_audit PASS (scope 10/10, 882 files byte-identity, 15 files EOL); CR=0; no orphans; falsification reproduced in a worktree (never stash), removed
FIRSTHAND:
  - 1  L1 multi-action matrix     PASS — 12 combos + the 3 auditor probes: rc 1, single-line bounded, created=NONE
  - 2  L2 knob x action matrix    PASS — 6 knob forms x 8 actions refuse; explicit defaults refuse; harvest keeps knobs (manifest stamped)
  - 3  L3 consumption map         PASS — re-derived from the helper bodies myself; both interpretive edges confirmed (list-deadletters advisory ALLOW at 13152; decide-split-role category REFUSE, target_cats unread)
  - 4  L4 preserve list           PASS — my own 24-leg CLI probe 24/24; existing refusals keep message+order; prior suite green except L5 + pins
  - 5  L5 adjudicated update      PASS — expects the refusal, base fails DID NOT RAISE, docstring documents it, no other behavioral change
  - 6  L6 dual shape              PASS — bare=action/PATH=input; defer+bare message byte-identical; PATH-without-defer first and unchanged
  - 7  L7 FLAG-1/2/3              FAIL — FLAG-1/2/3 delivered, but the header claim is false for 2 of 6 static ast sites (measured 2 leaks) and two new false sentences assert otherwise
  - 8  L8 docs                    PASS — README truthful; help renders; _SuppliedFlagAction does not break --help or the manifest stamping
  - 9  L9 forced pins             PASS — 16 minimal pins; scoped prose sweep clean (module:936 only); version grep clean
  - 10 falsification + mutations  PASS — worktree at 95430cf: 115 failed/79 passed, right reasons (FileNotFoundError, DID NOT RAISE, SyntaxWarning assert); M1 multi-action removal -> 10 failures; M2 FLAG-1 unwrap -> 2 failures; M3 (extra) wrapping the 2 residual sites -> 193 green (the claim is pinned by no test); worktrees removed
  - 11 battery + hygiene          PASS — full suite/pyflakes/sentinel/help/tree_audit/CR/orphan census green; whole module diff read: no print(), no swallowed exception, no global filter, no probe special-casing, guard takes no lock and creates no file
DISPOSITIONS:
  - the three flagged decisions   ACCEPT — (1) --duplicate-threshold presence-tracked refusal outside the bare audit: verified inside L3's general rule, consistent with the map, no preserve-list leg uses it; (2) --list-deadletters + --category ALLOWED: verified at module:13152 (advisory hint suffix only) vs --decide-split-role + --category REFUSED (target_cats never read in the body at 11026-11074); (3) subsumed post-config revise+kaggle/discovery raises deleted: verified the two test files have ZERO diff, are green, and the "harvest-mode flag" substring survives
FLAGS_FOR_AUDITOR:
  - the consumption map's --category entry for --list-deadletters rests on an advisory-only use (module:13152); accepted by the architect, verified firsthand — a stricter reading would refuse it
  - the prose-sweep return line "git grep exec1b1 -> only module:936" is literally true only for the code+tests surface; handoffs/ and qa_qc/reports/ keep their history prose (the standing rule allows it) — observation, not a failure
  - README "the --decision* flags only with the two decide levers" is a necessary-condition statement; --decision-sha is owned by --decide-license only — true as written, slightly loose
  - the two residual SyntaxWarning sites are reachable in production paths (python freshness / raw-code-file slicing); if F1 is dispositioned as "scope the sentence", the console noise remains
UNVERIFIED:
  - production-scale behaviour on a live corpus (no harvest was run against harvested_datasets/ — fenced) — ASSERTED (not executed)
  - the CA CLI-wrapper's own one-lever-per-invocation rail (outside this repo) — ASSERTED (not executed)
FAILURES:
  1. L7 header claim false + two new false sentences — evidence: gemma_dataset_harvester.py:939-941 (claim), :950-951 ("holds for every static site"), tests/test_exec1b_io_exec.py:1155-1159 ("makes the claim true for EVERY static site"); qa_qc/reports/lg1_probe_static_ast_sites.py -> TOTAL_WARNINGS=2, unsuppressed sites module:2499 (slice_python_functions) and module:3071 (_python_deprecation_reasons); mutation M3 -> 193/193 green with no test pinning the claim — required change: either wrap both residual sites in the same local catch_warnings/simplefilter idiom (keeping their except SyntaxError handling byte-identical) and add a zero-leak assertion reaching both, OR scope module:939-941 to the payload-analysis sites and delete/reword the two "every static site" assertions; in both cases correct the coder report's L7 overclaim and keep `python -m pytest tests -q` green
VERDICT: FAIL
=== END RETURN ===
```
