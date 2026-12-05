# DUP-CHECK-1 iteration 1 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-04 (local), 2026-12-05T02:5xZ |
| Machine | Windows, PowerShell (this checkout) |
| Python | 3.14 |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | DUP-CHECK-1 — read-only duplicate audit (`--duplicate-report` / `--duplicate-threshold`) |
| Handoff | `handoffs/DUP-CHECK-1_coder_handoff.md` (base recorded `98d807e`) |
| Dispatch base | `1d52093` (handoff commit) |
| HEAD at verification | `1d52093` (coder left the tree dirty, uncommitted) |
| Tree state | 3 modified tracked + 3 untracked task/evidence files |
| Who ran | Architect (this session), not the coder |

## 2. Scope

`git status --porcelain`:

```
 M gemma_dataset_harvester.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/DUP-CHECK-1_fixture_probe.py
?? qa_qc/reports/DUP-CHECK-1_iter1_coder.md
?? tests/test_duplicate_report.py
```

- `git diff --stat 1d52093`: module +695/−3 (audit section, two flags, threshold
  validation, dispatch, version marker); two version pins (2 lines total).
- `git diff 1d52093 -- qa_qc/probe_findings.py` → **0 lines**.
- `git diff 1d52093 -- configs/` → empty; production tree/state DB untouched.
- `git diff --check 1d52093` → clean (no whitespace errors).
- No production data or candidate writes; the coder's fixture probe ran in temp dirs.

## 3. Battery

| # | Command | Exit | Observed | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `python -m pytest tests/ -q` | 0 | **796 passed, 1 skipped** in 111.86s | PASS |
| 2 | `python -m pytest tests -q -m "not parallel_speed"` | 0 | **795 passed, 1 skipped, 1 deselected** in 130.53s | PASS (release-gate split) |
| 3 | `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` | 0 | **1 passed** in 26.37s | PASS (isolated speed) |
| 4 | `python -m pytest tests/test_duplicate_report.py -q` | 0 | **28 passed** in 18.25s | PASS |
| 5 | `python -m pyflakes gemma_dataset_harvester.py` | 0 | silent | PASS |
| 6 | `python gemma_dataset_harvester.py --help` | 0 | lists `[--duplicate-report]` and `[--duplicate-threshold DUPLICATE_THRESHOLD]` | PASS |
| 7 | `python qa_qc/reports/DUP-CHECK-1_fixture_probe.py` | 0 | hand-derived exact/target/header/near counts matched; `PROBE-OK`; 1,200-row run 13.3s, 17,581 verified pairs, no truncation | PASS |

The coder observed one full-suite `r14 parallel_speed` failure and an isolated pass; this
session's full-suite sample and isolated run are green. The test is the documented
machine-load flake (identical on the unmodified baseline in the prior task), not a
regression; the release-gate split is green.

## 4. Falsification

`git worktree` at `98d807e`, copied only `tests/test_duplicate_report.py`:

```
27 failed, 1 passed in 6.41s   (exit 1)
```

The one pass is `test_bad_threshold_fails_loud_before_work[abc]` — a generic
argparse-invalid-float test that also exits nonzero pre-fix because the whole flag is
unknown. It is not a false negative for the feature: the help/CLI/class/split/scope/
read-only/lock tests all fail at the pre-fix commit for the right reason. The coder's
claim (27/28) is confirmed.

## 5. Claim audit

| Coder claim | Observed | Status |
| --- | --- | --- |
| 28 new tests, all green | 28 passed | CONSISTENT |
| release-gate split 795/1 | confirmed | CONSISTENT |
| full suite red only r14 flake | this session full suite green; prior sample flaked; isolated green | CONSISTENT (flake) |
| falsification 27/28 at `98d807e` | confirmed; the pass identified | CONSISTENT |
| pyflakes/help | confirmed | CONSISTENT |
| deterministic report, no wall-clock | tests pin repeat + `PYTHONHASHSEED`; code has no timestamp; report is sorted | CONSISTENT |
| read-only, state DB never opened | tests monkeypatch `HarvesterStateDB`/`urlopen`; code path confirms | CONSISTENT |
| near is an estimate with honest caps | `scan.near` records candidate cap, bucket skips, truncation; core note | CONSISTENT |
| version bump live11 + two pins | diff shows exactly those two literals | CONSISTENT |
| no probe/config changes | diff 0 / empty | CONSISTENT |

## 6. Disposition

- **Bookable to QAQC now.** No scope drift, no gate change, no production write, no
  unresolved claim.
- **Judgment items for QAQC/auditor:**
  1. `exact_record` is the full stored row (including `sha`/`harvested_at`), so
     cross-revision copies with different provenance are not exact-record duplicates
     but may be target/near duplicates; documented in `semantics`.
  2. Missing/non-string `full_code` reads as `""` and groups in `target`; documented.
     On the candidate every row has a string `full_code`, so this is a degenerate-input
     rule, not a live effect.
  3. Per-source `internal`/`cross_source` are **pair** counts; `rows_with_duplicates`
     and `unique_rows` are row counts; documented in `build_duplicate_report`.
  4. `near` is a MinHash/LSH lower bound: buckets over 60 rows are skipped, the
     candidate set is capped at 2M, and LSH can miss borderline pairs. The scan block
     records all of it; exact/target/header are exact.
  5. `totals.categories` counts configured categories, including zero-row ones
     (`gamma`); category blocks carry the row counts.
  6. Composition: `--duplicate-report` + `--revise` runs the audit (test pinned);
     `--export-check` + `--duplicate-report` resolves to export-check (existing
     precedence family). "Composes with nothing else" is the intended contract.
  7. Performance at 31,647 candidate rows is expected to be minutes (probe: 1,200 rows
     / 13.3s with long codes); the architect will run it on the candidate after the
     auditor gate.

## 7. Signature

Architect (this session), 2026-12-04. All rows are file/terminal-backed; the falsification
worktree was at `%TEMP%\dup_check_base_98d807e` (metadata cleanup uses the same
pre-existing permission issue as earlier worktrees; the main tree is unaffected).