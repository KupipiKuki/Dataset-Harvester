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
