# HARDEN-2 iteration 1 — QAQC report

## 1. Header

| Field | Value |
| --- | --- |
| Task | HARDEN-2 — archive-first deferral ordering + crash recovery (`--defer-source`) |
| Role | QAQC (independent verifier; different model family from the coder) |
| Mode | A (repo access) |
| Handoff | `handoffs/HARDEN-2_qaqc_handoff.md` (binding) |
| Dispatch base | `0c42e8f` (verified: differs from handoff base `623e017` only by the coder-handoff doc; `47b52a5` adds only the QAQC-handoff doc — code identical to `623e017`) |
| HEAD at verification | `47b52a5` (tree dirty: 6 modified tracked + 3 untracked reports) |
| Date | 2026-12-05 |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`); this execution ran **`opencode/glm-5.3-flash`** — same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence from the coder (Qwen) is intact. |

## 2. Commands run + trimmed output (all run firsthand by QAQC)

```
$ python -m pytest tests/ -q
838 passed, 1 skipped in 127.41s                          exit 0

$ python -m pytest tests -q -m "not parallel_speed"
837 passed, 1 skipped, 1 deselected in 92.50s             exit 0

$ python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
1 passed in 28.67s                                        exit 0
(known machine-load flake: standalone sample PASSED on a quiet machine;
 this test also passed inside the full-suite sample above — 2/2 samples green)

$ python -m pytest tests/test_defer_source.py -v
33 passed in 4.24s                                        exit 0
(incl. test_defer_crash_window_write_order_and_staging_recovery,
 test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it,
 test_defer_crash_b_state_known_recovers_from_orphan,
 test_defer_orphan_recovery_refuses_malformed_sidecar — all PASSED)

$ python -m pyflakes gemma_dataset_harvester.py
(no output)                                               exit 0

$ python gemma_dataset_harvester.py --help
exit 0; sha256 normalized-compare vs `git show 623e017:` run under the same
script name: BYTE_IDENTICAL=True
(9DA7DF9F...F975F9, 12,330 bytes — the sole difference in a naive compare is
 the argv[0] program name argparse prints, an artifact of the extraction name)

$ git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-2_iter1_coder.md
?? qa_qc/reports/HARDEN-2_iter1_orchestrator_verify.md

$ git diff HEAD --stat
 6 files changed, 591 insertions(+), 120 deletions(-)

$ python qa_qc/reports/HARDEN-2_iter1_qa_probe.py   (QAQC's own probe)
PASS 32 / FAIL 0 — RESULT: ALL-CHECKS-PASSED              exit 0
```

## 3. Per-criterion table

| # | Criterion (handoff §2) | Verdict | Evidence (QAQC firsthand) |
|---|---|---|---|
| C1 | Write order archive+provenance → view rewrite → ledger, all from one read-only plan; no view byte change before the archive is durable | MET | Code read: `_plan_dataset_view_strip` (:8364) does zero writes; `_run_defer_source` plans both views (:8907-8912), writes the archive blob (:8990) and sidecar (:9050), then rewrites only matched views (:9061-9064), then `set_deferred_source` (:9066). Own probe P1 (independent spy): observed `['archive-blob', 'provenance', 'view:train.jsonl', 'view:eval.jsonl', 'ledger']` — exact sequence. Probe P2: planner leaves the file byte-identical with no `.tmp`; `_strip_dataset_view_rows` and `_retire_strip_view_rows` write exactly the planned survivors (unterminated-tail and CRLF cases included). |
| C2 | Crash window A: re-run completes strip + records; no row loss; duplicate archive allowed; ledger at the completing event | MET | Probe P3: injected `OSError` at the view writer → views byte-unchanged, 1 archive + sidecar durable, ledger `None`; re-run → views stripped, 2 archives both byte-equal to the removed rows, ledger sha == `_file_sha256` of the completing archive, counts (2,1), archive_path = the re-run's. |
| C3 | Crash window B: re-run recovers the ledger from the orphan provenance; no second archive | MET | Probe P4: injected `RuntimeError` at `set_deferred_source` → views stripped, orphan archive+sidecar stand, no ledger; re-run → every ledger field equal to the sidecar (incl. the original `deferred_at`, sha, bytes, counts, identity, note, status), `deferred/` listing unchanged (no new archive). `test_defer_crash_b_state_known_recovers_from_orphan` PASSED (recovery precedes the 0/0 zero-row path). |
| C4 | Normal path observable-unchanged; gate drop + `deferred_sources` section; staging/quarantine/revised/state untouched; idempotent no-op | MET | Pre-existing suite green (33/33 −v; full battery). Probe P8: valid contributor stays `ALLOWED`, deferred ids absent from contributors, `deferred_sources` section carries the event, gate rc==0. Suite: `test_defer_is_idempotent_no_archive_or_ledger_churn`, `test_defer_archive_integrity_matches_ledger_and_sidecar`, `test_defer_provenance_line_map_points_at_the_original_lines`, `test_defer_ledger_fields_are_complete` all PASSED. |
| C5 | Re-materialization/history still works; re-defer chains prior archives | MET | Probe P7: three archives after two re-defers; `deferral_history` chains both priors; ledger on the newest. Suite `test_rematerialization_new_archive_ledger_update_history_chain` PASSED. |
| C6 | live13 → live14; schema stays 10; all literal pins updated; nothing weakened | MET | `HARVESTER_VERSION = "0.9.0-live14"` (:867), `SCHEMA_VERSION = 10` (:779). All 5 pin sites moved (defer_source :320, duplicate_report :185, exclusion_durability :567, r16 :1087, r6 :434). `git grep live13` leaves only historical prose (module history :848, :8346; r16 history sentence :1079). Test count 30 → 33 (+3, one rewritten in place); zero skips/xfails added; every removed assert belongs to the rewritten order test or the pin bumps. |
| C7 | CRASH WINDOW paragraph rewritten; "future hardening" note gone; retirement block truthful | MET | Module :8625-8657 states the new 4-step order + both windows + the bounded re-defer residual. `git grep "future hardening"` → no match. Retirement block :8342-8353 still cites the HARDEN-1 ledger-aware compaction at :4042-4043 — verified accurate (exclusion-set filter is at :4041-4045). |
| C8 | `--help`/CLI surface unchanged | MET | sha256-identical output vs `623e017` under the same script name (exit 0 both). |

## 4. Firsthand checks (probe `qa_qc/reports/HARDEN-2_iter1_qa_probe.py`, 32/32 PASS)

- **Order (§6.1):** independent spy implementation (not the coder's test code) pins the exact 5-event sequence; no-match eval never rewritten in the suite's order test (`order == ["archive-blob", "provenance", "view-rewrite:train.jsonl", "ledger"]`).
- **Plan/read-only (§6.2):** P2 verifies planner purity (bytes unchanged, no `.tmp`), exact `(removed, shas, segments, survivors)`, and that both the strip wrapper and the retirement lever write exactly the planned survivors.
- **Crash A (§6.4):** P3 — views keep rows, evidence durable, no ledger; re-run strips + records; duplicate archive both byte-equal to the removed rows; ledger at the completing event; row loss = 0.
- **Crash B (§6.5):** P4 — recovery is a verbatim re-record from the sidecar with no new archive. P5 — a malformed sidecar (bad sha format) AND an archive-gone sidecar are refused loudly (no ledger row, historic skip stands); the suite additionally proves repair-then-recover.
- **Re-defer crash B residual (§6.6):** P6 reproduces it exactly as documented: after a re-defer crash between the strip and the ledger, the new archive + sidecar stand with all rows, the ledger stays on the PRIOR event, and the re-run takes the idempotent no-op (recovery predicate requires `existing is None`). Rows are never lost — ruling in §7/§8.
- **History (§6.7):** P7 chains both priors across two re-defers.
- **Historical probe (§6.10):** `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` is tracked and unmodified — not edited, and its views-first K1 expectation is not treated as a regression.

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** CLEAN. `git status --porcelain` = exactly the 6 expected files + untracked reports. `git diff HEAD` hunks (10 in the module) confined to: version history/`HARVESTER_VERSION`, the strip helper + planner, the DEFER block comments, `_recover_defer_ledger_from_orphan` (new), `_run_defer_source` reorder. Candidate/release package, config, probes, `harvested_datasets/`, `harvester_state.db`: untouched (absent from status).
- **Byte-identity:** CLEAN. `--help` sha256-identical to `623e017` (normalized for argv[0]).
- **EOL:** CLEAN. CR=0 byte-counted on all 6 modified files + the historical probe + both prior reports.
- **Coverage:** N/A — not requested by the handoff battery.

## 6. Falsification results

QAQC's own `git worktree` at `623e017` (`%TEMP%\opencode\harden2_qaqc_falsify`), only `tests/test_defer_source.py` replaced with the new version; never `git stash`:

```
5 failed, 28 passed in 4.01s
FAILED test_defer_archive_integrity_matches_ledger_and_sidecar   '0.9.0-live13' == '0.9.0-live14'  (pin bump)
FAILED test_defer_crash_window_write_order_and_staging_recovery  order == ['archive-blob','provenance','ledger']
  — at the base the view rewrites happen through the strip helper's own
    writer BEFORE the archive, outside the spied `_atomic_write_blob`
    (views-first); no view-rewrite event can follow the archive → the new
    order pin fails for the right reason
FAILED test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it  AttributeError: no attribute
  '_plan_dataset_view_strip' (planner does not exist at the base)
FAILED test_defer_crash_b_state_known_recovers_from_orphan       no "RECOVERED DEFER" at the base
FAILED test_defer_orphan_recovery_refuses_malformed_sidecar      base: 'nothing to defer', no warning, no recovery
```

All five fail for the right reasons (views-first order / no planner / no orphan recovery at the base); the 28 normal-path tests pass. Worktree removed (checkout deleted, unregistered; the pre-existing permission-denied prune noise on PRIOR cycles' stale `.git/worktrees` admin entries reproduces — environment condition, no tree impact).

## 7. Failures (QAQC)

None.

## 8. Open flags for the next role

1. **Re-defer crash-B residual — ruled DEFER (future hardening), not a failure.** A window-B crash during a RE-defer leaves the new archive/sidecar orphaned with the ledger stale on the prior event (probe P6). Not material now: no row is lost (rows + archive + sidecar all stand), the condition is operator-visible, the recovery criterion C3 is scoped to a *missing* ledger row, and the module documents the residual at :8649-8655. A future hardening could relax the predicate to `removed == 0 and existing is not None` + orphan newer than `existing.deferred_at`.
2. **Crash-A orphan history not chained** (probe P3 confirms): both archives stand, the ledger points at the completing event. Acceptable per C2's explicit duplicate-archive wording.
3. **Multiple orphans:** recovery selects the newest by `(deferred_at, filename)` — deterministic (code read :8840); only the single-orphan shape is test-exercised.
4. **Recovery does not re-verify the sidecar's `archive_sha256` against the archive's actual bytes** (format + existence only). Consistent with the injected-exception crash model (the lever itself wrote both atomically); external tampering is out of model. Flag only.
5. **Crash model** = injected exceptions at writer boundaries (the repo's standing model); physical durability of fsync+os.replace is pre-existing and untested here.
6. **r14 flake:** 2/2 green samples this session (inside the full suite and standalone 28.67s).

## 9. Return block

```
=== HANDOFF RETURN ===
TASK: HARDEN-2 — archive-first deferral ordering + crash recovery (--defer-source)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 0c42e8f (dispatch; code-identical to handoff base 623e017 — verified)
HEAD_AT_VERIFICATION: 47b52a5
TREE_AT_VERIFICATION: 6 modified tracked, 3 untracked reports
REPORT_PATH: qa_qc/reports/HARDEN-2_iter1_qa.md
PROVIDER_SUBSTITUTION: opencode/glm-5.3-flash ran in place of mistral/zai-glm-5-3-flash
  (same GLM-5.3-Flash family; mistral key rejected — Invalid API Key). Coder (Qwen)
  independence intact.
RELEASE-GATE SPLIT:
  gated battery (must-pass): pytest -m "not parallel_speed" 837 passed/1 skipped/
    1 deselected (92.50s, exit 0); test_defer_source.py -v 33 passed (4.24s);
    pyflakes exit 0; --help exit 0 + byte-identical to 623e017; scope CLEAN;
    byte-identity CLEAN; EOL CLEAN (CR=0 × 6 modified files); falsification at
    623e017 = 5 failed / 28 passed for the right reasons; QAQC probe 32/32 PASS.
  parallel_speed sample (known machine-load flake, judge per sample):
    tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup
    PASSED 2/2 samples this session — inside the full suite (838 passed/1 skipped,
    127.41s) and standalone (1 passed, 28.67s).
BATTERY:
  pytest full:      PASS 838 passed, 1 skipped (127.41s)
  pytest not-par:   PASS 837 passed, 1 skipped, 1 deselected (92.50s)
  r14 sample:       PASS 1 passed (28.67s; 2/2 samples green)
  defer -v:         PASS 33 passed (4.24s)
  pyflakes:         PASS exit 0
  --help:           PASS exit 0, byte-identical to 623e017 (argv[0]-normalized)
  scope:            CLEAN (6 expected files only; module diff confined to 10 expected hunks)
  byte-identity:    CLEAN
  eol:              CLEAN (CR=0 on all modified files + historical probe)
  coverage:         N/A (not requested)
  own probe:        qa_qc/reports/HARDEN-2_iter1_qa_probe.py — 32/32 PASS (exit 0)
CRITERIA:
  C1 "archive+provenance -> view rewrite -> ledger, one read-only plan" MET — code read + probe P1/P2
  C2 "crash A re-run completes; duplicate archive; ledger at completing event" MET — probe P3 + suite
  C3 "crash B recovered from orphan provenance, no second archive" MET — probe P4/P5 + suite
  C4 "normal path observable-unchanged" MET — 33/33 -v + probe P8
  C5 "re-materialization history chains" MET — probe P7 + suite
  C6 "live14 / schema 10 / pins moved / nothing weakened" MET — grep + test-count 30→33, no skips
  C7 "CRASH WINDOW rewritten; future-hardening note gone; retirement block truthful" MET — :8625-8657, :8342-8353
  C8 "--help/CLI unchanged" MET — sha256-identical
JUDGMENT (handoff §7): crash-A history not chained → ACCEPT (C2 wording allows);
  re-defer crash-B residual → DEFER (future hardening; no row loss, documented
  :8649-8655); multiple orphans → deterministic newest-first, ACCEPT; crash model =
  injected exceptions → ACCEPT; sidecar sha not content-re-verified → flag only.
FAILURES: none
VERDICT: PASS
=== END RETURN ===
```
