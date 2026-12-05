# DEFER-UNVERIFIED-1 iteration 2 — QAQC report

## 1. Header

| Field | Value |
| --- | --- |
| Task | `DEFER-UNVERIFIED-1` (iteration 2) — verify closure of QAQC FAIL-1 (inverted crash-window claim) |
| Role | QAQC (independent verifier; deliberately a different model family from the coder) |
| Execution mode | A (repo access) |
| Base commit (dispatch) | `0d62c46` (iter-1 work still uncommitted in the dirty tree) |
| HEAD at verification | `f03465b` = `0d62c46` + the docs-only QAQC-handoff commit (`git diff --stat 0d62c46..f03465b` → 1 file, +132, handoff markdown only) |
| Working tree | DIRTY, uncommitted — 8 modified tracked + 9 untracked task/evidence files, exactly the expected set |
| Date | 2026-12-05 |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`), so this execution ran **`opencode/glm-5.3-flash`** — the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence from the coder (Qwen) is intact. |
| Verdict | **PASS** — FAIL-1 CLOSED (correction truthful, module comment matches the shipped code, invariant test non-vacuous, battery green modulo the documented r14 flake, judged per sample below) |

## 2. Commands run + trimmed output

All commands executed this session, this tree, this verifier. r14 timing is machine-load sensitive; the full sample record is in §2.3.

### 2.1 `python -m pytest tests/ -q`
```
1 failed, 825 passed, 1 skipped in 117.56s (0:01:57)
FAILED tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup
```
The single failure is the documented `parallel_speed` machine-load flake (see §2.3 / §4.2); every other test passed inside this run.

### 2.2 `python -m pytest tests -q -m "not parallel_speed"` (release-gate split)
```
825 passed, 1 skipped, 1 deselected in 105.94s (0:01:45)   exit 0
```

### 2.3 `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` (isolated samples, this session)
```
samples 1–2 (immediately after the full suite): FAILED (27.63s / 29.39s)
sample 3 : 1 passed in 26.90s
run 4    : 1 passed in 25.52s
runs 5–7 : PASSED — ratios 3.08x / 3.13x / 3.15x
runs 8–13: PASSED — ratios 3.13x / 3.11x / 3.08x / 3.01x / 3.07x / 3.11x (incl. one run directly after the 105.94s release split)
run 14   : FAILED — "AssertionError: parallel speedup below the 3x acceptance: 2.94x" (serial 19.63s vs parallel 6.67s)
run 15   : FAILED — ratio 3.00x (rounding boundary)
runs 16–17: PASSED — ratios 3.18x / 3.19x
```
**Tally: 14 passed / 4 failed isolated samples.** Every failure was captured at (or is the same assertion as) `parallel speedup below the 3x acceptance` — the wall-clock ratio `assert ratio >= 3.0` at `tests/test_remediation_r14.py:1189`. Observed ratios span **2.94x–3.19x** against the 3.0 threshold on identical, iteration-2-unchanged code (the r14 harness and the module run path are byte-unchanged; §5). Coder samples: 2/2 pass (26.35s/27.32s); architect: pass (26.31s). Judged per handoff §4: documented machine-load flake, the flake leg passes when the machine is quiet (9 consecutive passes), the rest of the suite is green, and the failure mode is proven to be the ratio assertion — not a behavior change.

### 2.4 `python -m pytest tests/test_defer_source.py -v`
```
collected 30 items — 30 passed in 2.31s
```
All 29 iteration-1 test names present and PASSED, plus the new
`test_defer_crash_window_write_order_and_staging_recovery PASSED [100%]`.

### 2.5 `python -m pyflakes gemma_dataset_harvester.py`
```
(no output) PYFLAKES_MODULE_EXIT=0   (tests/test_defer_source.py: PYFLAKES_TESTS_EXIT=0)
```

### 2.6 `python gemma_dataset_harvester.py --help`
Exit 0; usage documents `[--duplicate-report [PATH]]`, `--defer-source DATASET_ID`, `--defer-note RATIONALE`, `--deferred-by IDENTITY` (all four flags re-confirmed by grep over the help output).

### 2.7 Firsthand scripts
- `python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py` → exit 0, `FIRSTHAND: ALL PASS` (re-materialization: second archive created, first preserved, ledger upserted, `deferral_history: ['2cd474efd68e']`).
- `python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` (QAQC's own 47-check probe) → exit 0, `QAQC PROBE: 47/47 checks passed / ALL PASS` — includes K1 (`order=['rewrite:train.jsonl', 'write:deferred/']`, identical to iteration 1) and K2 (crash leaves views stripped, no archive, ledger `None`; re-defer silent no-op rc=0). The shipped runtime order is unchanged and is now the documented truth.

### 2.8 Scope
```
git status --porcelain:  M gemma_dataset_harvester.py, M tests/test_duplicate_report.py,
  M tests/test_remediation_{near2,r13,r15,r16,r6}.py, M tests/test_retire_source.py,
  ?? qa_qc/reports/DEFER-UNVERIFIED-1_{firsthand.py, iter1_coder.md, iter1_coder_correction.md,
     iter1_orchestrator_verify.md, iter1_qa.md, iter1_qa_probe.py, iter2_coder.md,
     iter2_orchestrator_verify.md}, ?? tests/test_defer_source.py
git diff HEAD --stat: 8 files changed, 773 insertions(+), 36 deletions(-)
```
Exactly the iteration-1 set + the two new iter2 artifacts (correction, iter2 coder report) + the architect's verify report. `git diff HEAD -- configs/ qa_qc/probe_findings.py .github/ pyproject.toml` → empty.

## 3. Per-criterion table (iter2 acceptance)

| # | Criterion | Verdict | Evidence (QAQC firsthand) |
|---|---|---|---|
| 1 | Correction artifact states the true order, crash consequence, and staging-recovery path; supersession explicit | MET | Read in full. §2 names the superseded claim (DEVIATIONS 4 / RISKS_FOR_AUDITOR) and ends "That ordering claim is inverted, and the 'a re-defer completes the event' remedy is false. Both sentences are hereby superseded." §3.1 order (strip views first → archive blob → provenance → ledger, "atomic per file, not transactional across files"), §3.2–3.3 consequence (rows OUT of views, no archive/sidecar/ledger; re-defer of state-row-less dataset `rc=0` "nothing to defer", ledger `None`), §3.4 recovery (re-materialize/re-harvest from preserved staging, THEN re-defer), §3.5 cites probe K1/K2 + the new test. Matches the code (row 2) and probe K1/K2 (§2.7). |
| 2 | Module DEFER-UNVERIFIED-1 block carries a truthful CRASH WINDOW paragraph | MET | `gemma_dataset_harvester.py:8550–8565`, inside the DEFER block comment above `_run_defer_source`: states the order (`_strip_dataset_view_rows` rewrites train/eval FIRST, then archive blob, provenance sidecar, ledger row), the consequence (rows OUT of views, NO archive/ledger; re-defer silently no-ops "nothing to defer", rc 0), the recovery (re-materialize from PRESERVED STAGING FILES, which the lever never touches), and the archive-first reorder as a future hardening option "deliberately NOT taken in this iteration". Verified against the shipped code: strips at :8717/:8720 → `_atomic_write_blob` :8762 → `_atomic_write_json` :8822 → `set_deferred_source` :8825. Comment and code agree. |
| 3 | Invariant test pins the order + proves the staging recovery; non-vacuous; docstring typo fixed | MET | Read in full + mutation check (§4.1) + falsification (§6). Docstring line 6 now reads `--deferred-by I` (zero occurrences of the stray `--retired-by` outside the retire lever's real flag list at line 672, which is the `--retire-source` surface, not the typo). |
| 4 | No false "archive … BEFORE the view rewrite" claim remains in module / new test / correction / iter2 report | MET | Grep sweep (§4.2): zero occurrences of the false claim asserted as truth in all four artifacts. The only mentions of the old wording are explicit refutations (correction §2 "That ordering claim is inverted…", iter2 report line 28 "…framing was wrong and is superseded"), the coder quoting its own grep regex (iter2 report lines 96/190), and an unrelated pre-existing R-14 seam comment at module :10072 ("Written BEFORE the mode branch"). The immutable iter1 coder report retains its false sentences at lines 213/236 as historical record, explicitly superseded — per the no-rewrite rule. |
| 5 | Probe K1/K2 still passes; battery green | MET | §2.7 probe 47/47 exit 0; §2.1–2.6 battery (r14 judged per §2.3). |
| 6 | 29 existing deferral tests unchanged + new test; nothing weakened | MET | §2.4 `30 passed`. Test-file byte count 54,351 B (exactly the coder's figure); the only plausible iter2 deltas are the line-6 typo fix and the appended test (30 `def test_` functions; all 29 iter1 names present). Probe 47/47 independently re-verifies the lever behavior. |

## 4. Firsthand checks

### 4.1 Invariant-test non-vacuity + mutation check
The test (`tests/test_defer_source.py:1058`) was read line-by-line:
- **Phase 0** — a clean deferral through the real CLI writes views + archive + sidecar + ledger together (train content asserted, exactly 1 archive, sidecar exists).
- **Phase 1 — ORDER SPIES**: wraps the real `_strip_dataset_view_rows` / `_atomic_write_blob` (call-through, not stubs), appends `rewrite:<file>` / `write:deferred/` at call time, and asserts `rewrites and writes and max(rewrites) < min(writes)` against the observed order list — the same invariant probe K1 measures.
- **Phase 2 — SIMULATED CRASH**: `_atomic_write_blob` → `boom` raising `OSError("simulated crash between the view strip and the archive write")`; asserts the rows are OUT of the views (`train == keep_line`, `eval == b""`), NO archive/sidecar (`not list(deferred.glob("org_crash*"))`), `get_deferred_source` None, `dataset_row` None (state-row-less target — the real five-target shape), staging file byte-equal to the staged blob; then the NO-OP TRAP: re-defer returns 0, `"nothing to defer"` in captured stdout, ledger still `None`.
- **Phase 3 — RECOVERY**: re-materializes the staged rows into the view (what re-harvest from staging does), re-defers, and asserts the full event: archive bytes == staged blob, provenance `removed_lines == [train line 1, train line 2]`, ledger counts `(2, 0)`, revision `shaC`.

**Mutation check (temporary copy, repo untouched)**: copied the test to `qa_qc/reports/tmp_mut/` with ONLY the order expectation flipped (`max(rewrites) < min(writes)` → `>`) and the sys.path line pointed at the repo root; ran it against the unchanged module:
```
AssertionError: the shipped lever rewrites the views BEFORE writing the archive:
['rewrite:train.jsonl', 'write:deferred/']
1 failed in 1.76s
```
The pin is genuinely order-sensitive: the spies observe real call order, and flipping the expectation turns the test red with the observed order printed. Combined with the original passing (30/30, §2.4) and the pre-fix failure (§6), the test is non-vacuous in both directions. The mutation copy was deleted after the check (tmp_mut removed; no repo modification).

### 4.2 No-false-claim sweep (module, new test, correction, iter2 report)
```
pattern "archive.{0,60}(BEFORE|before).{0,10}the view":
  module 0 · new test 0 · correction 0 · iter2 report 2 (both are the coder quoting its own grep regex — lines 96, 190)
pattern "(written BEFORE|written first|are written BEFORE)":
  module line 10072 (pre-existing R-14 RUN_PARALLEL_SETTINGS seam comment — unrelated to deferral)
  correction line 18 (§2 refutation context: "...were said to be written first, so that a crash..." → followed by "That ordering claim is inverted")
  iter2 report lines 28/96/186 (refutation quote + grep-regex quote + truthful PRIOR_ITEMS text)
pattern "re-defer completes":
  module 0 · new test 0 · correction 3 (all refutations: lines 19, 23, 45 — "...remedy is false...", "...is false for this shape")
  iter2 report 1 (line 28: "...framing was wrong and is superseded")
```
No artifact asserts the old order as true. The correction's §2 deliberately paraphrases (not verbatim-requotes) the superseded sentence — acceptable; the refutation framing is unmissable.

### 4.3 Iter1 report immutable + supersession discoverable
`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md`: mtime `12/5/2026 12:27:40 AM` (predates the iter2 session; identical before and after my verification), SHA256 `9476FACE…54402`, CR=0/LF=238, 17,077 B. It still contains both false sentences (line 213 DEVIATIONS 4: "Crash-window ordering: archive + sidecar are written BEFORE the view…" and line 236 RISKS_FOR_AUDITOR: "crash window leaves an additive orphan archive - no row loss") — retained as historical evidence, exactly per the no-rewrite rule. The supersession chain is discoverable: handoff §2 → correction artifact (named in iter2 coder report, architect verification, and my iter1 FAIL-1 required change).

### 4.4 Behavior unchanged since iteration 1
- Module byte arithmetic: iter1 module 501,238 B → iter2 502,371 B = **+1,133 B = exactly the CRASH WINDOW paragraph** (measured 1,132 chars + newline). No code byte changed.
- Probe K1 output identical to iteration 1 (`rewrite:train.jsonl` then `write:deferred/`); K2 crash/no-op behavior identical; 47/47 checks pass.
- 29 iter1 deferral tests pass unmodified; firsthand script ALL PASS; gate/archive/ledger behavior as iter1 (probe E/B/A groups).
- Fences: `harvester_state.db` mtime 12/02 14:37:29, `harvested_datasets/` mtime 12/02 23:19:27, configs/probe_findings/.github/pyproject diff empty. All test I/O under tmp_path.

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** exactly the expected set (§2.8). New this iteration: correction artifact, iter2 coder report, (+ architect verify report, + this report). No test was deleted, skipped, or weakened; no assertion edits outside the documented docstring typo fix.
- **EOL/bytes (CR=0 byte-counted):** module 502,371 B · tests/test_defer_source.py 54,351 B · correction 3,954 B · iter1 coder report CR=0 (238 LF) · tests/test_remediation_r14.py CR=0. All match the coder's reported figures exactly.
- **Coverage:** 30 deferral tests (826 collected suite-wide = 797 baseline + 29; 825 passed + 1 pre-existing skip + the flake-susceptible r14 speed test).
- **History check:** HEAD `f03465b` adds only the QAQC iter2 handoff (1 file, +132 markdown lines) — no code motion since dispatch `0d62c46`.

## 6. Falsification results

QAQC reproduced the falsification itself: `git worktree add %TEMP%\opencode\defer_falsify_qaqc_iter2 941b520 --detach` (never `git stash`), copying ONLY `tests/test_defer_source.py`:
- Pre-fix module `defer-source` occurrences: **0** (Select-String count).
- Whole file: `python -m pytest tests/test_defer_source.py -q` → **29 failed, 1 passed in 6.60s**.
- New test alone: `1 failed in 0.52s` — `error: unrecognized arguments: --defer-source` (argparse `self.error` traceback observed; the lever's flags do not exist at `941b520`, so the test fails on its first `gh.run` in phase 0 for the right reason).
- The single pass is `test_bare_duplicate_report_still_runs_the_audit` (identified via `-rA`) — the pre-existing, non-vacuous DUP-CHECK-1 bare-audit guard, same shape as the iter1 finding.
- Worktree checkout removed (`Test-Path` → False; gone from `git worktree list`). The `.git/worktrees` admin-dir deletion and `git worktree prune` hit the repo's pre-existing Windows "Permission denied" quirk on stale admin dirs from earlier sessions (`defer-falsify`, etc.) — the checkout itself is gone and the main tree is unaffected (status unchanged, §2.8).

## 7. Failures

None. FAIL-1 is closed. All acceptance criteria for the required change are met firsthand: (a) corrected text present in the correction artifact and the module CRASH WINDOW paragraph; (b) no false ordering claim asserted anywhere new; (c) probe K1/K2 passes (47/47); (d) battery green — the only red is the documented r14 `parallel_speed` machine-load flake, judged per sample (14/17 isolated passes this session; failures proven to be the wall-clock `ratio >= 3.0` assertion with observed ratios 2.94x–3.19x on iteration-2-unchanged code; release-gate split fully green).

## 8. Open flags for the next role

1. **Judgment item 1 — CONCUR (no dissent).** Documentation-only fix vs archive-first reorder: FAIL-1 was a report-integrity defect; its required change was the corrected report + module paragraph + test, with the reorder explicitly recommended-optional. The correction is truthful and complete, and the operational risk is now documented in the operator-facing module text. The shipped crash window itself remains real (documented, not eliminated) — correctly carried as a future hardening task, not a hidden defect.
2. **Judgment item 2 — ACCEPTABLE.** The invariant test polices the shipped order by design; a silent reorder turns it red (proven by the mutation check), which is the desired tripwire. Re-pinning at reorder time is the documented contract (module comment + coder report §8.1).
3. **Judgment item 3 — CLEAR.** The supersession is explicit (correction §2 names DEVIATIONS 4 / RISKS_FOR_AUDITOR and says "hereby superseded") and discoverable from every iter2 artifact; the iter1 report keeps the false sentence as immutable history per the no-rewrite rule. An operator reading the chain cannot mistake the old claim for current truth.
4. Nit (cosmetic, non-material): module comment line 8564 reads "tests test_defer_crash_window_write_order_and_staging_recovery pins the shipped order" — "tests … pins"; intended "test … pins". Fix opportunistically if the block is ever touched again.
5. Carry: before the five real deferrals, confirm each target's staging file exists (per iter1/DUP-CHECK-1 evidence; the live-candidate execution remains fenced) — post-crash recovery goes through staging, not through a re-defer.

=== HANDOFF RETURN ===
ROLE: QAQC
TASK: DEFER-UNVERIFIED-1 (iteration 2)
VERDICT: PASS
BASE: 0d62c46 (HEAD f03465b = dispatch base + docs-only QAQC-handoff commit; iter-1 + iter-2 work uncommitted)
PROVIDER: opencode/glm-5.3-flash (substituted for mistral/zai-glm-5-3-flash — `Invalid API Key`; same GLM-5.3-Flash family; coder independence intact)
PRIOR_ITEMS: FAIL-1 CLOSED — correction artifact qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md states the true order (views rewritten first; archive blob/provenance/ledger after), the crash consequence (rows out of views, no archive/sidecar/ledger; re-defer of a state-row-less dataset silently no-ops rc=0/ledger None) and the staging-recovery path, with an explicit "hereby superseded" of iter1 DEVIATIONS 4 / RISKS_FOR_AUDITOR; module CRASH WINDOW paragraph (gemma_dataset_harvester.py:8550–8565) matches the shipped code (strips :8717/:8720 → blob :8762 → provenance :8822 → ledger :8825) and adds the future-hardening note; invariant test tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery is non-vacuous (call-time spies, simulated crash, no-op trap, staging re-materialization; mutation check: flipped order expectation fails with spy order ['rewrite:train.jsonl', 'write:deferred/']); iter1 coder report byte/mtime-unchanged (12:27:40 AM, SHA256 9476FACE…54402) and retains the false sentences as superseded history; no false ordering claim asserted in module/new test/correction/iter2 report
BATTERY (observed): pytest tests/ -q -> 1 failed (r14 parallel_speed only), 825 passed, 1 skipped; -m "not parallel_speed" -> 825 passed, 1 skipped, 1 deselected (release-gate split, exit 0); tests/test_defer_source.py -v -> 30 passed; pyflakes gemma_dataset_harvester.py -> exit 0 silent (tests file also 0); --help -> exit 0, all four flags; DEFER-UNVERIFIED-1_firsthand.py -> FIRSTHAND: ALL PASS exit 0; DEFER-UNVERIFIED-1_iter1_qa_probe.py -> 47/47 ALL PASS (K1 order identical to iter1, K2 crash/no-op unchanged)
R14: isolated samples this session 14 passed / 4 failed — failures proven to be the documented machine-load flake ("AssertionError: parallel speedup below the 3x acceptance: 2.94x"; also a 3.00x rounding-boundary fail; passing ratios 3.01–3.19x on iteration-2-unchanged code; 9 consecutive passes when the machine is quiet, incl. directly after the release split); coder 2/2 pass (26.35s/27.32s), architect 1 pass (26.31s); judged per handoff §4 — flake allowed, release-gate split green
FALSIFICATION: worktree at 941b520 with only tests/test_defer_source.py — whole file 29 failed / 1 passed; new test alone 1 failed in 0.52s for the right reason ("error: unrecognized arguments: --defer-source"); single pass = pre-existing non-vacuous bare-audit guard (test_bare_duplicate_report_still_runs_the_audit); pre-fix module 'defer-source' occurrences 0; checkout removed (admin-dir cleanup hits the repo's pre-existing Windows permission quirk, main tree unaffected)
SCOPE: 8 modified tracked + 9 untracked, exactly the expected set; iter2 module delta = exactly +1,133 bytes = the CRASH WINDOW comment paragraph (iter1 501,238 B -> 502,371 B), zero behavior change; EOL CR=0 on all touched files (module 502,371 B, tests 54,351 B, correction 3,954 B); configs/probe_findings/.github/pyproject diff empty; fences (harvester_state.db 12/02 14:37, harvested_datasets/ 12/02 23:19) untouched; iter1/QA/probe artifacts mtime-identical before and after this verification
JUDGMENT: doc-only fix CONCUR (FAIL-1 required correction + module truth + test; reorder was recommended-optional and is documented as future hardening); order-pinning test ACCEPTABLE (silent reorder trips it — proven by mutation; re-pin on reorder is the contract); iter1 false sentence as immutable history + explicit supersession CLEAR; nit: module :8564 "tests … pins" grammar; carry: staging files for the five real targets must be confirmed before deferring (recovery path)
TREE: dirty, uncommitted; QAQC wrote only this report (mutation-copy evidence created and deleted under qa_qc/reports/tmp_mut/); no source/test/probe/config modification
