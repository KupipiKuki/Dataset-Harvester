# Auditor Handoff — `DBF-G4-RELEASE-GATE` (gate after QAQC iteration 2 PASS)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-19 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester`; CA repo `C:\Git\Corpus Architect` READ-ONLY
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, no polling).
> **Precondition:** QAQC iteration 2 verdict is **PASS — CR=0** (E1–E8 MET; no
> findings); owner approved the G4 design "Gate + subset builder" (2026-12-19).
> **Binding contract:** `handoffs/DBF-G4-RELEASE-GATE_auditor_handoff.md` (§1–§4)
> applies in full; this addendum records the accurate state and inputs.

---

## 1. State at dispatch

- Base `82b2e1b` (G4 design + handoffs signed off 2026-12-19).
- **Coder iteration 1** (GLM 5.3 via Mistral CLI; single iteration): implemented
  the two action levers `--release-build SPEC.json` / `--release-gate SPEC.json`
  and the release block in `gemma_dataset_harvester.py` (+1010 lines: strict
  spec loader; build into temp+rename with consistent sqlite3 backup, approved-
  only filtered views, byte-exact staging/provenance copies, redacted
  `release_config.yaml`, exact `release_package_manifest.json`; read-only gate
  copying the package state DB to temp before opening for checks 1–8; atomic
  receipt; lever guard/registration/argparse/pre-config dispatch), additive
  pinned-list/namespace updates + 13 new cases in `tests/test_lever_guard.py`,
  README action-paragraph update, new `tests/test_release_gate.py` (130 tests
  incl. six copy-based mutants + control), operator handoff
  `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`, coder report
  `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md`.
  Coder-declared deviations to adjudicate:
  1. optional `expected_manifest_sha256` spec key accepted on BOTH levers
     (E4 check 1 requires the pin; E2's allowed-key list omitted it);
  2. missing package `harvester_state.db` = precondition `ValueError` (nothing
     written) while corrupt/unreadable DB = blocked receipt `STATE_DB_UNREADABLE`;
  3. additional non-exhaustive-list issue codes `HASH_MISMATCH`,
     `CONFIG_PATH_MISMATCH`, `STATE_DB_UNREADABLE`;
  4. gate check 8 re-checks the spec's `destination_scope` (defense in depth).
- **Architect pre-QAQC probe** `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py`
  (own synthetic candidate fixtures + full battery + 6 copy-based mutants):
  **123 passed, 0 failed** on the committed state.
- **QAQC iteration 1** (`qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa.md`): **FAIL**
  on three evidence/fence items only (E1–E6 MET; six mutants/control passed; no
  source defect reproduced):
  1. claimed CR bytes in changed/new files — **not reproducible**: a fresh
     direct byte audit (`Path(f).read_bytes().count(b"\r")`) returns 0 for every
     changed/new file; QAQC iteration 2 re-ran the byte audit and confirmed
     **CR=0 on all ten files**;
  2. probe's `handoffs/` fence flagged the committed QAQC dispatch note —
     architect fixed the probe fence to allow `handoffs/DBF-G4-RELEASE-GATE_*`
     evidence/dispatch files vs base;
  3. pre-fix worktree proof not run — architect added
     `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/pre_fix_check.py`:
     two disposable git worktrees at base `82b2e1b`; CONTROL (final overlay)
     passes five selected new release tests + `test_action_set_pinned`; PRE-FIX
     (base `gemma_dataset_harvester.py` byte-equal, only new/updated test files
     overlaid) fails behaviorally (test_help assertion; four tests
     `SystemExit: 2` on missing levers; `test_action_set_pinned` AssertionError;
     no ImportError/SyntaxError); worktrees removed 2/2. Run: 9/9 PASS.
- **QAQC iteration 2** (`qa_qc/reports/DBF-G4-RELEASE-GATE_iter2_qa.md`): **PASS —
  CR=0**, E1–E8 MET, no findings. Battery **1438 passed / 1 skipped** (baseline
  1295 passed / 1 skipped + 143 new); probe 123/0; pre-fix 9/0; mutants a–f
  killed + pristine control; direct CR byte audit 0 on every changed/new file;
  CA repo clean.
- HEAD at dispatch = commit adding this addendum + coder/QA reports. **Working
  tree artifact**: modified `README.md`, `gemma_dataset_harvester.py`,
  `tests/test_lever_guard.py`; untracked
  `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`,
  `tests/test_release_gate.py`. CA repo clean (`b66f3af`).
- Version pins unchanged: `HARVESTER_VERSION = "0.10.0-exec1c"`,
  `SCHEMA_VERSION = 11`; `pyproject.toml`/`requirements.txt`/docs untouched;
  only `tests/test_lever_guard.py` modified under tests (additive pinned
  lists/namespace/cases only).

---

## 2. Files to read

1. This addendum; `handoffs/DBF-G4-RELEASE-GATE_auditor_handoff.md` (binding
   dimensions/verdict rules/return block).
2. `CA_DATABASE_FINALIZATION_HANDOFF.md` G4 row.
3. `handoffs/DBF-G4-RELEASE-GATE_design.md`;
   `handoffs/DBF-G4-RELEASE-GATE_coder_handoff.md` (E1–E8).
4. Reports: `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md`,
   `iter1_qa.md`, `iter2_qa.md`.
5. `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`; `README.md`
   action-lever paragraph.
6. Implementation: `gemma_dataset_harvester.py` — release block from
   `RELEASE_SPEC_SCHEMA_VERSION` (~line 13225) through `_run_release_gate`
   (~line 14130): `_load_release_spec`, `_release_backup_state_db`,
   `_release_build_package`, `_release_gate_verify` (checks 1–8),
   `_release_gate_check`, `_run_release_build`, `_run_release_gate`; lever
   constants/`_ACTION_LEVERS`/`_active_action_levers`/`_lever_guard` (~10860–
   11080); argparse release options + dispatch right after `_lever_guard`
   before config read (~13700–14660). (File is ~14k lines — read only the
   relevant ranges.)
7. Tests: `tests/test_release_gate.py` (skim structure/assertions + mutants);
   `tests/test_lever_guard.py` (pinned updates + new release-lever cases).
8. Instruments (selective): `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py`,
   `pre_fix_check.py`.

---

## 3. Review dimensions & verdict rules

Follow `handoffs/DBF-G4-RELEASE-GATE_auditor_handoff.md` §3 (gate semantics,
frozen-package immutability, subset builder, CLI/lever discipline, receipt
completeness, docs/operator handoff, fences/version/tests, residual risks) and
§4 (APPROVE/REJECT; numbered acceptance-testable REQUIRED-CHANGES; SUGGESTIONS
with owner). Adjudicate the four coder deviations above and verify the
iteration-2 evidence fixes. End with the full report body and the HANDOFF
RETURN block: TASK, ROLE AUDITOR, ITERATION 1, MODE A, BASE_COMMIT `82b2e1b` +
working tree, HEAD_AT_RETURN, TREE_AT_RETURN, BATTERY, CRITERIA E1..E8
MET/UNMET, INVARIANTS [frozen-package-immutable, full-view-exit-0,
exact-approved-reconciliation, nonempty-counts, split-integrity-exact-package,
destination-scope-private-internal, build-filters-approved-only], MUTATIONS
a–f, FINDINGS, REQUIRED-CHANGES, SUGGESTIONS, UNVERIFIED, VERDICT
APPROVE|REJECT.
