# LEVER-GUARD-1 iteration 2 — CODER report

## 1. Header

- **Task:** LEVER-GUARD-1 iteration 2 — L7 six-site fix ONLY (QAQC
  FAILURES 1, owner adjudication option (a): wrap both residual static
  ast sites + pin the "every static site" claim).
- **Role:** CODER · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Handoff:** `handoffs/LEVER-GUARD-1_coder_handoff_iter2.md` (binding,
  read in full; issued at commit `e67d0f2`).
- **Recorded base:** `84ded81` · **HEAD at return:** `e67d0f2` (the two
  handoff-issue commits touched only `handoffs/`; the working tree carries
  the accepted iteration-1 delivery + this iteration).
- **Tree at start:** DIRTY — exactly the accepted iteration-1 delivery
  (10 modified, iter1 coder report + 3 QAQC probe scripts + QAQC iter1
  report untracked), verified against `git status --porcelain` before any
  edit. The QAQC artifacts were left untouched.
- **Iteration-1 scope FENCED and not redone:** the guard, action set,
  consumption map, L5 update, FLAG-2/3, 16 forced pins, README — verified
  this iteration touched nothing outside the §2 scope (see §5).
- **Fences held:** `harvester_state.db` LastWriteTime 12/2/2026 11:37 AM
  (untouched); `harvested_datasets/` untouched; version stays
  `0.9.0-guard1` (module:961) — no bump, no new forced pins; no commits.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (final tree state)

```
1239 passed, 1 skipped in 183.49s (0:03:03)
FINAL_PYTEST_EXIT=0
```

Count reconciliation: 1235 iteration-1 prior (all green, unmodified — the
only prior-file change this iteration is the reworded FLAG-1 section
COMMENT in tests/test_exec1b_io_exec.py, no assertion touched) + 4 new
(`tests/test_static_ast_sites.py`). Skipped stays 1 (pre-existing
environmental orphan-pin skip).

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)  PYFLAKES_EXIT=0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed`

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENT_EXIT=0
```

### 2.4 QAQC's six-site probe on the fixed tree (`python qa_qc/reports/lg1_probe_static_ast_sites.py`)

```
STATIC AST SITES (module lines):
  module:2511: tree = ast.parse(source_code)        (site 5, wrapped now)
  module:2967: literal = ast.literal_eval(text)
  module:2986: tree = ast.parse(text)
  module:3090: tree = ast.parse(full_code)          (site 6, wrapped now)
  module:3454: tree = ast.parse(full_code)
  module:3542: literal = ast.literal_eval(text)
site1 classify_test_payload literal_eval ....: warnings=0
site2 classify_test_payload ast.parse ........: warnings=0
site3 io_exec gate ast.parse ................: warnings=0
site4 _io_exec_parse_pairs literal_eval .....: warnings=0
RESIDUAL _python_deprecation_reasons (ast.parse): warnings=0
RESIDUAL slice_python_functions (ast.parse): warnings=0
TOTAL_WARNINGS=0                                    (iter-1 state: 2)
RAW ast.parse(invalid-escape) warnings=1 (non-vacuity stands)
claim present at module header: True
UNSUPPRESSED static ast sites: (empty)
```

(The two old overclaim sentences now read False in the probe's text checks
because they were reworded per §2.6/§2.7 — the underlying claim itself is
true AND pinned.)

### 2.5 Mutation proof + falsification driver (`python qa_qc/reports/lg1_iter2_mutation_proof.py`)

```
== Scenario 1: A falsification (iter-1 state: both unwrapped)
test_all_six_static_sites_zero_total_leaks: FAIL AssertionError('TOTAL_WARNINGS=4 across the six static ast sites')
test_every_static_ast_site_is_locally_suppressed: FAIL AssertionError("UNSUPPRESSED static ast sites: ['slice_python_functions@module:2503', '_python_deprecation_reasons@module:3075']")
test_iter2_python_deprecation_reasons_zero_leak: FAIL AssertionError('_python_deprecation_reasons leaked 2 SyntaxWarnings')
test_iter2_slice_python_functions_zero_leak: FAIL AssertionError('slice_python_functions leaked 2 SyntaxWarnings')
== Scenario 2: B mutation (site 5 unwrapped only)
test_all_six_static_sites_zero_total_leaks: FAIL AssertionError('TOTAL_WARNINGS=2 across the six static ast sites')
test_every_static_ast_site_is_locally_suppressed: FAIL AssertionError("UNSUPPRESSED static ast sites: ['slice_python_functions@module:2503']")
test_iter2_python_deprecation_reasons_zero_leak: PASS
test_iter2_slice_python_functions_zero_leak: FAIL AssertionError('slice_python_functions leaked 2 SyntaxWarnings')
== Scenario 3: C honest control (no mutation)
(4/4 PASS)
MUTATION_PROOF: PASS   (exit 0)
```

Scenario A reproduces the iteration-1 state exactly (the iter-1 module was
never committed; the driver reconstructs it by reverting both wraps, with
a count==1 assertion against wrap-drift). Scenario B is the QAQC M3
mutation (unwrap a site → BOTH its zero-leak test AND the claim pins
fail, with per-site sensitivity: site 6's test stays green under the
site-5 unwrap). The honest tree's full-suite green is §2.1. Mutated
copies are generated inside a `TemporaryDirectory` (removed on exit;
post-run `%TEMP%\lg1iter2-mut*` count 0, re-checked §2.8).

### 2.6 Claim-sentence verification (item 4 of the spec)

- module:949-957 — reworded: the iter-1 text called the FLAG-1 site "the
  FOURTH static ast site ... like the other three (the claim above holds
  for every static site)", which was FALSE at iter-1 (six sites) and is
  stale-count even now. Final text: "...the unsuppressed static ast sites
  are wrapped in the same local catch_warnings/SyntaxWarning-ignore idiom
  as the REFINE trio — _io_exec_parse_pairs' re-parse (iteration 1) and,
  closing the QAQC F1 finding under the owner option (a), the production-
  path parses slice_python_functions and _python_deprecation_reasons
  (iteration 2) — so the claim above holds for ALL SIX static sites,
  pinned by tests/test_static_ast_sites.py." — every clause verified:
  site census = 6 (§2.4), idiom identical (§4.1), pin exists (§4.2).
- tests/test_exec1b_io_exec.py:1155-1164 — reworded: "The wrap below
  covers site 4; TOGETHER WITH the iter-2 production-site wraps
  (slice_python_functions, _python_deprecation_reasons) it makes the
  header claim true for all SIX static sites — pinned by
  tests/test_static_ast_sites.py." (the old "the wrap below makes the
  claim true for EVERY static site" alone was the false attribution).
- Header claim module:936-941 ("the static ast.parse / ast.literal_eval
  calls suppress their SyntaxWarning locally") — KEPT verbatim per the
  spec; now TRUE for every static site (probe: zero unsuppressed).

### 2.7 git status / diff stat / CR / orphan checks

```
git status --porcelain (final): 10 M (same 10 files as iteration 1) +
?? qa_qc/reports/LEVER-GUARD-1_iter1_coder.md, LEVER-GUARD-1_iter1_qa.md,
   lg1_probe_{lever_matrix,preserve_list,static_ast_sites}.py (QAQC, untouched),
   lg1_iter2_mutation_proof.py, LEVER-GUARD-1_iter2_coder.md (this file),
   tests/test_lever_guard.py, tests/test_static_ast_sites.py (this iteration)
git diff --stat HEAD: module 18 hunks (16 iter-1 + @2484 site-5 + @3053
site-6), tests/test_exec1b_io_exec.py 62 +/- (57 iter-1 + comment reword);
all other per-file stats IDENTICAL to the iter-1 return.
CR scan: gemma_dataset_harvester.py 0, tests/test_exec1b_io_exec.py 0,
tests/test_static_ast_sites.py 0, qa_qc/reports/lg1_iter2_mutation_proof.py
0, this report 0. TOTAL_CR 0 across every modified/untracked file
(tree_audit [3] in the final state: "checked 19 text file(s)" PASS — §5).
Orphans/temp: %TEMP%\gemma-exec1b* 0; %TEMP%\lg1iter2-mut* 0;
%TEMP%\lg1-why* 0; worktrees unchanged (no new one this iteration — the
iter-1-state reconstruction is a temp-dir copy because iter-1 was never
committed; no repo temp dirs left).
```

## 3. Per-criterion (iter-2 scope)

| item | verdict | evidence |
|---|---|---|
| 2.1 wrap site 5 (`slice_python_functions`) | MET | module:2502-2513 — `with warnings.catch_warnings(); warnings.simplefilter("ignore", SyntaxWarning)` around `tree = ast.parse(source_code)`, `except SyntaxError: return []` byte-identical; probe §2.4: site-5 warnings=0 (was 1) |
| 2.1 wrap site 6 (`_python_deprecation_reasons`) | MET | module:3082-3092 — same idiom, `except SyntaxError as exc: return [f"SyntaxError: {exc}"]` byte-identical; probe §2.4: site-6 warnings=0 (was 1); SyntaxError branch pinned by `test_iter2_python_deprecation_reasons_zero_leak` (`err[0].startswith("SyntaxError")`) |
| 2.2 zero-leak at both, behavior unchanged, non-vacuity | MET | `tests/test_static_ast_sites.py::test_iter2_slice_python_functions_zero_leak` / `::test_iter2_python_deprecation_reasons_zero_leak`: recorded-filter zero-count, exact behavior values (1 sliced record w/ verbatim text; [] reasons; np.bool hit reason; SyntaxError reason), and the "error"-SyntaxWarning-filter equality (an unwrapped site RAISES there — mutation-verified §2.5) |
| 2.3 claim pinned; M3-class unwrap fails | MET | structural: `::test_every_static_ast_site_is_locally_suppressed` — module-AST scan, exact census {slice_python_functions:1, classify_test_payload:2, _python_deprecation_reasons:1, _io_exec_gate_reason:1, _io_exec_parse_pairs:1}, every call inside a `warnings.catch_warnings` With-span (future unsuppressed site fails); behavioral: `::test_all_six_static_sites_zero_total_leaks`; M3 mirror (site-5 unwrap) → 3 of 4 fail incl. both pins, site-6 test passes (per-site sensitivity) — §2.5 Scenario B |
| 2.4 claim sentences verified/reworded | MET | §2.6 (both reworded to the six-site truth; header claim module:939-941 kept, now true — probe "claim present: True" + zero unsuppressed) |
| 2.5 correction of the iter-1 report overclaim | MET | appended below (§8) and quoted in the return block; iter-1 report NOT rewritten (historical evidence) |
| 2.6 nothing else | MET | §5 scope proof: module hunks = 16 iter-1 + 2 site hunks + the claim-annotation hunk growth; test_exec1b comment reword; 2 new declared files |

## 4. Firsthand checks

### 4.1 Idiom-identity of the new wraps
`with warnings.catch_warnings():` + `warnings.simplefilter("ignore",
SyntaxWarning)` placed INSIDE the existing `try:` in both functions,
mirroring module:2965-2967 (and the iter-1 site-4 wrap at 3538-3542);
the parse statement, its receiver, and the `except` arms are untouched
(diff hunks @2484/@3053 show only added comment/with lines + reindent).

### 4.2 New test file
`tests/test_static_ast_sites.py` — 4 tests, crafted sources only
(BAD_SOURCE has 2 invalid escapes at lines 1 and 3 — measured 2 leaks per
production call at iter-1 state); imports the module under test exactly
like every other suite file. Census/pin functions parse `gh.__file__`,
so the pin follows any future site moves by line-number changes but
fails on any UNSUPPRESSED call (mutation-proven).

### 4.3 Non-vacuity everywhere
Raw `ast.parse(BAD_SOURCE)` emits 2 SyntaxWarnings under `always`
(tests assert `>= 1` before asserting module-path zero); the iter-1-state
and site-5-unwrap scenarios fail the pins with real leak counts (2/4),
not setup errors (§2.5 messages).

## 5. Scope / byte-identity / EOL

`python qa_qc/tree_audit.py --expect "<same 10 iter-1 files>" --allow-untracked "<iter-1 + iter-2 artifacts>" --ignore-untracked "<4 QAQC artifacts>"`:

```
[1] SCOPE: tracked modified: 10 (expected 10) PASS · untracked: 9 (all allowed) PASS
[2] BYTE-IDENTITY: checked 883 tracked file(s); the only changes are the 10 declared file(s) PASS
[3] EOL: checked 19 text file(s), 0 binary skipped PASS
TREE AUDIT: PASS (exit 0)
```

(Run twice: once with 8 untracked before this report landed, once after —
quoted above. Both PASS.)

The QAQC-owned untracked files (iter1_qa.md, the three lg1_probe_*.py) are
declared IGNORE (not part of this task, not modified — mtime unchanged).
Files touched this iteration: module (2 site wraps + comments + the claim
annotation), tests/test_exec1b_io_exec.py (FLAG-1 section comment reword
only — no code, no assertions), tests/test_static_ast_sites.py (new),
qa_qc/reports/lg1_iter2_mutation_proof.py (new), this report. All other
files are byte-identical to the iteration-1 delivery (per-file diff stats
unchanged; §2.7).

## 6. Falsification

See §2.5 Scenario A (the iter-1-state copy: all 4 new tests fail for the
right reasons). Worktree note: iteration-1 was never committed, so the
"iter-1 state" falsification is the reconstructed-copy run (the driver
asserts exact wrap-block presence before reverting, so it cannot silently
falsify against the wrong baseline).

## 7. Failures

None. No prior test touched this iteration; sentinel green; suite green.

## 8. CORRECTION — iteration-1 report L7 overclaim (append-only note)

`qa_qc/reports/LEVER-GUARD-1_iter1_coder.md` (NOT edited — historical
evidence) claimed under L7/L9: "the module header claim ... now true for
every static site" and "the FOURTH static ast site" enumeration, and its
FORCED_PINS/prose-sweep treated the site census as 4. **Correction:**
per QAQC iter-1 FAILURES 1 (upheld by the architect), the module has
SIX static ast.parse/ast.literal_eval sites; sites at module:2499
(`slice_python_functions`) and module:3071 (`_python_deprecation_reasons`,
line numbers at the iter-1 tree) were NOT wrapped and each leaked 1
SyntaxWarning (`TOTAL_WARNINGS=2`), so the iter-1 L7 MET verdict was an
OVERCLAIM on that clause only (the site-4 wrap itself was delivered as
described). Closed this iteration by owner option (a) — both sites
wrapped, zero-leak tests added, the claim pinned structurally and
behaviorally — and the two false sentences reworded. The issuer spec gap
(iter-1 L7 assumed four sites) is recorded in the iter-2 handoff §1.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard (iteration 2: L7 six-site fix)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 84ded81
HEAD_AT_RETURN: e67d0f2
TREE_AT_RETURN: 10 modified, 9 untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter2_coder.md
BATTERY:
  pytest:           PASS 1239 passed, 1 skipped (= 1235 prior + 4 new)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  scope:            CLEAN
  eol:              CLEAN
PRIOR_ITEMS:
  - FAILURES 1 (L7)   CLOSED — both residual sites wrapped (module:2509-2513 slice_python_functions, module:3088-3092 _python_deprecation_reasons; except SyntaxError arms byte-identical; same catch_warnings/simplefilter idiom as the four existing sites); zero-leak tests added (tests/test_static_ast_sites.py::test_iter2_{slice_python_functions,python_deprecation_reasons}_zero_leak — behavior values pinned incl. the "error"-filter proof + non-vacuity: raw primitive warns 2); claim PINNED structurally (::test_every_static_ast_site_is_locally_suppressed, exact 6-call census + catch_warnings enclosure) and behaviorally (::test_all_six_static_sites_zero_total_leaks); six-site probe now TOTAL_WARNINGS=0 (iter-1: 2; "UNSUPPRESSED static ast sites:" empty); M-proof: site-5 unwrap alone -> its zero-leak test + both pins FAIL, site-6 test PASS (per-site sensitivity), honest tree 1239 green; falsification at the reconstructed iter-1 state: all 4 new tests FAIL with the leak/census messages
FILES_CHANGED:
  - gemma_dataset_harvester.py — site-5 + site-6 local SyntaxWarning wraps with F2-site comments; the two claim sentences in the LEVER-GUARD-1 version annotation reworded to the six-site truth (header claim 939-941 kept verbatim, now true); version UNCHANGED (0.9.0-guard1)
  - tests/test_exec1b_io_exec.py — FLAG-1 section comment (1155-1164) reworded: site-4 wrap + iter-2 wraps make the claim true for all six, pinned cross-file; no test/assertion changes
  - tests/test_static_ast_sites.py — NEW: 4 tests (2 site zero-leak + structural census pin + six-site total)
  - qa_qc/reports/lg1_iter2_mutation_proof.py — NEW: falsification + M3-mirror driver (temp-dir mutated copies, self-verifying, cleans up)
  - qa_qc/reports/LEVER-GUARD-1_iter2_coder.md — this evidence file
TESTS_ADDED: 4
DEVIATIONS:
  - The iter-1-state falsification uses a reconstructed module copy (iter-1 delivery was never committed; driver asserts the exact wrap blocks before reverting them) instead of a git worktree at an iter-1 commit — no such commit exists.
  - Flagged, NOT changed (explicitly fenced): tests/test_exec1b_io_exec.py:1082-1085 "the four local catch_warnings sites" — read against the whole module this count is now stale (six); read in-context it enumerates the four payload-analysis sites named there. Left byte-identical per "FLAG-2/3 ... fenced byte-identical"; architect may order a one-word reword next window.
  - Driver scenario A reports TOTAL_WARNINGS=4 while the QAQC probe reports 2 — the probe's single-escape payload vs this suite's two-escape source; both nonzero pre-fix, zero post-fix (same class, different inputs).
CORRECTION: The iter-1 report's L7/L9 claim "now true for every static site" (and the FOURTH-site enumeration) was an overclaim — the module has SIX static ast sites and iter-1 wrapped only the four payload-analysis ones; QAQC F1 upheld. Iteration 2 wraps all six (option (a)), rewords the two false sentences, adds the per-site zero-leak tests and the structural+behavioral claim pins, and the six-site probe reads TOTAL_WARNINGS=0 with an empty unsuppressed list. The iter-1 report is left unedited (historical evidence); this note is the pointer.
VERDICT: DONE
=== END RETURN ===
```
