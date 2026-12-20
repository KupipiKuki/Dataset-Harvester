# QAQC Handoff — `DBF-G4-RELEASE-GATE` (iteration 2; re-verification after evidence fixes)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-19 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester`; CA repo `C:\Git\Corpus Architect` READ-ONLY
> **Trigger:** QAQC iteration 1 FAIL (`qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa.md`)
> — FAILURE 1: EOL CR bytes claimed on changed/new files; FAILURE 2: probe
> returned 122/1 because its `handoffs/` fence flagged the committed QAQC
> dispatch note; FAILURE 3: pre-fix worktree regression proof not run. No source
> defect was reproduced; E1–E6 were MET and the six mutants/control passed.
> **Binding contract:** `handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff.md` and
> `handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch.md` apply; this note
> records the iteration-2 evidence fixes.

---

## 1. What changed (evidence only; no task source/test changes)

1. **EOL byte audit re-verified (FAILURE 1 not reproducible).** A fresh direct
   byte count with Python `Path(f).read_bytes().count(b"\r")` over every
   changed/new file returns **0 for every file**:
   `README.md 0, gemma_dataset_harvester.py 0, tests/test_lever_guard.py 0,
   tests/test_release_gate.py 0, handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md 0,
   qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md 0,
   qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py 0,
   handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch.md 0`.
   The probe's EOL check uses the same bytes count and reports CR=0. Please
   re-run the direct byte audit yourself
   (`python -c "from pathlib import Path; print(Path('gemma_dataset_harvester.py').read_bytes().count(b'\r'))"` etc.)
   and quote the result; if your tool still reports nonzero CR, include the
   exact command and raw bytes sample so it can be reconciled.
2. **Probe `handoffs/` fence fixed (FAILURE 2).** `probe_g4.py` now reads
   `git diff 82b2e1b --name-only -- handoffs` and accepts entries matching the
   G4 evidence/dispatch prefix `handoffs/DBF-G4-RELEASE-GATE_` (committed QAQC
   dispatch notes are expected, not coder scope drift); any other handoff
   change still fails. Expected probe result: **SUMMARY: 123 passed, 0 failed**.
3. **Pre-fix worktree proof added (FAILURE 3).**
   `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/pre_fix_check.py`
   creates two disposable git worktrees at base commit `82b2e1b`:
   - CONTROL: overlays the final working-tree `gemma_dataset_harvester.py` +
     `tests/test_release_gate.py` + `tests/test_lever_guard.py`; runs five
     selected new release-gate tests + `test_action_set_pinned` → all green.
   - PRE-FIX: keeps base `gemma_dataset_harvester.py` unchanged (verified
     byte-equal to `git show 82b2e1b:gemma_dataset_harvester.py`) and overlays
     only the new/updated test files; the same tests fail behaviorally:
     `test_help_documents_both_levers` by assertion (levers absent),
     `test_spec_destination_scope_public_refused` / `test_build_happy_path` /
     `test_gate_blocks_split_leak` / `test_build_filters_unapproved_rows` with
     `SystemExit: 2` (unrecognized `--release-gate`/`--release-build` flags on
     base), and `test_action_set_pinned` by AssertionError (pinned action set
     has 14 levers at base, 16 expected) — never ImportError/SyntaxError/
     collection error.
   - Both worktrees are created under a temp dir and removed in a `finally`;
     the script reports `worktrees removed: 2/2` (the repo has pre-existing
     unrelated legacy worktree registrations from earlier tasks; they are not
     created by this task).
   Architect-observed run: **SUMMARY: 9 passed, 0 failed**.

No implementation/test/doc file changed since QAQC iteration 1:
battery remains **1438 passed / 1 skipped**; pyflakes 0; help/version/fences
unchanged; CA repo clean.

## 2. State at dispatch

- HEAD = commit adding this note + updated `probe_g4.py` + `pre_fix_check.py`.
  Working tree unchanged from QAQC iter1: modified `README.md`,
  `gemma_dataset_harvester.py`, `tests/test_lever_guard.py`; untracked
  `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`,
  `tests/test_release_gate.py`, coder report, and QA reports/evidence.
  CA repo clean (`b66f3af`).

## 3. Your iteration-2 checks

1. Run `python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py`
   → require `SUMMARY: 123 passed, 0 failed`; quote summary + scope/fence PASS
   lines + mutants/control.
2. Run `python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/pre_fix_check.py`
   → require `SUMMARY: 9 passed, 0 failed`; quote CONTROL, PRE-FIX red lines
   (assertion/SystemExit, no import/syntax), pre-fix module equality, worktrees
   removed.
3. Re-run the direct CR byte audit on every changed/new file and quote actual
   counts (expected 0 for each); re-confirm battery/fences/CA-clean/scope
   (`python -m pytest tests -q` 1438 passed / 1 skipped; pyflakes 0; help;
   version pins; `git diff 82b2e1b -- pyproject.toml requirements.txt docs`
   empty; only `tests/test_lever_guard.py` modified under tests; CA clean).
4. Confirm no task source/test/doc file changed since your iteration-1 review
   (git status/diff), and that the six copy-based mutants remain valid kills
   with a pristine control.

Write `C:\Git\Dataset Harvester\qa_qc\reports\DBF-G4-RELEASE-GATE_iter2_qa.md`;
end it and your chat reply with the exact `=== HANDOFF RETURN ===` block
(ITERATION 2): TASK / ROLE QAQC / ITERATION 2 / MODE A / BASE_COMMIT `82b2e1b`
+ working tree / HEAD_AT_RETURN / TREE_AT_RETURN / REPORT_PATH / BATTERY
(pytest counts, pyflakes, help, version pins, ca-clean, scope, eol) / PROBE
(probe_g4 123/0 + pre_fix_check 9/0 + mutants a–f + control) / HAND_CHECKS
(prior FAILURES 1–3 resolved + iter2 dispatch §3 items 1–4) / CRITERIA E1..E8
MET/UNMET with evidence / MUTANTS a–f + control / FINDINGS (file:line) /
VERDICT PASS|FAIL. If PASS state CR=0. Before returning verify CA repo empty.
