# HARDEN-2 iteration 1 — auditor report

## 1. Header

| Field | Value |
| --- | --- |
| Task | HARDEN-2 — archive-first deferral ordering + crash recovery (`--defer-source`) |
| Role | AUDITOR (final judgment gate; no write access to source/tests/probes/config or the candidate/release package) |
| Mode | A (repo access, read-only for everything except this report) |
| Issued handoff | `handoffs/HARDEN-2_auditor_handoff.md` (binding) |
| Binding coder handoff | `handoffs/HARDEN-2_coder_handoff.md` (base `623e017`) |
| Dispatch base | `47b52a5`; HEAD at audit `c79ed63` (handoff docs only; code identical to `623e017` + dirty coder tree) |
| Date | 2026-12-05 |
| Tree at audit | 6 modified tracked files + 4 untracked reports (coder, QAQC, QAQC probe, orchestrator verify); + this report |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`); this audit ran **`opencode/mistral-large-4`** — same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence from coder (Qwen) and QAQC (GLM-5.3-Flash family) is intact. |

## 2. Commands run + trimmed output (all run firsthand by the auditor)

```
$ python -m pytest tests/test_defer_source.py -q
33 passed in 2.96s                                          exit 0

$ python -m pytest tests -q -m "not parallel_speed"
837 passed, 1 skipped, 1 deselected in 87.75s              exit 0

$ python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
sample 1: 1 failed in 26.92s  (ratio 2.98x vs assert ratio >= 3.0,
          tests/test_remediation_r14.py:1189 — all functional equality asserts green)
sample 2: 1 passed in 26.00s                                exit 0
(known machine-load flake; cycle samples: coder 1/1 pass, QAQC 2/2 pass, auditor 1F/1P;
 HARDEN-2 does not touch the R-14 parallel path — judged per samples, not material)

$ python -m pyflakes gemma_dataset_harvester.py
(no output)                                                 exit 0

$ python gemma_dataset_harvester.py --help                   exit 0, 24,662 bytes
$ python <base module at 623e017> --help                    exit 0, 24,662 bytes
argv[0]-normalized byte-compare: IDENTICAL

$ git status --porcelain / git diff HEAD --stat
 6 files changed, 591 insertions(+), 120 deletions(-) — exactly the dispatched set
 + 4 untracked qa_qc reports (this audit adds the 5th)

$ git grep -n "live13" -- tests/ gemma_dataset_harvester.py
 module :848, :8346 (history prose only); tests/test_remediation_r16.py:1079 (history sentence)
$ git grep -n "future hardening" -- gemma_dataset_harvester.py   → no match (exit 1)
$ CR byte-count on all 6 modified files                          → CR=0 on every file

$ auditor falsification (base module extracted with `git show 623e017:...` into
  %TEMP%\harden2_falsify + the new tests/test_defer_source.py + conftest.py):
 5 failed, 28 passed in 5.87s                                   exit 1

$ auditor firsthand probe (%TEMP%\opencode\harden2_audit_probe.py, 26 checks,
  working-tree module, tmp_path-only fixtures):
 RESULT: ALL PASS                                               exit 0
```

## 3. Per-criterion table

| # | Criterion (auditor handoff §2) | Verdict | Evidence (auditor firsthand) |
|---|---|---|---|
| C1 | Order archive+provenance → view rewrite → ledger; one read-only plan produces survivor bytes AND archive segments; no view byte before archive durable | MET | Code read: `_plan_dataset_view_strip` (`gemma_dataset_harvester.py:8364-8433`) is read-only (returns `(removed, shas, removed_segments, survivors)`, zero writes); `_run_defer_source` plans both views (:8907-8912), writes archive blob (:8990) + sidecar (:9050-9052), rewrites only matched views (:9061-9064), ledger last (:9066). Probe A1 spy: exact sequence `["archive-blob","provenance","view:train.jsonl","view:eval.jsonl","ledger"]`; suite phase-1 pins the 4-event variant with no-match eval never rewritten (`tests/test_defer_source.py:1157`). Archive bytes == removed segments from the same plan (probe A1, suite `test_defer_moves_all_rows_and_archives_them_byte_exact`). |
| C2 | Crash A: re-run converges, duplicate archive allowed, ledger at completing event, no row loss; un-chained orphan history acceptable? | MET (history ACCEPT) | Probe A2: view-writer raise → views byte-unchanged, archive+sidecar durable, no ledger; re-run → converged, 2 archives both byte-equal to the removed rows, ledger sha == `_file_sha256` of the completing archive, `archive_path` not the crashed one. Suite phase 2 (`tests/test_defer_source.py:1159-1223`). Un-chained orphan: history is built only when `existing is not None` (:8993-9016), so the crashed orphan is not chained into `deferral_history` — allowed by C2's explicit duplicate-archive wording; both archives stand as additive evidence. ACCEPT. |
| C3 | Crash B: orphan recovery validates schema/scope/archive-present/fields, records ledger verbatim, no new archive, malformed refused; can it record defective evidence or wrong dataset/category? | MET | Probe A3: ledger raise → views stripped, orphan stands, no ledger; re-run → `RECOVERED DEFER`, `deferred/` listing unchanged, every ledger field == sidecar incl. original `deferred_at` (verbatim, nothing stamped at recovery time), idempotent after. Probe A4: sidecars for another dataset or another category are skipped (scope check :8801-8807) — no wrong-scope recovery. Probe A5: malformed-only and archive-gone sidecars refused loudly, no ledger row; probe A5/A6: with a malformed older + well-formed newer orphan, the newest `deferred_at` wins (:8840). Suite: phases 3-4, `test_defer_crash_b_state_known_recovers_from_orphan` (recovery precedes the 0/0 path), `test_defer_orphan_recovery_refuses_malformed_sidecar` incl. repair-then-recover. Defective-evidence answer: within the injected-exception crash model the sidecar+archive were written by the same run atomically, so a surviving sidecar is complete; the well-formedness gate (:8818-8826) plus archive-existence (:8814) refuse anything else. See observation F1 for the out-of-model tampering edge. |
| C4 | Re-defer crash-B residual: new archive/provenance orphaned, ledger stale, rows preserved — material for the operator's verification register? | MET as documented residual (DEFER future hardening, concur with QAQC) | Probe A7 reproduces exactly the documented shape: re-defer crash at ledger → views stripped, 2 archives stand (newest holds all rows byte-exact), ledger still on the PRIOR event whose archive exists, re-run is the idempotent no-op. No row loss, no defective evidence recorded (the ledger still points at a valid prior archive), the orphan is operator-visible on disk and in the sidecar, and the module documents the residual + operator remedy at :8649-8655. C3 scoped recovery to a *missing* ledger row (`existing is None`, :8927). Not material: ACCEPT the DEFER. |
| C5 | Normal path / history: exact bytes, line map, ledger, gate, idempotency, re-materialization chain | MET | Full battery green (837/1 skip/1 deselected; defer file 33/33). Suite pins byte-exact archive/line map/ledger fields/gate drop + `deferred_sources` section/staging-untouched/idempotent no-op/re-materialization chain to 3 archives (`test_rematerialization_new_archive_ledger_update_history_chain`). `--help` argv[0]-normalized byte-identical to `623e017` (auditor firsthand). |
| C6 | Tests/falsification: 33 tests; 5/28 at `623e017` for the right reasons; no weakening; live14/schema-10 pins honest | MET | Auditor's own falsification at base module + new test file: **5 failed / 28 passed** — the same 5 tests, failing for the right reasons: live13≠live14 pin (:320), order pin sees `['archive-blob','provenance','ledger']` with no view-rewrite event after the archive (views-first at base), `AttributeError: no _plan_dataset_view_strip`, base records a misleading 0/0 event instead of `RECOVERED DEFER`, base says "nothing to defer" with no orphan recovery. Pins: `HARVESTER_VERSION = "0.9.0-live14"` (:867), `SCHEMA_VERSION = 10` (:779), 5 literal pin sites moved, `git grep live13` leaves only history prose. Test count 30→33 (+3, one rewritten in place); no skips/xfails added. |
| C7 | Docs/truthfulness: CRASH WINDOW matches code; retirement block truthful; no false canonical sentence | MET | CRASH WINDOW paragraph :8625-8657 states the 4-step order, window A duplicate-archive allowance, window B orphan recovery, and the bounded re-defer residual — each verified against the code firsthand (probe A1/A2/A3/A7). "future hardening" note gone (grep clean). Retirement block :8342-8353 cites the HARDEN-1 ledger-aware compaction at :4042-4043 — verified: exclusion-set filter is at :4041-4045. live14 history sentence :856-863 accurate. |
| C8 | Residuals: multiple orphans newest-first; crash-model exceptions; historical probe pre-HARDEN-2 | MET | Multiple orphans: deterministic `max` by `(deferred_at, filename)` (:8840), verified firsthand (probe A5/A6). Crash model = injected writer exceptions (repo's standing model); physical fsync/power-loss durability is pre-existing `_atomic_write_blob`/`_atomic_write_json` discipline, out of this task's model. `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` unmodified (`git status` clean for it) — its views-first K1 is a pre-HARDEN-2 artifact, not a regression. |

## 4. Firsthand checks (auditor probe `harden2_audit_probe.py`, 26/26 PASS)

- **Order/durability (§1):** A1 — spy-pinned exact write sequence; archive blob bytes == removed raw segments (train then eval); survivors byte-exact; ledger sha == archive sha.
- **Crash A (§2):** A2 — rows remain in views, evidence durable, no ledger; re-run converges with an additive duplicate archive (both byte-equal), ledger at the completing event; zero row loss.
- **Crash B (§3):** A3 — recovery records every ledger field verbatim from the sidecar (including the original `deferred_at`), no second archive, idempotent; A4 — wrong-dataset and wrong-category sidecars are never recovered; A5 — malformed-only and archive-gone orphans refused with the loud warning, no ledger row; A5/A6 — malformed older + well-formed newer orphan → newest wins.
- **Re-defer residual (§4):** A7 — reproduced exactly as documented; rows preserved in the newest archive, ledger stale on the prior event, re-run no-op. Ruling: acceptable future hardening, not material.
- **Root-cause vs symptom:** the defect class was views-first durability. The fix makes the evidence durable before any view byte changes and makes both crash windows converge; a different unlucky input (CRLF/CR/LF, unterminated tail, torn/undecodable lines, multi-revision, no-sha rows, adversarial ids) is covered by the planner's byte-exact segment model and pinned by the suite (`test_defer_moves_all_rows_and_archives_them_byte_exact`, `test_defer_slug_path_safety_keeps_archives_under_deferred`, `test_defer_multi_revision_display_key`). My probe additionally confirmed an undecodable merged segment is preserved verbatim, never attributed.
- **Invariants:** leak-free splits/freshness untouched (no compaction/split code changed); provenance is now *stronger* (durable before views); idempotent re-harvest unchanged (compaction ledger filter :4041-4045 untouched, deferral no-op pinned); crash-A duplicate archives are additive evidence only, bounded by crash frequency — no new append-only/staleness/leak vector.
- **Battery:** defer file 33/33; gated battery 837 passed/1 skipped/1 deselected (87.75s); pyflakes clean; `--help` exit 0 and argv[0]-normalized byte-identical to the base module run under the same conditions.

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** CLEAN. `git status --porcelain` = exactly the 6 dispatched modified files + untracked `qa_qc/reports/HARDEN-2_*` artifacts. Module diff confined to 10 hunks (version history/`HARVESTER_VERSION`, planner + strip-helper reuse, DEFER block comments, `_recover_defer_ledger_from_orphan`, `_run_defer_source` reorder). Candidate/release package, `harvested_datasets/`, `harvester_state.db`, config, probes, historical reports: untouched. The auditor wrote only this report (probe and falsification fixtures live in `%TEMP%`, outside the repo).
- **Byte-identity:** CLEAN — `--help` argv[0]-normalized identical to base (auditor firsthand, 24,662 bytes both).
- **EOL:** CLEAN — CR=0 byte-counted on all 6 modified files.
- **Coverage:** N/A — not requested by the handoff battery.

## 6. Falsification results

Auditor's own run (no worktree registration; base module extracted via `git show 623e017:gemma_dataset_harvester.py` into `%TEMP%\harden2_falsify`, new `tests/test_defer_source.py` + `conftest.py` alongside; never `git stash`):

```
5 failed, 28 passed in 5.87s
FAILED test_defer_archive_integrity_matches_ledger_and_sidecar        '0.9.0-live13' == '0.9.0-live14' (pin)
FAILED test_defer_crash_window_write_order_and_staging_recovery       order ['archive-blob','provenance','ledger'] — no view-rewrite
                                                                      event after the archive at base (views-first)
FAILED test_plan_dataset_view_strip_is_read_only_and_strip_reuses_it  AttributeError: no _plan_dataset_view_strip at base
FAILED test_defer_crash_b_state_known_recovers_from_orphan            base records a 0/0 event; no "RECOVERED DEFER"
FAILED test_defer_orphan_recovery_refuses_malformed_sidecar           base: "nothing to defer", no warning, no recovery
```

All five fail for the right reasons (views-first order / no planner / no orphan recovery at the base); the 28 normal-path tests pass. Matches the coder's and QAQC's independent falsification runs exactly.

## 7. Findings (auditor)

No material findings. The defect class named by the task (views-first data-loss window) is eliminated at the root, both crash windows converge, recovery cannot record wrong-scope or (in-model) defective evidence, and all docs match the code.

1. [observation] `gemma_dataset_harvester.py:8808-8826` — recovery checks the sidecar's `archive_path` exists but does not re-hash the archive against `archive_sha256` nor confine `archive_path` under `deferred/`. Within the repo's injected-exception crash model the sidecar+archive were written by the same run atomically, so this is unreachable without external tampering (out of model); a tampered sidecar pointing at any existing file would be recorded. Future hardening: verify `_file_sha256(blob) == prov["archive_sha256"]` and `blob.parent == deferred_dir` before recording.
2. [observation] `tests/test_defer_source.py` — the multi-orphan newest-first selection (:8840) and the wrong-scope skip (:8801-8807) are exercised only for the single-orphan shape in the suite; the auditor verified both firsthand (probe A4/A5-A6). Suggest pinning them in the suite in a future pass.
3. [observation] `gemma_dataset_harvester.py:8993-9016` — a crash-A re-run does not chain the crashed orphan sidecar into the new archive's `deferral_history` (history is built only from the ledger row). Acceptable per C2's duplicate-archive wording; both archives stand on disk.
4. [observation] `gemma_dataset_harvester.py:8649-8655` + `:8927` — the re-defer crash-B residual (ledger stale on the prior event, rows preserved in the orphaned new archive+sidecar) is confirmed firsthand (probe A7) and documented with an operator remedy. DEFER as future hardening (predicate relaxation to `existing is not None` + orphan newer than `existing.deferred_at`); not material for the verification register: no row loss, no defective evidence, operator-visible.
5. [observation] `tests/test_remediation_r14.py:1189` — the `parallel_speed` ratio assert (>= 3.0) failed one auditor sample at 2.98x under machine load while every functional equality assert stayed green; re-run passed. Cycle samples: coder 1/1, QAQC 2/2, auditor 1F/1P. Known machine-load flake, unrelated to HARDEN-2 (R-14 parallel path untouched).
6. [observation] Crash windows are modeled as injected writer exceptions (the repo's standing model), not SIGKILL/power-loss; the fsync+os.replace durability of `_atomic_write_blob`/`_atomic_write_json` is pre-existing and untested here.
7. [observation] `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` is unmodified and its views-first K1 expectation is a pre-HARDEN-2 artifact — correctly not treated as a regression; the rewritten suite test is the authority.

REQUIRED-CHANGES: none.

SUGGESTIONS:
- Add F1's archive re-hash + `deferred/`-confinement to recovery when the crash model is ever widened (owner: future hardening task).
- Pin the multi-orphan newest-first and wrong-scope-skip shapes as suite tests (owner: future test pass).
- Consider chaining crash-A orphan sidecars into `deferral_history` for a complete event line (owner: future hardening; optional, C2 does not require it).

## 8. Open flags for the next role

- None blocking. HARDEN-2 is complete to audit standard: all 8 acceptance criteria MET, battery green, falsification 5/28 at base for the right reasons (auditor-reproduced), docs truthful, scope/EOL/byte-identity clean, residuals documented and bounded.
- Carried (non-blocking): observations F1-F6 above; the re-defer crash-B residual stays on the future-hardening list with the documented operator remedy.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: HARDEN-2 — archive-first deferral ordering + crash recovery (--defer-source)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only; wrote only this report)
BASE_COMMIT: 47b52a5 (dispatch; code-identical to handoff base 623e017 + dirty coder tree)
HEAD_AT_AUDIT: c79ed63
TREE_AT_AUDIT: 6 modified tracked, 4 untracked reports (+ this audit report)
REPORT_PATH: qa_qc/reports/HARDEN-2_iter1_audit.md
PROVIDER_SUBSTITUTION: configured `mistral` integration rejects its key (Invalid API Key);
  this audit ran opencode/mistral-large-4 (same Mistral Large 4 family as the intended
  mistral/mistral-large-latest). Independence from coder (Qwen) and QAQC (GLM family) intact.
BATTERY (auditor firsthand):
  pytest tests/test_defer_source.py -q:        PASS 33 passed (2.96s)
  pytest tests -q -m "not parallel_speed":     PASS 837 passed, 1 skipped, 1 deselected (87.75s)
  r14 parallel_speed sample:                   1 failed (ratio 2.98x < 3.0, machine-load flake,
                                               functional asserts green) / 1 passed on re-run —
                                               known flake, judged per samples, not material
  pyflakes gemma_dataset_harvester.py:        PASS exit 0
  --help:                                      PASS exit 0; argv[0]-normalized byte-identical to
                                               the 623e017 base module run firsthand (24,662 B both)
  git status/diff:                             6 files changed, 591+/120-; exactly the dispatched set
  git grep live13:                             history prose only (module :848,:8346; r16:1079)
  git grep "future hardening":                 no match
  EOL:                                         CR=0 on all 6 modified files
  coverage:                                    N/A (not requested)
  own falsification (base module + new test file in %TEMP%): 5 failed / 28 passed —
                                               same 5 tests, right reasons (views-first order,
                                               no planner, no orphan recovery, live13 pin)
  own probe (26 checks, working tree, tmp-only): ALL PASS — order, crash A convergence +
                                               duplicate archive + ledger at completing event,
                                               crash B verbatim recovery + no new archive +
                                               idempotency, wrong-scope skip, malformed and
                                               archive-gone refusal, newest-orphan selection,
                                               re-defer residual shape
CRITERIA:
  C1 order archive+provenance -> views -> ledger, one read-only plan   MET
  C2 crash A re-run converges; duplicate archive; ledger at completing event; un-chained
     orphan history ACCEPT (C2 wording allows)                          MET
  C3 crash B verbatim orphan recovery, no new archive, malformed refused;
     no wrong-scope/defective recording (in-model)                      MET
  C4 re-defer crash-B residual: rows preserved, ledger stale, documented :8649-8655 —
     DEFER future hardening, not material (no row loss, operator-visible) MET-as-residual
  C5 normal path/history byte-exact, gate, idempotency, chain          MET
  C6 33 tests; 5/28 falsify at 623e017 right reasons; live14/schema-10 pins honest MET
  C7 CRASH WINDOW matches code; retirement block truthful; no false sentence        MET
  C8 residuals (multi-orphan newest-first, crash model, historical probe)           MET
FINDINGS: 0 material; 7 observations (F1 recovery does not re-hash the archive nor
  confine archive_path under deferred/ — out-of-model tamper edge, future hardening;
  F2 multi-orphan/wrong-scope shapes probe-verified but single-orphan-only in suite;
  F3 crash-A orphan not chained into deferral_history — allowed; F4 re-defer crash-B
  residual DEFER; F5 r14 flake sample; F6 injected-exception crash model; F7 historical
  probe pre-HARDEN-2). Detail with file:line in report section 7.
REQUIRED-CHANGES: none
VERDICT: APPROVE
=== END RETURN ===
```
