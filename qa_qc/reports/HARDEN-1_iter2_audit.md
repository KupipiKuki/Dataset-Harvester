# HARDEN-1 iteration 2 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | `HARDEN-1` iteration 2 — re-audit of the doc/comment reconciliation of the false re-materialization sentences (iter1 REJECT F1/F2/F3) |
| Role | AUDITOR (final judgment gate; no write access to source/tests/probes/config or the candidate/release package) |
| Execution mode | A (repo access) |
| Binding handoff | `handoffs/HARDEN-1_auditor_iter2_handoff.md` |
| Base commit (dispatch) | `310788b`; HEAD at audit `014a521` (auditor iter2 handoff commit — handoff files only on top of `310788b`) |
| Iteration-1 base (falsification) | `6e038eb` |
| Coder work | UNCOMMITTED (iter1 code + iter2 doc/comment reconciliation), tree dirty per fence |
| Date | 2026-12-05 |
| Python / pytest | 3.14.6 (win32) / pytest 9.2.0 |
| **Provider substitution** | **The configured `mistral` integration rejects its key (`Invalid API Key`); this audit ran `opencode/mistral-large-4` — the same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence from the coder (Qwen) and QAQC (GLM) is intact.** |

## 2. Commands run + trimmed output

```
python -m pytest tests/test_exclusion_durability.py -q
  -> 9 passed in 1.14s

python -m pytest tests -q -m "not parallel_speed"
  -> 834 passed, 1 skipped, 1 deselected in 80.23s   (release-gate split GREEN; identical 834/1/1 shape to iter1)

python -m pytest tests -q
  -> 835 passed, 1 skipped in 143.78s   (full battery; r14 parallel_speed leg PASSED in-suite this run)

python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
  -> 1 passed in 25.80s   (1/1 green this sample; known machine-load flake, judged per sample)

python -m pyflakes gemma_dataset_harvester.py
  -> no output, exit 0

--help byte-identity (own probe, raw subprocess bytes, base copy under the IDENTICAL
filename in its own temp dir; base pinned by git hash-object):
  base copy git-hash-object: 304b8eeec1a81b34ce0f40caec89b9ba124b7708
                             == git rev-parse 6e038eb:gemma_dataset_harvester.py  -> True
  current rc 0 stdout 12330 B stderr 0 B
  base    rc 0 stdout 12330 B stderr 0 B
  -> HELP BYTE-IDENTICAL: True   (current module is live13, base blob is live12)
  (first attempt with a differently-named temp copy showed 12387 B — argparse prog
   name from sys.argv[0]; like-for-like filename is required, as coder §4.4 stated)

git status --porcelain / git diff HEAD --stat
  -> 6 modified tracked files (module + 5 test files), untracked tests/test_exclusion_durability.py
     + other roles' untracked qa_qc artifacts; 88 insertions / 42 deletions vs HEAD (cumulative
     iter1 + iter2); nothing committed (HEAD 014a521)

CR/UTF-8 byte audit (own): all 7 touched files CR=0, UTF-8 decodable
  (module 504,779 B / 10,295 lines — matches coder's +2 drift claim)

module ':\d{4}' citation grep (own): exactly 4 hits, all ':4042' (the four corrected
  blocks' ':4042-4043' citations); no other internal line citation exists

grep 're-materiali[sz]e|rows come back|future compaction|later harvest|later compaction|would re-materialize'
  module -> 6 hits (:244, :853, :8340-8341, :8598, :9924 + docstring) — each read in context, all true/excepted
  tests  -> 9 hits — each read in context, all true/pre-fix-description/corrected
EOF-falsification (own, git-archive 6e038eb temp tree + ONLY current tests/test_exclusion_durability.py):
  -> 8 failed, 1 passed in 2.74s — identical failing set to iter1/coder/QAQC;
     pass = test_empty_ledgers_keep_existing_semantics (the legitimate no-weakening pin); temp tree deleted
```

## 3. Per-criterion table (handoff §4 review dimensions)

| # | Dimension | Verdict | Evidence (firsthand) |
|---|---|---|---|
| 1 | Truthfulness — four module blocks + three test comments state the live13 filter at `:4042-4043`, the true re-appearance paths, no present-tense compaction-re-materializes-ledgered-row claim | MET | Read directly: retirement block `:8338-8345` ("compaction is now LEDGER-AWARE — it filters ledgered (dataset, category) rows out of staging at :4042-4043, so a later harvest/revise compaction can no longer re-materialize a retired dataset's rows; … The only re-appearance paths are a crash-window/manual restore, or removing the ledger row"); deferral LEDGER block `:8583-8587` ("Only a crash-window/manual restore brings ledgered rows back again (since HARDEN-1 compaction filters them at :4042-4043)"); `set_retired_source` docstring `:1770-1775`; `set_deferred_source` docstring `:1900-1908`; `tests/test_defer_source.py:722-727` docstring + `:744-745` comment; `tests/test_retire_source.py:313-317` docstring; `tests/test_exclusion_durability.py:512-514` ("a future compaction rebuilds the views but now filters ledgered (dataset, category) rows at …:4042-4043: the retired row never comes back (pre-fix it did — the defect)" — accurate, says compaction now FILTERS). Filter physically re-read at `:4042-4043` after the edits. Changelog `:848-855` (excepted) itself states "can no longer re-materialize" |
| 2 | Doc-only — no executable/CLI/schema/version change; iter2 hunks prose-only; only iter1's version constant + filter are executable; no assertions weakened | MET | Diff line-classification (own): module diff's only non-comment/non-docstring changed lines are `HARVESTER_VERSION = "0.9.0-live13"` (vs live12), the `excluded_sources = {...}` build and the 2-line filter `if str(rec.get("source_dataset") or "unknown") in excluded_sources: continue` — all iter1. Test diff: exactly 4 removed + 4 added `assert` lines, each the literal `live12`→`live13` pin move inside an unchanged chain (test_defer_source:315, test_duplicate_report:185, test_remediation_r16:1083, test_remediation_r6:434); zero skip/xfail/mark/import lines. `:859` live13 / `:779` SCHEMA_VERSION = 10 unchanged. `--help` byte-identical firsthand (12,330 == 12,330 B, base pinned to the `6e038eb` blob by hash-object) |
| 3 | Completeness — any other same-class false sentence in module or tests | MET | Full grep of module (6 re-materialize-family hits) and tests (9 hits), each read in context: `:244` conditional module docstring, mechanism-free (iter1 finding 10: no change required); `:853` changelog (excepted, true); `:8340-8341` corrected F1 text; `:8598` crash-window operator manual restore from PRESERVED STAGING FILES (true — lever never touches staging, `:8589-8604`); `:9924` argparse help "re-materialized rows yield a NEW archive" (conditional, no mechanism; help byte-identical proves untouched); `:1251` and `:8577` mechanism-free "a re-materialization … UPSERTS/forced a re-deferral" (conditional, true for any path); `:6295` unrelated "results come back". Tests: `test_exclusion_durability.py:39/:277-278` pre-fix failure descriptions, `:493` post-fix "must NOT re-materialize" expectation, `:512-514` corrected (accurate "now filters"); `test_defer_source.py:722/:744-745/:1072/:1165` corrected or manual-recovery (true); `test_remediation_r6.py:723` split-stability invariant (unrelated, true). Zero false same-class sentences remain |
| 4 | Evidence integrity — iter1 reports untouched; candidate/release package untouched; battery/falsification unchanged | MET | `HARDEN-1_iter1_{coder,qa,audit,orchestrator_verify}.md` + `harden1_iter1_qa_probe.py` + 2 help logs: mtimes 7:46–8:12 AM, strictly before all iter2 artifacts (8:33–8:48 AM), untracked, unmodified. `git status --porcelain` shows only the expected 6 modified + untracked task/qa files; `--ignored` scan finds no release/zip/candidate/package artifact touched; nothing committed (HEAD `014a521` = handoff commits over dispatch `310788b`). Own falsification at `6e038eb` + only the current new test file: 8 failed / 1 passed, identical set — unchanged by the doc-only delta |
| 5 | Residual nits — coder §4.1 "zero `:NNNN` hits" wording; iter1 report line refs +2 below the deferral block | NON-MATERIAL | Own grep: module has exactly 4 `:\d{4}` citations (all the new `:4042-4043`) — coder §4.1's "zero hits" is stale wording, but its substance (no OTHER citation exists; all citations point at the re-read, verified-true filter location) holds; report nit only, no code impact (QAQC flagged the same). Module grew +2 lines (deferral block 3→5), so iter1 audit's `:8587-8602`/`:9922` refs now read `:8589-8604`/`:9924` — documented by coder §8/RISKS and QAQC flag 3; immaterial per handoff §6 |

## 4. Firsthand checks (review dimensions)

1. **Truthfulness of the corrected set — PASS.** All four module blocks and all three test locations read directly (not trusted from QAQC): each cites `:4042-4043`, each attributes re-appearance of ledgered rows to crash-window/manual restore (F1 block additionally names ledger-row removal — accurate, since removing the row removes the filter). The F2 block's "Only a crash-window/manual restore brings ledgered rows back" is accurate under its "ledgered" qualifier. No present-tense claim that a compaction re-materializes a ledgered row remains anywhere (changelog excepted, and the changelog states the opposite).
2. **Doc-only / no weakening — PASS.** Line-classified full cumulative diff: only iter1 executable lines (version constant, hoisted set build, 2-line filter); iter2 hunks are docstring/comment prose (retirement 8-for-8, deferral 3→5, module docstrings line-count neutral so the cited `:4042-4043` stayed exact — re-verified by direct read). Test asserts: only the 4 iter1 literal pin moves; no skip/xfail/mark; `test_exclusion_durability.py` comment-only delta at `:512-514` (file still 9/9 green and still falsifies 8F/1P — proof no assertion moved).
3. **Completeness sweep — PASS.** Grepped module + all of tests/ for the re-materialization phrase family and read every hit in context (table row 3). Accurate "filters" phrasing (`:512-514`, `:8340-8341`, `:853`) is not a violation. No uncorrected instance of the F1/F2/F3 class exists.
4. **Battery — PASS.** Durability 9/9; release split 834/1/1 (80.23s); full battery 835/1 (143.78s, r14 leg green in-suite); r14 isolated 1/1 (25.80s) — known load flake judged per sample, release split authoritative and green. pyflakes exit 0. `--help` byte-identical firsthand against the hash-pinned `6e038eb` blob.
5. **Evidence integrity — PASS.** Iter1 artifacts untouched (mtimes + untracked status); nothing committed; no candidate/release package touched (`--ignored` scan clean); own 8F/1P falsification reproduction matches all three prior roles exactly.
6. **Invariants — unchanged.** The iter1-approved invariants (single choke-point filter before dedup/claims/presence/writes, `(dataset, category)` scope, read-once read-only ledgers, idempotent recompaction, quarantine-scope decision, never-purged claim residuals) are all in code this iteration did not touch; the doc reconciliation now makes the written contract match that code.

## 5. Scope / byte-identity / EOL / coverage

- `git status --porcelain`: exactly 6 modified tracked files (`gemma_dataset_harvester.py`, `tests/test_defer_source.py`, `tests/test_duplicate_report.py`, `tests/test_remediation_r16.py`, `tests/test_remediation_r6.py`, `tests/test_retire_source.py`) + untracked `tests/test_exclusion_durability.py` + other roles' untracked `qa_qc/reports/**` artifacts (including this report). No probe/config/policy/workflow/candidate/release change. Nothing committed (HEAD `014a521`).
- `git diff HEAD --stat`: 6 files, 88 insertions / 42 deletions (cumulative iter1 + iter2 vs the handoff-only HEAD).
- EOL/encoding (own byte audit): CR=0 and UTF-8 decodable on all 7 touched files; module 504,779 B / 10,295 lines.
- No new dependencies; no test deleted, skipped, marked, or weakened.

## 6. Falsification results (auditor's own reproduction)

`git archive 6e038eb` extracted to a fresh temp tree, copied ONLY the current `tests/test_exclusion_durability.py` in, ran pytest, deleted the temp tree:

```
exit 1 — 8 failed, 1 passed in 2.74s
FAILED test_compaction_excludes_retired_and_deferred_sources
FAILED test_excluded_duplicate_does_not_consume_dedup_slot
FAILED test_exclusion_scoped_to_dataset_category
FAILED test_exclusion_sets_read_once_and_ledgers_not_mutated
FAILED test_second_compaction_byte_stable_with_exclusions
FAILED test_revise_reintegration_of_excluded_source_is_not_materialized
FAILED test_valid_gate_stays_clean_after_retirement_recompaction
FAILED test_hardening_version_and_schema_pins        (0.9.0-live12 vs live13)
passed: test_empty_ledgers_keep_existing_semantics   (the deliberate no-weakening pin)
```

Identical set and reasons to iter1's auditor reproduction and to the coder's/QAQC's iter2 runs — the doc-only change did not alter the falsification. Temp tree removed afterwards.

## 7. Findings

FINDINGS:
1. [observation] `qa_qc/reports/HARDEN-1_iter2_coder.md` §4.1 — the sentence "the module contains no internal `:NNNN` line citations (grep `:\d{4}` -> zero hits)" is stale as literally worded: the iter2 text itself adds exactly 4 citations (own grep: all `:4042`, the `:4042-4043` pairs). Substance holds (no other citation exists; every citation points at the re-read, verified-true filter location; the +2 drift below the deferral block invalidates nothing). Report wording nit, no code impact — same flag QAQC raised (§8 flag 2). Not material.
2. [observation] `qa_qc/reports/HARDEN-1_iter1_audit.md` line references at/below `:8587` (CRASH WINDOW `:8587-8602`, argparse help `:9922`) now read +2 (`:8589-8604`, `:9924`) because the deferral block grew 3→5 lines; module is now 10,295 lines. Historical report intentionally left unedited (README §8.4: never rewrite historical evidence); documented by coder §8 and QAQC flag 3. Not material.
3. [observation] r14 `parallel_speed`: this session 1/1 isolated passed (25.80s) + green in-suite within the 835/1 full battery. Known machine-load flake (wall-clock 3x bound only; functional legs always green across all roles' samples); the release split (834/1/1, re-run green by me) is the authoritative gate. Not material.
4. [observation] `gemma_dataset_harvester.py:1251` and `:8577` — mechanism-free "a re-materialization … UPSERTS / forced a re-deferral" phrasings are conditional and true for any re-appearance path (crash-window/manual restore); no false mechanism attribution. No change required.

REQUIRED-CHANGES: NONE

SUGGESTIONS:
- None blocking. (Historical note only: the two nits in findings 1-2 live in other roles' reports, which are deliberately immutable; no action owed.)

## 8. Open flags for the next role

- HARDEN-1 iter2 is APPROVE-grade: F1/F2/F3 CLOSED with firsthand-verified truthful text, doc-only delta, intact evidence. The cycle may mark the task DONE and proceed to bookkeeping (commit of the uncommitted iter1+iter2 set per the orchestrator's normal flow).
- Standing: r14 `parallel_speed` stays per-sample; release split is the gate. Pre-existing permission-locked `.git/worktrees` admin residue remains outside the task file set.

## 9. Return block

=== HANDOFF RETURN ===
ROLE: AUDITOR
TASK: HARDEN-1
ITERATION: 2
VERDICT: APPROVE
PROVIDER_SUBSTITUTION: configured `mistral` integration rejects its key (Invalid API Key) -> this audit ran `opencode/mistral-large-4` (same Mistral Large 4 family as intended `mistral/mistral-large-latest`); independence from coder (Qwen) and QAQC (GLM) intact
PRIOR_ITEMS:
  - F1 CLOSED — gemma_dataset_harvester.py:8338-8345 read firsthand: states the live13 ledger-aware compaction filter at :4042-4043, "a later harvest/revise compaction can no longer re-materialize a retired dataset's rows", retire->check->promote no longer required for durability, re-appearance paths = crash-window/manual restore or ledger-row removal; PRESERVES/EXECUTION paragraphs intact; filter re-read at :4042-4043 after edits (exact)
  - F2 CLOSED — gemma_dataset_harvester.py:8583-8587 read firsthand: "Only a crash-window/manual restore brings ledgered rows back again (since HARDEN-1 compaction filters them at :4042-4043)"; "(a future compaction)" attribution gone; crash-window paragraph :8589-8604 (manual restore from PRESERVED STAGING FILES) true and intact
  - F3 CLOSED — set_retired_source docstring :1770-1775 and set_deferred_source docstring :1900-1908 read firsthand: both cite :4042-4043 and attribute re-appearance to crash-window/manual restore only; both "e.g. after a later harvest/compaction re-materialized them" examples gone; tests/test_defer_source.py:722-727 + :744-745, tests/test_retire_source.py:313-317, tests/test_exclusion_durability.py:512-514 all reconciled (the :512 "future compaction … now filters" sentence is accurate, verified)
FINDINGS:
  1. [observation] qa_qc/reports/HARDEN-1_iter2_coder.md §4.1 — "zero `:NNNN` hits" stale wording (own grep: exactly 4 citations, all :4042); substance holds; report nit, no code impact — not material
  2. [observation] qa_qc/reports/HARDEN-1_iter1_audit.md refs at/below :8587 now read +2 (:8589-8604, :9924; module 10,295 lines) — documented drift, historical report intentionally unedited — not material
  3. [observation] r14 parallel_speed flake — this session isolated 1/1 passed (25.80s) + green in-suite (835/1); release split 834/1/1 re-run green is the gate — not material
  4. [observation] gemma_dataset_harvester.py:1251, :8577 — mechanism-free conditional re-materialization phrasings, true for any path — no change required
REQUIRED-CHANGES: NONE
BATTERY:
  - pytest tests/test_exclusion_durability.py -q: 9 passed (1.14s)
  - pytest tests -q -m "not parallel_speed": 834 passed, 1 skipped, 1 deselected (80.23s) — release split GREEN
  - pytest tests -q: 835 passed, 1 skipped (143.78s) — r14 leg green in-suite
  - r14 isolated: 1 passed (25.80s)
  - pyflakes gemma_dataset_harvester.py: exit 0, silent
  - --help: byte-identical firsthand vs hash-pinned 6e038eb blob (hash-object 304b8eee == rev-parse; 12330 B == 12330 B, rc 0 both; current live13 / base live12)
  - falsification at 6e038eb + only current test file (own git-archive repro): 8 failed / 1 passed, identical set, pass = empty-ledger no-weakening pin
  - scope: git status = 6 modified tracked + untracked new test + qa_qc artifacts only; nothing committed (HEAD 014a521); CR=0/UTF-8 on all 7 touched files; no candidate/release artifact touched
FIRSTHAND: four module blocks + three test locations read directly — all cite :4042-4043, no present-tense compaction-re-materializes-ledgered-row claim remains in module or tests (changelog excepted; grep module 6 hits / tests 9 hits, all read, all true); module diff line-classified — only executable lines are iter1's version constant + excluded_sources build + 2-line filter; iter2 hunks prose-only; test asserts changed only in the 4 iter1 literal live12->live13 pin moves; zero skip/xfail/mark; :859 live13 / :779 SCHEMA_VERSION 10 unchanged; iter1 reports untracked + mtimes 7:46-8:12 AM predate all iter2 artifacts — evidence intact
=== HANDOFF RETURN ===
