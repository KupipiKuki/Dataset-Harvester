# QAQC Handoff — `DBF-G4-RELEASE-GATE` (iteration 1; dispatched after coder return)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-19 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester`; CA repo `C:\Git\Corpus Architect` READ-ONLY
> **Binding contract:** `handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff.md` (§1–§5)
> and the design `handoffs/DBF-G4-RELEASE-GATE_design.md` apply in full. This
> dispatch note records the accurate state, the executable probe and explicit
> hand-checks.

---

## 1. State at dispatch

- Base `82b2e1b` (G4 design+handoffs signed off 2026-12-19). Coder iteration 1
  (GLM 5.3 via Mistral CLI) changed exactly:
  - modified `gemma_dataset_harvester.py` (+1010 lines: release spec loader,
    build, gate, receipt, levers/guard/argparse/pre-config dispatch),
    `tests/test_lever_guard.py` (additive pinned-list/namespace/single-dict +
    13 release-lever refusal cases), `README.md` (action-lever paragraph only);
  - new `tests/test_release_gate.py` (130 tests incl. six copy-based mutants +
    control), `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`,
    `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md`.
- Coder report:
  `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md` (battery **1438 passed /
  1 skipped**, pyflakes 0, `--help` documents both levers, version pins
  `0.10.0-exec1c` / schema 11 unchanged, CA repo clean, CR=0).
- Coder-documented deviations to adjudicate (verify in code):
  1. `expected_manifest_sha256` is accepted as an OPTIONAL spec key on BOTH
     levers (E4 check 1 requires the pin; E2's allowed-keys list omitted it).
  2. A MISSING package `harvester_state.db` is a precondition `ValueError`
     (nothing written) rather than a blocked receipt; a corrupt/unreadable DB
     still yields a blocked receipt (`STATE_DB_UNREADABLE`).
  3. Additional non-exhaustive-list issue codes: `HASH_MISMATCH`,
     `CONFIG_PATH_MISMATCH`, `STATE_DB_UNREADABLE`.
  4. Gate check 8 re-checks the SPEC's `destination_scope` (defense in depth).
- HEAD at dispatch = commit adding this note + `probe_g4.py`. **Working tree**
  (reviewed artifact): the 3 modified + 3 new coder files above remain
  uncommitted/untracked. CA repo clean.
- Architect-observed battery: `python -m pytest tests -q` → **1438 passed / 1
  skipped**; `python -m pyflakes gemma_dataset_harvester.py tests` → 0;
  `python gemma_dataset_harvester.py --help` → both levers; `HARVESTER_VERSION
  == "0.10.0-exec1c"`, `SCHEMA_VERSION == 11`; pyproject/requirements/docs
  untouched; CR=0.

---

## 2. Executable instrument (architect-written; run it, don't trust it blindly)

`qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py` — run from
the Harvester repo root:
`python qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa_evidence/probe_g4.py`
(expected **SUMMARY: 123 passed, 0 failed**; includes the full pytest battery,
so it runs several minutes). Self-contained synthetic candidates; covers:
battery/fences/scope/docs/test-integrity/EOL/CA-clean; lever-guard pre-work
refusals and pre-config dispatch; strict spec validation matrix over both
levers + source_config asymmetry + missing/invalid spec files; build happy
path (subprocess from a cwd lacking categories.yaml, layout, filtered views,
byte-exact staging/provenance, consistent DB backup, redacted `api_key`
(secret absent from every package file), exact manifest, source untouched,
temp cleanup, default sibling + custom report path, empty existing package dir,
two categories); build refusals (non-empty/file package_dir, invalid/missing
source config/DB/view, unknown category, source lock → exit 2); gate happy
path + deterministic-except-timestamp + read-only package snapshot; pinned
spec pass; blocked matrix (tampered config, changed view bytes, corrupt view
line, extra/missing file, manifest file-hash tamper, manifest public scope,
manifest categories mismatch, wrong expected view/manifest pins, approved
ledger extra/missing/rows/wrong-revision, policy-blocked export gate,
split-leak, split-ownership missing/mismatch, orphan row, empty eval view,
relocation `CONFIG_PATH_MISMATCH`) with exit 3 + sorted issues + receipt
blocks; gate precondition ValueErrors; six independent copy-based mutants (a–f)
+ pristine control.

---

## 3. Mandatory independent hand-checks (quote real output)

1. Run the probe; quote its SUMMARY, key PASS lines (battery, build happy,
   blocked matrix incl. split leak/ownership/empty/orphan/export-gate,
   read-only snapshot, relocation, mutants a–f + control).
2. Reproduce battery/fences yourself: `python -m pytest tests -q` (expect 1438
   passed / 1 skipped); `python -m pyflakes gemma_dataset_harvester.py tests`
   (0); `python gemma_dataset_harvester.py --help`; version constants; `git
   diff 82b2e1b -- pyproject.toml requirements.txt docs` empty; only
   `tests/test_lever_guard.py` modified under tests (new test_release_gate.py);
   `git status --porcelain -uall`; CA repo clean; CR=0. Check
   `tests/test_lever_guard.py` changes are additive (no weakened assertion).
3. Read the release block in `gemma_dataset_harvester.py` (spec loader, build,
   backup, gate verify checks 1–8, receipt, lever guard/registration/dispatch
   ordering), `tests/test_release_gate.py` (skim matrix + mutants),
   `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`, README diff. Verify
   E1–E7 truthfulness and the deviations above.
4. Independently execute (your own script or targeted calls under
   `qa_qc/reports/`; quote output) at least: a fresh synthetic candidate →
   build → inspect package + manifest + receipt; tamper a package file →
   blocked exit 3; approve a contributor absent from views → MISSING; split
   leak (same `full_code` in train and eval) → SPLIT_LEAK; package bytes
   identical before/after gate; relocated package → blocked
   CONFIG_PATH_MISMATCH; gate with bad spec/public scope → bounded ValueError
   nothing written.
5. Completion witnesses: nonempty private candidate full views pass gate exit 0
   with exact approved contributor/hash reconciliation; mixed/unresolved
   contributor or view failure exits 3 with issues; `pass-to-architect` with
   zero approvals is not a release concern here (CA gate), but an empty/zero
   package is blocked (EMPTY_VIEW/EXPORT_GATE_BLOCKED). Quote the receipts.

---

## 4. Verdict rules & return contract

Follow `handoffs/DBF-G4-RELEASE-GATE_qaqc_handoff.md` §4–§5. PASS only if E1–E8
are independently evidenced, the frozen package is never mutated by the gate,
the builder filters to approved contributors only, the gate enforces full-view
exit-0 semantics + nonempty counts + exact ledger/hash reconciliation + split
integrity + private-internal scope, blocked receipts/issues and exit 0/3/2 hold,
docs are truthful, and fences/battery/mutants are clean. FAIL for any material
defect with a reproduction and an acceptance-testable required change.

Write `C:\Git\Dataset Harvester\qa_qc\reports\DBF-G4-RELEASE-GATE_iter1_qa.md`;
end the file and your chat reply with the exact `=== HANDOFF RETURN ===` block
from the binding QAQC handoff §5 (TASK / ROLE QAQC / ITERATION 1 / MODE A /
BASE_COMMIT `82b2e1b` + working tree / HEAD_AT_RETURN / TREE_AT_RETURN /
REPORT_PATH / BATTERY (pytest counts, pyflakes, help, version pins, ca-clean,
scope, eol) / PROBE (checks + result; mutants a–f + control) / HAND_CHECKS (one
line per dispatch §3 item 1–5 and binding §3 item 1–7) / CRITERIA E1..E8
MET/UNMET with evidence / MUTANTS a–f + control / FINDINGS (file:line) /
VERDICT PASS|FAIL). If PASS state CR=0. Before returning verify the CA repo
`git -C C:\Git\Corpus Architect status --porcelain` is empty.
