# QAQC Handoff — `TOMB-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `2294219`
> **Working tree at issue:** DIRTY — expected change set: 11 modified
> (`gemma_dataset_harvester.py`, `README.md`, 9 forced-pin test files) + 2 new
> (`tests/test_request_tombstone.py`, `qa_qc/reports/TOMB-1_iter1_coder.md`)

---

## 1. Your role

You are **QAQC**: an independent verifier, a different model family from the
coder (coder: Qwen3.8 Flash; you: MiniMax M3.1 Flash). Skepticism, not repair.
Write only under `qa_qc/reports/`; no commits; never modify source/tests/probes/
config; never write to the checkout's `harvested_datasets/` or
`harvester_state.db` (use tmp copies); the CA repo is read-only.

---

## 2. Objective

**Task:** the request tombstone per CA CONTRACT §9a — the harvester keeps open
request ids and NOTHING else about the request; forgets on clear.

**Binding contract:** `handoffs/TOMB-1_coder_handoff.md` — read in full;
acceptance criteria T1–T10 verbatim there.

**Architect adjudications on record (apply; flag with evidence if you disagree):**
- The `tests/test_remediation_r15.py` table-set pin edit (+`request_tombstones`
  + comment) is **ACCEPTED** as forced by T1 — minimal, intent-preserving,
  correctly flagged by the coder. The handoff §4 "version-literal" wording was
  too narrow (issuer wording gap, recorded).
- The two extra forced-pin files found by grep (`test_duplicate_report.py`,
  `test_defer_source.py`) are within the §4 grep pre-authorization.
- `--list-requests` opening the state DB (running the additive v11 migration)
  outside the run lock is acceptable by module precedent IF the concurrent-
  writer case behaves clean — see firsthand item 6, your probe decides.

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/TOMB-1_iter1_coder.md`:

# TOMB-1 iteration 1 - CODER report

## 1. Header

- Task: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
- Role: CODER, iteration 1, MODE A (repo access)
- Recorded handoff base: `1433e05`; dispatch base HEAD: `2294219` (diff between
  them is only `handoffs/TOMB-1_coder_handoff.md` — corpus-neutral, verified via
  `git show --stat 2294219`: 1 file, the handoff).
- Date: 2026-12-11/12 (session crossed UTC midnight; tombstone stamps show
  `2026-12-12T02:46Z`).
- Tree at work: 11 tracked modified + 2 untracked (new test, this report).
- CA repo `C:\Git\Corpus Architect`: READ-ONLY throughout; `git status
  --porcelain` there returned empty (untouched).

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (final file state)

```
1023 passed, 1 skipped in 157.46s (0:02:37)
```

Baseline at issue was 990 passed / 1 skipped; 990 + 33 new = 1023. The single
skip is the pre-existing importorskip-gated r15 auditor-world test (present in
the baseline too).

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
pyflakes exit: 0
```

(One intermediate run found `typing.Any` unused in the new test file; removed;
re-verified clean.)

### 2.3 `python qa_qc/probe_findings.py --expect-fixed` (sentinel)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
exit: 0
```

### 2.4 `python qa_qc/probe_findings.py` (default; per-line judgement, not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
exit: 1
```

All 13 lines INFO (every original defect stays fixed) — expected exit 1 for
fixed code; identical to the baseline shape.

### 2.5 `python gemma_dataset_harvester.py --help`

```
help exit: 0
usage lines:  [--open-request REQUEST_ID]
              [--clear-request REQUEST_ID]
              [--list-requests]
```

### 2.6 `python qa_qc/tree_audit.py --expect "<11 tracked>" --allow-untracked "tests/test_request_tombstone.py,qa_qc/reports/TOMB-1_iter1_coder.md"`

```
run 1 (report not yet on disk):  untracked: 1 (all allowed)
run 2 (final state, §2.7 disk):  untracked: 2 (all allowed)
[1] SCOPE           tracked modified: 11 (expected 11)  PASS
[2] BYTE-IDENTITY   checked 715 tracked file(s); only the 11 declared changed  PASS
[3] EOL             CR=0 in every modified/untracked text file  PASS
TREE AUDIT: PASS  (exit 0, both runs)
```

### 2.7 `git status --porcelain`

```
 M README.md
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_near2.py
 M tests/test_remediation_r13.py
 M tests/test_remediation_r15.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_retire_source.py
?? tests/test_request_tombstone.py
?? qa_qc/reports/TOMB-1_iter1_coder.md
```

### 2.8 `git diff --stat 1433e05`

```
 README.md                          |  17 +
 gemma_dataset_harvester.py         | 236 +++++++++++++++++++++++-
 handoffs/TOMB-1_coder_handoff.md   | 223 +++++++++++++++++++++ (dispatch-base commit, not my work)
 tests/test_defer_source.py         |   8 +-
 tests/test_duplicate_report.py     |   2 +-
 tests/test_exclusion_durability.py |   6 +-
 tests/test_remediation_near2.py    |   4 +-
 tests/test_remediation_r13.py      |   2 +-
 tests/test_remediation_r15.py      |   4 +-
 tests/test_remediation_r16.py      |   2 +-
 tests/test_remediation_r6.py       |   2 +-
 tests/test_retire_source.py        |   2 +-
 12 files changed, 489 insertions(+), 19 deletions(-)
```

## 3. Per-criterion table

| # | Verdict | Evidence |
|---|---------|----------|
| T1 | MET | Table `request_tombstones(request_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL)` created in `HarvesterStateDB.__init__` (module :1341-1361 region, after `deferred_sources`); `SCHEMA_VERSION = 11` with the v11 comment (`gemma_dataset_harvester.py:815`); user_version-gated idempotent additive-table migration per the v7-v10 precedent. Tests: `test_fresh_db_carries_the_tombstone_table_and_reopen_is_idempotent`, `test_tombstone_table_is_exactly_two_columns` (PRAGMA table_info exact pin: `[] -> [("request_id","TEXT",0,1),("opened_at","TEXT",1,0)]`), `test_populated_v10_db_migrates_to_v11_preserving_everything` (all pre-existing tables+rows byte-preserved; only the new empty table + user_version change). Smoke: `table_info [(0,'request_id','TEXT',0,None,1),(1,'opened_at','TEXT',1,None,0)]`, `user_version 11`. |
| T2 | MET | Three levers in `run()`'s argparse (module :11522-11562): `--open-request REQUEST_ID`, `--clear-request REQUEST_ID`, `--list-requests`; open/clear execute inside the existing R-16 recovery block (`:11855-11873`), list is the standalone read-only branch (`:11826-11839`). All appear in `--help` (§2.5). Tests: `test_request_flags_are_documented_in_help`, `test_cli_subprocess_end_to_end`, list tests (§5). |
| T3 | MET | `_REQUEST_ID_PATTERN = "^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"` (module :9243) mirrors the CA `harvest_request.schema.json` pattern (read directly). `_validate_request_id` runs in the pre-work flag-validation window before config read/lock/DB (module :11764-11773). 13 malformed shapes incl. empty/case/separators/digit-count/surrounding-space rejected: `test_malformed_ids_rejected_for_open_and_clear_before_any_work` (no DB file, no lock file created), `test_malformed_clear_preserves_existing_tombstone`, `test_cli_subprocess_malformed_id_exits_nonzero_without_db` (rc != 0, message on stderr). |
| T4 | MET | Re-open preserves `opened_at` byte-exact + "already open ... opening is idempotent" message (`test_reopen_is_idempotent_preserving_opened_at`); clear-absent is exit 0 + "no open tombstone found (nothing to do - clearing is idempotent)" (`test_clear_removes_and_clear_absent_is_noop`); full DB snapshot (every table) + staging/view file bytes unchanged across open+list+clear: `test_levers_never_touch_dataset_state_staging_or_views` (seeded with HARVESTED, YIELD_EXHAUSTED, content_index, content_category, harvest_meta, license_decisions, split_role_decisions, retired_sources, deferred_sources rows). |
| T5 | MET | open/clear run inside the lock-guarded recovery block (mode "recovery", same as `--recover`): held lock -> `RUN_EXIT_LOCKED` (2), nothing written (`test_open_under_held_lock_exits_locked_writes_nothing`, `test_clear_under_held_lock_exits_locked_removes_nothing`); `--list-requests` sits outside the block and works under a held lock without touching it (`test_list_works_under_held_lock`); post-release both write levers proceed (`test_write_levers_proceed_after_release`). |
| T6 | MET | No changes to `harvest_category`/discovery/status handling/compaction/export gate — the module diff only adds the table creation, the TOMB-1 helper block, three argparse entries, the pre-work id validation, the recovery-block condition/action extension, the read-only list branch, and comment/docstring lines; frozen taxonomy untouched (`test_frozen_status_taxonomy_gains_nothing`: the 6+2+2+1 code tuples and len(`_KNOWN_STATUS_CODES`) == 11); eligibility gate unaffected by an open tombstone (`test_tombstone_never_makes_a_dataset_eligible`); levers are actions in `run()` like the recovery levers; the 990-test baseline passes unweakened (§2.1). |
| T7 | MET | `HARVESTER_VERSION = "0.9.0-tomb1"` (module :904) with the TOMB-1 history comment; every forced literal pin updated, all 15 enumerated in FORCED_PINS below (git diff -U0 review: each changed line is a bare literal substitution in an existing assertion). `test_version_constants_follow_the_bump`. `git grep live14 tests/` leaves only 3 historical docstring/comment mentions (defer_source:30, exclusion_durability:563, r16:1082) — same precedent as HARDEN-2's audit ("historical prose"). |
| T8 | MET | README.md: one "Request tombstones (CA CONTRACT §9a)" block (17 added lines, :92-108) with the three commands and the truth-bearing ownership/lock/idempotency notes; no other README change (`git diff README.md` = single hunk). |
| T9 | MET | `tests/test_request_tombstone.py`: 33 tests (20 functions, one parametrized ×13) covering every listed area (see §5). Falsification at `1433e05`: **32 failed / 1 passed** — the pass is `test_frozen_status_taxonomy_gains_nothing`, a deliberately T6 no-change guard that must pass at base too. Failures are for the right reason: argparse `unrecognized arguments: --open-request` SystemExit, `AssertionError: [] == [two-column pin]` (table absent), `sqlite3.OperationalError: no such table: request_tombstones`, version-pin mismatches (§6). |
| T10 | MET | §2.1: 1023 passed / 1 skipped (990 prior + 33 new, zero prior test skipped/weakened; the only prior-test edits are the §4 pins, one of them the flagged forced set-pin). §2.2 pyflakes exit 0 (module + tests + probe). §2.3 sentinel 0/13 exit 0. §2.4 default probes 0/13 exit 1 (per-line judgement; expected shape, not a gate). §2.5 help exit 0. §2.6 tree audit PASS (scope/byte-identity/EOL). §4 below: CR = 0 in every new/modified file. |

## 4. Firsthand checks

### 4.1 EOL byte scan (CR = 0)

```
CR=0 gemma_dataset_harvester.py      CR=0 tests/test_remediation_near2.py
CR=0 README.md                        CR=0 tests/test_remediation_r13.py
CR=0 tests/test_request_tombstone.py  CR=0 tests/test_remediation_r15.py
CR=0 tests/test_defer_source.py       CR=0 tests/test_remediation_r16.py
CR=0 tests/test_duplicate_report.py   CR=0 tests/test_remediation_r6.py
CR=0 tests/test_exclusion_durability.py  CR=0 tests/test_retire_source.py
```

(tree_audit [3] independently confirms: 12 text files checked, CR=0, PASS.)

### 4.2 Real-CLI smoke (subprocess, tmp config/DB)

```
('--open-request','REQ-2026-12-11-001') -> rc 0 | OPEN-REQUEST ...: recorded open-request tombstone (opened_at=2026-12-12T02:46:35.508387+00:00)
('--open-request','REQ-2026-12-11-001') -> rc 0 | OPEN-REQUEST ...: already open (opened_at=2026-12-12T02:46:35.508387+00:00) - tombstone unchanged (opening is idempotent)
('--list-requests',) -> rc 0 | OPEN REQUESTS (2): REQUEST REQ-2026-12-11-001 opened_at=... / -002 opened_at=...
('--clear-request','REQ-2026-12-11-001') -> rc 0 | tombstone removed
('--clear-request','REQ-2026-12-11-001') -> rc 0 | no open tombstone found (nothing to do - clearing is idempotent)
user_version 11; table_info [(0,'request_id','TEXT',0,None,1),(1,'opened_at','TEXT',1,None,0)]
```

Malformed id through the CLI exits 1 with the single bounded ValueError line and
fires BEFORE the config read (observed with a config file deliberately absent).

### 4.3 Two-column structural pin

`PRAGMA table_info(request_tombstones)` == exactly
`("request_id","TEXT",notnull=0,pk=1)` + `("opened_at","TEXT",notnull=1,pk=0)`;
column-name set == {request_id, opened_at}; no column name contains
ask/protocol/verdict/outcome/note/handoff (`test_tombstone_table_is_exactly_two_columns`).
DDL verbatim per the handoff: `request_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL`
(SQLite's TEXT-PK nullability quirk is inert here: the CLI only writes
pattern-validated non-empty ids).

### 4.4 Forced-pin completeness

Exhaustive greps after editing: `git grep -n "live14" tests/` -> 3 historical
prose hits, zero assertion literals; `git grep -n "SCHEMA_VERSION == 10\|user_version = 10\|user_version == 10\|user_version).fetchone()[0] == 10" tests/` ->
zero hits. The v10 fixtures inside defer/retire/near2/r13/r15 migration tests
intentionally keep stamping `PRAGMA user_version = 8/9/5/4/4` (those are
historical-input fixtures, not current-version pins — the handoff §4 carve-out
covers only pins the bump forces).

## 5. Scope / byte-identity / coverage

- Modified (11): module + README + 10 test files, all pin-only in tests (git diff
  review). New: `tests/test_request_tombstone.py` (33 tests), this report.
- Fences honoured: `qa_qc/probe_findings.py`, `categories.yaml`, `configs/`,
  `qa_qc/cycle_log.md`, `.github/`, `pyproject.toml`, `requirements.txt` and the
  CA repo are byte-identical (tree_audit [2] PASS over 715 tracked files); no
  new dependencies (stdlib `re`/`sqlite3`/`argparse` only); no `print()` added
  (all output via `LOG.info`, R-16 style); the checkout's `harvested_datasets/`
  and `harvester_state.db` were never opened (every test/smoke path is under
  tmp); taxonomy, statuses, config validation, manifest code untouched.
- Coverage of the new file: schema/migration (4 tests), lever semantics (7),
  malformed (15), list (2), lock matrix (4), subprocess e2e (2), coupling (2),
  help/version (2).

## 6. Falsification

`git worktree add ..\tomb1-base 1433e05`, copied `tests/test_request_tombstone.py`
there, `python -m pytest tests/test_request_tombstone.py -q`:

```
32 failed, 1 passed in 16.79s
```

Right-reason spot checks (base module):
- `test_open_records_tombstone_with_utc_iso_opened_at`: argparse
  `self.error(msg)` -> `exit(2, '...: error: unrecognized arguments')`
- `test_tombstone_table_is_exactly_two_columns`: `AssertionError: assert [] ==
  [('request_id','TEXT',0,1),...]` (no such table)
- `_tombstone_rows` cases: `sqlite3.OperationalError` (no such table)
- version pins: `assert gh.HARVESTER_VERSION == "0.9.0-tomb1"` fails vs live14.
The 1 pass: `test_frozen_status_taxonomy_gains_nothing` — a T6 no-change guard,
correctly true at base and at HEAD. Worktree removed afterwards
(`git worktree list` no longer contains tomb1-base). No `git stash` used.

## 7. Failures

None at return: all §2 commands green.

## 8. Open flags for the next role (QAQC / auditor)

1. `tests/test_remediation_r15.py:1407-1412` — my edit is beyond §4's literal-pin
   wording: the exact set-difference pin of new tables a v4->current migration
   creates now includes `"request_tombstones"`. It is forced by T1 (the table
   MUST exist post-migration; the pin is an exact `==` set) — judge whether the
   HANDOFF-1 "forced carve-out" spirit covers it. Edit is the literal plus two
   comment tokens; nothing else in that file changed.
2. `--list-requests` is deliberately outside the run lock (T5 demands it work
   under a held lock). Opening the state DB still runs the additive v11 migration
   on pre-v11 databases (writes `CREATE TABLE IF NOT EXISTS` + user_version).
   Concurrent with a live writer's transaction this is ordinary SQLite
   behaviour; the suite never exercises a real concurrent writer (only a held
   lock FILE). Flag if §9a discipline wants a stricter read-only open path.
3. Message-wording assertions are substring-pinned ("already open", "nothing to
   do", "No open request tombstones"); full-line drift would not be caught — by
   design, matching suite precedent.
4. Historical `live14` prose (module version-history comment :892-899, three
   test docstrings) is intentionally NOT rewritten (precedent: HARDEN-2 audit).

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 1433e05
HEAD_AT_RETURN: 2294219
TREE_AT_RETURN: 11 modified, 2 untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter1_coder.md
BATTERY:
  pytest:           PASS 1023 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0, lists the 3 levers
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  T1  MET — two-column request_tombstones + SCHEMA_VERSION 11; migration tests fresh/populated-v10 (§3 T1)
  T2  MET — three levers in argparse/run(); help shows all three (§2.5)
  T3  MET — CA pattern pinned; 13 malformed shapes rejected pre-work, no DB file (§3 T3)
  T4  MET — re-open preserves opened_at; clear-absent no-op exit 0; full snapshot unchanged (§3 T4)
  T5  MET — open/clear exit 2 under held lock, list works, post-release proceeds (§3 T5)
  T6  MET — no harvest-path edit; taxonomy test pins 11 statuses; needs_harvest unaffected (§3 T6)
  T7  MET — 0.9.0-tomb1; all 15 forced pins listed below; no live14 assertion literals remain (§4.4)
  T8  MET — single README block (:92-108), no other README change
  T9  MET — tests/test_request_tombstone.py 33 tests; falsification 32 failed/1 passed at 1433e05 for the right reasons (§6)
  T10 MET — 990 prior unweakened + 33 new; pyflakes 0; sentinel 0/13 exit 0; tree_audit PASS; CR=0 (§2, §4.1)
FILES_CHANGED:
  - gemma_dataset_harvester.py — v11 table+comment, version bump, TOMB-1 helper block (validator + open/clear/list), 3 argparse levers, pre-work id validation, recovery-block extension, read-only list branch, run() docstring
  - README.md — one Request-tombstones block (3 levers)
  - tests/test_request_tombstone.py — NEW, 33 tests
  - tests/test_remediation_r6.py, test_remediation_r16.py, test_duplicate_report.py, test_defer_source.py, test_exclusion_durability.py, test_retire_source.py, test_remediation_near2.py, test_remediation_r13.py, test_remediation_r15.py — forced pins ONLY
  - qa_qc/reports/TOMB-1_iter1_coder.md — NEW (this report)
FORCED_PINS:
  - tests/test_remediation_r6.py:434 — "0.9.0-live14" -> "0.9.0-tomb1"
  - tests/test_remediation_r16.py:1087 — "0.9.0-live14" -> "0.9.0-tomb1"
  - tests/test_duplicate_report.py:185 — "0.9.0-live14" -> "0.9.0-tomb1" (not in handoff known list; grep)
  - tests/test_defer_source.py:320 — "0.9.0-live14" -> "0.9.0-tomb1" (not in handoff known list; grep)
  - tests/test_exclusion_durability.py:567 — "0.9.0-live14" -> "0.9.0-tomb1"
  - tests/test_exclusion_durability.py:568 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_exclusion_durability.py:570 — user_version == 10 -> == 11
  - tests/test_retire_source.py:494 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_remediation_near2.py:223 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_remediation_near2.py:226 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_remediation_r13.py:878 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_defer_source.py:478 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_defer_source.py:483 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_defer_source.py:510 — SCHEMA_VERSION == 10 -> == 11
  - tests/test_remediation_r15.py:1409-1412 — migration table-set pin += "request_tombstones" (forced set-pin, see open flag 1)
TESTS_ADDED: 33  # tests/test_request_tombstone.py (20 functions; malformed-id fn parametrized x13)
APPROACH:
  CA CONTRACT §9a maps the harvester's whole request knowledge onto one additive
  table, so T1 is the storage-layer enforcement of the ownership rule and the
  test suite pins its exact two-column surface. The levers reuse the R-16
  machinery verbatim: open/clear join the lock-guarded recovery block (mode
  "recovery", RUN_EXIT_LOCKED semantics identical to --recover), list is a
  standalone read-only branch that skips the lock, and id validation rides the
  established pre-work ValueError window so malformed ids never reach disk.
  Idempotency is INSERT-after-SELECT (opened_at never rewritten) and rowcount-
  checked DELETE. The harvest path is untouched by construction: the diff adds
  no read of request_tombstones anywhere outside the three levers.
DEVIATIONS:
  - test_remediation_r15.py table-set pin edit is beyond §4's literal-pin wording — forced by T1 (exact == set of migrated tables); blast radius: that one assertion.
  - Two forced-pin files (test_duplicate_report.py, test_defer_source.py) were not in §4's known list — §4 pre-authorized grepping for others; listed above.
RISKS_FOR_AUDITOR:
  - The r15 set-pin edit (§8 flag 1) — confirm the carve-out covers it.
  - --list-requests opens the state DB without the run lock (T5-mandated); the v11 additive migration runs on that open — verify acceptability.
  - Substring-pinned log wording rather than full-line pins.
UNVERIFIED:
  - --list-requests against a genuinely concurrent SQLite writer (live harvest mid-transaction) — ASSERTED safe by module precedent, not exercised (only a held lock FILE is).
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
git status --porcelain
git diff --stat 1433e05
```

Expected: **1023 passed, 1 skipped** (990 prior unweakened + 33 new); pyflakes 0;
sentinel 0/13 exit 0; default 0/13 exit 1; help lists the three levers; scope =
the declared set (the `handoffs/TOMB-1_coder_handoff.md` diff is the architect's
issue commit). CR = 0 in every new/modified file; `qa_qc/tree_audit.py` PASS.

**Architect-observed at dispatch (compare, do not trust):** 1023 passed / 1
skipped (166 s); pyflakes 0; sentinel 0/13 exit 0; help lists all three levers;
scope matches (11 modified + 2 new); all nine test-file diffs are literal-only
pin substitutions plus the r15 set addition; module diff reviewed in full —
two-column CREATE, pre-work validator, idempotent open/clear, read-only list
outside the lock, write levers inside the recovery block, no `request_tombstones`
reference anywhere in the harvest path; CR = 0 in the four key files; README
block minimal; CA repo untouched.

---

## 5. Firsthand requirements (do not trust the coder)

1. **T1 storage surface:** PRAGMA table_info on a fresh DB — exactly
   `request_id TEXT PRIMARY KEY` + `opened_at TEXT NOT NULL`, nothing else;
   SCHEMA_VERSION 11; user_version 11. Migration on a POPULATED v10 fixture
   (build one with real state rows/ledgers via the module's own API or a tmp
   harvest): every pre-existing table/row byte-preserved; only user_version +
   the new empty table change. Re-open the migrated DB — idempotent.
2. **T2/T3 CLI:** all three levers in --help; run the real CLI end-to-end on a
   tmp DB (open → list → clear → list empty); ≥5 malformed id shapes rejected
   with non-zero exit and NO DB file created (check the tmp dir).
3. **T4 idempotency:** re-open preserves the original opened_at (read the row);
   clear-absent exit 0 with the no-op message; snapshot ALL other tables before/
   after open+clear — byte-identical (dataset state, ledgers, cache, canonical
   owners, content index).
4. **T5 lock matrix:** held lock file → open/clear exit 2 with the locked
   message, nothing written; list works under the held lock; post-release both
   proceed. Use the module's own lock helpers or a real second instance.
5. **T6 no coupling:** grep the module — `request_tombstones` appears only in
   comments, the CREATE, and the lever functions; the frozen 11-status taxonomy
   test passes; a full harvest run (the suite's existing end-to-end tests)
   behaves identically.
6. **Concurrent-writer probe (architect referral):** with a second connection
   holding an OPEN WRITE TRANSACTION on a pre-v11 tmp DB, run `--list-requests`
   (subprocess). Record the exact behavior: clean read / busy-timeout /
   clean error is acceptable (report which); corruption, hang, or a torn
   migration is a FAIL. Also run it against an already-v11 DB under the same
   held transaction (no migration needed — must read clean).
7. **T9 falsification:** worktree at `1433e05` (never git stash), copy the new
   test file, run: expect 32 failed / 1 passed — the pass must be
   `test_frozen_status_taxonomy_gains_nothing` (the deliberate T6 no-change
   guard); failures for the right reasons (unrecognized argument / no such
   table / pin mismatches). Remove the worktree.
8. **Forced pins:** every one of the 15 listed pins is a literal-only change
   (diff each); no other existing-test edit anywhere; the r15 edit is exactly
   the set element + comment.
9. **T8 README:** the block is truthful against the shipped behavior (pattern,
   idempotency, lock semantics, two columns); no other README change.
10. **Truthfulness sweep:** read the ENTIRE module diff and the new test file.
    Every comment/docstring/help sentence matches behavior (the repo rejects
    false canonical prose); no probe-specific special-casing; no swallowed
    exceptions; logging style (no print()).

---

## 6. Verdict rules

FAIL if any battery item fails, any T criterion is unmet, any existing test was
weakened beyond the adjudicated forced pins, scope drift, a false doc/help
sentence, EOL broken, the concurrent-writer probe shows corruption/hang, or the
report overclaims. PASS only when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/TOMB-1_iter1_qa.md` (skeleton: `handoffs/README.md` §7.6);
end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 1433e05
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  T1 .. T10         MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..10>    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - r15 set-pin deviation   ACCEPT | REQUIRE-CHANGE — <ruling>
  - concurrent-writer probe ACCEPT | REQUIRE-CHANGE — <observed behavior>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason; FAIL requires numbered FAILURES
with evidence and an acceptance-testable required change.
