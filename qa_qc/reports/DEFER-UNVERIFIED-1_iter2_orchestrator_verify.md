# DEFER-UNVERIFIED-1 iteration 2 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-05 |
| Machine | Windows, PowerShell (this checkout) |
| Python | 3.14 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | DEFER-UNVERIFIED-1 iteration 2 — correct the inverted crash-window claim |
| Handoff | `handoffs/DEFER-UNVERIFIED-1_coder_iter2_handoff.md` |
| Base commit | `0d62c46` (iter-1 work still uncommitted) |
| HEAD at verification | `0d62c46` (coder left the tree dirty) |
| Tree state | 8 modified tracked + 9 untracked (iter1 + iter2 evidence) |
| Who ran | Architect (this session), not the coder |

## 2. Prior item

**FAIL-1 (QAQC iteration 1) — CLOSED.** The contradiction was real: the shipped lever
rewrites the train/eval views before writing the archive/provenance/ledger. The coder:

- created `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md`, which states the
  true order, the crash consequence (rows out of the views, no archive, no ledger; a
  re-defer of a state-row-less dataset silently no-ops), and the staging-recovery path,
  and explicitly supersedes the iter-1 DEVIATIONS item 4 / RISKS_FOR_AUDITOR sentence;
- added a **CRASH WINDOW** paragraph to the module's DEFER-UNVERIFIED-1 block comment
  (`gemma_dataset_harvester.py:8550` area) with the same truth and the future
  archive-first hardening note;
- added `tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery`
  (order spies, simulated crash, no-op trap, staging re-materialization recovery);
- fixed the test docstring typo `--retired-by` -> `--deferred-by`.

The iteration-1 coder report was **not edited** (LastWriteTime `12/5/2026 12:27:40 AM`,
unchanged); the correction artifact is the superseding record, per the repo rule.

## 3. Scope

`git status --porcelain`: the iteration-1 change set plus
`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md`,
`qa_qc/reports/DEFER-UNVERIFIED-1_iter2_coder.md`, and the new test. Only one code hunk
changed since iteration 1: the comment block (17 lines, zero behavior change) and the test
file (docstring + appended test). No config/probe/fence change; candidate untouched.

`git diff HEAD --stat`: module +771/−? (the 17-line CRASH WINDOW comment is the only
iteration-2 code change); 7 pin files literal-only; test files as before.

## 4. Battery

| # | Command | Exit | Observed | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `python -m pytest tests/ -q` | 0 | **826 passed, 1 skipped** in 105.80s | PASS |
| 2 | `python -m pytest tests -q -m "not parallel_speed"` | 0 | **825 passed, 1 skipped, 1 deselected** in 106.36s | PASS |
| 3 | `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` | 0 | **1 passed** in 26.31s | PASS (isolated) |
| 4 | `python -m pytest tests/test_defer_source.py -q` | 0 | **30 passed** in 2.88s | PASS |
| 5 | `python -m pyflakes gemma_dataset_harvester.py` | 0 | silent | PASS |
| 6 | `python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` | 0 | **47/47 ALL PASS** (K1 order, K2 crash/re-defer) | PASS |
| 7 | corrected-claim grep over module + new test + correction + iter2 report | — | **0** matches for `archive … (BEFORE|before) the view` | PASS |

## 5. Falsification

`git worktree` at `941b520`, copied only `tests/test_defer_source.py`:
**29 failed, 1 passed**; the single new test fails alone
(`error: unrecognized arguments: --defer-source`). The one pass is the DUP-CHECK-1
bare-audit regression guard, as in iteration 1. The new invariant test is non-vacuous.

## 6. Claim audit

| Coder claim | Observed | Status |
| --- | --- | --- |
| correction artifact supersedes the false claim | read; explicit; no false claim | CONSISTENT |
| module CRASH WINDOW paragraph | read at `:8550`; truthful, future-hardening note | CONSISTENT |
| invariant test pins order + staging recovery | 30 passed; order spies + simulated crash + recovery; fails alone at base | CONSISTENT |
| docstring typo fixed | read | CONSISTENT |
| iter1 report untouched | mtime unchanged | CONSISTENT |
| full 826/1, release 825/1/1, 30 tests, probe 47/47 | confirmed | CONSISTENT |
| no behavior change | code diff since iter1 is comment + test only | CONSISTENT |
| EOL clean | CR=0 on all four checked files | CONSISTENT |

## 7. Disposition

- **Bookable to QAQC re-verification.** FAIL-1 is closed; no new material issue.
- **Carry:** the shipped crash window is documented, not eliminated. Archive-first
  reordering (benign orphan window) remains a future hardening task; the new test
  intentionally polices the shipped order and must be re-pinned if that changes.
- The operator's execution note: for the five real sources, staging exists; if a deferral
  crashes in the window, re-materialize from staging before re-deferring.

## 8. Signature

Architect (this session), 2026-12-05. File/terminal-backed; the falsification worktree is
at `%TEMP%\defer_iter2_base_941b520` (metadata cleanup uses the pre-existing permission
quirk; the main tree is unaffected).