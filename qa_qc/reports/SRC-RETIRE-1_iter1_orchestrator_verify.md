# SRC-RETIRE-1 iteration 1 — orchestrator verification

## 1. Provenance

| Field | Value |
| --- | --- |
| Date / UTC | 2026-12-04 (local), 2026-12-05T01:3xZ |
| Machine | Windows, PowerShell (this checkout) |
| Python | 3.14 (the repo's `python`) |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Task | SRC-RETIRE-1 — `--retire-source` lever + `retired_sources` ledger + gate/report surfacing |
| Handoff | `handoffs/SRC-RETIRE-1_coder_handoff.md` (base recorded `3509e73`) |
| Dispatch base | `8bb744c` (workflow commit; clean tree at dispatch) |
| HEAD at verification | `8bb744c` (coder left the tree dirty, uncommitted as required) |
| Tree state | 6 modified tracked files + 3 untracked task/evidence files (list in §2) |
| Who ran | Architect (this session), not the coder |
| Driver | Hand-assembled battery + `pytest`/`pyflakes`; falsification in a `git worktree` |

## 2. Scope and expected change set

Observed `git status --porcelain`:

```
 M gemma_dataset_harvester.py
 M tests/test_remediation_near2.py
 M tests/test_remediation_r13.py
 M tests/test_remediation_r15.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/SRC-RETIRE-1_fixture_probe.py
?? qa_qc/reports/SRC-RETIRE-1_iter1_coder.md
?? tests/test_retire_source.py
```

`git diff --stat 8bb744c`: harvester +484/−13, five test-pin files (11/6/6/5/2 lines),
plus the new 554-line test file and the 94-line probe. This matches the handoff's
expected set (`gemma_dataset_harvester.py`, `tests/test_retire_source*.py`) plus the
deliberate schema/version pins; no production tree, config, or probe file changed.

- `git diff 8bb744c -- qa_qc/probe_findings.py` → **0 lines** (probes untouched).
- `git diff 8bb744c -- configs/` → empty.
- `git diff --check 8bb744c` → exit 0 (no whitespace errors).
- Production `harvested_datasets/` LastWriteTime `2026-12-02 23:19` and
  `harvester_state.db` `2026-12-02 14:37` — unchanged; both remain git-ignored.
- No `.tmp` residue; `harvested_datasets/` is not staged.

## 3. Battery

| # | Command | Exit | Observed | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `python -m pytest tests/ -x -q` (run A) | 1 | **1 failed, 362 passed** — only `test_remediation_r14.py::test_full_seven_category_run_parallel_speedup`; `-x` stopped there | FLAKE (see §4) |
| 2 | `python -m pytest tests/ -q` (run B, alone) | 0 | **768 passed, 1 skipped** in 95.93s | PASS |
| 3 | `python -m pytest tests -q -m "not parallel_speed"` | 0 | **767 passed, 1 skipped, 1 deselected** | PASS (release-gate split) |
| 4 | `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` | 0 | **1 passed** in 27.24s | PASS (isolated speed) |
| 5 | `python -m pytest tests/test_retire_source.py -q` | 0 | **13 passed** in 1.82s; `--collect-only` = 13 tests | PASS |
| 6 | `python -m pyflakes gemma_dataset_harvester.py` | 0 | silent | PASS |
| 7 | `python gemma_dataset_harvester.py --help` | 0 | lists `[--retire-source DATASET_ID]`, `[--retire-note RATIONALE]`, `[--retired-by IDENTITY]` | PASS |
| 8 | `python qa_qc/reports/SRC-RETIRE-1_fixture_probe.py` | 0 | `PROBE-OK`; views-authority, byte filter, ledger, report section, idempotency confirmed | PASS |

## 4. Failing gate — the R-14 speed sample (reported, not hidden)

`test_full_seven_category_run_parallel_speedup` is marked `parallel_speed` and asserts a
wall-clock ratio >= 3.0. Samples taken this session:

| Sample | Tree | Command context | Result |
| --- | --- | --- | --- |
| 1 | modified | full `-x` suite, concurrent with two light shell commands | **FAIL** (r14) |
| 2 | modified | full suite, alone | PASS |
| 3 | modified | `-m "not parallel_speed"` + isolated r14 | PASS / PASS (27.24s) |
| 4 | baseline `8bb744c` worktree | full suite, alone | PASS (755 passed, 1 skipped) |

The coder independently reported the same test failing twice on the unmodified baseline
and passing in isolation. The project already isolates this test in CI/release
verification (`R-14 speed residual ... closed for monitoring`; closeout ran
`-m "not parallel_speed"` plus a separate speed job). It is load-sensitive and unrelated
to SRC-RETIRE-1 (the new code is not on the harvest path). One passing re-run is not a
verdict; the honest reading is **pre-existing machine-load flake**, with the isolated
speed check green.

## 5. Falsification

Created `git worktree` at `8bb744c` (pre-fix code), copied only
`tests/test_retire_source.py`, ran it:

```
13 failed in 2.51s   (exit 1)
```

Failures include the missing `--retire-source` argparse surface, the missing
`retired_sources` table, and the schema-version pin. The same 13 tests pass on the
modified tree. The coder used `git stash push -- gemma_dataset_harvester.py` for its
own falsification; that is a process deviation from the worktree rule, but the
architect reproduced it correctly and the tree is intact (`git status` shows the
expected 6+3 files).

## 6. Claim audit (coder report vs observed)

| Coder claim | Observed | Status |
| --- | --- | --- |
| pytest `768 passed, 1 skipped` | confirmed on run B | CONSISTENT |
| r14 flake on baseline and modified | confirmed on modified; baseline passed this session; coder saw it fail on baseline | CONSISTENT (flake) |
| 13 new tests fail pre-fix | confirmed 13 failed in a worktree | CONSISTENT |
| pyflakes exit 0 | confirmed | CONSISTENT |
| `--help` lists three flags, exit 0 | confirmed | CONSISTENT |
| CR=0 on all new/modified text files | confirmed on all 9 files scanned | CONSISTENT |
| No probe/config/production changes | confirmed (probe diff 0, config diff empty, mtimes unchanged) | CONSISTENT |
| Schema v8→v9 additive migration | code path + tests read; `CREATE TABLE IF NOT EXISTS` + `PRAGMA user_version` bump confirmed | CONSISTENT (QAQC to reproduce) |
| Views→contributor mapping | confirmed by reading `_run_export_check` (groups `str(rec.get("source_dataset"))` from views at `:7752`) and by the fixture probe | CONSISTENT |
| `--retire-source` exits after itself / lock mode | confirmed in dispatch (`:8623`) and lock acquisition (`mode "retire-source"`) | CONSISTENT |

## 7. Disposition

- **Bookable to QAQC now.** No scope drift, no gate weakening, no production write, no
  unresolved claim. The only red sample is the pre-existing R-14 wall-clock flake,
  disclosed by the coder and independently characterized here; the release-gate split
  and the isolated speed check are green.
- **Not committed yet.** The task commit happens only after QAQC PASS and auditor
  APPROVE. The QAQC handoff is issued separately.
- **Items for QAQC/auditor judgment (not architect failures):**
  1. Compaction can re-materialize retired rows on a later harvest (staging preserved
     by criterion 5; the ruling order is retire → check → promote).
  2. The new byte-verbatim atomic writer is a deliberate second write path, justified
     by criterion 1's byte-for-byte requirement.
  3. `--retire-source` combined with another action follows the existing silent
     precedence (`--recover` + `--export-check` behaves the same).
  4. Per-file atomic replace, not cross-file two-phase commit; the ledger is written
     after both view rewrites.
  5. `HarvesterStateDB(...)` construction sits before the `try/finally` that releases
     the lock, matching the neighbouring `--decide-*` structure.

## 8. Signature

Architect (this session), 2026-12-04. Rows 1-8 are file/terminal-backed; the baseline
worktree row is backed by the untracked worktree at
`%TEMP%\src_retire_base_8bb744c` (removed after verification). Nothing here is claimed
without an observed command output.