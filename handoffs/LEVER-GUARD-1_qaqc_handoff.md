# QAQC Handoff — `LEVER-GUARD-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `e26dcf4`
> **Working tree at issue:** DIRTY — expected change set: 10 modified (module,
> README, 8 test files) + 2 new (`tests/test_lever_guard.py`, coder report)

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash), the first QAQC
pass for LEVER-GUARD-1. Verify the WHOLE task: the one-action guard (L1–L6,
L8–L10) + the FLAG-1/2/3 micro-fixes (L7) + the one adjudicated behavioral
update (L5). Skepticism, not repair.

Write only under `qa_qc/reports/`; no commits; never modify task files; never
WRITE to the checkout's `harvested_datasets/` or `harvester_state.db`; crafted
fixtures only; no orphans/temp dirs; CA repo read-only.

---

## 2. Binding inputs

- `handoffs/LEVER-GUARD-1_coder_handoff.md` (L1–L10 verbatim, the preserve
  list, the consumption-map requirement, the L5 adjudication).
- Coder report: `qa_qc/reports/LEVER-GUARD-1_iter1_coder.md` (verbatim §3;
  includes the CONSUMPTION_MAP and the three flagged decisions).
- TOMB-1 auditor finding 2 (the carried liability): cycle log TOMB-1 entry.

**Architect adjudications (apply; flag with evidence if you disagree):**
- The three flagged decisions are ACCEPTED: (1) `--duplicate-threshold`
  presence-tracked refusal outside the bare audit (inside L3's general rule,
  no preserve-list conflict, `_SuppliedFlagAction` catches explicit-default
  values); (2) `--list-deadletters + --category` ALLOWED (advisory consumption
  — the recover-hint suffix at module ~13152 appends `--category {cat}` only
  when `args.category is None`) vs `--decide-split-role + --category` REFUSED
  (`target_cats` never read); (3) the subsumed post-config revise+kaggle/
  discovery raises DELETED as dead code (the two tests
  `test_kaggle_source_reads.py` / `test_discovery_filter.py` are UNTOUCHED —
  zero diff — and green; the guard preserves the "harvest-mode flag" message
  substring).
- L5 is the ONE adjudicated behavioral update (the pinned silent-drop is the
  defect class); not a weakening.

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/LEVER-GUARD-1_iter1_coder.md`:

# LEVER-GUARD-1 iteration 1 — CODER report

## 1. Header

- **Task:** LEVER-GUARD-1 — one-action lever guard (Part A) + FLAG-1/2/3
  micro-fixes (Part B), criteria L1–L10.
- **Role:** CODER · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Handoff:** `handoffs/LEVER-GUARD-1_coder_handoff.md` (binding, read in
  full before editing).
- **Recorded base:** `95430cf` · **Dispatch base / HEAD at return:** `e26dcf4`
  (the handoff-issue commit; the handoff file is its only content — tree
  identical to 95430cf for all task-relevant files).
- **Tree at start:** CLEAN (verified `git status --porcelain` empty) ·
  **Baseline:** 1111 passed / 1 skipped.
- **Fences honored:** no write to `harvester_state.db` (LastWriteTime
  12/2/2026 11:37 AM, untouched), `harvested_datasets/` untouched (all
  entries dated 12/2–12/7), probes/categories.yaml/configs/cycle log/
  .github/pyproject/requirements byte-identical (tree_audit §5.1), no
  commits, crafted fixtures only.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (final tree state)

```
1235 passed, 1 skipped in 142.72s (0:02:22)
FINAL_PYTEST_EXIT=0
```

Count reconciliation: 1111 prior + 122 new (`tests/test_lever_guard.py`)
+ 2 new (`tests/test_exec1b_io_exec.py` FLAG-1) = 1235; skipped stays 1
(the pre-existing environment orphan-pin skip). No prior test removed or
weakened: `git diff HEAD -- tests` is +73/−24 across the 8 files, of which
the deletions are exactly the L5 adjudicated rewrite (6 lines), the
16 forced-pin lines (literal/prose, one each), and the old 4-line R2
comment replaced by the FLAG-2-scoped version.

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

### 2.4 `python qa_qc/probe_findings.py` (default — per-line judgement only)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
DEFAULT_EXIT=1
```

All 13 lines INFO (no defect reproduces); the non-zero default exit is the
inverted pre-remediation assertion and is not a gate (handoff §5).

### 2.5 `python gemma_dataset_harvester.py --help`

```
HELP_EXIT=0
```

The new help text renders (`--workers WORKERS ... Harvest mode only: the
pre-work lever guard refuses it with any action lever.`; all six levers
carry `combine with nothing else (the pre-work lever guard enforces this:
conflicting flags refuse loudly before any work)`).

### 2.6 `git status --porcelain` (final)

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
?? tests/test_lever_guard.py
```

### 2.7 `git diff --stat 95430cf` (working tree vs recorded base)

```
 README.md                               |  18 ++
 gemma_dataset_harvester.py              | 324 ++++++++++++++++++++-----
 handoffs/LEVER-GUARD-1_coder_handoff.md | 262 +++++++++++++++++++
 tests/test_defer_source.py              |   4 +-
 tests/test_duplicate_report.py          |  16 +-
 tests/test_exclusion_durability.py      |   4 +-
 tests/test_exec1a_payload_census.py     |   6 +-
 tests/test_exec1b_io_exec.py            |  57 ++++++-
 tests/test_remediation_r16.py           |   2 +-
 tests/test_remediation_r6.py            |   2 +-
 tests/test_request_tombstone.py         |   6 +-
 11 files changed, 642 insertions(+), 59 deletions(-)
```

(the `handoffs/...` hunk is the dispatch-base commit `e26dcf4` itself — the
issue of this handoff — not a task edit; `git diff --stat HEAD` shows the
ten task files + the new test file only.)

### 2.8 CR byte-scan — all modified/untracked files

```
CR README.md: 0 · CR gemma_dataset_harvester.py: 0 · CR tests/test_defer_source.py: 0
CR tests/test_duplicate_report.py: 0 · CR tests/test_exclusion_durability.py: 0
CR tests/test_exec1a_payload_census.py: 0 · CR tests/test_exec1b_io_exec.py: 0
CR tests/test_remediation_r16.py: 0 · CR tests/test_remediation_r6.py: 0
CR tests/test_request_tombstone.py: 0 · CR tests/test_lever_guard.py: 0   TOTAL_CR 0
```

### 2.9 Orphan / temp check

`dir $env:TEMP\gemma-exec1b*` → 0 directories after the suites; the three
falsification/one-off scripts live in the approved temp dir (outside the
repo); the falsification worktree was removed (§6). No background process
left beyond this session's shell.

## 3. Per-criterion table

| # | verdict | evidence |
|---|---|---|
| L1 | MET | `_ACTION_LEVERS` (module:10233) = exactly the 14 flags; `_lever_guard` (module:10327) called at module:13061 inside the pre-work window (after the R-14 scalar + request-id guards, before the config read at module:~13078 `Path(args.config).read_text`); 2+ actions → bounded single-line ValueError naming every conflicting flag (§4.1 quoted refusals). Pinned: `test_action_set_pinned`, `test_multi_action_refuses_pre_work_nothing_executed` (9 combos incl. both auditor probes and a 3-action case; each asserts the config path does NOT exist — the guard fires before any read — and no DB file, no `.lock`, no output tree), §4.1 CLI runs exit 1 with `FILES after: NONE`. |
| L2 | MET | The five harvest knobs with ANY action → `"<knob> is a harvest-mode flag; it cannot be combined with the action lever <action> (LEVER-GUARD-1)"` — "harvest-mode flag" substring preserved (the two existing tests `test_discovery_filter.py:813`, `test_kaggle_source_reads.py:458` match it and are untouched/green). 48-case matrix `test_harvest_knob_with_action_refuses` (6 knob forms × 8 actions) + presence-tracking pins: `--workers 1` == `DEFAULT_HARVEST_WORKERS`, `--timeout 60` == default, `--duplicate-threshold 0.9` == default still refuse (`_SuppliedFlagAction`, module:10287; wired at module:12704/12716/12849). Harvest keeps all knobs: `test_preserve_harvest_knobs_still_consumed` (RUN_PARALLEL_SETTINGS workers=3/llm_timeout=9.5 + manifest stamping). |
| L3 | MET | Dead modifiers refuse (module:10327 block 3 + `_LEVER_MODIFIER_CONSUMERS` at module:10244): dataset without clear-schema-cache (`test_dead_modifier_with_action_refuses` + `test_dead_modifier_in_harvest_refuses`), retire-note/retired-by without retire-source, defer-note/deferred-by without defer-source, decision/decision-sha/decision-note/decided-by without the decide levers, decision-split without decide-split-role, --category ONLY with the nine consuming actions (`test_active_levers_*`, refusal matrix covers category vs open-request/clear-request/list-requests/unlock/decide-split-role), --duplicate-threshold bare-audit-only. Consumption map enumerated from the helper bodies in §4.2 with file:line sites; pinned verbatim by `test_modifier_consumption_map_pinned`. |
| L4 | MET | Preserve list: unit pass-through `test_preserve_list_passes_the_guard` (15 combos) + integration `test_preserve_recover_and_clear_schema_cache_and_deadletters` (rc 0 each, real tmp state DB), `test_preserve_list_requests_and_unlock` (rc 0; list-requests still lock-free — no `.lock` created), `test_preserve_revise_with_category` (rc 0, manifest written), `test_preserve_action_helpers_receive_their_inputs` (all six helpers get their legal modifier combos incl. defer+PATH as INPUT, sentinels in dispatch order), harvest knobs+category. Existing loud refusals all keep their messages and firing order: `test_workers_range_guard_still_first`, `test_timeout_range_guard_still_first`, `test_threshold_range_guard_still_first`, `test_path_without_defer_guard_still_first`, `test_malformed_request_id_guard_still_first`; plus the whole 1111-test prior suite green. |
| L5 | MET | `tests/test_duplicate_report.py:548-560` updated to the refusal with a DOCUMENTED-DEVIATION docstring (R-12 precedent, architect-adjudicated per handoff §2 L5): `pytest.raises(ValueError, match="one action lever")` + neither `duplicate_report.json` nor `harvest_manifest.json` written. It is the ONLY prior behavioral expectation changed; falsified at base: at 95430cf the copied test fails with `DID NOT RAISE` (§6). |
| L6 | MET | Bare/PATH dual shape: `test_active_levers_bare_vs_path_shape` (True = action, str = not), `test_path_shape_is_not_two_actions` (PATH+defer runs as ONE action), `test_defer_bare_duplicate_report_keeps_its_message` (exact DEFER-UNVERIFIED-1 wording, moved EARLIER — guard module:10338-10347; the in-helper check at module:11653-11658 stays for direct callers), PATH-without-defer guard untouched (module:13017-13022, `test_path_without_defer_guard_still_first`). Existing defer/dup suites green unmodified. |
| L7 | MET | FLAG-1: `_io_exec_parse_pairs` literal_eval wrapped in the same local `catch_warnings()+simplefilter("ignore", SyntaxWarning)` idiom (module:3513-3523, "F2 site 4"), matching sites module:2949-2951/2968-2970/3429-3431; header claim (module:936-941) now true for every static site. Zero-leak extension: `tests/test_exec1b_io_exec.py:1163` (direct `_io_exec_parse_pairs`, pairs value unchanged `== [("a\\*", "b\\s")]`) and `:1176` (full `_freshness_io_exec`→`_io_exec_run_record` path, verdict unchanged, zero SyntaxWarnings), each with the non-vacuity probe. FLAG-2: comment rewritten at `tests/test_exec1b_io_exec.py:1082-1092` — names the four suppression sites and scopes the byte-identity claim to the suppression, stating R1's allowlist change alters 4 gate reasons (3 roots + the compound bad-escape-import-time case, per iter-1 QAQC §8 FLAG-2). FLAG-3: module:2943-2951 comment now says ast.parse builds the tree (CPython 3.14 warns while folding the constant) and literal_eval compiles in eval mode. |
| L8 | MET | README.md:109-126 run-notes "One action lever per invocation (LEVER-GUARD-1)" paragraph (the only README change, +18 lines); six lever help texts + `--workers`/`--timeout`/`--duplicate-threshold` now state the enforcement truthfully; run() docstring gained the LEVER-GUARD-1 paragraph (module:12676-12693) replacing prose-only claims; KAGGLE-2/HANDOFF-1 branch comments updated to reference the subsuming pre-work guard. |
| L9 | MET | `HARVESTER_VERSION = "0.9.0-guard1"` (module:957) + bump comment (module:942-956). `git grep exec1b1` after the sweep: exactly ONE hit — module:936, the historical EXEC-1B-REFINE annotation (history prose stays). All 16 travelling pins (8 literals + 8 prose incl. the marker|build|pins-here sweep) listed in the return block. |
| L10 | MET | Full battery green: 1235 passed / 1 skipped exit 0 (§2.1); pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate); help exit 0; tree_audit PASS×3 (§5); CR = 0; falsification at 95430cf in a worktree (never stash), removed after (§6). |

## 4. Firsthand checks

### 4.1 The TOMB-1 auditor's three probe combinations (real CLI subprocesses, crafted tmp config)

Driver: temp-dir one-off (outside the repo) invoking
`python gemma_dataset_harvester.py --config <tmp>/cfg.yaml <combo>`; the tmp
dir contained ONLY cfg.yaml before and `FILES after: NONE` (no state.db, no
state.db.lock, no out/) after each refusal:

```
ARGV: --open-request REQ-2026-12-12-001 --defer-source org/x --defer-note n --deferred-by b
EXIT: 1
TAIL: ValueError: one action lever per invocation: --open-request + --defer-source are mutually exclusive actions — run() would silently drop or silently co-fire them (LEVER-GUARD-1); drop all but one

ARGV: --open-request REQ-2026-12-12-001 --clear-request REQ-2026-12-12-002
EXIT: 1
TAIL: ValueError: one action lever per invocation: --open-request + --clear-request are mutually exclusive actions — run() would silently drop or silently co-fire them (LEVER-GUARD-1); drop all but one

ARGV: --list-requests --workers 1
EXIT: 1
TAIL: ValueError: --workers is a harvest-mode flag; it cannot be combined with the action lever --list-requests (LEVER-GUARD-1)
```

L3 refusals quoted (in-process, missing --config to prove pre-work ordering):

```
--category is not consumed by --unlock (it belongs to --clear-schema-cache + --decide-license + --defer-source + --duplicate-report + --export-check + --list-deadletters + --recover + --retire-source + --revise) — LEVER-GUARD-1 refuses dead modifiers instead of silently dropping them
--dataset is consumed only by the action lever(s) --clear-schema-cache; with harvest mode it is silently ignored (LEVER-GUARD-1 refuses dead modifiers)
--decision-split is not consumed by --decide-license (it belongs to --decide-split-role) — LEVER-GUARD-1 refuses dead modifiers instead of silently dropping them
```

### 4.2 Consumption map — how it was READ off the helpers (post-edit line numbers)

- recovery block (module:13084-13191): list-deadletters query is UNscoped
  but consults `args.category` for the recover-hint suffix (module:13152) —
  counted as consumed (documented judgement: advisory-only use);
  recover → `_recovery_delete_dataset_rows(state_db, args.recover,
  target_cats)` (module:13155); clear-schema-cache →
  `_recovery_clear_schema_cache(state_db, target_cats, args.dataset)`
  (module:13168); open/clear-request → ids only (module:13184-13187).
- `--revise` (module:13302): loops `target_cats` — category consumed.
- `_run_decide_license` (module:10968): decision 10973, decision_sha
  10981/10999, decided_by/decision_note 11005-11006, target_cats loops
  10984-11017 — category/decision/sha/note/by consumed.
- `_run_decide_split_role` (module:11026): decision 11037, decision_split
  11039, decided_by/decision_note 11059-11060; **`target_cats` never read**
  (signature line 11027 is its only occurrence) → `--category` refuses;
  `--decision-sha` also refuses (read only by decide-license).
- `_run_retire_source` (module:11255): retire_source 11265, retire_note
  11266, retired_by 11267, `for cat in target_cats` 11280.
- `_run_defer_source` (module:11630): defer-note 11642, deferred-by 11643,
  duplicate-report PATH 11650-11660 (input), target_cats 11669; threshold
  NOT read.
- `_run_export_check` (module:11882): target_cats → build_export_gate_report
  (module:11898); no other args.
- `_run_duplicate_report` (module:12567): `args.duplicate_threshold` and
  `requested_category=args.category` + target_cats (module:12587-12588).
- unlock (module:13090) / list-requests (module:13115): read no scoping
  modifier at all.
- harvest mode: consumes --category (target_cats → the loops) and all five
  knobs; every other modifier is dead (module:13296-13297 are the only
  workers/timeout consumers).

### 4.3 Presence tracking (the `--workers 1` detail)

`DEFAULT_HARVEST_WORKERS == 1` (module:1037), `GEMMA_TIMEOUT_SECONDS ==
60.0`, `DUP_THRESHOLD_DEFAULT == 0.9` — value-comparison against defaults
would MISS an explicitly-passed default value (exactly the auditor's probe
`--list-requests --workers 1`). `_SuppliedFlagAction` (module:10287) records
the dest on the parse namespace only when the flag is explicitly given; the
namespace is fresh per `parse_args` call so repeated in-process `run()`
calls never accumulate (per-parse `if supplied is None` creation, no
shared mutable default). Pinned by
`test_explicit_default_valued_flags_still_refuse` (all three flags,
value == default).

### 4.4 Recovery block untouched / guard is validation-only

`git diff HEAD -- gemma_dataset_harvester.py` hunk list (§5.2) shows NO
hunk inside the recovery block (13084-13191) — the co-firing branches stay
byte-identical, they simply stop being reachable for multi-action input.
The guard raises ValueError before `_configure_console_logging`? No — after
it? No: the guard call sits at module:13061, BEFORE the PyYAML guard
(module:13069) and `_configure_console_logging` (module:13077), i.e. before
the config read; it acquires no lock, opens no DB, writes no file (proven
by the missing-config refusals leaving zero files, §4.1).

### 4.5 FLAG-1 site idiom

Module diff @-3498: the wrap mirrors module:2949-2951 exactly
(`with warnings.catch_warnings(): warnings.simplefilter("ignore",
SyntaxWarning)` INSIDE the existing `try` so `_PAYLOAD_PARSE_ERRORS`
handling is byte-identical). The zero-leak tests are non-vacuous by the
same `_raw_ast_emits_syntax_warning` probe the REFINE tests use; at the
base tree the tests FAIL with `[<class 'SyntaxWarning'>] == []` (§6).

### 4.6 Prose sweep classification (standing rule: travelling prose moves, history stays)

- Moved (present-tense pins, 8): defer_source:30/320, duplicate_report:185,
  exclusion_durability:563/567, exec1a:30/703/706, exec1b:36/837/840,
  r16:1087, r6:434, tombstone:31/176/178.
- Kept: module:936-941 (the EXEC-1B-REFINE release annotation — history;
  its claim is now TRUE for every static site post-FLAG-1, which the new
  LEVER-GUARD-1 annotation restates), module:925/917 EXEC-1B/EXEC-1A
  annotations, test_remediation_r16.py:1073-1086 (generic sentence +
  past-tense LIVE map), all qa_qc/handoff history artifacts.
- Re-sweep `git grep exec1b1` → module:936 only. `git grep 0.9.0` in
  README/configs/pyproject/requirements → no pins.

## 5. Scope / byte-identity / EOL / coverage

### 5.1 `python qa_qc/tree_audit.py --expect "<10 declared files>" --allow-untracked "tests/test_lever_guard.py,qa_qc/reports/LEVER-GUARD-1_iter1_coder.md"`

```
[1] SCOPE: tracked modified: 10 (expected 10) PASS · untracked: 2 (all allowed) PASS
[2] BYTE-IDENTITY: checked 881 tracked file(s); the only changes are the 10 declared file(s) PASS
[3] EOL: checked 12 text file(s), 0 binary skipped PASS
TREE AUDIT: PASS  (exit 0)
```

(Run twice: once before the report landed — then "untracked: 1",
"checked 11 text file(s)" — and once after, quoted above. Both PASS; the
report file's own CR count is 0 by independent byte scan.)

### 5.2 Module hunk map (16 hunks, all in the declared scope)

Version block @939 · FLAG-3 comment @2928 · FLAG-1 site @3498 · guard
section @10187 (+204 lines) · run() docstring @12452 · --workers/--timeout
@12464 · six lever helps @12489/12534/12547/12589/12598/12674/12717 ·
guard call @12797 · kaggle/discovery subsumption @12994/@13011. No other
region touched; `--config`/`--category` argument defs unchanged.

## 6. Falsification (base `95430cf`, worktree — never stash)

```
git worktree add %TEMP%\opencode\lg-base 95430cf
copied tests/test_lever_guard.py + the two modified test files into it
python -m pytest tests/test_lever_guard.py
    tests/test_duplicate_report.py::test_composes_with_nothing_else
    tests/test_exec1b_io_exec.py::test_guard_flag1_{parse_pairs,run_record}_...
→ 114 failed, 11 passed (exit 1)
```

Right-reason spot checks (observed tracebacks at the base):

- `test_multi_action_refuses_pre_work_nothing_executed[...]` →
  `FileNotFoundError: ... no_such_config.yaml` — the base has NO pre-work
  refusal: it reads the config (and on a real config silently
  drops/composes the levers).
- `test_preserve_list_passes_the_guard[ns*]` / map pins →
  `AttributeError: module 'gemma_dataset_harvester' has no attribute
  '_lever_guard'` — the guard simply does not exist at base.
- `test_composes_with_nothing_else` → `Failed: DID NOT RAISE` — at base
  the audit silently runs alone (the pinned defect).
- FLAG-1 tests → `AssertionError: assert [<class 'SyntaxWarning'>] == []`
  — the unwrapped `_io_exec_parse_pairs` leaks the warning at base.
- The 11 base-passes are exactly the absence-proof / no-regression cases
  (pass-through FileNotFoundError probes, existing-guard ordering, harvest
  and action preserves) — they pin behavior that must NOT change, so
  passing at both trees is correct.

Worktree removed: `git worktree remove --force ...lg-base` exit 0,
`git worktree list` no longer shows it, directory gone. (Pre-existing
worktrees from earlier tasks were left untouched — out of scope.)

## 7. Failures

None. No red after implementation; no prior test skipped/xfailed/weakened
(only the L5 adjudicated update + 16 forced pins + the FLAG-2 comment
reword differ from the baseline files).

## 8. Open flags for the next role / architect

1. **`--duplicate-threshold` enforcement is stricter than L3's minimum
   list** (it is refused anywhere outside the bare audit, via presence
   tracking). Chosen per L3's general rule; no existing test uses it
   outside bare-dup (verified: only `test_duplicate_report.py` combos,
   all bare). If the architect prefers "minimum list only", this is a
   one-line dict change.
2. **list-deadletters + --category is ALLOWED** — the query is unscoped,
   `args.category` only suppresses the `--category` hint suffix
   (module:13152). Judged "consumed (advisory)". A stricter reading would
   refuse it; no test exercises the combo either way (grep-verified).
3. **decide-split-role + --category is REFUSED** — its `target_cats`
   parameter is never read (module:11026-11070). Same for
   `--decision-sha` with decide-split-role. These go beyond L3's minimum
   list per the general rule; the L4 preserve list does not include them.
4. **Removed (subsumed) post-config refusals:** the two
   `args.revise and args.kaggle/discovery_config` raises are gone — the
   pre-work guard fires earlier with the "harvest-mode flag" substring;
   the two existing tests are untouched and green.
5. The in-helper PATH-without-defer/bare-with-defer guards inside
   `_run_defer_source` (module:11653) stay as defense-in-depth for direct
   callers; they are unreachable from `run()` (the guard refuses first).
6. `args._supplied_flags` is a new private parse-namespace attribute; any
   code that copies `vars(args)` will carry the set (harmless, underscored).

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard + FLAG-1/2/3 micro-fixes
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 95430cf
HEAD_AT_RETURN: e26dcf4
TREE_AT_RETURN: 10 modified, 2 untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter1_coder.md
BATTERY:
  pytest:           PASS 1235 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1 (not a gate)
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  L1  MET — _ACTION_LEVERS module:10233; _lever_guard module:10327 called module:13061 (pre-config); 9 multi-action combos refuse single-line, nothing written (test_multi_action_refuses_pre_work_nothing_executed; CLI probes §4.1 exit 1, FILES after: NONE)
  L2  MET — 6 knobs x 8 actions matrix refuses with "harvest-mode flag" + knob + action names; explicit-default values still refused (_SuppliedFlagAction module:10287; test_explicit_default_valued_flags_still_refuse)
  L3  MET — dead modifiers refuse for all 12 modifiers incl. category vs non-consuming levers; map pinned (test_modifier_consumption_map_pinned) and sites enumerated §4.2
  L4  MET — preserve list green: unit 15 combos + integration rc 0/sentinel legs (recover/clear-cache/deadletters/list-requests-lockfree/unlock/revise/6 helpers/harvest knobs); existing guards keep message+order (5 ordering tests); full prior suite unmodified-green
  L5  MET — tests/test_duplicate_report.py:548-560 now expects the refusal, documented-deviation docstring; base fails DID NOT RAISE (§6); sole behavioral change
  L6  MET — bare=action/PATH=input pinned (test_active_levers_bare_vs_path_shape, test_path_shape_is_not_two_actions); defer+bare keeps its exact message, PATH-without-defer guard byte-identical and still first
  L7  MET — FLAG-1 wrap module:3513-3523 (idiom-identical to module:2949/2968/3429); zero-leak tests at test_exec1b:1163/1176 (non-vacuity probe, verdict+pairs unchanged); FLAG-2 scope comment test_exec1b:1082-1092; FLAG-3 reword module:2943-2951
  L8  MET — README:109-126 one-action note (only README change); six lever helps + workers/timeout/threshold helps + run() docstring state the enforcement truthfully
  L9  MET — HARVESTER_VERSION module:957 == "0.9.0-guard1"; 16 pins moved (8 literal + 8 prose); re-sweep leaves module:936 history only
  L10 MET — 1235/1 exit 0 = 1111 + 122 + 2; pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1; help 0; tree_audit PASS; CR=0; falsification proven; worktree removed; no orphans/temp dirs
FILES_CHANGED:
  - gemma_dataset_harvester.py — lever guard section (action set, consumption map, _SuppliedFlagAction, _active_action_levers, _lever_guard) + pre-work call site + 3 presence-tracked args; FLAG-1 suppression site; FLAG-3 comment; version bump+comment; run() docstring + 9 help strings truthful; kaggle/discovery revise refusals subsumed
  - README.md — one-action-rule run-notes paragraph (L8, only change)
  - tests/test_duplicate_report.py — L5 adjudicated update + version pin
  - tests/test_exec1b_io_exec.py — FLAG-1 zero-leak extension (2 tests), FLAG-2 comment scope, 3 version pins
  - tests/test_lever_guard.py — NEW: 122 tests (refusal matrix, presence pins, preserve list, nothing-executed proofs, consumption-map pins, guard-ordering pins)
  - tests/test_defer_source.py / test_exclusion_durability.py / test_exec1a_payload_census.py / test_remediation_r16.py / test_remediation_r6.py / test_request_tombstone.py — forced version pins only (literals + travelling prose)
  - qa_qc/reports/LEVER-GUARD-1_iter1_coder.md — this evidence file
FORCED_PINS:
  - gemma_dataset_harvester.py:957 — HARVESTER_VERSION "0.9.0-exec1b1" -> "0.9.0-guard1" (the bump itself)
  - tests/test_defer_source.py:30 — prose "HARVESTER_VERSION exec1b1 pins here" -> "guard1 pins here"
  - tests/test_defer_source.py:320 — literal "0.9.0-exec1b1" -> "0.9.0-guard1"
  - tests/test_duplicate_report.py:185 — literal -> "0.9.0-guard1"
  - tests/test_exclusion_durability.py:563 — prose "is the exec1b1 marker" -> "is the guard1 marker"
  - tests/test_exclusion_durability.py:567 — literal -> "0.9.0-guard1"
  - tests/test_exec1a_payload_census.py:30 — prose "bump (0.9.0-exec1b1)" -> "(0.9.0-guard1)"
  - tests/test_exec1a_payload_census.py:703 — prose "the exec1b1 build" -> "the guard1 build"
  - tests/test_exec1a_payload_census.py:706 — literal -> "0.9.0-guard1"
  - tests/test_exec1b_io_exec.py:36 — prose B8 line -> "0.9.0-guard1"
  - tests/test_exec1b_io_exec.py:837 — prose "the exec1b1 build" -> "the guard1 build"
  - tests/test_exec1b_io_exec.py:840 — literal -> "0.9.0-guard1"
  - tests/test_remediation_r16.py:1087 — literal -> "0.9.0-guard1"
  - tests/test_remediation_r6.py:434 — literal -> "0.9.0-guard1"
  - tests/test_request_tombstone.py:31 — prose T7 line -> "0.9.0-guard1"
  - tests/test_request_tombstone.py:176 — prose "the exec1b1 build" -> "the guard1 build"
  - tests/test_request_tombstone.py:178 — literal -> "0.9.0-guard1"
  - prose sweep: git grep "exec1b1" -> only gemma_dataset_harvester.py:936 (historical EXEC-1B-REFINE annotation, stays per the standing rule); marker|build|pins-here re-sweep clean; README/configs/pyproject/requirements carry no version token
CONSUMPTION_MAP:
  - harvest (no action) — consumes: --category, --workers, --timeout, --no-schema-cache, --kaggle-config, --discovery-config; refuses: --dataset, --retire-note/--retired-by, --defer-note/--deferred-by, --decision*, --decided-by, --decision-split, --duplicate-threshold (explicit)
  - --revise — consumes: --category; refuses: every other modifier and all harvest knobs
  - --recover — consumes: --category; refuses: --dataset, --duplicate-threshold, notes, decision*, knobs
  - --clear-schema-cache — consumes: --category, --dataset; refuses: all other modifiers, knobs
  - --list-deadletters — consumes: --category (advisory hint suffix only, module:13152); refuses: --dataset, notes, decision*, threshold, knobs
  - --open-request — consumes: (none; id validated pre-guard); refuses: --category, all modifiers, knobs
  - --clear-request — consumes: (none); refuses: --category, all modifiers, knobs
  - --list-requests — consumes: (none; stays lock-free); refuses: --category, all modifiers, knobs
  - --unlock — consumes: (none); refuses: --category, all modifiers, knobs
  - --export-check — consumes: --category; refuses: --dataset, notes, decision*, threshold, knobs
  - --decide-license — consumes: --category, --decision, --decision-sha, --decision-note, --decided-by; refuses: --decision-split, --dataset, retire/defer notes, threshold, knobs
  - --decide-split-role — consumes: --decision, --decision-split, --decision-note, --decided-by; refuses: --category (target_cats unread), --decision-sha, --dataset, notes, threshold, knobs
  - --retire-source — consumes: --category, --retire-note, --retired-by; refuses: --dataset, defer notes, decision*, threshold, knobs
  - --defer-source — consumes: --category, --defer-note, --deferred-by, --duplicate-report PATH (input shape); refuses: --dataset, retire notes, decision*, threshold, knobs
  - --duplicate-report (bare) — consumes: --category, --duplicate-threshold; refuses: --dataset, notes, decision*, knobs
TESTS_ADDED: 124 cases (122 tests/test_lever_guard.py + 2 FLAG-1 zero-leak in tests/test_exec1b_io_exec.py); 1 test updated per L5 adjudication
APPROACH:
  The guard is one new module section (_ACTION_LEVERS, _LEVER_MODIFIER_CONSUMERS, _SuppliedFlagAction, _active_action_levers, _lever_guard) called at the END of run()'s existing pre-work ValueError window — after the R-14 scalar and TOMB-1 request-id guards (their messages and order preserved) and before the PyYAML/config/lock/DB line — so every refusal provably does nothing. Presence of default-valued knobs is tracked with a custom argparse action instead of value-comparison (DEFAULT_HARVEST_WORKERS==1 is exactly the auditor's probe). The consumption map was read off the helper bodies line by line (§4.2); the defer+bare pair keeps its exact existing message as an L1 carve-out, and the former post-config revise+kaggle/discovery raises were deleted as subsumed (message substring preserved). Part B copies the REFINE suppression idiom verbatim to the fourth static site and tightens the two flagged comments; no test was weakened — the single behavioral flip is the adjudicated L5 pin.
DEVIATIONS:
  - L5 update: tests/test_duplicate_report.py::test_composes_with_nothing_else expectation changed (architect-adjudicated, documented in the test docstring) — mandated by the handoff, listed as the ONE behavioral change.
  - Stricter-than-minimum refusals (all inside L3's general rule, none in L4's preserve list, no existing test uses them): --decision-sha/--category with --decide-split-role; --duplicate-threshold outside the bare audit; --dataset in harvest; dead modifiers in harvest generally. See §8 flags 1-3.
RISKS_FOR_AUDITOR:
  - The list-deadletters+category ALLOW judgement (advisory consumption, §8.2) and the decide-split-role category REFUSE (§8.3) are the two interpretive edges of the consumption map — both are pinned by tests and the map constant.
  - --no-schema-cache/--workers/--timeout/--kaggle-config/--discovery-config with --revise previously ran silently (except kaggle/discovery); verify no preserve-list leg needs them (§4 preserve list re-read).
  - _SuppliedFlagAction changes those three args' argparse action classes — spot-check --help rendering and the manifest workers/llm_timeout stamping (both pinned, §2.5/§4.3).
  - The subsumed revise+kaggle/discovery raises: confirm the architect accepts deletion over keeping dead code (§8.4).
UNVERIFIED:
  - None — every claim above is a command output, a file:line, or a test id observed in this session.
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
git status --porcelain
git diff --stat 95430cf
```

Expected: **1235 passed, 1 skipped** (1111 prior + 122 guard + 2 FLAG-1; the
L5 update flips one expectation); pyflakes 0; sentinel 0/13 exit 0; default
0/13 exit 1; help exit 0; scope = the declared set (handoff diff = issue
commit); tree_audit PASS; CR = 0; no orphans/temp dirs.

**Architect-observed at dispatch (compare, do not trust):** 1235/1 (145.2 s);
pyflakes 0; sentinel 0/13 exit 0; scope 10 modified + 2 new; the three TOMB-1
auditor probe combinations ALL refuse rc 1 with bounded messages and NO
DB/lock/out-dir created (`--open-request X --defer-source org/x`,
`--open-request X --clear-request Y`, `--list-requests --workers 1`); the
consumption map read in full (module 10244-10284) with the list-deadletters
advisory edge verified at ~13152; the two subsumed-raise tests have ZERO diff.

---

## 5. Firsthand requirements

1. **L1 multi-action refusal:** your OWN matrix of ≥2-action combinations
   (incl. the three auditor probes) — each rc 1, bounded single-line message
   naming the conflict, NOTHING executed (no DB/lock file created — check the
   tmp dir). The guard fires in the PRE-WORK window (before config/lock/DB).
2. **L2 harvest-knob refusal:** workers/timeout/no-schema-cache/kaggle-config/
   discovery-config × action matrix refuses; EXPLICIT-DEFAULT values still
   refuse (`--workers 1` where DEFAULT==1 — the `_SuppliedFlagAction`
   presence-tracking, not value comparison); harvest mode keeps all knobs.
3. **L3 dead modifiers + consumption map:** verify the map against the helper
   bodies YOURSELF (read `_run_export_check`, `_run_list_deadletters`,
   `_run_decide_split_role`, the recovery block, defer/retire/dup helpers) —
   especially the two interpretive edges (list-deadletters advisory ALLOW,
   decide-split-role category REFUSE). Dead modifiers refuse; the map constant
   matches the code.
4. **L4 PRESERVE list:** every tested combination still works (run the
   preserve-list legs: recover+category, clear-cache+dataset, defer+notes+dup
   PATH, defer sweep, retire+notes, dup bare+category+threshold,
   revise+category, harvest knobs, decide-license/split-role+inputs, the
   existing loud refusals with message+order preserved). The full prior suite
   green except L5 + forced pins.
5. **L5 the adjudicated update:** `test_duplicate_report.py` now expects the
   refusal for revise+duplicate-report; the base fails DID-NOT-RAISE; the
   docstring documents the deviation; NO other behavioral expectation changed.
6. **L6 dual shape:** bare=action / PATH=input pinned; defer+bare keeps its
   exact message; PATH-without-defer guard byte-identical and still first.
7. **L7 FLAG-1/2/3:** the fourth suppression site (~3513) idiom-identical to
   the three REFINE sites; the zero-leak tests reach `_io_exec_parse_pairs`
   AND `_freshness_io_exec`/run_record with an invalid-escape io_pairs element
   (zero warnings, verdict+pairs unchanged, non-vacuity A/B); FLAG-2 comment
   scope; FLAG-3 precise wording; the module header claim (~939) now true for
   EVERY static site (grep all literal_eval/parse sites).
8. **L8 docs:** README one-action note truthful; the lever help strings +
   run() docstring state the enforcement; `_SuppliedFlagAction` does not break
   --help rendering or the manifest workers/llm_timeout stamping (spot-check).
9. **L9 forced pins:** all 16 minimal literal/prose; the PROSE sweep clean
   (only module:936 history remains); version grep clean.
10. **Falsification + mutations:** worktree at `95430cf` (never stash) — the
    new tests fail right-reason; ≥2 mutation proofs on COPIES (e.g. remove the
    multi-action check → a refusal test fails; remove the FLAG-1 wrap → the
    io_pairs zero-leak test fails); honest tree green; worktree/copies removed.
11. **Battery + hygiene + truthfulness:** full suite, pyflakes, sentinel, help,
    tree_audit, CR, orphan/temp census; read the ENTIRE module diff — every
    comment/help/docstring sentence true, no print(), no swallowed exceptions,
    no probe special-casing, the guard takes no lock and creates no file.

---

## 6. Verdict rules

FAIL if any L criterion unmet, any preserve-list leg broken, any existing test
weakened beyond L5 + forced pins, scope drift, a false doc sentence, the guard
executing anything on refusal, EOL broken, orphans, or overclaim. PASS only
when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/LEVER-GUARD-1_iter1_qa.md` (skeleton: `handoffs/README.md`
§7.6); end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard + FLAG-1/2/3 micro-fixes
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 95430cf
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  L1 .. L10         MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..11>    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - the three flagged decisions   ACCEPT | REQUIRE-CHANGE — <ruling>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES with evidence and an
acceptance-testable required change.
