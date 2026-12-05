# HARDEN-1 iteration 2 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | `HARDEN-1` iteration 2 — re-verify the doc/comment reconciliation of the false re-materialization sentences (prior REJECT F1/F2/F3) |
| Role | QAQC (independent verifier; does not repair; no writes outside `qa_qc/reports/`) |
| Execution mode | A (repo access) |
| Dispatch base | `310788b` (QAQC handoff commit; `git diff 90d70f2 310788b` = the handoff file only, source state identical to the coder's `90d70f2`) |
| Iteration-1 base | `6e038eb` (falsification base) |
| HEAD | `310788b` — tree dirty: iter1 code + iter2 doc/comment reconciliation UNCOMMITTED (6 modified tracked files + untracked new test file + other roles' reports) |
| Date | 2026-12-05 |
| Python / pytest | 3.14.6 (win32) / pytest 9.2.0 |
| **Provider substitution** | **The configured `mistral` integration rejects its key (`Invalid API Key`); this verification ran `opencode/glm-5.3-flash` — the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence from the coder (Qwen) is intact.** |

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests/ -q` (battery 1)

```
835 passed, 1 skipped in 138.59s (0:02:18)
FULL_EXIT=0
```

Same shape as the iter1 green runs (826 pre-existing + 9 new + 1 collection skip).
The r14 `parallel_speed` leg PASSED inside this run.

### 2.2 `python -m pytest tests -q -m "not parallel_speed"` (battery 2 — release-gate split)

```
834 passed, 1 skipped, 1 deselected in 120.19s (0:02:00)
SPLIT_EXIT=0
```

Identical shape to iteration 1 (834/1/1) — no test added, removed or altered.

### 2.3 `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup` — 6 isolated samples + in-suite (battery 3)

```
in-suite (2.1): PASSED
sample 1: 1 passed in 28.44s  exit 0
sample 2: 1 failed in 26.87s  exit 1   (assertion text NOT captured — `-q` tail truncation,
                                        same honest gap as the coder's report)
sample 3: 1 passed in 26.97s  exit 0
sample 4: 1 passed in 26.38s  exit 0
sample 5: 1 passed in 25.26s  exit 0
sample 6: 1 passed in 26.43s  exit 0
```

6/7 green this session. The single failure is exactly the known flake leg; its
duration (26.87s) is inside the passing samples' band (25.3–28.4s), consistent
with the 3x wall-clock ratio bound tripping on machine load, and every
functional leg is green in every other sample. Judged per sample as the handoff
instructs; the release split (2.2) is the authoritative gate and is green.

### 2.4 `python -m pytest tests/test_exclusion_durability.py -v` (battery 4)

```
9 collected: all PASSED in 1.72s
test_compaction_excludes_retired_and_deferred_sources PASSED
test_excluded_duplicate_does_not_consume_dedup_slot PASSED
test_exclusion_scoped_to_dataset_category PASSED
test_exclusion_sets_read_once_and_ledgers_not_mutated PASSED
test_second_compaction_byte_stable_with_exclusions PASSED
test_revise_reintegration_of_excluded_source_is_not_materialized PASSED
test_valid_gate_stays_clean_after_retirement_recompaction PASSED
test_empty_ledgers_keep_existing_semantics PASSED
test_hardening_version_and_schema_pins PASSED
```

### 2.5 Focused trio `python -m pytest tests/test_defer_source.py tests/test_retire_source.py tests/test_exclusion_durability.py -q`

```
52 passed in 8.69s   FOCUSED_EXIT=0
```

### 2.6 `python -m pyflakes gemma_dataset_harvester.py` (battery 5)

```
(no output)  PYFLAKES_EXIT=0 ; py_compile OK
```

### 2.7 `python gemma_dataset_harvester.py --help` (battery 6) — byte identity vs `6e038eb`

Own byte-faithful probe (`qa_qc/reports/harden1_iter2_qa_help_probe.py`,
subprocess raw-byte capture, no PowerShell redirect re-encoding):

```
base blob sha256        : a17512bd…32494   (extracted via `git show 6e038eb:…`)
base copy git-hash-object: 304b8eeec1a81b34ce0f40caec89b9ba124b7708
                            == `git rev-parse 6e038eb:gemma_dataset_harvester.py`
current --help: rc=0  stdout=12330 B  stderr=0 B
base    --help: rc=0  stdout=12330 B  stderr=0 B
HELP BYTE-IDENTICAL
current is live13: True   base is live12: True
```

Direct run also recorded: exit 0, 181 lines, stderr empty.

### 2.8 `git status --porcelain` / `git diff HEAD --stat` (batteries 7–8)

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_retire_source.py
?? qa_qc/reports/… (other roles' iter1/iter2 artifacts) 
?? tests/test_exclusion_durability.py
```

```
 gemma_dataset_harvester.py     | 91 ++++… (65+/26-)
 tests/test_defer_source.py     | 20 ++… (11+/9-)
 tests/test_duplicate_report.py |  2 +- (1+/1-)
 tests/test_remediation_r16.py  |  7 ++- (5+/2-)
 tests/test_remediation_r6.py   |  2 +- (1+/1-)
 tests/test_retire_source.py    |  8 ++… (5+/3-)
 6 files changed, 88 insertions(+), 42 deletions(-)
```

Cumulative vs HEAD = iter1 change set + the iter2 doc/comment reconciliation
(`tests/test_retire_source.py` is the sixth modified file, docstring-only).

## 3. Per-criterion table (prior REJECT F1/F2/F3 + iter2 acceptance)

| # | Criterion | Verdict | Evidence (firsthand) |
|---|---|---|---|
| F1 | Retirement block no longer claims a later compaction re-materializes retired rows; states the live13 filter, cites `:4042-4043`; retire→check→promote no longer required; true re-appearance paths | **CLOSED** | Read `:8334-8352`: "Documented boundary (post-HARDEN-1/live13): compaction is now LEDGER-AWARE — it filters ledgered (dataset, category) rows out of staging at `:4042-4043`, so a later harvest/revise compaction can no longer re-materialize a retired dataset's rows; the retire -> check -> promote ordering is therefore no longer required for durability (the gate report's retired_sources section remains the operator cross-check before promotion). The only re-appearance paths are a crash-window/manual restore, or removing the ledger row." PRESERVES lead-in (`:8334-8337`) and EXECUTION paragraph (`:8347+`) verbatim intact |
| F2 | Deferral LEDGER block attributes re-appearance to non-compaction paths only; cites `:4042-4043` | **CLOSED** | Read `:8580-8587`: "Only a crash-window/manual restore brings ledgered rows back again (since HARDEN-1 compaction filters them at `:4042-4043`); such a re-deferral still writes a NEW archive and UPSERTS the row; the prior archive file stays on disk." CRASH WINDOW paragraph (`:8589+`, operator re-materializes from PRESERVED STAGING FILES — the manual path, true) intact |
| F3 | `set_retired_source` / `set_deferred_source` docstrings: "e.g. after a later harvest/compaction re-materialized them" examples gone; filter cited | **CLOSED** | `:1770-1775`: "(a crash-window/manual restore is the only way rows return — compaction filters ledgered rows at `:4042-4043`)"; `:1900-1908`: "(a crash-window/manual restore is the only re-appearance path — compaction filters ledgered rows at `:4042-4043`)". Both old parentheticals absent (diff reviewed) |
| A1 | No present-tense compaction-re-materializes-ledgered-row claim remains (changelog excepted) | MET | Grep `re-materiali[sz]e\|rows come back\|future compaction\|later harvest\|later compaction` over the module → 6 hits, each read in context: `:244` conditional module docstring, names no mechanism (auditor finding 10: no change required); `:853` changelog (EXCEPTED, and itself states the truth — "can no longer re-materialize"); `:8340-8341` the corrected F1 text; `:8598` operator manual restore (true); `:9924` argparse help "re-materialized rows yield a NEW archive" — conditional, no mechanism attribution, argparse untouched (help byte-identical proves it). Zero false claims |
| A2 | Same-class test prose reconciled; no false claim in tests/ | MET | Grep over tests/ → 9 hits, each read: `test_defer_source.py:722` corrected docstring ("manual view write (a crash-window/manual restore — post-HARDEN-1 compaction filters ledgered rows)"), `:744-745` corrected comment, `:1072`/`:1165` manual staging-recovery descriptions (true); `test_exclusion_durability.py:39` "fails against the pre-fix module … compaction re-materializes the excluded row" (pre-fix failure reason — true), `:277-278` post-fix truth + pre-fix proof, `:493` "must NOT re-materialize" (post-fix expectation), `:512-514` corrected comment (see A3); `test_remediation_r6.py:723` "a later harvest run at a DIFFERENT eval_holdout_ratio cannot reshuffle revised content" (split-stability invariant, unrelated to ledger re-materialization, true) |
| A3 | `tests/test_retire_source.py:313` + `tests/test_exclusion_durability.py:512` folded in per architect instruction | MET | Read `test_retire_source.py:312-317`: "when rows reappear (a manual/crash-window restore — HARDEN-1 compaction filters ledgered rows at gemma_dataset_harvester.py:4042-4043)" — numstat 5+/3-, all inside the docstring. Read `test_exclusion_durability.py:512-514`: "a future compaction rebuilds the views but now filters ledgered (dataset, category) rows at gemma_dataset_harvester.py:4042-4043: the retired row never comes back (pre-fix it did — the defect)." The "future compaction" phrase says it **now filters** — accurate, not a false claim (handoff §6 item confirmed); comment-only, zero executable-line change |
| A4 | `--help` byte-identical; CLI surface unchanged | MET | 2.7: 12,330 B == 12,330 B raw stdout, both rc 0, base pinned to the `6e038eb` blob by git-hash-object |
| A5 | Release split green | MET | 2.2: 834 passed, 1 skipped, 1 deselected, exit 0 |
| A6 | Durability 9/9; focused 52 | MET | 2.4 / 2.5 |
| A7 | Falsification at `6e038eb` + only the new test file still 8 failed / 1 passed | MET | §6: 8 failed / 1 passed in 2.25s, right reasons, pass = empty-ledger pin |
| A8 | pyflakes 0 | MET | 2.6 |
| A9 | Doc/comment-only; still live13; SCHEMA_VERSION 10; no assertion/skip/xfail/mark change | MET | Diff review §4.1: module's only executable changed lines are iter1's (`HARVESTER_VERSION = "0.9.0-live13"`, hoisted `excluded_sources` build, 2-line filter). Grep of `+` lines: zero `skip`/`xfail`/`pytest.mark`/`import` additions. Removed `assert` lines: exactly the four iter1 literal `live12`→`live13` pin moves, each replaced in the same chain. `:859` live13 / `:779` SCHEMA_VERSION = 10 confirmed |
| A10 | CR=0 / UTF-8 on all touched files | MET | §5: all 7 files CR=0, UTF-8 decodable |

## 4. Firsthand checks (handoff §5, items 1–6)

1. **Four corrected module blocks read directly** — all state the live13 filter
   and cite `:4042-4043`; none claims compaction re-materializes ledgered rows.
   Sentences saying compaction **filters** are correct per the handoff.
2. **Grep + context review of module and tests** — table A1/A2 above: every
   remaining hit is either conditional/mechanism-free, the excepted (and true)
   changelog, a manual/crash-window description, a pre-fix failure description,
   or the corrected text itself. No false mechanism attribution remains.
3. **Doc/comment-only confirmation** — full cumulative module diff (6 hunks)
   reviewed line-by-line: hunks 2/3/5/6 (iter2) are pure docstring/comment
   prose; the four docstring edits are line-count neutral (12:12, 14:14), the
   retirement block is 8-for-8, the deferral block 3→5 (+2; module now 10,295
   lines — matches the coder's claim). Test diffs: only iter1 literal pin moves
   + iter2 prose. `test_retire_source.py` diff is 5+/3- docstring-only. The
   untracked `test_exclusion_durability.py` iter2 delta is the 3-line comment at
   `:512-514` (file passes 9/9 and falsifies 8F/1P identically to iter1,
   confirming no assertion moved). Filter physically re-read at `:4042-4043`
   after the edits (`if str(rec.get("source_dataset") or "unknown") in
   excluded_sources:` / `continue`) — still exact.
4. **`--revise` / manual accuracy** — revise ends in the same
   `_compact_category` (iter1 audit: single choke point), so "a later
   harvest/revise compaction can no longer re-materialize" is accurate for the
   revise path; the crash-window paragraph and both docstrings attribute
   re-appearance to manual restore from PRESERVED STAGING FILES (true — the
   crash window leaves no ledger row; a ledgered row returns only via manual
   restore or ledger-row removal, which the F1 block states explicitly).
5. **Module `:\d{4}` citations** — exactly 4 hits, all the new `:4042-4043`
   citations; zero OTHER internal line citations, so the +2 drift below the
   deferral block invalidates nothing. (See §8 flag 2 on the coder's §4.1
   wording.)
6. **Iter1 evidence + package integrity** — the four iter1 reports, the iter1 QA
   probe and the two iter1 help logs all carry mtimes 7:46–8:12 AM (the iter1
   session window), strictly before every iter2 artifact (coder 8:33 AM,
   architect 8:35 AM); content spot-checks match the quotes in the iter2
   handoff. All untracked/unmodified. No candidate/release package exists in
   the working tree; `git status --porcelain --ignored` shows no
   release/package/zip/R-2026 artifact touched; `harvested_datasets/` mtimes
   (11/29–12/2) predate all HARDEN-1 work. CR=0 confirmed.

## 5. Scope / byte-identity / EOL / coverage

- Scope is exactly the expected file set: 6 modified tracked files (module +
  `test_defer_source` + 3 pin files + `test_retire_source`) + the untracked
  `tests/test_exclusion_durability.py` + other roles' untracked `qa_qc`
  artifacts. No probe/config/policy/workflow change. Nothing committed
  (HEAD `310788b`, which differs from dispatch `90d70f2` only by the QAQC
  handoff file — verified via `git diff 90d70f2 310788b --stat`).
- EOL/encoding byte audit (my own, not the coder's): `gemma_dataset_harvester.py`
  (504,779 B, 10,295 lines), `tests/test_defer_source.py` (54,524 B),
  `tests/test_retire_source.py` (26,267 B), `tests/test_duplicate_report.py`
  (28,679 B), `tests/test_remediation_r16.py` (49,768 B),
  `tests/test_remediation_r6.py` (51,591 B), `tests/test_exclusion_durability.py`
  (25,300 B) — **CR=0, UTF-8 decodable on all seven**.
- No new dependencies; no test deleted, skipped, marked, weakened or made
  vacuous (the falsification's 8F/1P and the empty-ledger pin are unchanged).
- My additions this session: `qa_qc/reports/harden1_iter2_qa_help_probe.py`,
  `qa_qc/reports/harden1_iter2_qa_falsify_probe.py`, this report. No worktree
  was created (git-archive method — no admin-dir residue from this session).

## 6. Falsification results

Own reproduction (`qa_qc/reports/harden1_iter2_qa_falsify_probe.py`):
`git archive 6e038eb` extracted to a fresh temp tree (base module verified
`0.9.0-live12`, 502,371 B), copied ONLY the current
`tests/test_exclusion_durability.py` (25,300 B, iter2 version) in, ran pytest:

```
8 failed, 1 passed in 2.25s   (exit 1)
FAILED test_compaction_excludes_retired_and_deferred_sources
FAILED test_excluded_duplicate_does_not_consume_dedup_slot
FAILED test_exclusion_scoped_to_dataset_category
FAILED test_exclusion_sets_read_once_and_ledgers_not_mutated
FAILED test_second_compaction_byte_stable_with_exclusions
FAILED test_revise_reintegration_of_excluded_source_is_not_materialized
FAILED test_valid_gate_stays_clean_after_retirement_recompaction
FAILED test_hardening_version_and_schema_pins
PASSED test_empty_ledgers_keep_existing_semantics
```

Failure reasons verified from the captured `-v` output — all the RIGHT reasons:
views contain `+ 'org/retired', + 'org/deferred'` (pre-fix compaction
re-materializes the excluded rows), `'org/retired' == 'org/normal'` (excluded
duplicate owns the dedup slot), `org/duo` materialized where `[]` expected
(scoping), and `'0.9.0-live12' == '0.9.0-live13'` (version pin). The single
pass is the deliberate empty-ledger no-weakening pin, which must hold on both
modules. Identical to the iter1 falsification — the doc-only change did not
alter it. Temp tree deleted afterwards.

## 7. Failures

None. All battery items green or per-sample-judged (r14: 6/7 this session, the
single failure being the exact documented wall-clock flake leg; release split
fully green).

## 8. Open flags for the next role

1. **r14 `parallel_speed`**: session samples 6/7 green (in-suite + 5 of 6
   isolated); the one failure's assertion text was lost to output truncation
   (same honest gap as the coder's report) — characterized as the known flake
   by test identity, duration parity with passing samples, and green functional
   legs everywhere else. Release split remains the authoritative gate.
2. **Coder report §4.1 wording nit (no code impact)**: it states "the module
   contains no internal `:NNNN` line citations (grep `:\d{4}` -> zero hits)" —
   stale as literally worded, since the iter2 text itself adds four
   `:4042-4043` citations (my grep: exactly 4 hits). The SUBSTANCE — no other
   citation exists, so the +2 drift invalidates nothing, and every citation
   points at the filter's true (re-read, verified) location — holds. Report
   sloppiness, not concealment; the same report's §3 A2 states the citations
   correctly.
3. Line drift +2 below the deferral LEDGER block (module 10,295 lines): iter1
   report citations at/below `:8587` (CRASH WINDOW, argparse help) now read +2 —
   accepted as immaterial per the handoff §6.
4. Pre-existing worktree admin-dir residue (`harden1_base_6e038eb`,
   `harden1_iter2_base_6e038eb`, `defer_*`, `dup_check_*` from other roles'
   sessions) remains permission-locked; pre-existing, outside the task file
   set, untouched by this session.

## 9. Return block

=== HANDOFF RETURN ===
ROLE: QAQC
TASK: HARDEN-1
ITERATION: 2
VERDICT: PASS
PRIOR_ITEMS: F1/F2/F3 CLOSED — evidence: all four corrected module blocks read directly (:1770-1775, :1900-1908, :8338-8345, :8583-8587) — each states the live13 compaction filter and cites :4042-4043; filter re-read at :4042-4043 after the edits (exact); grep of module (6 hits) and tests (9 hits) reviewed in context — zero present-tense compaction-re-materializes-ledgered-row claims remain (changelog excepted; the :853 changelog entry itself states the truth; test_exclusion_durability.py:512 "a future compaction … now filters" is accurate, not a false claim; test_retire_source.py:313 + test_defer_source.py docstring/comment reconciled)
PROVIDER_SUBSTITUTION: configured `mistral` integration rejects its key (Invalid API Key) -> this verification ran `opencode/glm-5.3-flash` (same GLM-5.3-Flash family as intended `mistral/zai-glm-5-3-flash`); independence from coder (Qwen) intact
BATTERY:
  - pytest tests/ -q: 835 passed, 1 skipped (138.59s, exit 0) — r14 leg green in-suite
  - pytest tests -q -m "not parallel_speed": 834 passed, 1 skipped, 1 deselected (120.19s, exit 0) — RELEASE-GATE SPLIT GREEN, identical shape to iter1 (834/1/1)
  - r14 parallel_speed isolated samples: S1 1 passed 28.44s; S2 1 failed 26.87s (assertion text not captured — tail truncation; exact known flake leg, duration parity with passing samples, functional legs green everywhere else); S3 26.97s / S4 26.38s / S5 25.26s / S6 26.43s all passed — 6/7 this session, judged per sample
  - pytest tests/test_exclusion_durability.py -v: 9/9 PASSED (1.72s)
  - focused defer/retire/durability trio: 52 passed (8.69s)
  - pyflakes gemma_dataset_harvester.py: no output, exit 0 (py_compile OK)
  - --help: exit 0; own byte-faithful probe (base pinned by git-hash-object 304b8eee == git rev-parse 6e038eb:…): raw stdout 12330 B == 12330 B, stderr 0 both — HELP BYTE-IDENTICAL; current live13 / base live12
  - git status --porcelain / diff HEAD --stat: 6 modified tracked files + untracked new test + other roles' reports; 88 insertions / 42 deletions; nothing committed (HEAD 310788b = dispatch 90d70f2 + the QAQC handoff file only, verified)
FIRSTHAND:
  - four corrected module blocks + three corrected test locations read directly; all cite :4042-4043 and attribute re-appearance to crash-window/manual restore or ledger-row removal only — PASS
  - doc/comment-only: full 6-hunk cumulative module diff reviewed — only executable changes are iter1's (version constant, hoisted set build, 2-line filter); iter2 hunks pure prose; retirement 8-for-8, deferral 3->5 (+2, module 10,295 lines); test_retire_source.py diff 5+/3- docstring-only; zero skip/xfail/mark/import additions; only removed assert lines are the four iter1 literal live12->live13 pin moves inside unchanged chains — PASS
  - falsification (own git-archive reproduction at 6e038eb + ONLY the current new test file): 8 failed / 1 passed in 2.25s — right reasons verified (re-materialized rows in views, excluded duplicate owns dedup slot, scoping, live12 pin); pass = test_empty_ledgers_keep_existing_semantics (the no-weakening pin) — PASS
  - EOL/byte audit (own): all 7 touched files CR=0, UTF-8 decodable (module 504,779 B / 10,295 lines) — PASS
  - iter1 evidence reports (coder/QA/audit/orchestrator-verify + probe + 2 help logs): mtimes 7:46–8:12 AM (iter1 window), strictly before all iter2 artifacts (8:33–8:35 AM); untracked, unmodified; no candidate/release package in-tree, nothing matching touched in git status --ignored; harvested_datasets/ mtimes predate HARDEN-1 — UNTOUCHED, PASS
  - module :\d{4} citations: exactly 4, all the new :4042-4043 citations; no other internal citation invalidated by the +2 drift — PASS
FAILURES: none
FLAGS_FOR_AUDITOR:
  - r14 parallel_speed 6/7 this session; single failure's assertion text lost to truncation (known flake leg, duration parity, functional legs green) — release split is the authoritative gate
  - coder report §4.1 sentence "no internal :NNNN citations (grep zero hits)" is stale wording (4 hits exist — its own new citations); substance (no other citations; all citations point at the verified true filter location) holds — report nit, no code impact
  - iter1 report line citations at/below :8587 now read +2 (module grew 2 lines) — accepted per handoff §6
  - pre-existing permission-locked .git/worktrees admin residue from other sessions — untouched, outside the task file set
=== HANDOFF RETURN ===
