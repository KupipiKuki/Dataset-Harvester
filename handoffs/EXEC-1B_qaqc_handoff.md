# QAQC Handoff — `EXEC-1B` (iteration 2 — first QAQC pass, full task)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `163841d`
> **Working tree at issue:** DIRTY — expected change set: 9 modified (module +
> 8 forced-pin/amended test files) + 3 new (`tests/test_exec1b_io_exec.py`,
> both coder reports)
> **Security-sensitive task.** Owner accepted the v1 residual-risk posture
> 2026-12-12 (cycle log): blast-radius limitation, NOT a boundary; pilot-first
> rail; stage C queued.

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash), the FIRST QAQC
pass for EXEC-1B: iteration 1 returned NEEDS-DECISION on a fenced-file
collision (architect adjudicated RC1–RC4); iteration 2 applied the adjudicated
changes. Verify the WHOLE task: B1–B12 (iteration-1 contract) AND RC1–RC4
(iteration-2 adjudications). Skepticism, not repair — and for this task,
ADVERSARIAL security probing within the owner-accepted residual scope.

Write only under `qa_qc/reports/`; no commits; never modify task files; never
WRITE to the checkout's `harvested_datasets/` or `harvester_state.db`; tests
and probes use CRAFTED payloads only (never execute real corpus code); no
orphan processes/temp dirs left behind; CA repo read-only.

---

## 2. Binding inputs

- `handoffs/EXEC-1B_coder_handoff.md` (B1–B12 verbatim) and
  `handoffs/EXEC-1B_coder_handoff_iter2.md` (RC1–RC4 verbatim).
- Coder reports: `qa_qc/reports/EXEC-1B_iter1_coder.md` (NEEDS-DECISION, §7
  prepared amendment, §8 evasion/budget flags) and
  `qa_qc/reports/EXEC-1B_iter2_coder.md` (DONE) — both reproduced verbatim in
  §3 below.

**Architect adjudications (apply):** RC1 amendment APPROVED (issuer fence
defect recorded — the iter-1 fence list named the exec1a pin file
byte-identical while B3 mandates subprocess.run; standing drafting rule
recorded); RC2 exec1a version pins ACCEPTED (unconditional carve-out
governs); RC3 import time ACCEPTED; RC4 hardening REQUIRED and delivered.

---

## 3. Coder reports (verbatim)

### Iteration 1 (NEEDS-DECISION → adjudicated):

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


### Iteration 2 (DONE):

# EXEC-1B iteration 2 — CODER report

## 1. Header

- **Task:** EXEC-1B — opt-in I/O-harness execution verifier (EXEC-1 stage B),
  iteration 2: apply adjudications RC1–RC4 only
- **Role:** CODER · **Mode:** A (repo access)
- **Dispatch base:** `163841d` (iter2 handoff-issue commit; `git rev-parse --short
  HEAD` = 163841d at work start AND at return — no commits made)
- **Recorded handoff base:** `e920b9d` (returned as BASE_COMMIT per handoff §5)
- **Working tree at start:** DIRTY with the iteration-1 delivery (9 modified,
  2 untracked) — verified via `git status --porcelain`, identical listing to
  the iter-1 report §2.1
- **Date:** 2026-12-12
- **No implementation rework:** per handoff §1, B1–B12 were met at iter 1 except
  the adjudicated collision; only the three adjudicated edits were made
  (module gate + docstring, census pin amendment, RC4 tests).

## 2. Commands run + trimmed output (verbatim key lines)

### 2.1 Full battery (after all edits; before report write — report is prose-only)

```
> python -m pytest tests -q
1087 passed, 1 skipped in 126.67s (0:02:06)                [exit 0]
```

Arithmetic vs the handoff §4 formula: 1083 iter-1 passes + 1 (the formerly
FAILING pin, now amended green) + 3 (new RC4 tests) = 1087 observed. The single
skip is the pre-existing environmental one (unchanged from iter 1).

```
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(quiet)                                                     [exit 0]

> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0           [exit 0]

> python gemma_dataset_harvester.py --help > $null
                                                            [exit 0]

> python -m pytest tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface tests/test_exec1b_io_exec.py -q
46 passed in 4.74s                                          [exit 0]  # honest tree re-check AFTER both mutation proofs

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
?? qa_qc/reports/EXEC-1B_iter1_coder.md
?? qa_qc/reports/EXEC-1B_iter2_coder.md
?? tests/test_exec1b_io_exec.py
```

The 7 non-exec1a modified files are the iter-1 forced pins AS THEY STAND (RC2:
untouched this iteration); the only tracked files edited in iteration 2 are
`gemma_dataset_harvester.py` and `tests/test_exec1a_payload_census.py`
(`tests/test_exec1b_io_exec.py` is untracked/new).

```
> CR byte scan (python, all files touched/created this iteration)
gemma_dataset_harvester.py CR= 0
tests/test_exec1a_payload_census.py CR= 0
tests/test_exec1b_io_exec.py CR= 0
qa_qc/reports/EXEC-1B_iter1_coder.md CR= 0
(+ EXEC-1B_iter2_coder.md: CR= 0, §5; mutation copies CR= 0 before removal, §6)
```

```
> orphan / temp-dir check (after the FULL suite AND after the mutation proofs)
orphan candidate.py procs: 0
leftover gemma-exec1b temp dirs: 0
repo leaked dirs: 0
repo candidate.py files: 0
```

### 2.2 Diff shape vs HEAD (cumulative iter1+iter2; informational)

```
> git diff --stat HEAD -- gemma_dataset_harvester.py tests/test_exec1a_payload_census.py
 gemma_dataset_harvester.py          | 582 +++++++++++++++++++++++++++++++++++-
 tests/test_exec1a_payload_census.py |  60 +++-
```

## 3. Per-criterion table (RC1–RC4 + fences)

| # | Verdict | Evidence (observed) |
|---|---------|---------------------|
| RC1 | **MET — amendment applied exactly as prepared/approved** | `tests/test_exec1a_payload_census.py:324-394`. Arms (a) and (b) kept VERBATIM (:355-363: no exec/eval/compile Name-calls; only `re.compile` attr-calls — character-identical to the iter-1 text except the enclosing loop gained the two collectors). Subprocess ban replaced: imports collected and pinned to exactly one (:377), must be `ast.Import` at module top level (:382); `subprocess.run` Attribute-call sites pinned to exactly one (:386) with enclosing function `_io_exec_run_record` via parent-chain walk `_enclosing_function` (:342-348, :391). Docstring names the EXEC-1B sanctioned surface (:324-333). Green on the honest tree (§2.1: 46 passed) — the single sanctioned site is module:3491, the single top-level import module:289. M-pin proof §6. |
| RC2 | **MET — accepted edits left untouched** | Version/prose pins in the exec1a file stand as iter 1 shipped: lines 30, 703, 706 (grep `0.9.0-exec1b`/`EXEC-1B build`); zero new changes to any other pin file (§2.1 git status: same 9 modified as iter-1 return). |
| RC3 | **MET — accepted, untouched** | `gemma_dataset_harvester.py:292` `import time` (module:289 `import subprocess` likewise stands) — not modified this iteration. |
| RC4 | **MET — gate hardened + documented + tested** | (a) `gemma_dataset_harvester.py:3385-3388`: any `ast.Attribute` with `node.attr == "modules"` → `pre-gate: attribute access '.modules' is forbidden (module registry reach)` (conservative: any receiver). (b) `:3378-3381`: Attribute-form Call whose `func.attr` in `_IO_EXEC_FORBIDDEN_CALLS` → `pre-gate: attribute-form call to .{func.attr}() is forbidden`. Docs: gate docstring `:3329-3341` names both arms + RC ids; `:3343-3346` false-positive class ("a legitimate user-defined method that happens to be named, say, `open` is rejected too"); `:3349-3353` remaining evasion classes (object-graph walks without literal dunders, runtime string assembly, hostile pair stdin, allowlist power) stated OWNER-ACCEPTED residual risk targeted by stage C. Tests: `tests/test_exec1b_io_exec.py:498` (`sys.modules['nt']` → pre-gate + `.modules` in reason, spy `calls == []`, mkdtemp `created == []`, no repo leak), `:515` (`obj.eval(...)` → `.eval()` in reason, zero spawns, no dir), `:529` (legit allowlisted program `math.isqrt`/`sys.version_info.major` → gate None, one bounded spawn, `(True, [])`). M-gate proof §6. |
| B10 (suite green) | **MET — collision resolved** | `1087 passed, 1 skipped`, exit 0 (§2.1); 0 failed; no prior test weakened (census arms (a)/(b) verbatim; only the adjudicated subprocess arm shape changed). |
| Fences | **MET** | No commits (HEAD 163841d at return); CR=0 everywhere (§2.1); no `print()` added to library code (edits are gate/docstring only; R-16 guard green in-suite); checkout `harvested_datasets/`/`harvester_state.db` untouched (all writes under tmp_path/temp; suite green includes the state pins); crafted fixtures only (new payloads: `sys.modules['nt']` text never executed — pre-gate rejects; legit program executed only under the subprocess SPY); no orphan procs/temp dirs (§2.1); no new dependencies (AST-only changes). |

## 4. Firsthand checks

1. **Amended pin arms run in-order:** on the honest module the collectors find
   exactly 1 import (line 289, top-level `ast.Import`) and exactly 1 run site
   (line 3491, enclosing `_io_exec_run_record`) — proven by the test passing
   (§2.1) and by the M-pin failure listing `[13156, 3491]` (§6), which shows
   the collector genuinely finds every site (the injected 13156 site included),
   i.e. the pin is non-vacuous.
2. **RC4 arm specificity (reason strings, not just rejection):**
   `test_rc4_gate_rejects_sys_modules_reach` asserts `".modules" in reasons[0]`;
   `test_rc4_gate_rejects_attribute_form_forbidden_call` asserts `".eval()" in
   reasons[0]` — each payload is rejected BY ITS OWN arm (no other rule fires:
   `sys` is allowlisted, `modules`/`eval` are not dunders, `Holder`/`nt` are
   not forbidden Names). The mangled-run gate verdicts (§6) confirm the
   isolation: with arm (a) removed the sys_modules payload's only rejection
   source disappears (`None`) while arm (b) still returns the attribute-form
   reason for obj.eval.
3. **No-file proof:** `_spy_mkdtemp` (`tests/test_exec1b_io_exec.py:189-201`)
   records every harness temp dir; both rejection tests assert `created == []`
   — the pre-gate fires BEFORE `mkdtemp`, so no dir and no `candidate.py` is
   ever written for these payloads.
4. **No happy-path over-rejection:** `:529` asserts
   `gh._io_exec_gate_reason(CODE_LEGIT_PROGRAM) is None` AND one real
   (spy'd) spawn with match verdict; the existing 42 iter-1 tests (including
   `test_real_child_observes_isolated_interpreter_flags`, which uses
   `sys.flags.*`/`sys.dont_write_bytecode` attributes) all still pass — the
   hardened arms reject nothing the iter-1 allowlist controls relied on.
5. **Census file scope:** only `test_module_has_no_execution_surface` (:324-394)
   changed in that file this iteration (RC1 says amendment ONLY); RC2 pin lines
   untouched — verified via the grep of :30/:703/:706 showing the iter-1 text.

## 5. Scope / byte-identity / EOL / coverage

- tree_audit (§5.1): scope = 9 declared modified + 3 allowed untracked; every
  other tracked file byte-identical vs HEAD (fences: categories.yaml, configs/,
  README.md, probes, cycle log, .github/, pyproject, requirements, conftest,
  all other test files — including the iter-1 forced pins as they stand);
  EOL check over modified+untracked text: CR=0.
- Coverage: RC1–RC4 mapped in §3; 3 new tests (exec1b file now 45 tests,
  42 iter-1 + 3 RC4); B1–B12 carry over from the accepted iter-1 delivery
  unchanged (handoff §1: no implementation rework).

### 5.1 tree_audit verbatim

```
> python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_defer_source.py,tests/test_duplicate_report.py,tests/test_exclusion_durability.py,tests/test_exec1a_payload_census.py,tests/test_remediation_r16.py,tests/test_remediation_r6.py,tests/test_remediation_r7.py,tests/test_request_tombstone.py" --allow-untracked "tests/test_exec1b_io_exec.py,qa_qc/reports/EXEC-1B_iter1_coder.md,qa_qc/reports/EXEC-1B_iter2_coder.md"
[1] SCOPE
  tracked modified : 9 (expected 9) — PASS
  untracked        : 3 (all allowed) — PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 809 tracked file(s); the only changes are the 9 declared file(s) — PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 12 text file(s), 0 binary skipped — PASS
TREE AUDIT: PASS                                            [exit 0]
```

## 6. Falsification results (mutation proofs, on COPIES under qa_qc/reports/)

Artifacts: `qa_qc/reports/exec1b_iter2_mutations/mut_{pin,gate}/` — each held a
full copy of `gemma_dataset_harvester.py` (mut_pin: `def
_mutation_probe_second_run(argv)` appended, containing a second
`subprocess.run`; mut_gate: ONLY the four RC4(a) arm lines excised, asserted
verbatim-match on removal) plus a driver importing the REAL repo test files.
The honest tree was never mutated; the drivers ran the actual amended/RC4 test
functions verbatim against the copies. Console note: the result line's U+2014
rendered as `?` in the cp1252 console; files were UTF-8/LF (CR=0 verified on
the mangled copies: `mut_pin ... CR: 0`, `mut_gate ... CR: 0`). Artifacts were
DELETED after the proofs (iter-1 precedent, §6 of the iter-1 report).

### 6.1 M-PIN — second subprocess.run site outside `_io_exec_run_record`

```
> python qa_qc\reports\exec1b_iter2_mutations\mut_pin\driver.py
M-PIN RESULT: amended pin FAILED on the mutated copy (mutation detected), as required. AssertionError: expected exactly one subprocess.run call site, found lines [13156, 3491]
                                                            [exit 0 = proof OK]

> python -m pytest tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface -q   # honest tree
1 passed                                                  [exit 0 — green]
```

(The single-site line 3491 is the sanctioned `_io_exec_run_record` call; 13156
is the injected mutation — caught exactly as required.)

### 6.2 M-GATE — RC4(a) modules rejection removed

```
> python qa_qc\reports\exec1b_iter2_mutations\mut_gate\driver.py
sys_modules test on mangled (RC4(a) removed): FAILED at tests/test_exec1b_io_exec.py:507 (bare assert) -> OK
attr-form test on mangled (arm (b) intact): PASSED -> OK
legit-program test on mangled: PASSED -> OK
mangled gate verdicts: sys_modules -> None | attr_eval -> 'pre-gate: attribute-form call to .eval() is forbidden'
M-GATE RESULT: removing the RC4(a) arm makes the sys.modules test FAIL while the other RC4 tests stay green ? arm is load-bearing and specific, as required
                                                            [exit 0 = proof OK]

> python -m pytest tests/test_exec1b_io_exec.py -q   # honest tree
45 passed                                                 [exit 0 — green]
```

(tests/test_exec1b_io_exec.py:507 is
`assert reasons[0].startswith("pre-gate: ") and ".modules" in reasons[0]` —
without arm (a) the payload passes the gate, gets a temp dir + spy'd run, and
fails on a mismatch reason instead: the mutation re-opens the escape AND would
spawn, exactly the condition RC4 closes.)

## 7. Failures

None. Every adjudicated item applied; full battery green; both mutation proofs
behaved as required; honest tree green after cleanup (§2.1 46-passed line).

## 8. Open flags for the next role (QAQC / auditor)

1. **Amended-pin robustness analysis:** aliasing the sanctioned import
   (`import subprocess as sp`) cannot hide a site: the aliased `import` is
   still counted (name partition == subprocess) while `sp.run(...)` produces
   ZERO `subprocess.run`-shaped sites → the exactly-one assertion fires; a
   `from subprocess import run` likewise counts as an import and yields 0
   sites. Mutation class closed for the pinned shape; (a)/(b) arms verbatim.
2. **Conservative-arms false positives (documented, accepted for v1):** any
   `.modules` attribute on any receiver is rejected; any method call whose
   NAME is in the forbidden set is rejected regardless of receiver (a
   legitimate `buf.open`-style user method dies at the gate — one quarantine
   reason, never a compromise). Stage-C note: consider receiver-typing or
   allowlisting, not a v1 gap.
3. **Remaining owner-accepted evasion classes (unchanged posture, stage C):**
   object-graph walks through allowed attributes that need no dunder/`.modules`
   (e.g. attribute chains on `sys`/`math` objects), runtime string assembly,
   hostile data smuggled via pair stdin (gate reviews source, not pairs),
   allowlist power (`sys` reachability), and grandchildren not reaped beyond
   `subprocess.run`'s own timeout kill.
4. **Budget/suite timing:** full suite 126.67s (vs iter-1 131.85s); the 3 new
   tests add <0.1s (no real spawns in the RC4 tests — the legit-program
   control uses the spy).
5. **Census file top docstring** (lines 31-32, E10 summary) intentionally NOT
   updated — §3 says "RC1 amendment ONLY"; the summary text
   "(only re.compile; no exec/eval/compile calls)" remains true.

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 2)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: e920b9d
HEAD_AT_RETURN: 163841d
TREE_AT_RETURN: 9 modified, 3 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter2_coder.md
BATTERY:
  pytest:           PASS 1087 passed, 1 skipped (1083 iter-1 + 1 fixed pin + 3 RC4; exit 0)
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1 (not a gate)
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN (tree_audit: 809 tracked files vs HEAD, only the 9 declared modified)
  eol:              CLEAN (CR=0 all touched files + tree_audit EOL PASS)
PRIOR_ITEMS:
  - RC1 (pin amendment)   CLOSED — arms (a)/(b) verbatim (tests/test_exec1a_payload_census.py:355-363); subprocess surface = exactly one top-level import (:377,:382; module:289) + exactly one subprocess.run site enclosed by _io_exec_run_record (:386,:391; module:3491) via parent-chain walk (:342-348); docstring names the EXEC-1B sanctioned surface; M-pin: injected second site -> pin FAILED "expected exactly one subprocess.run call site, found lines [13156, 3491]", honest tree green (1 passed)
  - RC2 (version pins)    CLOSED — accepted as-is; exec1a pins untouched this iteration (lines 30, 703, 706)
  - RC3 (import time)     CLOSED — accepted as-is; module:292 untouched
  - RC4 (gate hardening)  CLOSED — (a) any ast.Attribute attr=="modules" rejected (module:3385-3388), (b) Attribute-form Calls with attr in _IO_EXEC_FORBIDDEN_CALLS rejected (module:3378-3381); false-positive class + stage-C residual risk documented in the gate docstring (:3343-3353); tests/test_exec1b_io_exec.py:498/:515 rejection + zero spawns + zero mkdtemp, :529 legitimate program still passes (gate None, one spawn); M-gate: RC4(a) arm removed on copy -> sys.modules test FAILED at :507 while attr-form/legit tests stayed green and mangled gate verdicts read "sys_modules -> None", honest tree 45 passed
FILES_CHANGED:
  - gemma_dataset_harvester.py — RC4 pre-gate arms (a)+(b) + gate docstring ONLY (:3318-3388)
  - tests/test_exec1a_payload_census.py — RC1 amendment of test_module_has_no_execution_surface ONLY (:324-394)
  - tests/test_exec1b_io_exec.py — RC4 ONLY: 3 fixtures (:85-97), _spy_mkdtemp helper (:189-201), 3 tests (:498-541), B4 coverage-map line; iter-1 tests untouched
  - qa_qc/reports/EXEC-1B_iter2_coder.md — NEW (this report)
TESTS_ADDED: 3  # tests/test_exec1b_io_exec.py: test_rc4_gate_rejects_sys_modules_reach, test_rc4_gate_rejects_attribute_form_forbidden_call, test_rc4_hardening_does_not_over_reject_legitimate_program
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Remaining owner-accepted evasion classes unchanged (object-graph walks via allowed non-dunder attributes, runtime string assembly, hostile pair stdin, allowlist power, grandchild reap beyond subprocess.run timeout) — stage C scope, report §8.3
  - RC4 conservative arms false-positive class (any .modules; any receiver's .open/.eval-name method) — documented §8.2; costs quarantines, not escapes
  - Amended-pin aliasing analysis §8.1: aliased/from-imported subprocess cannot hide a second sanctioned-shape site (count arms fire)
  - Real-corpus opt-in pilot still unexecuted (operator post-commit step, pilot-first rail)
UNVERIFIED:
  - Real-corpus pilot behavior (371 io_pairs records) — ASSERTED (not executed): crafted fixtures only; pilot is the operator step per B12 rail
  - iter-1 B1-B12 evidence — carried from the accepted iter-1 report (no rework this iteration; full suite re-greened at 1087/1/0)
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
git diff --stat f2d697d
```

Expected: **1087 passed, 1 skipped** (1042 pre-EXEC-1B + 42 iter-1 + 3 RC4;
the iter-1 collision resolved); pyflakes 0; sentinel 0/13 exit 0; default 0/13
exit 1; help exit 0; scope = the declared set (handoff diffs = issue commits);
tree_audit PASS; CR = 0; NO orphan processes or temp harness dirs after the
suite.

**Architect-observed at dispatch (compare, do not trust):** 1087/1 (127 s);
pyflakes 0; sentinel 0/13 exit 0; CR = 0 in the four key files; the amended
exec1a pin read in full — arms (a)/(b) verbatim, one top-level `import
subprocess`, exactly one `subprocess.run` site enclosed by
`_io_exec_run_record` (parent-chain walk); the architect traced the aliasing
cases (from-import / aliased / nested each fail an arm); RC4 gate arms read in
full (module ~3378-3388) with the honest false-positive/residual-risk
docstring; **M-pin reproduced by the architect** on a temp copy (injected
second site → "expected exactly one subprocess.run call site, found lines
[13152, 3491]", exit 1).

---

## 5. Firsthand requirements (do not trust the coder)

1. **B1 byte-identity:** re-run the unconfigured proof yourself — worktree at
   `f2d697d` (never git stash), same crafted-input harvest harness on both
   trees: candidate ids/order, counters, staging bytes, state rows, manifest
   identical; `executed_test_stats` ABSENT on both. Defaults unchanged;
   `validate_config` accepts `python_io_exec`; unknown-verifier error names it.
2. **B2 passthrough:** all four non-io classes → (True, []) with a subprocess
   spy proving ZERO spawns.
3. **B3 harness shape:** spy the actual `subprocess.run` call —
   `[sys.executable, "-I", "-B", <script>]`, env SYSTEMROOT-only (Windows) /
   empty, cwd = the isolated temp dir, timeout = min(2.0, remaining budget);
   budget constant 10.0 pinned; temp dir removed in finally (0 left); a
   crafted self-inspecting program (within the allowlist) confirms the child
   really sees -I/-B and the scrubbed env; timeout kill leaves NO orphan
   (live process census before/after).
4. **B4+RC4 gate attacks (adversarial):** the 10 rejection fixtures + the RC4
   payloads (`import sys; sys.modules['nt'].system(...)`, `obj.eval(...)`) →
   pre-gate rejection, ZERO spawns, no file, no mkdtemp. Then YOUR OWN attack
   probes: dunder chains (`().__class__.__bases__`), `getattr`/`vars`/`globals`,
   `__import__('os')`, string-assembly + eval, `open` Name and attribute form,
   relative imports, `from subprocess import run`, aliased `import subprocess
   as sp`, hostile pair stdin data (the gate reviews source, not pairs —
   record the observed behavior), `sys.argv`/`random.seed` (allowed, benign).
   Report each: BLOCKED (which arm) or RESIDUAL (owner-accepted class — cite
   the docstring). A residual that is NOT in the documented classes is a
   FINDING; a documented residual is not a failure.
5. **B5 verdicts:** happy path, multi-line input, missing trailing newline,
   mismatch (bounded reason, pair index, truncated expected/got), crash
   (SyntaxError/runtime/non-zero exit), timeout (tiny monkeypatched budget),
   budget exhaustion (names pairs completed/total, no further spawns);
   normalization applied to BOTH sides verbatim; a noisy blank-line pair fails
   legitimately (no special-casing).
6. **B6 stats:** 7 keys with explicit zeros; sparse (absent when strategy off
   OR nothing attempted); manifest end position; rewritten each scan (a later
   zero-attempt scan drops it — the EXEC-1A staleness precedent); informational
   only: no status/re-eligibility change, SCHEMA_VERSION 11, the ONLY routing
   is the strategy verdict through the quarantine seam (stats-never-route pin).
7. **B7 invariance:** record field set + `_record_surface_sha` identical
   base-vs-working for identical inputs; dedup key target-only; staging bytes
   clean; taxonomy 11.
8. **B8 forced pins:** every listed pin minimal (literal/prose; r7 registry
   set += io_exec); r9 manifest key-list UNTOUCHED and genuinely not forced
   (verify the stats key never surfaces in its scenario); no other
   existing-test edit beyond the adjudicated RC1 amendment + version pins.
9. **RC1 amendment:** arms (a)/(b) verbatim vs the base file; the sanctioned
   surface pinned (one top-level import, one run site, enclosing function);
   re-run M-pin on YOUR copy; verify the aliasing analysis (from-import /
   aliased / nested shapes each fail an arm — construct them on copies).
10. **RC4:** re-run M-gate on YOUR copy (remove the .modules arm → the
    sys.modules test fails, others green); the legitimate-program
    no-over-rejection test.
11. **Falsification:** worktree at `f2d697d`, copy the new test file: expect
    right-reason failures (iter-1 reported 41F/1 guard-pass — verify the pass
    is a legitimate invariant guard); remove the worktree.
12. **Truthfulness sweep:** read the ENTIRE module diff (both iterations) +
    both new/changed test files. Every docstring/comment/security-block
    sentence matches behavior (heuristic-not-boundary, owner date, pilot rail,
    budget ceiling, false-positive class, residual classes); no print(); no
    swallowed exceptions beyond the documented per-element/parse catches; no
    probe special-casing.

---

## 6. Verdict rules

FAIL if any battery item fails, any B/RC criterion unmet, any existing test
weakened beyond the adjudications, scope drift, a false doc sentence, an
UNDOCUMENTED gate escape, EOL broken, orphans left, or overclaim. Documented
owner-accepted residuals are NOT failures (flag them for the auditor).
PASS only when all clean.

---

## 7. Return contract

Write `qa_qc/reports/EXEC-1B_iter2_qa.md` (skeleton: `handoffs/README.md`
§7.6); end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 2, full task)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: f2d697d
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter2_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  B1 .. B12         MET | UNMET — <one-line evidence each>
  RC1 .. RC4        CLOSED | OPEN — <one-line evidence each>
FIRSTHAND:
  - <item 1..12>    PASS | FAIL | NOT RUN — <one-line result>
SECURITY_PROBES:
  - <payload>       BLOCKED (<arm>) | RESIDUAL (<documented class>) — <evidence>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason; FAIL requires numbered FAILURES
with evidence and an acceptance-testable required change.
