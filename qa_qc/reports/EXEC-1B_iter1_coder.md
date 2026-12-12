# EXEC-1B iteration 1 — CODER report

## 1. Header

- **Task:** EXEC-1B — opt-in I/O-harness execution verifier (EXEC-1 stage B)
- **Role:** CODER · **Mode:** A (repo access)
- **Dispatch base:** `e920b9d` (handoff-issue commit; recorded handoff base `f2d697d`,
  diff between them = the handoff file itself — verified via `git log`)
- **HEAD at work start:** `e920b9d`, working tree clean, baseline 1042 passed / 1 skipped
- **Date:** 2026-12-12
- **Tree state at return:** 9 modified tracked files + 1 new test file + this report
  (intentionally dirty, NOT committed)

## 2. Commands run + trimmed output (verbatim key lines)

### 2.1 Full battery (final state, after the last edit)

```
> python -m pytest tests -q
FAILED tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface
1 failed, 1083 passed, 1 skipped in 131.85s (0:02:11)   [exit 1]

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(quiet)                                                   [exit 0]

> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0         [exit 0]

> python qa_qc/probe_findings.py
PROBES COMPLETE: 0/13 suspected defects confirmed.       [exit 1 — expected
                                                           post-remediation
                                                           state, NOT a gate]

> python gemma_dataset_harvester.py --help > $null
                                                          [exit 0]

> python qa_qc/tree_audit.py --expect "<9 declared modified>" \
      --allow-untracked "tests/test_exec1b_io_exec.py,qa_qc/reports/EXEC-1B_iter1_coder.md"
[1] SCOPE: tracked modified: 9 (expected 9) — PASS; untracked: 1 (all allowed) — PASS
[2] BYTE-IDENTITY: checked 808 tracked file(s); only changes are the 9 declared — PASS
[3] EOL: checked 10 text file(s), 0 binary skipped — PASS
TREE AUDIT: PASS                                          [exit 0]

> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_exec1a_payload_census.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_remediation_r7.py
 M tests/test_request_tombstone.py
?? tests/test_exec1b_io_exec.py
(+ this report at return; nothing else)

> git diff --stat f2d697d
 gemma_dataset_harvester.py          | 557 +++++++++++++++++++++-
 handoffs/EXEC-1B_coder_handoff.md   | 276 ++++++++++++   (pre-existing: e920b9d)
 tests/test_defer_source.py          |   2 +-
 tests/test_duplicate_report.py      |   2 +-
 tests/test_exclusion_durability.py  |   2 +-
 tests/test_exec1a_payload_census.py |   4 +-  (6 lines with the E7-prose line)
 tests/test_remediation_r16.py       |   2 +-
 tests/test_remediation_r6.py        |   2 +-
 tests/test_remediation_r7.py        |  10 +-
 tests/test_request_tombstone.py     |   6 +-

> CR byte scan (python, all modified/new files)
CR found in: NONE (CR=0 everywhere)
```

### 2.2 The single failing prior test — verbatim

```
> python -m pytest tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface -q
E  AssertionError: subprocess import at module line 289
E      assert not True
tests\test_exec1a_payload_census.py:346: AssertionError
```

Cause: B3 requires, verbatim, `subprocess.run` of `[sys.executable, "-I", "-B", script]`;
the fenced EXEC-1A file pins, module-wide, that `subprocess` is never imported. The §4
pre-approved carve-out enumerates ONLY: version literals + travelling prose, exact
verifier-name/help-surface pins, and the r9 manifest key-list (conditionally). A
zero-execution safety pin in a FENCED file is not in that enumeration, and §4's closing
rule governs: *"If a pin's exactness is NOT forced, flag it instead of touching it."*
I flagged it. **Verdict: NEEDS-DECISION** (see §7/§8).

## 3. Per-criterion table (B1–B12)

| # | Verdict | Evidence (observed) |
|---|---------|---------------------|
| B1 | **MET** (in-suite + out-of-process proof) | `VERIFIER_STRATEGIES:3623 "python_io_exec": "io_exec"`; registry `:3582 "io_exec": _freshness_io_exec`; `FRESHNESS_STRATEGIES` defaults unchanged (`test_freshness_strategy_defaults_unchanged` passes at base AND head); `validate_config` accepts via map (`test_validate_config_accepts_the_new_spelling`, module:9125-style check is `value not in VERIFIER_STRATEGIES`); **unconfigured byte-identity:** base-worktree harness (§4.1) → `BYTE-IDENTICAL snapshots (unconfigured): True`; new keys absent both trees (`stats_key_in_any_payload: False`, `stats_key_in_any_manifest_entry: False`); in-suite key-list pin `test_key_absent_when_strategy_off_or_nothing_attempted` (13-key entry unchanged, no `executed_test_stats`) |
| B2 | **MET** | `_freshness_io_exec:3525` returns `(True, [])` when `classify_test_payload != "io_pairs"`; `test_non_io_payloads_pass_through_without_execution` parametrizes all four classes (absent/spec/executable_code/other, classifier-verified non-vacuity) + subprocess spy `calls == []` |
| B3 | **MET** | `EXEC1B_RECORD_BUDGET_SECONDS=10.0` / `EXEC1B_PAIR_TIMEOUT_SECONDS=2.0` (module:3155+; `test_b3_constants_are_pinned` incl. allowlist/forbidden-set literals); harness `_io_exec_run_record:3407`: literal_eval re-parse, `tempfile.mkdtemp` per record, script write, `[sys.executable, "-I", "-B", script]` via `subprocess.run`, `input=…+\n`, `capture_output=True`, `cwd=work_dir`, `env=_io_exec_child_env()` (Windows SYSTEMROOT-only/else empty, documented module:3290-ish block), per-pair `timeout=min(2.0, remaining)`, budget exhaustion → `(False, [reason naming completed/total])` (`test_budget_exhaustion…` — `"0/3"` asserted, zero spawns), `shutil.rmtree` in `finally` (`test_temp_dirs_are_removed_after_records`: 1 dir created, 0 exist after) |
| B4 | **MET** | `_io_exec_gate_reason:3317` runs BEFORE `mkdtemp`/execution: allowlist roots, forbidden direct calls (12 names), dunder attributes, forbidden module Names (12), relative imports, unparseable; every reason `"pre-gate: …"`; `test_gate_rejects_with_zero_execution` 10 fixtures × spy zero calls; would-write leaves no file (`test_gate_rejection_leaves_no_file_and_no_stats_pairs`: `not victim.exists()`); docstring + EXEC-1B block state HEURISTIC-not-boundary + owner date 2026-12-12 + pilot-first rail verbatim |
| B5 | **MET** | all-match → `(True, [])` (`test_happy_path…`, `test_multi_line_input…`); mismatch/crash/exit/timeout → `(False, [bounded])` naming pair index + truncated expected/got (`test_mismatch…`, `test_long_pair_text_truncated…` — `"...[truncated]"` in reason, `len < 300`; `test_crash_nonzero_exit_fails`; `test_timeout_with_tiny_budget_fails`); verbatim normalization `"\n".join(line.rstrip() …)` on BOTH sides (`_io_exec_normalize_output`, `test_normalization_applies_to_both_sides`, noisy blank-line pair fails legitimately — `test_noisy_blank_line_pair_fails_legitimately`, no special-casing) |
| B6 | **MET** | sparse key only when strategy io_exec AND `records_attempted>0` (module:9279 pop+write; `test_stats_recorded_end_to_end_with_quarantine_routing`: exact 7-key dict `attempted 2/passed 1/failed 1/pairs_total 2/matched 1/gate 0/timeouts 0`, spec record uncounted); all keys with explicit zeros; rewritten each scan (`test_manifest_end_position_and_rewritten_each_scan`: run2 `records_attempted==1`, not accumulated); manifest fixed end position (`list(entry)[-2:] == ["test_payload_census","executed_test_stats"]`, module:9858 census precedent); INFORMATIONAL ONLY: no 12th status / no re-eligibility change (`test_stats_never_route_anything`, statuses = existing `HARVESTED`/`HARVESTED_EMPTY`, unchanged R-5 matrix); `SCHEMA_VERSION == 11` pinned; only routing = strategy verdict through existing seam (quarantine `audit_failures` contains `io-exec: pair 0 …`, row loop untouched except the sink scope) |
| B7 | **MET** | `test_no_new_record_fields_and_surface_invariance`: staged field set exactly the 7 legacy fields, staging bytes contain no `executed_test_stats`, `_record_surface_sha` equal, dedup key target-only, `_KNOWN_STATUS_CODES` len 11, `SCHEMA_VERSION` 11; byte-identity harness §4.1 proves staging/DB/manifest invariant when unopted |
| B8 | **MET** | module:938 `HARVESTER_VERSION = "0.9.0-exec1b"` + EXEC-1B history entry (module:924, TOMB/EXEC-1A entry style); every forced pin enumerated in FORCED_PINS; `git grep "0.9.0-exec1a"` leaves only module:916 (EXEC-1A **history** prose — kept per §3); r9 manifest key-list pin **verified NOT forced** (stats key never surfaces in r9's non-opt-in scenario → file untouched, per the §4 IF clause); help surface: argparse `description=` names no verifier spellings → no help pin forced |
| B9 | **MET** | `tests/test_exec1b_io_exec.py`, 42 tests (29 functions), crafted fixtures ONLY, zero corpus code executed; groups: registration/config/defaults, non-io passthrough (spy), happy/mismatch/crash/timeout(+orphan census)/budget/gate(+would-write)/env+flags(-I -B observed by real child, `test_real_child_observes_isolated_interpreter_flags` expects `"1 1 1 1"`)/cwd+env spy (`test_subprocess_call_shape_env_and_cwd`)/temp cleanup/stats sparse+zeros+position+rewrite/surface sha/taxonomy/version/falsification (§6) |
| B10 | **UNMET (1 collision, flagged not touched)** | Observed: `1 failed, 1083 passed, 1 skipped` (1042 prior + 42 new − 1). All prior tests unweakened; the single failure is the fenced `test_module_has_no_execution_surface` subprocess-import ban vs B3's verbatim `subprocess.run` requirement — outside §4's enumerated carve-outs → flag (handoff's own rule), verdict NEEDS-DECISION. pyflakes exit 0; sentinel exit 0; default probes 0/13 exit 1 (not a gate); `--help` exit 0; tree_audit PASS; CR=0 |
| B11 | **MET** | BUDGET/PERFORMANCE HONESTY block (module, EXEC-1B header ~:3094): coordinator-thread blocking (opt-in only), worst case `371 records × 10 s ≈ 62 min` ceiling vs typical milliseconds, `--revise` executes through the same seam (module:5064-site `check_freshness(candidate, category)` — untouched), no parallelization (R-14 contract cited: workers never touch the seam) |
| B12 | **MET** | SECURITY POSTURE block at the strategy (module:3094+): "BLAST-RADIUS LIMITATION, NOT A SECURITY BOUNDARY", gate named HEURISTIC, evasive-code residual risk stated plainly (child acts as the process user), owner acceptance 2026-12-12, pilot-first rail (scratch output/state DB before production opt-in; pilot = post-commit operator step, not coder scope), stage C queued successor — mirrored in `_io_exec_gate_reason` and `_freshness_io_exec` docstrings |

## 4. Firsthand checks

### 4.1 B1 byte-identity proof (HANDOFF-1 E3 pattern)

Base worktree `git worktree add …\exec1b-base f2d697d` (removed after — `git worktree list`
no longer contains it; the other listed worktrees are pre-existing from earlier cycles).
Harness: temp `exec1b_e3_probe.py` (identical file, both trees) driving `gh.run()` with a
**verifier-less** config over 4 crafted datasets (io-pass, io-mismatch, gate-hostile,
deprecated-symbol) — candidate ids/order, discovery call sequence, category summary, state
rows + schema payloads, staging content hashes (volatile stamps stripped), manifest.
Normalization: timestamps; `harvester_version` → `<BUMPED>` (the ONLY intended observable
difference, B8); config path → `<PATH>`.

Observed: `BYTE-IDENTICAL snapshots (unconfigured): True`; the new tree's snapshot carries
`stats_key_in_any_payload: False`, `stats_key_in_any_manifest_entry: False`. The base tree
never spawns (no executor exists); the new tree never spawns (strategy not wired) — both
stage the mismatching/gate-hostile io records as FRESH under the default `python_ast`
strategy, identically (no behavior change when unopted, exactly as B1 requires).

### 4.2 Falsification at f2d697d (§6 below)

### 4.3 Smoke run of the harness (pre-suite)

Real interpreter, observed: happy `(True, [])`; mismatch `['io-exec: pair 0 output mismatch
(expected: ABC | got: abc)']`; `import os` → `['pre-gate: import of os is outside the
allowlist']`; non-io `(True, [])`; crash reason carries bounded stderr (`...[truncated]`);
sink `{'records_attempted': 3, 'records_passed': 1, 'records_failed': 2, 'pairs_total': 3,
'pairs_matched': 2, 'gate_rejections': 1, 'timeouts': 0}`; post-run temp dirs: 0.

### 4.4 Orphan / temp-dir check after the FULL suite

```
orphan procs with candidate.py cmdline: 0
gemma-exec1b-* temp dirs left: 0
cwd leaked harness files: 0
```

(PowerShell CIM census + TEMP/repo glob; re-run after the final `pytest tests -q`.)

### 4.5 Stats-sink leak guard

`_io_exec_stats_end()` uninstalls; a direct `_freshness_io_exec` call after the scan never
revives it (`test_sink_lifecycle_and_explicit_keys`: post-`end()` call → next `end()` is
`None`; `test_stats_recorded_end_to_end_with_quarantine_routing`: recorded
`records_attempted` stays 2 after a direct call). The documented orphan-exception caveat
(aborted scan) is in the module comment: no reader ever revisits the stale dict.

## 5. Scope / byte-identity / EOL / coverage

- tree_audit PASS (§2.1): scope = 9 declared modified + new test + report; 808 tracked
  files byte-identical vs HEAD outside the declared set (fences: categories.yaml,
  configs/, README.md, probe_findings.py, cycle log, .github/, pyproject, requirements,
  conftest — `git diff f2d697d --stat` on them: empty).
- CR=0 everywhere; no `print()` added to library code (R-16 guard test passes); no new
  dependencies (`subprocess`, `time` — both stdlib; see DEVIATIONS for `time`).
- Coverage: B1–B12 mapped in §3; 42 new tests, all green against the working tree.

## 6. Falsification results

`tests/test_exec1b_io_exec.py` copied into the base worktree (f2d697d), run there:

```
41 failed, 1 passed in 3.39s        [exit 1]
E  KeyError: 'python_io_exec'                                  (registration absent)
E  AttributeError: module 'gemma_dataset_harvester' has no attribute
   'EXEC1B_RECORD_BUDGET_SECONDS'                              (constants absent)
```

Right-reason failures across registration, harness, stats, manifest, and version pins.
The single base-PASS is `test_freshness_strategy_defaults_unchanged` — a deliberate
non-vacuous invariant guard (B1: defaults must equal the base table), the same shape as
EXEC-1A's 3 base-passing guards. The copy was deleted and the worktree removed afterwards.

## 7. Failures

One, in a fenced file, expected and isolated:

- `tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface` —
  `subprocess import at module line 289`. The scan's OTHER two assertions (no
  exec/eval/compile builtins calls anywhere; only `re.compile` attr-calls) still PASS
  against the EXEC-1B module: the harness executes via `subprocess.run` only, and the
  pre-gate itself FORBIDS those builtins in harvested code. The failure is the
  whole-module `subprocess`-import ban meeting B3's verbatim
  `[sys.executable, "-I", "-B", <script>] via subprocess.run` — the zero-execution fence
  of stage D meeting the sanctioned executor of stage B, inside a file whose only
  pre-approved exception category is version pins.

### Prepared adjudication (apply ONLY with architect/auditor sign-off)

Minimal substitution inside the fenced test, preserving its full discriminating power
over everything except the one sanctioned site: keep assertions (a) no exec/eval/compile
Name-calls and (b) only-re.compile attr-calls EXACTLY as-is; replace the module-wide
subprocess-import ban with: `import subprocess` allowed exactly once, at module top
level, while `subprocess.run` call sites remain pinned to exactly one, inside
`_io_exec_run_record` (walk: every `Attribute`-call named `.run` on `Name("subprocess")`
must have its enclosing function == `_io_exec_run_record`), docstring line updated to
name the EXEC-1B sanctioned surface. I did NOT apply this — it is outside §4's
enumeration.

## 8. Open flags for the next role (QAQC / auditor)

1. **§7 decision**: approve the prepared adjudication (or alternative) for the one
   fenced-file collision; everything else is green and untouched.
2. **Gate evasion classes to attack during QAQC**: attribute-form code creation not
   covered by the Name-call rule (`obj.eval` where obj is user data — dunder/module rules
   shrink but don't eliminate), object-graph walks without literal dunders, runtime
   string assembly, hostile data smuggled via pair stdin (the gate reviews source, not
   the pairs), and the allowlist itself (`random.seed` determinism, `sys` reachability —
   `sys.argv` observed; note `sys.modules[...]` subscript lookups are NOT Name-references
   to forbidden ids and would pass the gate: the v1 residual risk, stage C's target).
3. **Budget edges**: timeout kill+reap is `subprocess.run`'s own semantics (pinned by
   `test_timeout_leaves_no_orphan_child` via a live process census); a grandchild spawn
   through an evasive path would NOT be reaped by that mechanism (residual risk, stated).
4. **Opt-in performance**: worst-case ~62 min coordinator-thread blocking on the python
   category; pilot-first rail is the operator gate, not a code gate.
5. **Exec1a version-pin edits**: applied inside a file the §4 fence lists byte-identical,
   under the same §4's general carve-out "any test pinning HARVESTER_VERSION == 0.9.0-exec1a";
   diff = 3 lines (2 literals + 1 travelling docstring word), zero assertion changes.
   Adjudicate the fence-sentence tension (dispatch prompt lists exec1a as flat-FENCED;
   §4 sentence 2 is unconditional).

=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (stage B)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: f2d697d
HEAD_AT_RETURN: e920b9d
TREE_AT_RETURN: 9 modified, 2 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter1_coder.md
BATTERY:
  pytest:           FAIL 1 failed (tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface — flagged fenced-pin collision, see report §7/§8.1), 1083 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1 (not a gate)
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  B1  MET — base-worktree unconfigured snapshot BYTE-IDENTICAL: True; keys absent; defaults pin passes at base+head
  B2  MET — 4-class passthrough, spy calls==[] (test_non_io_payloads_pass_through_without_execution)
  B3  MET — constants pinned; call-shape spy [sys.executable,-I,-B,candidate.py], env SYSTEMROOT-only, cwd=tmp, timeout=min(2,remaining); rmtree finally, 0 dirs left
  B4  MET — 10 gate fixtures → "pre-gate: …" + zero spawns; would-write leaves no file; heuristic/date/rail in docstrings
  B5  MET — match/mismatch/crash/timeout/budget verdicts; verbatim normalization both sides; bounded truncated reasons
  B6  MET — 7-key explicit zeros, sparse opt-in gate, end position, rewritten each scan, informational-only pins
  B7  MET — field set/staging bytes/surface sha invariant; taxonomy 11; SCHEMA_VERSION 11
  B8  MET — 0.9.0-exec1b; all forced pins listed; r9 pin verified NOT forced (untouched); no help pin existed
  B9  MET — 42 crafted-fixture tests; falsification 41 failed/1 invariant-guard pass at base
  B10 UNMET — 1 red: fenced exec1a subprocess-import pin vs B3's mandated subprocess.run; §4 says flag-not-touch; all other 1083 green unweakened
  B11 MET — budget-honesty block (coordinator-only, 371×10s≈62min ceiling, --revise same seam, no parallelization)
  B12 MET — security block at the strategy: not-a-boundary, owner 2026-12-12, pilot-first rail, stage C queued
FILES_CHANGED:
  - gemma_dataset_harvester.py — io_exec strategy (gate+bounded harness), seam wiring, stats sink/row-loop scope, manifest surfacing, version bump, docs
  - tests/test_remediation_r7.py — forced registry exact-set pin += io_exec
  - tests/test_defer_source.py — forced version literal
  - tests/test_duplicate_report.py — forced version literal
  - tests/test_exclusion_durability.py — forced version literal
  - tests/test_exec1a_payload_census.py — forced version literal + travelling prose (fence tension flagged, §8.5)
  - tests/test_remediation_r16.py — forced version literal
  - tests/test_remediation_r6.py — forced version literal
  - tests/test_request_tombstone.py — forced version literals + travelling prose
  - tests/test_exec1b_io_exec.py — NEW, 42 tests
FORCED_PINS:
  - gemma_dataset_harvester.py:938 — "0.9.0-exec1a" -> "0.9.0-exec1b" (the bump itself)
  - tests/test_defer_source.py:320 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_duplicate_report.py:185 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_exclusion_durability.py:567 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_remediation_r6.py:434 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_remediation_r16.py:1087 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_request_tombstone.py:31 — T7 prose "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_request_tombstone.py:176 — "EXEC-1A build" -> "EXEC-1B build" (travelling)
  - tests/test_request_tombstone.py:178 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_exec1a_payload_census.py:30 — "(0.9.0-exec1a)" -> "(0.9.0-exec1b)" (travelling)
  - tests/test_exec1a_payload_census.py:657 — "EXEC-1A build" -> "EXEC-1B build" (travelling)
  - tests/test_exec1a_payload_census.py:660 — "0.9.0-exec1a" -> "0.9.0-exec1b"
  - tests/test_remediation_r7.py:252-257 — registry set pin += "io_exec" (forced by the new spelling)
  - NOT TOUCHED (flagged): tests/test_exec1a_payload_census.py:346 — subprocess-import ban; adjudication needed (§7 prepared diff)
  - NOT FORCED (verified untouched): tests/test_remediation_r9.py:512 manifest key-list (stats key never surfaces in its scenario)
TESTS_ADDED: 42  # tests/test_exec1b_io_exec.py: test_spelling_maps_through_the_seam, test_freshness_strategy_defaults_unchanged, test_verifier_less_run_restores_defaults, test_validate_config_accepts_the_new_spelling, test_unknown_verifier_error_names_the_new_spelling, test_b3_constants_are_pinned, test_non_io_payloads_pass_through_without_execution (x4), test_happy_path_all_pairs_match, test_multi_line_input_and_missing_trailing_newline, test_mismatch_fails_with_bounded_reason, test_long_pair_text_truncated_in_reason, test_normalization_applies_to_both_sides, test_noisy_blank_line_pair_fails_legitimately, test_crash_nonzero_exit_fails, test_timeout_with_tiny_budget_fails, test_timeout_leaves_no_orphan_child, test_budget_exhaustion_names_pairs_completed_and_never_spawns, test_gate_rejects_with_zero_execution (x10), test_gate_rejection_leaves_no_file_and_no_stats_pairs, test_allowed_imports_pass_the_gate, test_subprocess_call_shape_env_and_cwd, test_real_child_observes_isolated_interpreter_flags, test_temp_dirs_are_removed_after_records, test_sink_lifecycle_and_explicit_keys, test_stats_recorded_end_to_end_with_quarantine_routing, test_key_absent_when_strategy_off_or_nothing_attempted, test_manifest_end_position_and_rewritten_each_scan, test_no_new_record_fields_and_surface_invariance, test_version_constants_follow_the_bump, test_stats_never_route_anything
APPROACH:
  The executor plugs in through the untouched R-7/R-11 seam: config spelling
  python_io_exec -> registry key io_exec -> _freshness_io_exec, which delegates the
  payload-class routing to the EXEC-1A classifier (non-io passthrough, zero spawn) and
  runs io_pairs through _io_exec_run_record: static AST pre-gate -> literal re-parse ->
  fresh mkdtemp -> script write -> per-pair subprocess.run([sys.executable,-I,-B],
  SYSTEMROOT-only/empty env, cwd=dir, timeout=min(2.0, remaining)) under a 10 s record
  budget -> verbatim-both-sides normalization -> bounded reasons. Per-dataset stats ride a
  coordinator-only sink installed by the row loop exactly when the resolved strategy is
  io_exec, recorded as the sparse executed_test_stats schema_json key and surfaced on the
  manifest at the census's end-position precedent; the only behavioral routing remains the
  strategy's (bool, reasons) verdict through the existing quarantine seam. Unconfigured
  runs are byte-identical to base (worktree-proven); defaults, taxonomy, schema version,
  and record surfaces are untouched.
DEVIATIONS:
  - import time added (module:292) — B3's per-pair timeout=min(2.0, REMAINING BUDGET)
    requires a monotonic clock; stdlib, not an exec surface (execution itself is exactly
    the fenced subprocess+tempfile pair). Blast radius: one import line.
  - tests/test_exec1a_payload_census.py version pins applied despite the flat FENCED
    listing (§4 carve-out sentence "any test pinning HARVESTER_VERSION" is unconditional;
    3-line literal/prose diff, zero assertion changes) — blast radius: 3 lines; auditor
    may direct a revert + adjudicated re-apply.
RISKS_FOR_AUDITOR:
  - tests/test_exec1a_payload_census.py:346 subprocess-import ban vs B3 subprocess.run —
    the one NEEDS-DECISION collision; prepared minimal adjudication in report §7 (keep the
    exec/eval/compile and re.compile arms verbatim; scope the subprocess arm to one call
    site inside _io_exec_run_record). NOT applied — fenced file, outside §4 enumeration.
  - Gate evasion classes: sys.modules[...] subscript reaches forbidden modules WITHOUT a
    Name-reference or dunder (passes the gate; the child could then, e.g., use loaded
    modules); obj.eval-style attribute calls on user data; runtime string assembly;
    hostile pair stdin data; the allowlist's own power (sys). Stage C target list.
  - Budget edges: timeout kill+reap inherited from subprocess.run (in-suite orphan census
    green); grandchildren of an evasive child are NOT reaped (residual, documented);
    worst-case 371x10s~62min coordinator blocking under opt-in; --revise pays the same
    bound per re-audited candidate.
  - Stats sink leak window: exception inside the row loop can orphan the sink dict; next
    install replaces it, no reader revisits (module comment); suite + battery observed 0
    leaked temp dirs / 0 orphan processes.
UNVERIFIED:
  - Real-corpus opt-in pilot behavior (371 io_pairs records against the actual corpus) — ASSERTED (not executed): coder runs crafted fixtures only; the pilot is the post-commit operator step.
  - Grandchild-process survival after a timeout kill under an evasive payload — ASSERTED (not executed; stage C scope).
VERDICT: NEEDS-DECISION
DECISION REQUIRED: adjudicate report §7 — approve the prepared minimal amendment to tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface (fenced file, not in §4's carve-out enumeration), or an alternative the architect directs; every other criterion is met and the rest of the battery is green. Iteration 2 can apply the adjudicated diff in minutes; no implementation rework is needed.
=== END RETURN ===
