# DEFER-UNVERIFIED-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
| --- | --- |
| Task | `DEFER-UNVERIFIED-1` — recoverable deferral lever (`--defer-source` + `deferred_sources` ledger + `deferred/` archive + gate section) |
| Role | QAQC (independent verifier; deliberately a different model family from the coder) |
| Execution mode | A (repo access) |
| Base commit (dispatch) | `fede8b9` |
| HEAD at verification | `7576f9b` = `fede8b9` + the docs-only QAQC-handoff commit (`git diff --stat fede8b9..7576f9b` → 1 file, +153, handoff markdown only) |
| Working tree | DIRTY, uncommitted — 8 modified tracked + 3 untracked task/evidence files, exactly the expected set |
| Date | 2026-12-05 |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`), so this execution ran **`opencode/glm-5.3-flash`** — the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence from the coder (Qwen) is intact. |
| Verdict | **FAIL** (one material report-integrity defect; all acceptance criteria and all battery items verified green firsthand) |

## 2. Commands run + trimmed output

All commands executed this session, this tree, this verifier. r14 timing is machine-load sensitive; three fresh samples are recorded.

### 2.1 `python -m pytest tests/ -q`
```
825 passed, 1 skipped in 128.23s (0:02:08)
```
Skip is the pre-existing environment-gated r15 `importorskip('dataset_freshness_auditor')`.

### 2.2 `python -m pytest tests -q -m "not parallel_speed"` (release-gate split)
```
824 passed, 1 skipped, 1 deselected in 104.96s (0:01:44)
```

### 2.3 `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` (3 samples)
```
sample 1 : 30.6152701s rc=0
sample 2 : 29.6057315s rc=0
sample 3 : 29.4650072s rc=0
```
Also passed inside the 2.1 full run. The flake leg is green on this machine (3/3 + full-run pass).

### 2.4 `python -m pytest tests/test_defer_source.py -v`
```
collected 29 items ... 29 passed in 5.59s
```
All 29 named tests enumerated and green (list captured in the session log).

### 2.5 `python -m pyflakes gemma_dataset_harvester.py`
```
(no output) PYFLAKES_EXIT=0      (also tests/test_defer_source.py: exit 0)
```

### 2.6 `python gemma_dataset_harvester.py --help`
Exit 0; usage documents `[--duplicate-report [PATH]]`, `--defer-source DATASET_ID`, `--defer-note RATIONALE`, `--deferred-by IDENTITY`.

### 2.7 Firsthand scripts
- `python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py` (coder's script, re-run by QAQC) → exit 0, `FIRSTHAND: ALL PASS` (re-materialization: second archive `...054337575491Z.jsonl`, first preserved, `deferral_history: ['2cd474efd68e']`).
- `python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` (**QAQC's own independent probe**, written for this verification, 47 checks) → `QAQC PROBE: 47/47 checks passed / ALL PASS`.

### 2.8 Scope
```
git status --porcelain:  M gemma_dataset_harvester.py, M tests/test_duplicate_report.py,
  M tests/test_remediation_near2.py, M tests/test_remediation_r13.py,
  M tests/test_remediation_r15.py, M tests/test_remediation_r16.py,
  M tests/test_remediation_r6.py, M tests/test_retire_source.py,
  ?? qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py, ?? ..._iter1_coder.md,
  ?? ..._iter1_orchestrator_verify.md, ?? tests/test_defer_source.py
git diff HEAD --stat: 756 insertions(+), 36 deletions(-) across the 8 files
```

## 3. Per-criterion table

| # | Criterion (condensed) | Verdict | Evidence (QAQC firsthand) |
|---|---|---|---|
| 1 | Byte-verbatim view strip (all revisions), archive `<cat>/deferred/<slug>@<sha>__<stamp>.jsonl` train-then-eval raw segments, provenance line map/counts/sha/bytes/profile/identity/note/UTC/status/`verification_attempts`, slug safety | MET | Probe A1–A11, A3b: mixed CRLF/LF/CR + blank/torn/undecodable survivors byte-identical; archive == removed raw segments exactly; provenance line map reconstructs the archive from the ORIGINAL files; sha256/bytes agree across archive/ledger/sidecar; fully-deferred eval emptied, not deleted; no `.tmp` |
| 2 | `deferred_sources` ledger, PK (dataset_id, category), v9→v10 safe on fresh + existing DBs | MET | Probe B1–B6, G1–G4: every field verified incl. `revision=shaOLD` (sorted-first view-row sha), `revision_evidence=view_rows`, full `view_revisions`; UTC-aware `deferred_at`; fresh DB uv=10; v9 DB (drop table + `user_version=9`) migrates in place, retired+state rows intact, CLI works; migrated table set == fresh table set (delta `[]`) |
| 3 | Gate: deferred dataset not a contributor, top-level `deferred_sources` section, exit 0 when it was the only blocker, gate logic unchanged | MET | Probe E1–E4: pre `rc=3`/`STATE_MISSING` → post `rc=0`, contributors `[]`, section carries revision/counts/archive sha/status; `retired_sources` key still present and independent; `test_defer_and_retire_sections_are_independent` green |
| 4 | Idempotent 0-row no-op; re-materialization → new archive, ledger upsert, old archive preserved, `deferral_history` chains | MET | Probe F1–F4: repeat defer → views byte-identical, deferred/ listing identical, ledger row identical; re-materialized re-defer → 2nd archive distinct, 1st byte-preserved incl. sidecar, ledger upserted, history chains prior sha; a 3rd event chains BOTH priors |
| 5 | Staging/sidecars/quarantine/revised/state untouched; emptied view, never deleted | MET | Probe H1–H3: whole-tree byte diff → changed == {train, eval}, added == 2 under `deferred/`, removed == ∅, state row equal; no `.tmp` |
| 6 | Lock mode `defer-source`, `RUN_EXIT_LOCKED(2)`, nothing moved; note/identity/dataset-id validated before any work | MET | Probe I1–I2, D2, J2: held lock → rc 2, views unchanged, no `deferred/`, no DB file; releases after; blank note/identity/id raise ValueError with no lock/DB/archive artifacts |
| 7 | `--duplicate-report PATH` optional input; validate schema/mode/source; absent → null + note; invalid → loud, nothing touched | MET | Probe C1–C5: exact `sources[ds]` block in ledger (parsed) + provenance (verbatim); absent → SQL NULL (column literally NULL) + note; 6 invalid variants (missing file, non-JSON, wrong schema, wrong mode, no sources map, missing source) each raise ValueError with views/archives/ledger byte-identical; PATH-without-defer and PATH-with-export-check refused pre-work |
| 8 | `--help` documents the four flags; action read-only apart from views/archive/ledger/report | MET | §2.6; probe H file-diff shows writes confined to views + `deferred/*`; report changed only on explicit `--export-check` |
| 9 | live11→live12, schema 9→10, seven pins literal-only, no weakening | MET | Diff read in full: near2:217–226 (→10), r13:872–878 (→10), r15:1399–1406 (exact migrated-table set + `deferred_sources`), r16:1074–1078 (→live12), r6:431–434 (→live12), retire:487–491 (→10), duplicate_report:182–185 (→live12) — literal constants + docstrings only; zero assertions removed/weakened |

## 4. Firsthand checks

### 4.1 Archive byte-exactness and the unterminated-tail boundary
Fixture: mixed LF/CRLF/CR terminators, blank + torn + undecodable surviving lines, TWO removed revisions in train, an **unterminated train tail** (`term=b""`), and removed eval rows (CRLF + LF). Verified (probe A1–A11, A3b): archive bytes == `gone_crlf + gone_old + tail_unterm + eval_gone_crlf + eval_gone` exactly; the provenance `removed_lines` map re-sliced over the ORIGINAL files reconstructs the archive byte-for-byte; map order is train lines 2,3,9 then eval lines 1,2.

**Boundary ruling (required by the handoff §6.1): ACCEPT the raw concatenation; no separator/per-view archive required.** The archive at that boundary is genuinely not line-parseable JSONL: the unterminated train tail and the first eval row form ONE physical line (`}{ ` adjacency; probe A11 demonstrates `json.loads` failing on it). This is acceptable because (a) acceptance criterion 1 mandates the archive BE the removed raw bytes (content+terminator, train then eval) — any separator or per-view split would violate the byte-exact-replay contract it defines; (b) the provenance `removed_lines` map is the authoritative boundary record and provably reconstructs the segments (A7); (c) real candidate views are writer-produced and always terminated — the case requires a hand-corrupted view. The recovery consumer is the future verification pass, which reads archive + line map + ledger together.

### 4.2 Ledger/provenance fields
Probe B1–B6: all fields present and correct (dataset/category/`revision=shaOLD`/counts 3+2/archive path+sha+bytes/identity/note/UTC-aware `deferred_at`/status `pending-verification`); provenance adds `revision_evidence="view_rows"`, `view_revisions=["shaOLD","shaR"]`, `verification_attempts: []`, `deferral_history: []`, `schema: "deferred-source.v1"`; absent report → the SQL column is literally NULL with an explanatory note; ledger `archive_path` is absolute.

### 4.3 Duplicate-report ingestion, flag shapes, bare audit
Probe C1–C5/D1–D2 plus a **subprocess CLI bare audit**: `--duplicate-report` (bare) → exit 0, `duplicate_report.json` written, `mode: duplicate-report`, `sources: ['org/dupA']`, rows 3 — the DUP-CHECK-1 contract survives the `nargs="?"` reshape. `tests/test_duplicate_report.py` (25 tests) + `tests/test_retire_source.py` (13 tests) → **41 passed in 22.87s** (the dispatch's "28 DUP tests" figure does not match the tree; the real DUP surface is 25 + the 41 combined run + the manual audit — all green). Both new refusal shapes (`PATH` without `--defer-source`; bare flag with `--defer-source`; also `PATH` with `--export-check`) raise ValueError before any lock/DB/archive/view artifact exists.

### 4.4 Gate, idempotency, re-materialization, migration, preservation, lock, path safety
Probe E1–E4, F1–F4, G1–G4, H1–H3, I1–I2, J1–J2, L1 — all green (details in §3). Adversarial ids `../evil`, `a/b/../c`, `c:\d`, `..`, `or g|h:..` all defer to inert names strictly inside `<cat>/deferred/` (e.g. `evil__2d6afc7109@shaS0__…Z.jsonl`, `___5ec1f7e700@shaS3__…Z.jsonl` for `..`); blank id refused pre-work; direct `_defer_archive_slug("", …)` → `___e3b0c44298@sha` (inert).

### 4.5 Crash-window probe (the FAIL driver)
Probe K1/K2, executed against the shipped code with call-order spies and a simulated crash:
```
K1 order=['rewrite:train.jsonl', 'write:deferred/']   → view REWRITES happen BEFORE the archive write
K2 crash after the strip, before the archive write:
   views (b"", b"") — rows GONE; no archive; ledger row None
   re-defer after such a crash: rc=0, ledger row=None  ("nothing to defer" — silent no-op)
```
The rows remain recoverable only from the preserved staging files — not by re-running the lever.

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** exactly the expected set — module, new test file, 7 test-file pin updates, coder report + firsthand script (+ the orchestrator's verify report and my probe/report). `git diff HEAD -- configs/ qa_qc/probe_findings.py .github/ pyproject.toml` → empty; no untracked fence paths; `harvested_datasets/`, `harvester_state.db`, candidate gitignored and mtimes from Dec 2 (untouched).
- **EOL:** CR=0 in all 11 task-touched text files + my probe (byte-counted: module 501,238 B, tests 48,036 B, etc.).
- **Counts:** baseline collect at `941b520` (worktree, without the new file) = **797** (796 + 1 deselected); +29 new = 826 collected → 825 passed + 1 pre-existing skip; release split 824/1/1. The coder's arithmetic is correct; the handoff's "824" was stale.

## 6. Falsification results

QAQC reproduced the falsification itself in `git worktree add %TEMP%\opencode\defer_falsify_qaqc 941b520 --detach` (never `git stash`), copying ONLY `tests/test_defer_source.py`:
- Pre-fix module `defer-source` occurrences: **0** (Select-String count).
- `python -m pytest tests/test_defer_source.py -q` → **28 failed, 1 passed in 10.64s**.
- Failing for the right reason: `error: unrecognized arguments: --defer-source org/x --defer-note …` (the flags do not exist at `941b520`).
- The single pass is `test_bare_duplicate_report_still_runs_the_audit` — re-verified in isolation (`1 passed`): DUP-CHECK-1 predates the base commit, so the bare-audit form legitimately works pre-fix. NOT vacuous: it runs the real audit and asserts rc 0, the written report, `mode`, and both source ids. It guards the flag-reshape regression, not the new lever.
- Worktree checkout removed afterwards; only the `.git/worktrees` admin-dir metadata deletion hits the repo's pre-existing Windows "Permission denied" quirk (shared with 9 stale admin dirs from earlier sessions; the checkout itself is gone).

## 7. Failures

1. **FAIL-1 (report integrity / material risk misdescription): the coder report's crash-window claim is factually inverted, and the inverted claim is exactly the operator guidance for the failure mode.** `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder.md` DEVIATIONS item 4 states: *"Crash-window ordering: archive + sidecar are written BEFORE the view rewrite and ledger upsert; a crash between steps can orphan an additive archive (no data loss; a re-defer completes the event)"*, and RISKS_FOR_AUDITOR repeats *"crash window leaves an additive orphan archive — no row loss"*. The shipped code does the opposite (probe K1): `_strip_dataset_view_rows` atomically rewrites each view (`os.replace`) BEFORE `_atomic_write_blob` writes the archive, the provenance sidecar, and the ledger row. Probe K2 proves the real window: a crash in it leaves the rows removed from the views with NO archive and NO ledger row, and a re-defer of a state-row-less dataset (all five real targets) then silently no-ops ("nothing to defer", `rc=0`, ledger row None) — so the report's remedy "a re-defer completes the event" LOSES the deferral event; recovery requires re-materializing from staging, which the report does not say. "No row loss" holds only via the preserved staging files. The module's own DEFER block comment makes no ordering claim (it is accurate), so the canonical code docs are clean — the defect is confined to the coder report's risk surface, but it is the sentence the auditor and the operator would rely on when executing the five real deferrals.
   **Required change (acceptance-testable):** correct the coder report (DEVIATIONS item 4 and RISKS_FOR_AUDITOR) to state the true order and consequence — views are rewritten before the archive/sidecar/ledger; a crash in that window leaves rows out of the views with no archive and no ledger row; a re-defer then silently no-ops for state-row-less datasets; rows remain recoverable only from staging — AND document the same in the module's DEFER-UNVERIFIED-1 block comment (a short CRASH WINDOW paragraph), so the operator-facing text matches the shipped code. Acceptance test: `Select-String` over the report and the module block finds the corrected description and zero occurrences of the "archive … written BEFORE the view rewrite" claim; probe `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` (checks K1/K2) still passes; full battery green. — *Recommended but optional:* reorder to archive-first (write the archive from the in-memory segments before the view rewrite, splitting the strip helper into read/rewrite phases) so the window becomes the benign orphan-archive case the report already describes; if done, re-run the battery and the falsification.

## 8. Open flags for the next role

1. **Flag shape (`nargs="?"`) — RATIFIED.** Bare form byte-for-byte intact (41 retire/dup tests + a subprocess CLI audit verified); PATH form is defer-input; both ambiguous shapes refused pre-work. No material defect.
2. **Archive self-delimiting — ACCEPTED** (§4.1 ruling): raw concatenation is the criterion-mandated contract; the provenance line map is the boundary authority. Document the non-line-parseable-boundary caveat wherever the archive format is next touched (future verification pass).
3. **Compaction re-materialization — ACCEPTED** per the SRC-RETIRE-1 precedent: chained `deferral_history` proven (3-event chain). Ledger hardening against compaction stays out of scope.
4. **Absolute archive paths — ACCEPTED** with a portability note (fine for the candidate; a moved corpus would need path rewriting).
5. **0/0 empty archive — ACCEPTED** (precedent parity; `test_defer_state_known_but_viewless_records_zero_row_event` + probe L1).
6. **Duplicate profile verbatim — ACCEPTED**; the missing in-JSON legend remains the pre-existing DUP-CHECK-1 nit.
7. Nit: `tests/test_defer_source.py` module docstring line 6 says "`--defer-note R --retired-by I`" — should be `--deferred-by`. Test-docstring typo only; fix opportunistically with FAIL-1.
8. The dispatch's "28 DUP tests" does not match the tree (25 in `test_duplicate_report.py`; 41 combined with retire). Recorded for bookkeeping; the DUP surface is fully green either way.

=== HANDOFF RETURN ===
ROLE: QAQC
TASK: DEFER-UNVERIFIED-1 (iteration 1)
VERDICT: FAIL
BASE: fede8b9 (HEAD 7576f9b = dispatch base + docs-only QAQC-handoff commit)
PROVIDER: opencode/glm-5.3-flash (substituted for mistral/zai-glm-5-3-flash — `Invalid API Key`; same GLM-5.3-Flash family; coder independence intact)
BATTERY (observed): pytest tests/ -q -> 825 passed, 1 skipped; -m "not parallel_speed" -> 824 passed, 1 skipped, 1 deselected (release-gate split); r14 parallel_speed isolated -> 3/3 samples PASS (30.6s/29.6s/29.5s) + full-run pass; tests/test_defer_source.py -v -> 29 passed; pyflakes gemma_dataset_harvester.py -> exit 0 silent; --help -> exit 0, all four flags; qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py -> FIRSTHAND: ALL PASS; qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py (QAQC's own 47-check probe) -> 47/47 ALL PASS
FAILURES:
1. FAIL-1 — coder report crash-window claim inverted: DEVIATIONS item 4 / RISKS_FOR_AUDITOR say "archive + sidecar are written BEFORE the view rewrite … crash … orphan archive (no data loss; a re-defer completes the event)"; probe K1 proves views are rewritten BEFORE the archive write, and K2 proves a crash in that window leaves rows stripped from the views with NO archive and NO ledger row, after which a re-defer of a state-row-less dataset silently no-ops ("nothing to defer", ledger row None) — the event is lost unless the operator re-materializes from staging. REQUIRED CHANGE: correct the coder report (DEVIATIONS 4 + RISKS_FOR_AUDITOR) and add a CRASH WINDOW paragraph to the module's DEFER-UNVERIFIED-1 block comment stating the true order and recovery path; acceptance = corrected text present, no "archive … BEFORE the view rewrite" claim remains, probe K1/K2 passes, battery green. (Recommended, optional: reorder archive-before-strip for the benign orphan window; re-run battery + falsification if done.)
ACCEPTANCE: criteria 1–9 all MET firsthand (archive byte-exactness incl. unterminated-train-tail boundary + line-map reconstruction; ledger/provenance fields; duplicate-report ingestion incl. 6 loud-failure variants; flag shapes incl. subprocess bare audit; gate exit 3→0 + section + retire independence; idempotency + 3-event history chain; v9→v10 fresh/existing migration with exact table-set parity; preservation byte-diff; lock RUN_EXIT_LOCKED(2); 6 adversarial-id slugs inert under deferred/; 7 literal-only pin diffs; falsification 28/29 at 941b520 reproduced for the right reason with the single non-vacuous bare-audit guard identified; CR=0 on all 11 touched files + probe; scope clean, fences untouched)
JUDGMENT: flag-shape RATIFIED; raw-concatenation archive ACCEPTED (criterion-mandated byte replay; provenance line map is the boundary authority; boundary demonstrably not line-parseable — documented caveat); crash-window shape ACCEPTABLE for an operator lever, its DESCRIPTION is the FAIL-1 defect; compaction re-defer ACCEPTED; absolute paths ACCEPTED (portability note); 0/0 empty archive ACCEPTED; duplicate profile verbatim ACCEPTED
R14: isolated 3/3 PASS — flake not triggered this session; release-gate split green
TREE: dirty, uncommitted; QAQC wrote only qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py and this report
