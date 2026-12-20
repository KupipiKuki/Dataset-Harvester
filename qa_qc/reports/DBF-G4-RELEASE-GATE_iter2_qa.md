# DBF-G4-RELEASE-GATE iteration 2 — QAQC report

## 1. Header
Task: DBF-G4-RELEASE-GATE — whole-view release gate + subset builder. Role: QAQC (GPT-6 Luna; independent from coder). Mode: A. Base `82b2e1b` + working tree; HEAD `0b1209b`. No task source/test/config edits by QAQC.

## 2. Commands run + trimmed output

Probe command `python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py`:
```
PASS  fences: only G4 evidence/dispatch files changed under handoffs/ (committed or working tree) -- ['handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch.md', 'handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch_iter2.md']
PASS  EOL: CR=0 on every changed/new file -- {}
PASS  mutants: pristine control passes all six kill tests -- exit codes=[0, 0, 0, 0, 0, 0]
PASS  mutant (a) public destination scope accepted killed -- rc=1 selector=test_spec_destination_scope_public_refused
PASS  mutant (b) nonempty-view check skipped killed -- rc=1 selector=test_gate_blocks_empty_view
PASS  mutant (c) split-leak check skipped killed -- rc=1 selector=test_gate_blocks_split_leak
PASS  mutant (d) approved-ledger reconciliation skipped killed -- rc=1 selector=test_gate_blocks_extra_contributor
PASS  mutant (e) manifest sha256 verification skipped killed -- rc=1 selector=test_gate_blocks_tampered_release_config
PASS  mutant (f) build copies unfiltered views killed -- rc=1 selector=test_build_filters_unapproved_rows
SUMMARY: 123 passed, 0 failed
```
Probe also passed synthetic build, filtered views, manifest/receipt, pass/block matrices, package read-only snapshots, split leak/ownership, empty/orphan/export gate, relocation and spec/guard checks.

Pre-fix command `python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/pre_fix_check.py`:
```
PASS  disposable git worktrees created at base commit -- 2 worktrees at 82b2e1b
PASS  CONTROL: final implementation passes all selected new tests + lever-set pin -- release exit codes=[0, 0, 0, 0, 0] lever_pin=0
PASS  PRE-FIX worktree keeps the pre-fix module (base gemma_dataset_harvester.py unchanged)
PASS  PRE-FIX red behaviorally: test_help_documents_both_levers -- rc=1 :: E assert '--release-build' in ...
PASS  PRE-FIX red behaviorally: test_spec_destination_scope_public_refused -- rc=1 :: E SystemExit: 2
PASS  PRE-FIX red behaviorally: test_build_happy_path -- rc=1 :: E SystemExit: 2
PASS  PRE-FIX red behaviorally: test_gate_blocks_split_leak -- rc=1 :: E SystemExit: 2
PASS  PRE-FIX red behaviorally: test_build_filters_unapproved_rows -- rc=1 :: E SystemExit: 2
PASS  PRE-FIX red behaviorally: test_action_set_pinned (missing release levers) -- rc=1 :: E AssertionError: ...
worktrees removed: 2/2 (pre-existing unrelated registrations may remain in the repo)
SUMMARY: 9 passed, 0 failed
```
No import/syntax/collection failures. Pre-fix module byte equality passed.

`python -m pytest tests -q`:
```
1438 passed, 1 skipped in 283.40s (0:04:43)
```
`python -m pyflakes gemma_dataset_harvester.py tests`: exit 0, no findings. `python gemma_dataset_harvester.py --help`: exit 0; both levers documented. Version output: `0.10.0-exec1c 11`.

Direct byte audit using `Path(f).read_bytes().count(b"\r")` (executed equivalent using `bytes([13])`):
```
README.md: 0
gemma_dataset_harvester.py: 0
tests/test_lever_guard.py: 0
tests/test_release_gate.py: 0
handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md: 0
qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md: 0
qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py: 0
qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/pre_fix_check.py: 0
handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch.md: 0
handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch_iter2.md: 0
```
Scope: `git diff 82b2e1b -- pyproject.toml requirements.txt docs` empty. Only `tests/test_lever_guard.py` modified under tests; `test_release_gate.py` is new, no weakened assertions. CA status empty. Working tree shows 3 modified task files and untracked operator handoff, coder report, iter1 QA report, release-gate test; dispatch/evidence additions are committed since base. No implementation/test/doc changes since iter1 review.

## 3. Per-criterion table
| Criterion | Verdict | Evidence |
|---|---|---|
| E1 | MET | Probe guard, pre-config dispatch; help documents both standalone levers. |
| E2 | MET | Strict spec validation matrix for both levers, scope, types, contributors and pins. |
| E3 | MET | Synthetic approved-only build, byte-exact sidecars, DB backup, redaction, manifest, source untouched, lock exit 2. |
| E4 | MET | Pass/block matrix, immutable package, split integrity and relocation checks. |
| E5 | MET | Receipt shape/status/exit and contributor reconciliation checked. |
| E6 | MET | Operator handoff and README accurate; fenced docs unchanged. |
| E7 | MET | Mutants a-f killed, control passes; pre-fix worktree tests fail behaviorally on base. |
| E8 | MET | Suite 1438/1, pyflakes 0, help/version, CA/scope clean and CR=0. |

## 4. Firsthand checks
1. Probe 123/0; fixed handoffs fence passed; EOL fence passed; mutants/control as quoted.
2. Pre-fix check 9/0; control passes; pre-fix module byte-equal to base; expected assertion/SystemExit red failures; 2/2 created worktrees removed.
3. Battery and fences reproduced directly; byte audit is zero across all ten changed/new files checked; CA clean.
4. Compared status and source/test/doc state with iter1 review: no task implementation/test/doc change since then; only dispatch/evidence additions. Mutant results remain valid.

## 5. Scope / byte-identity / EOL / coverage
No QAQC source/test/config/CA edits. pyproject, requirements, docs untouched. Direct CR audit zero. Existing assertions retained; no dependency/version/schema drift.

## 6. Falsification results
Control PASS (six kill tests green). (a) public scope — KILLED `test_spec_destination_scope_public_refused`; (b) nonempty check — KILLED `test_gate_blocks_empty_view`; (c) split leak — KILLED `test_gate_blocks_split_leak`; (d) reconciliation — KILLED `test_gate_blocks_extra_contributor`; (e) manifest hash — KILLED `test_gate_blocks_tampered_release_config`; (f) unfiltered build — KILLED `test_build_filters_unapproved_rows`.

## 7. Failures (QAQC)
None. Iter1 failures 1-3 are resolved: direct CR audit zero; probe 123/0 with fixed handoff fence; pre-fix worktree control passes and tests fail behaviorally against byte-equal base, with 2/2 cleanup.

## 8. Open flags for next role
None; auditor may proceed.

## 9. === HANDOFF RETURN ===
=== HANDOFF RETURN ===
TASK: DBF-G4-RELEASE-GATE — whole-view release gate + subset builder
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 82b2e1b + working tree
HEAD_AT_RETURN: 0b1209b
TREE_AT_RETURN: 3 modified, 4 untracked task/evidence files; dispatch/pre-fix evidence committed since base
REPORT_PATH: C:/Git/Dataset Harvester/qa_qc/reports/DBF-G4-RELEASE-GATE_iter2_qa.md
BATTERY:
  pytest: PASS 1438 passed / 1 skipped
  pyflakes: PASS exit 0
  help: PASS both levers documented
  version-pins: PASS 0.10.0-exec1c / schema 11
  ca-clean: PASS
  scope: CLEAN; only lever-guard existing test modified; docs/deps fences pass
  eol: PASS CR=0 on every changed/new file
PROBE: PASS probe_g4.py 123/0; pre_fix_check.py 9/0; mutants a-f killed and control green
HAND_CHECKS:
  iter1 FAILURE 1: RESOLVED — direct byte audit reports CR=0 on all ten files
  iter1 FAILURE 2: RESOLVED — handoffs fence PASS; probe SUMMARY 123/0
  iter1 FAILURE 3: RESOLVED — pre-fix worktree behavioral failures, module equality, 2/2 removed
  iter2 dispatch item 1: PASS probe 123/0; fence, mutants and control verified
  iter2 dispatch item 2: PASS pre_fix_check 9/0; behavioral red lines, equality and cleanup verified
  iter2 dispatch item 3: PASS battery, help/version, fences, direct EOL and CA-clean verified
  iter2 dispatch item 4: PASS no task-file changes since iter1; mutants/control valid
CRITERIA:
  E1: MET — guard/help/pre-config dispatch verified
  E2: MET — strict spec matrix and pins verified
  E3: MET — approved-only build, backup, redaction and manifest verified
  E4: MET — blocked/pass matrix, receipt and immutability verified
  E5: MET — receipt fields/reconciliation verified
  E6: MET — operator handoff/README and fences verified
  E7: MET — mutants/control plus pre-fix behavioral worktree proof
  E8: MET — suite, pyflakes, help/version, CA, scope and CR=0
MUTANTS:
  (a): KILLED — public scope refusal
  (b): KILLED — empty-view check
  (c): KILLED — split-leak check
  (d): KILLED — ledger reconciliation
  (e): KILLED — manifest hash verification
  (f): KILLED — approved-only build filtering
  control: PASS — all six intended kill tests green
FINDINGS: None
VERDICT: PASS — CR=0
=== HANDOFF RETURN ===
