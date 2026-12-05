# QAQC Handoff — `DEFER-UNVERIFIED-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `fede8b9`
> **Recorded handoff base:** `941b520` (docs-only delta)
> **Working tree at issue:** DIRTY — expected change set: `gemma_dataset_harvester.py`,
> `tests/test_defer_source.py` (new), seven version/schema pin files (five named + two
> extra literal pins), and the coder report/probe under `qa_qc/reports/`

---

## 1. Your role

You are **QAQC**: independent verifier, deliberately a different model family from the
coder. Do not modify source, tests, probes, or config; write evidence scripts and your
report only under `qa_qc/reports/`. When in doubt, FAIL with specifics.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key (`Invalid API Key`), so this execution uses `opencode/glm-5.3-flash` —
the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence
from the coder (Qwen) is intact; the intended roster stays in the agent frontmatter.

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

**Binding context:** `_retire_strip_view_rows` / the shared `_strip_dataset_view_rows`
core, `_run_retire_source` and the `retired_sources` ledger/report section are the
precedents; `build_export_gate_report` / `_run_export_check` carry the new
`deferred_sources` section; `_dataset_sha_key`; the five sources have no state row, so
the single distinct view-row sha is the revision (recorded with
`revision_evidence="view_rows"` and the full `view_revisions` set). DUP-CHECK-1 report
shape: top-level `schema`/`mode`/`threshold`, `sources[dataset_id]` with
rows/train/eval/rows_with_duplicates/internal/cross_source/unique_rows.

## 3. Coder report (read in full)

`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` — verdict **DONE**. Claims: 29 new
tests; full suite 825/1; release split 824/1/1; isolated r14 pass; pyflakes 0; help shows
the four flags; falsification 28/29 at `941b520`; firsthand `ALL PASS`; candidate/fences
untouched. Deviations: baseline arithmetic (797+29=826), two extra literal version pins,
`--duplicate-report` nargs="?" (bare audit / PATH defer input; refusal shapes), 0/0 empty
archive, slug dot-collapse.

## 4. Architect verification (reproduce, do not trust)

`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_orchestrator_verify.md`. Observed this session:
full suite **825 passed / 1 skipped**, release split **824/1/1 deselected**, new tests
**29 passed**, pyflakes 0, help 0, firsthand `ALL PASS`, EOL CR=0 on 11 files;
falsification at `941b520` **28 failed / 1 passed** (the pass is
`test_bare_duplicate_report_still_runs_the_audit`, a DUP-CHECK-1 regression guard, not
vacuous). Deviations 1-4 ratified (flag shape, extra pins, 0/0 archive, slug). Scope:
8 modified + 3 untracked; no config/probe/fence change.

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_defer_source.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
git status --porcelain
git diff HEAD --stat
```

The `r14 parallel_speed` test is a known machine-load flake; judge per sample, not one
wall-clock run.

## 6. Firsthand requirements (do not trust the coder or the architect)

1. **Archive byte-exactness** — build a fixture with mixed CRLF/LF, a blank/torn/
   undecodable surviving line, a removed unterminated train tail, and removed eval rows;
   assert the archive equals the removed raw segments (train then eval) byte-for-byte,
   the provenance line map reconstructs the original segments, and the archive/ledger/
   sidecar sha256+bytes agree. **Rule explicitly on the unterminated train-tail -> eval
   boundary:** the raw concatenation is not line-parseable at that boundary; is that
   acceptable for a byte archive, or is a view separator / per-view archive required?
2. **Ledger/provenance** — verify fields (dataset/category/revision incl.
   `revision_evidence`/`view_revisions`), counts, archive path/sha/bytes, duplicate
   profile, identity, note, UTC, status, `verification_attempts`, `deferral_history`.
3. **Duplicate-report ingestion** — valid DUP-CHECK-1 report stores the exact
   `sources[dataset]` block in ledger + provenance; absent -> null with a note;
   invalid/non-JSON/wrong schema/wrong mode/missing source -> loud failure with no view,
   archive, ledger, or report change.
4. **Flag shapes** — bare `--duplicate-report` still runs the DUP-CHECK-1 audit and
   writes `duplicate_report.json`; `--duplicate-report PATH` without `--defer-source` is
   refused before work; bare `--duplicate-report` with `--defer-source` is refused before
   work; `--defer-source ... --duplicate-report PATH` works. Confirm no pre-existing DUP
   behavior regressed (28 DUP tests + a manual bare run).
5. **Gate** — pre/post `--export-check`: contributor entry disappears, `deferred_sources`
   section carries the evidence, `retired_sources` still works independently, and the
   gate exits 0 when only the deferred source was blocking (0 view failures).
6. **Idempotency / re-materialization** — second call: 0 rows, no new archive, ledger
   untouched; re-materialize the rows and re-defer: a second archive with a distinct
   name, first preserved, ledger updated, `deferral_history` chains the prior sha.
7. **Migration** — fresh DB v10; an existing v9 DB (drop `deferred_sources`, set
   `user_version=9`, reopen) gains the empty table, keeps data, and the CLI works; the
   exact migrated-table-set pin includes `deferred_sources`.
8. **Preservation** — staging, sidecars, quarantine, revised, and state rows are
   byte-identical; a fully-deferred view is emptied, not deleted; no `.tmp` residue.
9. **Lock / validation** — held lock -> `RUN_EXIT_LOCKED`, nothing moved/created; missing
   or blank note/identity/dataset id fails before lock/DB/archive work.
10. **Path safety** — adversarial ids (`../evil`, `a/b/../c`, Windows separators, `..`,
    `or g|h:..`, empty) produce inert archive names under `<category>/deferred/`.
11. **Pins/falsification/EOL** — the seven pin diffs are literal-only; no test weakened;
    falsification 28/29 at `941b520` for the right reason; the one pass is the bare
    duplicate-audit regression guard, not vacuous; CR=0 on every new/modified file.

## 7. Judgment items (not automatic failures)

- `--duplicate-report` nargs="?" changes the DUP-CHECK-1 CLI surface (bare form kept;
  path form is defer-only). Ratify or require a different flag name.
- Archive self-delimiting on a malformed unterminated train tail (see 6.1).
- Per-file atomicity and the crash window (orphan archive, no row loss).
- Compaction can re-materialize rows; the operator re-defers (chained history); ledger
  hardening out of scope (SRC-RETIRE-1 precedent).
- Absolute archive paths in the ledger/provenance.
- 0/0 empty archive for a state-known/viewless dataset.
- The duplicate profile is stored verbatim; the DUP report still lacks an in-JSON legend.

## 8. Verdict rules

FAIL if a battery item fails (allowing the documented r14 flake only when the isolated
speed check and the rest of the suite are green), an acceptance criterion is unmet, a
test is weakened/vacuous, scope drifts, EOL is broken, a fence/production path is touched,
or a canonical sentence is false. PASS only when all of the above are clean.

## 9. Return contract

Write `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa.md` using the section order in
`handoffs/README.md` §7.6, and end both the file and your chat reply with the identical
`=== HANDOFF RETURN ===` block (ROLE: QAQC; verdict PASS/FAIL). FAIL requires numbered
FAILURES with evidence and an acceptance-testable required change; include the r14
samples and the release-gate split; record the provider substitution in the header.