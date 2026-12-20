# QAQC Handoff — `DBF-G4-RELEASE-GATE` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** at dispatch, after owner sign-off and the coder return (architect,
> session model)
> **Repo:** `C:\Git\Dataset Harvester` (base: the design+handoffs commit;
> Harvester `0.10.0-exec1c`, schema 11, baseline 1295 passed / 1 skipped; CA
> repo `C:\Git\Corpus Architect` READ-ONLY and must stay clean)
> **Precondition:** the coder's report exists; owner approved the G4 design
> "Gate + subset builder" (`handoffs/DBF-G4-RELEASE-GATE_design.md`).
> **Task:** verify G4 — whole-view release gate + subset builder (E1–E8).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify E1–E8 independently;
skepticism, not repair. Write only under `C:\Git\Dataset Harvester\qa_qc\reports\`;
no commits; no task-file edits; CA repo READ-ONLY and clean; tests offline;
mutations on COPIES.

---

## 2. Binding inputs

- Agreement: `CA_DATABASE_FINALIZATION_HANDOFF.md` G4 row.
- Design: `handoffs/DBF-G4-RELEASE-GATE_design.md`.
- Contract: `handoffs/DBF-G4-RELEASE-GATE_coder_handoff.md` (E1–E8).
- Coder report: `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md`.
- Harvester operator handoff: `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`;
  README action-lever paragraph; `--help`.
- Existing code: `gemma_dataset_harvester.py` (`_ACTION_LEVERS`, `_lever_guard`,
  `run()`, `validate_config`, `HarvesterStateDB`, `_scan_gate_view`,
  `build_export_gate_report`, provenance sidecars, `content_index`,
  `_record_content_sha`, `_acquire_run_lock`, `_run_lock_path`).

---

## 3. What to verify (independent evidence required)

1. **E1 levers/guard/help.** `--release-build SPEC.json` / `--release-gate
   SPEC.json` are action levers; dispatched after `_lever_guard` BEFORE any
   config read (missing default categories.yaml irrelevant); combined with each
   other / another action / a harvest knob / a dead modifier → bounded
   pre-work `ValueError` naming flags, nothing executed/created; `--help`
   documents both; `tests/test_lever_guard.py` pinned-set updates are additive
   only (no existing assertion weakened/removed).
2. **E2 spec validation matrix.** Bad JSON/shape, unknown/missing keys,
   schema_version wrong types (string/2/true/1.0), destination_scope public/
   missing/other, categories empty/duplicate/non-string, approved_contributors
   empty/bad types/rows 0/negative/bool/float/duplicate key/category outside
   categories, expected_view_hashes bad shape/view/cat, report_path inside
   package_dir, source_config on gate / missing on build → bounded single-line
   ValueError naming the field, nothing created/written.
3. **E3 build.** Happy path package layout exact; views filtered strictly to
   approved contributors (no unapproved rows; both train/eval present); staging
   + provenance copied byte-exact only for approved; SQLite backup integrity ok
   and source DB untouched; release_config validates, absolute package paths,
   api_key == "" while model/base_url kept, selected categories only; manifest
   exact (schema_version/created_at/harvester_version/destination_scope/
   categories/views/contributors/files hash+bytes for all files except the
   manifest); temp staging cleaned, no partial package on failure/invalid
   package_dir/non-empty package_dir; source lock held → exit 2 nothing built;
   build runs gate and returns its code (0/3), report written to report_path.
4. **E4/E5 gate + receipt.** Read-only over the frozen package: hash snapshot
   of every package file before/after identical; no lock/report/config written
   inside the package; report_path inside package refused; DB never opened
   in-place (temp copy). Passing gate → status passed, exit 0, receipt exact
   fields (mode, harvester_version, package_dir, destination_scope, views
   recomputed, manifest block, reconciliation, export_gate contributors,
   split_integrity, issues []). Blocked matrix → exit 3, report status blocked,
   expected issues codes, package unchanged: tampered view/manifest hash
   mismatch; extra file; missing file; expected_view_hashes mismatch;
   expected_manifest_sha256 mismatch; manifest public scope; export-gate
   unresolved contributor (policy not ALLOWED); view failure/malformed line;
   empty/missing train or eval view; missing approved contributor; extra
   contributor; wrong revision; rows mismatch; split leak (same content hash
   in train and eval); content_index ownership mismatch/missing; orphan row
   without content hash. Precondition faults (missing package dir/config/
   manifest/invalid config JSON) → bounded ValueError nothing written.
5. **E6 docs.** Operator handoff truthful and complete (workflow, exit codes
   0/3/2, private-internal only, frozen immutability, reading receipt, relation
   to export-check and CA approved ledger); README action-lever paragraph
   updated accurately; no other docs/handoffs changed.
6. **E7 tests/falsification.** New `tests/test_release_gate.py` covers the
   matrix; the six copy-based mutants (a–f) are valid kills (unique anchors,
   pristine control green, killed by intended test not SyntaxError) — re-run
   them independently on copies. Own adversarial cases: approved ledger for a
   dataset not present in views; same content hash appearing in two different
   categories' train views (allowed if same split, ownership agrees) vs across
   train/eval (leak); revision represented as `"unknown"` or stale vs state DB
   row (must block); package moved to a different cwd (absolute release_config
   paths — document/verify behavior); report_path default sibling; gate run
   twice deterministic except generated_at; build with categories not in source
   config; approve duplicate contributor entries; manifest files list order
   stable.
7. **E8 battery/fences.** Full `python -m pytest tests -q` green (report exact
   counts; baseline 1295 passed / 1 skipped + new; prior tests not weakened);
   pyflakes 0; `python gemma_dataset_harvester.py --help` lists both levers;
   HARVESTER_VERSION == "0.10.0-exec1c", SCHEMA_VERSION == 11; pyproject/
   requirements untouched; CA repo clean; CR=0; no new dependency; scope.

---

## 4. Verdict rules

PASS only if E1–E8 are independently evidenced, the frozen package is never
mutated by the gate, build filters to approved contributors only, the gate
requires full-intended-view export-gate exit-0 semantics + nonempty counts +
exact approved contributor/row/hash reconciliation + split integrity +
private-internal scope, blocked receipts/issues are correct and exit codes
0/3/2 hold, docs are truthful, and fences/battery/mutants are clean. FAIL for:
a gate that releases with unresolved contributors/view failures/empty views/
split leak/scope other than private-internal; build including unapproved rows
or mutating the source; gate mutating the frozen package; missing/wrong receipt
or hash reconciliation; weakened test; version drift; fence/doc drift — with a
reproduction and acceptance-testable required change.

---

## 5. Return contract

Write `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_qa.md`; end the file and your
chat reply with the exact `=== HANDOFF RETURN ===` block naming TASK / ROLE
QAQC / ITERATION 1 / MODE A / BASE_COMMIT / HEAD_AT_RETURN / TREE_AT_RETURN /
REPORT_PATH / BATTERY (pytest counts, pyflakes, help, version pins, ca-clean,
scope, eol) / PROBE (checks executed + result; mutants a–f + control) /
HAND_CHECKS (one line per §3 item 1–7) / CRITERIA E1..E8 MET/UNMET with
evidence / MUTANTS a–f + control / FINDINGS (file:line) / VERDICT PASS|FAIL.
If PASS state CR=0. FAIL requires numbered FAILURES entries with evidence and
acceptance-testable required changes.
