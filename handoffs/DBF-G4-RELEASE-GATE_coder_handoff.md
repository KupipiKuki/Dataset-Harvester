# Coder Handoff — `DBF-G4-RELEASE-GATE` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Dataset Harvester` (base: the commit adding this design +
> handoffs; Harvester `HARVESTER_VERSION = "0.10.0-exec1c"`, `SCHEMA_VERSION = 11`,
> baseline **1295 passed / 1 skipped**; Corpus Architect
> `C:\Git\Corpus Architect` READ-ONLY)
> **Working tree at issue:** CLEAN
> **Task:** G4 — a whole-view release gate plus a Harvester-supported subset
> builder for frozen release packages (frozen copy: consistent state DB + selected
> views/staging/provenance + manifest), with a release receipt and an operator
> handoff.
> **Binding design:** `handoffs/DBF-G4-RELEASE-GATE_design.md`.
> **Agreement row:** `CA_DATABASE_FINALIZATION_HANDOFF.md` G4.

---

## 1. Your role

You are the **CODER** (GLM 5.3 via the Mistral CLI adapter). Implement exactly
this task and its tests + operator handoff. An independent QAQC pass follows.

Rules: no new dependency (stdlib only); Harvester version/schema constants
unchanged (`0.10.0-exec1c` / 11); `pyproject.toml`/`requirements.txt` untouched;
only `README.md` under top-level docs changes; other docs/handoffs/tests
untouched except the allowlist below; CA repo READ-ONLY and clean; no commits;
UTF-8/LF (CR=0); tests offline (no Hub/LLM/network); leave the tree dirty.

---

## 2. Acceptance criteria (E1–E8)

> **E1 — CLI levers + lever guard.** Add action levers `--release-build SPEC.json`
> and `--release-gate SPEC.json` in `gemma_dataset_harvester.py`: argparse
> options with `--help` text; register in `_ACTION_LEVERS` and
> `_active_action_levers`; dispatch immediately after `_lever_guard(args)` and
> **before** the `--config` read (no categories.yaml required/read; the spec is
> self-contained). Both are standalone actions: combined with each other, any
> other action lever, any harvest knob (`--workers/--timeout/--no-schema-cache/
> --kaggle-config/--discovery-config`), or any scoping/input modifier
> (`--category/--dataset/--decision*/--retire-*/--defer-*/--duplicate-*`) they
> refuse pre-work with the existing bounded single-line `ValueError` and execute
> nothing. Update `tests/test_lever_guard.py` pinned lists/namespace ADDITIVELY
> (ALL_ACTIONS, `_ns` base, `single` dict; add cases for the two levers;
> `_LEVER_MODIFIER_CONSUMERS` itself is unchanged because the release levers
> consume no modifiers) — never weaken existing assertions.
>
> **E2 — strict release spec validation (both levers).** Load SPEC.json; must be
> a JSON object with allowed keys exactly: `schema_version` (exact int `1`),
> `destination_scope` (must be exactly `"private-internal"`; anything else
> refused), `categories` (non-empty unique list of strings), `approved_contributors`
> (non-empty list of exact-key objects `{dataset_id, category, revision, rows}`:
> non-empty strings, exact int `rows >= 1` (reject bool/float/0/negative),
> `category` in `categories`, unique `(dataset_id, category, revision)`),
> `package_dir` (non-empty string), optional `expected_view_hashes` (`{cat:
> {"train.jsonl"|"eval.jsonl": 64-hex lowercase}}` with cat/view in scope),
> optional `report_path` (non-empty string; refused if inside `package_dir`),
> and for `--release-build` only `source_config` (non-empty string; refused on
> `--release-gate`? gate accepts and ignores? — reject `source_config` on gate as
> unknown key; build requires it). Unknown/missing/wrong-type fields → bounded
> single-line `ValueError` naming the field path; nothing created/written.
> Default `report_path` = `Path(str(package_dir) + ".release_gate_report.json")`
> (sibling, never inside the package).
>
> **E3 — `--release-build` frozen subset package.** Validate `source_config`
> (yaml.safe_load + `validate_config`), resolve source `state_db`/`output_dir`
> (cwd-relative as existing configs); `package_dir` must not exist or be an empty
> directory (non-empty/file → bounded `ValueError`, nothing created). Acquire
> the source run lock (`_acquire_run_lock(_run_lock_path(source_global_cfg),
> "release-build")`); held → return `RUN_EXIT_LOCKED` (2), nothing built; release
> in finally. Build into a temp staging dir then rename into `package_dir`
> (no partial package on failure; temp cleaned):
> - consistent SQLite backup of the source state DB into `package_dir/harvester_state.db`
>   (use sqlite3 backup API or equivalent consistent copy; verify
>   `PRAGMA integrity_check == ok`; do not modify the source DB);
> - for each spec category scan source views strictly (`_scan_gate_view` on
>   `<source output>/<cat>/train.jsonl` and `eval.jsonl`; any view failure →
>   bounded `ValueError`), keep rows whose `(str(rec["source_dataset"]),
>   str(rec["sha"]).strip())` matches an approved contributor in that category,
>   and write `<pkg>/harvested_datasets/<cat>/train.jsonl` / `eval.jsonl`
>   (valid JSONL lines, records re-serialized without NaN; keep both files even
>   if empty — the gate blocks empty counts);
> - copy byte-exact, for each approved contributor that has them, the source
>   `<cat>/staging/<stem>@<sha>.jsonl` (`_corpus_staging_path`) and
>   `<cat>/staging/<stem>@<sha>.provenance.json` (`_provenance_path`) into the
>   package's matching `<cat>/staging/` path;
> - write `release_config.yaml`: source config's `harvester` section with
>   `output_dir`/`state_db` set to absolute paths inside the package,
>   `local_llm.api_key` set to `""` (model/base_url kept), and `categories` =
>   only the spec categories (entries copied from source config);
>   `validate_config` must accept it;
> - write `release_package_manifest.json`: `schema_version: 1`, `created_at` UTC,
>   `harvester_version`, `destination_scope`, `categories`, `views`
>   (`{cat: {"train.jsonl"|"eval.jsonl": {exists, rows, sha256, bytes}}}`),
>   `contributors` (reconciled `{dataset_id, category, revision, rows, views}`),
>   `files` (`[{path, sha256, bytes}]` for every package file EXCEPT the
>   manifest itself, sorted posix relative paths). All writes atomic/LF.
> Then run the release gate on the built package (same logic as E4) writing the
> receipt to `report_path`, and return its exit code (0 passed / 3 blocked).
>
> **E4 — `--release-gate` read-only verification.** Never mutate `package_dir`:
> copy the package state DB to a temp file before opening `HarvesterStateDB`;
> read views/staging/provenance read-only; write no lock/report inside the
> package (refuse `report_path` inside `package_dir`); verify package files
> unchanged after the gate (test). Precondition faults (bad spec, package_dir
> missing, `release_config.yaml` missing/invalid via `validate_config`,
> `release_package_manifest.json` missing/invalid JSON) → bounded single-line
> `ValueError`, nothing written. Verification failures are collected into
> `issues` and write the blocked receipt with exit `RUN_EXIT_EXPORT_BLOCKED` (3):
> 1. **manifest integrity**: strict shape; every listed file exists with exact
>    sha256+bytes; package contains exactly listed files + manifest (no
>    extra/missing); manifest `harvester_version`, `destination_scope`,
>    `categories` match expectations; optional `expected_manifest_sha256` pin
>    matches the manifest bytes.
> 2. **package config sanity**: `release_config.yaml` validates; its
>    `state_db`/`output_dir` resolve inside the package and match
>    `<pkg>/harvester_state.db` / `<pkg>/harvested_datasets`.
> 3. **view/hash reconciliation**: recompute rows/sha256/bytes per category/view
>    from actual files; equal manifest `views`; spec `expected_view_hashes`
>    (when given) equal actual; manifest `contributors` equal actual.
> 4. **export gate exit-0 semantics**: run `build_export_gate_report(pkg_out,
>    temp_db, spec.categories, allowlist_from_pkg_config)` and require
>    `contributors_total >= 1`, `contributors_blocked == 0`,
>    `view_failures_total == 0`, every contributor verdict `ALLOWED`; record the
>    contributor summaries in the receipt.
> 5. **nonempty counts**: every in-scope category's train.jsonl and eval.jsonl
>    exists/readable with rows > 0.
> 6. **exact approved-ledger reconciliation**: actual contributor set from the
>    gate report `(dataset_id, category, revision)` == spec approved set (exact,
>    case-sensitive); per-contributor rows == approved `rows`; no extra/missing
>    contributor or differing revision.
> 7. **split integrity across the exact package**: parse all train/eval rows for
>    in-scope categories strictly; compute `_record_content_sha(rec)` (sha256 of
>    full_code) per row; (a) global train content-hash set ∩ eval set == empty;
>    (b) each row's content hash exists in the package state DB `content_index`
>    with `split` matching the view split (`"train"`/`"eval"`); missing content
>    hash/ownership or mismatch is an issue. Receipt carries
>    `split_integrity {ok, train_hashes, eval_hashes, orphan_rows, overlap,
>    ownership_mismatches}`.
> 8. **destination scope**: spec + manifest both exactly `private-internal`.
> Status `"passed"` iff `issues` is empty; otherwise `"blocked"` (exit 3) with
> sorted machine-readable issue codes (name the defect category, e.g.
> `DESTINATION_SCOPE`, `MANIFEST_MISMATCH`, `MISSING_FILE`, `EXTRA_FILE`,
> `VIEW_HASH_MISMATCH`, `EXPECTED_VIEW_HASH_MISMATCH`, `EXPORT_GATE_BLOCKED`,
> `VIEW_FAILURE`, `EMPTY_VIEW`, `MISSING_CONTRIBUTOR`, `EXTRA_CONTRIBUTOR`,
> `ROW_MISMATCH`, `SPLIT_LEAK`, `SPLIT_OWNERSHIP`, `EXPECTED_MANIFEST_MISMATCH`).
>
> **E5 — release receipt** `release_gate_report.json` written atomically (temp +
> os.replace), UTF-8/LF, `allow_nan=False`, deterministic key order:
> `schema_version: 1`, `mode: "release-gate"`, `generated_at`,
> `harvester_version`, `package_dir`, `destination_scope`, `status`, `exit_code`
> (0|3), `categories`, `approved_contributors` (count), `views` (recomputed
> rows/sha256/bytes), `manifest` (`sha256`, `verified`, `files_checked`,
> `files_missing`, `files_extra`, `hash_mismatches`), `reconciliation`
> (`actual_contributors`, `approved_contributors`, `missing_contributors`,
> `extra_contributors`, `row_mismatches`), `export_gate` (`contributors_total`,
> `contributors_blocked`, `view_failures_total`, `rows_considered`,
> `contributors` list with verdict/reason), `split_integrity`, `issues` (sorted;
> empty iff passed). Blocked receipts are written for verification failures.
>
> **E6 — operator handoff + docs.** Write
> `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`: the operator workflow
> (isolated candidate snapshot → build selected subset → release gate → receipt
> → release decision), destination scope `private-internal` only, exit codes
> 0/3/2, refusal cases, frozen-package immutability, "release only a package
> whose full intended views pass the gate with exit 0", reading the receipt,
> relationship to `--export-check` and the CA-approved ledger/owner review.
> Update `README.md` (action-lever paragraph only) to list `--release-build`/
> `--release-gate` (and note exit 3 blocks release). No other docs change.
>
> **E7 — tests (`tests/test_release_gate.py`, new).** Build synthetic valid
> candidate fixtures offline (state DB with harvested rows + valid `content_index`
> split ownership + provenance-valid staging/sidecar v2 + ALLOWED license
> resolution; reuse helper patterns from `tests/test_remediation_p0p1_iter5.py` /
> `tests/test_defer_source.py`). Cover: spec validation matrix (unknown/missing/
> bad types/duplicate contributors/public scope/rows 0 or bool/expected hash
> shape/report_path inside package) for both levers; lever guard integration
> (multi-action/knob/dead-modifier refusals, `--help` documents both, no config
> read); build happy path (package layout/files exact; filtered views only
> approved rows; staging/provenance byte-exact only for approved; DB backup
> integrity ok; release_config api_key == ""; manifest files/hashes/bytes exact;
> temp cleaned; report written to default sibling and custom report_path; exit 0;
> gate re-run on the produced package passes; package bytes unchanged after gate);
> build refusals (non-empty package_dir; bad source config/missing DB/malformed
> source view; source lock held → exit 2; bad spec creates nothing); gate blocked
> matrix returning exit 3 with report `status: "blocked"` + expected issue codes
> (tampered view bytes/manifest mismatch/extra+missing file/expected pins wrong/
> unresolved contributor (license not ALLOWED via allowlist/decision)/view
> failure/corrupt view line/zero-row view/empty train or eval/missing approved
> contributor/extra contributor/wrong revision/rows mismatch/split leak (same
> full_code in train and eval)/content_index ownership mismatch or missing/
> manifest public scope); gate never mutates package (hash snapshot before/after,
> no report/lock inside); `--help` documented. **Six copy-based falsification
> mutants** as committed pytest probes (throwaway tmp_path copies of the module
> + test file; unique anchors; pristine control green; mutants killed by the
> intended test, not SyntaxError): (a) accept `public` destination scope;
> (b) skip the nonempty-view/count check; (c) skip the train/eval split-leak
> check; (d) skip approved-ledger reconciliation (accept extra/missing
> contributors); (e) skip manifest file sha256 verification (accept a tampered
> file); (f) build copies unfiltered source views (all rows, not just approved).
>
> **E8 — battery/fences.** Full `python -m pytest tests -q` green (expect
> ≥1295 passed / 1 skipped + new tests; report exact counts); pyflakes 0 on
> `gemma_dataset_harvester.py` + `tests`; `python gemma_dataset_harvester.py
> --help` exits 0 and lists both levers; version constants unchanged
> (`HARVESTER_VERSION == "0.10.0-exec1c"`, `SCHEMA_VERSION == 11`);
> `pyproject.toml`, `requirements.txt`, other docs/handoffs/tests untouched;
> CA repo clean; CR=0 on changed/new files; no new dependency; no commits;
> tree left dirty.

---

## 3. Expected file set

- Modified: `gemma_dataset_harvester.py`, `tests/test_lever_guard.py`
  (additive pinned-list/namespace updates only), `README.md` (action-lever
  paragraph only).
- New: `tests/test_release_gate.py`,
  `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md`,
  `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md`.
- Fenced: all other docs/handoffs/tests, `pyproject.toml`, `requirements.txt`,
  CA repo.

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests
python gemma_dataset_harvester.py --help
git status --porcelain -uall
git -C "C:\Git\Corpus Architect" status --porcelain
```

## 5. Return contract

Leave the tree dirty. Write `qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md`
and end it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: DBF-G4-RELEASE-GATE — whole-view release gate + subset builder
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: <short sha of the design+handoffs commit>
HEAD_AT_RETURN: <git rev-parse --short HEAD; unchanged — no commits>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G4-RELEASE-GATE_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed / <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  help:             PASS documents both levers | FAIL
  version-pins:     PASS 0.10.0-exec1c / schema 11 | FAIL
  ca-clean:         PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  E1 .. E8          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) public scope accepted — KILLED by <test> | SURVIVED
  - (b) nonempty check skipped — KILLED by <test> | SURVIVED
  - (c) split-leak check skipped — KILLED by <test> | SURVIVED
  - (d) reconciliation skipped — KILLED by <test> | SURVIVED
  - (e) manifest hash check skipped — KILLED by <test> | SURVIVED
  - (f) build copies unfiltered views — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

TURN BUDGET: read `gemma_dataset_harvester.py` key regions once (constants/exit
codes, `_action_levers`/`_lever_guard`, `run()` parser & dispatch,
`validate_config`, `HarvesterStateDB`, `_scan_gate_view`,
`build_export_gate_report`, `_validate_staging_provenance`,
`_export_surface_mismatch`, `_record_content_sha`, `_corpus_staging_path`,
`_provenance_path`, `_run_lock_path`/`_acquire_run_lock`/`_release_run_lock`) +
existing export-gate fixture tests; edit in small steps; run
`python -m pytest tests/test_release_gate.py -q` and targeted -k subsets while
iterating; run the full suite ONCE at the end (1295+ tests can take several
minutes — do not poll); write the coder report as soon as the core + tests are
green and end with the exact return block before running out of turns.
