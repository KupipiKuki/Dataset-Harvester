# Auditor Handoff — `DEFER-UNVERIFIED-1` (iterations 1–2)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `0d62c46` (iter-1 work uncommitted)
> **Working tree at issue:** DIRTY — the iteration-1 change set plus the iteration-2
> correction/test/report

---

## 1. Your role

You are the **AUDITOR** — final judgment gate. QAQC iteration 1 FAILed on one material
report-integrity defect; iteration 2 PASSed with FAIL-1 closed. You have no write access to
source/tests/probes/config; you may write only
`qa_qc/reports/DEFER-UNVERIFIED-1_iter2_audit.md`. Read the code and the correction
yourself and judge.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key (`Invalid API Key`), so this audit runs `opencode/mistral-large-4` — the
same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence
from coder (Qwen) and QAQC (GLM) is intact.

## 2. Objective and acceptance criteria (verbatim from the coder handoff)

**Objective:** add a recoverable deferral lever for the five sources that cannot be
source-validated yet. Unlike `--retire-source` (permanent exclusion), deferral moves the
source's rows out of the release views into a preserved archive and records a
`pending-verification` entry, so the release gate can pass now and a later pass can
attempt verification from other sources.

1. `--defer-source` removes every `(dataset, category)` row from the category's `train.jsonl`/`eval.jsonl` views (all revisions), atomically and byte-verbatim for every surviving line (content + terminator, same discipline as `_retire_strip_view_rows`), and writes the removed rows to a preserved archive: `<output_dir>/<category>/deferred/<slug>@<sha>__<stamp>.jsonl` (train rows first, then eval rows, in file order, raw bytes content+terminator). A sibling `<archive>.provenance.json` records the dataset, category, revision, per-view counts, the removed view/line locations in archive order, archive sha256/bytes, the duplicate profile, `deferred_by`, `note`, `deferred_at` UTC, `status: "pending-verification"`, and an empty `verification_attempts` list. The dataset id must be slugged for the filename (no raw `/`, `..`, or path separators; assert the archive stays under `deferred/`).
2. The deferral is recorded in the state DB as a new `deferred_sources` ledger (dataset_id, category, revision at deferral, rows_deferred_train/eval, archive_path, archive_sha256, archive_bytes, duplicate_profile JSON, deferred_by, note, deferred_at UTC, status) with a schema migration (v9 → v10) safe on an existing DB and a fresh one. The ledger row's PK is `(dataset_id, category)`.
3. A subsequent `--export-check` no longer counts the deferred dataset as a contributor (no view rows → no contributor entry), the report carries a top-level `deferred_sources` section with the archive/evidence fields, and the gate still exits 0 when no other blocker remains. The gate logic itself is unchanged: deferred sources are a read-only evidence section, not a verdict.
4. Idempotent: re-deferring an already-deferred source is a 0-row no-op — no view rewrite, no new archive, no ledger change. If rows are later re-materialized (a future compaction), a re-defer creates a **new** archive (distinct stamp), updates the ledger row to the new archive, and leaves the prior archive file on disk; the new provenance records the prior archive sha in `deferral_history`.
5. Staging files, provenance sidecars, `quarantine.jsonl`, `revised.jsonl`, and the state rows are **not** deleted (the `--recover` preserve-staging discipline). Deferral moves only the exported view rows. A fully-deferred view is emptied, never deleted.
6. The lever is lock-guarded under its own mode (`defer-source`), refuses with `RUN_EXIT_LOCKED` (2) while a harvest holds the lock, exits after the action, and composes with nothing else (like `--recover`). `--defer-note` and `--deferred-by` are required non-blank (validated before any lock/DB/archive work).
7. `--duplicate-report <path>` is optional: when supplied, read the DUP-CHECK-1 report, validate `schema`/`mode` and that `sources[dataset_id]` exists, and store that source block as the ledger/provenance `duplicate_profile`. When absent, store `null` with a note; do not invent counts. A supplied report that is invalid or lacks the source is a loud failure (exit nonzero, no rows moved, no archive/ledger write).
8. `--help` documents `--defer-source` / `--defer-note` / `--deferred-by` / `--duplicate-report`; the action is read-only apart from the views, archive, ledger, and report.
9. `HARVESTER_VERSION` bumps `0.9.0-live11` → `0.9.0-live12`; `SCHEMA_VERSION` bumps 9 → 10. Update the deliberate pins (`tests/test_remediation_near2.py`, `r13.py`, `r15.py` table set + version, `r16.py`, `r6.py`) without weakening any assertion.

## 3. Iteration history

- **Iteration 1 coder** (`DEFER-UNVERIFIED-1_iter1_coder.md`): DONE; criteria 1-9 MET; but
  its DEVIATIONS item 4 / RISKS claimed the archive was written before the view rewrite.
- **Iteration 1 QAQC** (`DEFER-UNVERIFIED-1_iter1_qa.md`): **FAIL** (FAIL-1) — the claim is
  inverted. The shipped code strips the views first; a crash leaves rows out of the views
  with no archive/ledger; a re-defer of a state-row-less dataset silently no-ops; rows are
  recoverable from preserved staging. All criteria were otherwise MET.
- **Iteration 2 coder** (`DEFER-UNVERIFIED-1_iter2_coder.md`): DONE; correction artifact
  `DEFER-UNVERIFIED-1_iter1_coder_correction.md`; module CRASH WINDOW paragraph; invariant
  test `test_defer_crash_window_write_order_and_staging_recovery`; typo fix; writes NOT
  reordered (future hardening); iter1 report untouched.
- **Iteration 2 QAQC** (`DEFER-UNVERIFIED-1_iter2_qa.md`): **PASS**; FAIL-1 CLOSED;
  correction/module/test agree; invariant test mutation-checked non-vacuous; battery green
  (r14 flake documented); doc-only fix concurred.

Architect verifications: `DEFER-UNVERIFIED-1_iter1_orchestrator_verify.md`,
`..._iter2_orchestrator_verify.md`.

## 4. Changed files (task only)

```
 M gemma_dataset_harvester.py
 M tests/test_duplicate_report.py           (literal version pin)
 M tests/test_remediation_near2.py          (literal schema pin)
 M tests/test_remediation_r13.py            (literal schema pin)
 M tests/test_remediation_r15.py            (exact table set + schema pin)
 M tests/test_remediation_r16.py            (literal version pin)
 M tests/test_remediation_r6.py             (literal version pin)
 M tests/test_retire_source.py              (literal schema pin)
?? tests/test_defer_source.py               (30 tests)
?? qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_orchestrator_verify.md
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa.md
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter2_coder.md
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter2_orchestrator_verify.md
?? qa_qc/reports/DEFER-UNVERIFIED-1_iter2_qa.md
```

Module: deferral section/shared strip core/ledger/gate section/CLI flags/dispatch, schema
v10, version live12, plus the iteration-2 CRASH WINDOW comment (comment-only). The five
sources/categories/revisions (from the candidate views) are in the coder handoff §3; the
coder never touched the candidate.

## 5. Review dimensions (weigh in this order)

1. **Preservation and recoverability.** Does the lever actually preserve the rows for later
   cross-source verification? The archive is the raw removed segments (train then eval);
   the provenance line map is the reconstruction authority; staging is untouched. Is the
   archive self-delimiting enough when a removed train tail is unterminated? Is the
   provenance sufficient to reconstruct?
2. **The crash window.** The shipped order strips views first, then archive/provenance/
   ledger. The iteration-2 fix is documentation + an invariant test, not a reorder. Is the
   residual window acceptable for the operator run of the five real sources, given all five
   have staging and the operator can re-materialize? Or should archive-first be required
   now? Rule explicitly; the new test polices the shipped order and must be re-pinned if
   reordered.
3. **Ledger/gate integrity.** `deferred_sources` schema v10, migration, idempotency,
   re-materialization history, gate section read-only, gate logic unchanged, `retired_sources`
   independent. Any data-loss or double-count vector?
4. **Archive/path safety.** Slug (no `/`, `..`, separators), under-`deferred/` guard,
   atomic blob/sidecar/ledger writes, `.tmp` discipline, empty archive for 0/0.
5. **CLI surface.** `--duplicate-report` nargs="?" (bare audit / PATH defer input; refusal
   shapes), `--defer-source` standalone/lock/validation, required note/identity, version/
   schema pins (including the two extra literal pins).
6. **Test adequacy.** 30 tests, falsification 29/30 at `941b520` (one non-vacuous
   bare-audit guard), mutation-checked order test; are the negative/crash cases pinned?
   Is the doc-only fix enough to prevent the false claim from recurring?
7. **Craft/truthfulness.** Correction artifact, module comment, coder reports, no false
   canonical sentence; the iter1 report remains immutable and is explicitly superseded.

## 6. Checks you may run (read-only)

```powershell
python -m pytest tests/test_defer_source.py -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is a known machine-load flake; judge per samples.

## 7. Verdict rules

REJECT only for material problems: a preservation/recoverability gap, an unacceptable
crash-window risk, a ledger/gate/migration defect, path-safety breach, missing negative
coverage, a false canonical sentence, or scope drift. Each REJECT needs numbered
REQUIRED-CHANGES. Do not reject for taste; record observations as SUGGESTIONS. APPROVE
means the task is done to audit standard and may be committed/executed.

## 8. Return contract

Write `qa_qc/reports/DEFER-UNVERIFIED-1_iter2_audit.md` (handoffs/README §7.6 order) and end
both it and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE:
AUDITOR; verdict APPROVE/REJECT; include FAIL-1 status and the crash-window ruling; REJECT
requires numbered REQUIRED-CHANGES; findings tagged `[material]`/`[observation]` with
`file:line`; header records the provider substitution).