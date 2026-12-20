# DBF-G4-RELEASE-GATE iteration 1 — QAQC report

## 1. Header
- Task: DBF-G4-RELEASE-GATE — whole-view release gate + subset builder
- Role: QAQC (independent review; coder GLM 5.3, QAQC GPT-6 Luna)
- Mode: A (repo access)
- Base: `82b2e1b`; HEAD at return: `2fc50e6`
- Date: 2026-12-19; working tree remains dirty; no source/test/config changes made by QAQC.

## 2. Commands run + trimmed output

### Probe
Command: `python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py`

Output included:
```
PASS  battery: pytest suite passes ... -- 1438 passed, 1 skipped in 274.44s
PASS  battery: pyflakes 0 -- exit=0
PASS  battery: --help exits 0 and documents --release-build/--release-gate
PASS  battery: HARVESTER_VERSION/SCHEMA_VERSION unchanged -- 0.10.0-exec1c/11
FAIL  fences: only the new G4 operator handoff may appear under handoffs/ -- ['handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch.md']
...
PASS  E4: relocated package ... CONFIG_PATH_MISMATCH
PASS  mutants: pristine control passes all six kill tests -- exit codes=[0, 0, 0, 0, 0, 0]
PASS  mutant (a) ... killed
PASS  mutant (b) ... killed
PASS  mutant (c) ... killed
PASS  mutant (d) ... killed
PASS  mutant (e) ... killed
PASS  mutant (f) ... killed
SUMMARY: 122 passed, 1 failed
```
The sole probe failure is a stale probe fence: the dispatch explicitly says the architect-added `DBF-G4-RELEASE-GATE_qaqc_handoff_dispatch.md` is at dispatch and HEAD; it is not coder scope drift. Nevertheless the probe did not meet its expected 123/0 result.

### Full suite
`python -m pytest tests -q`:
```
1438 passed, 1 skipped in 178.93s (0:02:58)
```

### Pyflakes, help, versions
`python -m pyflakes gemma_dataset_harvester.py tests`: exit 0, no findings.
`python gemma_dataset_harvester.py --help`: exit 0; both `--release-build SPEC_JSON` and `--release-gate SPEC_JSON` appear with standalone/read-only and exit descriptions.
Version query output: `0.10.0-exec1c 11`.

### Scope / CA
`git status --porcelain -uall`: 3 modified (`README.md`, `gemma_dataset_harvester.py`, `tests/test_lever_guard.py`); 3 untracked coder files (`handoffs/..._operator_handoff.md`, coder report, `tests/test_release_gate.py`). The architect-added dispatch + probe are also untracked but expected dispatch artifacts. `git diff --stat 82b2e1b` includes those two architect artifacts as well. `git diff 82b2e1b -- pyproject.toml requirements.txt docs` was empty. Only existing test file modified is `tests/test_lever_guard.py`; its diff is additive (pinned list, namespace, cases; no removed test function/assertions). CA repo status was empty.

### EOL audit
Independent byte count of carriage returns on changed/new files returned:
```
README.md: 2; gemma_dataset_harvester.py: 37; tests/test_lever_guard.py: 1;
tests/test_release_gate.py: 2; handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md: 0;
qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md: 0;
probe_g4.py: 2; qaqc_handoff_dispatch.md: 1
```
This violates the required CR=0 discipline (including code and new test file). The probe's EOL check reported clean, but direct byte inspection contradicts it; coder report also overclaims CR=0.

## 3. Per-criterion table
| Criterion | Verdict | Evidence |
|---|---|---|
| E1 | MET | CLI/help, guard checks and pre-config dispatch verified by full suite/probe; release dispatch occurs immediately after guard at code around 14629. |
| E2 | MET | Probe spec matrix rejects public, unknown/missing keys, wrong types, duplicate contributors and invalid pins; optional manifest pin deviation is coherent with E4. |
| E3 | MET | Probe synthetic build verified approved-only filtered views, sidecar byte-copy, DB integrity, config redaction, manifest, source untouched, lock exit 2. |
| E4 | MET | Probe pass and blocked cases; relocation blocks with CONFIG_PATH_MISMATCH; package snapshot unchanged. Missing DB as precondition follows inability to run DB-backed checks. |
| E5 | MET | Probe receipt shape and deterministic-except-timestamp checks; successful receipt reconciles contributors and split hashes. |
| E6 | MET | Operator handoff and README action paragraph inspected; workflow, private scope, exit 0/3/2, receipt, immutability and export-check/CA ledger relation represented. |
| E7 | UNMET evidence requirement | Six copy mutants and pristine control all reproduced in probe. Required new-tests-against-pre-fix Git worktree check was NOT RUN; prohibited from adding/copying tests into a worktree under no-test-edit rule. |
| E8 | UNMET | Main pytest/pyflakes/help/version/CA/scope pass, but CR audit fails; probe expected 123/0 instead produced 122/1. |

## 4. Firsthand checks
1. Probe output quoted above: all adversarial suite checks and mutants passed; final probe exit was 1 due stale architect fence assertion. The test suite embedded in it passed 1438/1.
2. Reproduced all required battery/fences; exact outputs recorded above. The test_lever_guard diff is additive. Direct EOL byte audit found CR bytes despite probe/coder clean claims.
3. Read spec loader/build/backup/gate checks 1–8/receipt/dispatch, test additions, operator handoff and README diff. No fixture-name or probe-specific special-casing observed in release logic; build filters on approved `(dataset_id, revision)` pairs per category, gate derives checks from spec/package. The documented optional `expected_manifest_sha256` is used by both levers; further issue codes are non-exhaustive; check 8 repeats scope validation. No swallowed verification exceptions observed in reviewed gate path; malformed view faults become issues and SQLite failure is blocked.
4. Probe independently built a synthetic candidate/package and checked manifest/receipt; tampered package blocked with exit 3/HASH_MISMATCH; missing approved contributor blocked MISSING_CONTRIBUTOR; split leak blocked SPLIT_LEAK; before/after package snapshots equal; relocated package blocked CONFIG_PATH_MISMATCH; invalid spec/public scope refused before writes.
5. Probe receipts showed a nonempty private candidate passed exit 0 with exact contributor row reconciliation and split_integrity `ok: true`; unresolved policy, missing/extra contributors, row mismatch, empty eval, orphan row and view failures blocked with issues. Empty package/view blocked.
6. Binding §3 E1–E7: E1–E6 evidenced as above; E7 mutations pass but pre-fix worktree proof absent. E8 battery/fences: suite and pyflakes pass, help/version/CA/scope pass, EOL fails.
7. No worktree proof was performed. Therefore do not treat coder's mutant results as a pre-fix test failure proof; they establish only the specified copy-mutant kills.

## 5. Scope / byte-identity / EOL / coverage
No QAQC edits outside this report. Fenced pyproject/requirements/docs unchanged; CA repository clean. Existing lever-guard assertions retained. Package read-only checks passed in probe. EOL discipline is broken by CR bytes on listed changed/new files. No raw log artifacts were written; quoted outputs are from direct command output.

## 6. Falsification results
- Pristine control: PASS (all six intended kill tests exit 0).
- (a) public scope accepted: KILLED, selector `test_spec_destination_scope_public_refused`.
- (b) nonempty check skipped: KILLED, `test_gate_blocks_empty_view`.
- (c) split leak skipped: KILLED, `test_gate_blocks_split_leak`.
- (d) reconciliation skipped: KILLED, `test_gate_blocks_extra_contributor`.
- (e) manifest file hash check skipped: KILLED, `test_gate_blocks_tampered_release_config`.
- (f) unfiltered build views: KILLED, `test_build_filters_unapproved_rows`.

## 7. Failures (QAQC)
1. **EOL violation / false clean claim.** Direct `Path.read_bytes().count(b"\r")` returned nonzero for README.md (2), `gemma_dataset_harvester.py` (37), `tests/test_lever_guard.py` (1), `tests/test_release_gate.py` (2), and architect probe/dispatch (2/1). This contradicts the CR=0 acceptance fence and coder claim. Required change: normalize coder-owned changed/new artifacts to UTF-8/LF (without altering unrelated content), ensure CR=0 on each, and rerun byte audit; reconcile architect probe/dispatch separately without changing them as part of coder scope.
2. **Probe returns failure.** Probe summary is `122 passed, 1 failed`, not expected `123 passed, 0 failed`; failing check falsely treats the explicitly expected architect dispatch handoff as forbidden. Required change: correct the probe's scope allowlist/assertion to include the dispatch artifact (or exclude architect-owned dispatch artifacts), then rerun and show 123/0. This is an evidence-instrument defect, not source scope drift.
3. **Required pre-fix worktree proof absent.** Six mutant tests passed as copy-based kills, but I did not establish that new regression tests fail against pre-fix `82b2e1b` in a git worktree. Required change: run the new tests against the pre-fix commit in a separate git worktree and show behavioral failures for intended assertions (without stash or modifying CA); otherwise explicitly record inability and retain FAIL.

## 8. Open flags for next role
Re-run the complete battery/probe after EOL and probe-scope corrections. Produce the required pre-fix worktree evidence. No other source defect was independently reproduced.

## 9. === HANDOFF RETURN ===
=== HANDOFF RETURN ===
TASK: DBF-G4-RELEASE-GATE — whole-view release gate + subset builder
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 82b2e1b + working tree
HEAD_AT_RETURN: 2fc50e6
TREE_AT_RETURN: 3 modified, 3 untracked coder files + architect dispatch/probe artifacts
REPORT_PATH: C:\Git\Dataset Harvester\qa_qc\reports\DBF-G4-RELEASE-GATE_iter1_qa.md
BATTERY:
  pytest: PASS 1438 passed / 1 skipped
  pyflakes: PASS exit 0
  help: PASS both levers documented
  version-pins: PASS 0.10.0-exec1c / schema 11
  ca-clean: PASS
  scope: coder set CLEAN; architect dispatch/probe expected
  eol: FAIL CR bytes present (README 2, module 37, lever tests 1, release tests 2; architect artifacts also CR)
PROBE: FAIL 122 passed, 1 failed (stale fence); battery, build/gate matrices and mutants a-f/control otherwise PASS
HAND_CHECKS:
  dispatch §3.1: probe executed; expected checks mostly pass; summary 122/1 due stale dispatch-file fence
  dispatch §3.2: suite 1438/1, pyflakes 0, help/version correct, scope/doc fences clean, CA clean; EOL fails
  dispatch §3.3: release code/docs reviewed; deviations adjudicated; no fixture special-casing seen
  dispatch §3.4: synthetic build/tamper/missing contributor/leak/immutability/relocation/precondition checks pass
  dispatch §3.5: pass receipt exact and nonempty; unresolved/empty cases blocked
  binding §3.1: MET guard/help/order; E1
  binding §3.2: MET strict spec matrix; E2
  binding §3.3: MET approved-only build/backup/config/manifest; E3
  binding §3.4: MET read-only gate/receipt/issues; E4/E5
  binding §3.5: MET docs and README; E6
  binding §3.6: UNMET required pre-fix worktree proof; mutant copies pass
  binding §3.7: UNMET EOL fence; other battery checks pass
CRITERIA:
  E1: MET — help/guard/pre-config dispatch verified
  E2: MET — strict matrix and pin validation reproduced
  E3: MET — synthetic build and approved filtering verified
  E4: MET — pass/block matrix, immutable package, relocation verified
  E5: MET — receipt shape/reconciliation verified
  E6: MET — operator handoff and README accurate
  E7: UNMET evidence — pre-fix worktree failure proof not run
  E8: UNMET — CR=0 fails; probe summary not 123/0
MUTANTS:
  (a): KILLED — public scope refusal test
  (b): KILLED — empty view test
  (c): KILLED — split leak test
  (d): KILLED — extra contributor test
  (e): KILLED — tampered config manifest hash test
  (f): KILLED — approved-only filter test
  control: PASS — all six kill tests green
FINDINGS:
  gemma_dataset_harvester.py: changed file contains 37 CR bytes (EOL fence)
  tests/test_release_gate.py: changed file contains 2 CR bytes (EOL fence)
  probe_g4.py: stale handoffs allowlist causes sole probe failure
VERDICT: FAIL
=== HANDOFF RETURN ===


