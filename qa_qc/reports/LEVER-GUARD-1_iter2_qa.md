# LEVER-GUARD-1 iteration 2 — QAQC report

## 1. Header

- **Task:** LEVER-GUARD-1 — one-action lever guard; **iteration 2 = L7 re-gate**
  (QAQC iteration-1 FAILURES 1: the "every static ast site" claim was false —
  six sites, two residual production-path leaks, two false sentences, no pin).
  Architect adjudication: **option (a)** — wrap both residual sites and pin the
  claim.
- **Role:** QAQC (MiniMax M3.1 Flash — a different model family from the
  coder, Qwen3.8 Flash) · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Binding inputs read in full:** `handoffs/LEVER-GUARD-1_qaqc_handoff_iter2.md`
  (the gate contract), `handoffs/LEVER-GUARD-1_coder_handoff_iter2.md` (F1
  verbatim, option-(a) adjudication, exact scope), `qa_qc/reports/LEVER-GUARD-1_iter1_qa.md`
  (my own iteration-1 gate, F1, the six-site probe, mutation M3),
  `qa_qc/reports/LEVER-GUARD-1_iter2_coder.md` (the coder's iteration-2 report),
  `handoffs/README.md` §7.6 (report skeleton).
- **BASE_COMMIT:** `84ded81` · **HEAD at return:** `9f4f9c2`
  (`git rev-parse --short HEAD`, observed).
- **Tree at return:** 10 modified (module, README, 8 test files) + 12 untracked
  (iter-1/iter-2 coder reports, iter-2 driver, `tests/test_lever_guard.py`,
  `tests/test_static_ast_sites.py`, my 4 QAQC evidence files incl. this report).
- **Fences honored:** no task file modified by me; no commits; nothing written
  to the checkout's `harvested_datasets/` (entries still dated 12/7/2026) or
  `harvester_state.db` (LastWriteTime 12/2/2026 11:37:28 AM — unchanged from
  my iteration-1 observation); crafted fixtures only, in throw-away temp dirs;
  no new git worktree (mutated module copies live in `TemporaryDirectory` and
  are removed); CA repo untouched; no orphan temp dirs left.
- **Verdict:** **PASS** — FAILURES 1 (L7) is CLOSED. Every acceptance clause
  of F1 is met and reproduced firsthand; the accepted iteration-1 guard work
  is untouched; the battery, scope, byte-identity and EOL are clean. Four
  non-blocking observations are handed to the auditor (§8).

---

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q`

```
1239 passed, 1 skipped in 169.42s (0:02:49)
PYTEST_EXIT=0
```

Matches the architect-observed 1239/1 and the coder's claimed count
(1235 prior + 4 new). Reconciliation observed by me: the new file
`tests/test_static_ast_sites.py` collects **4** tests; the suite is green with
the **1** pre-existing environmental skip.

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

Default mode (not a gate): `0/13 suspected defects confirmed.`, exit **1** —
the inverted pre-remediation assertion, as at iteration 1.

### 2.4 `python gemma_dataset_harvester.py --help`

```
HELP_EXIT=0   (251 lines rendered)
```

(The guard's lever help strings and the harvest-knob help strings render
unchanged from iteration 1.)

### 2.5 `git status --porcelain` (final)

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
?? qa_qc/reports/LEVER-GUARD-1_iter1_qa.md
?? qa_qc/reports/LEVER-GUARD-1_iter2_coder.md
?? qa_qc/reports/lg1_iter2_mutation_proof.py
?? qa_qc/reports/lg1_iter2_qa_behavior.py
?? qa_qc/reports/lg1_iter2_qa_verify.py
?? qa_qc/reports/lg1_probe_lever_matrix.py
?? qa_qc/reports/lg1_probe_preserve_list.py
?? qa_qc/reports/lg1_probe_static_ast_sites.py
?? qa_qc/reports/LEVER-GUARD-1_iter2_qa.md
?? tests/test_lever_guard.py
?? tests/test_static_ast_sites.py
```

10 tracked modified = the declared set; every untracked file is either a
declared task artifact or a QAQC evidence file under `qa_qc/reports/`
(counted before this report landed: 11; with it: 12).

### 2.6 `git diff --stat 84ded81` (scope arithmetic)

```
 README.md                           | 18 +++++++++++
 gemma_dataset_harvester.py          | 347 ++++++++++++++++++++++++----
 tests/test_defer_source.py          |  4 +--
 tests/test_duplicate_report.py      | 16 +++++++---
 tests/test_exclusion_durability.py  |  4 +--
 tests/test_exec1a_payload_census.py |  6 ++--
 tests/test_exec1b_io_exec.py        | 62 ++++++++++++++++++++++++++++++++-----
 tests/test_remediation_r16.py       |  2 +-
 tests/test_remediation_r6.py        |  2 +-
 tests/test_request_tombstone.py     |  6 +--
 9 files changed, 96 insertions(+), 24 deletions(-)
```

My iteration-1 recorded stats (report §2.7, diff vs `95430cf` — the same blob
content as `84ded81` for these files) were: README 18, module **324**,
defer_source 4, duplicate_report 16, exclusion_durability 4, exec1a 6,
exec1b **57**, r16 2, r6 2, tombstone 6. Every per-file number is identical
except the two files iteration 2 was allowed to touch, and the deltas are
**exactly** accounted for (module 324→347 = +23 = annotation +4, site-5 hunk
+10, site-6 hunk +9; exec1b 57→62 = +5 = the comment reword).

### 2.7 Module diff hunk map vs base (18 hunks = 16 iteration-1 + 2 new)

```
@@ -939,10 +939,26 @@   LEVER-GUARD-1 version annotation   (iter-1 hunk, +4 lines: the reworded sentence)
@@ -2484,7 +2500,15 @@  slice_python_functions              (NEW — iter-2 site 5)
@@ -2928,12 +2952,15 @@ classify_test_payload               (iter-1 — FLAG-3 comment)
@@ -3053,7 +3080,14 @@  _python_deprecation_reasons        (NEW — iter-2 site 6)
@@ -3498,7 +3532,14 @@  _io_exec_parse_pairs               (iter-1 — FLAG-1 site 4)
@@ -10187,6 +10228,204 @@ the guard section                  (iter-1)
@@ -12452,6 +12691,23 @@ run() docstring                    (iter-1)
@@ -12464,21 +12720,25 @@ --workers / --timeout             (iter-1)
@@ -12489,7 +12749,9 @@  --recover help                     (iter-1)
@@ -12534,7 +12796,9 @@  --open-request help                (iter-1)
@@ -12547,7 +12811,8 @@  --clear-request help               (iter-1)
@@ -12589,7 +12854,9 @@  --duplicate-report help            (iter-1)
@@ -12598,10 +12865,13 @@ --duplicate-threshold help        (iter-1)
@@ -12674,7 +12944,8 @@  --retire-source help               (iter-1)
@@ -12717,7 +12988,9 @@  --defer-source help                (iter-1)
@@ -12797,6 +13070,14 @@ guard call site                   (iter-1)
@@ -12994,16 +13275,12 @@ kaggle subsumption                (iter-1)
@@ -13011,16 +13288,12 @@ discovery subsumption             (iter-1)
```

All 16 iteration-1 hunks carry the **same old ranges and the same line counts**
as recorded in my iteration-1 report §2.10, with the new-side offsets shifted
by exactly the constant +19 (4 annotation + 8 site-5 + 7 site-6) — i.e. the
iteration-1 content of those hunks is unchanged and the delta is confined to
the two new site hunks plus the annotation sentence.

### 2.8 `python qa_qc/tree_audit.py` (scope / byte-identity / EOL)

```
[1] SCOPE
  tracked modified : 10 (expected 10)          scope: PASS
  untracked        : 12 (all allowed)          untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 884 tracked file(s); the only changes are the 10 declared file(s)
                                               byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 22 text file(s), 0 binary skipped    eol: PASS
=== VERDICT ===  TREE AUDIT: PASS      TREE_AUDIT_EXIT=0
```

(Run twice: before this report and the two QAQC probe scripts landed —
"untracked: 10 … checked 20 text file(s)" — and after, as quoted above.
Both PASS.)

(The coder reported 883 tracked files — they ran against HEAD `e67d0f2`; the
QAQC-handoff-issue commit `9f4f9c2` added one tracked handoff file → 884.)

### 2.9 CR byte-scan (independent of tree_audit)

```
CR README.md: 0 · CR gemma_dataset_harvester.py: 0 · CR tests/test_defer_source.py: 0
CR tests/test_duplicate_report.py: 0 · CR tests/test_exclusion_durability.py: 0
CR tests/test_exec1a_payload_census.py: 0 · CR tests/test_exec1b_io_exec.py: 0
CR tests/test_remediation_r16.py: 0 · CR tests/test_remediation_r6.py: 0
CR tests/test_request_tombstone.py: 0 · CR tests/test_lever_guard.py: 0
CR tests/test_static_ast_sites.py: 0 · CR qa_qc/reports/LEVER-GUARD-1_iter1_coder.md: 0
CR qa_qc/reports/LEVER-GUARD-1_iter2_coder.md: 0 · CR qa_qc/reports/lg1_iter2_mutation_proof.py: 0
CR qa_qc/reports/LEVER-GUARD-1_iter1_qa.md: 0 · CR qa_qc/reports/lg1_probe_lever_matrix.py: 0
CR qa_qc/reports/lg1_probe_preserve_list.py: 0 · CR qa_qc/reports/lg1_probe_static_ast_sites.py: 0
CR qa_qc/reports/lg1_iter2_qa_verify.py: 0 · CR qa_qc/reports/lg1_iter2_qa_behavior.py: 0
CR qa_qc/reports/LEVER-GUARD-1_iter2_qa.md: 0
TOTAL_CR 0
```

### 2.10 Orphan / temp census (after all my runs)

```
%TEMP% dirs matching  lg1* | gemma-exec1b* | iter2-mut* | qa_l6* | qa_beh*  -> 0
repo temp dirs created by this session -> 0
git worktree list -> unchanged (only the pre-existing earlier-task worktrees)
```

### 2.11 File mtimes (independent evidence of the iteration-2 touch set)

```
README.md                          12/12/2026 11:42:12 AM   <- iteration-1 delivery
tests/test_defer_source.py          12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_duplicate_report.py      12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_exclusion_durability.py  12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_exec1a_payload_census.py 12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_remediation_r16.py       12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_remediation_r6.py        12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_request_tombstone.py     12/12/2026 11:35:12 AM   <- iteration-1 delivery
tests/test_lever_guard.py           12/12/2026 11:37:58 AM   <- iteration-1 delivery (untouched)
gemma_dataset_harvester.py          12/12/2026 12:19:04 PM   <- ITERATION 2
tests/test_exec1b_io_exec.py        12/12/2026 12:19:16 PM   <- ITERATION 2
tests/test_static_ast_sites.py      12/12/2026 12:23:52 PM   <- ITERATION 2 (new)
qa_qc/reports/lg1_iter2_mutation_proof.py 12/12/2026 12:23:25 PM  <- iteration 2 (new)
qa_qc/reports/LEVER-GUARD-1_iter2_coder.md 12/12/2026 12:32:19 PM <- iteration 2 (new)
```

Only the three declared files carry an iteration-2 timestamp; my three
iteration-1 artifacts (probes 12:01–12:11, report 12:12) are untouched.

---

## 3. Per-criterion table (iteration-2 scope)

| # | criterion | verdict | evidence |
|---|---|---|---|
| **2.1** | wrap site 5 (`slice_python_functions`) | MET | module:2509-2511 — `with warnings.catch_warnings():` / `warnings.simplefilter("ignore", SyntaxWarning)` / `tree = ast.parse(source_code)`, inside the pre-existing `try:`; `except SyntaxError: return []` byte-identical to base (verified, §4.1) |
| **2.1** | wrap site 6 (`_python_deprecation_reasons`) | MET | module:3088-3090 — same idiom; `except SyntaxError as exc: return [f"SyntaxError: {exc}"]` byte-identical to base (§4.1) |
| **2.2** | zero-leak at both + behavior unchanged + non-vacuity | MET | my own behavior-equality probe: every return value identical to the reconstructed iteration-1 state across 12 cases, warnings 2→0 (§4.3); the new tests assert the exact values + the "error"-filter equality |
| **2.3** | claim PINNED (structural + behavioral), M3-class escape closed | MET | my own mutations on copies: unwrap site 5 → its zero-leak test + both pins FAIL, site-6 test PASS; unwrap site 6 → mirror; gutted simplefilter → behavioral pins FAIL; a future 7th site → structural pin FAIL; honest tree 4/4 PASS (§4.4) |
| **2.4** | claim sentences verified / reworded | MET | clause-by-clause audit of module:942-961, module:939-941 and test comment 1155-1165 (§4.2) — every clause TRUE; the two false sentences are gone (grep + probe) |
| **2.5** | correction of the iteration-1 report overclaim | MET | append-only CORRECTION note in `qa_qc/reports/LEVER-GUARD-1_iter2_coder.md` §8 (lines 221-236); the iteration-1 report is NOT rewritten (mtime 12:12:50 PM, untouched) |
| **2.6** | nothing else | MET | §2.6/§2.7/§2.11: module +23 changed lines (all attributable to the two wraps + the annotation), exec1b +5 (comment only), 8 other files and README untouched, version unchanged, no new pins, byte-identity PASS over 884 tracked files |

---

## 4. Firsthand checks

### 4.1 Item 1 — F1 closure: both sites wrapped, same idiom, arms byte-identical

**The two wraps** (`gemma_dataset_harvester.py`):

```
2502:    try:
2509:        with warnings.catch_warnings():
2510:            warnings.simplefilter("ignore", SyntaxWarning)
2511:            tree = ast.parse(source_code)
2512:    except SyntaxError:
2513:        return []

3082:    try:
3088:        with warnings.catch_warnings():
3089:            warnings.simplefilter("ignore", SyntaxWarning)
3090:            tree = ast.parse(full_code)
3091:    except SyntaxError as exc:
3092:        return [f"SyntaxError: {exc}"]
```

Diff hunks (base → delivered), showing the parse statement and the `except`
arms are **context lines** (unchanged), only the comment + `with` block added:

```
@@ -2484,7 +2500,15 @@ def slice_python_functions(...)
     try:
-        tree = ast.parse(source_code)
+        # F2 site 5 (LEVER-GUARD-1 iter-2, owner option (a)): ...
+        with warnings.catch_warnings():
+            warnings.simplefilter("ignore", SyntaxWarning)
+            tree = ast.parse(source_code)
     except SyntaxError:
         return []

@@ -3053,7 +3080,14 @@ def _python_deprecation_reasons(...)
     try:
-        tree = ast.parse(full_code)
+        # F2 site 6 (LEVER-GUARD-1 iter-2, owner option (a)): as site 5 — ...
+        with warnings.catch_warnings():
+            warnings.simplefilter("ignore", SyntaxWarning)
+            tree = ast.parse(full_code)
     except SyntaxError as exc:
         return [f"SyntaxError: {exc}"]
```

**My own AST census** (`qa_qc/reports/lg1_iter2_qa_verify.py`, my code — not the
delivered test's):

```
module: 2511  slice_python_functions       ast.parse(source_code)     with=True simplefilter=['ignore']
module: 2967  classify_test_payload        ast.literal_eval(text)     with=True simplefilter=['ignore']
module: 2986  classify_test_payload        ast.parse(text)            with=True simplefilter=['ignore']
module: 3090  _python_deprecation_reasons  ast.parse(full_code)       with=True simplefilter=['ignore']
module: 3454  _io_exec_gate_reason         ast.parse(full_code)       with=True simplefilter=['ignore']
module: 3542  _io_exec_parse_pairs         ast.literal_eval(text)     with=True simplefilter=['ignore']
  OK   census has exactly 6 static ast calls (observed 6)
  OK   every static ast call sits inside a warnings.catch_warnings() span
  OK   every static ast call's enclosing block carries simplefilter('ignore', SyntaxWarning)
  census by function: {'_io_exec_gate_reason': 1, '_io_exec_parse_pairs': 1,
                        '_python_deprecation_reasons': 1, 'classify_test_payload': 2,
                        'slice_python_functions': 1}
```

The module contains exactly **six** `with warnings.catch_warnings():` blocks
(lines 2509, 2965, 2984, 3088, 3452, 3540) and exactly six
`warnings.simplefilter("ignore", SyntaxWarning)` lines; the base commit
`84ded81` has **three** (the "REFINE trio" the annotation names) — so the
iteration-2 wraps bring the total from 3 (+1 at iteration 1 = 4) to 6, and the
census is exact.

**My six-site probe re-run** (`qa_qc/reports/lg1_probe_static_ast_sites.py`,
my own iteration-1 probe, unchanged):

```
STATIC AST SITES (module lines):
  module:2511: tree = ast.parse(source_code)
  module:2967: literal = ast.literal_eval(text)
  module:2986: tree = ast.parse(text)
  module:3090: tree = ast.parse(full_code)
  module:3454: tree = ast.parse(full_code)
  module:3542: literal = ast.literal_eval(text)
LEAK MEASUREMENT (SyntaxWarning count per call):
  site1 classify_test_payload literal_eval: warnings=0
  site2 classify_test_payload ast.parse:     warnings=0
  site3 io_exec gate ast.parse:              warnings=0
  site4 _io_exec_parse_pairs literal_eval:   warnings=0
  RESIDUAL _python_deprecation_reasons (ast.parse): warnings=0
  RESIDUAL slice_python_functions (ast.parse):  warnings=0
TOTAL_WARNINGS=0
RAW ast.parse(invalid-escape) warnings=1 (category=SyntaxWarning)
HEADER CLAIM CHECK:
  claim present at module header: True
  coder's added sentence 'the claim above holds for every static site': False
  test-comment sentence 'makes the claim true for EVERY static site': False
  UNSUPPRESSED static ast sites (no catch_warnings within 6 lines above):   <- EMPTY
```

**Except-arms byte-identity + reconstruction fidelity** (my verify script,
against the base blob `git show 84ded81:gemma_dataset_harvester.py`):

```
  OK   base 84ded81 slice_python_functions() contains the UNWRAPPED parse line (so iter-1 == base at that site)
  OK   base 84ded81 _python_deprecation_reasons() contains the UNWRAPPED parse line (so iter-1 == base at that site)
  OK   wrap block present exactly once (drift guard)   [x2]
  OK   reconstructed iter-1 slice_python_functions() is BYTE-IDENTICAL to base 84ded81
  OK   reconstructed iter-1 _python_deprecation_reasons() is BYTE-IDENTICAL to base 84ded81
  OK   slice_python_functions(): except-SyntaxError arm lines byte-identical to base (['    except SyntaxError:'])
  OK   slice_python_functions(): the ast.parse statement text is unchanged (indent only)
  OK   _python_deprecation_reasons(): except-SyntaxError arm lines byte-identical to base
       (['    except SyntaxError as exc:', '        return [f"SyntaxError: {exc}"]'])
  OK   _python_deprecation_reasons(): the ast.parse statement text is unchanged (indent only)
```

**Claim sentences, clause by clause** (every clause checked against observed
code, not against the coder's prose):

*Header claim, module:939-941* — "the static ast.parse / ast.literal_eval calls
suppress their SyntaxWarning locally (console noise only, zero verdict change)":
**TRUE now** — 6/6 sites carry the local ignore (census above), 0 warnings
measured (probe), zero verdict change proven by my behavior-equality probe
(§4.3). The sentence was FALSE at iteration 1 and is TRUE at iteration 2.

*Annotation, module:949-957* (the reworded sentence):

| clause | true? | evidence |
|---|---|---|
| "the unsuppressed static ast sites are wrapped in the same local catch_warnings/SyntaxWarning-ignore idiom as the REFINE trio" | TRUE | 6/6 census; base has exactly 3 catch_warnings blocks (= the REFINE trio) |
| "_io_exec_parse_pairs' re-parse (iteration 1)" | TRUE | site 4 at module:3540, wrapped at iteration 1 |
| "the production-path parses slice_python_functions and _python_deprecation_reasons (iteration 2)" | TRUE | module:2511 / 3090 — both production paths (raw-code slicing, python freshness) |
| "so the claim above holds for ALL SIX static sites" | TRUE | census = 6, all suppressed; probe TOTAL_WARNINGS=0 |
| "pinned by tests/test_static_ast_sites.py" | TRUE | file exists, 4 tests; my mutations break both pins (§4.4) |
| "The F2 comment wording is precise." | TRUE | module:2943-2951 (FLAG-3 wording, unchanged since iteration 1) |
| "No other behavior change; schema stays 11." | TRUE | behavior-equality probe: every return value identical; `SCHEMA_VERSION` untouched |

*Test comment, tests/test_exec1b_io_exec.py:1155-1165*:

| clause | true? | evidence |
|---|---|---|
| "the FOURTH static site — _io_exec_parse_pairs" | TRUE | site 4 under the numbering used in the new test file's docstring (classify literal_eval 1, classify parse 2, gate 3, parse_pairs 4) — see §8 flag |
| "EXEC-1B-REFINE left _io_exec_parse_pairs' ast.literal_eval unwrapped" | TRUE | base `84ded81` has only 3 catch_warnings blocks; site 4 unwrapped there |
| "the module header claim read as if every static site suppressed locally" | TRUE | historical defect, my iteration-1 F1 |
| "QAQC iter-1 F1 found sites 5/6 unwrapped too, closed at iteration 2" | TRUE | my iteration-1 evidence: module 2499 / 3071, TOTAL_WARNINGS=2 |
| "The wrap below covers site 4; TOGETHER WITH the iter-2 production-site wraps … it makes the header claim true for all SIX static sites — pinned by tests/test_static_ast_sites.py." | TRUE | census + probe + pins (§4.4) |
| "These tests reach the site directly AND through _freshness_io_exec/_io_exec_run_record, pinning zero leaks AND an unchanged verdict/pairs value." | TRUE | the two iteration-1 FLAG-1 tests (lines 1168 and 1189) do exactly that; their bodies are unchanged |

Repo-wide sweep for the two false sentences:

```
Select-String gemma_dataset_harvester.py, tests/*.py -Pattern "every static site|EVERY static site|FOURTH static|holds for every static"
  test_exec1b_io_exec.py:1155: # ===== LEVER-GUARD-1 (FLAG-1): the FOURTH static site - _io_exec_parse_pairs =====
  test_exec1b_io_exec.py:1157: # FLAG-1: the module header claim read as if every static site suppressed
```

Both remaining hits are true statements (a site-specific label, and a
historical description of the defect). The two false sentences
("the claim above holds for every static site", "makes the claim true for
EVERY static site") are **gone** — confirmed independently by the probe's own
text checks (§2.11 of the probe output above).

### 4.2 Item 2 — zero-leak + behavior, per-site tests reach both sites

The new file `tests/test_static_ast_sites.py` (4 tests, crafted sources only):

* `test_iter2_slice_python_functions_zero_leak` — calls
  `gh.slice_python_functions(BAD_SOURCE)` under `catch_warnings(record=True)`
  → asserts **0** SyntaxWarnings; asserts `len(recs) == 1`, the header starts
  `"def greet(name):"`, the source text `"greeting = 'b\\s'"` survives, the
  same records come back under an `"error"` SyntaxWarning filter, and the
  unparseable source still slices to `[]`.
* `test_iter2_python_deprecation_reasons_zero_leak` — calls
  `gh._python_deprecation_reasons(BAD_SOURCE)` → **0** SyntaxWarnings;
  `reasons == []`; identical under the `"error"` filter; the detection path
  still fires (`["Deprecated API pattern: np.bool at line 2"]`); the
  SyntaxError branch still returns one `"SyntaxError…"` reason.
* Non-vacuity: `_raw_primitive_warns()` asserts the raw `ast.parse` primitive
  emits ≥ 1 SyntaxWarning **in this interpreter** (Python 3.14.6) before the
  module-path zero is asserted. My probe independently measures
  `RAW ast.parse(invalid-escape) warnings=1`.
* No `skip` / `xfail` / `pytest.mark` anywhere in the new file (grep: empty).

**Behavior equality (my own probe, `qa_qc/reports/lg1_iter2_qa_behavior.py`)** —
the current module vs the reconstructed iteration-1 module, same inputs, values
compared:

```
  slice/invalid-escape     value_equal=True  warnings cur=0 iter1=2
  slice/valid+decorator    value_equal=True  warnings cur=0 iter1=0
  slice/syntax-error       value_equal=True  warnings cur=0 iter1=0
  slice/async-def          value_equal=True  warnings cur=0 iter1=0
  slice/empty              value_equal=True  warnings cur=0 iter1=0
  deprec/invalid-escape    value_equal=True  warnings cur=0 iter1=2
  deprec/np-bool           value_equal=True  warnings cur=0 iter1=0
  deprec/syntax-error      value_equal=True  warnings cur=0 iter1=0
  deprec/clean             value_equal=True  warnings cur=0 iter1=0
  classify/invalid-escape  value_equal=True  warnings cur=0 iter1=0
  gate/invalid-escape      value_equal=True  warnings cur=0 iter1=0
  pairs/invalid-escape     value_equal=True  warnings cur=0 iter1=0
RESULT: PASS — every return value is identical
```

Suppression only: every return value is byte-identical to the pre-wrap state;
only the console SyntaxWarnings disappear (2 → 0).

### 4.3 Item 3 — the claim is PINNED; the M3-class escape is closed

My own mutation battery (`qa_qc/reports/lg1_iter2_qa_verify.py`; mutated
module **copies** in a `TemporaryDirectory`, the checkout never modified):

```
-- A: reconstructed iter-1 state (both sites unwrapped)
   test_all_six_static_sites_zero_total_leaks: FAIL | TOTAL_WARNINGS=4 across the six static ast sites
   test_every_static_ast_site_is_locally_suppressed: FAIL | UNSUPPRESSED static ast sites:
        ['slice_python_functions@module:2503', '_python_deprecation_reasons@module:3075']
   test_iter2_python_deprecation_reasons_zero_leak: FAIL | _python_deprecation_reasons leaked 2 SyntaxWarnings
   test_iter2_slice_python_functions_zero_leak: FAIL | slice_python_functions leaked 2 SyntaxWarnings
-- B: site 5 (slice_python_functions) unwrapped
   test_all_six_static_sites_zero_total_leaks: FAIL | TOTAL_WARNINGS=2 …
   test_every_static_ast_site_is_locally_suppressed: FAIL | UNSUPPRESSED … ['slice_python_functions@module:2503']
   test_iter2_python_deprecation_reasons_zero_leak: PASS
   test_iter2_slice_python_functions_zero_leak: FAIL | slice_python_functions leaked 2 SyntaxWarnings
-- C: site 6 (_python_deprecation_reasons) unwrapped
   test_all_six_static_sites_zero_total_leaks: FAIL | TOTAL_WARNINGS=2 …
   test_every_static_ast_site_is_locally_suppressed: FAIL | UNSUPPRESSED … ['_python_deprecation_reasons@module:3083']
   test_iter2_slice_python_functions_zero_leak: PASS
   test_iter2_python_deprecation_reasons_zero_leak: FAIL | _python_deprecation_reasons leaked 2 SyntaxWarnings
-- D: site 5 with-block kept, simplefilter removed
   test_all_six_static_sites_zero_total_leaks: FAIL | TOTAL_WARNINGS=2 …
   test_every_static_ast_site_is_locally_suppressed: PASS      <- see flag F-A
   test_iter2_slice_python_functions_zero_leak: FAIL | slice_python_functions leaked 2 SyntaxWarnings
-- E: a future 7th static ast site injected
   test_every_static_ast_site_is_locally_suppressed: FAIL | census {… '_qaqc_injected_future_site': 1 …}
   test_all_six_static_sites_zero_total_leaks: PASS            <- see flag F-A
-- F: honest (unmutated) module copy
   4/4 PASS
```

Reading:
* **B / C** — unwrapping *any one* site fails that site's zero-leak test **and
  both** claim pins, while the other site's test stays green (per-site
  sensitivity). The iteration-1 M3 escape ("193/193 green, the claim pinned by
  no test") is **closed**: the claim is now pinned structurally and
  behaviorally, and an unwrap of either site turns the suite red.
* **D** — a *gutted* suppression (with-block kept, ignore filter removed) is
  still caught by the behavioral pins (leak detected) — the "error"-filter
  equality proof and the recorded-filter zero-count both fire.
* **E** — a **future** unsuppressed static site fails the structural census pin
  (exact 6-call / 5-function census).
* **F** — the honest tree is green (4/4).

Filter semantics (why D is detectable): the outer `always` filter survives a
nested `catch_warnings()` — measured 1 warning recorded — so a missing
`simplefilter` really does leak into the test.

The coder's own driver (`qa_qc/reports/lg1_iter2_mutation_proof.py`) reproduces
the same verdicts when I run it (Scenario A 4 FAIL, Scenario B 3 FAIL + 1 PASS,
Scenario C 4/4 PASS, `MUTATION_PROOF: PASS`, exit 0).

### 4.4 Item 4 — no regression, minimal scope

* **Module delta vs base** = my iteration-1 delivery **plus exactly** the two
  site wraps (+ their comments) and the reworded annotation sentence:
  18 hunks = 16 iteration-1 hunks (same old ranges, same counts, new-side
  offsets shifted by a constant +19) + 2 new hunks; changed-line count
  324 → 347 = +23 = annotation +4, site-5 hunk +10, site-6 hunk +9 (§2.6/§2.7).
* **Test delta** = `tests/test_exec1b_io_exec.py` 57 → 62 (+5) — the FLAG-1
  section **comment** reword only; the two iteration-1 FLAG-1 test bodies
  (direct + `_freshness_io_exec`→`_io_exec_run_record`) are unchanged, and no
  assertion was touched.
* **Untouched files** — README.md (18), defer_source (4), duplicate_report
  (16), exclusion_durability (4), exec1a_payload_census (6), remediation_r16
  (2), remediation_r6 (2), request_tombstone (6): per-file diff stats identical
  to my iteration-1 record; mtimes still 11:35–11:42 AM; `tree_audit`
  byte-identity over **884** tracked files shows only the 10 declared files
  differ. The guard, the consumption map, the L5 adjudicated update, FLAG-2/3,
  the 16 forced pins and the README are therefore **byte-identical to the
  accepted iteration-1 delivery**.
* **Version unchanged:** `HARVESTER_VERSION = "0.9.0-guard1"` (module:961);
  no bump; the new test file contains **no** version token at all
  (`0.9.0|exec1b1|guard1|HARVESTER_VERSION` → no hits) ⇒ no new forced pins.
* **Guard still green — my own iteration-1 probes re-run:**
  * multi-action matrix (`qa_qc/reports/lg1_probe_lever_matrix.py`): all 12
    multi-action combinations (incl. the 3 auditor probes) → rc **1**, one
    bounded single-line message naming the conflicting flags, `created=[]`
    (no DB, no `.lock`, no output tree); 6 harvest-knob forms refuse
    ("--workers is a harvest-mode flag; it cannot be combined with the action
    lever …"); 13 dead-modifier forms refuse ("… is not consumed by …");
    the defer+bare carve-out message and the PATH-without-defer guard are
    unchanged.
  * preserve-list probe (`qa_qc/reports/lg1_probe_preserve_list.py`):
    **PASSED 24/24** — 12 execution legs (rc 0 / documented rc 3, incl.
    list-requests lock-free) and 12 refusal legs (rc 1, original message and
    order preserved, nothing created).
  * L6 dual shape re-verified by hand with a complete crafted config:
    `--defer-source org/x --defer-note n --deferred-by b --duplicate-report rep.json`
    reaches `_load_defer_duplicate_profile` (module:11527, "cannot read
    rep.json") ⇒ the PATH is an **input**, not a second action; and
    `--duplicate-report rep.json` alone is still refused by the pre-existing
    PATH guard before the config read.

### 4.5 Item 5 — FLAG-2 comment (accepted as-is)

`tests/test_exec1b_io_exec.py:1082-1092`:

```
# The suppression wraps ONLY the named static calls (the four local
# catch_warnings sites: the classifier's literal_eval and parse, the gate's
# parse, and — since LEVER-GUARD-1 FLAG-1 — _io_exec_parse_pairs'
# literal_eval); AT THOSE SITES every verdict, classification and gate
# reason is byte-identical before/after — the warning never changed outcomes
# (literal_eval keeps the backslash and returns the same value; parse
# succeeds either way). Scope note: this claim is about the SUPPRESSION
# only — R1's (F5) import-allowlist expansion is a deliberate behavior
# change and alters 4 gate reasons …
```

**Confirmed TRUE as written**, per the architect's adjudication: it enumerates
the four payload-analysis sites **by name** and scopes its byte-identity claim
to "AT THOSE SITES"; it makes **no** whole-module count claim. The four named
sites are indeed suppression-wrapped (census, §4.1). Not a failure
(observation F-B in §8).

### 4.6 Item 6 — falsification at the reconstructed iteration-1 state

The iteration-1 delivery was never committed (dirty-tree protocol), so the
"iteration-1 state" is a **reconstructed module copy**. I verified the
reconstruction is **faithful** by an independent route — not by trusting the
coder's driver:

1. `git show 84ded81:gemma_dataset_harvester.py` shows the two functions
   **unwrapped** at base (the iteration-1 delivery never touched them), so the
   base == the iteration-1 state at those two sites;
2. my reconstruction (current module with the two wrap blocks reverted, each
   asserted to occur **exactly once** — a wrap-drift guard) produces the two
   functions **byte-identical to the base blob** (§4.1 output);
3. therefore the reconstruction is exactly the iteration-1 state at the two
   sites, and the falsification below is against the right baseline.

The coder's driver asserts the same thing before reverting
(`assert src.count(wrapped) == 1, "wrap block drift"`) — the architect's
"verify the reconstruction is faithful" condition is met.

Falsification (my own driver, scenario A): **all four new tests FAIL** at the
reconstructed iteration-1 state, each for the right reason — leak counts
(2 SyntaxWarnings per production site), the census message
(`UNSUPPRESSED static ast sites: ['slice_python_functions@module:2503',
'_python_deprecation_reasons@module:3075']`) and the total-leak message
(`TOTAL_WARNINGS=4`). No setup errors, no collection errors.

### 4.7 Item 7 — battery, hygiene, truthfulness of the iteration-2 diff

* Battery: §2.1–§2.5 — pytest 1239/1 exit 0, pyflakes 0 findings, sentinel
  0/13 exit 0, `--help` exit 0, `git status` clean-shaped, tree_audit PASS,
  CR = 0, orphan census 0.
* The iteration-2 module diff contains **no** `print(`, no bare `except:`,
  no `pass`, no `TODO`, no `breakpoint` in any added line (grep over `^+`
  lines → empty); no global warning filter was introduced
  (`filterwarnings` → no hits; the only 6 `simplefilter` lines are the local
  ones listed in §4.1).
* No probe special-casing: neither `gemma_dataset_harvester.py` nor
  `tests/test_static_ast_sites.py` mentions `probe_findings` / `qa_qc`
  (the module's `qa_qc/` hits are pre-existing comments about earlier tasks,
  unchanged since iteration 1).
* No swallowed exception: the two `except SyntaxError` arms are the pre-existing
  ones, byte-identical.
* Truthfulness of the coder's iteration-2 report: every claim I re-ran
  reproduces — pytest 1239/1 (183.49 s claimed vs 169.42 s observed), pyflakes 0,
  sentinel 0/13, the six-site probe output (identical to §2.11 above), the
  mutation-proof verdicts (identical to §4.3), the module hunk count (18) and
  the per-file diff stats (identical to §2.6), tree_audit PASS (883 tracked
  files at their HEAD `e67d0f2`; 884 at mine — explained by the extra
  handoff-issue commit), CR = 0, no orphans. **No overclaim found**; the
  append-only CORRECTION note for the iteration-1 overclaim is present and
  accurate (iter-1 coder report §3 L7 / §4.6 wording; my iteration-1 F1).
  The coder's declared deviation (reconstructed-copy falsification instead of
  a worktree) is honest and, per §4.6, faithful.

---

## 5. Scope / byte-identity / EOL / coverage

* **Scope:** 10 tracked modified = the declared set; 12 untracked, all either
  declared task artifacts or QAQC evidence files under `qa_qc/reports/`.
  **CLEAN.**
* **Byte-identity:** `tree_audit` compared **884** tracked files against HEAD;
  only the 10 declared files differ. The guard, consumption map, L5 update,
  FLAG-2/3, the 16 pins and README are byte-identical to the accepted
  iteration-1 delivery. **CLEAN.**
* **EOL:** CR = 0 in all 20 modified/new text files (independent byte scan +
  `tree_audit` §3). **CLEAN.**
* **Coverage:** N/A — the handoff's battery does not require a coverage run and
  the repo has no configured coverage gate.

---

## 6. Falsification results

* **Falsification at the reconstructed iteration-1 state** (§4.6): all 4 new
  tests FAIL, for the right reasons (leak counts, census message, total-leak
  message). The reconstruction is faithful (verified against the base blob,
  not trusted).
* **Mutations on copies** (§4.3): site-5 unwrap → 3 FAIL / 1 PASS;
  site-6 unwrap → 3 FAIL / 1 PASS; gutted suppression → 2 FAIL; injected 7th
  site → structural pin FAIL; honest copy → 4/4 PASS. The iteration-1
  M3-class escape (claim pinned by no test) is **closed**.
* **The coder's driver** re-run by me: identical verdicts, `MUTATION_PROOF:
  PASS` (exit 0).
* **Cleanup:** all mutated copies were created inside `TemporaryDirectory`
  and removed; the post-run temp census (§2.10) shows **0** orphans; no new
  git worktree was created and none was left behind.

---

## 7. Failures

**None.** FAILURES 1 (L7) is closed per its acceptance test
(`TOTAL_WARNINGS=0` and an empty unsuppressed list from my own probe; both
residual sites wrapped in the same local idiom with byte-identical
`except SyntaxError` arms; the two false sentences reworded to the six-site
truth with every clause verified true; zero-leak + behavior tests reaching
both sites with non-vacuity; the claim pinned structurally **and**
behaviorally, with my own mutation proof closing the M3 escape; minimal scope
with the guard/map/L5/FLAG-2/3/pins/README byte-identical and the version
unchanged; battery, hygiene and truthfulness clean).

---

## 8. Open flags for the next role / architect

1. **F-A (non-blocking, pin strength).** The structural census pin asserts
   *enclosure* in a `warnings.catch_warnings()` span, not the presence of the
   `simplefilter("ignore", SyntaxWarning)` inside that span. My mutation D
   (with-block kept, ignore filter removed) leaves the **structural** pin
   GREEN while the behavioral pins catch it — fine for the six current sites
   (all six are exercised by the behavioral matrix), but a *future* site added
   inside a `catch_warnings()` block **without** the ignore filter would pass
   both pins (the behavioral matrix does not exercise it). Optional
   tightening: have the census pin also require the enclosing block to carry
   the ignore filter. Not a failure — the delivered claim is true and pinned
   for the six sites that exist.
2. **F-B (non-blocking, wording).** FLAG-2's comment still says "the four
   local catch_warnings sites" while the module now has six local
   `catch_warnings` blocks. Per the architect's adjudication the comment is
   TRUE as written (it enumerates the four payload-analysis sites by name and
   scopes its claim to "AT THOSE SITES"), so **not a failure**; a one-word
   reword ("the four payload-analysis sites") would remove the ambiguity if
   the owner wants it.
3. **F-C (observation).** The FLAG-1 section heading still reads "the FOURTH
   static site — _io_exec_parse_pairs"; that is true under the numbering used
   in `tests/test_static_ast_sites.py`'s docstring (classify literal_eval 1,
   classify parse 2, gate 3, parse_pairs 4) but reads as a total count to a
   casual reader.
4. **F-D (observation).** "No other behavior change" in the LEVER-GUARD-1
   annotation — the two new wraps do change console output (the SyntaxWarning
   is no longer printed). Within the annotation's own vocabulary ("console
   noise only, zero verdict change") this is not a behavior change, and my
   behavior-equality probe proves every return value is identical to the
   pre-wrap state.
5. **F-E (observation).** The iteration-1 coder report's L7/L9 overclaim is
   corrected by an append-only note in the iteration-2 coder report; the
   iteration-1 report itself is deliberately left unedited (historical
   evidence) — as the spec required. The correction is accurate.
6. **F-F (observation).** The two handoff-issue commits (`e67d0f2`, `9f4f9c2`)
   touched only `handoffs/`; the delivery itself remains uncommitted in the
   dirty tree, so the "iteration-1 state" for any future re-gate must again be
   reconstructed (or the delivery must be committed).

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard (iteration 2: L7 re-gate)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 84ded81
HEAD_AT_RETURN: 9f4f9c2
TREE_AT_RETURN: 10 modified, 12 untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter2_qa.md
BATTERY:
  pytest:           PASS 1239 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
PRIOR_ITEMS:
  - FAILURES 1 (L7)   CLOSED — both residual sites wrapped in the same local catch_warnings/simplefilter idiom (module:2509-2511 slice_python_functions, module:3088-3090 _python_deprecation_reasons; the ast.parse statements and the except SyntaxError arms byte-identical to base 84ded81, verified by my own AST/byte probe); my six-site probe: TOTAL_WARNINGS=0 with an EMPTY unsuppressed list (iteration 1: 2); the two false sentences reworded and every clause of module:939-941/949-957 and test comment 1155-1165 verified TRUE; zero-leak + behavior tests reach BOTH sites (behavior-equality probe: all 12 return values identical to the reconstructed iteration-1 state, warnings 2 -> 0, non-vacuity raw primitive warns 1); the claim PINNED structurally (exact 6-call/5-function census + catch_warnings enclosure) and behaviorally; MY mutation proof on copies: unwrap site 5 -> its test + both pins FAIL (site-6 test PASS), unwrap site 6 -> mirror, gutted simplefilter -> behavioral pins FAIL, injected 7th site -> structural pin FAIL, honest copy 4/4 PASS — the M3 escape is closed; falsification at the reconstructed iteration-1 state: all 4 new tests FAIL with leak/census messages, reconstruction verified faithful against the base blob
FIRSTHAND:
  - 1 F1 closure               PASS — census 6/6 sites inside catch_warnings+ignore (base had 3, the REFINE trio); arms byte-identical; probe TOTAL_WARNINGS=0 + empty unsuppressed list; both false sentences gone; header claim now true
  - 2 zero-leak + behavior     PASS — per-site tests reach both sites; values unchanged incl. the "error"-filter equality case; raw primitive warns 1 (non-vacuity); my behavior-equality probe: 12/12 values identical to the pre-wrap state
  - 3 claim PINNED             PASS — structural census pin + behavioral six-site total; my own mutations on copies (both unwrap directions, gutted filter, future 7th site) all turn the suite red; honest copy green
  - 4 no regression / scope    PASS — module delta = 16 iteration-1 hunks (same old ranges/counts, constant +19 offset) + 2 new site hunks + the annotation sentence (324 -> 347 = +23, fully accounted); exec1b 57 -> 62 = comment reword only; 8 other files + README byte-identical; version 0.9.0-guard1 unchanged, no new pins; my iteration-1 multi-action matrix and 24/24 preserve-list probe re-run green
  - 5 FLAG-2 comment           PASS — enumerates the four payload-analysis sites by name and scopes the claim to "AT THOSE SITES"; true as written (architect adjudication applied)
  - 6 falsification            PASS — 4 new tests FAIL at the reconstructed iteration-1 state for the right reasons; reconstruction verified faithful against git base 84ded81 (byte-identical functions), not trusted
  - 7 battery + hygiene        PASS — full suite/pyflakes/sentinel/help/tree_audit/CR/orphan census green; iter-2 diff: 2 wraps + comments + the annotation sentence only, no print(), no swallowed exception, no global filter, no probe special-casing; coder report truthful on every claim I re-ran
FLAGS_FOR_AUDITOR:
  - the structural census pin asserts enclosure in a catch_warnings span, not the presence of simplefilter("ignore", SyntaxWarning) — mutation D (with-block kept, filter removed) leaves the structural pin GREEN (the behavioral pins catch it); optional tightening, not a failure
  - FLAG-2's "the four local catch_warnings sites" reads as a count next to six local blocks in the module; true as written per the architect's adjudication (enumerated + scoped) — a one-word reword would remove the ambiguity
  - the FLAG-1 heading "the FOURTH static site" is true under the numbering in the new test file's docstring but reads as a total count
  - "No other behavior change" in the annotation — the wraps do silence console SyntaxWarnings; inside the annotation's own vocabulary ("console noise only, zero verdict change") this is not a behavior change, and the behavior-equality probe proves every return value is identical
UNVERIFIED:
  - production-scale behaviour on a live corpus (no harvest was run against harvested_datasets/ — fenced) — ASSERTED (not executed)
  - the CA CLI-wrapper's own one-lever-per-invocation rail (outside this repo) — ASSERTED (not executed)
FAILURES:
  - NONE
VERDICT: PASS
=== END RETURN ===
```
