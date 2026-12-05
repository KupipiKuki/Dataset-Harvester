# HARDEN-2 iteration 1 — coder report

## 1. Header

- Task: HARDEN-2 — archive-first deferral ordering + crash recovery (`--defer-source`)
- Role: CODER (execution mode A, repo access)
- Handoff: `handoffs/HARDEN-2_coder_handoff.md` (binding; base commit `623e017`)
- Dispatch HEAD at start: `0c42e8f` (handoff-issue commit; `git diff 623e017 0c42e8f` = handoff doc only, code identical to the handoff base)
- Date: 2026-12-05
- Tree at issue: clean. Tree at return: 6 modified, 1 untracked (this report). No commit made.

## 2. Commands run + trimmed output

```
$ python -m pytest tests/ -q
838 passed, 1 skipped in 112.12s (0:01:52)          exit 0

$ python -m pytest tests -q -m "not parallel_speed"
837 passed, 1 skipped, 1 deselected in 88.20s (0:01:28)   exit 0

$ python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
1 passed in 25.66s                                   exit 0
(known machine-load flake: this sample passed; no re-run needed)

$ python -m pytest tests/test_defer_source.py -v
33 PASSED lines listed; 33 passed in 3.43s           exit 0
includes test_defer_crash_window_write_order_and_staging_recovery PASSED,
test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it PASSED,
test_defer_crash_b_state_known_recovers_from_orphan PASSED,
test_defer_orphan_recovery_refuses_malformed_sidecar PASSED

$ python -m pyflakes gemma_dataset_harvester.py
(no findings)                                        exit 0

$ python gemma_dataset_harvester.py --help
exit 0; raw-string compare vs the same command run at 623e017 in the
falsification worktree: "HELP: byte-identical"

$ git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py

$ git diff HEAD --stat
 6 files changed, 591 insertions(+), 120 deletions(-)

$ python qa_qc/probe_findings.py
PROBES COMPLETE: 0/13 suspected defects confirmed.   exit 1
(nonzero is the documented post-remediation state; default mode is not a CI gate)

$ python qa_qc/probe_findings.py --expect-fixed
SENTINEL: all probes fixed (0 confirmed) - exit 0    exit 0
```

## 3. Per-criterion table

| # | Criterion (handoff §2) | Verdict | Evidence |
|---|---|---|---|
| C1 | Order archive+provenance → view rewrite → ledger; provenance map/sha/bytes/counts from the same read-only plan; no view byte changes before the archive is durable | MET | `test_defer_crash_window_write_order_and_staging_recovery` phase 1 pins the exact sequence `order == ["archive-blob", "provenance", "view-rewrite:train.jsonl", "ledger"]` (no-match eval never rewritten); planner `gemma_dataset_harvester.py:8364` (zero writes), rewrite applied at `:9061-9064` after blob `:8990`/sidecar `:9051`, ledger `:9066` |
| C2 | Crash A (after archive/provenance, during view rewrite): views keep rows; re-run strips + records; no row loss; duplicate archive allowed; ledger points at completing event | MET | same test phase 2: after the injected view-writer crash — views byte-unchanged, one archive+sidecar, ledger `None`; re-run: views stripped, `len(archives_a) == 2` both `read_bytes() == staged_blob`, `Path(entry_a["archive_path"]) not in window_a`, sha == `_file_sha256` of that archive, `(2, 0)` recorded |
| C3 | Crash B (after view rewrite, before ledger): re-run detects orphan provenance, records ledger from it, no second archive; event recovered | MET | same test phases 3-4: ledger writer raises → views stripped, `org_lost` archive+sidecar exist, ledger `None`; re-run logs `RECOVERED DEFER org/lost`, `deferred/` listing unchanged (no new archive), every ledger field `== prov[...]` incl. `deferred_at`; further call = "already deferred" no-op. Plus `test_defer_crash_b_state_known_recovers_from_orphan` (recovery precedes the 0/0 zero-row path) |
| C4 | Normal path observable-unchanged (archive bytes, line map, ledger fields, gate drop + `deferred_sources` section, staging/quarantine/revised/state untouched, idempotent no-op) | MET | pre-existing suite untouched and green: `test_defer_moves_all_rows_and_archives_them_byte_exact`, `test_defer_provenance_line_map_points_at_the_original_lines`, `test_defer_ledger_fields_are_complete`, `test_export_check_drops_deferred_contributor_and_adds_section`, `test_gate_exits_zero_only_after_the_deferral`, `test_defer_is_idempotent_no_archive_or_ledger_churn` — all PASSED in the 33/33 run; full battery green |
| C5 | Re-materialization/history: re-defer creates a new archive and chains the prior | MET | `test_rematerialization_new_archive_ledger_update_history_chain` PASSED (2 then 3 archives, `deferral_history` chains both priors) |
| C6 | `HARVESTER_VERSION` live13→live14, `SCHEMA_VERSION` stays 10, all literal pins updated, no assertion weakened | MET | module `:867` `"0.9.0-live14"`, `:779` `SCHEMA_VERSION = 10`; pins updated at `tests/test_defer_source.py:320`, `tests/test_duplicate_report.py:185`, `tests/test_exclusion_durability.py:567`, `tests/test_remediation_r16.py:1087`, `tests/test_remediation_r6.py:434`; `grep live13 tests/` leaves only the historical version-history sentence `test_remediation_r16.py:1079` |
| C7 | CRASH WINDOW paragraph rewritten to the new order + recovery; "archive-first is future hardening" note removed; retirement block stays truthful | MET | module `:8625-8657` (steps 1-4, window A duplicate-archive allowance, window B orphan recovery, bounded residual documented); the old "future hardening option, deliberately NOT taken" sentence is gone (`grep "future hardening" gemma_dataset_harvester.py` → no match); the PRESERVES/HARDEN-1 compaction-filter block `:8342-8353` stands unchanged and true |
| C8 | `--help`/CLI surface unchanged | MET | exit 0; output byte-identical to `623e017` (`-ceq` compare: "HELP: byte-identical") |

## 4. Firsthand checks

- Write order: phase-1 spy pins the exact 4-event sequence, not just relative order — any earlier view byte change (or a ledger row before the strip) fails the equality.
- Crash A duplicate-archive content: both archives verified byte-equal to `staged_blob` (the removed segments), ledger verified to point at the re-run's archive.
- Crash B recovery value-provenance: every ledger field compared against the sidecar's own JSON (including the original `deferred_at`), so nothing is stamped at recovery time.
- Recovery idempotency: the call after recovery is the normal "already deferred" no-op; the `deferred/` listing and ledger row stand byte-equal.
- Malformed orphan: refused with the loud warning (`malformed, incomplete, or their archive is gone`), no ledger row recorded, historic skip preserved; after repairing the sidecar the same re-run recovers.
- Retirement byte behaviour: `_strip_dataset_view_rows` now delegates to the planner + `_atomic_write_blob`; the SRC-RETIRE-1 and durability suites (full `tests/` run) pass unchanged.

## 5. Scope / byte-identity / EOL / coverage

- Scope: exactly `gemma_dataset_harvester.py` + 5 test files; `git status --porcelain` shows only those (+ the untracked report). Candidate/release package, `harvested_datasets/`, `harvester_state.db` and snapshots untouched (never referenced — all fixtures are tmp_path).
- Byte-identity: CLEAN (`--help` byte-identical to base; no data-fence path written).
- EOL: CR = 0 verified per file by byte count: `gemma_dataset_harvester.py`, `tests/test_defer_source.py`, `tests/test_duplicate_report.py`, `tests/test_exclusion_durability.py`, `tests/test_remediation_r16.py`, `tests/test_remediation_r6.py` all `CR=0`.
- Coverage: N/A — the handoff battery does not request coverage.

## 6. Falsification results

`git worktree` at `623e017` (base), only `tests/test_defer_source.py` replaced with the new version; never `git stash`:

```
5 failed, 28 passed
FAILED test_defer_archive_integrity_matches_ledger_and_sidecar  (live14 pin vs base live13)
FAILED test_defer_crash_window_write_order_and_staging_recovery (AssertionError: ['archive-blob', 'provenance', 'ledger']
        — at the base the view rewrites happened BEFORE the archive, outside the durable-writer
        spy; no view-rewrite event can follow the archive, so the order pin fails)
FAILED test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it (no _plan_dataset_view_strip
        at base — git show 623e017 grep count = 0)
FAILED test_defer_crash_b_state_known_recovers_from_orphan     (base re-run records a 0/0 event,
        no "RECOVERED DEFER")
FAILED test_defer_orphan_recovery_refuses_malformed_sidecar    (base records nothing from orphans:
        'nothing to defer', no warning, no recovery even after repair)
```

All five fail for the right reason (views-first order / no orphan recovery at the base). Worktree removed after; its checkout directory deleted and unregistered from `git worktree list`.

## 7. Failures

None (coder role — QAQC fills this section).

## 8. Open flags for the next role

- Crash-A re-run deliberately does NOT chain the crashed run's orphan sidecar into the new archive's `deferral_history` (both archives are on disk; the ledger points at the completing event). This follows the handoff wording ("duplicate archive is acceptable/additive").
- Window-B recovery is scoped exactly to the handoff condition (views hold no rows AND no ledger row AND matching well-formed sidecar). A window-B crash during a RE-defer (prior ledger row still stands) leaves all rows preserved in both archives + the new sidecar, but the ledger stays on the prior event — documented as a bounded residual in the module CRASH WINDOW paragraph.
- Multiple orphan sidecars for one (dataset, category): recovery takes the newest by `deferred_at` (then filename) — deterministic, verified only for the single-orphan case by tests.
- Historical artifacts intentionally not treated as regressions, per handoff §3: `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` (views-first K1) untouched.
- `.git/worktrees/*` admin entries from this and prior cycles' falsification worktrees report "Permission denied" on prune; the `harden2_base` checkout itself is removed and no longer listed. Pre-existing environment condition, no tree impact.

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: HARDEN-2 — archive-first deferral ordering + crash recovery (--defer-source)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 623e017 (handoff; dispatch HEAD 0c42e8f differs only by the handoff doc)
HEAD_AT_RETURN: 0c42e8f
TREE_AT_RETURN: 6 modified, 1 untracked
REPORT_PATH: qa_qc/reports/HARDEN-2_iter1_coder.md
BATTERY:
  pytest:           PASS 838 passed, 1 skipped (112.12s)
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1 (documented post-fix state; default exit is not a gate)
  probes-sentinel:  PASS exit 0 (all 13 fixed)
  scope:            CLEAN
  byte-identity:    CLEAN (--help byte-identical to 623e017; no fence path touched)
  eol:              CLEAN (CR=0 on all 6 modified files)
  coverage:         N/A (not requested by the handoff battery)
  extra:            pytest -m "not parallel_speed" 837 passed/1 skipped/1 deselected;
                    r14 parallel_speedup 1 passed (25.66s, single sample — passed);
                    test_defer_source.py -v 33 passed
CRITERIA:
  C1 "archive+provenance -> view rewrite -> ledger; same-plan provenance" MET — order test phase 1 exact-sequence assert (report §3)
  C2 "Crash A re-run completes strip+event; duplicate archive; ledger at completing event" MET — phase 2 asserts
  C3 "Crash B re-run recovers ledger from orphan provenance, no second archive" MET — phases 3-4 + state-known test
  C4 "normal path observable-unchanged" MET — untouched pre-existing suite green (33/33 -v; full battery)
  C5 "re-materialization history chains" MET — test_rematerialization_new_archive_ledger_update_history_chain PASSED
  C6 "live14 bump, schema 10, all pins moved, nothing weakened" MET — 5 pin sites updated; grep live13 leaves only history prose
  C7 "CRASH WINDOW paragraph rewritten; future-hardening note removed; retirement block truthful" MET — module :8597-8631
  C8 "--help/CLI unchanged" MET — byte-identical output vs 623e017
FILES_CHANGED:
  - gemma_dataset_harvester.py — HARVESTER_VERSION live14 + history note; _plan_dataset_view_strip factored read-only (planner); _strip_dataset_view_rows reuses planner + _atomic_write_blob (retirement bytes unchanged); _recover_defer_ledger_from_orphan added; _run_defer_source reordered (plan -> archive+provenance -> view rewrites -> ledger) with window-B recovery; VIEWS/CRASH WINDOW block comments rewritten
  - tests/test_defer_source.py — order/crash test rewritten (both windows, exact sequence, recovery idempotency); 3 new tests (read-only planner, state-known crash B, malformed orphan refusal); docstring + live14 pin
  - tests/test_duplicate_report.py — live14 literal pin
  - tests/test_exclusion_durability.py — live14 literal pin + docstring
  - tests/test_remediation_r16.py — live14 literal pin + live14/HARDEN-2 history sentence
  - tests/test_remediation_r6.py — live14 literal pin
TESTS_ADDED: 4  # tests/test_defer_source.py: test_defer_crash_window_write_order_and_staging_recovery (rewritten), test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it, test_defer_crash_b_state_known_recovers_from_orphan, test_defer_orphan_recovery_refuses_malformed_sidecar
APPROACH:
  The data-loss window was that _run_defer_source stripped the views before any evidence was durable, so a mid-sequence crash orphaned the event for state-row-less datasets and a re-defer silently no-oped. The view filter was split into the read-only planner _plan_dataset_view_strip (removed rows, shas, raw segments, survivor bytes) and the unchanged atomic write. The deferral now plans both views, writes the archive blob and provenance sidecar from that same plan, then atomically rewrites only matched views, then writes the deferred_sources row last. A window-A crash (before/during the rewrite) is completed by a plain re-run — the rows are still in the views, so the re-run archives them again (documented as acceptable, additive duplicates) and the ledger lands on the completing archive. A window-B crash (after the rewrite, before the ledger) leaves orphan provenance; a re-run with no planned rows and no ledger row scans <category>/deferred/ for a well-formed matching sidecar with its archive present and re-records the ledger verbatim from it — no new archive, nothing invented, malformed orphans refused loudly. _strip_dataset_view_rows keeps the retirement byte behaviour through the shared planner.
PROBES:
  - qa_qc/probe_findings.py EXPECTED INFO OBSERVED 0/13 confirmed (default exit 1 — documented post-fix state; not a gate) — "PROBES COMPLETE: 0/13 suspected defects confirmed."
  - qa_qc/probe_findings.py --expect-fixed EXPECTED exit 0 OBSERVED exit 0 — "SENTINEL: all probes fixed (0 confirmed) - exit 0"
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Crash-A re-run does not chain the crashed run's orphan sidecar into deferral_history (allowed by C2's wording; both archives stand on disk).
  - Window-B during a RE-defer (prior ledger row stands) is intentionally outside the recovery predicate; residual documented in the module paragraph — rows preserved, ledger refresh operator-side.
  - Multiple orphan candidates resolve to the newest deferred_at — deterministic but exercised only for the single-orphan shape.
  - Crash windows are modeled as injected exceptions (same model as every prior cycle), not process kills/fync-under-power-loss; fsync+os.replace durability itself is pre-existing and untested here.
  - .git/worktrees admin entries from prior cycles' falsification fail to prune (permission denied); this cycle's checkout was removed; no tree or data impact.
UNVERIFIED:
  - Physical crash durability (SIGKILL/power loss between fsync'd renames) — ASSERTED (not executed); the tests inject writer exceptions at the boundaries, which is the repo's standing crash model.
VERDICT: DONE
=== END RETURN ===
```
