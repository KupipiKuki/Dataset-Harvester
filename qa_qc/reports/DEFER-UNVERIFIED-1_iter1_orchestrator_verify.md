# DEFER-UNVERIFIED-1 iteration 1 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-05 (local), 2026-12-05T05:3xZ |
| Machine | Windows, PowerShell (this checkout) |
| Python | 3.14 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | DEFER-UNVERIFIED-1 — recoverable deferred-verification archive + `deferred_sources` ledger |
| Handoff | `handoffs/DEFER-UNVERIFIED-1_coder_handoff.md` (base recorded `941b520`) |
| Dispatch base | `fede8b9` (handoff commit) |
| HEAD at verification | `fede8b9` (coder left the tree dirty, uncommitted) |
| Tree state | 8 modified tracked + 3 untracked task/evidence files |
| Who ran | Architect (this session), not the coder |

## 2. Scope

`git status --porcelain`:

```
 M gemma_dataset_harvester.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_near2.py
 M tests/test_remediation_r13.py
 M tests/test_remediation_r15.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_retire_source.py
?? qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md
?? tests/test_defer_source.py
```

`git diff HEAD --stat`: module +754/−? (deferral section, shared strip core, ledger, gate
section, CLI flags/dispatch, schema v10, version live12); seven test files changed, all
literal-only for the schema/version pins:
- the five handoff-named pins (near2, r13, r15, r16, r6);
- **two extra version literals** (`tests/test_retire_source.py:491`,
  `tests/test_duplicate_report.py:185`) — necessary because both assert
  `HARVESTER_VERSION`/`SCHEMA_VERSION`; no assertion weakened.

No config, probe, staging, corpus, candidate, or snapshot change. `git diff HEAD --
qa_qc/probe_findings.py` → 0 lines; `configs/` → empty; production mtimes unchanged.

## 3. Battery

| # | Command | Exit | Observed | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `python -m pytest tests/ -q` | 0 | **825 passed, 1 skipped** in 130.22s | PASS |
| 2 | `python -m pytest tests -q -m "not parallel_speed"` | 0 | **824 passed, 1 skipped, 1 deselected** in 102.30s | PASS (release-gate split) |
| 3 | `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` | 0 | **1 passed** in 28.15s | PASS (isolated speed) |
| 4 | `python -m pytest tests/test_defer_source.py -q` | 0 | **29 passed** in 3.95s | PASS |
| 5 | `python -m pyflakes gemma_dataset_harvester.py` | 0 | silent | PASS |
| 6 | `python gemma_dataset_harvester.py --help` | 0 | `--duplicate-report [PATH]`, `--defer-source DATASET_ID`, `--defer-note RATIONALE`, `--deferred-by IDENTITY` | PASS |
| 7 | `python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py` | 0 | `FIRSTHAND: ALL PASS` — only views/archive/ledger/report changed; re-materialization produced a second archive, first preserved, history chained | PASS |

The handoff's test-count arithmetic (824) was stale: the DUP-CHECK-1 baseline is **797**
collected (796 passed + 1 skipped); +29 new = **826** collected → 825 passed + 1 skipped.
The coder's numbers are correct.

## 4. Falsification

`git worktree` at `941b520`, copied only `tests/test_defer_source.py`:

```
28 failed, 1 passed in 10.66s   (exit 1)
```

The one pass is `test_bare_duplicate_report_still_runs_the_audit` — DUP-CHECK-1 exists at
`941b520`, so the bare audit form is expected to work pre-fix; it is a regression guard,
not a vacuous test. All 28 deferral tests fail for the right reason (unknown
`--defer-source`, missing `deferred_sources` table). The coder's claim is confirmed.

## 5. Claim audit

| Coder claim | Observed | Status |
| --- | --- | --- |
| 29 new tests green | 29 passed | CONSISTENT |
| full suite 825/1, release 824/1, isolated r14 pass | confirmed | CONSISTENT |
| falsification 28/29 at `941b520` | confirmed; the pass identified | CONSISTENT |
| pyflakes/help | confirmed | CONSISTENT |
| archive byte-exact + provenance line map + sha/bytes | firsthand script + tests read; archive is the raw removed segments, train then eval | CONSISTENT |
| idempotent no-op; re-materialization new archive/history/old kept | firsthand script + tests | CONSISTENT |
| gate drops contributor + `deferred_sources` section + exit 0 | firsthand script + tests | CONSISTENT |
| v9→v10 additive migration | table + version-gated bump + tests; pins updated | CONSISTENT |
| staging/sidecar/quarantine/revised/state untouched | firsthand digest + tests | CONSISTENT |
| `--duplicate-report` nargs="?" + refusal shapes | code read + 28 DUP tests + new tests | CONSISTENT (ratified below) |
| extra version pins literal-only | diff | CONSISTENT |
| EOL clean | CR=0 on all 11 touched text files | CONSISTENT |

## 6. Deviations ratified

1. **`--duplicate-report` reshaped to `nargs="?"`** (`const=True`): bare form still runs
   the DUP-CHECK-1 audit; `PATH` is consumed as deferral input; `PATH` without
   `--defer-source` and bare flag with `--defer-source` are refused **before** any
   lock/DB/archive work. This is a compatible extension of the audited CLI surface; the
   28 DUP tests remain green and the help text documents both shapes. **RATIFIED.**
2. **Two extra literal version pins** (`test_retire_source.py`, `test_duplicate_report.py`):
   required by the live11→live12 and schema 9→10 bumps; no assertion weakened.
   **RATIFIED.**
3. **State-known/viewless dataset records 0/0 with an empty archive**: mirrors the
   retirement precedent, is evidence-grade, and the operator's five sources all have view
   rows. **ACCEPTED.**
4. **Slug collapses dot runs + injective hash suffix**: satisfies the no-raw-`..`
   requirement; the path-safety test covers `/`, `..`, Windows separators, colons,
   whitespace, and an empty id. **ACCEPTED.**

## 7. Judgment items for QAQC/auditor

1. **Archive self-delimiting boundary:** the archive is the raw concatenation of removed
   train segments then eval segments. If a removed train row is unterminated (the source
   view was malformed), the first eval row follows immediately and the archive is not a
   line-parseable JSONL. The provenance `removed_lines` records the view/line map, and the
   candidate views are well-formed. Is raw-byte preservation the right contract here, or
   should the archive carry a view separator / per-view files?
2. **Per-file atomicity, not transactional:** a crash between train/eval (or between
   archive and ledger) can leave an orphan archive with no row loss; re-running is
   additive. Is that acceptable for an operator lever?
3. **Compaction re-materialization:** preserved staging can rebuild rows; the operator
   re-defers (new archive, chained history). Hardening compaction against the ledger is
   out of scope (SRC-RETIRE-1 precedent).
4. **Absolute archive paths** in the ledger/provenance; the report surfaces them. Fine
   for the candidate, less portable for a moved corpus.
5. **Duplicate-profile ingestion** validates schema/mode/source but stores the block
   verbatim; the report's own semantics/legend remain docstring-only (DUP-CHECK-1 nit).

## 8. Signature

Architect (this session), 2026-12-05. All rows are file/terminal-backed; the falsification
worktree is at `%TEMP%\defer_base_941b520` (metadata cleanup uses the pre-existing
permission quirk; the main tree is unaffected).