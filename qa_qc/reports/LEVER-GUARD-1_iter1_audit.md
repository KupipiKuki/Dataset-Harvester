# LEVER-GUARD-1 iteration 2 (gate over iterations 1–2) — AUDITOR report

## 1. Header

- **Task:** LEVER-GUARD-1 — the one-action lever guard (Part A) + FLAG-1/2/3
  micro-fixes (Part B) + the iteration-2 six-site suppression fix.
- **Role:** AUDITOR (DeepSeek V4.1 Flash — a different model family from the
  coder Qwen3.8 Flash and the QAQC MiniMax M3.1 Flash; the architect Qwen4 Max
  shares the coder's family, so this gate is not absorbed).
- **Mode:** A (repo access), read-only. **Date:** 2026-12-12.
- **Handoff:** `handoffs/LEVER-GUARD-1_auditor_handoff.md` (binding; read in
  full), the contracts `..._coder_handoff.md` (L1–L10) and `..._coder_handoff_iter2.md`
  (F1 / option-a), `handoffs/README.md` §7.1–7.6.
- **Reports read:** `qa_qc/reports/LEVER-GUARD-1_iter{1,2}_coder.md`,
  `..._iter1_qa.md` (FAIL: L7/F1), `..._iter2_qa.md` (PASS, 4 observations).
- **Authority:** TOMB-1 auditor finding 2 (cycle log, `qa_qc/cycle_log.md:631`).
- **BASE_COMMIT:** `95430cf` · **HEAD at return:** `41af6fa` (two handoff-issue
  commits `e67d0f2`/`9f4f9c2` + the auditor-handoff-issue commit `41af6fa`;
  `git diff --stat 95430cf -- gemma_dataset_harvester.py README.md tests/`
  shows only the 10 declared files + the new test files).
- **Tree at return:** 10 modified (module, README, 8 test files) + 15 untracked
  (task/QAQC artifacts + 3 auditor probe scripts + this report). Tree DIRTY by
  design (dirty-tree protocol).
- **Fences honored by me:** no task file modified; no commit; 0 writes to
  `harvested_datasets/` or `harvester_state.db`; crafted fixtures in throw-away
  temp dirs only (each removed); zero temp orphans (`%TEMP%` `lg1aud|lg1x_|
  lg1iter2` count = 0); CA repo untouched.
- **Verdict:** **APPROVE** — the guard closes the defect class with nothing
  executed; the L7 fix makes the "every static site" claim TRUE and pins it
  structurally + behaviorally, with both former false sentences gone and
  behavior byte-identical; the four QAQC observations are all ruled
  non-blocking (defense-in-depth / wording only); battery, posture and the CA-
  wrapper coherence are clean.

---

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q`

```
1239 passed, 1 skipped in 177.77s (0:02:57)
PYTEST_EXIT=0
```

Matches QAQC's claim (1239/1) and the architect's observation. Suite green
with the 1 pre-existing environmental skip.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)  PYFLAKES_EXIT=0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed` (sentinel)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENT_EXIT=0
```

### 2.4 `python gemma_dataset_harvester.py --help`

```
HELP_EXIT=0
```

### 2.5 `git status --porcelain` / `git diff --stat 95430cf`

```
10 modified (module, README, 8 test files); 15 untracked (task/QAQC artifacts
+ 3 auditor probe scripts + this report)
git diff --stat 95430cf -- gemma_dataset_harvester.py README.md tests/ :
  README.md                           |  18 ++
  gemma_dataset_harvester.py          | 347 ++++++++++------
  tests/test_defer_source.py          |   4 +-
  tests/test_duplicate_report.py      |  16 +++--
  tests/test_exclusion_durability.py  |   4 +-
  tests/test_exec1a_payload_census.py |   6 +--
  tests/test_exec1b_io_exec.py        |  62 ++++++--
  tests/test_remediation_r16.py       |   2 +-
  tests/test_remediation_r6.py        |   2 +-
  tests/test_request_tombstone.py     |   6 +-
  10 files changed, 406 insertions(+), 61 deletions(-)
```

The `handoffs/` deltas are the issue commits, not task edits.

### 2.6 EOL (CR byte-scan)

```
CR in every modified/untrusted text file: 0   (independent byte scan)
```

### 2.7 Static ast census (`Select-String` on the module)

```
ast.parse / ast.literal_eval sites : 6  (2511, 2967, 2986, 3090, 3454, 3542)
warnings.simplefilter("ignore", SyntaxWarning) : 6  (2510, 2966, 2985, 3089, 3453, 3541)
with warnings.catch_warnings() : 6  (2509, 2965, 2984, 3088, 3452, 3540)
```

6 sites / 6 filters / 6 enclosures — balanced.

### 2.8 `SCHEMA_VERSION = 11` (unchanged; module grep)

### 2.9 Temp-orphan census: `%TEMP%` `lg1aud|lg1x_|lg1aud_pin|lg1iter2` → 0

---

## 3. Per-criterion table (L1–L10)

| # | verdict | evidence |
|---|---|---|
| **L1** | MET | `_ACTION_LEVERS` = exactly the 14 flags (module:10252-10257; `test_action_set_pinned`); `_lever_guard` (module:10346) called at module:13080, before the config read (13094), PyYAML guard (13084), console handler (13092) and both locks (13132/13286); no pre-guard `return` on the parse-success path (verified: lines 13042..13081 contain no `return`). My own 10-case CLI probe (§4.1): every multi-action combination rc 1, single-line, `created=NONE` (no DB/lock/out). |
| **L2** | MET | Knobs × action refuse with "harvest-mode flag" + knob + action (`test_harvest_knob_with_action_refuses`, 48 cases); explicit-default values still refuse via `_SuppliedFlagAction` presence tracking (module:10306-10320, wired at 12723/12735/12868); harvest keeps all knobs (`test_preserve_harvest_knobs_still_consumed`: manifest workers=3/llm_timeout=9.5). My probe: `--list-requests --workers 1` (= default) refuses. |
| **L3** | MET | Dead modifiers refuse for all 12 modifiers, both with an action (`test_dead_modifier_with_action_refuses`, 20 cases) and in harvest (`test_dead_modifier_in_harvest_refuses`, 11 cases); consumption map pinned verbatim (module:10263-10298 ↔ `test_modifier_consumption_map_pinned`). The two interpretive edges: list-deadletters advisory-ALLOW and decide-split-role category-REFUSE — both architect-adjudicated, both match the helper bodies. My probe confirms `--decide-split-role + --category` and `--list-requests + --category` refuse. |
| **L4** | MET | Preserve list green: 15-case unit `test_preserve_list_passes_the_guard` + 6 integration legs (`test_preserve_*`), incl. list-requests lock-free (`assert not .lock`) and defer+PATH as INPUT (`test_preserve_action_helpers_receive_their_inputs`). My own run of `--defer-source … --category caps --duplicate-report r.json` PASSED the guard and reached `_run_defer_source` ("cannot read r.json") — the PATH is an input, not a second action (L6). Existing refusals keep message+order (`test_*_guard_still_first`). |
| **L5** | MET | `tests/test_duplicate_report.py:548-560` now expects `pytest.raises(ValueError, match="one action lever")` and asserts neither `duplicate_report.json` nor `harvest_manifest.json` written, with a documented-deviation docstring (R-12 precedent, architect-adjudicated). It is the single changed prior behavioral expectation. |
| **L6** | MET | Bare=action / PATH=input pinned (`test_active_levers_bare_vs_path_shape`, `test_path_shape_is_not_two_actions`); defer+bare keeps the exact DEFER-UNVERIFIED-1 wording, now earlier (`test_defer_bare_duplicate_report_keeps_its_message`); PATH-without-defer guard unchanged and still first (`test_path_without_defer_guard_still_first`, my probe rows 3c/3d). |
| **L7** | MET | Six static ast sites, all locally suppressed (census §2.7; header claim module:939-941 TRUE). FLAG-1 `_io_exec_parse_pairs` wrap present (module:3540-3542) + two zero-leak tests; FLAG-3 comment precise (module:2955-2963). The iteration-2 wraps at `slice_python_functions` (2509-2511) and `_python_deprecation_reasons` (3088-3090) keep `except SyntaxError` arms byte-identical; the claim is pinned structurally (`test_every_static_ast_site_is_locally_suppressed`) and behaviorally (`test_all_six_static_sites_zero_total_leaks`); both former false sentences gone (grep §4.3). |
| **L8** | MET | README:109-126 one-action paragraph (only README change, +18); six lever helps + workers/timeout/threshold helps + run() docstring (module:12695-12711) state the enforcement truthfully — verified clause by clause (§4.4). |
| **L9** | MET | `HARVESTER_VERSION = "0.9.0-guard1"` (module:961) + bump comment; 16 forced pins (iter-1) unchanged; no new pins this iteration (version unchanged; the new test file carries no version token). |
| **L10** | MET | pytest 1239/1 exit 0; pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate); help exit 0; CR = 0; tree clean-shaped; no orphans. Falsification/mutation sensitivities independently reproduced (§4.2/§4.3). |

---

## 4. Firsthand checks

### 4.1 The guard closes the defect class — nothing executed

My own probe (`qa_qc/reports/lg1_audit_refusal_probe.py`, real CLI
subprocesses, crafted temp config) — **10/10 PASS**, each `rc=1`,
`created=NONE`, single-line bounded:

```
PASS TOMB find2 #1 open+defer       -> "one action lever per invocation: --open-request + --defer-source ..."
PASS TOMB find2 #2 open+clear       -> "one action lever per invocation: --open-request + --clear-request ..."
PASS TOMB find2 #3 list-requests+workers=1 -> "--workers is a harvest-mode flag; it cannot be combined with the action lever --list-requests (LEVER-GUARD-1)"
PASS 3-action recover+clear+deadletters -> "one action lever per invocation: --recover + --clear-schema-cache + --list-deadletters ..."
PASS decide-license+decide-split-role -> "one action lever per invocation: --decide-license + --decide-split-role ..."
PASS bare-dup+export-check          -> "one action lever per invocation: --export-check + --duplicate-report ..."
PASS revise+kaggle (subsumed)       -> "--kaggle-config is a harvest-mode flag ..."
PASS list-requests+category (dead)  -> "--category is not consumed by --list-requests ..."
PASS decide-split-role+category     -> "--category is not consumed by --decide-split-role ..."
PASS defer+threshold (dead)         -> "--duplicate-threshold is not consumed by --defer-source ..."
```

Additional ad-hoc LEGS (temp-dir, real CLI): `--revise --category caps
--defer-note n` refuses (dead modifier vs revise, rc 1, nothing created);
`--duplicate-report r.json` alone and `--revise --duplicate-report r.json`
both hit the PATH-without-defer guard FIRST (order preserved, nothing
created); `--defer-source org/x --defer-note n --deferred-by b --category caps
--duplicate-report r.json` PASSES the guard and reaches `_run_defer_source`
("cannot read r.json") — proving the preserve L6 shape is one action.
**No conflicting combination executed silently.** No guard bypass found.

### 4.2 The two interpretative edges (confirmed against the helper bodies)

- `--list-deadletters` + `--category` → **ALLOW** (module:13152 consults
  `args.category` for the recover-hint suffix). Architect-accepted; the map
  entry `--category` includes `--list-deadletters` (module:10273-10277).
- `--decide-split-role` + `--category` → **REFUSE** (its `target_cats` is
  never read in the body). Architect-accepted; the map excludes it from the
  `--category` set.

Both edges are architect adjudications on record; I do not re-litigate and
found no evidence contradicting them. My probe confirms both outcomes.

### 4.3 L7 fix + claim integrity (structural + behavioral, mutation-sensitive)

- **Census:** 6 sites / 6 filters / 6 enclosures (§2.7) — balanced. Both former
  false sentences are gone from `gemma_dataset_harvester.py` and `tests/*.py`
  (`every static site` / `EVERY static site` / `holds for every static` →
  zero hits; the only survivors are a true historical description at
  `tests/test_exec1b_io_exec.py:1157` and the accurate new test docstring).
- **Structural pin sensitivity** (`qa_qc/reports/lg1_audit_struct_pin_probe.py`
  + `lg1_audit_pin_mutations.py`): the delivered test's own assertions were
  run against mutated copies.
  - **N1** — a nested 7th site inside `slice_python_functions` (no own filter,
    count 1→2): `test_every_static_ast_site_is_locally_suppressed` **FAIL**
    (census equality catches it).
  - **D** — site 5 `with`-block kept, `simplefilter` removed: structural pin
    **PASS** but `test_iter2_slice_python_functions_zero_leak` + the six-site
    total **FAIL** (behavioral pins catch it) — the "TOTAL_WARNINGS=2" class.
  - **HONEST** — unmutated: all 4 PASS.
- **Behavior byte-identity:** the two wraps only add a `with … simplefilter`
  around the unchanged `ast.parse`; the `except SyntaxError` arms are context
  lines (unchanged). QAQC's 12/12 return-value equality probe plus my census
  authorize the "zero behavior change" reading. `SCHEMA_VERSION = 11`
  unchanged.
- The header claim module:939-941 and the reworded annotation (module:950-957)
  now read TRUE.

### 4.4 Docs / help truthfulness

- README:109-126 — "one action lever per invocation", "before any work (no
  config read, no lock, no DB file)", "harvest knobs refused with any action",
  "scoping/input modifiers the chosen action does not consume", "enforcement,
  not advice" — each clause matches observed behaviour (§4.1, §4.2).
- `run()` docstring (module:12695-12711) states the enforcement truthfully;
  `--help` exit 0.

### 4.5 Security / operational posture

- The guard is validation-only: composes messages from fixed flag names,
  touches no file, takes no lock, opens no DB. `created=NONE` on every refusal
  (§4.1) and its position before `_configure_console_logging` (13092), the
  config read (13094) and both locks.
- `--list-requests` stays lock-free (TOMB-1 T5; `test_preserve_list_requests_
  and_unlock` asserts `not .lock`).
- `_SuppliedFlagAction` does not break `--help` (exit 0) or manifest stamping
  (`test_preserve_harvest_knobs_still_consumed`, suite green).
- No new execution surface: the suppression is static-analysis noise control;
  the io_exec executor is unchanged (byte-identical `except` arms).

### 4.6 Coherence for the CA wrapper

The one-action rule is now ENFORCED — the help prose "combine with nothing
else" is backed by a pre-work guard, so the CA CLI-wrapper's one-lever-per-
invocation rail (TOMB-1 interim rail) has a firm harvester surface. The
trailing-newline lockstep and EXEC-1C inherit cleanly; this change adds no
id/newline coupling (the guard does not touch `_validate_request_id`).

---

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** 10 tracked modified = the declared set; the untracked files are
  task/QAQC artifacts + my 3 probe scripts + this report. **CLEAN** (no
  out-of-scope source/test touched).
- **Byte-identity:** the 8 test files other than `test_exec1b_io_exec.py` and
  README carry the iteration-1 (accepted) diff stats exactly; `test_exec1b` is
  +62 vs base = iter-1 +57 + comment reword +5. The iteration-2 module delta is
  the two wraps + annotation sentence. **CLEAN.**
- **EOL:** CR = 0 in all modified/untracked text files. **CLEAN.**
- **Coverage:** N/A (no configured gate).

---

## 6. Falsification results

- **F1 closure is real, not fixture-satisfaction:** the census-equality
  assertion catches a count-changing injected 7th site (N1); the behavioral
  pins catch a gutted suppression (D); the honest tree is green.
- **The guard refusal is genuine:** the three TOMB-1 finding-2 probes and seven
  more all refuse pre-work with nothing created (§4.1).
- **The L5 pin flipped correctly:** `DID NOT RAISE` at base (QAQC §6) vs
  `pytest.raises(ValueError, match="one action lever")` now.

---

## 7. Findings

**No material findings.** Non-blocking observations and my rulings on the four
QAQC observations:

1. **[observation]** `tests/test_static_ast_sites.py:199-216` (test) /
   module census — QAQC F-A: the structural span check is blind to a
   `catch_warnings` block that keeps its `with` but drops its
   `simplefilter("ignore", SyntaxWarning)` (mutation D leaves the span check
   PASS). **Ruled: acceptable defense-in-depth, not a gap.** The same test's
   census-equality assertion (`dict(census) == EXPECTED_SITES`,
   `test_static_ast_sites.py:208`) catches a count-changing added site (my N1
   FAIL), the behavioral six-site pin catches any existing site losing its
   filter (mutation D FAIL), and the only residual escape needs a *simultaneous*
   nested-unfiltered add + a same-function removal that keeps the census — a
   vanishingly narrow hand-crafted case far from any realistic regression.
   Tightening (also require the ignore filter inside the span) is optional
   (`test_static_ast_sites.py:210-216`); owner: next task on the file's next
   touch.
2. **[observation]** `tests/test_exec1b_io_exec.py:1082` — QAQC F-B: "the four
   local catch_warnings sites" sits next to six blocks in the module. True as
   scoped (it enumerates the four payload-analysis sites by name and scopes its
   byte-identity claim to "AT THOSE SITES"; architect-accepted). An optional
   one-word reword ("the four payload-analysis sites") would remove the
   counting ambiguity; owner: next task on that file.
3. **[observation]** `tests/test_exec1b_io_exec.py:1155` — QAQC F-C: the FLAG-1
   heading "the FOURTH static site" is true under the numbering in
   `tests/test_static_ast_sites.py`'s docstring (sites 1–4 = the payload
   sites) but reads as a total to a casual reader. Wording only; the heading's
   body already says "makes the header claim true for all SIX static sites."
   Owner: next task.
4. **[observation]** `gemma_dataset_harvester.py:957` — QAQC F-D: "No other
   behavior change" in the LEVER-GUARD-1 annotation. The two wraps do silence
   console SyntaxWarnings, but this is exactly what the annotation's own
   vocabulary names ("console noise only, zero verdict change"), and the
   behavior-equality probes prove every return value is identical. **Not a
   behavior change under the annotation's terms**; no action.
5. **[observation]** `gemma_dataset_harvester.py:956-961` — craft: the comment
   runs together "… The F2 / comment wording is precise. No other behavior
   change; schema stays 11. / Still / deliberately NOT a package version:…"
   with an awkward mid-sentence line break at "Still". Cosmetic only; owner: next
   task on the module header's next touch.

---

## 8. Open flags for the next role / architect

- The five observations above are non-blocking; none blocks DONE bookkeeping.
- The two handoff-issue commits (`e67d0f2`, `9f4f9c2`, `41af6fa`) touched only
  `handoffs/`; if a later re-gate is needed, the delivery is still an
  uncommitted dirty tree (QAQC F-F) — commit at bookkeeping if a stable
  baseline is wanted.
- Carried liabilities 2 (trailing-newline id asymmetry) and the EXEC-1C design
  remain queued independent of this task.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard + FLAG-1/2/3 micro-fixes
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: 95430cf
HEAD_AT_RETURN: 41af6fa
TREE_AT_RETURN: 10 modified, 15 untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter1_audit.md
BATTERY:
  pytest:           PASS 1239 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  L1  MET — action set = the 14 flags; _lever_guard at module:13080 before config read (13094)/locks (13132/13286); no pre-guard return; my 10-case probe all rc 1, single-line, created=NONE
  L2  MET — 6 knobs x actions refuse ("harvest-mode flag" + knob + action); explicit-default values refused via _SuppliedFlagAction presence tracking; harvest keeps knobs (manifest workers=3/llm_timeout=9.5)
  L3  MET — dead modifiers refuse for all 12 modifiers, with an action and in harvest; map pinned verbatim; the two edges (list-deadletters advisory ALLOW, decide-split-role REFUSE) match the helper bodies
  L4  MET — preserve list green (15 unit + 6 integration incl. list-requests lock-free); defer+PATH reaches the helper as ONE action (my run); existing refusals keep message+order
  L5  MET — test_duplicate_report.py:548-560 expects the refusal with both "not exists" assertions + documented-deviation docstring (only changed prior expectation)
  L6  MET — bare=action / PATH=input pinned; defer+bare keeps the exact DEFER-UNVERIFIED-1 wording (earlier); PATH-without-defer guard unchanged and first
  L7  MET — 6 static sites / 6 filters / 6 enclosures; header claim TRUE; both former false sentences gone; structural census-equality + behavioral total pins; per-site mutation sensitivity (N1 census FAIL, D behavioral FAIL, honest 4/4 PASS); except arms byte-identical; schema stays 11
  L8  MET — README:109-126 one-action note (only README change, +18) and run() docstring truthful (clause-by-clause vs observed); --help exit 0
  L9  MET — HARVESTER_VERSION "0.9.0-guard1" unchanged; 16 iter-1 pins unchanged; no new pins
  L10 MET — 1239/1 exit 0; pyflakes 0; sentinel 0/13 exit 0; help exit 0; CR=0; no orphans; falsification/mutations reproduced and caught
FINDINGS:
  1. [observation] tests/test_static_ast_sites.py:199-216 — QAQC F-A: structural span check blind to filter-removal; census-equality + behavioral pins make it acceptable defense-in-depth (my N1 census-FAIL, D behavioral-FAIL) — not a gap
  2. [observation] tests/test_exec1b_io_exec.py:1082 — "the four local catch_warnings sites" next to six blocks; true as scoped (architect-accepted); one-word reword optional
  3. [observation] tests/test_exec1b_io_exec.py:1155 — "the FOURTH static site" heading true under the test-file numbering, reads as a total; wording only
  4. [observation] gemma_dataset_harvester.py:957 — "No other behavior change" — wraps silence console warnings, inside the annotation's vocabulary ("console noise only, zero verdict change"); behavior-equality proves identical — not a behavior change
  5. [observation] gemma_dataset_harvester.py:956-961 — craft: awkward mid-sentence line break at "Still / deliberately NOT a package version"
SUGGESTIONS:
  - optional structural-pin tightening: also require the ignore filter inside the catch_warnings span — owner: next task (test_static_ast_sites.py's next touch)
  - optional FLAG-2 one-word reword "the four payload-analysis sites" — owner: next task (test_exec1b_io_exec.py's next touch)
  - optional reword the "FOURTH static site" heading to a site count — owner: next task
  - optional smooth the module:956-961 wrap — owner: next task
UNVERIFIED:
  - production-scale behaviour on a live corpus (no harvest against harvested_datasets/ — fenced) — ASSERTED (not executed)
  - the CA CLI-wrapper's own one-lever-per-invocation rail (outside this repo) — ASSERTED (not executed)
VERDICT: APPROVE
=== END RETURN ===
```
