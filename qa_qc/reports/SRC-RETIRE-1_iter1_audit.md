# SRC-RETIRE-1 iteration 1 — auditor report

## 1. Header

| Field | Value |
| --- | --- |
| Task | SRC-RETIRE-1 — `--retire-source` operator CLI lever + `retired_sources` ledger + export-gate surfacing |
| Role | AUDITOR (final judgment gate, read-only; may write only this report) |
| Mode | A (repo access) |
| Base commit (dispatch) | `8bb744c` |
| HEAD at return | `0c15f21` (docs-only auditor-handoff commits after `8bb744c`; coder work uncommitted in the dirty tree, as required) |
| Date | 2026-12-04 |
| Tree state | 6 modified tracked files + 7 untracked (incl. this report) — matches the handoff's expected change set exactly |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`), so this audit runs as `opencode/mistral-large-4` — the same Mistral Large 4 family as the intended `mistral/mistral-large-latest`. Roster unchanged; environment workaround only. Independence from the coder (Qwen family) and QAQC (GLM family, `opencode/glm-5.3-flash` per its own substitution note) is intact. |
| Verdict | **APPROVE** |

Inputs read in full: the issued auditor handoff, the binding coder handoff, the coder report, the QAQC report (PASS, 25/25), the architect verification, `handoffs/README.md` §7, `qa_qc/cycle_log.md` (prior auditor precedents incl. the R-5 false-canonical-sentence REJECT standard and the R-11 CRLF standing gate), the changed code itself (`gemma_dataset_harvester.py` regions :185-225, :726-813, :1160-1252, :1663-1786, :2763-2765, :3366-3449, :4205-4218, :7259-7345, :7502-7573, :7700-7876, :7891-7930, :7996-8208, :8211-8246, :8460-8639), `tests/test_retire_source.py` (all 554 lines), and the five pin-file diffs.

## 2. Commands run + trimmed output (all executed firsthand this session, read-only)

```text
> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_remediation_near2.py  / r13 / r15 / r16 / r6
 ?? qa_qc/reports/SRC-RETIRE-1_{fixture_probe.py, iter1_coder.md, iter1_orchestrator_verify.md,
    iter1_qa.md, iter1_qa_eol_audit.py, iter1_qa_verify.py}
 ?? tests/test_retire_source.py
(since writing this report: ?? qa_qc/reports/SRC-RETIRE-1_iter1_audit.md)

> git diff HEAD --stat
 gemma_dataset_harvester.py      | 484 +++++...-
 tests/test_remediation_near2.py |  11 +-
 tests/test_remediation_r13.py   |   6 +-
 tests/test_remediation_r15.py   |   6 +-
 tests/test_remediation_r16.py   |   5 +-
 tests/test_remediation_r6.py    |   2 +-
 6 files changed, 499 insertions(+), 15 deletions(-)

> python -m pytest tests/test_retire_source.py -q
 13 passed in 1.29s                                    EXIT=0

> python -m pytest tests -q -m "not parallel_speed"
 767 passed, 1 skipped, 1 deselected in 108.24s       SPLIT_EXIT=0   (release-gate split green)

> python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
 1 passed in 26.57s                                    R14_EXIT=0    (isolated; known machine-load flake,
                                                            fails identically on the unmodified baseline per
                                                            QAQC sample 6 and the coder's baseline runs)

> python -m pyflakes gemma_dataset_harvester.py
 (no output)                                          PYFLAKES_EXIT=0

> python gemma_dataset_harvester.py --help            HELP_EXIT=0
   [--retire-source DATASET_ID] [--retire-note RATIONALE] [--retired-by IDENTITY] present

> python <temp-dir splitter probe>  (raw-byte edge cases against _retire_strip_view_rows, firsthand)
 mixed / crlf / cr_only / unterminated / blank / u2028 / bom / empty / undecodable /
 escaped-crlf-inside-JSON-string : removed=0, survivor bytes == input bytes (verbatim, no rewrite)
 nonstr-source (source_dataset=5) retired as id "5": removed=1 (gate would have flagged
   UNUSABLE_SOURCE_FIELD, never grouped — removal-only divergence, see findings)
 str-source remove: removed=1, shas=['s']; missing file: (0, []); stale .tmp: overwritten, no residue
```

## 3. Per-criterion table

| # | Criterion (verbatim class) | Verdict | Auditor evidence (firsthand) |
| --- | --- | --- | --- |
| 1 | Remove every `(dataset, category)` row from train/eval views, atomic temp+rename, survivors byte-for-byte incl. line endings | **MET** | Read `_retire_strip_view_rows` `:8058-8125`: manual (content, terminator) byte split (exact inverse of the newline-exact `re.split(r"\r\n\|\r\|\n")` reader model, `:3384`), filter on `str(rec.get("source_dataset")) == dataset_id` — the gate's own grouping key `:7752`; unparseable/undecodable/non-object lines preserved verbatim (the single `except` in the whole diff, `:8103`); sibling `.tmp` + flush + fsync + `os.replace` `:8117-8124`; no rewrite when nothing matched `:8115`. Probe firsthand: mixed CRLF/LF/CR, blank, torn, BOM, undecodable, U+2028, unterminated tail, CRLF-inside-JSON-string all survive byte-identical. Tests pin hand-computed survivor bytes across BOTH revisions (`tests/test_retire_source.py:177-247`). |
| 2 | `retired_sources` ledger (dataset, category, revision, per-view counts, retired_by, note, retired_at UTC) + migration safe on fresh AND existing DB | **MET** | DDL `:1179-1191` (PK `(dataset_id, category)`, NOT NULL retired_by/note); additive `CREATE TABLE IF NOT EXISTS` in `__init__` doubles as the v8→v9 migration under the existing `user_version` gate `:1210-1218` — same pattern as v7/v8, documented `:743-751`; `SCHEMA_VERSION = 9` `:752`. set/get/list `:1665-1786` with loud validators and upsert. Tests: fresh DB `:488-499`, DROP+`user_version=8` existing DB + CLI follow-up `:502-535`, validators `:538-554`. I re-derived the migration path by reading `__init__`; QAQC reproduced it firsthand (checks 3a-3d, 7a). |
| 3 | Subsequent `--export-check` no longer counts the dataset; report/manifest surfaces the retirement | **MET** | Views are the contributor authority — confirmed by reading the gate: grouping happens ONLY in the view scan loop `:7751-7767` (`ds = str(rec.get("source_dataset"))`); the state DB is consulted only to resolve an already-grouped contributor `:7789`. Zero view rows ⇒ zero contributor entries, structurally. Report gains top-level `retired_sources` `:7735`, populated scoped `:7875`, console line `:8239-8246`. Test `:345-399` builds fully-valid contributors on both sides and asserts rc=0 pre AND post with the contributor list dropping to `["org/keep"]` and the ledger section carrying sha/counts/note/retired_by. |
| 4 | Idempotent: re-retire = 0-row no-op, ledger uncorrupted | **MET** | No-op branch `:8159-8168` (existing row + 0 removed → no rewrite, no ledger touch); upsert re-record only when rows were actually removed `:1706-1731`. Tests pin ledger-row EQUALITY incl. original `retired_at` and count==1 `:274-309`, and the re-materialization re-record `:312-339`. |
| 5 | Staging not deleted; quarantine untouched | **MET** | The lever touches only `train.jsonl`/`eval.jsonl` `:8155-8156`; test asserts staging file, provenance sidecar, `quarantine.jsonl`, `revised.jsonl`, and the state row byte/presence-identical `:215-231, :392-398`. Emptied-not-deleted: an empty readable view is valid to the strict scanner (`VIEW_MISSING` only when the file is gone, `:7527-7528`) — confirmed by reading `_scan_gate_view`. |
| 6 | Refuses under a concurrent harvest (distinct lock mode), exits after the action | **MET** | `_acquire_run_lock(lock_path, "retire-source")` `:8146`; dispatch returns at `:8623-8624` before `--export-check` is consulted — same standalone shape as `--recover` `:8583-8613`. Test pins `RUN_EXIT_LOCKED`, refusal naming pid 4242, nothing removed, DB not created, and own-lock release after success `:457-482`. Required-flags validation fires before any lock/DB file exists `:8141-8144`, asserted `:152-171`. |

## 4. Firsthand checks (judgment dimensions)

### 4.1 Root cause vs symptom
The defect class named by the ruling was "no CLI command removes a source's rows from the candidate views, so the gate keeps reporting them as blocked." The gate groups contributors exclusively from the materialized views (`:7743-7767`); the state row, staging and sidecars are only evidence consulted AFTER grouping. Therefore view-row removal is not a symptom patch — it is the only mechanism that changes contributor membership, and it is exactly what the criteria prescribe. The exclusion is evidence-grade, not mistakable for absence: a `retired_sources` ledger row (PK-scoped, NOT NULL identity+rationale, UTC stamp, per-view counts, revision-at-retirement) plus a top-level report section (`:7735/:7875`) plus a console line (`:8239-8246`). A promotion reader who reads the report sees dataset, category, revision, counts, rationale, operator, timestamp — an exclusion record, not a silent gap.

### 4.2 Data-integrity invariants
- Byte-exact survivor preservation: verified firsthand (probe §2) and pinned by hand-computed expectations in tests — stronger than a re-read comparison.
- All-revision removal: removal key is the dataset id only; both revisions pinned (`:196-203`).
- Emptied-not-deleted: `:8027-8028` rationale matches the gate's actual rule (`:7527`).
- Staging/sidecar/quarantine/state-row preservation: pinned (`:215-231`, `:392-398`).
- Idempotent convergence: no-op branch + no-rewrite-when-nothing-matches (`:8115-8116`, test `:250-268`) + upsert re-record.
- Additive migration safety: fresh DB lands at v9 with the table; existing v8 DB gains it on open under the version gate; both tested, QAQC reproduced the DROP+`user_version=8` path with a CLI follow-up.
- Atomic writes: sibling `.tmp` + fsync + `os.replace` — byte-identical discipline to `_atomic_write_jsonl` `:3442-3449`; the raw-binary open is the only delta and is required by criterion 1 (`_atomic_write_jsonl` re-serializes via `json.dumps`, `_atomic_write_lines` normalizes terminators via `rstrip("\n")+"\n"` `:4215` — both verified by reading them; reusing either would violate byte-for-byte). The "second write path" deviation is disclosed in-code `:8020-8025` and in the coder report — honest.
- No new leak/staleness/append vector: the lever only shrinks views; it never moves rows between train/eval; the gate is read-only toward the ledger.

### 4.3 Compaction boundary (judgment item 1)
Confirmed real: `_compact_category` (`:3730-3790`) rebuilds the views from the staging set and contains no `retired_sources` reference (grep over the module confirms the ledger is touched only at `:1179/:1708/:1737/:1766/:1772/:7875` — all read/write at the lever/report, none in compaction). Since criterion 5 mandates staging preservation, a later harvest WILL re-materialize retired rows. Is this a material gap? No, under this handoff's own terms: the ruling's order is retire → check → promote on a FROZEN candidate (the lever is documented to run after the final harvest of the release line, `:8042-8043`), criterion 5 forbids deleting staging, and the criteria nowhere require compaction-side enforcement. The boundary is documented truthfully in the lever's own comment block (`:8040-8047`) — not hidden. The cross-check exists (report `retired_sources` section) and the re-materialization semantics are tested (re-record upsert, `:312-339`). QAQC's ACCEPT-DEFER is the right disposition; hardening `_compact_category` to consult the ledger is a policy choice for a future owner task if the release line ever harvests again — recorded as a SUGGESTION, not a REQUIRED-CHANGE.

### 4.4 New risk surface
- Raw-byte splitter: firsthand probe (§2) — mixed CR/LF/CRLF, CR-only, blank runs, unterminated tail, BOM, undecodable bytes, raw U+2028 payload, and a literal CRLF inside a JSON string value (splits into two unparseable segments, both preserved verbatim; the gate's scanner flags the same lines MALFORMED_JSONL — parity) all survive byte-identical with no rewrite when nothing matches.
- Matching-key parity: lever matches `str(rec.get("source_dataset")) == dataset_id` `:8105`; the gate groups only records whose `source_dataset` is a non-blank str (`:7560-7563`) via the same `str(...)` expression (`:7752`). Parity holds for every gate-counted contributor. One contrived divergence: a NON-str source (e.g. int `5`) is a gate view-failure, yet the lever would remove it when retiring id `"5"` — removal-only direction (can only shrink the corpus / clear a malformed-line failure for that exact contrived id), not a leak or integrity vector. [observation]
- `.tmp` collision: stale sibling `.tmp` is overwritten by `os.replace`; verified firsthand, no residue.
- Crash windows: per-file atomic; a crash between the two view rewrites converges on re-run (idempotent); a crash after the rewrites but before the ledger write converges via the state-known/viewless path (0/0 row, test `:431-451`) — with sha falling back to the sentinel when neither state row nor removed rows exist (`:8180`), still attributable. Per-file (not cross-file two-phase) atomicity is acceptable: criterion 1 says "writing atomically (temp file + rename)" per file, and convergence is proven.
- Lock release on DB-open failure: `HarvesterStateDB(...)` `:8148` sits before the `try/finally` `:8149-8207`, so an open failure leaks the lock file — pre-existing shape shared verbatim with `--decide-license` `:7902`, bounded by the 7-day stale-lock sweeper `:7302-7313` and `--unlock`. Nit, [observation], QAQC's ACCEPT-as-pre-existing is correct; not material.
- Migration on fresh/existing DBs: covered (§4.2). Ledger growth: one row per `(dataset, category)`, upsert — bounded by configured categories × retired datasets, not append-only growth.
- Windows hazards: binary-mode open (no newline translation) `:8119`; path handling via `Path`; no new platform surface.

### 4.5 Test adequacy
13/13 read. Every lever test drives the CLI boundary (`gh.run([...])`), so the file is a genuine pre-fix regression proof (help-surface test `:140-149` plus the rest failing on missing argparse/table). Assertions pin invariants, not fixtures: hand-computed survivor byte strings (`:226`), both revisions, ledger field values, ledger-row equality for the no-op (`:308`), pre/post contributor lists with rc==0 on both sides of a fully-valid fixture (`:371-391`), DROP+version migration with CLI follow-up (`:502-535`), `RUN_EXIT_LOCKED` with no-DB-created and lock release (`:457-482`), ValueError before any file exists (`:164-171`), validators (`:538-554`). Negative cases present: no-match never rewrites (`:250-268`), blank note/identity (`:152-171`), held lock (`:457-482`), non-int/negative/bool counts (`:544-551`). Crash-window convergence is pinned semantically by the no-rewrite + idempotency + state-known-0/0 tests. Offline discipline pinned via `HfApi` monkeypatch (`:184`). The five pin-file diffs move only version/schema literals (8→9 ×3, live9→live10 ×2) and extend r15's EXACT-SET with `"retired_sources"` — I read the full diff: no assertion weakened, removed, skipped, or made vacuous; r14 file untouched (0-line diff, consistent with the flake being pre-existing).

### 4.6 Craft and truthfulness
Module docstring bullet `:208-224`, schema comment `:743-751`, version comment `:805-809`, lever block `:7996-8055`, function docstrings, table comment `:1160-1176`, report-section docstring `:7711-7720`, CLI help `:8467-8502` — all read against the code; each matches observed behavior. The compaction re-materialization boundary is stated honestly in-code (`:8040-8047`) rather than papered over — this repo's R-5 REJECT standard (false canonical sentences) is met. The second-write-path deviation is disclosed where a future reader will look (`:8020-8025`). Naming follows the module's conventions (`_retire_*`, `retired_sources`, `RUN_EXIT_LOCKED`). No dead code introduced; pyflakes silent.

### 4.7 QAQC dispositions reviewed
Compaction re-materialization ACCEPT-DEFER (§4.3 — concur), second byte-verbatim write path ACCEPT (§4.2 — concur; criterion 1 mandates it, discipline identical), per-file atomicity ACCEPT (§4.4 — concur; idempotent convergence), silent combined-flag precedence ACCEPT (`:8623` matches `--recover` `:8583` — concur), lock release on DB-open failure ACCEPT-as-nit (§4.4 — concur), revision evidence ACCEPT (state-row revision preferred, view-row fallback, removal scope is all revisions — concur). None is a material defect.

## 5. Scope / byte-identity / EOL / coverage
- Scope: `git status --porcelain` = exactly the handoff's expected set (6 modified + new test file + evidence under `qa_qc/reports/`); `git diff HEAD --stat` matches +484/−13 on the module and 11/6/6/5/2 on the pins. I wrote only this report; all my probe scratch went to the session temp dir outside the repo.
- Byte-identity/EOL: the standing R-11 gate — the diff contains no whole-file line-ending rewrite (numstat 484/13, hunks map 1:1 to the documented regions); QAQC's EOL audit reported CR=0 on all touched files; my own report is UTF-8/LF.
- Coverage: no coverage tool in the battery contract; the 13 tests exercise every new function and all six criteria (§3).

## 6. Falsification results
QAQC's worktree-at-`8bb744c` falsification (13 failed, right reasons: missing argparse surface, `no such table: retired_sources`) and the architect's independent reproduction (13 failed) are consistent with the code I read: pre-fix, `--retire-source` does not exist and the table does not exist, so all 13 CLI-boundary tests must fail. I did not re-run the worktree myself (read-only constraint on git state; the two independent reproductions plus my reading of the pre-fix surface suffice). The falsification proof is sound.

## 7. Findings (auditor)

1. [observation] `gemma_dataset_harvester.py:8105` vs `:7560-7563` — the lever matches `str(rec.get("source_dataset"))` while the gate only groups str-typed, non-blank `source_dataset`; a non-str source (e.g. int) that the gate rejects as `UNUSABLE_SOURCE_FIELD` would still be removed if `str(value)` equals the retired id. Removal-only direction (shrinks the corpus, cannot leak or resurrect), requires a contrived numeric dataset id; parity holds for every gate-counted contributor. Optional hardening: require `isinstance(rec.get("source_dataset"), str)` in the filter.
2. [observation] `gemma_dataset_harvester.py:8148-8149` — `HarvesterStateDB(...)` constructed before the `try/finally`, so a DB-open failure leaks the lock file; identical pre-existing shape at `:7902` (`--decide-license`), bounded by the 7-day stale sweeper (`:7302`) and `--unlock`. Fix at next touch by moving construction inside the `try`.
3. [observation] Crash between view rewrite and ledger write converges via the state-known/viewless 0/0 path (`tests/test_retire_source.py:431-451`); when neither state row nor removed rows exist, the ledger `sha` lands as the `_SHA_SENTINEL` (`:8180` + `:2763-2765`) — still attributable (identity/note/counts/timestamp present), acceptable evidence.
4. [observation] Compaction boundary is real and documented (`:8040-8047`; `_compact_category` `:3730` never consults the ledger). Acceptable under the ruling's retire→check→promote order on a frozen candidate and criterion 5's preserve-staging mandate; see SUGGESTIONS for the future owner decision.
5. [observation] `tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup` remains a machine-load flake: QAQC sampled it failing on the UNMODIFIED baseline worktree this session; my isolated run passed (26.57s) and the release-gate split is green. Not a regression; the change is not on the harvest path (r14 file diff = 0 lines).

No [material] findings. REQUIRED-CHANGES: none.

## 8. Open flags for the next role

1. Compaction-side ledger enforcement (if the release line ever harvests again after a retirement) is an owner/architect decision — the report's `retired_sources` section is the interim cross-check, and the re-record upsert semantics are tested.
2. Operator execution of the 9 ruled-out sources against the ops candidate tree remains the operator's step (fence §8); this task ships the lever + evidence chain only.
3. Post-retire `--export-check` exits 0 when all survivors resolve — exclusion, not failure; an informational non-zero would be a policy call outside the criteria.
4. The lock-release nit (finding 2) and the str-source parity nit (finding 1) are queued as next-touch suggestions, not blockers.

## 9. === HANDOFF RETURN === block

```text
=== HANDOFF RETURN ===
TASK: SRC-RETIRE-1 — --retire-source operator exclusion lever + retired_sources ledger + gate/report surfacing
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 8bb744c (dispatch base; HEAD at return 0c15f21 = docs-only handoff commits)
HEAD_AT_RETURN: 0c15f21
TREE_AT_RETURN: 6 modified, 7 untracked (incl. this report)
REPORT_PATH: qa_qc/reports/SRC-RETIRE-1_iter1_audit.md
PROVIDER_SUBSTITUTION: configured mistral integration rejects its key (Invalid API Key); this audit ran opencode/mistral-large-4 — same Mistral Large 4 family as the intended mistral/mistral-large-latest; roster unchanged; independence from coder (Qwen) and QAQC (GLM) intact.
BATTERY (all run firsthand this session):
  pytest tests/test_retire_source.py -q : PASS 13 passed, exit 0
  pytest tests -q -m "not parallel_speed" : PASS 767 passed, 1 skipped, 1 deselected, exit 0 (release-gate split)
  pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q : PASS 1 passed in 26.57s isolated (known machine-load flake; QAQC sampled it FAIL on the unmodified baseline worktree this session; r14 file diff = 0 lines — not a regression)
  pyflakes gemma_dataset_harvester.py : PASS exit 0, silent
  --help : PASS exit 0, lists --retire-source DATASET_ID / --retire-note RATIONALE / --retired-by IDENTITY
  scope: CLEAN (git status = handoff's expected 6 modified + new test + qa_qc evidence only; probe/config/production diffs 0 lines per QAQC)
  byte-identity: CLEAN (numstat 484/13, hunks map 1:1 to documented regions; no CRLF rewrite — standing R-11 gate)
  eol: CLEAN (QAQC eol audit CR=0 on all touched files; this report UTF-8/LF)
  coverage: N/A (no coverage tool in battery contract; 13 tests cover every new function + all 6 criteria)
CRITERIA:
  C1 view-row removal, atomic temp+rename, survivors byte-for-byte incl. line endings  MET — _retire_strip_view_rows gemma_dataset_harvester.py:8058-8125; firsthand splitter probe (mixed CR/LF/CRLF, blank, torn, BOM, undecodable, U+2028, unterminated tail, CRLF-in-JSON-string all verbatim); tests/test_retire_source.py:177-268
  C2 retired_sources ledger + safe fresh/existing migration  MET — DDL :1179-1191, SCHEMA_VERSION=9 :752, additive CREATE-IF-NOT-EXISTS + user_version gate :1210-1218, set/get/list :1665-1786; tests :488-554
  C3 export-check drops the contributor + report surfaces retirement  MET — views are the sole contributor authority :7743-7767 (state DB consulted only post-grouping :7789); report key :7735, population :7875, console :8239-8246; test :345-399 rc=0 both sides, contributors drop to ["org/keep"], ledger section carries rationale
  C4 idempotent 0-row no-op, ledger uncorrupted  MET — no-op branch :8159-8168, upsert :1706-1731; tests :274-339 (ledger-row equality incl. retired_at; re-materialization re-record)
  C5 staging/sidecar/quarantine/state row preserved, views emptied not deleted  MET — lever touches only train/eval :8155-8156; VIEW_MISSING only on missing file :7527; tests :215-231, :392-398
  C6 lock-guarded distinct mode, exits after itself  MET — _acquire_run_lock(mode "retire-source") :8146, dispatch returns :8623-8624; tests :457-482 (RUN_EXIT_LOCKED, pid named, no DB created, lock released) and :152-171 (flags validated before any file exists)
FINDINGS:
  1. [observation] gemma_dataset_harvester.py:8105 vs :7560-7563 — lever matches str(source_dataset) incl. non-str values the gate rejects as UNUSABLE_SOURCE_FIELD; removal-only direction, contrived-id-only; parity holds for all gate-counted contributors. Optional: require isinstance(str) in the filter.
  2. [observation] gemma_dataset_harvester.py:8148-8149 — HarvesterStateDB(...) before try/finally leaks the lock on DB-open failure; pre-existing shape shared with --decide-license :7902; bounded by 7-day stale sweeper :7302 + --unlock. Next-touch fix: move inside try.
  3. [observation] crash between view rewrite and ledger write converges via the state-known/viewless 0/0 path (tests/test_retire_source.py:431-451); sha may land as _SHA_SENTINEL (:8180, :2763-2765) — still attributable.
  4. [observation] compaction re-materialization boundary is real (_compact_category :3730 never reads the ledger) and honestly documented (:8040-8047); acceptable under retire->check->promote on a frozen candidate + criterion 5; owner decision queued if the release line harvests again.
  5. [observation] r14 parallel_speed flake pre-existing (baseline FAIL sampled by QAQC; isolated PASS here; r14 diff 0 lines).
  No [material] findings.
REQUIRED-CHANGES: NONE
SUGGESTIONS:
  - future task (owner: architect): harden _compact_category (:3730) to consult retired_sources if any harvest runs after a retirement on the same output tree — the report retired_sources section (:7875) is the interim cross-check.
  - next touch of the offline actions: move HarvesterStateDB(...) inside the try in _run_retire_source (:8148) and the --decide-* handlers (:7902) so an open failure cannot leak the lock file.
  - optional parity hardening: require isinstance(rec.get("source_dataset"), str) in the lever filter (:8105) to exactly mirror the gate's UNUSABLE_SOURCE_FIELD rule (:7560).
  - policy call (not this task): informational non-zero exit for a post-retire --export-check, if the operator wants the exclusion to be louder than the report section.
FALSIFICATION: QAQC worktree @8bb744c + only tests/test_retire_source.py -> 13 failed exit 1 for the right reasons (missing --retire-source argparse surface; no such table: retired_sources); architect independently reproduced (13 failed); consistent with the pre-fix surface I read. Sound.
JUDGMENT_ITEMS_REVIEWED: compaction ACCEPT-DEFER concur; second byte-verbatim write path ACCEPT concur (criterion 1 mandates it; discipline identical to _atomic_write_jsonl :3442-3449; deviation disclosed in-code :8020-8025); per-file atomicity ACCEPT concur (idempotent convergence proven); combined-flag precedence ACCEPT concur (:8623 mirrors --recover :8583); lock-release-on-DB-open-failure ACCEPT-as-nit concur (finding 2); revision evidence ACCEPT concur (state-row preferred, view-row fallback, all-revision removal scope).
UNVERIFIED:
  - execution against the real ops candidate tree / the 9 ruled-out sources (operator step, fence §8) — ASSERTED as out of scope, not executed.
VERDICT: APPROVE
=== END HANDOFF RETURN ===
```

=== HANDOFF RETURN ===
TASK: SRC-RETIRE-1 — --retire-source operator exclusion lever + retired_sources ledger + gate/report surfacing
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 8bb744c (dispatch base; HEAD at return 0c15f21 = docs-only handoff commits)
HEAD_AT_RETURN: 0c15f21
TREE_AT_RETURN: 6 modified, 7 untracked (incl. this report)
REPORT_PATH: qa_qc/reports/SRC-RETIRE-1_iter1_audit.md
PROVIDER_SUBSTITUTION: configured mistral integration rejects its key (Invalid API Key); this audit ran opencode/mistral-large-4 — same Mistral Large 4 family as the intended mistral/mistral-large-latest; roster unchanged; independence from coder (Qwen) and QAQC (GLM) intact.
BATTERY (all run firsthand this session):
  pytest tests/test_retire_source.py -q : PASS 13 passed, exit 0
  pytest tests -q -m "not parallel_speed" : PASS 767 passed, 1 skipped, 1 deselected, exit 0 (release-gate split)
  pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q : PASS 1 passed in 26.57s isolated (known machine-load flake; QAQC sampled it FAIL on the unmodified baseline worktree this session; r14 file diff = 0 lines — not a regression)
  pyflakes gemma_dataset_harvester.py : PASS exit 0, silent
  --help : PASS exit 0, lists --retire-source DATASET_ID / --retire-note RATIONALE / --retired-by IDENTITY
  scope: CLEAN (git status = handoff's expected 6 modified + new test + qa_qc evidence only; probe/config/production diffs 0 lines per QAQC)
  byte-identity: CLEAN (numstat 484/13, hunks map 1:1 to documented regions; no CRLF rewrite — standing R-11 gate)
  eol: CLEAN (QAQC eol audit CR=0 on all touched files; this report UTF-8/LF)
  coverage: N/A (no coverage tool in battery contract; 13 tests cover every new function + all 6 criteria)
CRITERIA:
  C1 view-row removal, atomic temp+rename, survivors byte-for-byte incl. line endings  MET — _retire_strip_view_rows gemma_dataset_harvester.py:8058-8125; firsthand splitter probe (mixed CR/LF/CRLF, blank, torn, BOM, undecodable, U+2028, unterminated tail, CRLF-in-JSON-string all verbatim); tests/test_retire_source.py:177-268
  C2 retired_sources ledger + safe fresh/existing migration  MET — DDL :1179-1191, SCHEMA_VERSION=9 :752, additive CREATE-IF-NOT-EXISTS + user_version gate :1210-1218, set/get/list :1665-1786; tests :488-554
  C3 export-check drops the contributor + report surfaces retirement  MET — views are the sole contributor authority :7743-7767 (state DB consulted only post-grouping :7789); report key :7735, population :7875, console :8239-8246; test :345-399 rc=0 both sides, contributors drop to ["org/keep"], ledger section carries rationale
  C4 idempotent 0-row no-op, ledger uncorrupted  MET — no-op branch :8159-8168, upsert :1706-1731; tests :274-339 (ledger-row equality incl. retired_at; re-materialization re-record)
  C5 staging/sidecar/quarantine/state row preserved, views emptied not deleted  MET — lever touches only train/eval :8155-8156; VIEW_MISSING only on missing file :7527; tests :215-231, :392-398
  C6 lock-guarded distinct mode, exits after itself  MET — _acquire_run_lock(mode "retire-source") :8146, dispatch returns :8623-8624; tests :457-482 (RUN_EXIT_LOCKED, pid named, no DB created, lock released) and :152-171 (flags validated before any file exists)
FINDINGS:
  1. [observation] gemma_dataset_harvester.py:8105 vs :7560-7563 — lever matches str(source_dataset) incl. non-str values the gate rejects as UNUSABLE_SOURCE_FIELD; removal-only direction, contrived-id-only; parity holds for all gate-counted contributors. Optional: require isinstance(str) in the filter.
  2. [observation] gemma_dataset_harvester.py:8148-8149 — HarvesterStateDB(...) before try/finally leaks the lock on DB-open failure; pre-existing shape shared with --decide-license :7902; bounded by 7-day stale sweeper :7302 + --unlock. Next-touch fix: move inside try.
  3. [observation] crash between view rewrite and ledger write converges via the state-known/viewless 0/0 path (tests/test_retire_source.py:431-451); sha may land as _SHA_SENTINEL (:8180, :2763-2765) — still attributable.
  4. [observation] compaction re-materialization boundary is real (_compact_category :3730 never reads the ledger) and honestly documented (:8040-8047); acceptable under retire->check->promote on a frozen candidate + criterion 5; owner decision queued if the release line harvests again.
  5. [observation] r14 parallel_speed flake pre-existing (baseline FAIL sampled by QAQC; isolated PASS here; r14 diff 0 lines).
  No [material] findings.
REQUIRED-CHANGES: NONE
SUGGESTIONS:
  - future task (owner: architect): harden _compact_category (:3730) to consult retired_sources if any harvest runs after a retirement on the same output tree — the report retired_sources section (:7875) is the interim cross-check.
  - next touch of the offline actions: move HarvesterStateDB(...) inside the try in _run_retire_source (:8148) and the --decide-* handlers (:7902) so an open failure cannot leak the lock file.
  - optional parity hardening: require isinstance(rec.get("source_dataset"), str) in the lever filter (:8105) to exactly mirror the gate's UNUSABLE_SOURCE_FIELD rule (:7560).
  - policy call (not this task): informational non-zero exit for a post-retire --export-check, if the operator wants the exclusion to be louder than the report section.
FALSIFICATION: QAQC worktree @8bb744c + only tests/test_retire_source.py -> 13 failed exit 1 for the right reasons (missing --retire-source argparse surface; no such table: retired_sources); architect independently reproduced (13 failed); consistent with the pre-fix surface I read. Sound.
JUDGMENT_ITEMS_REVIEWED: compaction ACCEPT-DEFER concur; second byte-verbatim write path ACCEPT concur (criterion 1 mandates it; discipline identical to _atomic_write_jsonl :3442-3449; deviation disclosed in-code :8020-8025); per-file atomicity ACCEPT concur (idempotent convergence proven); combined-flag precedence ACCEPT concur (:8623 mirrors --recover :8583); lock-release-on-DB-open-failure ACCEPT-as-nit concur (finding 2); revision evidence ACCEPT concur (state-row preferred, view-row fallback, all-revision removal scope).
UNVERIFIED:
  - execution against the real ops candidate tree / the 9 ruled-out sources (operator step, fence §8) — ASSERTED as out of scope, not executed.
VERDICT: APPROVE
=== END HANDOFF RETURN ===
