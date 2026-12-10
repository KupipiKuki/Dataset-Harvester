# QAQC Handoff — `KAGGLE-2` (iteration 1)

> **Execution mode:** A (repo access + shell)
> **Issued:** 2026-12-06 by the orchestrator
> **Repo:** `C:\Git\Dataset Harvester`
> **Branch:** `codex/kaggle-source-plan`
> **Base commit (HEAD):** `203c030`
> **Working tree at issue:** DIRTY — `gemma_dataset_harvester.py`,
> `pyproject.toml`, `tests/test_kaggle_source.py` modified;
> `tests/test_kaggle_source_reads.py` staged-new; `handoffs/`, `qa_qc/reports/`
> untracked.

---

## 1. Your role

You are **QAQC**: independent verifier, different family from the coder (coder
GLM-5.3-Flash; you Mistral Large 4). Skepticism, not repair.

- Do not modify source or tests. Evidence only under `qa_qc/reports/`.
- FAIL with specifics if anything is unmet.

---

## 2. Objective (verbatim from the coder handoff §2.3)

> - **B1. Pinned read works (fixture):** given a pinned `owner/dataset@version` +
>   file, `KaggleSource` resolves that exact version and file, streams its rows
>   through the existing pipeline, and yields harvested records — proven with a
>   fake Kaggle client (no live network).
> - **B2. Truthful pin evidence:** `open_stream` sets `pin_report["pinned"]=True`
>   only when the configured version+file were the ones used; an unpinned/failed
>   resolution reports `False` (and the existing export gate blocks unpinned
>   provenance — verify it still does).
> - **B3. Provenance:** a Kaggle harvest writes the additive provenance fields
>   (provider, version, file, checksum, url, declared license or its absence);
>   HF sidecars are byte-identical to pre-KAGGLE-2 (no new keys).
> - **B4. Provider-qualified identity:** Kaggle ids are namespaced via
>   `qualified_dataset_key`; an HF id and a Kaggle id that share a string do not
>   collide in state; HF ids stay raw. (Includes the carried validation: empty/`:` provider raises.)
> - **B5. Optional dependency:** module imports and the existing suite runs with
>   `kagglehub`/`kaggle` absent; a missing dependency produces a clear per-dataset
>   failure (existing status family), not a crash.
> - **B6. Failures surfaced:** auth/access/format/failed-resolution map to
>   existing transient/terminal statuses + `schema_json` signal; no new status
>   code; Retry/backoff rules apply.
> - **B7. Bounded cache:** downloads are cached by version+file; re-running the
>   same version is idempotent; a newer version does not reuse the old file.
> - **B8. No regression / no scope creep:** the full existing suite passes
>   unchanged; HF default behavior identical; no catalog search; no live network
>   in tests.

---

## 3. Coder's report (verbatim)

```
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
  B1 MET; B2 MET; B3 MET; B4 MET; B5 MET; B6 MET; B7 MET; B8 MET
FILES_CHANGED:
  - gemma_dataset_harvester.py — KAGGLE-2 block (KaggleSource/KaggleDatasetInfo/
    KaggleSourceError, guarded lazy kagglehub import, bounded version+file cache,
    CSV/JSONL/Parquet streaming, validate_kaggle_config + --kaggle-config run()
    wiring); qualified_dataset_key provider validation (carried item);
    _write_staging_provenance additive non-HF fields; row loop passes provider extras
  - pyproject.toml — [project.optional-dependencies] kaggle extra
  - tests/test_kaggle_source.py — test_module_has_no_kaggle_import_text rewritten (same id, AST)
  - tests/test_kaggle_source_reads.py — NEW, 50 tests
TESTS_ADDED: 50
DEVIATIONS:
  - Config surface: pins live in a SEPARATE --kaggle-config file (new registries),
    not CONFIG_CATEGORY_KEYS (r11 test_shipped_yaml_uses_every_registry_key makes
    the literal instruction unsatisfiable).
  - tests/test_kaggle_source.py::test_module_has_no_kaggle_import_text rewritten to
    the superseded guarded-import contract (AST-based, stricter).
  - New test file git-add-ed (staged).
RISKS_FOR_AUDITOR:
  - D1 ratification, cache location/retention, declared_license config-declared,
    only bulk pin_report feeds sidecar, live NOT RUN.
UNVERIFIED:
  - Real kagglehub network download — ASSERTED (no credentials)
  - pip install of [kaggle] extra — ASSERTED
VERDICT: DONE
=== END RETURN ===
```

**Orchestrator verification already performed (reproduce, do not trust):**
- Suite **907 passed, 1 skipped**; pyflakes exit 0; probe sentinel exit 0.
- `--help` lists `--kaggle-config`.
- Tree audit PASS with 4 declared files.
- **Deviations D1 (separate config file) and D2 (AST test rewrite) were RATIFIED
  by the auditor** (`qa_qc/reports/KAGGLE-2_iter1_audit.md` §2) — I verified the
  r11 registry test makes the literal instruction unsatisfiable, and that the
  guarded `import kagglehub` lives inside `try/except ImportError` in
  `_kagglehub_module` (`gh:5732-5746`). **Do not re-litigate these; still verify
  the resulting behavior.**
- My own provenance probe: HF sidecar key set unchanged, Kaggle sidecar adds
  exactly the six fields, `declared_license=None` when absent.
- My own key probe: `qualified_dataset_key` raises on `""`, `":"`, `"a:b"`,
  `None`.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests/test_kaggle_source.py tests/test_kaggle_source_reads.py
python gemma_dataset_harvester.py --help
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,pyproject.toml,tests/test_kaggle_source.py,tests/test_kaggle_source_reads.py" --allow-untracked "handoffs/,qa_qc/reports/"
git diff 203c030 --stat
```

Additional (firsthand):

1. **B1:** read `KaggleSource.discover`/`open_stream`; confirm the versioned
   handle `owner/dataset/versions/<n>` and the dataset-relative file are exactly
   the configured pin; confirm the fake-client tests exercise the real pipeline.
2. **B2:** confirm the export gate requires `revision_pinned_bulk is True`
   (`gh:8824` region) and that an unpinned Kaggle sidecar is blocked. Try a
   contradiction (pin one version, client returns another) in a scratch copy.
3. **B3:** reproduce my provenance probe (HF key set unchanged; Kaggle +6 only).
4. **B4:** confirm a Kaggle id and an HF id sharing a string do not collide in
   the state DB; HF stays raw.
5. **B5:** with your OWN `sys.meta_path` blocker for `kaggle`/`kagglehub`, import
   the module and run a Kaggle harvest → statused failure, not a crash.
6. **B6:** confirm no new status code; Kaggle errors map to LOAD_ERROR-family +
   backoff.
7. **B7:** idempotent same-version rerun; newer version does not reuse older file.
8. **B8:** `git diff 203c030 -- tests/` shows only the two kaggle test files;
   confirm HF default category takes the no-`source=` call path (frozen doubles
   safe).
9. **Non-vacuity:** remove (scratch) the pin_report truthfulness assignment and
   confirm a test fails; hard-code the Kaggle provider id and confirm a test fails.

---

## 5. Verdict rules

**FAIL** if any battery item fails; a criterion is unmet; existing tests were
weakened beyond the TWO ratified deviations (D1 config file, D2 AST test
rewrite — those are ruled, but a *further* test edit is not); new tests are
vacuous; scope drift beyond the 4 declared files; the HF default path changed;
a Kaggle path can crash instead of failing with a status; EOL broken; the coder
overclaimed.

**PASS** only when all clean.

---

## 6. Return contract

Write `qa_qc/reports/KAGGLE-2_iter1_qa.md` (README §7.6 skeleton). Append and
paste the same block:

```
=== HANDOFF RETURN ===
TASK: KAGGLE-2 — Pinned Kaggle reads (second DatasetSource)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 203c030
HEAD_AT_RETURN: <sha>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/KAGGLE-2_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  B1 "<criterion>"  MET | UNMET — <evidence>
  ... B2..B8
FIRSTHAND:
  - <item>          PASS | FAIL | NOT RUN — <result>
DISPOSITIONS:
  - D1 config file   ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - D2 AST rewrite   ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
FAILURES:
  1. <failure> — evidence — required change
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim>
VERDICT: PASS | FAIL
=== END RETURN ===
```

---

## 7. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/`, `pyproject.toml`,
  `qa_qc/*.py`, configs.
- Do not touch `tests/test_remediation_p0p1_iter4.py` (CRLF).
- Do not commit/stash/checkout. No live network (no Kaggle credentials anyway).
- Scratch/worktrees under `C:\Users\jmc53\AppData\Local\Temp\opencode\`.
