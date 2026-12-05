# DEFER-UNVERIFIED-1 iteration 2 — AUDITOR report

## 1. Header

| Field | Value |
| --- | --- |
| Task | `DEFER-UNVERIFIED-1` — recoverable deferral lever (`--defer-source`); audit of iterations 1–2 |
| Role | AUDITOR (final judgment gate; read-only, no write access to source/tests/probes/config) |
| Execution mode | A (repo access) |
| Base commit (dispatch) | `0d62c46` (iter-1 + iter-2 work uncommitted in the dirty tree) |
| HEAD at return | `398dc8f` (= `0d62c46` + docs-only handoff commits `f03465b`, `398dc8f`; zero code motion since dispatch) |
| Tree state | DIRTY — 8 modified tracked + 10 untracked (11 after this report), exactly the handoff's expected set |
| Date | 2026-12-05 (UTC) |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`), so this audit ran **`opencode/mistral-large-4`** — the same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Independence from the coder (Qwen) and QAQC (GLM) is intact. |
| Binding handoff | `handoffs/DEFER-UNVERIFIED-1_auditor_iter2_handoff.md` |
| Inputs read | the issued auditor handoff; coder iter1/iter2 reports + correction artifact; QAQC iter1 FAIL / iter2 PASS; both orchestrator verifications; binding coder handoffs; `handoffs/README.md`; the changed code itself (`gemma_dataset_harvester.py` DEFER block :8500–8867, strip core :8319–8413, ledger :1230–1270/:1867–2026, gate section :7967–7993/:8133–8136, CLI :9745–9926/:10030–10052, slug/atomic helpers :8590–8673, version/schema constants :774–851); `tests/test_defer_source.py` (all 30 tests, incl. the new invariant test read line-by-line) |

## 2. Commands run + trimmed output (this session, read-only)

```
python -m pytest tests/test_defer_source.py -q
  -> 30 passed in 4.31s                                        PASS

python -m pytest tests -q -m "not parallel_speed"
  -> 825 passed, 1 skipped, 1 deselected in 106.67s           PASS (release-gate split, exit 0)

python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q   (3 isolated samples)
  -> sample 1: FAILED in 26.83s; sample 2: FAILED in 27.91s; sample 3: 1 passed in 27.07s
  -> every failure is the documented wall-clock `ratio >= 3.0` assertion at
     tests/test_remediation_r14.py:1189 on iteration-2-UNCHANGED code (module r14 path
     byte-unchanged; QAQC recorded observed ratios 2.94x-3.19x, 14/17 isolated passes).
     Judged per the handoff: known machine-load flake, not a behavior change.

python -m pyflakes gemma_dataset_harvester.py      -> (silent) exit 0   PASS
python -m pyflakes tests/test_defer_source.py      -> (silent) exit 0   PASS

python gemma_dataset_harvester.py --help           -> exit 0; usage shows
  [--duplicate-report [PATH]] [--defer-source DATASET_ID]
  [--defer-note RATIONALE] [--deferred-by IDENTITY]                PASS

python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py
  -> "QAQC PROBE: 47/47 checks passed / ALL PASS", exit 0
     (K1 order=['rewrite:train.jsonl', 'write:deferred/']; K2 crash + silent re-defer
      no-op — the shipped order is unchanged and now documented truthfully)  PASS

python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
  -> "FIRSTHAND: ALL PASS", exit 0 (re-materialization: 2nd archive, 1st preserved,
     ledger upserted, deferral_history ['2cd474efd68e'])                        PASS

git status --porcelain   -> 8 M (module + 7 pin files) + 10 ?? (expected set only)
git diff HEAD --stat     -> 8 files changed, 773 insertions(+), 36 deletions(-)
git diff HEAD -- configs/ qa_qc/probe_findings.py .github/ pyproject.toml -> 0 lines (empty)
CR byte-count (python): module 502,371 B CR=0; tests/test_defer_source.py 54,351 B CR=0;
  correction 3,954 B CR=0; iter1 coder report 17,077 B CR=0 (mtime 12/5/2026 12:27:40 AM,
  unchanged); iter2 coder/qa reports CR=0
false-claim grep (python re, case-insensitive) over module + test file + correction +
  iter2 coder report + iter2 qa report:
  'archive.{0,60}(BEFORE|before).{0,10}the view' -> module 0, test 0, correction 0;
  the only hits in the iter2 reports are the coder/QAQC quoting their own grep regex or
  refuting the iter1 sentence. 're-defer completes' -> only refutation contexts.
  Iter1 coder report retains its false sentences at :213-215 (DEVIATIONS 4) and :236
  (RISKS_FOR_AUDITOR) as immutable history, explicitly superseded.
```

## 3. Per-criterion table (coder-handoff acceptance criteria 1–9, judged on the iter2 tree)

| # | Criterion | Verdict | Evidence (auditor firsthand) |
| --- | --- | --- | --- |
| 1 | Byte-verbatim view strip (all revisions) + raw-segment archive `<cat>/deferred/<slug>@<sha>__<stamp>.jsonl` (train then eval) + provenance sidecar + slug safety | MET | `_strip_dataset_view_rows` :8319–8392 (segment split over `\r\n|\r|\n`, match on `str(source_dataset)`, sibling `.tmp`+fsync+`os.replace`, no rewrite when 0 removed); archive blob = concat of removed segments :8759–8762; sidecar :8789–8824 with `removed_lines` (view,line) in archive order :8798–8803; slug :8590–8599 (injective `_staging_stem` + dot-run collapse); guard :8629–8632; probe A-group 47/47 re-run by me; tests :245, :286, :318, :396–424 (adversarial ids incl. `../evil`, `..`, `c:\d` all stay under `deferred/`, nothing escapes the category dir) |
| 2 | `deferred_sources` ledger, PK (dataset_id, category), v9→v10 migration safe fresh + existing | MET | Table :1253–1268; `CREATE TABLE IF NOT EXISTS` + `PRAGMA user_version` gate :1289–1297 (established additive-table pattern); upsert `ON CONFLICT(dataset_id, category)` :1940–1951; validators :1902–1932 (sha256 fullmatch, non-negative ints, non-blank fields); tests :470 (fresh v10), :484 (existing v9 migrates in place), :524 (loud validators), :430 (fields+PK); r15 pin updated to the exact migrated table set incl. `deferred_sources` (read in the diff) |
| 3 | `--export-check` drops the deferred contributor, top-level `deferred_sources` section, gate exits 0, gate logic unchanged | MET | Section filled read-only at :8136 (`list_deferred_sources`), key always present :7992; `all_resolved` derives only from contributor verdicts (gate loop :7995–8137 untouched by deferral); console visibility :8906–8913; `retired_sources` independent :8132; tests :563, :619 (rc 3→0), :653 (section independence) |
| 4 | Idempotent 0-row no-op; re-materialization → new archive + ledger update + prior archive kept + `deferral_history` | MET | No-op branch :8725–8735 (touch nothing); re-defer path writes a fresh stamped archive :8616–8633, chains prior sidecar history :8764–8788; firsthand script re-run by me shows 2nd archive created, 1st byte-preserved, `deferral_history: ['2cd474efd68e']`; tests :684, :721 |
| 5 | Staging/sidecars/quarantine/revised/state untouched; emptied-not-deleted view | MET | The lever touches only the two view files + `deferred/*` + DB row; probe H-group (whole-tree byte diff) 47/47; strip core never deletes a view (empty file written when fully deferred); test coverage in :245/:286 and probe H1–H3 |
| 6 | Lock-guarded mode `defer-source`, `RUN_EXIT_LOCKED` (2), standalone, note/identity required pre-work | MET | Validation :8690–8695 before lock; dup-report load :8706 before lock :8708; `_acquire_run_lock(lock_path, "defer-source")` :8708; dispatch returns after the action :10044–10045; tests :813 (held lock → rc 2, nothing moved), :839 (mode name), :177/:201 (blank note/identity/id) |
| 7 | `--duplicate-report` optional input; validate schema/mode/source; absent → null+note; invalid → loud, nothing moved | MET | `_load_defer_duplicate_profile` :8636–8673 (all six loud variants: unreadable, non-JSON, non-object, wrong schema, wrong mode, missing source — raised pre-lock); absent → SQL NULL + explanatory note :8808–8813; PATH-without-defer refused :9922–9926; bare-with-defer refused :8700–8704; tests :875, :900, :925, :211, :226 |
| 8 | `--help` documents the four flags; action read-only apart from views/archive/ledger/report | MET | My `--help` run shows all four flags; writes confined to views + `deferred/*` + ledger + (explicit `--export-check`) report — probe H file-diff |
| 9 | live11→live12, schema 9→10, deliberate pins updated without weakening (incl. the two extra literal pins) | MET | `HARVESTER_VERSION = "0.9.0-live12"` :851, `SCHEMA_VERSION = 10` :779; I read the full diff of all 7 pin files (near2, r13, r15, r16, r6, retire_source, duplicate_report) — literal constants + docstrings only, zero assertions removed or weakened; the two extra pins (retire_source:487–491, duplicate_report:182–185) are required for the suite to stay green and were disclosed as DEVIATIONS item 2 in the iter1 report |

Iteration-2 acceptance (FAIL-1 closure): correction artifact read in full (explicit "hereby superseded", true order/consequence/recovery); module CRASH WINDOW paragraph :8550–8565 verified against the real call sites (strips :8717/:8720 → blob :8762 → sidecar :8822 → ledger :8825 — comment and code agree); invariant test :1058–1180 read line-by-line (phase-1 call-time order spies, phase-2 simulated crash + silent-no-op trap, phase-3 staging re-materialization recovery); docstring typo fixed (line 6 `--deferred-by`); iter1 report byte/mtime-unchanged. All MET.

## 4. Firsthand checks — review dimensions and rulings

### 4.1 Preservation / recoverability (dimension 1)

The archive is the removed raw segments (train first, then eval, file order, terminators attached) — a byte-identical replay of exactly what the views lost (:8759–8762). The provenance `removed_lines` map records every removed segment's (view, 1-based line) in archive order, plus per-view counts, archive sha256/bytes, the full `view_revisions` set, and `revision_evidence`. Staging, sidecars, quarantine, revised and state rows are never touched. So the rows survive in **two** independent places (archive + staging) and the line map attributes every archived byte to a source location.

**Ruling on the unterminated-train-tail boundary:** ACCEPT the raw concatenation. At that boundary the archive is genuinely not line-parseable (the unterminated train tail and the first eval row form one physical line), but (a) criterion 1 mandates the archive BE the raw removed bytes — any separator or per-view split would violate the byte-exact-replay contract; (b) the provenance line map + per-view counts are the authoritative boundary record and attribute every segment; (c) real views are writer-produced and always terminated — the case needs a hand-corrupted view — and staging still holds the original rows regardless. The provenance is the authority; the archive alone is not self-delimiting at that one boundary. [observation] carry this caveat into the future verification pass's archive-format doc.

### 4.2 Crash window (dimension 2) — EXPLICIT RULING

Shipped order confirmed firsthand: `_strip_dataset_view_rows` rewrites train/eval FIRST (:8717/:8720), archive blob :8762, provenance sidecar :8822, ledger row :8825 — atomic per file, not transactional across files. The iter2 fix is documentation + an invariant test; the writes were NOT reordered (architect fence kept).

**RULING: the residual window is ACCEPTABLE for the operator run of the five real sources; archive-first is NOT required now.** Reasons: (1) the window requires a process kill/power loss between two fsynced `os.replace`s on local disk inside one offline, lock-guarded (`defer-source`) invocation per source; (2) no row is ever lost — all five real targets have preserved staging files (carried iter1/DUP-CHECK-1 evidence; the candidate is fenced and was never touched), and the lever never touches staging; (3) the failure mode is now documented in the operator-facing module CRASH WINDOW paragraph (:8550–8565) and pinned end-to-end by `test_defer_crash_window_write_order_and_staging_recovery` (crash state + silent re-defer no-op + staging re-materialization recovery), and probe K2 re-passes; (4) the new test polices the shipped order — QAQC's mutation check proved a flipped expectation turns it red with the observed order printed, so a silent reorder cannot land green; re-pinning at reorder time is the documented contract. Archive-first remains a **future hardening option** (suggestion, owner: future task), which would turn the window into the benign orphan-archive case.

### 4.3 Ledger / gate / migration integrity (dimension 3)

v10 is the established additive-table migration (`CREATE TABLE IF NOT EXISTS` in `__init__` + `user_version` bump under the existing gate :1289–1297) — safe on a fresh DB (created at v10) and an existing v9 DB (gains the empty ledger on open; retired/state rows intact; tests :470/:484 pass). PK `(dataset_id, category)` with a full-field upsert. The gate reads the ledger read-only (:8136) into an always-present section (:7992) and never mutates it; gate logic is untouched — `all_resolved` comes only from view-derived contributor verdicts, so a deferred dataset (no view rows) is neither counted nor blocking, and `retired_sources` stays independent (:8132, test :653). Idempotency (:8725–8735) and re-materialization history (:8764–8788, re-verified by my firsthand run: chained `deferral_history`) behave per criterion 4. **No data-loss or double-count vector found**: the gate counts contributors exclusively from the views, the ledger is evidence-only, and the archive + staging preserve the rows.

### 4.4 Archive / path safety (dimension 4)

Slug = `_staging_stem(dataset_id)` (sanitized prefix + injective `__<sha256[:10]>`) with dot-runs collapsed, `@`, sanitized revision (:8590–8599); the construction guard :8629–8632 raises if the path is not directly under `deferred/`. Blob and sidecar use sibling `.tmp` + fsync + `os.replace` (:8602–8613, `_atomic_write_json`); no `.tmp` survives. The 0/0 case writes a real empty archive with a 0/0 sidecar (probe L1, test :783) — accepted, precedent parity. Adversarial ids (`../evil`, `a/b/../c`, `c:\d`, `..`, `or g|h:..`, blank) all land inert strictly inside `deferred/` (test :396–424, which I read: asserts parent == deferred, no separators/`..`/leading dot in the name, sidecar alongside, nothing outside the category dir).

### 4.5 CLI surface (dimension 5)

`--duplicate-report` is `nargs="?", const=True` (:9745–9749): the bare flag keeps the DUP-CHECK-1 audit byte-for-byte (the one non-vacuous pre-fix pass, `test_bare_duplicate_report_still_runs_the_audit`, runs the real audit); PATH is the defer input; PATH-without-`--defer-source` is refused pre-work (:9922–9926, which also covers PATH+`--export-check`); bare-flag-with-defer is refused (:8700–8704). `--defer-source` is standalone (dispatch returns at :10044–10045), lock mode `defer-source`, note/identity/dataset-id validated before any lock/DB/archive work (:8690–8695), duplicate report loaded pre-lock (:8706). Version/schema pins: 7 literal-only diffs, no weakening (§3 row 9).

### 4.6 Test adequacy (dimension 6)

30 tests, my run 30 passed. Falsification at `941b520` (worktree, only the new test file) reproduced independently by coder, QAQC and architect: 29 failed / 1 passed; the new invariant test fails alone for the right reason (`error: unrecognized arguments: --defer-source`); the single pass is the pre-existing, non-vacuous DUP-CHECK-1 bare-audit guard (QAQC re-verified it in isolation — it runs the real audit and asserts rc 0, the report, mode and both source ids). Negative coverage: 6 invalid-dup-report variants (:925), held-lock rc 2 (:813), lock mode (:839), offline/no-Hub (:859), blank note/identity/id (:177/:201), both refusal shapes (:211/:226), slug safety (:396), ledger validators (:524), fresh + migrated DB (:470/:484), idempotency (:684), re-materialization chain (:721), gate rc 3→0 (:619), section independence (:653), category sweep (:980), multi-revision display key (:1020), 0/0 event (:783). Crash window: phases 2–3 of the new test pin the crash state, the silent no-op trap and the staging recovery; QAQC's mutation check proves the order assertion is genuinely order-sensitive. The doc-only fix prevents recurrence of the FAIL-1 defect class as far as code can: the module states the true order, the test makes any silent reorder red, and the correction-artifact pattern is the established path for report-integrity defects.

### 4.7 Craft / truthfulness (dimension 7)

Correction artifact `DEFER-UNVERIFIED-1_iter1_coder_correction.md` states the true order, consequence and recovery and explicitly supersedes the iter1 DEVIATIONS 4 / RISKS_FOR_AUDITOR claim; the module CRASH WINDOW paragraph matches the code (verified call sites); the iter2 coder report repeats the correction in PRIOR_ITEMS; the iter1 report is immutable (mtime 12/5/2026 12:27:40 AM, 17,077 B) and retains the false sentences as superseded history per the no-rewrite rule. My own grep (§2) found zero artifacts asserting the false ordering as truth — every remaining hit is a refutation or a quoted grep regex. No false canonical sentence. Nit: module :8564 "tests … pins" grammar (QAQC flag 4).

## 5. Scope / byte-identity / EOL / coverage

- Scope: CLEAN — 8 modified tracked + 10 untracked, exactly the handoff's expected set; `git diff HEAD -- configs/ qa_qc/probe_findings.py .github/ pyproject.toml` is empty (0 lines, verified); no fence path (`harvested_datasets/`, `harvester_state.db`, candidate, snapshot) appears in status; all test I/O under tmp_path.
- Byte-identity: iter1 report untouched (mtime/size above); iter2 module delta is the comment-only CRASH WINDOW paragraph (QAQC byte arithmetic: 501,238 → 502,371 B = +1,133 B = the paragraph; probe K1 order identical to iter1).
- EOL: CR=0 byte-counted on module (502,371 B), test file (54,351 B), correction (3,954 B), and all report artifacts.
- Coverage: deferral suite 30 tests (my run: 30 passed); suite 826 collected = 825 passed + 1 pre-existing environment skip + 1 deselected r14 speed test; release-gate split fully green in my run.

## 6. Falsification results

Not re-executed by me this session (a `git worktree` at `941b520` would be a new checkout; three independent reproductions already stand: coder iter2 §6, QAQC iter2 §6, orchestrator verify §5 — all 29 failed / 1 passed, the new test failing alone on `unrecognized arguments: --defer-source`, the one pass being the non-vacuous bare-audit guard). I verified the mechanism firsthand instead: the shipped module's `--defer-source` surface and `deferred_sources` table are the added code, and the 30-test file passes only on this tree. Carried as evidence, marked accordingly in UNVERIFIED.

## 7. Findings (auditor)

No `[material]` findings. FAIL-1 is closed truthfully and durably; no root-cause gap, invariant weakening, migration/atomicity defect, path-safety breach, missing negative coverage, or false canonical sentence was found.

1. [observation] `gemma_dataset_harvester.py:10038-10045` — `--defer-source` combined with `--retire-source` (or a recovery flag) silently runs only the first dispatch branch; the ambiguous `--duplicate-report` shapes are explicitly refused (:9922–9926, :8700–8704) but lever-stacking is first-branch-wins, consistent with the pre-existing recovery/retire precedence yet undocumented for defer.
2. [observation] `gemma_dataset_harvester.py:8564` — grammar nit "tests … pins" (intended "test … pins"), flagged by QAQC.
3. [observation] `gemma_dataset_harvester.py:8804`/ledger `archive_path` are absolute — fine for the candidate; a moved corpus would need path rewriting (QAQC flag 4).
4. [observation] the archive is not self-delimiting at an unterminated train-tail boundary (§4.1) — accepted; provenance is the authority; document the caveat where the archive format is next touched.
5. [observation] r14 `parallel_speed` flake reproduced this session: 3 isolated samples → 1 pass / 2 fail, all failures the `ratio >= 3.0` wall-clock assertion on byte-unchanged code; consistent with QAQC's 14/17 and the handoff's per-sample ruling.
6. [observation] stale falsification worktrees from earlier sessions remain registered (`defer_base_941b520`, `defer_iter2_base_941b520`, `dup_check_base_98d807e`) — the repo's pre-existing Windows admin-dir quirk; the main tree is unaffected; I created none.

## 8. Open flags for the next role

- Archive-first reordering stays a **future hardening task** (owner: future R-task); when done, re-pin `test_defer_crash_window_write_order_and_staging_recovery` (it deliberately asserts the shipped order — by design it goes red on a reorder).
- Operator note before the five real deferrals: confirm each target's staging file exists (post-crash recovery goes through staging re-materialization, not a re-defer) — now stated in the module CRASH WINDOW paragraph.
- Suggest refusing or explicitly ordering stacked lever invocations (retire+defer) — observation 1.
- The live-candidate execution remains fenced to the operator; expected 29,337 rows / gate exit 0 after the five deferrals.

## 9. Return block

=== HANDOFF RETURN ===
TASK: DEFER-UNVERIFIED-1 — recoverable deferral lever (--defer-source); audit of iterations 1-2
ROLE: AUDITOR
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 0d62c46
HEAD_AT_RETURN: 398dc8f
TREE_AT_RETURN: 8 modified, 10 untracked (11 including this report)
REPORT_PATH: qa_qc/reports/DEFER-UNVERIFIED-1_iter2_audit.md
PROVIDER: opencode/mistral-large-4 (substituted for mistral/mistral-large-latest — `Invalid API Key`; same Mistral Large 4 family; coder/QAQC independence intact)
BATTERY:
  pytest test_defer_source.py -q:        PASS 30 passed in 4.31s
  pytest tests -q -m "not parallel_speed": PASS 825 passed, 1 skipped, 1 deselected in 106.67s
  r14 parallel_speed isolated (3 samples): 1 passed / 2 failed — failures proven to be the wall-clock ratio>=3.0 assertion at tests/test_remediation_r14.py:1189 on iteration-2-unchanged code (documented machine-load flake, judged per samples; QAQC 14/17, coder 2/2, architect 1/1 recorded)
  pyflakes module + tests/test_defer_source.py: PASS exit 0 silent
  --help: PASS exit 0, all four flags ([--duplicate-report [PATH]] --defer-source --defer-note --deferred-by)
  qa probe DEFER-UNVERIFIED-1_iter1_qa_probe.py: PASS 47/47 ALL PASS exit 0 (K1 order rewrite-then-write; K2 crash/silent-no-op)
  firsthand DEFER-UNVERIFIED-1_firsthand.py: PASS ALL PASS exit 0 (re-materialization chain deferral_history ['2cd474efd68e'])
  scope: CLEAN (8 M + 10 ?? exactly the expected set; configs/probe_findings/.github/pyproject diff empty; fences untouched)
  eol: CLEAN (CR=0 byte-counted: module 502,371 B, tests 54,351 B, correction 3,954 B, iter1 report 17,077 B mtime 12/5 12:27:40 AM unchanged)
CRITERIA: C1 MET (byte-verbatim strip :8319-8392, raw archive :8759-8762, provenance line map :8798-8803, slug guard :8629-8632) | C2 MET (ledger :1253-1268 PK (dataset_id,category), upsert :1940-1951, v9->v10 via CREATE-IF-NOT-EXISTS + user_version gate :1289-1297, tests :470/:484) | C3 MET (read-only section :8136, key always present :7992, gate logic untouched, rc 3->0 test :619) | C4 MET (no-op :8725-8735, new archive + history chain :8764-8788, firsthand re-run) | C5 MET (only views + deferred/* + ledger touched; emptied-not-deleted) | C6 MET (pre-lock validation :8690-8695, lock mode defer-source :8708, RUN_EXIT_LOCKED test :813) | C7 MET (pre-lock loud validation :8636-8673/:8706, NULL+note when absent, refusal shapes :9922/:8700) | C8 MET (help run shows all four flags) | C9 MET (live12 :851, schema 10 :779, 7 literal-only pin diffs read in full, zero assertions weakened)
PRIOR_ITEMS:
  - FAIL-1 CLOSED — correction artifact qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md explicitly supersedes iter1 DEVIATIONS 4 / RISKS_FOR_AUDITOR with the true order (views rewritten :8717/:8720 BEFORE archive :8762, sidecar :8822, ledger :8825), the crash consequence (rows out of views, no archive/ledger; re-defer of a state-row-less dataset silently no-ops rc=0/ledger None) and the staging-recovery path; module CRASH WINDOW paragraph gemma_dataset_harvester.py:8550-8565 matches the code; invariant test tests/test_defer_source.py:1058 pins order (call-time spies), crash state, no-op trap and staging recovery, mutation-checked non-vacuous by QAQC and falsified at 941b520 (29/30, right reason); iter1 report immutable (mtime 12/5 12:27:40 AM, 17,077 B) with false sentences retained as superseded history; my grep confirms no artifact asserts the false ordering as truth
FINDINGS:
  - no [material] findings; FAIL-1 closed truthfully and durably
  - [observation] gemma_dataset_harvester.py:10038-10045 stacked levers (retire+defer) run first-branch-wins without an explicit refusal; the ambiguous --duplicate-report shapes ARE refused (:9922, :8700)
  - [observation] gemma_dataset_harvester.py:8564 grammar nit "tests ... pins"
  - [observation] absolute archive_path in ledger/provenance (portability note)
  - [observation] archive not self-delimiting at an unterminated train-tail boundary — accepted, provenance line map is the authority (§4.1 ruling)
  - [observation] r14 parallel_speed flake reproduced (1/3 samples pass this session; ratio assertion on unchanged code)
REQUIRED-CHANGES: NONE (verdict APPROVE)
SUGGESTIONS:
  - archive-first write reorder as a future hardening task (owner: future R-task); re-pin test_defer_crash_window_write_order_and_staging_recovery when done
  - refuse or explicitly order stacked lever invocations (observation 1)
  - document the non-line-parseable archive-boundary caveat for the future verification pass
  - before the five real deferrals, confirm each target's staging file exists (recovery path, module :8550-8565)
CRASH-WINDOW RULING: the shipped order (views stripped first, then archive/sidecar/ledger) is CONFIRMED at gemma_dataset_harvester.py:8717/:8720 -> :8762 -> :8822 -> :8825; the iter2 fix is documentation + invariant test, not a reorder. The residual window is ACCEPTABLE for the operator run of the five real sources: offline, lock-guarded (mode defer-source), local-disk atomic per file, all five targets have preserved staging (no row loss ever), and the recovery path is documented in the module and pinned end-to-end by the invariant test (a silent reorder turns it red — mutation-proven). Archive-first is NOT required now; it remains a future hardening option.
UNVERIFIED:
  - execution against the live ops candidate / the five real sources (fenced; staging existence for the five targets carried from iter1/DUP-CHECK-1 evidence, not re-probed against the candidate)
  - falsification worktree at 941b520 not re-run by me this session — carried from three independent reproductions (coder/QAQC/architect: 29 failed / 1 passed, right reason); mechanism verified firsthand instead
VERDICT: APPROVE
=== END RETURN ===
