# EXEC-1B-REFINE iterations 1–2 — QAQC report

## 1. Header

- **Task:** EXEC-1B-REFINE — pilot findings F2 (SyntaxWarning suppression) + F5 (allowlist expansion: time/operator/array); F4 (pair-batching) OUT of scope. Iteration 2: P1–P5 present-tense version-prose rewords.
- **Role:** QAQC (MiniMax M3.1 Flash; coder: Qwen3.8 Flash) — first QAQC pass over iterations 1–2.
- **Mode:** A (repo access) · **Date:** 2026-12-12
- **Base commit:** `85b85e3` · **HEAD at dispatch / at return:** `1a519cc` (issue commits only: `a120f14`, `8dd951d`, `1a519cc`).
- **Tree at return:** 9 modified (module + 8 test files) + 3 untracked (2 coder reports + this QAQC report).
- **Environment:** Python 3.14.6 (MSC v.1944 64 bit), Windows; pytest 8.x.
- **Fences honoured:** no task file modified; no commits; no write to `harvested_datasets/` or `harvester_state.db`; crafted fixtures only; helper scripts in `%TEMP%\opencode\` (outside the repo); mutation copies under `qa_qc/reports/` (removed after the runs); falsification worktree removed; CA repo untouched.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (delivered tree)

```
1111 passed, 1 skipped in 175.60s (0:02:55)
PYTEST_EXIT=0
```

Matches the architect's dispatch observation (1111/1, 161.7 s). Baseline re-measured by me at the base commit in a detached worktree: **1103 passed, 1 skipped in 168.84s** → 1111 − 1103 = **8 new tests**, no prior test lost.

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

### 2.4 `python qa_qc/probe_findings.py` (default; exit code is not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
DEFAULT_EXIT=1
```

### 2.5 `python gemma_dataset_harvester.py --help`

```
usage: gemma_dataset_harvester.py [-h] [--config CONFIG] ...
HELP_EXIT=0
```

### 2.6 `git status --porcelain` (at return, before this report)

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

### 2.7 `git diff --stat 85b85e3`

```
 gemma_dataset_harvester.py                     |  42 +-
 handoffs/EXEC-1B-REFINE_coder_handoff.md       | 192 +++++++
 handoffs/EXEC-1B-REFINE_coder_handoff_iter2.md | 100 ++++
 handoffs/EXEC-1B-REFINE_qaqc_handoff.md        | 766 +++++++++++++++++++++++++
 tests/test_defer_source.py                     |   4 +-
 tests/test_duplicate_report.py                 |   2 +-
 tests/test_exclusion_durability.py             |   4 +-
 tests/test_exec1a_payload_census.py            |   6 +-
 tests/test_exec1b_io_exec.py                   | 120 +++-
 tests/test_remediation_r16.py                  |   2 +-
 tests/test_remediation_r6.py                   |   2 +-
 tests/test_request_tombstone.py                |   6 +-
 12 files changed, 1225 insertions(+), 21 deletions(-)
```

The three `handoffs/` files are the issue commits themselves (committed at `1a519cc`); the **task** diff vs base is the 9 files of §2.6 (167 insertions / 21 deletions) — the exact §4 declared set.

### 2.8 `python qa_qc/tree_audit.py --expect "<9 declared>" --allow-untracked "<2 coder reports + this report>"`

```
=== TREE AUDIT ===
repo: C:\Git\Dataset Harvester

[1] SCOPE
  tracked modified : 9 (expected 9)
  scope: PASS
  untracked        : 2 (all allowed)
  untracked: PASS

[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 875 tracked file(s); the only changes are the 9 declared file(s)
  byte-identity: PASS

[3] EOL (CR = 0 in every modified/untracked text file)
  checked 11 text file(s), 0 binary skipped
  eol: PASS

=== VERDICT ===
TREE AUDIT: PASS
TREE_AUDIT_EXIT=0
```

### 2.9 CR byte scan (every modified tracked file + both coder reports)

```
CR gemma_dataset_harvester.py: CR=0 LF=13229 bytes=645794
CR tests/test_defer_source.py: CR=0 LF=1445 bytes=68068
CR tests/test_duplicate_report.py: CR=0 LF=647 bytes=28680
CR tests/test_exclusion_durability.py: CR=0 LF=573 bytes=25456
CR tests/test_exec1a_payload_census.py: CR=0 LF=716 bytes=31196
CR tests/test_exec1b_io_exec.py: CR=0 LF=1146 bytes=49911
CR tests/test_remediation_r16.py: CR=0 LF=1118 bytes=50049
CR tests/test_remediation_r6.py: CR=0 LF=1143 bytes=51592
CR tests/test_request_tombstone.py: CR=0 LF=578 bytes=26194
CR qa_qc/reports/EXEC-1B-REFINE_iter1_coder.md: CR=0 LF=379 bytes=21009
CR qa_qc/reports/EXEC-1B-REFINE_iter2_coder.md: CR=0 LF=215 bytes=10192
```

### 2.10 Structural diff, base module vs delivered module (AST-level, my own probe)

```
== top-level functions/classes ==
   CHANGED   _io_exec_gate_reason      base_len=6964 new_len=7290
   CHANGED   classify_test_payload     base_len=3697 new_len=4347
   total funcs/classes base=189 new=189 ; differing=2
== top-level assignments ==
   CHANGED   HARVESTER_VERSION
   CHANGED   _IO_EXEC_IMPORT_ALLOWLIST
   total assigns base=114 new=114 ; differing=2
== import statements (module level) ==
   ONLY-NEW  Import(names=[alias(name='warnings')])
   import count base=24 new=25
```

`git diff 85b85e3 -- gemma_dataset_harvester.py` (42 lines) is the same 6 hunks: `import warnings`; the EXEC-1B-REFINE version-history block + `HARVESTER_VERSION`; the classifier `literal_eval` wrapper; the classifier `parse` wrapper; the allowlist comment + 3 members; the gate `parse` wrapper. **No harness call shape, budget, timeout, stats, census, seam, or verdict logic touched.**

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| **R1** (F5 allowlist) | **MET** | Allowlist 13 → **16** members; added **exactly** `{time, operator, array}`; `tkinter` **absent** (measured). Gate-pass ×3 + operator/array REAL-harness executions green in the delivered tree (8/8 refine tests). Conservative arms byte-identical (§4.1). Rejection fixtures (10 `test_gate_rejects_with_zero_execution` params) + RC4/RC5 + no-over-rejection controls green (69/69 in the file). Decision documented in the module comment (module:3178-3186) with pilot provenance + tkinter rationale. |
| **R2** (F2 suppression) | **MET** | Exactly three local sites wrapped: classifier `literal_eval` (module:2938-2940), classifier `parse` (2957-2959), gate `parse` (3418-3420); `catch_warnings()` + `simplefilter("ignore", SyntaxWarning)`. No global filter (3 occurrences in the module, all local; no `warnings.filterwarnings` anywhere). Verdicts/reasons byte-identical pre/post over a 44-case matrix (§4.2): 20/20 classifier verdicts identical; 24 gate reasons with **only the 4 R1-allowlist differences**. Warning leaks over the matrix: base 9 → new 0. Non-vacuity of the zero-leak tests verified A/B (§4.3). Residual at two other static sites → §8 FLAG-1 (outside R2's enumerated scope). |
| **R3** (no behaviour change) | **MET** | AST structural diff: 189/189 functions, 114/114 assignments, 24→25 imports; only the 2 R2 functions and the 2 R1/R4 assignments differ (§2.10). Harness call shape/timeout/budgets/stats/seam/verdict logic byte-identical. Invariance pins green in-suite (surface-sha + taxonomy 11 + `SCHEMA_VERSION == 11`). |
| **R4** (version + forced pins) | **MET** | `HARVESTER_VERSION = "0.9.0-exec1b1"` (module:945). 13 forced pins enumerated by the coder and independently confirmed: 12 version literal/prose lines + 1 allowlist-set pin. All 17 removed test lines are version literals / travelling prose / the set literal — **no assertion weakened or removed** (§5.3). Grep: no untravelled `0.9.0-exec1b` pin left. |
| **R5** (battery) | **MET** | §2.1-§2.9 all green; CR=0 (§2.9); tree_audit PASS; 0 orphans / 0 harness temp dirs (§5.4). |
| **R6** (falsification) | **MET** | Worktree at `85b85e3` (never `git stash`): **9 failed, 60 deselected** — the 8 new ids + the allowlist set pin — for the right reasons (§6). Worktree removed (`Test-Path` → False), `git worktree prune` run. |
| **R7** (documentation) | **MET** | Allowlist comment names the three additions + the tkinter decision + pilot provenance (M5, 2026-12-12, report path); all three suppression sites carry a brief comment; the gate docstring's residual-risk statement is byte-unchanged (zero diff lines in its body) and still true (the allowlist still holds `sys`, the named residual). |
| **P1** | **CLOSED** | `tests/test_exclusion_durability.py:563` = `"""Criterion 7: HARVESTER_VERSION is the exec1b1 marker; SCHEMA_VERSION is` — assertion at :567 `== "0.9.0-exec1b1"` ✓; TOMB-1/HARDEN-1/2 parenthetical (:564-566) kept verbatim ✓. |
| **P2** | **CLOSED** | `tests/test_defer_source.py:30` = `9. SCHEMA_VERSION 11 / HARVESTER_VERSION exec1b1 pins here (the version` — assertion at :320 `== "0.9.0-exec1b1"` ✓; continuation "the schema moved 10 to 11 at TOMB-1" preserved ✓. |
| **P3** | **CLOSED** | `tests/test_exec1a_payload_census.py:703` = `"""E7: the code-state marker is the exec1b1 build; SCHEMA_VERSION is` — assertion at :706 ✓. |
| **P4** | **CLOSED** | `tests/test_exec1b_io_exec.py:837` = `"""B8: the code-state marker is the exec1b1 build; SCHEMA_VERSION is` — assertion at :840 ✓. |
| **P5** | **CLOSED** | `tests/test_request_tombstone.py:176` = `"""T7/T1 pins: the code-state marker is the exec1b1 build and the` — assertion at :178 ✓. |

## 4. Firsthand checks

### 4.1 R1 — allowlist, gate-pass, real-harness executions, conservative arms

Allowlist measured from the AST of both trees:

```
base count=13  ['bisect','collections','decimal','fractions','functools','heapq','itertools','math','random','re','string','sys','typing']
new  count=16  ['array','bisect','collections','decimal','fractions','functools','heapq','itertools','math','operator','random','re','string','sys','time','typing']
added  : ['array', 'operator', 'time']
removed: []
tkinter present in new set: False
exactly {time,operator,array} added: True
```

Gate-pass + real-harness replay (delivered tree, `tests/test_exec1b_io_exec.py -v`):

```
test_refine_allowlist_additions_pass_the_gate[import time\nprint('ok')\n] PASSED
test_refine_allowlist_additions_pass_the_gate[import operator\nprint(operator.add(2, 3))\n] PASSED
test_refine_allowlist_additions_pass_the_gate[import array\nprint(sum(array.array('i', [1, 2])))\n] PASSED
test_refine_operator_program_executes_through_real_harness PASSED
test_refine_array_program_executes_through_real_harness PASSED
test_refine_gate_invalid_escape_leaks_no_syntax_warning PASSED
test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload0-io_pairs-True] PASSED
test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload1-executable_code-False] PASSED
============================= 69 passed in 7.88s =============================
```

The two execution tests are REAL-harness (no spy): `operator.add(2,3)` → pair `""`/`"5"`; `sum(array.array('i',[1,2]))` → pair `""`/`"3"`; `time` is gate-pass only (no sleep anywhere in the file — verified by reading the new tests).

Conservative arms byte-identical to the EXEC-1B state — unified diff of the two changed functions, base vs delivered:

```
=== _io_exec_gate_reason: base_lines=116 new_lines=121 ===
   @@ -63,3 +63,8 @@
        try:
   -        tree = ast.parse(full_code)
   +        # F2 (EXEC-1B-REFINE): static parse only ...
   +        with warnings.catch_warnings():
   +            warnings.simplefilter("ignore", SyntaxWarning)
   +            tree = ast.parse(full_code)
        except _PAYLOAD_PARSE_ERRORS as exc:

=== classify_test_payload: base_lines=86 new_lines=96 ===
   @@ -56,4 +56,12 @@   (literal_eval wrapper + comment)
   @@ -74,3 +82,5 @@   (parse wrapper)
```

Every other line of both functions is identical; `_IO_EXEC_FORBIDDEN_CALLS`, `_IO_EXEC_FORBIDDEN_MODULES` and the `.modules` / attribute-form / bare-Name / dunder arms are unchanged (they did not appear in the assignment/function diff of §2.10). The 10 rejection fixtures + RC4/RC5 + no-over-rejection controls are green in the 69/69 run.

### 4.2 R2 — verdict/reason byte-identity matrix (base worktree vs delivered tree)

44 fixed cases (20 classifier verdicts + 24 gate reasons), same script, same interpreter, both trees:

```
== verdicts: 20 cases, 0 differing ==
   IDENTICAL (byte-for-byte) on all 20 cases
== reasons: 24 cases, 4 differing ==
   DIFF bad_escape_import_time   base='pre-gate: import of time is outside the allowlist'  new=None
   DIFF import_array             base='pre-gate: import of array is outside the allowlist'  new=None
   DIFF import_operator          base='pre-gate: import of operator is outside the allowlist'  new=None
   DIFF import_time              base='pre-gate: import of time is outside the allowlist'  new=None
== SyntaxWarning leak counts ==
   base leaking cases: 5 total warnings: 9
   new  leaking cases: 0 total warnings: 0
```

All 4 differences are the **R1 allowlist expansion**, not the suppression: the suppression alone changed no reason string (the remaining 20 reasons — `os`, `pathlib`, relative import, `exec/eval/open/getattr`, attribute-form, attribute-reference, dunder, `.modules`, bare forbidden Name, bare `os`, syntax error, non-text, `None`, empty, `tkinter` still rejected — are byte-identical, so the conservative posture is provably unchanged).

### 4.3 R2 — non-vacuity of the zero-leak tests (A/B) + the coder's flagged nuance

Raw-primitive probe, Python 3.14.6, `warnings.simplefilter("always")`:

```
literal=False src='x = "\\*"'                      -> outcome=('parsed','Module')        warnings=['SyntaxWarning']
literal=True  src='x = "\\*"'                      -> outcome=('raised','SyntaxError')  warnings=[]
literal=True  src="{'input': 'a\\*', 'output': 'b\\s'}" -> outcome=('value',"{'input': 'a\\\\*', 'output': 'b\\\\s'}") warnings=['SyntaxWarning','SyntaxWarning']
literal=False src="{'input': 'a\\*', 'output': 'b\\s'}" -> outcome=('parsed','Module')   warnings=['SyntaxWarning','SyntaxWarning']
literal=True  src="def test_esc():\n    assert 'a\\*'\n" -> outcome=('raised','SyntaxError') warnings=[]
literal=False src="def test_esc():\n    assert 'a\\*'\n" -> outcome=('parsed','Module') warnings=['SyntaxWarning']
```

- The raw primitives DO warn on the same payloads → the zero-leak tests are **not vacuous** ✓ (the tests' own `_raw_ast_emits_syntax_warning` probe asserts exactly this).
- The coder's flagged nuance is **Python-pipeline behaviour, not a suppression miss**: `ast.literal_eval` parses in *eval* mode, so a `def` source fails with `SyntaxError` at the `def` keyword **before** the string constant is folded → 0 warnings from that primitive; `ast.parse` (module mode) reaches the constant and warns once. The live warning site for that payload class is the classifier `parse` site (module:2957-2959), which IS suppressed, and the test's `warns_via_literal_eval` flag encodes the measured fact ✓. I verified the classifier's parse site is actually reached for that payload (the `executable_code` verdict requires `_test_payload_marker_in_tree(tree)`).
- `ast.literal_eval` keeps the backslash and returns the same value (`'a\\*'`), so the suppression changes noise, never outcomes ✓.

### 4.4 R3 — no behaviour change beyond R1/R2

Structural diff (§2.10) plus the arm diff (§4.1): harness call shape (`_io_exec_run_record` child spawn, `-I -B`, env scrubbing), budget/timeout constants (`EXEC1B_RECORD_BUDGET_SECONDS = 10.0`, `EXEC1B_PAIR_TIMEOUT_SECONDS = 2.0`), stats keys, census wiring, seam routing and verdict logic are byte-identical to the base. F4 (pair-batching) was **not** touched — there is exactly one child per pair, as before.

### 4.5 R4 — forced pins minimal; no other existing-test edit

All 17 removed lines in `tests/` are enumerated in §5.3 (12 version literals/prose + 5 P-prose lines + the allowlist set line, each replaced 1:1 by its `exec1b1` form). The module diff contains exactly one version literal change (`HARVESTER_VERSION`). No test was weakened, skipped, deleted or made vacuous.

### 4.6 P1–P5 — truthfulness + my own re-sweep

Programmatic check of each reworded line against the assertion beneath it:

```
P1 tests/test_exclusion_durability.py:563  token exec1b1: True | pin 0.9.0-exec1b1 | stale tokens: none
P2 tests/test_defer_source.py:30            token exec1b1: True | pin 0.9.0-exec1b1 | stale tokens: none
P3 tests/test_exec1a_payload_census.py:703  token exec1b1: True | pin 0.9.0-exec1b1 | stale tokens: none
P4 tests/test_exec1b_io_exec.py:837         token exec1b1: True | pin 0.9.0-exec1b1 | stale tokens: none
P5 tests/test_request_tombstone.py:176      token exec1b1: True | pin 0.9.0-exec1b1 | stale tokens: none
```

My re-sweep (`Select-String -Path tests\*.py -Pattern "marker|build|pins here"`, 71 hits) found **no present-tense sentence naming a stale version/marker**. Every remaining hit is one of: pytest-marker vocabulary (`conftest.py:53/56/62/66/85/89`, `test_exec1a_payload_census.py:13/240/243/260/261/263/313/316/317`, `test_exec1b_io_exec.py:1127`), behavioural "builder" prose (`test_remediation_p0.py:632/671/685/743` = `build_export_gate_report`, `test_defer_source.py:869`, `test_retire_source.py:184`, …), the "ZERO candidates" console-marker helper (`test_remediation_live4.py:181`), or the r16 version map (`test_remediation_r16.py:1073-1086`, generic + past-tense history, untouched).

Token sweep: `exec1a` survives only in the module's HISTORY comment (module:917), a test-file reference (module:2812) and a tmp-file name (`test_exec1a_payload_census.py:315`); `exec1b` survives only in history comments, the EXEC1B_* constants, the harness temp-dir prefix and the `0.9.0-exec1b1` literals. History preserved: the r16 map, the TOMB-1/HARDEN parenthetical, and the migration-step prose are byte-unchanged ✓.

### 4.7 Falsification at base `85b85e3` (worktree only)

`git worktree add --detach <temp>\wt-exec1brefine-qaqc 85b85e3` → the delivered `tests/test_exec1b_io_exec.py` copied in → `python -m pytest tests/test_exec1b_io_exec.py -k "refine or b3_constants" -q`:

```
9 failed, 60 deselected in 0.83s
FAILED ...::test_b3_constants_are_pinned - Assertion...
FAILED ...::test_refine_allowlist_additions_pass_the_gate[import time...]
FAILED ...::test_refine_allowlist_additions_pass_the_gate[import operator...]
FAILED ...::test_refine_allowlist_additions_pass_the_gate[import array...]
FAILED ...::test_refine_operator_program_executes_through_real_harness
FAILED ...::test_refine_array_program_executes_through_real_harness
FAILED ...::test_refine_gate_invalid_escape_leaks_no_syntax_warning
FAILED ...::test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload0-io_pairs-True]
FAILED ...::test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload1-executable_code-False]
```

Right reasons:

```
assert 'pre-gate: import of time is outside the allowlist' is None
assert 'pre-gate: import of operator is outside the allowlist' is None
assert 'pre-gate: import of array is outside the allowlist' is None
assert (False, ['pre...e allowlist']) == (True, [])      # both real-harness tests
E  AssertionError: assert [<class 'Synt...ntaxWarning'>] == []
E    Left contains 3 more items, first extra item: <class 'SyntaxWarning'>   # gate site
E    Left contains 4 more items, first extra item: <class 'SyntaxWarning'>   # classifier io_pairs
E    Left contains one more item: <class 'SyntaxWarning'>                   # classifier def payload
```

In the F2 arms the `verdict == expected` / `reason == ...` assertions **passed** at base (the failure is at the warning assertion, lines 1120/1145) → the tests isolate leakage, not behaviour. Teardown: `git worktree remove --force` + `worktree prune` → `Test-Path` False. Pre-existing worktrees from earlier cycles were left untouched.

### 4.8 Mutation proofs (≥2, on COPIES under `qa_qc/reports/`, removed afterwards)

Each copy = mutated module + copied test file + copied `tests/conftest.py` under `qa_qc/reports/_mutation_{A,B,C}/`; the real tree was never modified.

```
MUTATION A  (drop "operator" from the allowlist copy)
  2 failed, 6 passed, 61 deselected
  FAILED test_refine_allowlist_additions_pass_the_gate[import operator...]
  FAILED test_refine_operator_program_executes_through_real_harness
  -> assert 'pre-gate: import of operator is outside the allowlist' is None

MUTATION B  (drop the gate-site catch_warnings wrapper)
  1 failed, 7 passed, 61 deselected
  FAILED test_refine_gate_invalid_escape_leaks_no_syntax_warning
  -> Left contains 3 more items, first extra item: <class 'SyntaxWarning'>

MUTATION C  (drop the classifier literal_eval wrapper)
  1 failed, 7 passed, 61 deselected
  FAILED test_refine_classifier_invalid_escape_leaks_no_syntax_warning[payload0-io_pairs-True]
  -> Left contains 2 more items, first extra item: <class 'SyntaxWarning'>

HONEST TREE: the same 8 refine tests -> 8 passed (see §4.1)
```

### 4.9 Battery + hygiene

Full suite §2.1; pyflakes §2.2; sentinel §2.3; default §2.4; help §2.5; scope §2.6-§2.7; tree_audit §2.8; CR §2.9. Orphan/temp census after cleanup: 0 leftover `python.exe` children of my runs, 0 `gemma-exec1b-*` temp dirs under `%TEMP%` and 0 in the repo root; the falsification worktree is gone; the three mutation copy directories are deleted. Live-data fence: `harvested_datasets/` LastWriteTime 2026-12-07, `harvester_state.db` 2026-12-02 — untouched by this task and by my runs.

### 4.10 Truthfulness sweep of the ENTIRE diff (both iterations)

Every added comment/docstring sentence in the module and the changed tests was read against the observed behaviour:

- module:936-941 (version history entry) — TRUE: allowlist gains exactly time/operator/array; tkinter out; three static ast sites suppress locally; no other behaviour change; schema stays 11 and the harness budgets (EXEC1B_*) are unchanged.
- module:3178-3186 (allowlist comment) — TRUE: pilot M5 measured 3×time + 1×operator + 1×array (F5: "5 legitimate programs quarantined for them") and tkinter as the fourth module seen; the conservative posture is unchanged (measured: the 20 other gate reasons are byte-identical to base).
- module:2931-2937 / 2957 / 3415-3417 (suppression comments) — TRUE: a string literal with an invalid escape emits `<unknown>:N SyntaxWarning` from the static analysis, nothing executes, only `SyntaxWarning` is ignored, the local ignore changes no reason text. (Minor mechanism wording nit → FLAG-3.)
- module:924 (EXEC-1B history entry, `0.9.0-exec1b`) — a HISTORY entry in a chronological block, not a present-tense claim; the EXEC-1B-REFINE entry sits directly beneath it. Correct per the standing "history prose stays" rule.
- test file:36-39, :287-292, :1043-1053, :1080-1094 — TRUE (coverage map, exact-set pin, pilot-provenance block, R2 rationale).
- P1–P5 reworded lines — TRUE against the assertions beneath them (§4.6); the surrounding history prose is unchanged.
- No `print()` added to library code (grep of the module diff: 0 hits). No probe special-casing (the new tests use crafted string constants; the module's only `qa_qc/reports` references are pre-existing historical comments plus the new provenance pointer).

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

9 tracked modifications = exactly the §4 declared set (module + exec1b test file + 7 forced-pin test files) + 2 coder reports + this report untracked. The diff vs base contains no other file except the three handoff issue commits (already committed at HEAD). `tree_audit` scope PASS (9/9), byte-identity PASS (875 tracked files, only the 9 declared differ), EOL PASS.

### 5.2 Byte-identity of everything else

`tree_audit` compares every tracked file against HEAD: 875 files checked, the only differences are the 9 declared files. Probes, `categories.yaml`, configs, README, cycle log, `.github`, pyproject, requirements, live/ configs and the CA repo are byte-identical.

### 5.3 Every removed test line (audit of "no weakened test")

```
-9. SCHEMA_VERSION 11 / HARVESTER_VERSION exec1a pins here (the version          (P2 prose)
-    assert sidecar["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-exec1b"
-    assert report["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-exec1b"
-    """Criterion 7: HARVESTER_VERSION is the exec1a marker; SCHEMA_VERSION is    (P1 prose)
-    assert gh.HARVESTER_VERSION == "0.9.0-exec1b"
-- E7  version pins follow the bump (0.9.0-exec1b).
-    """E7: the code-state marker is the EXEC-1B build; SCHEMA_VERSION is        (P3 prose)
-    assert gh.HARVESTER_VERSION == "0.9.0-exec1b"
-- B8  HARVESTER_VERSION == "0.9.0-exec1b".
-         "bisect", "decimal", "fractions", "typing", "random", "sys"}          (allowlist set literal)
-    """B8: the code-state marker is the EXEC-1B build; SCHEMA_VERSION is        (P4 prose)
-    assert gh.HARVESTER_VERSION == "0.9.0-exec1b"
-    assert gh.HARVESTER_VERSION == "0.9.0-exec1b"
-    assert manifest["run"]["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-exec1b"
-T7. HARVESTER_VERSION == "0.9.0-exec1b", SCHEMA_VERSION == 11.
-    """T7/T1 pins: the code-state marker is the EXEC-1B build and the           (P5 prose)
-    assert gh.HARVESTER_VERSION == "0.9.0-exec1b"
=> 17 removed lines, all version literals / travelling prose / the set literal; each replaced 1:1.
```

No assertion removed, no test skipped, no `pytest.skip`/`xfail` added, no expected-value loosened. Baseline re-measured at base: 1103 passed / 1 skipped (unchanged) → the delivered 1111 = 1103 + 8 new.

### 5.4 Coverage added

8 new ids, all in `tests/test_exec1b_io_exec.py`: 3 gate-pass params (`time`/`operator`/`array`), 2 real-harness executions (operator, array), 1 gate zero-leak test (pass + reject arms), 2 classifier zero-leak params (io_pairs via `literal_eval`, executable_code via `parse`).

## 6. Falsification results

Base worktree `85b85e3`: **9 failed, 60 deselected** — the 8 new ids + the allowlist set pin — with the right reasons (allowlist rejections for the F5 arm; `SyntaxWarning` leakage for the F2 arm, with the verdict/reason assertions passing at base). Mutation proofs on copies: A → 2 failures, B → 1 failure, C → 1 failure; honest tree 8/8. Worktree and mutation copies removed; no `git stash` used at any point.

## 7. Failures

None. Every binding criterion (R1–R7) and every prose item (P1–P5) is met and independently verified; no behaviour change beyond R1/R2; no weakened test; no scope drift; no false canonical sentence; EOL clean; no orphans; no overclaim found in the coder reports (the R2 console proof in iter-1 §4.4 is explicitly scoped to the classifier+gate probe, and the residual sites are disclosed in the iter-1 report's open flags).

## 8. Open flags for the next role (auditor)

- **FLAG-1 (highest priority; a real, reproducible residual of F2 — outside R2's enumerated three sites, disclosed by the coder).** The delivered tree still emits `<unknown>:N SyntaxWarning` for invalid-escape payloads through two other static-analysis sites:
  - `_io_exec_parse_pairs` (module:3501) — **inside the io_exec path** (called at module:3539, after the gate passes). Measured on the same payload (element text `{'input': 'a\*', 'output': 'b\s'}`): base `_freshness_io_exec` leaked **7** warnings (classifier 4 + parse_pairs 2 + gate 1); the delivered tree leaks **2**, both from this site (`ast.literal_eval` of the io_pairs element).
  - `_python_deprecation_reasons` (module:3056, the standard python freshness path) and `slice_python_functions` (module:2487, raw-code-file row slicing) leak the same class (2 warnings each) for an invalid-escape `full_code`; these are outside the io_exec flow the pilot exercised (the io_exec verifier replaces the category's strategy; the pilot's io_pairs datasets were not raw-code-file rows).
  Impact: console polish only (no verdict/reason/execution change; identical warning class to F2 itself). It does not explain the pilot's observed `<unknown>:4/5` signature (multi-line `full_code` → the wrapped gate site), which the pilot's io_pairs elements (repr'd dicts → valid escapes) could not have produced via the element re-parse. Recommended follow-up (small, acceptance-testable): wrap the `ast.literal_eval` at module:3501 in the same `catch_warnings()` + `simplefilter("ignore", SyntaxWarning)` block, extend the zero-leak test to the io_pairs path, and state the site list in the module comment. Not counted as a failure because R2's criterion enumerates exactly three sites (all wrapped), the residual is disclosed in the coder report's open flags, and its class is the polish class F2 was born in.
- **FLAG-2 (wording precision, not a failure).** `tests/test_exec1b_io_exec.py:1080-1094` says "every verdict, classification and gate reason is byte-identical before/after"; the R1 allowlist expansion *does* change 4 gate reasons (the three new roots and the compound `bad_escape_import_time` case — measured). The sentence's subject is the suppression, so it is true of the suppression; tightening it to "the suppression changes no verdict/reason" would remove the ambiguity. Likewise module:939-940 ("the static ast.parse / ast.literal_eval calls suppress their SyntaxWarning locally") would be more precise as "the three payload-analysis ast.parse / ast.literal_eval calls".
- **FLAG-3 (mechanism wording).** module:2931-2936 says "the ast primitives compile the text". For `ast.parse` this is loose: on CPython 3.14 the warning is emitted while the parser folds the string constant into the AST (not by the code generator). The observable claims (the warning, the `<unknown>:N` filename, "nothing executes") are TRUE.
- **FLAG-4 (process, already recorded by the architect).** EXEC-1B's literal-only pin sweep missed travelling prose; I re-swept `marker|build|pins here` plus an `exec1a|exec1b` token sweep and the tree is now clean — the standing rule's prose sweep is effective.
- **FLAG-5 (issuer bookkeeping, already adjudicated).** The iter-2 handoff §2 says "four touched files"; the binding P1–P5 table names **five** files. The coder followed the table (five files, five one-line rewords) — correct. The handoff count is the issuer's bug.
- **FLAG-6 (unverified by me).** The claim that production opt-in is now unblocked for the F5 class remains ASSERTED, not executed (pilot-scale behaviour on real corpora is the owner's next decision); F6 (license review) is still open and F4 (pair-batching) stays queued as EXEC-1B-BATCH.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (iterations 1-2)
ROLE: QAQC
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: 85b85e3
HEAD_AT_RETURN: 1a519cc
TREE_AT_RETURN: 9 modified, 3 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter1_qa.md
BATTERY:
  pytest:           PASS 1111 passed, 1 skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   0/13 confirmed, exit 1
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  R1  MET — allowlist 13->16, added exactly {time,operator,array}, tkinter absent + decision documented; 3 gate-pass + 2 real-harness green; conservative arms byte-identical; 69/69 in the exec1b file
  R2  MET — 3 local catch_warnings/simplefilter sites (2938/2957/3418), no global filter; 44-case matrix: 20/20 verdicts identical, only the 4 R1-allowlist reasons differ; leaks 9->0; non-vacuity A/B confirmed; residual at module:3501/3056/2487 = FLAG-1
  R3  MET — AST structural diff: 189/189 funcs, 114/114 assigns, only 2 funcs + 2 assigns + 1 import changed; harness/budget/stats/seam/verdict untouched; F4 not touched
  R4  MET — "0.9.0-exec1b1" module:945; 13 forced pins minimal; 17 removed test lines all version/prose; no assertion weakened; base re-measured 1103/1 -> 1111/1
  R5  MET — battery green; tree_audit PASS (scope 9/9, byte-identity 875 files, EOL 11 files); CR=0; 0 orphans/temp dirs
  R6  MET — worktree @85b85e3: 9 failed (8 new ids + set pin) for allowlist/warning reasons; verdict assertions pass at base; worktree removed
  R7  MET — allowlist comment (additions + tkinter + provenance), 3 suppression comments, gate residual-risk text byte-unchanged
  P1  CLOSED — test_exclusion_durability.py:563 "exec1b1 marker" vs assertion :567 "0.9.0-exec1b1"; TOMB-1/HARDEN parenthetical kept
  P2  CLOSED — test_defer_source.py:30 "exec1b1 pins here" vs assertion :320 "0.9.0-exec1b1"; migration prose kept
  P3  CLOSED — test_exec1a_payload_census.py:703 "the exec1b1 build" vs assertion :706
  P4  CLOSED — test_exec1b_io_exec.py:837 "the exec1b1 build" vs assertion :840
  P5  CLOSED — test_request_tombstone.py:176 "the exec1b1 build" vs assertion :178
FIRSTHAND:
  - 1 R1 allowlist/gate/harness/arms  PASS — 13->16 exactly +{time,operator,array}, tkinter out, 8/8 green, arms byte-identical
  - 2 R2 suppression + non-vacuity    PASS — 3 local sites, 44-case matrix identical except 4 R1 reasons, leaks 9->0, raw primitives warn (A/B)
  - 3 coder nuance (literal_eval)     PASS — eval-mode parse raises SyntaxError before constant folding; only ast.parse warns; not a suppression miss
  - 4 R3 no behaviour change          PASS — AST structural diff + arm diff; invariance pins green
  - 5 R4 forced pins                  PASS — 13 minimal; 17 removed lines all version/prose; no other test edit
  - 6 P1-P5 + re-sweep                PASS — 5 lines true vs their assertions; 71 hits classified; no stale present-tense version claim; history preserved
  - 7 falsification @85b85e3          PASS — 9 failed, right reasons; no git stash; worktree removed
  - 8 mutation proofs (3, on copies)  PASS — A: 2 failed, B: 1 failed, C: 1 failed; honest tree 8/8; copies removed
  - 9 battery + hygiene               PASS — full battery green; tree_audit PASS; CR=0; 0 orphans/temp dirs; live-data fence held
  - 10 truthfulness sweep             PASS — every added comment/docstring true; no print(); no probe special-casing
FLAGS_FOR_AUDITOR:
  - FLAG-1 R2 residual: _io_exec_parse_pairs (module:3501, INSIDE the io_exec path) still leaks <unknown>:N SyntaxWarning for invalid-escape io_pairs elements (base 7 -> delivered 2 on the same payload); module:3056/2487 leak the same class outside the io_exec flow. Console-polish only, no verdict/reason change, disclosed by the coder, outside R2's enumerated three sites. Recommended follow-up: wrap module:3501 + extend the zero-leak test to the io_pairs path.
  - FLAG-2 wording: the test-file R2 comment "every verdict ... byte-identical before/after" and module:939-940 should name the scope (the suppression / the three payload-analysis sites) — the R1 allowlist change does alter 4 gate reasons.
  - FLAG-3 wording: module:2931 "the ast primitives compile the text" is loose for ast.parse (CPython 3.14 warns while folding the constant during AST construction); the observable claims are true.
  - FLAG-4 process: EXEC-1B's literal-only pin sweep missed travelling prose; the standing prose sweep is now effective (re-swept clean).
  - FLAG-5 issuer bug: iter-2 handoff "four touched files" vs the binding five-file P1-P5 table — the coder followed the table (correct).
  - FLAG-6 unverified: production opt-in unblocked for the F5 class — ASSERTED (not executed); F6 license review open; F4 queued as EXEC-1B-BATCH.
UNVERIFIED:
  - "Production opt-in is now unblocked for the F5 class" — ASSERTED (not executed; no pilot-scale run performed).
  - "The pilot console noise was fully explained by those [three] sites" — PARTIALLY CONFIRMED (the pilot's <unknown>:4/5 multi-line signature matches the wrapped sites; the residual element-re-parse signature is <unknown>:1 and was not observed in the pilot).
VERDICT: PASS
=== END RETURN ===
```
