# Auditor Handoff — `DBF-G4-RELEASE-GATE` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** at dispatch, after QAQC PASS (architect, session model)
> **Repo:** `C:\Git\Dataset Harvester` (base: the design+handoffs commit; CA repo
> `C:\Git\Corpus Architect` READ-ONLY)
> **Precondition:** QAQC verdict is **PASS**; owner approved the G4 design
> "Gate + subset builder" (`handoffs/DBF-G4-RELEASE-GATE_design.md`).
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, no polling).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna).
Final architectural gate for G4. Do not repair; APPROVE or REJECT with numbered
findings. Read-only: no tracked file modified; the adapter proves tree unchanged.

---

## 2. Inputs

- Agreement G4 row: `CA_DATABASE_FINALIZATION_HANDOFF.md`.
- Design: `handoffs/DBF-G4-RELEASE-GATE_design.md`.
- Contract: `handoffs/DBF-G4-RELEASE-GATE_coder_handoff.md` (E1–E8).
- Coder report + QAQC report:
  `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_{coder,qa}.md`.
- Operator handoff: `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`;
  `README.md` action-lever paragraph; `--help` strings.
- Implementation: `gemma_dataset_harvester.py` (release levers, spec validation,
  build, gate, receipt), `tests/test_release_gate.py`,
  `tests/test_lever_guard.py` (additive pinned updates only).

---

## 3. Review dimensions

1. **Gate semantics (agreement G4).** Release only a frozen package whose full
   intended views pass export-check with exit 0 semantics (zero unresolved
   contributors, zero view failures), nonempty counts per in-scope category/
   view, exact reconciliation to the approved ledger (dataset/category/revision/
   rows), hash reconciliation (manifest/files/views/expected pins), split
   integrity across the exact package (train/eval content-hash disjointness +
   state DB `content_index` ownership agreement), destination scope
   `private-internal` only; blocked → exit 3 + receipt issues; passed → 0.
2. **Frozen package immutability.** Gate is read-only over `package_dir`: state
   DB copied to temp before opening; no lock/report/config written inside; no
   report_path inside package; package bytes identical after gate.
3. **Subset builder.** Builds an isolated frozen package from the source
   candidate: consistent SQLite backup, filtered views (approved contributors
   only), byte-exact staging/provenance copies for those contributors,
   validate_config-valid `release_config.yaml` with absolute package paths and
   redacted `api_key`, complete `release_package_manifest.json` (all files
   except manifest hashed), atomic staging rename / no partial package; source
   run-lock held → exit 2; source untouched; build runs the gate and returns
   its code.
4. **CLI/lever discipline.** `--release-build`/`--release-gate` are standalone
   action levers dispatched before config read; lever guard refuses combos/
   knobs/modifiers pre-work; `--help` documents both; test_lever_guard updates
   additive, no weakened assertion.
5. **Receipt completeness/truthfulness.** `release_gate_report.json` fields
   match the design; deterministic keys, LF, allow_nan=False; issues sorted and
   empty iff passed; blocked receipts carry the expected issue codes/reasons.
6. **Docs/operator handoff.** Operator handoff truthful/complete; README
   accurate; no other docs changed.
7. **Fences/version/tests.** HARVESTER_VERSION `0.10.0-exec1c`, SCHEMA_VERSION
   11, pyproject/requirements untouched, CA clean, no new dependency, CR=0,
   full suite green (1295 passed / 1 skipped + new), pyflakes 0, six copy-based
   mutants validly killed + pristine control.
8. **Residual risks.** Absolute `release_config.yaml` paths vs package relocation;
   generated_at non-determinism; large-package performance/report size bounds;
   duplicate content across categories in the same split; provenance sidecar v2
   requirements when staging copied; report_path defaults; source candidate
   changes during build (lock); build temp cleanup on exceptions.

---

## 4. Verdict rules

**APPROVE** only if the release gate enforces full-view exit-0 semantics,
nonempty counts, exact approved-ledger/hash reconciliation, split integrity,
private-internal scope, and frozen-package immutability; the subset builder
produces a correct isolated frozen package filtered to approved contributors;
receipt/docs/lever-guard/fences/tests/mutants are clean; and no material defect
survives. **REJECT** for: gate passing an unresolved/blocked contributor, view
failure, empty view, split leak, ownership mismatch, non-private scope, extra/
missing contributor/revision/rows mismatch, or mutated frozen package; build
including unapproved rows or mutating the source; backend/fence/version/test
drift — with numbered acceptance-testable REQUIRED-CHANGES and reproduction/
citation. Suggestions (taste/carries) list the owner. Return the full report
body in chat and end with the HANDOFF RETURN block: TASK, ROLE AUDITOR,
ITERATION 1, MODE A, BASE_COMMIT, HEAD_AT_RETURN, TREE_AT_RETURN, BATTERY,
CRITERIA E1..E8 MET/UNMET, INVARIANTS [frozen-package-immutable,
full-view-exit-0, exact-approved-reconciliation, nonempty-counts,
split-integrity-exact-package, destination-scope-private-internal,
build-filters-approved-only], MUTATIONS a–f, FINDINGS, REQUIRED-CHANGES,
SUGGESTIONS, UNVERIFIED, VERDICT APPROVE|REJECT. Cite file:line for findings;
mark read-verified vs UNVERIFIED honestly.
