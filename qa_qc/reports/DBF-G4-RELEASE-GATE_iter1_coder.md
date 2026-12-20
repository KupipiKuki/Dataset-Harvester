# DBF-G4-RELEASE-GATE — coder report (iteration 1)

**Task:** DBF-G4-RELEASE-GATE — whole-view release gate + subset builder
(design `handoffs/DBF-G4-RELEASE-GATE_design.md`, coder handoff
`handoffs/DBF-G4-RELEASE-GATE_coder_handoff.md`, agreement row G4 of
`CA_DATABASE_FINALIZATION_HANDOFF.md`).
**Role:** CODER. **Mode:** A (repo access). **Base commit:** `82b2e1b`
(design+handoffs). **No commits made** — HEAD stays `82b2e1b`, tree left
dirty as instructed.

## What was built

Two standalone action levers in `gemma_dataset_harvester.py`, dispatched
immediately after `_lever_guard(args)` and BEFORE the `--config` read
(the release spec is self-contained JSON; `categories.yaml` is never
required/read for them):

- `--release-build SPEC.json` — strict spec validation (`_load_release_spec`,
  for_build=True), source config validated via `validate_config`, source run
  lock held for the read phase (`RUN_EXIT_LOCKED` 2 when held, nothing
  built), consistent read-only SQLite backup of the source state DB
  (`integrity_check == ok`, source untouched), strict `_scan_gate_view` scan
  of the source views filtered to the approved `(source_dataset, sha)` rows,
  byte-exact staging/provenance copies for approved contributors, redacted
  `release_config.yaml` (api_key `""`, absolute in-package paths, spec
  categories only, `validate_config`-valid), `release_package_manifest.json`
  (schema 1, every package file except the manifest, sorted posix paths,
  sha256/bytes), temp-dir + rename build (no partial package, temp cleaned
  on failure), then the release gate on the built package returning its
  exit code.
- `--release-gate SPEC.json` — read-only verification of an existing frozen
  package: the package state DB is COPIED to a temp file before
  `HarvesterStateDB` opens it; no lock, no report, no write inside
  `package_dir` (`report_path` inside the package is refused at spec
  validation). Precondition faults (bad spec, missing package/config/
  manifest/state DB, invalid config or manifest JSON) are bounded
  single-line ValueErrors with nothing written. The eight E4 checks
  (manifest integrity incl. `expected_manifest_sha256` pin, package config
  sanity, recomputed views/hashes vs manifest + `expected_view_hashes` pins
  + manifest contributors, export-gate exit-0 semantics via
  `build_export_gate_report` on the temp DB with the package-config
  allowlist, nonempty counts, exact approved-ledger reconciliation,
  cross-package split integrity via `_record_content_sha` +
  `content_index` ownership, destination scope) collect sorted machine
  issues into the E5 receipt (atomic, UTF-8/LF, `allow_nan=False`,
  deterministic key order; `status: "passed"` iff `issues` is empty) and
  return 0 / `RUN_EXIT_EXPORT_BLOCKED` (3).

Lever registration: `_ACTION_LEVERS` + `_active_action_levers` extended
(the release levers consume no modifiers, so `_LEVER_MODIFIER_CONSUMERS`
is unchanged — every modifier/knob/second action refuses pre-work);
argparse `--help` documents both; the run() docstring lever list updated.

## Tests

- `tests/test_release_gate.py` (NEW, 130 tests): synthetic offline
  candidate fixtures (HARVESTED state rows + provenance.v2 sidecars +
  ALLOWED mit-allowlist resolution + content_index split ownership, helper
  shapes modeled on `tests/test_remediation_p0p1_iter5.py`); E2 spec
  validation matrix over both levers; build happy path (layout, filtered
  views, byte-exact staging, DB integrity, redacted config, exact
  manifest, default + custom report path, two-category build, source
  untouched, temp cleaned); build refusals (non-empty/file package_dir,
  missing/invalid source config, missing DB, malformed/missing source
  view, unknown spec category, source lock held -> 2); gate blocked
  matrix (17 blocked cases with the expected issue codes + correct-pin
  pass); gate precondition refusals (7); read-only guarantee (package
  byte-identical before/after passed AND blocked gates, no lock/report
  inside); `--help` documents both levers; SIX copy-based falsification
  mutants (a)-(f) + pristine control (throwaway tmp copies of module +
  test file; per-mutant import smoke proves the kill is behavioral, not
  SyntaxError; control runs all six intended tests green).
- `tests/test_lever_guard.py` (additive only, +13 cases): ALL_ACTIONS
  pinned to the sixteen levers, `_ns` base namespace extended
  (release_build/release_gate), `single` dict extended, 11 parametrized
  refusal cases (lever+lever, lever+action, lever+knob, lever+dead
  modifier) + 2 pre-config-dispatch ordering pins. No existing assertion
  weakened; `_LEVER_MODIFIER_CONSUMERS` untouched.

## Battery (final)

- `python -m pytest tests -q` — **1438 passed, 1 skipped** (baseline 1295
  passed / 1 skipped; +143 new tests, zero regressions).
- `python -m pyflakes gemma_dataset_harvester.py tests` — exit 0.
- `python gemma_dataset_harvester.py --help` — exit 0, documents both
  `--release-build` and `--release-gate`.
- `HARVESTER_VERSION == "0.10.0-exec1c"`, `SCHEMA_VERSION == 11` —
  unchanged.
- `git -C "C:\Git\Corpus Architect" status --porcelain` — empty (clean).
- CR=0 on all changed/new files; stdlib only (sqlite3/hashlib/json/os/
  shutil/tempfile/re already imported); `pyproject.toml`/`requirements.txt`
  untouched; no commits.

## Deviations (documented decisions)

1. `expected_manifest_sha256` is accepted as an OPTIONAL spec key on BOTH
   levers. E2's allowed-keys list omits it, but E4 check 1 requires the
   "optional expected_manifest_sha256 pin" and E7 requires "expected pins
   wrong" coverage — the pin can only live in the spec. Unknown keys are
   still rejected; the pin is validated (64-hex lowercase) like
   `expected_view_hashes`.
2. A MISSING package `harvester_state.db` is a precondition ValueError
   (nothing written) rather than a blocked receipt: checks 4 and 7 cannot
   execute at all without a DB. An UNREADABLE/corrupt DB still produces a
   blocked receipt (`STATE_DB_UNREADABLE` + the manifest HASH_MISMATCH)
   — verification-failure semantics are preserved wherever verification
   is possible.
3. Issue codes beyond the E4 "e.g." list (which is explicitly
   non-exhaustive): `HASH_MISMATCH` (manifest file sha256/bytes mismatch —
   the E7 mutant-(e) wording names it), `CONFIG_PATH_MISMATCH` (check 2),
   `STATE_DB_UNREADABLE` (see 2).
4. Gate check 8 re-checks the SPEC's destination_scope (already enforced
   at spec validation) as defense in depth — this is what keeps a mutated
   validation from silently redefining scope semantics.

```
=== HANDOFF RETURN ===
TASK: DBF-G4-RELEASE-GATE — whole-view release gate + subset builder
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 82b2e1b
HEAD_AT_RETURN: 82b2e1b (unchanged — no commits)
TREE_AT_RETURN: 3 modified, 3 untracked
REPORT_PATH: qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md
BATTERY:
  pytest:           PASS 1438 passed / 1 skipped
  pyflakes:         PASS exit 0
  help:             PASS documents both levers
  version-pins:     PASS 0.10.0-exec1c / schema 11
  ca-clean:         PASS
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  E1 — MET — --release-build/--release-gate argparse + help, registered in _ACTION_LEVERS/_active_action_levers, dispatched after _lever_guard BEFORE the config read; guard refusals pinned in tests/test_lever_guard.py (135 passed).
  E2 — MET — _load_release_spec strict validation (exact keys, schema 1, private-internal only, unique categories/contributors, exact-int rows >= 1, 64-hex pins, report_path outside package, build-only source_config) -> bounded single-line ValueError; matrix over both levers in TestSpecValidation.
  E3 — MET — build happy path + refusals + lock exit 2 + temp-rename build + approved-only views + byte-exact sidecars + consistent DB backup (integrity ok) + redacted config + exact manifest; build tests all green.
  E4 — MET — read-only gate (temp DB copy, package byte-identical before/after, no lock/report inside), precondition ValueErrors, 8 checks with sorted issue codes; 17-case blocked matrix + 7 precondition cases green.
  E5 — MET — receipt exact fields/order pinned by test_build_default_report_is_sibling_and_receipt_shape (atomic, UTF-8/LF, allow_nan=False, status passed iff issues empty).
  E6 — MET — handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md written; README.md action-lever paragraph extended only (git diff confirms 3 modified files only).
  E7 — MET — tests/test_release_gate.py: 130 tests incl. six copy-based mutants (a)-(f) + pristine control (7 passed) — all killed by their intended test, import smoke excludes SyntaxError kills.
  E8 — MET — full suite 1438 passed / 1 skipped; pyflakes 0; --help exit 0 with both levers; version pins unchanged; pyproject/requirements untouched; CA repo clean; CR=0; stdlib only; no commits; tree dirty.
NEW_TESTS:
  - TestSpecValidation::* (58 ids) — E2 spec validation matrix over both levers (bounded single-line refusal + nothing created)
  - test_spec_build_requires_source_config / test_spec_gate_rejects_source_config — build/gate source_config asymmetry
  - test_help_documents_both_levers — --help surface pins both levers
  - test_build_happy_path / test_build_default_report_is_sibling_and_receipt_shape / test_build_custom_report_path / test_build_two_categories — package layout, manifest/config/receipt exactness, default + custom report paths
  - test_build_filters_unapproved_rows — approved-only views + staging (mutant (f) intended kill)
  - test_build_leaves_source_untouched — source DB/tree byte-identical, lock released
  - test_build_refuses_* (8) / test_build_locked_returns_2_nothing_built / test_build_allows_empty_package_dir — build refusals + exit 2
  - test_gate_blocks_* (17) — blocked matrix with expected issue codes (incl. split leak/ownership, ledger reconciliation, pins, manifest integrity)
  - test_gate_passes_with_correct_pins — correct expected_view_hashes + expected_manifest_sha256 pass
  - test_gate_refuses_* (7) — precondition ValueErrors, nothing written
  - test_gate_never_mutates_package / test_gate_rerun_on_built_package_passes — read-only guarantee (passed AND blocked)
  - test_mutant_control_pristine_green + test_mutant_killed_by_intended_test[a..f] — falsification battery
  - tests/test_lever_guard.py::test_release_lever_refusals_pre_work_nothing_executed (11 ids) + 2 ordering pins — lever guard integration
FILES_CHANGED:
  - gemma_dataset_harvester.py — DBF-G4 block (spec loader, builder, gate, receipt) before run(); _ACTION_LEVERS/_active_action_levers + argparse + pre-config dispatch; run() docstring lever list
  - tests/test_lever_guard.py — additive pinned-list/namespace/single-dict updates + 13 new release-lever cases
  - tests/test_release_gate.py — NEW (130 tests)
  - README.md — action-lever paragraph only (two release levers, exit 3 note)
  - handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md — NEW (operator workflow, exit codes, refusals, receipt codes, immutability, --export-check/CA relationship)
  - qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md — NEW (this report)
MUTANTS:
  - (a) public scope accepted — KILLED by test_spec_destination_scope_public_refused (both levers)
  - (b) nonempty check skipped — KILLED by test_gate_blocks_empty_view
  - (c) split-leak check skipped — KILLED by test_gate_blocks_split_leak
  - (d) reconciliation skipped — KILLED by test_gate_blocks_extra_contributor
  - (e) manifest hash check skipped — KILLED by test_gate_blocks_tampered_release_config
  - (f) build copies unfiltered views — KILLED by test_build_filters_unapproved_rows
DEVIATIONS: 4 documented in the report body (expected_manifest_sha256 optional spec key on both levers per E4 check 1; missing package state DB = precondition ValueError while a corrupt DB stays a blocked STATE_DB_UNREADABLE receipt; three additional non-exhaustive-list issue codes; check 8 re-checks the spec scope as defense in depth)
VERDICT: DONE
=== END RETURN ===
```
