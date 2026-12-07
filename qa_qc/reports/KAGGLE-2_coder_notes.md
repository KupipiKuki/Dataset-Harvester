# CODER notes — KAGGLE-2 (pinned Kaggle reads, second DatasetSource)

UTF-8 / LF. Incremental working notes; final verdict in the return block.

## 0. Pre-flight observations (base 203c030)

- Suite baseline: 857 passed / 1 skipped (handoff §5 expectation).
- kagglehub 1.0.3 IS installed in this environment; `pyarrow` 26.0.1 too;
  `kaggle` 2.2.5 imports but prints an auth notice on import (one more reason
  it is not imported by the module — only `kagglehub` is).
- kagglehub API surface verified OFFLINE from the installed source:
  `parse_dataset_handle` accepts the versioned form
  `owner/dataset/versions/<int>` (kagglehub/handle.py:140-166,
  NUM_VERSIONED_DATASET_PARTS=4) and `dataset_download(handle, path=...)`
  normalizes a dataset-relative path via `normalize_dataset_path`
  (kagglehub/datasets.py:35-61, dataset_paths.py:5-27 — rejects NUL, drive,
  leading '/', '..'). The pinned version+file assumption of handoff §1
  HOLDS → no NEEDS-DECISION on the API front.

## 1. Design decisions

### D1 — Config surface: separate `--kaggle-config` file (DEVIATION, evidence below)

The handoff §2.2.2 sketch (per-category `kaggle_datasets` key inside
categories.yaml, registered in `CONFIG_CATEGORY_KEYS`) is **provably
unsatisfiable** under this task's own fences:

- `tests/test_remediation_r11.py::test_shipped_yaml_uses_every_registry_key`
  (lines 1079-1088) asserts, for EVERY shipped category entry,
  `set(entry) == set(gh.CONFIG_CATEGORY_KEYS)` — adding any key to
  `CONFIG_CATEGORY_KEYS` fails it unless the shipped `categories.yaml` gains
  that key in all 7 categories, and categories.yaml is byte-identical-fenced
  (handoff §4; prompt hard rule).
- `tests/test_remediation_r11.py::test_non_string_category_key_is_a_config_error_not_a_crash`
  (lines 875-885) pins the unknown-category-key error message to contain
  `(allowed: {', '.join(sorted(gh.CONFIG_CATEGORY_KEYS))})` VERBATIM — so the
  accepted-key set cannot even be widened via a merged registry without
  breaking that verbatim assertion.
- `CONFIG_HARVESTER_KEYS` / `CONFIG_TOP_LEVEL_KEYS` have the identical
  reverse pin (r11 lines 1084-1085).

The repo's own recorded precedent for exactly this deadlock is the R-14 note
(gemma_dataset_harvester.py:869-876): config that cannot enter the yaml
registries "ride on run()'s argparse instead — zero yaml surface, zero
registry churn".

Therefore THIS task ships the pin list as a separate optional YAML file
selected by `run(--kaggle-config PATH)`:

```yaml
kaggle_datasets:
  python:
    - dataset: owner/dataset   # exactly one '/', no whitespace
      version: 3               # positive int — the pinned version
      file: data/train.csv     # dataset-relative, '/'-separated
      license: CC0-1.0         # optional declared license (or null)
```

- New registries: `KAGGLE_CONFIG_TOP_KEY = "kaggle_datasets"` and
  `CONFIG_KAGGLE_PIN_KEYS = frozenset({dataset, version, file, license})`.
  These are NEW names, NOT added to the four R-11-walked registries, so
  every R-11 pin keeps passing unchanged and the shipped yaml stays
  byte-identical and valid (B8).
- `validate_kaggle_config()` applies the SAME bounded-error discipline as
  `validate_config` (exact key paths `kaggle_datasets.<cat>[<i>].<key>`,
  `_bounded_repr`, `_unknown_keys_message`, `_CONFIG_ERROR_MAX_ITEMS` cap +
  suppression count, `ConfigError`).
- Categories named in the pin file but absent from categories.yaml are a
  loud ConfigError (no silently-ignored pins).
- Provider selection: `run()` calls
  `harvest_category(..., source=_category_dataset_source(cat, kaggle_pins))`;
  a category with pins → `KaggleSource`, everything else → `None` →
  harvest_category builds `HuggingFaceSource` from its own api/loader
  arguments exactly as before (no default change for any existing
  category/config).

### D2 — Identity: qualified keys minted by `discover()`

`KaggleDatasetInfo.id = qualified_dataset_key("kaggle", handle)` →
`"kaggle:owner/dataset"`. Every downstream write (state rows, schema-map
cache, content claims, staging stems, provenance sidecars, record
`source_dataset`) therefore keys the qualified id, with the raw handle kept
on the info object for the download call. HF ids are untouched (raw
passthrough — the data-integrity invariant). No auto-qualification was added
to `harvest_category` itself: the KAGGLE-1 contract (source=None → HF, raw
ids) stays byte-identical, and the existing
`test_custom_source_replaces_all_three_responsibilities` (raw id in state for
a provider="kaggle" custom source) keeps passing.

### D3 — Pin truth (B2)

`open_stream` writes `pin_report["pinned"] = False` FIRST (fail closed),
then `True` only after the open used the exact configured version+file.
A caller-requested `revision` that contradicts the pin raises
`KaggleSourceError` (the pipeline bounds it into LOAD_ERROR) instead of
streaming different bytes under a false revision label. The pin_report also
carries the provenance extras (`source_version`, `source_file`,
`source_checksum`, `source_url`) which the row loop copies into the sidecar
for non-HF providers; `declared_license` rides from `extract_license`.

### D4 — Cache (B7)

Bounded cache root: `KaggleSource(cache_dir=...)`, default
`$GEMMA_KAGGLE_CACHE_DIR` or `<tempdir>/gemma_dataset_harvester_kaggle_cache`
(deliberately OUTSIDE the corpus output tree — scratch downloads are not
corpus artifacts and the staging reconciliation audits everything under
output_dir). Layout: `<cache>/<owner>__<slug>/v<version>/<file...>`.
Hit → reuse (downloader not called); miss → download via kagglehub
(versioned handle), copy atomically (tmp + fsync + os.replace). Different
version ⇒ different path ⇒ no reuse.

### D5 — `tests/test_kaggle_source.py` static test updated (superseded contract)

`test_module_has_no_kaggle_import_text` banned the SUBSTRINGS
"import kaggle"/"from kaggle"/"import_kagglehub" anywhere in the module —
that cannot survive the handoff-§1-mandated guarded
`try: import kagglehub except ImportError` (the substring of the guarded
import matches the old needle). tree_audit's `--expect` list in handoff §5
REQUIRES tests/test_kaggle_source.py to be modified, so the test was
rewritten to the superseding KAGGLE-2 contract, keeping the original test id
and STRENGTHENING the check (AST, not substrings):

- no kaggle* import statement at module top level (walks `tree.body`);
- every kaggle* import anywhere must sit inside a function def (the guarded
  lazy helper `_kagglehub_module` — parent-link walk);
- `_kagglehub_module` must exist AND contain the kagglehub import (the
  absent-dependency path may not silently become "always None");
- `vars(gh)` still must not expose a lowercase-kaggle name.

The behavioral absence tests of KAGGLE-1 (meta_path-blocked full harvest +
subprocess import proof) remain untouched and still pass.

## 2. Battery log (final code, verbatim)

```
python -m pytest tests -q
  -> 907 passed, 1 skipped in 156.45s | PYTEST_EXIT=0
  (baseline 857 passed / 1 skipped + 50 new KAGGLE-2 tests, 0 failed)

python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py tests/test_kaggle_source_reads.py
  -> (no output) | PYFLAKES_EXIT=0
python -m pyflakes gemma_dataset_harvester.py
  -> (no output) | PYFLAKES_EXIT=0

python gemma_dataset_harvester.py --help
  -> usage banner incl. "[--kaggle-config PATH]" | HELP_EXIT=0

python qa_qc/probe_findings.py --expect-fixed
  -> "PROBES COMPLETE: 0/13 suspected defects confirmed."
     "SENTINEL: all probes fixed (0 confirmed) - exit 0" | PROBES_EXIT=0

python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,pyproject.toml,tests/test_kaggle_source.py,tests/test_kaggle_source_reads.py" --allow-untracked "handoffs/,qa_qc/reports/"
  -> "[1] SCOPE ... scope: PASS / untracked: PASS
      [2] BYTE-IDENTITY ... checked 639 tracked file(s); the only changes
          are the 4 declared file(s); byte-identity: PASS
      [3] EOL ... eol: PASS
      TREE AUDIT: PASS" | TREEAUDIT_EXIT=0
```

EOL byte counts (CR=0): gemma_dataset_harvester.py, pyproject.toml,
tests/test_kaggle_source.py, tests/test_kaggle_source_reads.py,
qa_qc/reports/KAGGLE-2_coder_notes.md — all CR=0.

`git status --porcelain` at return:
```
 M gemma_dataset_harvester.py
 M pyproject.toml
 M tests/test_kaggle_source.py
A  tests/test_kaggle_source_reads.py     (staged, NOT committed)
?? handoffs/KAGGLE-2_coder_handoff.md
?? qa_qc/reports/KAGGLE-2_coder_notes.md
```

The new test file was `git add`-ed (staged only, no commit) because
tree_audit's `--expect` treats it as a tracked modification; same
convention KAGGLE-1's new test file followed. HEAD unchanged: 203c030.

## 3. B5 scratch proof (absent dependency)

- Subprocess test
  `tests/test_kaggle_source_reads.py::test_module_imports_and_kaggle_source_fails_clearly_without_kagglehub`
  PASSED (sys.meta_path blocker makes every kaggle* import raise
  ImportError; the script proves `import kagglehub` fails, the module
  still imports, `KaggleSource([])` constructs, `open_stream` raises the
  clear KaggleSourceError naming kagglehub with
  `report["pinned"] is False`, and prints the sentinel NO-KAGGLEHUB-OK).
- KAGGLE-1's `tests/test_kaggle_source.py::test_module_imports_in_subprocess_without_kaggle`
  still PASSED unchanged.
- In-process: `test_missing_kagglehub_raises_clear_error_and_pipeline_statuses_it`
  PASSED — patched `_kagglehub_module() -> None`, open_stream raises
  KaggleSourceError("the optional 'kagglehub' package is required..."),
  and the pipeline records LOAD_ERROR with that bounded error_detail.

## 4. HF sidecar byte-identity proof (B3, scratch worktree at HEAD)

A fixture-harvest dump script ran identically at base 203c030 (detached
scratch worktree `C:\Users\jmc53\AppData\Local\Temp\opencode\k2_base`,
removed afterwards) and on the KAGGLE-2 tree:

- SIDECAR-KEYS (sorted) and SIDECAR-PAYLOAD (canonical JSON) and
  STATE-ROW: **IDENTICAL** between base and KAGGLE-2 (key set exactly the
  16 pre-KAGGLE-2 keys incl. staging_sha256; written_at popped by the
  script as the only wall-clock field).
- The single differing line was `staging_sha256`, which is bound to the
  staging BYTES — and the staging records embed the pre-existing
  wall-clock `harvested_at` field (every run's staging bytes differ; not
  a KAGGLE-2 property). With `harvested_at` canonicalized away,
  STAGING-CANONICAL-SHA256 is identical too
  (4fe53c7a4c6bcd97e6f951a318d58870f783d49dd7e5a5176b6d86a6c6084b84).
- Worktree cleanup note: `git worktree remove/prune` left permission-
  denied residue for MANY PRE-EXISTING stale worktree metadata dirs
  (defer-falsify, harden1_*, ...); the k2_base metadata dir WAS fully
  removed; `git worktree list` shows 9 pre-existing entries, none mine.

## 5. Live pull (handoff §6)

NOT RUN (no Kaggle credentials): `~/.kaggle/kaggle.json` absent,
`~/.kaggle/access_token` absent, `KAGGLE_USERNAME` unset. The fixture
path was fully exercised with the fake client instead (never skipped).

## 6. Acceptance criteria evidence

- **B1** — test_pinned_csv_rows_flow_through_the_pipeline /
  test_pinned_jsonl_rows_flow_through_the_pipeline /
  test_pinned_parquet_rows_flow_through_the_pipeline (fake client writes
  the pinned version+file; rows flow through harvest_category into
  materialized train/eval views; state row kaggle:acme/code-pins
  HARVESTED, sha "3"). Plus end-to-end run() wiring:
  test_run_level_kaggle_config_selects_the_pinned_source (exit 0,
  manifest datasets_harvested 1, exactly one download call).
- **B2** — test_pin_report_truthful_on_exact_version_and_file (pinned
  True + extras); test_pin_report_stays_false_when_revision_contradicts_the_pin
  (raises, report False, zero downloads);
  test_export_gate_blocks_unpinned_provenance_and_accepts_the_pinned_sidecar
  (real kaggle sidecar -> gate None; tampered pin -> REVISION_UNPINNED).
- **B3** — test_kaggle_sidecar_writes_additive_provenance_fields (all six
  fields, exact values, schema stays provenance.v2);
  test_kaggle_sidecar_records_declared_license_absence (declared_license
  null recorded); test_hf_sidecar_has_no_new_keys (exact pre-KAGGLE-2 key
  set) + the §4 base-vs-new byte-identity dump.
- **B4** — test_hf_and_kaggle_ids_sharing_a_string_do_not_collide
  ("acme/code-pins" vs "kaggle:acme/code-pins": two state rows, distinct
  stems/sidecars/owners); test_qualified_key_rejects_empty_and_colon_provider
  (""/":"/"a:b"/None/int raise ValueError; HF passthrough byte-identical).
- **B5** — §3 above (subprocess + in-process + pipeline LOAD_ERROR).
- **B6** — test_auth_failure_maps_to_load_error_with_backoff (LOAD_ERROR,
  error_detail, attempts=1, next_eligible_at set — R-5 matrix);
  test_not_found_failure_maps_to_load_error;
  test_format_failure_isolated_to_its_dataset;
  test_decode_failure_isolated_to_its_dataset;
  test_unsupported_file_format_maps_to_load_error;
  test_parquet_without_pyarrow_is_a_loud_dataset_failure. All reuse the
  frozen 11-status taxonomy (KaggleSourceError is a RuntimeError, inside
  EXPECTED_STREAM_ERROR_TYPES).
- **B7** — test_cache_hit_is_idempotent_and_skips_the_downloader (same
  version: downloader called once across instances);
  test_newer_version_never_reuses_the_older_file (same version re-run
  skipped with 1 download call; v4 -> fresh download, v3 cache file
  untouched, staging @4 written + @3 purged, records replaced).
- **B8** — full suite 907 passed / 1 skipped / 0 failed; shipped
  categories.yaml still validates with its exact category key surface
  (test_shipped_categories_yaml_still_validates); no catalog search
  (discover ignores search_query/top_k, performs zero downloads —
  test_discover_returns_exactly_the_configured_pins_no_search); no live
  network in any test.

## 7. Deviations and risks for the auditor

- **D1 (config surface)** — the handoff's literal "add the new key(s) to
  CONFIG_CATEGORY_KEYS / CONFIG_HARVESTER_KEYS" is unsatisfiable (report
  §1: two r11 pins prove it); shipped as a separate --kaggle-config file
  + new KAGGLE_CONFIG_TOP_KEY / CONFIG_KAGGLE_PIN_KEYS registries, the
  repo's own R-14 zero-yaml-surface precedent. New keys are registered
  and validated with the bounded discipline; categories.yaml untouched.
- **D5 (KAGGLE-1 static test rewritten)** — superseded contract, same
  test id, strictly stronger AST check (report §1 D5). tree_audit's
  --expect list REQUIRES this file to be modified.
- **Cache location** — default cache root is under the system temp dir
  (or $GEMMA_KAGGLE_CACHE_DIR); NOT auto-cleaned; keyed
  `<owner>__<slug>/v<version>/<file>`; downloads are copied through
  (double disk use vs kagglehub's own cache — deliberate: the bounded
  cache is ours, QAQC-verifiable, and the fake-client tests never touch
  kagglehub's cache).
- **License source** — the declared license is the operator-declared
  `license` field of the pin entry (entries are explicitly reviewed); a
  kaggle-API metadata read is deliberately deferred to the bounded-
  discovery task. Absence recorded as null.
- **Provenance extras flow** — only the BULK open's pin_report feeds the
  sidecar (the bulk acquisition produced the staged rows); the preview's
  3-row open contributes only the pin flag, as for HF.
- **Quarantine provenance** — _write_quarantine_provenance was NOT
  extended with the provider fields (handoff names only
  _write_staging_provenance; a quarantined-only kaggle acquisition has
  no corpus sidecar).
- **Live pull NOT RUN** — no Kaggle credentials in this environment
  (§5 above); QAQC should likewise fixture-verify.
- **Empty-pin-file edge** — validate_kaggle_config rejects an empty
  kaggle_datasets mapping / empty per-category list loudly (an explicitly
  configured pin list must list something; removing the key/file is the
  way to stay on HF).

## 8. Unverified (asserted, not executed here)

- A REAL kagglehub download against kaggle.com (no credentials; the API
  surface was verified OFFLINE from the installed kagglehub 1.0.3 source:
  parse_dataset_handle accepts "owner/dataset/versions/<int>",
  normalize_dataset_path rejects unsafe paths).
- The [kaggle] extra's pip resolution (kagglehub>=1.0.3,<2 / kaggle>=2,<3)
  — versions match the environment's tested 1.0.3 / 2.2.5 but pip was
  not exercised.

=== HANDOFF RETURN ===
TASK: KAGGLE-2 — Pinned Kaggle reads (second DatasetSource)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 203c030
HEAD_AT_RETURN: 203c030
TREE_AT_RETURN: 3 modified, 1 staged-new (tests/test_kaggle_source_reads.py), 2 untracked (handoff + report)
REPORT_PATH: qa_qc/reports/KAGGLE-2_coder_notes.md
BATTERY:
  pytest:           PASS 907 passed, 1 skipped | 0 failed
  pyflakes:         PASS exit 0 (module + both kaggle test files)
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS (exit 0, --kaggle-config listed)
  scope:            CLEAN (tree audit PASS; only the 4 declared files differ from HEAD)
  byte-identity:    CLEAN (639 tracked files checked; PASS)
  eol:              CLEAN (CR=0 on all 5 touched/written files)
CRITERIA:
  B1 "pinned read"       MET — tests/test_kaggle_source_reads.py::test_pinned_csv_rows_flow_through_the_pipeline (+jsonl/parquet/+run-level) PASS; fake client records (handle,versions/2,file); records land in train/eval views
  B2 "truthful pin"      MET — test_pin_report_truthful_on_exact_version_and_file (pinned True) + test_pin_report_stays_false_when_revision_contradicts_the_pin (raises, False) + test_export_gate_blocks_unpinned_provenance_and_accepts_the_pinned_sidecar (gate None vs REVISION_UNPINNED)
  B3 "provenance"        MET — test_kaggle_sidecar_writes_additive_provenance_fields (6 additive fields, schema provenance.v2) + test_hf_sidecar_has_no_new_keys + §4 base-vs-HEAD fixture dump IDENTICAL modulo harvested_at-bound staging_sha256
  B4 "qualified id"      MET — test_hf_and_kaggle_ids_sharing_a_string_do_not_collide + test_qualified_key_rejects_empty_and_colon_provider ("" / ":" / "a:b" / None raise ValueError; HF passthrough byte-identical)
  B5 "optional dep"      MET — subprocess test ...fails_clearly_without_kagglehub PASSED (meta_path blocker, NO-KAGGLEHUB-OK) + pipeline LOAD_ERROR with "kagglehub" error_detail (test_missing_kagglehub_...)
  B6 "failures surfaced" MET — test_auth_failure_maps_to_load_error_with_backoff (LOAD_ERROR, attempts=1, next_eligible_at set) + not-found/format/decode/unsupported/parquet-without-pyarrow tests; KaggleSourceError ⊂ EXPECTED_STREAM_ERROR_TYPES; no 12th status
  B7 "bounded cache"     MET — test_cache_hit_is_idempotent_and_skips_the_downloader (1 download across instances) + test_newer_version_never_reuses_the_older_file (v4 fresh download, v3 cache untouched, staging @4 written @3 purged)
  B8 "no regression"     MET — full suite 907 passed / 1 skipped / 0 failed; shipped categories.yaml validates with unchanged key surface; no catalog search (discover: 0 downloads, top_k ignored); no live network in tests
FILES_CHANGED:
  - gemma_dataset_harvester.py — KAGGLE-2 block (KaggleSource/KaggleDatasetInfo/KaggleSourceError, guarded lazy kagglehub import, bounded version+file cache, CSV/JSONL/Parquet row streaming, validate_kaggle_config + --kaggle-config run() wiring); qualified_dataset_key provider validation (carried item); _write_staging_provenance additive non-HF fields; row loop passes provider extras
  - pyproject.toml — [project.optional-dependencies] kaggle extra (kagglehub>=1.0.3,<2 + kaggle>=2,<3), NOT requirements.txt
  - tests/test_kaggle_source.py — test_module_has_no_kaggle_import_text rewritten to the superseded guarded-import contract (same id, AST-based, stronger); docstring note; nothing else touched
  - tests/test_kaggle_source_reads.py — NEW (staged, uncommitted): 50 tests covering B1-B8 with a fake kagglehub client, no network
TESTS_ADDED: 50  # tests/test_kaggle_source_reads.py (all ids prefixed test_)
APPROACH:
  KaggleSource implements the KAGGLE-1 DatasetSource protocol with config-pinned candidates only: discover() returns exactly N configured (handle, version, file, license?) entries under rank_source "config"; open_stream() downloads the versioned handle "owner/dataset/versions/<n>" through a guarded lazy kagglehub import into a cache keyed owner+version+file (atomic copy, idempotent), streams CSV/JSONL/Parquet, and writes truthful pin evidence plus provenance extras into pin_report. The row loop copies those extras into _write_staging_provenance's new additive fields (non-HF only; HF payloads byte-identical, schema version unbumped). Discovery ids are provider-qualified ("kaggle:owner/dataset" via qualified_dataset_key, hardened to reject empty/':'-bearing providers), so state/staging/provenance cannot collide with HF identities. Provider selection lives at the run() layer via a separate --kaggle-config YAML file (the categories.yaml registry surface is provably frozen by R-11 pins; the R-14 zero-yaml-surface precedent applies).
DEVIATIONS:
  - Config surface: per-category pins live in a SEPARATE --kaggle-config file with new registries KAGGLE_CONFIG_TOP_KEY/CONFIG_KAGGLE_PIN_KEYS instead of being added to CONFIG_CATEGORY_KEYS — the literal instruction is unsatisfiable (r11 test_shipped_yaml_uses_every_registry_key + the verbatim allowed-list message pin; categories.yaml is byte-identical-fenced). Evidence in report §1.
  - tests/test_kaggle_source.py::test_module_has_no_kaggle_import_text rewritten (same test id) to the superseded KAGGLE-2 contract: the handoff-mandated guarded `import kagglehub` cannot pass the old substring ban; the rewrite is AST-based and strictly stronger (no top-level kaggle imports; all kaggle imports confined to the guarded helper; helper must contain the import). tree_audit --expect requires this file modified.
  - The new test file was git-add-ed (staged, NOT committed) — required by tree_audit's tracked-diff shape, same convention as KAGGLE-1.
RISKS_FOR_AUDITOR:
  - Config-surface deviation D1 needs ratification (the separate-file design satisfies every B criterion but not the handoff §2.2.2 letter).
  - Cache default lives under the system temp dir ($GEMMA_KAGGLE_CACHE_DIR override) and is not auto-cleaned; downloads are copy-through (double disk).
  - declared_license is operator-declared in the pin entry (kaggle-API metadata deferred to the bounded-discovery task); absence recorded as null.
  - Only the BULK open's pin_report feeds the sidecar extras; _write_quarantine_provenance was deliberately not extended.
  - Live Kaggle pull NOT RUN (no credentials); kagglehub API verified offline from installed 1.0.3 source.
  - git worktree prune surfaced pre-existing permission-denied residue for 9 stale worktrees (not mine; untouched); my k2_base scratch worktree metadata was fully removed.
UNVERIFIED:
  - A real kagglehub network download — ASSERTED (offline source inspection only; no credentials in this environment)
  - pip install of the [kaggle] extra — ASSERTED (ranges match the tested 1.0.3/2.2.5; pip not exercised)
VERDICT: DONE
=== END RETURN ===

