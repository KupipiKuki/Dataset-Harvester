# DBF-G4-RELEASE-GATE — whole-view release gate + subset builder (design)

**Status:** SIGNED OFF — owner approval 2026-12-19 (question answers): G4 scope
"Gate + subset builder (Recommended)" — Harvester repo adds the release-gate and
subset-package build/check capability (frozen copy: state DB + selected
views/staging/provenance + manifest) with tests, receipt and an operator
handoff.
**Basis:** `CA_DATABASE_FINALIZATION_HANDOFF.md` G4 row; `docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md`
delivery/release gates; `handoffs/PRODUCTION_REQUALIFICATION_operator_handoff.md`;
existing `--export-check` / provenance / `content_index` split-ownership model.
**Repo:** `C:\Git\Dataset Harvester` (Harvester production code + tests + docs);
CA repo read-only. **Baseline:** Harvester HEAD before G4 (`58e0450` ledger,
production baseline `e6daa72`), `HARVESTER_VERSION = "0.10.0-exec1c"`,
`SCHEMA_VERSION = 11` (both stay unchanged; many tests pin them).

---

## 1. Problem (agreement G4)

- CA can return `pass-to-architect` with empty approvals; an approved list alone
  does not remove rows from the materialized views; the live report showed route
  completion with export-check exit 3.
- Closure: **Release only a frozen package whose full intended views pass
  export-check with exit 0 and reconcile to reviewed contributors and nonempty
  counts. Use Harvester to build and check any selected subset. Check split
  integrity across the exact submitted package.**
- QAQC witness: full intended views yield export-check exit 0, zero unresolved
  contributors or view failures, nonempty counts, exact approved contributor and
  hash reconciliation, and verified destination scope (`private-internal`).

---

## 2. CLI surface

Two new **action levers** (self-contained JSON spec; no `--config` needed; both
registered in `_ACTION_LEVERS`/`_active_action_levers` and the lever guard so
they refuse all harvest knobs/scoping modifiers/combined actions pre-work):

- `python gemma_dataset_harvester.py --release-build SPEC.json` — build a frozen
  release subset package from a source candidate (the source config is named in
  the spec), then run the release gate on it and write the receipt.
- `python gemma_dataset_harvester.py --release-gate SPEC.json` — read-only
  verification of an existing frozen package against the approved ledger.

Dispatch happens immediately after `_lever_guard(args)` and BEFORE the
`--config` read (the default `categories.yaml` is never required/read for
release levers). `--help` documents both. Exit codes: `0` release gate passed;
`RUN_EXIT_EXPORT_BLOCKED (3)` report written with `status: "blocked"` and issues;
`RUN_EXIT_LOCKED (2)` (build only: source run lock held); bounded single-line
`ValueError` for spec/precondition/input faults (existing pre-work idiom; no
package/report written).

### Release spec (`SPEC.json`), strict validation

Allowed keys: `schema_version` (exact int `1`), `destination_scope` (must be
exactly `"private-internal"`; public/unknown refused), `categories` (non-empty
unique list of strings), `approved_contributors` (non-empty list of exact-key
objects `{dataset_id, category, revision, rows}`: non-empty strings, exact int
`rows >= 1`, `category` in `categories`, unique `(dataset_id, category,
revision)`), optional `expected_view_hashes` (`{cat: {"train.jsonl"|"eval.jsonl":
64-hex}}` — cat/view must be in scope), optional `report_path` (string; refused
if inside `package_dir`), plus `package_dir` (string) and for build only
`source_config` (string path to the source categories.yaml). Unknown/missing/
wrong-type fields → bounded single-line `ValueError` naming the path; nothing
created. Default `report_path` = `<package_dir>.release_gate_report.json`
(sibling of the package, never inside it).

## 3. Frozen package layout (built by `--release-build`)

```
<package_dir>/
  release_config.yaml            # validate_config-valid; harvester.output_dir/state_db absolute
                                 # inside the package; categories = spec categories;
                                 # local_llm.api_key redacted to "" (model/base_url kept)
  harvester_state.db             # consistent SQLite backup of the source state DB (integrity ok)
  harvested_datasets/<cat>/train.jsonl, eval.jsonl      # rows filtered to approved contributors only
  harvested_datasets/<cat>/staging/<contributor staging .jsonl + .provenance.json>  # copied byte-exact
  release_package_manifest.json  # frozen manifest (below)
```

- `package_dir` must not exist or be an empty directory; the build happens in a
  temp staging directory and is renamed into place at the end (no partial
  package; temp cleaned on failure).
- Build acquires the **source run lock** (`<source state_db>.lock`, existing
  `_acquire_run_lock`/`_release_run_lock`) for the read phase; lock held →
  `RUN_EXIT_LOCKED` (2), nothing built. Source config is read with
  `validate_config`; malformed/unreadable source views (`_scan_gate_view`
  failures) or missing source DB/config → bounded `ValueError`.
- Rows are read from the source views strictly (`_scan_gate_view`), filtered by
  `(source_dataset, sha)` in the approved set for the category, and written as
  JSONL (each parsed record re-serialized without NaN; share/staging/provenance
  bytes are copied unchanged). Staging + provenance for each approved
  contributor are copied byte-exact from `<source output>/<cat>/`.
- `release_package_manifest.json`:
  `schema_version: 1`, `created_at`, `harvester_version`, `destination_scope`,
  `categories`, `views` (`{cat: {"train.jsonl"|"eval.jsonl": {exists, rows,
  sha256, bytes}}}`), `contributors` (reconciled list `{dataset_id, category,
  revision, rows, views}`), `files` (every file in the package except the
  manifest itself: `{path, sha256, bytes}`, sorted posix relative paths).
- Build then runs the release gate on the built package and returns its exit
  code (0 passed / 3 blocked), writing the receipt to `report_path`.

## 4. `--release-gate` verification (read-only)

The gate NEVER mutates `package_dir`: it copies the package state DB to a temp
file before opening `HarvesterStateDB` (whose init runs CREATE/migrations), reads
views/staging/provenance read-only, writes no lock/report inside the package,
and refuses a `report_path` inside the package. Precondition faults (bad spec,
package dir missing, `release_config.yaml` missing/invalid, manifest missing/
invalid JSON) → bounded `ValueError` (nothing written). All verification
failures below write the blocked receipt and return `RUN_EXIT_EXPORT_BLOCKED (3)`:

1. **Frozen manifest integrity.** Verify `release_package_manifest.json` shape;
   every listed file exists with exact `sha256` + `bytes`; exactly the listed
   files + manifest exist (no extra/missing files); manifest fields
   `harvester_version`, `destination_scope`, `categories` match; optional
   `expected_manifest_sha256` pin matches the manifest file bytes.
2. **Package config.** `release_config.yaml` validates via `validate_config`;
   state_db/output_dir are inside the package (no escape) and match the package
   layout; `api_key` empty/redacted is expected (never required).
3. **Recompute views/hashes.** For each category in scope, recompute the
   train/eval view `rows/sha256/bytes` from the actual files and require equality
   with manifest `views`; optional spec `expected_view_hashes` must match too
   (hash reconciliation). Also reconcile the manifest's contributor list with the
   actual contributors.
4. **Export gate (exit-0 semantics).** Run `build_export_gate_report` on the
   package output_dir + temp DB copy for the spec categories (license allowlist
   from the package config): require `contributors_total >= 1`,
   `contributors_blocked == 0`, `view_failures_total == 0`, and every contributor
   verdict == `ALLOWED` (all_resolved).
5. **Nonempty counts.** For every category in scope, both `train.jsonl` and
   `eval.jsonl` exist/readable and have `rows > 0`; rows/contributors nonempty.
6. **Exact approved-ledger reconciliation.** Actual `(dataset_id, category,
   revision)` contributor set from the gate report == spec approved set, case-
   sensitive/exact; per-contributor rows equal the approved `rows`; no
   extra/missing contributor or differing revision.
7. **Split integrity across the exact package.** Parse every train/eval row
   strictly; compute `content_sha256 = _record_content_sha(rec)` (sha256 of
   `full_code`) per row: (a) no content hash appears in both train and eval
   across ALL in-scope categories (no leak); (b) each row's content hash exists
   in the package state DB `content_index` with `split` matching the view's
   split (`train` / `eval`) — missing/contradicting ownership is a failure. A
   row without a computable content hash is a failure.
8. **Destination scope.** Spec `destination_scope` and manifest
   `destination_scope` must both be `"private-internal"`; the receipt records it.

## 5. Release receipt (`release_gate_report.json`)

Atomic write (temp + os.replace), UTF-8/LF, `allow_nan=False`, deterministic key
order: `schema_version: 1`, `mode: "release-gate"`, `generated_at`,
`harvester_version`, `package_dir`, `destination_scope`, `status`
(`"passed"|"blocked"`), `exit_code` (0|3), `categories`, `approved_contributors`
count, `views` (recomputed rows/sha256/bytes per category/view), `manifest`
(sha256, verified, files_checked, files_missing, files_extra, hash_mismatches),
`reconciliation` (actual/approved counts, missing_contributors,
extra_contributors, row_mismatches), `export_gate` (contributors_total,
contributors_blocked, view_failures_total, rows_considered, contributors list
with verdict/reason), `split_integrity` (ok, train/eval content-hash counts,
orphan_rows, overlap, ownership_mismatches), `issues` (sorted machine reasons,
empty iff passed). Status is `"passed"` iff `issues` is empty.

## 6. Operator handoff + docs

- `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md` (new, written by the
  coder): freeze/build subset → release gate → receipt → release decision;
  private-internal destination only; exit codes 0/3/2; refusal cases; frozen
  package immutability; "release nothing but a package whose full intended views
  pass the release gate"; reading the receipt; relationship to `--export-check`
  and to the CA approved ledger (owner/CA review, G3 disposition).
- `README.md`: add the two new release levers to the action-lever paragraph
  (nothing else in docs/ changes).

## 7. Fences / tests / version

- Modified: `gemma_dataset_harvester.py`, `README.md`,
  `tests/test_lever_guard.py` (pinned action-set / namespace updates ONLY —
  additive new-lever cases, no weakening), `tests/test_release_gate.py` (new),
  `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md` (new),
  `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md` (new).
- `HARVESTER_VERSION` stays `"0.10.0-exec1c"`; `SCHEMA_VERSION` stays `11`;
  `pyproject.toml`/`requirements.txt` untouched; all other tests/docs/handoffs
  untouched; CA repo clean; no new dependency (stdlib `sqlite3`, `hashlib`,
  `json`, `os`, `shutil`, `tempfile`); CR=0; no commits; tree dirty.
- New `tests/test_release_gate.py` covers the build/gate matrix, exit codes,
  report schema/content, read-only package guarantee, blocked reasons, lever
  guard integration, and six copy-based falsification mutants (a–f) + pristine
  control. Full prior suite (1295 passed / 1 skipped baseline) stays green.
