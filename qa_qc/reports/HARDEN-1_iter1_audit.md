# HARDEN-1 iteration 1 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | `HARDEN-1` — exclusion-ledger durability at the view-materialization boundary |
| Role | AUDITOR (final judgment gate; no write access to source/tests/probes/config or the candidate/release package) |
| Execution mode | A (repo access) |
| Binding handoff | `handoffs/HARDEN-1_auditor_handoff.md` |
| Base commit (dispatch) | `d796f58`; recorded handoff base `6e038eb`; HEAD at audit `fa9985f` (auditor handoff commit) |
| Coder work | UNCOMMITTED (module + 4 literal pins + new test + reports), per fence |
| Date | 2026-12-05 |
| Python / pytest | 3.14.6 (win32) / pytest 9.2.0 |
| Tree at audit | dirty — exactly the handoff §4 file set (5 modified + untracked new test + other roles' reports); nothing else |
| **Provider substitution** | **The configured `mistral` integration rejects its key (`Invalid API Key`); this audit ran `opencode/mistral-large-4` — the same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence from the coder (Qwen) and QAQC (GLM) is intact.** |

## 2. Commands run + trimmed output

```
python -m pytest tests/test_exclusion_durability.py -q
  -> 9 passed in 1.35s

python -m pytest tests -q -m "not parallel_speed"
  -> 834 passed, 1 skipped, 1 deselected in 115.33s   (release-gate split GREEN; matches coder/QAQC/architect)

python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
  -> 1 passed in 26.63s   (1/1 green this session; known machine-load flake across sessions: coder 1/3, architect 2/3 fail at the 3x wall-clock bound only; functional legs always green)

python -m pyflakes gemma_dataset_harvester.py tests/test_exclusion_durability.py
  -> no output, exit 0

python gemma_dataset_harvester.py --help
  -> exit 0; usage/flag surface unchanged (coder + QAQC byte-compared HELP IDENTICAL vs the 6e038eb base module)

git status --porcelain / git diff HEAD --stat
  -> M gemma_dataset_harvester.py (+39), M tests/test_defer_source.py, tests/test_duplicate_report.py,
     tests/test_remediation_r16.py, tests/test_remediation_r6.py; ?? tests/test_exclusion_durability.py
     (+ other roles' qa_qc artifacts). Exactly handoff §4; module diff = 2 hunks (version block :845-859,
     _compact_category :3984-4099).

grep live12 tests/  -> single hit tests/test_remediation_r16.py:1077 — changelog prose ("live12 = DEFER-UNVERIFIED-1 ..."), not a pin
grep live12 gemma_dataset_harvester.py -> single hit :842, changelog comment — not a pin
All literal pins are live13: tests/test_remediation_r6.py:434, tests/test_duplicate_report.py:185,
  tests/test_defer_source.py:315, tests/test_remediation_r16.py:1083, tests/test_exclusion_durability.py:564;
  module HARVESTER_VERSION = "0.9.0-live13" :859, SCHEMA_VERSION = 10 :779 (untouched)

EOL gate (standing): CR byte count = 0 in all six touched files (module + 5 test files)
```

## 3. Per-criterion table (handoff §2, verbatim criteria)

| # | Criterion | Verdict | Evidence (firsthand) |
|---|---|---|---|
| 1 | Exclusion sets loaded for the category, filtered BEFORE dedup / canonical split / presence / view writes; excluded absent from train/eval/revised; non-excluded identical | MET | Filter is the first statement of the staging-record loop, `gemma_dataset_harvester.py:4042-4043`, before `_record_content_sha` (:4044) and the dedup-slot guard (:4045); canonical/split claims (:4064-4074), presence rows (:4076-4078), `revised_records` (:4093) and the four atomic writes (:4095-4098) are reachable only via the filtered `corpus`. Grep: train/eval/revised are written ONLY at :4095-4098 — single choke point confirmed |
| 2 | `--revise` reintegration of an excluded source not materialized; staging/sidecars kept | MET | Revise ends in the same `_compact_category` (:4960); CLI-boundary test 6 passes; revised records survive in corpus staging (asserted in test) but never reach views/presence |
| 3 | Scope exactly `(dataset, category)` | MET | `list_retired_sources([category])` / `list_deferred_sources([category])` filter `WHERE category IN (?)` in SQL (:1853, :2009); dataset set built in Python (:4033-4037); test 3 (retire + defer variants across physics/chemistry) passes |
| 4 | Sets read once per compaction; ledgers never mutated; presence rebuilt without excluded rows | MET | Two list calls hoisted above the loop (:4033-4037); test 4 spies assert exactly `[("retired", ["python"]), ("deferred", ["python"])]` and byte-identical ledger dumps; `rebuild_category_presence` (:2125-2132) deletes+reinserts per category from the filtered `presence_rows` only |
| 5 | Idempotent second compaction; gate clean for valid fixture; staging/sidecars/quarantine/revised/state untouched | MET | Test 5 (four views byte-stable; presence/ledgers/canonical_owner/content_index/staging identical) and test 7 (`--export-check` exit 0, contributors == {org/clean}, `view_failures_total` 0, retirement surfaced) pass; quarantine view behavior unchanged by design (see finding 4) |
| 6 | Non-excluded behavior unchanged; no gate weakening | MET | Empty `excluded_sources` ⇒ the loop is byte-for-byte the previous one; test 8 (NEAR-2 pairing, exact dedup collapse, byte-stable second pass) passes on BOTH modules — it is the falsification pass; gate region untouched by the diff; release split 834/1/1 green |
| 7 | live12 → live13; SCHEMA_VERSION stays 10; all literal pins updated; no assertion weakened | MET | :859 / :779; four test pins moved literal-only inside unchanged assertion chains (diff reviewed hunk-by-hunk: `x == gh.HARVESTER_VERSION == "0.9.0-live13"`); `test_retire_source.py` holds no literal pin (grep-verified — coder deviation accurate); no skip/xfail/mark added anywhere in the diff |
| 8 | `--help`/CLI surface unchanged | MET | exit 0; coder + QAQC both byte-compared HELP IDENTICAL vs base; no argparse-region hunk in the diff |

## 4. Firsthand checks (review dimensions)

1. **Durability boundary — PASS.** Filter at :4042-4043 precedes the dedup slot, all claim paths, presence, `revised_records` and the atomic writes. Every materialization path routes through `_compact_category`: the only view writers in the module are :4095-4098; callers are exactly :4960 (revise end-of-pass), :6191 (harvest start-of-category heal), :7019 (harvest end-of-category). `--recover` deletes state rows only (:10035-10045) and never writes views; `--retire-source`/`--defer-source` only STRIP view rows (:8480-8481, :8755/:8758). No bypass path exists: an excluded row cannot materialize through harvest, revise, compaction, or category start/end.
2. **Scope/identity — PASS.** Category scoping happens in the SQL (`WHERE category IN (?)`), the dataset set in Python; the comparison key `str(rec.get("source_dataset") or "unknown")` is exactly the presence-row projection (:4076). A retirement recorded for the literal id `"unknown"` would additionally filter sha-less rows — conservative direction only.
3. **Data integrity — PASS.** Presence rebuilt solely from filtered rows; the two ledger reads are SELECTs (test 4 proves read-only with byte-identical dumps); staging/sidecar bytes survive byte-for-byte (tests 1/5/6 assert). **Quarantine-scope decision: ACCEPT** — `quarantine.jsonl` still materializes excluded datasets' queue records, but criterion 5 and both levers' PRESERVES discipline explicitly keep the quarantine work queue untouched, and the export gate reads ONLY `train.jsonl`/`eval.jsonl` (:8037), so no excluded byte can reach the release package through it (QAQC probe P5 confirms pre/post identical).
4. **Non-excluded behavior — PASS.** Empty-ledger path identical (test 8 green on both modules); NEAR-2 canonical ownership, exact dedup, split assignment and the revised view unchanged; gate code untouched.
5. **Residuals — PASS, all documented.** (a) `content_index`/`canonical_owner` claims made by an excluded dataset BEFORE its ruling survive (never-purged invariant, :2121-2123) — but the filter sits before every claim path, so no NEW claim arises from excluded content (tests 1-2 assert `lookup_content`/`lookup_canonical_owner` is None for excluded content); a surviving formatting variant may follow a pre-ruling owner's split claim, yet only non-excluded rows materialize, so no excluded bytes ship. (b) `--revise`'s `harvested_datasets` re-record counts excluded staging bytes in `records_saved` — a reporting counter outside the materialization boundary; the gate derives contributors exclusively from the views (test 7 proves `contributors == {"org/clean"}`).
6. **Tests / falsification — PASS.** The 9 tests pin the invariant (filter position vs dedup slot, `(dataset,category)` scoping, once-per-compaction read shape + read-only ledgers, byte-stable idempotency, revise CLI boundary, valid-gate fixture, empty-ledger no-weakening pin, version/schema pins), not just the fixture. My OWN falsification reproduction (§6) confirms 8 failed / 1 passed at `6e038eb`; the single pass is `test_empty_ledgers_keep_existing_semantics`, which by design must hold on both modules — a legitimate no-weakening pin, not a vacuous pass. Version pins are honest (literal-only moves; the remaining `live12` hits are changelog prose, not pins).
7. **Craft / truthfulness — FAIL (one defect class).** The coder's NEW text (changelog :848-856, `_compact_category` docstring :4009-4024) is truthful and matches the shipped filter. However, the behavior change orphaned now-FALSE sentences in pre-existing canonical doc blocks — see findings 1-3. Under this repo's standard (R-5 iter-1 REJECT for false doc-block claims; R-10: a stale comment flatly contradicting shipped code "would have been an RC"), this is material.

## 5. Scope / byte-identity / EOL / coverage

- `git status --porcelain` matches handoff §4 exactly: 5 modified tracked files + the new test file (+ other roles' untracked `qa_qc/reports/**` artifacts). No probe/config/policy/workflow/candidate/release-package/`harvested_datasets/`/`harvester_state.db` change. Nothing committed (HEAD `fa9985f`).
- Module diff: exactly two hunks — version constant + changelog comment (:845-859) and the `_compact_category` docstring + hoisted set build + 2-line loop guard (:4009-4043). No argparse, gate, ledger-writer, quarantine-loop or recovery-path change.
- Test diffs: four literal `live12`→`live13` moves inside unchanged assertion chains, one header-note comment (`test_defer_source.py:30`), one docstring extension (`test_remediation_r16.py:1076-1083`). No test deleted, skipped, marked or relaxed.
- EOL/encoding: CR=0, UTF-8 on all six touched files (my own byte check). No new dependencies.

## 6. Falsification results (auditor's own reproduction)

Reproduced firsthand without a git worktree (avoids the known permission-locked admin-dir residue): `git archive --format=tar 6e038eb --output=<temp>.tar`, extracted to `%TEMP%\opencode\harden1_audit_falsify`, copied ONLY `tests/test_exclusion_durability.py` in, ran pytest, then deleted the temp tree:

```
8 failed, 1 passed in 4.09s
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

Consistent with the coder's, QAQC's and the architect's independent worktree runs (all 8F/1P). All eight failures are for the right reason: pre-fix compaction re-materializes the excluded row, the excluded duplicate steals the dedup slot, zero ledger reads, and the live12 pin.

## 7. Findings

FINDINGS:
1. [material] `gemma_dataset_harvester.py:8338-8345` — the SRC-RETIRE-1 lever block still states, in present tense, "a LATER harvest's compaction rebuilds the views from staging and **would re-materialize the retired dataset's rows**; the lever is therefore executed AFTER the final harvest of the release line …". Since live13 the compaction filters retired `(dataset, category)` rows at :4042-4043, so this canonical sentence is now false and directly contradicts the new `_compact_category` docstring (:4009-4024) and changelog (:848-856) in the same module. It also drives operator guidance (the retire→check→promote ordering) derived from the false premise.
2. [material] `gemma_dataset_harvester.py:8583-8585` — the DEFER-UNVERIFIED-1 LEDGER paragraph says "When rows come back **(a future compaction)** the re-deferral writes a NEW archive and UPSERTS the row". For a dataset with a live `deferred_sources` row, a future compaction no longer brings its rows back (filtered at :4042-4043); the parenthetical mechanism is false. (The re-defer/new-archive semantics themselves remain true for rows that reappear by non-compaction paths, e.g. the crash-window recovery at :8587-8602 where the ledger row was never written, or manual view re-materialization — that recovery stays valid precisely because the crash leaves NO ledger row.)
3. [material] `gemma_dataset_harvester.py:1771` ("e.g. after a later harvest re-materialized them") and `:1902` ("e.g. after a later compaction re-materialized them") — examples that can no longer occur via those paths for ledgered rows; same false-attribution class as findings 1-2.
4. [observation] `gemma_dataset_harvester.py:4080-4088` — the quarantine view is deliberately NOT filtered (excluded datasets' queue records still materialize there). ACCEPTED as in-scope-correct: criterion 5 and both levers' PRESERVES keep the quarantine work queue untouched, and the export gate reads only train/eval (:8037), so no excluded byte can reach the release package. QAQC probe P5 confirms pre/post identical.
5. [observation] `gemma_dataset_harvester.py:2121-2123` — `content_index`/`canonical_owner` are never purged, so claims made by an excluded dataset before its ruling survive; HARDEN-1 prevents only NEW claims (filter precedes :4064-4074; tests assert None). A surviving formatting variant may follow a pre-ruling owner's split claim, but only non-excluded rows materialize. No leak vector.
6. [observation] `--revise`'s `harvested_datasets` re-record counts excluded staging bytes in `records_saved`/`present` counts — reporting counter outside the materialization boundary; gate unaffected (test 7: contributors == {org/clean} after retirement + recompaction).
7. [observation] Exclusion key uses the presence projection `source_dataset or "unknown"` (:4042, :4076) — identical to the presence-row form; a retirement recorded literally for id `"unknown"` gains extra filtering (conservative direction only).
8. [observation] r14 `parallel_speed`: 1/1 green this sample (session totals across roles: coder 1/3, architect 2/3 fail, QAQC 4/4, auditor 1/1 — always only the 3x wall-clock bound, functional legs green). Known machine-load flake; the release split (834 passed / 1 skipped / 1 deselected, re-run green by me) remains the authoritative gate.
9. [observation] `tests/test_defer_source.py:743` comment "a future compaction re-materializes rows" is stale post-HARDEN-1 — the test re-materializes by writing the view file directly (:745) and therefore stays green; prose-only, no assertion affected.
10. [observation] Module docstring :243-244 ("rows later re-materialized produce a NEW archive…") is conditional and names no mechanism — still true; no change required.

REQUIRED-CHANGES:
1. Reconcile the orphaned re-materialization sentences with the live13 behavior — **comment/docstring-only edit, no code, test, pin or argparse change**: (a) rewrite `gemma_dataset_harvester.py:8338-8345` so it no longer claims a later harvest's compaction would re-materialize a retired dataset's rows — state instead that as of HARDEN-1/live13 `_compact_category` reads both ledgers per category and filters those staging records before any view/presence write (:4033-4043), that a later harvest/revise compaction can no longer re-materialize them, and that the retire→check→promote ordering is therefore no longer required for durability (the gate report's `retired_sources` section remains the operator cross-check); keep the PRESERVES sentence; (b) fix `:8583-8585` to attribute re-appearance to non-compaction paths only (crash-window recovery before the ledger row exists, manual view re-materialization), not "(a future compaction)"; (c) reword the examples at `:1771` and `:1902` so they no longer cite a later harvest/compaction as the re-materialization path. Acceptance test: grep of the module finds no present-tense claim that a later harvest/compaction re-materializes a ledgered `(dataset, category)` row (changelog entries excepted); the corrected text cites the :4042-4043 filter; `python gemma_dataset_harvester.py --help` output byte-identical to the pre-RC tree (argparse help incl. :9922 untouched); `python -m pytest tests -q -m "not parallel_speed"` green; `python -m pytest tests/test_exclusion_durability.py -q` 9/9; falsification at `6e038eb` + only the new test file still 8 failed / 1 passed; `python -m pyflakes gemma_dataset_harvester.py` exit 0; CR=0 on the module.

SUGGESTIONS:
- Reword the stale comment at `tests/test_defer_source.py:743` at the next touch of that file — owner: future task (prose-only; the test itself is correct).
- Historical `qa_qc` probes/reports still carry older version literals — other roles' artifacts, deliberately untouched.
- Continue to treat the r14 `parallel_speed` wall-clock leg per-sample; the deselected release split is the authoritative gate.

## 8. Open flags for the next role

- RC1 is comment-only: behavior, tests, pins, CLI and the candidate/release package are untouched, so iteration 2 should be cheap — re-run the release split, the new file, pyflakes, `--help` byte-compare and the 6e038eb falsification after the edit.
- Everything behavioral audited here is APPROVE-grade: single choke-point filter at the right boundary, exact `(dataset, category)` scope, read-once read-only ledgers, idempotent, no non-excluded drift, honest pins, sound 8/9 falsification with the one pass being the legitimate no-weakening pin.

## 9. Return block

=== HANDOFF RETURN ===
ROLE: AUDITOR
TASK: HARDEN-1
ITERATION: 1
VERDICT: REJECT
PROVIDER_SUBSTITUTION: configured `mistral` integration rejects its key (Invalid API Key) -> this audit ran `opencode/mistral-large-4` (same Mistral Large 4 family as intended `mistral/mistral-large-latest`); independence from coder (Qwen) and QAQC (GLM) intact
FINDINGS:
  1. [material] gemma_dataset_harvester.py:8338-8345 — present-tense canonical sentence "a LATER harvest's compaction ... would re-materialize the retired dataset's rows; the lever is therefore executed AFTER the final harvest of the release line" is FALSE since live13 (compaction filters retired (dataset, category) rows at :4042-4043) and contradicts the new _compact_category docstring :4009-4024 / changelog :848-856 in the same module
  2. [material] gemma_dataset_harvester.py:8583-8585 — "When rows come back (a future compaction) ..." attributes re-materialization to a future compaction; for a ledgered row that path no longer exists (crash-window recovery where no ledger row was written remains valid)
  3. [material] gemma_dataset_harvester.py:1771, :1902 — "e.g. after a later harvest/compaction re-materialized them" examples can no longer occur for ledgered rows
  4. [observation] gemma_dataset_harvester.py:4080-4088 — quarantine view deliberately unfiltered; ACCEPTED (criterion 5 + levers' PRESERVES; gate reads only train/eval at :8037, so no excluded byte can ship)
  5. [observation] gemma_dataset_harvester.py:2121-2123 — never-purged content_index/canonical_owner claims survive a ruling; no NEW excluded claims arise (filter precedes :4064-4074); no leak
  6. [observation] --revise harvested_datasets counts excluded staging bytes in records_saved — reporting-only; gate contributors come from views only (test 7)
  7. [observation] exclusion key `source_dataset or "unknown"` (:4042) = presence projection (:4076); conservative direction only
  8. [observation] r14 parallel_speed flake — 1/1 green this sample; release split 834/1/1 (re-run by me) is the authoritative gate
  9. [observation] tests/test_defer_source.py:743 comment stale post-HARDEN-1 (test re-materializes via direct view write and stays green)
REQUIRED-CHANGES:
  1. Comment/docstring-only reconciliation of the orphaned re-materialization sentences at gemma_dataset_harvester.py:8338-8345, :8583-8585, :1771, :1902 with the live13 filter at :4042-4043 (state that a later harvest/revise compaction can no longer re-materialize ledgered rows; retire->check->promote ordering no longer required for durability; crash-window/manual re-materialization remain the only re-appearance paths). Acceptance: no present-tense compaction-re-materializes-ledgered-row claim remains (changelog excepted); corrected text cites :4042-4043; --help byte-identical (argparse untouched); pytest tests -q -m "not parallel_speed" green; tests/test_exclusion_durability.py 9/9; falsification at 6e038eb still 8 failed / 1 passed; pyflakes exit 0; CR=0
SUGGESTIONS:
  - reword tests/test_defer_source.py:743 comment at next touch — owner: future
  - historical qa_qc artifacts keep older version literals by design — owner: none
  - keep judging r14 parallel_speed per sample; release split is the gate — owner: QAQC
FIRSTHAND: filter position verified (:4042-4043 before dedup slot :4045, claims :4064-4074, presence :4076-4078, revised :4093, writes :4095-4098; train/eval/revised written ONLY there; callers :4960/:6191/:7019; --recover writes no views :10035-10045) — PASS; scope SQL `WHERE category IN (?)` :1853/:2009 + `source_dataset or "unknown"` key — PASS; ledgers read-only once per compaction (:4033-4037, test 4 spy shape) — PASS; presence rebuilt from filtered rows :2125-2132 — PASS; quarantine-scope ACCEPT; residuals (claim survival, revise counts) ACCEPT; 9/9 new tests; release split 834 passed/1 skipped/1 deselected re-run green; r14 sample 1/1 passed; pyflakes 0; --help exit 0; EOL CR=0 on all six touched files; porcelain == handoff §4; own falsification via git-archive temp tree at 6e038eb + only the new test file -> 8 failed / 1 passed (pass = test_empty_ledgers_keep_existing_semantics, the legitimate no-weakening pin); pins honest (live12 only in changelog prose r16:1077 / module :842)
=== HANDOFF RETURN ===
