# QAQC Handoff — `EXEC-1B-REFINE` (iterations 1–2, full pass)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `8dd951d`
> **Working tree at issue:** DIRTY — expected change set: 9 modified (module +
> 8 test files) + 2 new (both coder reports)
> **Task:** the pilot's F2+F5 refinement (allowlist expansion + SyntaxWarning
> suppression) + the architect-verified P1–P5 prose-truth fixes.

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash), the first QAQC
pass for EXEC-1B-REFINE. Iteration 1 delivered R1–R7; the architect's
verification found five stale/imprecise present-tense version sentences
(P1–P5, two of them the F1 class the coder misclassified as history);
iteration 2 reworded exactly those five lines. Verify the WHOLE task.

Write only under `qa_qc/reports/`; no commits; never modify task files; never
WRITE to the checkout's `harvested_datasets/` or `harvester_state.db`; crafted
fixtures only; no orphans/temp dirs; CA repo read-only.

---

## 2. Binding inputs

- `handoffs/EXEC-1B-REFINE_coder_handoff.md` (R1–R7) and
  `handoffs/EXEC-1B-REFINE_coder_handoff_iter2.md` (P1–P5 table + adjudications).
- Coder reports: `qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md` and
  `..._iter2_coder.md` (both verbatim in §3).
- Pilot provenance: `qa_qc/reports/EXEC-1B_PILOT_2026-12-12.md` (M5 findings).

**Architect adjudications (apply):**
- P1/P2 "history" classification REJECTED (false present-tense, F1 class);
  fixed in iteration 2. P3–P5 tightened for precision. The process finding
  (EXEC-1B's literal-only pin sweep missed travelling prose) is recorded; the
  standing rule now includes a prose sweep.
- The iter-2 handoff §2 "four touched files" wording was an issuer bug — the
  binding P1–P5 table names FIVE files; the coder correctly followed the table.
- F4 (pair-batching) OUT of scope — the harness call shape/timeout semantics
  must be UNCHANGED (61 executor tests pin them).

---

## 3. Coder reports (verbatim)

### Iteration 1:

# EXEC-1B-REFINE iteration 1 — CODER report

## 1. Header

- **Task:** EXEC-1B-REFINE — pilot findings F2 (SyntaxWarning suppression) +
  F5 (allowlist expansion: time/operator/array); F4 explicitly out of scope.
- **Role:** CODER · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Handoff:** `handoffs/EXEC-1B-REFINE_coder_handoff.md` (binding, read in full)
- **Recorded base:** `85b85e3` · **Dispatch base / HEAD:** `a120f14` (its only
  diff vs 85b85e3 is the handoff file itself — verified via
  `git diff --stat 85b85e3` before any edit)
- **Tree at start:** clean · **Baseline:** 1103 passed / 1 skipped
- **Environment:** Python 3.14.6 (MSC v.1944 64 bit), Windows; `warnings` was
  NOT previously imported by the module (verified — first 40 import lines
  inspected); added at module:296 (stdlib-only, no new dependencies).

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (full suite, final state)

```
1111 passed, 1 skipped in 138.19s (0:02:18)
```

1111 = 1103 baseline + 8 new test ids (§5). 1 skipped is the pre-existing
environmental orphan-census skip idiom (unchanged file, `test_timeout_leaves_
no_orphan_child` does not skip on this host — see 2.2; the skip is the
pre-existing one from the baseline count, untouched by this task).

### 2.2 `python -m pytest tests/test_exec1b_io_exec.py -q`

```
69 passed in 4.71s
```

61 prior + 8 new; no skips in this file on this host.

### 2.3 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)  PYFLAKES_EXIT=0
```

### 2.4 `python qa_qc/probe_findings.py --expect-fixed` (sentinel)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENTINEL_EXIT=0
```

### 2.5 `python qa_qc/probe_findings.py` (default; not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
DEFAULT_EXIT=1
```

### 2.6 `python gemma_dataset_harvester.py --help`

```
HELP_EXIT=0
```

### 2.7 `git status --porcelain` (after all edits)

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_exec1a_payload_census.py
 M tests/test_exec1b_io_exec.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_request_tombstone.py
```

9 modified — exactly the declared §4 set (module + exec1b tests + 7 forced
version-pin files). Plus this report as the single untracked task file.

### 2.8 `git diff --stat 85b85e3`

```
 gemma_dataset_harvester.py               |  42 ++++++-
 handoffs/EXEC-1B-REFINE_coder_handoff.md | 192 +++++++++++++++++++++++++++++++
 tests/test_defer_source.py               |   2 +-
 tests/test_duplicate_report.py           |   2 +-
 tests/test_exclusion_durability.py       |   2 +-
 tests/test_exec1a_payload_census.py      |   4 +-
 tests/test_exec1b_io_exec.py             | 118 ++++++++++++++++++-
 tests/test_remediation_r16.py            |   2 +-
 tests/test_remediation_r6.py             |   2 +-
 tests/test_request_tombstone.py          |   4 +-
 10 files changed, 354 insertions(+), 16 deletions(-)
```

(The handoff-file delta is the a120f14 commit itself, not a task change;
against HEAD a120f14 the task diff is the 9 files above.)

### 2.9 `python qa_qc/tree_audit.py --expect "<9 files>" --allow-untracked "qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md"`

```
=== TREE AUDIT ===
repo: C:/Git/Dataset Harvester

[1] SCOPE
  tracked modified : 9 (expected 9)
  scope: PASS
  untracked        : 1 (all allowed)
  untracked: PASS

[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 873 tracked file(s); the only changes are the 9 declared file(s)
  byte-identity: PASS

[3] EOL (CR = 0 in every modified/untracked text file)
  checked 10 text file(s), 0 binary skipped
  eol: PASS

=== VERDICT ===
TREE AUDIT: PASS
TREE_AUDIT_EXIT=0
REPORT CR=0
```

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| **R1** F5 allowlist +3, tkinter out, docs, tests | **MET** | module:3187-3206 gains exactly `"time"` (3202), `"operator"` (3203), `"array"` (3204); comment 3178-3186 names the three, the tkinter decision, and pilot provenance (M5, 2026-12-12, report path). New tests `tests/test_exec1b_io_exec.py:1058` (3 gate-pass params), `:1065`/`:1072` operator+array REAL-harness executions (pair ""→"5" / ""→"3"), time gate-pass only; RC4/RC5 arms byte-unchanged (`git diff` shows zero hunks in `_IO_EXEC_FORBIDDEN_*` / gate body); rejection fixtures + no-over-rejection controls green (69/69, §2.2). |
| **R2** F2 SyntaxWarning suppression, verdicts identical | **MET** | `warnings.catch_warnings()` + `simplefilter("ignore", SyntaxWarning)` local to the three static sites: literal_eval module:2938-2940, parse module:2957-2959, gate parse module:3418-3421. No global filter (only occurrence of `catch_warnings` in the module; import-time untouched — grep module:296). New tests `tests/test_exec1b_io_exec.py:1109` (gate, pass+reject arms, reason text pinned) and `:1130` (classifier, io_pairs + executable_code arms), each with non-vacuity probe asserting the raw primitive DOES warn in this interpreter; 8/8 green. Console proof §4.4: base 7 → new 0 SyntaxWarning lines, verdict byte-identical. |
| **R3** no behavior change beyond R1/R2 | **MET** | Module diff (§2.8, full text reviewed) = import + version block + 3 suppression sites + allowlist set/comment ONLY; harness call shape, budgets, timeout semantics, stats, census, seam, verdict logic untouched. Invariance pins green in-suite: surface-sha (`test_no_new_record_fields_and_surface_invariance`), taxonomy 11, `SCHEMA_VERSION == 11` (test:833-834 etc.); full suite 1111/1, zero prior-test modifications beyond §4 forced pins. |
| **R4** version bump + minimal forced pins | **MET** | module:945 `HARVESTER_VERSION = "0.9.0-exec1b1"` + history comment 936-941. `git grep -n '0.9.0-exec1b' -- tests/ \| grep -v exec1b1` → EMPTY (all pins travelled); every pin enumerated §4.3. |
| **R5** battery | **MET** | §2.1-2.9 + CR scan §5.1 (CR=0 on all 9 modified files) + orphans/temp §5.2 (0 processes, 0 harness temp dirs, 0 repo leakage). |
| **R6** falsification at base | **MET** | §6: worktree at 85b85e3 with the new test file: all 8 new ids + the forced constant pin FAIL, reasons = allowlist rejections (`pre-gate: import of time/operator/array is outside the allowlist`) and warning leakage (`Left contains one more item: <class 'SyntaxWarning'>`); base noise probe leaks 7 lines. Worktree removed after (§6.3). |
| **R7** documentation | **MET** | Allowlist comment names the three additions + tkinter decision + pilot provenance (module:3178-3186); all three suppression sites carry brief comments (module:2931-2937, 2957, 3415-3417); the gate docstring residual-risk statement — zero diff lines in its body (module diff hunks at 3412+ start AFTER the docstring; `_IO_EXEC_FORBIDDEN_*` and walk arms verbatim). |

## 4. Firsthand checks

### 4.1 R1 gate-pass / execution evidence

- `python -m pytest tests/test_exec1b_io_exec.py -k refine -q` on the working
  tree: 8 passed (3 gate-pass params, 2 real-harness executions, 1 gate
  warning test, 2 classifier warning params).
- Real-harness tests spawn actual children (`-I -B`, no spy); pair input
  `""`, expected `"5"` (operator) / `"3"` (array); `time` is gate-pass only —
  no sleep anywhere in the suite (the time program is never executed).
- tkinter: stays out of the frozenset (module:3187-3206 has 16 members);
  pinned by the exact-set equality at tests/test_exec1b_io_exec.py:287-292.

### 4.2 R2 interpreter facts (probe, outside the repo)

- Python 3.14.6: raw `ast.parse('x = "\*"')` → 1 SyntaxWarning;
  `ast.literal_eval('{"input": "a", "output": "b\*c"}')` → 1 SyntaxWarning AND
  the same value (`b\\*c` — the warning never altered outcomes);
  inside `catch_warnings()` + `simplefilter("ignore", SyntaxWarning)` → 0.
- Non-vacuity quirk (documented in the test): `ast.literal_eval` of the
  `def test_esc(): assert 'a\*'` source raises SyntaxError in eval-mode
  BEFORE its compile reaches the string constant — zero warnings from that
  primitive for that payload; `ast.parse` is its live warning site. The
  classifier test follows whichever primitive warns (parametrize flag
  `warns_via_literal_eval`).

### 4.3 Forced-pin enumeration (complete; every one)

Version `0.9.0-exec1b` → `0.9.0-exec1b1` (literals + present-tense pin-value
prose; each one line changed):

| # | file:line | old → new |
|---|---|---|
| 1 | gemma_dataset_harvester.py:945 | literal (the R4 bump itself; +6-line history comment 936-941) |
| 2 | tests/test_defer_source.py:320 | sidecar pin literal |
| 3 | tests/test_duplicate_report.py:185 | report pin literal |
| 4 | tests/test_exclusion_durability.py:567 | literal |
| 5 | tests/test_exec1a_payload_census.py:30 | prose `bump (0.9.0-exec1b)` → `(0.9.0-exec1b1)` |
| 6 | tests/test_exec1a_payload_census.py:706 | literal |
| 7 | tests/test_exec1b_io_exec.py:36 | coverage-map prose `B8 ... == "0.9.0-exec1b".` |
| 8 | tests/test_exec1b_io_exec.py:840 | literal |
| 9 | tests/test_remediation_r16.py:1087 | literal |
| 10 | tests/test_remediation_r6.py:434 | manifest pin literal |
| 11 | tests/test_request_tombstone.py:31 | prose `T7. HARVESTER_VERSION == ...` |
| 12 | tests/test_request_tombstone.py:178 | literal |

Allowlist-set pin forced by R1:

| # | file:line | old → new |
|---|---|---|
| 13 | tests/test_exec1b_io_exec.py:287-292 | frozenset literal 13 → 16 members (+ comment line naming F5); this is the grep-`ALLOWLIST` exact-set pin the handoff §3 anticipated |

Prose deliberately NOT changed (remains truthful against the exec1b1 marker —
same build line; matches the "history prose stays" rule and the EXEC-1B
iteration precedent where older docstrings survived):

- module:924 `# EXEC-1B -> "0.9.0-exec1b" (owner decision ...)` — HISTORY entry
  in the version comment block (new REFINE entry appended below it).
- tests/test_exec1a_payload_census.py:703, tests/test_exec1b_io_exec.py:837,
  tests/test_request_tombstone.py:176 — "the code-state marker is the EXEC-1B
  build": still true for `0.9.0-exec1b1`; no literal string, outside the
  handoff's grep set.
- tests/test_exclusion_durability.py:563 "exec1a marker" — pre-existing stale
  prose from earlier iterations (the EXEC-1B cycle left it untouched); out of
  this task's scope.

### 4.4 Console-noise A/B proof (fresh interpreter, crafted payloads, repo untouched)

Script: classifier over `{'input': 'a\*', 'output': 'b\s'}` + gate over
invalid-escape programs; SyntaxWarning lines counted in merged stdout+stderr.

- **Base (85b85e3 module, worktree):** `BASE-TREE: SyntaxWarning lines = 7`;
  `VERDICTS io_pairs None pre-gate: import of os is outside the allowlist`
- **New (working tree):** `NEW-TREE: SyntaxWarning lines = 0`;
  `VERDICTS io_pairs None pre-gate: import of os is outside the allowlist`

Same verdict string on both trees — suppression changed noise, not outcomes.

### 4.5 Fenced files

`git status` §2.7: probes, `categories.yaml`, configs, README, cycle log,
`.github`, pyproject, requirements, live/ configs, all other tests beyond the
forced pins — untouched (byte-identity vs HEAD PASS, §2.9). Live-data fence:
`harvested_datasets/` LastWriteTime 2026-12-07 (before this session); no
state-db or snapshot writes (all task runs are read/import + tmp_path tests).
No `print()` added to library code (diff review: zero print lines).

## 5. Scope / byte-identity / EOL / coverage

### 5.1 CR byte scan — every modified tracked file + report: **CR = 0** (per-file loop over `git diff --name-only 85b85e3`; all lines `CR=0`).

### 5.2 Orphans / temp dirs

- `Get-CimInstance Win32_Process` (python.exe, candidate.py/pytest cmdlines): **0**
- harness temp dirs (`gemma-exec1b-*` under %TEMP% and repo root): **0 / 0**
- falsification worktree: removed (§6.3). Helper scripts live in the approved
  external temp dir (`%TEMP%\opencode\`), outside the repo.

### 5.3 tree_audit

Arguments used (declared §4 set): `--expect "gemma_dataset_harvester.py,tests/test_defer_source.py,tests/test_duplicate_report.py,tests/test_exclusion_durability.py,tests/test_exec1a_payload_census.py,tests/test_exec1b_io_exec.py,tests/test_remediation_r16.py,tests/test_remediation_r6.py,tests/test_request_tombstone.py" --allow-untracked "qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md"` — full verbatim output in §2.9: **PASS** (scope 9/9 + untracked 1 allowed, byte-identity 873 files, EOL 10 files CR=0, exit 0).

### 5.4 Coverage added

New test ids (8, in `tests/test_exec1b_io_exec.py`):

1. `test_refine_allowlist_additions_pass_the_gate[import time...]`
2. `...[import operator...]`
3. `...[import array...]`
4. `test_refine_operator_program_executes_through_real_harness`
5. `test_refine_array_program_executes_through_real_harness`
6. `test_refine_gate_invalid_escape_leaks_no_syntax_warning`
7. `test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload0-io_pairs-True]`
8. `...[payload1-executable_code-False]`

## 6. Falsification (R6)

### 6.1 Setup — `git worktree add --detach %TEMP%\opencode\wt-exec1brefine 85b85e3`, new test file copied in. No `git stash`; main checkout untouched.

### 6.2 Result — `python -m pytest tests/test_exec1b_io_exec.py -k "refine or b3_constants" -q` at base:

```
9 failed, 60 deselected in 0.86s
FAILED ...::test_b3_constants_are_pinned - Assertion...            (forced set pin)
FAILED ...::test_refine_allowlist_additions_pass_the_gate[import time...]
FAILED ...::test_refine_allowlist_additions_pass_the_gate[import operator...]
FAILED ...::test_refine_allowlist_additions_pass_the_gate[import array...]
FAILED ...::test_refine_operator_program_executes_through_real_harness
FAILED ...::test_refine_array_program_executes_through_real_harness
FAILED ...::test_refine_gate_invalid_escape_leaks_no_syntax_warning
FAILED ...::test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload0-io_pairs-True]
FAILED ...::test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload1-executable_code-False]
```

Right reasons, observed:

- F5 arm: `assert 'pre-gate: import of time is outside the allowlist' is None`
  (and operator/array equivalents; the two real-harness tests fail with the
  same pre-gate quarantine).
- F2 arm: `Left contains 3 more items, first extra item: <class 'SyntaxWarning'>`
  / `Left contains one more item: <class 'SyntaxWarning'>` — at base the
  VERDICT/reason assertions inside the same tests PASS and only the
  zero-warning assertion fails → proves the tests isolate leakage, not
  behavior.

### 6.3 Teardown — `git worktree remove --force` (test artifacts made it dirty) +
`worktree prune`; `Test-Path` → False. Pre-existing worktrees from earlier
cycles (defer/dup/harden/k3/r14 etc.) were NOT mine and are left untouched.

## 7. Failures

None. Zero red on the mandatory battery; no existing test weakened, skipped,
or deleted; the only prior-test edits are the 13 enumerated forced pins.

## 8. Open flags for the next role

- QAQC may re-run §4.4 as a one-liner; the noise probe lives in
  `%TEMP%\opencode\exec1brefine_noise.py` (outside the repo fence by design).
- The classifier literal_eval non-warning on def-sources (§4.2) is a Python
  compile-pipeline fact, not a suppression gap — the live site for that
  payload class is `ast.parse`, which IS suppressed and IS pinned.
- `_io_exec_parse_pairs` (B3 re-parse) and other historical ast sites were
  deliberately NOT wrapped: handoff R2 names exactly the three static calls;
  the pilot console noise was fully explained by those sites. If the owner
  later wants belt-and-braces elsewhere, that is a new task.
- `HARVESTER_VERSION` now differs from every artifact written at the pilot
  (`0.9.0-exec1b` in the pilot evidence note / state rows); historical records
  are untouched per the fence — the marker describes NEW scans only.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (allowlist expansion + warning suppression)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 85b85e3
HEAD_AT_RETURN: a120f14
TREE_AT_RETURN: 9 modified, 1 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md
BATTERY:
  pytest:           PASS 1111 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  R1  MET — allowlist +time/operator/array (module:3202-3204), tkinter out + decision documented; 3 gate-pass + operator/array real-harness executions green (test_exec1b:1058-1076)
  R2  MET — catch_warnings+ignore(SyntaxWarning) local at module:2938/2957/3418; classifier+gate zero-leak tests green; verdicts byte-identical (base A/B: 7→0 noise lines, same verdicts)
  R3  MET — diff = import/version/3 suppression sites/allowlist only; 1111 passed (1103 prior + 8 new), 1 skipped (baseline idiom); invariance pins green
  R4  MET — "0.9.0-exec1b1" module:945; grep 0.9.0-exec1b in tests/ → no untravelled pin; 13 forced pins enumerated (§4.3 of report)
  R5  MET — battery above verbatim; CR=0 all files; 0 orphans/0 temp dirs
  R6  MET — worktree @85b85e3: 8 new ids + set pin fail with allowlist rejections / SyntaxWarning leakage; worktree removed
  R7  MET — allowlist comment (3178-3186) names additions+tkinter+provenance; suppression sites commented; gate residual-risk text byte-unchanged
FILES_CHANGED:
  - gemma_dataset_harvester.py — import warnings; allowlist +time/operator/array + R7 comment; 3 static-call SyntaxWarning suppressions + comments; HARVESTER_VERSION bump + history comment
  - tests/test_exec1b_io_exec.py — forced pins (set 13→16 members, version prose+literal); imports ast/warnings; +8 REFINE tests (R1 gate/execution, R2 zero-leak with non-vacuity)
  - tests/test_defer_source.py, test_duplicate_report.py, test_exclusion_durability.py, test_exec1a_payload_census.py, test_remediation_r16.py, test_remediation_r6.py, test_request_tombstone.py — forced version-pin literals/travelling prose only
FORCED_PINS:
  - gemma_dataset_harvester.py:945 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_defer_source.py:320 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_duplicate_report.py:185 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_exclusion_durability.py:567 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_exec1a_payload_census.py:30 — bump (0.9.0-exec1b) -> bump (0.9.0-exec1b1)
  - tests/test_exec1a_payload_census.py:706 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_exec1b_io_exec.py:36 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_exec1b_io_exec.py:840 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_remediation_r16.py:1087 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_remediation_r6.py:434 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_request_tombstone.py:31 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_request_tombstone.py:178 — "0.9.0-exec1b" -> "0.9.0-exec1b1"
  - tests/test_exec1b_io_exec.py:287-292 — allowlist frozenset 13 members -> 16 (+time,+operator,+array)
TESTS_ADDED: 8
APPROACH:
  Added exactly the three pilot-measured import roots to the frozenset and documented the
  tkinter exclusion in the allowlist comment, leaving every conservative arm byte-identical.
  For F2 I wrapped only the three named static analysis calls in local
  warnings.catch_warnings()/simplefilter("ignore", SyntaxWarning) blocks — no shared helper,
  no global filter — so the module's exec/import-time surface is otherwise untouched.
  The new tests A/B the raw ast primitives against the wrapped calls (non-vacuity probes) and
  pin verdict/reason text in both accept and reject arms, so they fail at the base for
  allowlist rejection or warning leakage only, never for behavior.
  Version bump 0.9.0-exec1b1 with all 13 forced pins minimal and enumerated; "EXEC-1B build"
  prose kept (still truthful for the -1b1 revision), per the history-stays rule.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Scrutinise that the def-source classifier case warns only via ast.parse (literal_eval
    raises SyntaxError before its compile folds the constant) — the parametrize flag encodes
    that measured fact; confirm it is a Python-pipeline behavior, not a suppression miss.
  - Confirm the untouched historical pins (module:924, "EXEC-1B build" docstrings,
    exclusion_durability:563 stale prose) are correctly classified as history/non-literal.
  - Probe scripts live in %TEMP%\opencode\ by design (repo fence); rerun §4.4 if desired.
UNVERIFIED:
  - The claim that production opt-in is now unblocked for the F5 class — ASSERTED (not executed); pilot-scale behavior on real corpora is the next owner/pilot decision.
VERDICT: DONE
=== END RETURN ===
```


### Iteration 2:

# EXEC-1B-REFINE iteration 2 — CODER report

## 1. Header

- **Task:** EXEC-1B-REFINE iteration 2 — P1–P5 present-tense version-prose
  truth fixes only (iteration-1 R1–R7 implementation ACCEPTED, untouched).
- **Role:** CODER · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Handoff:** `handoffs/EXEC-1B-REFINE_coder_handoff_iter2.md` (binding, read
  in full; issued at commit 8dd951d)
- **Recorded base:** `a120f14` · **HEAD at return:** `8dd951d`
- **Tree at start:** DIRTY — exactly the iteration-1 delivery (9 modified +
  iter1 report untracked), verified against the iter1 return block before any
  edit.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (final state)

```
1111 passed, 1 skipped in 172.59s (0:02:52)
PYTEST_EXIT=0
```

Unchanged from iteration 1 (docstring-only edits).

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)  PYFLAKES_EXIT=0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed`

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENTINEL_EXIT=0
```

### 2.4 `git status --porcelain` (final, after this report landed)

See §5.2 — the nine iteration-1 modified files plus two untracked coder
reports (iter1 + this file); nothing else.

### 2.5 CR byte-scan — the five touched files

```
CR tests/test_exclusion_durability.py: 0
CR tests/test_defer_source.py: 0
CR tests/test_exec1a_payload_census.py: 0
CR tests/test_exec1b_io_exec.py: 0
CR tests/test_request_tombstone.py: 0
```

### 2.6 Re-sweep `Select-String -Path tests\*.py -Pattern "marker|build|pins here"`

Full hit list captured (§2.7 of the QAQC-visible log); classification in §4.
The five reworded lines now read:

```
test_defer_source.py:30: 9. SCHEMA_VERSION 11 / HARVESTER_VERSION exec1b1 pins here (the version
test_exclusion_durability.py:563:     """Criterion 7: HARVESTER_VERSION is the exec1b1 marker; SCHEMA_VERSION is
test_exec1a_payload_census.py:703:     """E7: the code-state marker is the exec1b1 build; SCHEMA_VERSION is
test_exec1b_io_exec.py:837:     """B8: the code-state marker is the exec1b1 build; SCHEMA_VERSION is
test_request_tombstone.py:176:     """T7/T1 pins: the code-state marker is the exec1b1 build and the
```

## 3. Per-item results (P1–P5)

Exactly five one-line docstring rewords, minimal substitution
`exec1a`/`EXEC-1B` → `exec1b1`, surrounding prose untouched:

| # | file:line | reworded line (final text) |
|---|---|---|
| P1 | tests/test_exclusion_durability.py:563 | `"""Criterion 7: HARVESTER_VERSION is the exec1b1 marker; SCHEMA_VERSION is` — TOMB-1/HARDEN parenthetical (:564-566) kept verbatim (true history) |
| P2 | tests/test_defer_source.py:30 | `9. SCHEMA_VERSION 11 / HARVESTER_VERSION exec1b1 pins here (the version` — continuation "literal moves with every bump; the schema moved 10 to 11 at TOMB-1" kept (true history) |
| P3 | tests/test_exec1a_payload_census.py:703 | `"""E7: the code-state marker is the exec1b1 build; SCHEMA_VERSION is` |
| P4 | tests/test_exec1b_io_exec.py:837 | `"""B8: the code-state marker is the exec1b1 build; SCHEMA_VERSION is` |
| P5 | tests/test_request_tombstone.py:176 | `"""T7/T1 pins: the code-state marker is the exec1b1 build and the` |

Chosen form per the handoff's own examples: "the exec1b1 build" — names the
current marker precisely (matches the assertions at :567/:320/:706/:840/:178,
all `"0.9.0-exec1b1"`). The r16 version map (`test_remediation_r16.py:1073-1086`)
and all genuine migration/history prose: untouched.

## 4. Re-sweep classification (every remaining hit)

- **pytest-marker vocabulary (excepted):** conftest.py:53/56/62/66/85/89
  (marker registration), test_exec1a_payload_census.py:13/240/243/260/261/
  263/313/316/317 (test-marker classifier prose), test_exec1b_io_exec.py:1127
  ("parse + marker site").
- **Builder/behavioral prose (no version claim):** cross_provider_dedup:388,
  defer_source:869 & retire_source:184 ("build the Hub client"),
  exclusion_durability:12/405/512, exec1a:5, kaggle_source:325/350,
  kaggle_source_reads:168, p0:632/671/685/743 (`build_export_gate_report`),
  p0p1_iter3:25/720/767, p0p1_iter4:21/275/315, r10:98-109, r11:789,
  r15:963/1602/2019/2071, r2:20/481/499/545/570, r4:472, r6:18/23/399-401/
  631/632/707/734, r8:553, test1:197 — all describe code behavior or data
  fields (`revision_attempted` marker, truncation marker, pattern builder),
  none names a HARVESTER_VERSION value.
- **Console-marker names (verified):** test_remediation_live4.py:181 —
  "LIVE-4 marker substring" = the `"ZERO candidates"` console-line probe
  (helper `_zero_candidate_lines`, body read): not version prose.
- **Historical version map (handoff: stays):** test_remediation_r16.py:1073
  "The version marker names the current code state; r6's literal pin moves
  with it in the same change" — generic, TRUE at exec1b1; followed by the
  LIVE-8→live14 history map (past-tense release annotations). Untouched per
  the handoff adjudication.
- **Residual token sweep (extra sanity, `git grep -in exec1a|exec1b\b`):**
  only other hit is `test_exec1a_payload_census.py:315`
  (`victim = tmp_path / "exec1a_pwned.txt"` — a temp-file name, not prose).
  Task-name references ("EXEC-1A"/"EXEC-1B" as work-package labels) are not
  marker claims and stay.

**Conclusion: no present-tense sentence in tests/ names a stale version or
marker after P1–P5. Re-sweep CLEAN.**

## 5. Scope / byte-identity / EOL

### 5.1 Delta vs iteration-1 return

`git diff --stat` per-file line counts moved ONLY on the five named files
(defer 2→4, exclusion 2→4, exec1a 4→6, exec1b 118→120, tombstone 4→6 — each
+2 = one reworded line pair); module, duplicate_report, r16, r6 stat
identical to the iter1 return. `git diff -U0` of the four pin files shows the
five `+-` docstring lines (plus iter1's already-counted pins). No code, no
assertions, no test ids changed: pytest count identical (1111/1).

### 5.2 `git status --porcelain` (final)

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_exec1a_payload_census.py
 M tests/test_exec1b_io_exec.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_request_tombstone.py
?? qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md
?? qa_qc/reports/EXEC-1B-REFINE_iter2_coder.md
```

Nine modified files = iteration-1 delivery (accepted) ∪ iter-2 five lines;
two untracked = the two coder reports. harvested_datasets/ and
harvester_state.db untouched (fence held; no run invoked).

### 5.3 EOL

All five touched files CR = 0 (§2.5); this report written LF-only.

## 6. Falsification

NOT RUN — not required by the iter2 handoff (§2 battery omits it): P1–P5 are
docstring rewords with no behavioral assertion to falsify; the battery
(§2.1-2.3) plus the reworded-line quotes (§3) are the evidence. Reason
stated per the report contract.

## 7. Failures

None. No test touched; all battery items green.

## 8. Open flags for the next role / architect

- **Handoff bookkeeping inconsistency:** iter2 §2 says "the four touched
  files"/"scope = the four files only", but §1's binding table defines five
  rewords in five distinct files (P1–P5). I implemented the table (five
  files); the architect may want to correct the count in the ledger.
- Iteration-1 report §4.3's "prose deliberately NOT changed" paragraph is now
  superseded for P1/P2/P3/P4/P5 by this iteration (the report is a historical
  artifact — left unedited, per the no-rewrite convention; this note is the
  pointer).
- The standing rule's enforcement gap (literal-only sweeps miss prose) is a
  process finding already recorded by the architect; the five reworded lines
  would be caught by a pin sweep grepping `exec1a marker|pins here|EXEC-1B
  build` alongside the literal.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (iteration 2: P1-P5 prose truth)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: a120f14
HEAD_AT_RETURN: 8dd951d
TREE_AT_RETURN: 9 modified, 2 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter2_coder.md
BATTERY:
  pytest:           PASS 1111 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  scope:            CLEAN
  eol:              CLEAN
PRIOR_ITEMS:
  - P1 CLOSED — tests/test_exclusion_durability.py:563 now: '"""Criterion 7: HARVESTER_VERSION is the exec1b1 marker; SCHEMA_VERSION is' (TOMB-1/HARDEN parenthetical kept)
  - P2 CLOSED — tests/test_defer_source.py:30 now: '9. SCHEMA_VERSION 11 / HARVESTER_VERSION exec1b1 pins here (the version'
  - P3 CLOSED — tests/test_exec1a_payload_census.py:703 now: '"""E7: the code-state marker is the exec1b1 build; SCHEMA_VERSION is'
  - P4 CLOSED — tests/test_exec1b_io_exec.py:837 now: '"""B8: the code-state marker is the exec1b1 build; SCHEMA_VERSION is'
  - P5 CLOSED — tests/test_request_tombstone.py:176 now: '"""T7/T1 pins: the code-state marker is the exec1b1 build and the'
  - re-sweep  CLEAN — Select-String marker|build|pins here: all remaining hits are pytest-marker vocabulary, behavioral builder prose, the "ZERO candidates" console-marker helper, or the r16 history map (each classified in report §4); extra exec1a/exec1b token sweep leaves only a tmp-file name
FILES_CHANGED:
  - tests/test_exclusion_durability.py — P1 one-line docstring reword (exec1a -> exec1b1)
  - tests/test_defer_source.py — P2 one-line docstring reword (exec1a -> exec1b1)
  - tests/test_exec1a_payload_census.py — P3 one-line docstring reword (EXEC-1B build -> exec1b1 build)
  - tests/test_exec1b_io_exec.py — P4 one-line docstring reword (same)
  - tests/test_request_tombstone.py — P5 one-line docstring reword (same)
  - qa_qc/reports/EXEC-1B-REFINE_iter2_coder.md — this evidence file (new)
DEVIATIONS:
  - Handoff §2 says "four touched files" but §1 names five (P1-P5 in five files); implemented the binding P1-P5 table — flagging the count to the architect.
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
git diff --stat 85b85e3
```

Expected: **1111 passed, 1 skipped** (1103 prior + 8 new); pyflakes 0; sentinel
0/13 exit 0; default 0/13 exit 1; help exit 0; scope = the declared set (handoff
diffs = issue commits); tree_audit PASS; CR = 0; no orphans/temp dirs.

**Architect-observed at dispatch (compare, do not trust):** 1111/1 (161.7 s);
pyflakes 0; sentinel 0/13 exit 0; zero hits for "exec1a marker|exec1a pins|
EXEC-1B build" in the five files; all five P1–P5 lines now carry exec1b1;
CR = 0 in all five.

---

## 5. Firsthand requirements

1. **R1 allowlist:** exactly +time/operator/array (16 members); tkinter OUT +
   decision documented; the three gate-pass tests + the deterministic
   operator/array REAL-harness executions replay green; the conservative arms
   (RC4/RC5: .modules, attribute-form, bare-Name, dunder) byte-identical to the
   EXEC-1B state; the 10 rejection fixtures + no-over-rejection controls green.
2. **R2 suppression:** the three static sites (classifier literal_eval + parse,
   gate parse) wrapped LOCALLY (catch_warnings + simplefilter ignore
   SyntaxWarning; no global filter); the zero-leak tests' NON-VACUITY verified
   (the raw ast primitives DO warn on the same payloads — A/B); verdicts/
   reasons byte-identical pre/post on a payload matrix (compare against the
   base worktree behavior).
3. **The coder's flagged nuance:** the defer-source classifier parametrize flag
   encodes "literal_eval raises SyntaxError before its compile folds the
   constant, so only ast.parse warns" — verify this is Python-pipeline behavior
   (probe it), not a suppression miss.
4. **R3 no behavior change:** the module diff is import/version/allowlist/
   suppression sites ONLY — harness call shape, budget/timeout, stats, census,
   seam, verdict logic untouched (read the diff); invariance pins green
   (surface-sha, taxonomy 11, SCHEMA_VERSION 11).
5. **R4 forced pins:** all 13 minimal literal/prose substitutions; version grep
   clean; no other existing-test edit.
6. **P1–P5:** the five reworded lines true against their assertions; the
   re-sweep yourself (`marker|build|pins here` + exec1a/exec1b token sweep) —
   no present-tense sentence names a stale version; history preserved (r16
   map, TOMB-1/HARDEN parenthetical, migration-step prose).
7. **Falsification:** worktree at `85b85e3` (never git stash): the 8 new tests
   + the allowlist set pin fail for the right reasons (allowlist rejections /
   warning leakage); remove the worktree.
8. **Mutation proofs (≥2, on COPIES under qa_qc/reports/):** remove one
   allowlist addition → its gate test fails; remove one suppression wrapper →
   its zero-leak test fails; honest tree green.
9. **Battery + hygiene:** full suite, pyflakes, sentinel, help, tree_audit, CR
   scan, orphan/temp census.
10. **Truthfulness sweep:** the ENTIRE diff (both iterations) — every comment/
    docstring sentence true (allowlist provenance, tkinter decision,
    suppression comments, the residual-risk text unchanged in substance); no
    probe special-casing; no print().

---

## 6. Verdict rules

FAIL if any R/P item unmet, any behavior change beyond R1/R2, any weakened
test, scope drift, a false doc sentence, EOL broken, orphans, or overclaim.
PASS only when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/EXEC-1B-REFINE_iter1_qa.md` (one report covering both
iterations; skeleton: `handoffs/README.md` §7.6); end it and your chat reply
with the identical block:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (iterations 1-2)
ROLE: QAQC
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: 85b85e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter1_qa.md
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
  R1 .. R7          MET | UNMET — <one-line evidence each>
  P1 .. P5          CLOSED | OPEN — <one-line evidence each>
FIRSTHAND:
  - <item 1..10>    PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES with evidence and an
acceptance-testable required change.
