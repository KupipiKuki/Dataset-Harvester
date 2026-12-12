# QAQC Handoff — `LEVER-GUARD-1` (iteration 2 — L7 re-gate)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `e67d0f2`
> **Working tree at issue:** DIRTY — iterations 1–2 delivery + evidence
> **Budget:** iteration 2 of 3. The guard (L1–L6, L8–L10) passed your
> iteration-1 gate and is fenced; this re-gate verifies the L7 fix (F1) and
> confirms no regression.

---

## 1. Your role

You are **QAQC**, iteration 2 (MiniMax M3.1 Flash; coder: Qwen3.8 Flash).
Your iteration-1 gate FAILed on L7/F1 (the "every static site" claim false —
six sites, two residual production-path leaks, two false sentences, no pin).
Iteration 2 wrapped both residual sites + pinned the claim. Verify the closure
per F1's acceptance test and confirm the accepted guard work is untouched.

Write only under `qa_qc/reports/`; no commits; never modify task files; never
WRITE to the checkout's `harvested_datasets/` or `harvester_state.db`; crafted
fixtures only; no orphans/temp dirs; CA repo read-only.

---

## 2. Binding inputs

- `handoffs/LEVER-GUARD-1_coder_handoff_iter2.md` (F1 verbatim, option-(a)
  adjudication, exact scope, fences).
- Your iteration-1 report: `qa_qc/reports/LEVER-GUARD-1_iter1_qa.md` (F1, the
  six-site probe `lg1_probe_static_ast_sites.py`, mutation M3).
- Coder iteration-2 report: `qa_qc/reports/LEVER-GUARD-1_iter2_coder.md`
  (verbatim §3; includes the CORRECTION note + the falsification deviation).

**Architect adjudications (apply):**
- Option (a) chosen: wrap BOTH residual sites (module:2499 slice_python_functions,
  module:3071 _python_deprecation_reasons), making the "every static site"
  claim TRUE; pin the claim. Issuer spec gap recorded (iter-1 L7 assumed four).
- **FLAG-2 comment ACCEPTED as-is:** `tests/test_exec1b_io_exec.py:1082-1092`
  explicitly enumerates the four payload-analysis sites by name and scopes its
  claim to "AT THOSE SITES" — it makes NO whole-module count claim, so it is
  true, not stale. The coder's flag was over-cautious; no reword required. Do
  not fail on it.
- The iter-1-state falsification via a reconstructed module copy (no iter-1
  commit exists — dirty-tree protocol) is ACCEPTED as the honest alternative
  (the driver asserts the exact wrap blocks before reverting); same approach
  QAQC used in EXEC-1B. Verify the reconstruction is faithful.

---

## 3. Coder's iteration-2 report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/LEVER-GUARD-1_iter2_coder.md`:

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


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python gemma_dataset_harvester.py --help
git status --porcelain
```

Expected: **1239 passed, 1 skipped** (1235 prior + 4 new); pyflakes 0; sentinel
0/13 exit 0; help exit 0; CR = 0; no orphans/temp dirs.

**Architect-observed at dispatch (compare, do not trust):** 1239/1 (170.2 s);
pyflakes 0; sentinel 0/13 exit 0; CR = 0 in the four key files; the QAQC
six-site probe re-run shows an EMPTY unsuppressed list and the two false
sentences gone ("...holds for every static site": False, "...EVERY static
site": False — i.e. no longer present), header claim present.

---

## 5. Firsthand requirements

1. **F1 closure:** both residual sites wrapped (module ~2509-2513, ~3088-3092)
   in the SAME local idiom; their `except SyntaxError` arms byte-identical to
   iter-1; YOUR six-site probe (re-run `lg1_probe_static_ast_sites.py` or your
   own) → TOTAL_WARNINGS=0, empty unsuppressed list; the two false sentences
   reworded to the six-site truth (verify each clause true); header claim
   939-941 now true.
2. **Zero-leak + behavior:** the new per-site tests reach slice_python_functions
   AND _python_deprecation_reasons with invalid-escape input → zero
   SyntaxWarnings, behavior values unchanged (slicing output, deprecation
   reasons incl. the "error"-filter case), non-vacuity (raw primitive warns).
3. **Claim PINNED:** the structural census test (exact 6-call census +
   catch_warnings enclosure) AND the behavioral six-site total test; YOUR
   mutation proof on a COPY — unwrap ANY one site → its zero-leak test AND the
   claim pins FAIL (per-site sensitivity), honest tree green. The M3-class
   escape (no pin) is closed.
4. **No regression / minimal scope:** reconstruct the iter-1 state (your
   iter-1 evidence/hashes): ONLY the two suppression sites + their comments,
   the new test file, the reworded claim sentences, and the FLAG-1 section
   comment changed; the guard/consumption map/L5 update/FLAG-2/3/forced pins/
   README byte-identical; version UNCHANGED (0.9.0-guard1, no new pins). The
   full guard battery still green (spot-replay your iter-1 multi-action matrix
   + preserve-list legs).
5. **FLAG-2 comment:** confirm 1082-1092 enumerates+scopes the four
   payload-analysis sites (true as written, per the adjudication) — not a
   whole-module count claim.
6. **Falsification:** the 4 new tests fail at the reconstructed iter-1 state
   (leak/census messages); verify the reconstruction driver asserts the exact
   wrap blocks before reverting (faithful).
7. **Battery + hygiene + truthfulness:** full suite, pyflakes, sentinel, help,
   tree_audit, CR, orphan/temp census; read the iter-2 module diff — the two
   wraps + comments + claim sentences only, every sentence true, no print(),
   no behavior change.

---

## 6. Verdict rules

FAIL if F1 not closed per its acceptance test, the claim unpinned, any
regression, scope drift, a false sentence, EOL broken, orphans, or overclaim.
PASS only when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/LEVER-GUARD-1_iter2_qa.md`; end it and your chat reply
with the identical block:

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard (iteration 2: L7 re-gate)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 84ded81
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter2_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - FAILURES 1 (L7)   CLOSED | OPEN | PARTIAL — <acceptance-test evidence>
FIRSTHAND:
  - <item 1..7>       PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES with evidence and an
acceptance-testable required change.
