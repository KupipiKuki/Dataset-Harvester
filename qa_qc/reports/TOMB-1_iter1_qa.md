# TOMB-1 iteration 1 — QAQC report

## 1. Header

- Task: **TOMB-1 — request tombstone** (open-request ids; CA CONTRACT §9a)
- Role: **QAQC**, iteration 1 (independent verifier; coder = Qwen3.8 Flash, QAQC = MiniMax M3.1 Flash)
- Mode: A (repo access) — evidence only under `qa_qc/reports/`, no commits, no source/test/probe/config edits
- Base commit (contract): `1433e05`; HEAD at return: `5e005ae` (the two handoff-issue commits on top of the base: `2294219`, `5e005ae` — both touch only `handoffs/`)
- Date: 2026-12-11/12 (session crosses UTC midnight)
- Tree at return: **11 tracked modified** (module, README, 9 forced-pin test files) + **2 task-untracked** (`tests/test_request_tombstone.py`, `qa_qc/reports/TOMB-1_iter1_coder.md`) + QAQC evidence files under `qa_qc/reports/`
- Fences honoured: the checkout's `harvester_state.db` (mtime 12/02/2026 11:37) and `harvested_datasets/` (newest mtime 12/02/2026 20:19) were **not** written — every probe used tmp copies; the CA repo `C:\Git\Corpus Architect` is untouched (`git status --porcelain` empty, HEAD `e2f2981`).

---

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (full suite)

```
1023 passed, 1 skipped in 180.75s (0:03:00)
```

Collected counts (own run): 1024 collected at HEAD; 33 in `tests/test_request_tombstone.py`; **991 = 990 prior passed + 1 pre-existing skipped** (the skip is `tests/test_remediation_r15.py:402` `pytest.importorskip("dataset_freshness_auditor")` — an untouched line of that file). 991 + 33 = 1024. Matches the coder's and the architect's figures.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
pyflakes exit: 0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed` (sentinel)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
sentinel exit: 0
```

### 2.4 `python qa_qc/probe_findings.py` (default; per-line judgement, not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
default exit: 1
```
All 13 lines INFO (identical to the baseline shape).

### 2.5 `python gemma_dataset_harvester.py --help`

```
help exit: 0
  --open-request REQUEST_ID
  --clear-request REQUEST_ID
  --list-requests
```
(All three levers present in the usage block and in the option list.)

### 2.6 `git status --porcelain` / `git diff --stat 1433e05`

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
?? qa_qc/reports/TOMB-1_iter1_coder.md
?? tests/test_request_tombstone.py
 (+ QAQC evidence files under qa_qc/reports/)

 README.md                          |  17 ++
 gemma_dataset_harvester.py         | 236 +++++++++++++++++-
 handoffs/TOMB-1_coder_handoff.md   | 223 +++++++++++++++++
 handoffs/TOMB-1_qaqc_handoff.md    | 484 +++++++++++++++++++++++++++++++++++++
 tests/test_defer_source.py         |   8 +-
 tests/test_duplicate_report.py     |   2 +-
 tests/test_exclusion_durability.py |   6 +-
 tests/test_remediation_near2.py    |   4 +-
 tests/test_remediation_r13.py      |   2 +-
 tests/test_remediation_r15.py      |   4 +-
 tests/test_remediation_r16.py      |   2 +-
 tests/test_remediation_r6.py       |   2 +-
 tests/test_retire_source.py        |   2 +-
 13 files changed, 973 insertions(+), 19 deletions(-)
```

### 2.7 `python qa_qc/tree_audit.py --expect "<11 tracked>" --allow-untracked "tests/test_request_tombstone.py,qa_qc/reports/"`

```
[1] SCOPE           tracked modified : 11 (expected 11)   scope: PASS
                    untracked        : 20 (all allowed)    untracked: PASS
[2] BYTE-IDENTITY   checked 716 tracked file(s); the only changes are the 11 declared file(s)  PASS
[3] EOL             checked 20 text file(s), 11 binary skipped    eol: PASS
=== VERDICT ===  TREE AUDIT: PASS      exit: 0
```

### 2.8 CR byte-scan of every new/modified task file

```
CR=0  README.md (8229 b)          CR=0  tests/test_remediation_near2.py
CR=0  gemma_dataset_harvester.py  CR=0  tests/test_remediation_r13.py
CR=0  tests/test_defer_source.py  CR=0  tests/test_remediation_r15.py
CR=0  tests/test_duplicate_report.py  CR=0  tests/test_remediation_r16.py
CR=0  tests/test_exclusion_durability.py  CR=0  tests/test_remediation_r6.py
CR=0  tests/test_retire_source.py CR=0  tests/test_request_tombstone.py
CR=0  qa_qc/reports/TOMB-1_iter1_coder.md
```
(EOL byte-scan independent of `tree_audit`; CR = 0 everywhere, LF only.)

---

## 3. Per-criterion table

| # | Verdict | Evidence (firsthand) |
|---|---------|----------------------|
| **T1** | **MET** | Fresh DB: `PRAGMA table_info(request_tombstones)` == `[(0,'request_id','TEXT',0,None,1),(1,'opened_at','TEXT',1,None,0)]` — exactly two columns; DDL == `CREATE TABLE request_tombstones ( request_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL )`; `user_version` 11; `SCHEMA_VERSION` 11. Migration on a **genuine v10 fixture built by the BASE-commit module** (`git show 1433e05:gemma_dataset_harvester.py`, `SCHEMA_VERSION = 10`, `HARVESTER_VERSION = 0.9.0-live14`) with 9 populated tables (2 harvested_datasets rows, content_index, content_category, harvest_meta, license_decisions, split_role_decisions, retired_sources, deferred_sources): after open → `user_version` 10→11, table set delta == `{request_tombstones}`, new table rows `[]`, **every pre-existing table + row byte-preserved**; re-open → snapshot identical (idempotent). |
| **T2** | **MET** | `--open-request REQUEST_ID`, `--clear-request REQUEST_ID`, `--list-requests` in `run()`'s argparse (module :11616-11648) and in `--help`; real-CLI end-to-end on a tmp DB: open rc 0 → list rc 0 (`OPEN REQUESTS (2):` + `REQUEST <id> opened_at=…` sorted) → clear rc 0 (`tombstone removed`) → list rc 0 (`OPEN REQUESTS (1):`). Exit-code semantics identical to `--recover` (0 / 1 / 2 = `RUN_EXIT_LOCKED`). |
| **T3** | **MET** | `_REQUEST_ID_PATTERN = r"^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"` (module :9253) is byte-identical to `C:\Git\Corpus Architect\schemas\harvest_request.schema.json:12`. Validation runs at module :11887-11890 — inside the pre-work window **before** the config read (:11904), before the lock path (:11928) and before any DB open. 10 malformed shapes exercised through the real CLI: every one → rc 1, `ValueError: --open-request: "…" is not a valid request id - expected the Corpus Architect pattern …`, **no DB file and no lock file created** (tmp dir contained only the config). Same for `--clear-request`. |
| **T4** | **MET** | Re-open preserves `opened_at` byte-exact (`2026-12-12T03:12:10.729073+00:00` before and after, message `already open … opening is idempotent`); clear-absent → rc 0 with `no open tombstone found (nothing to do - clearing is idempotent)`; **every other table byte-identical** before/after open+list+clear on a fully seeded DB (9 tables) and the on-disk views/staging (`train.jsonl`, `eval.jsonl`, `staging/x.jsonl`) byte-identical, no new files in the output dir. `opened_at` is UTC ISO-8601 (`datetime.now(timezone.utc).isoformat()` → `+00:00` offset, asserted `utcoffset() == timedelta(0)`). |
| **T5** | **MET** | Real lock-holder subprocess (`gh._acquire_run_lock(path,'harvest')`, pid 27452): `--open-request` → **rc 2** + `another harvester run holds the lock (mode harvest, pid 27452, …) This instance exits without doing any work.`, **0 tombstone rows written**; `--clear-request` → rc 2, nothing removed; `--list-requests` → **rc 0 under the held lock** (`No open request tombstones …`) and the lock file content unchanged; after the holder released → `--open-request` rc 0 (row present), `--clear-request` rc 0 (row gone). |
| **T6** | **MET** | `git grep -n request_tombstones gemma_dataset_harvester.py` → 11 hits: 4 comment lines, the `CREATE TABLE` (:1357), the 4 lever statements (:9285, :9296, :9312, :9332), the helper def (:9328) and its one call site (:11947). **No occurrence in the harvest path** (`harvest_category`, discovery, statuses, compaction, export gate untouched by the diff). Frozen taxonomy unchanged: `TERMINAL_STATUSES` 6, `ZERO_YIELD_STATUSES` 2, `TRANSIENT_ERROR_STATUSES` 2, `len(_KNOWN_STATUS_CODES) == 11`; `needs_harvest` verdict unchanged by an open tombstone. The full module diff (236 lines) adds no code to any harvest-path function. |
| **T7** | **MET** | `HARVESTER_VERSION = "0.9.0-tomb1"` (module :910) with a TOMB-1 history entry; `SCHEMA_VERSION = 11`. All **15** enumerated pins diffed one by one — every one is a bare literal substitution (or, for r15, the exact set element + comment); **no other existing-test edit anywhere** (`git diff --name-only 1433e05 -- tests/` == exactly the 9 declared files; `git grep "SCHEMA_VERSION == 10"`, `"user_version == 10"`, `"user_version = 10"` in `tests/` → 0 hits). Remaining `live14` hits in `tests/`: 3 prose mentions (see F1 / FLAG-3). |
| **T8** | **MET** | README: exactly one added block (17 lines, :92-108) — "Request tombstones (CA CONTRACT §9a)" — with the three commands and the truth-bearing notes. Every claim verified against behaviour: two columns (T1), `REQ-YYYY-MM-DD-NNN` id + UTC `opened_at` (T1/T3), idempotent open/clear (T4), "malformed ids rejected before any DB work" (T3), "lock-guarded like `--recover`" (T5), "never touch dataset state, staging, the ledgers or the views" (T4), "`--list-requests` … works under a held lock" (T5). No other README hunk. |
| **T9** | **MET** | `tests/test_request_tombstone.py`: **33 tests** (21 functions, one parametrized ×13) covering every area T9 lists (fresh-DB migration, populated-v10 before/after compare, exact two-column PRAGMA pin, open/re-open idempotency, malformed-id rejection for open and clear, clear + clear-absent, dataset-state/staging isolation, list populated/empty/sorted, the full lock matrix, real-CLI subprocess e2e, `--help` surface). Falsification at `1433e05`: **32 failed / 1 passed**, the pass = `test_frozen_status_taxonomy_gains_nothing`, failures for the right reasons (§6). 5/5 mutation probes caught (§4.10) → non-vacuous. |
| **T10** | **MET** | §2.1 pytest 1023 passed / 1 skipped (990 prior unweakened + 33 new); §2.2 pyflakes exit 0; §2.3 sentinel 0/13 exit 0; §2.4 default 0/13 exit 1; §2.5 help exit 0; §2.7 `tree_audit` PASS (scope / byte-identity / EOL); §2.8 CR = 0 in every new/modified file. |

---

## 4. Firsthand checks

### 4.1 T1 storage surface — PASS
*Evidence: `_qa_item1.txt`.*

```
SCHEMA_VERSION = 11 | HARVESTER_VERSION = 0.9.0-tomb1
fresh table_info = [(0,'request_id','TEXT',0,None,1),(1,'opened_at','TEXT',1,None,0)]
fresh DDL = CREATE TABLE request_tombstones ( request_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL )
fresh user_version = 11
EXACTLY-TWO-COLUMNS PIN: PASS        user_version == 11: PASS
base module SCHEMA_VERSION = 10 | base HARVESTER_VERSION = 0.9.0-live14
v10 fixture user_version = 10 | row counts = {canonical_owner:0, content_category:1, content_index:1,
  deferred_sources:1, harvest_meta:1, harvested_datasets:2, license_decisions:1, retired_sources:1,
  schema_map_cache:0, split_role_decisions:1}
after migration user_version = 11 | new table rows (must be empty) = []
every pre-existing table+row byte-preserved: PASS
only the new table added: PASS      only user_version changed (10 -> 11): PASS
re-open idempotent (snapshot identical): PASS
```
The v10 fixture was built with the **base-commit module itself** (not by hand-stamping a v11 DB), so the migration is exercised against a real pre-TOMB-1 database.

### 4.2 T2/T3 real CLI end-to-end + malformed ids — PASS
*Evidence: `_qa_item2.txt`.*

```
open  rc=0 | OPEN-REQUEST REQ-2026-12-11-001: recorded open-request tombstone (opened_at=2026-12-12T03:10:52.522193+00:00) …
open2 rc=0 | list rc=0 | OPEN REQUESTS (2): REQUEST REQ-2026-12-11-001 … / REQUEST REQ-2026-12-11-002 …
clear rc=0 | CLEAR-REQUEST REQ-2026-12-11-001: tombstone removed …
list2 rc=0 | OPEN REQUESTS (1): …

malformed (10 shapes, fresh tmp dir each):
  ''                      rc=1 db_created=False lock_created=False dir=['cfg_bad.yaml']
  'REQ-2026-12-11-1'      rc=1 db_created=False lock_created=False
  'REQ-2026-12-11-0011'   rc=1 db_created=False lock_created=False
  'req-2026-12-11-001'    rc=1 db_created=False lock_created=False
  'REQ-2026/12/11-001'    rc=1 db_created=False lock_created=False
  'REQ-2026-12-11-00A'   rc=1 db_created=False lock_created=False
  ' REQ-2026-12-11-001'   rc=1 db_created=False lock_created=False
  'REQ-2026-12-11-001 '   rc=1 db_created=False lock_created=False
  'REQ-2026-12-11-001\r\n' rc=1 db_created=False lock_created=False
```
(10th shape, `'REQ-2026-12-11-001\n'`, is ACCEPTED — see FLAG-1: the CA's own `jsonschema` validator accepts it too, because both use Python `re` semantics, so this is faithful mirroring, not a divergence.)

No DB file and no lock file are created by any rejected id (tmp dir holds only the config). The rejection is a single bounded `ValueError` line, surfaced through the module's existing pre-work `ValueError` window (same precedent as `--workers`/`--timeout`/unknown `--category`).

### 4.3 T4 idempotency + isolation — PASS
*Evidence: `_qa_item3.txt`, `_qa_item10.txt`.*

```
first open rc=0 rows=[('REQ-2026-12-11-001','2026-12-12T03:12:10.729073+00:00')]
re-open  rc=0 rows=[('REQ-2026-12-11-001','2026-12-12T03:12:10.729073+00:00')]
opened_at preserved byte-exact: PASS   re-open message says idempotent: PASS   single row: PASS
clear-absent rc=0 msg-has-noop=True msg-has-nothing-to-do=True
clear rc=0 msg-has-removed=True
ALL other tables byte-identical before/after open+list+clear: PASS   table set delta: set()
on-disk views/staging bytes identical: PASS   no extra files created in the output dir: PASS
```

### 4.4 T5 lock matrix — PASS
*Evidence: `_qa_item4.txt`.* Real lock-holder subprocess (module's own `_acquire_run_lock`/`_release_run_lock`), not a synthetic lock file:

```
holder says: HELD
lock file exists: True | content: {"pid": 27452, "started_at": "…", "mode": "harvest"}
open under held lock  rc=2 | another harvester run holds the lock (mode harvest, pid 27452, …) This instance exits without doing any work.
  locked message present: True        tombstone rows written: 0 (must be 0)
clear under held lock rc=2
list under held lock  rc=0 | No open request tombstones - the harvester holds no open requests.
holder says: RELEASED  -> after release, lock file present: False
open after release rc=0 -> tombstone rows now: [('REQ-2026-12-11-001',)]
clear after release rc=0 -> tombstone rows now: []
```

### 4.5 T6 no coupling — PASS
*Evidence: `_qa_item5.txt`.* `request_tombstones` appears in the module **only** in comments, the `CREATE TABLE`, the three lever statements and their helper/call site — never in the harvest path. Taxonomy: `TERMINAL` 6 / `ZERO_YIELD` 2 / `TRANSIENT` 2 / `len(_KNOWN_STATUS_CODES) == 11`.

### 4.6 CONCURRENT-WRITER PROBE (architect referral) — PASS / ACCEPT
*Evidence: `_qa_item6.txt`, `_qa_item6b.txt`.* A second connection holds an **open WRITE transaction** (`BEGIN IMMEDIATE` + `INSERT`) on the state DB while `--list-requests` runs as a subprocess.

```
--- PRE-V11 DB (user_version=10) | lever --list-requests ---
  rc=1 elapsed=9.2s
  stderr last 3 lines:  ) | ^ | sqlite3.OperationalError: database is locked
  after: user_version=10 tombstone_cols=0 integrity=ok
  corruption: no | torn migration: no
--- PRE-V11 DB (user_version=10) | lever --list-deadletters (PRE-EXISTING lever) ---
  rc=1 elapsed=9.2s
  stderr last 3 lines:  ) | ^ | sqlite3.OperationalError: database is locked
  after: user_version=10 tombstone_cols=0 integrity=ok
  corruption: no | torn migration: no
--- ALREADY-V11 DB (user_version=11) | lever --list-requests ---
  rc=0 elapsed=2.8s
  stdout: No open request tombstones - the harvester holds no open requests.   stderr: <empty>
  after: user_version=11 tombstone_cols=2 integrity=ok
--- ALREADY-V11 DB (user_version=11) | lever --list-deadletters (PRE-EXISTING lever) ---
  rc=0 elapsed=2.7s
  stdout: No dead-letter/blocked rows in the state DB.                        stderr: <empty>
```

**Observed behaviour classification: busy-timeout error (bounded, ~9 s = 2 × the 5 s sqlite3 default busy timeout) on a PRE-v11 DB; clean read (rc 0) on an ALREADY-v11 DB.** No corruption (`PRAGMA integrity_check = ok`), no hang, **no torn migration** (`user_version` stayed 10 and no half-created table; and the "table committed but version bump lost" window self-heals — see §4.10(a)).

Decisive precedent: the module's **pre-existing** read-only inventory lever `--list-deadletters` behaves **identically** in the same probe (same rc, same message, same elapsed time). The behaviour is the module's established "opening the state DB runs the additive migration" semantics, not a TOMB-1 regression. ⇒ **ACCEPT**.

### 4.7 T9 falsification at `1433e05` — PASS
*Evidence: `_qa_falsify_out.txt`.* `git worktree add <tmp>\tomb1-base-qaqc 1433e05` (no `git stash` anywhere), the new test file copied in, then:

```
32 failed, 1 passed in 25.40s
tests/test_request_tombstone.py::test_frozen_status_taxonomy_gains_nothing PASSED [ 96%]
```
The single pass is the deliberate T6 no-change guard. Right-reason failures (verbatim excerpts):

```
E  AssertionError: assert '--open-request REQUEST_ID' in 'usage: python.exe -m pytest [-h] …'
E  AssertionError: assert '0.9.0-live14' == '0.9.0-tomb1'
E  AssertionError: assert 'request_tombstones' in {'canonical_owner', 'content_category', …}
E  AssertionError: assert [] == [('request_id','TEXT',0,1),('opened_at','TEXT',1,0)]
E  sqlite3.OperationalError: no such table: request_tombstones
E  SystemExit: 2 — python.exe -m pytest: error: unrecognized arguments: --open-request REQ-2026-12-11-001
```
Worktree removed afterwards (`git worktree list` no longer lists it; the directory is gone).

### 4.8 Forced pins — PASS (15/15 literal-only, no other existing-test edit)
*Evidence: `_qa_item8.txt`.* Every changed line of the 9 test files is a bare literal substitution:

| file | pin |
|---|---|
| `tests/test_defer_source.py` | `"0.9.0-live14" → "0.9.0-tomb1"` (×1), `SCHEMA_VERSION == 10 → == 11` (×3) |
| `tests/test_duplicate_report.py` | `"0.9.0-live14" → "0.9.0-tomb1"` (×1) |
| `tests/test_exclusion_durability.py` | `"0.9.0-live14" → "0.9.0-tomb1"`, `SCHEMA_VERSION == 10 → == 11`, `user_version == 10 → == 11` |
| `tests/test_remediation_near2.py` | `SCHEMA_VERSION == 10 → == 11` (×2) |
| `tests/test_remediation_r13.py` | `SCHEMA_VERSION == 10 → == 11` |
| `tests/test_remediation_r15.py` | migration table-set pin `+= "request_tombstones"` + 2 comment tokens (no other change) |
| `tests/test_remediation_r16.py` | `"0.9.0-live14" → "0.9.0-tomb1"` |
| `tests/test_remediation_r6.py` | `"0.9.0-live14" → "0.9.0-tomb1"` |
| `tests/test_retire_source.py` | `SCHEMA_VERSION == 10 → == 11` |

15 pins in total — identical to the coder's enumerated list. `git diff --name-only 1433e05 -- tests/` returns exactly those 9 files.

### 4.9 README truthfulness — PASS
*Evidence: `_qa_item9.txt`.* One hunk only (17 added lines). Every claim cross-checked against the observed behaviour (see T8). No other README change.

### 4.10 Truthfulness sweep of the module diff + the new test file — PASS
*Evidence: `_qa_item10.txt`.*

Module diff (232 added lines), mechanically scanned:
`print(` → **none**; `except` → **none** (no swallowed exception); `TODO/FIXME/XXX/HACK` → none; `assert` → none; references to `probe_findings` / `pytest` / `qa_qc` / `test_` → **none** (no probe-specific special-casing); `sys.exit`/`os._exit` → none. Every added comment/docstring/help sentence matches the observed behaviour (schema-v11 comment, two-column rationale, version-history entry, TOMB-1 helper block, the three argparse help texts, the pre-work validation comment, the recovery-block comment, the read-only list comment, the `run()` docstring paragraph).

New test file: `print()` → none; `except` blocks → none; skip/xfail markers → none; references to `qa_qc/` or the probe machinery → none; imports limited to stdlib + `pytest` + the module.

Supplementary probes:
* (a) **torn-migration window convergence** — a DB with the tombstone table present but `user_version = 10` converges on the next open to `user_version = 11` with an empty table. PASS.
* (d) **non-vacuity mutations** (run on COPIES under tmp; the checkout untouched) — all **CAUGHT** by the new suite:
  * M1 three-column tombstone (adds an `outcome` column) → **2 failed**
  * M2 re-open overwrites `opened_at` → **1 failed**
  * M3 clear is not a 0-row no-op → **1 failed**
  * M4 open/clear bypass the run lock → **9 failed**
  * M5 id validation removed → **15 failed**

---

## 5. Scope / byte-identity / EOL / coverage

- **Scope:** 11 tracked modified (module, README, 9 test files) + 2 task-untracked (new test file, coder report) — exactly the declared set. `tree_audit` [1] PASS; the two handoff commits on top of the base touch only `handoffs/`.
- **Byte-identity:** `tree_audit` [2] PASS over **716 tracked files** — the only content changes are the 11 declared files. Fences verified unchanged: `qa_qc/probe_findings.py`, `categories.yaml`, `configs/`, `qa_qc/cycle_log.md`, `.github/`, `pyproject.toml`, `requirements.txt`, and the CA repo (`git status --porcelain` empty).
- **EOL:** CR = 0 in every new/modified file (§2.8) and `tree_audit` [3] PASS.
- **Coverage:** N/A (no coverage gate in the contract); the new suite's non-vacuity is demonstrated by 5/5 caught mutations instead.

---

## 6. Falsification results

| check | expected | observed |
|---|---|---|
| worktree at `1433e05` + new test file | 32 failed / 1 passed | **32 failed, 1 passed** ✔ |
| the single pass | `test_frozen_status_taxonomy_gains_nothing` | `test_frozen_status_taxonomy_gains_nothing PASSED` ✔ |
| failure reasons | flags/table/pin absent | `unrecognized arguments: --open-request`, `no such table: request_tombstones`, `assert [] == [two-column pin]`, `'0.9.0-live14' == '0.9.0-tomb1'` ✔ |
| hygiene | no `git stash`; worktree removed | no stash used; `git worktree list` clean ✔ |

---

## 7. Failures

**F1 — two present-tense version/schema sentences in existing test files are now false, and the repo's own history shows these exact lines are updated at every version bump.**

*Evidence.*

1. `tests/test_exclusion_durability.py:562-566` — the docstring of the pin test, directly above the assertions this task changed:
   ```
   def test_hardening_version_and_schema_pins(tmp_path):
       """Criterion 7: HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION
       stays 10 (HARDEN-1/2 add no table — HARDEN-1 reads the two v9/v10
       ledgers, HARDEN-2 reorders the deferral writes and recovers the
       deferred_sources row from orphan provenance)."""
       assert gh.HARVESTER_VERSION == "0.9.0-tomb1"      # :567
       assert gh.SCHEMA_VERSION == 11                   # :568
   ```
   The docstring says *live14* and *stays 10*; the body pins *tomb1* and *11*. Self-contradictory.

2. `tests/test_defer_source.py:30-31` — the file's own coverage list:
   ```
   9. SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here (the version
      literal moves with every bump; schema stays 10 through HARDEN-1/2).
   ```
   The pins in that file are now `HARVESTER_VERSION == "0.9.0-tomb1"` (:320) and `SCHEMA_VERSION == 11` (:478, :483, :510). The sentence names a schema number that the file no longer pins, and the parenthetical states the version literal "moves with every bump" — i.e. the line is meant to track the bump.

3. The repo's own practice at three consecutive prior bumps (`git show <commit>:<file>`):
   * `7820d11` (DEFER-UNVERIFIED-1, schema 9→10, live12) → `test_defer_source.py:30` = "SCHEMA_VERSION **10** / HARVESTER_VERSION **live12** pins here" (schema number moved with the bump);
   * `12b5e5d` (HARDEN-1, live13) → `test_defer_source.py:30` = "…**live13** pins here", `test_exclusion_durability.py:563` = "HARVESTER_VERSION is the **live13** marker";
   * `3bec7b6` (HARDEN-2, live14) → both lines moved to **live14**; the HARDEN-2 auditor's own evidence line reads `git grep live13: history prose only (module :848,:8346; r16:1079)` — i.e. at that bump the two test docstrings were **not** left stale; only the module history comments and the r16 version map were.

   The coder's report §4.4 / §8-flag-4 classifies all three remaining `live14` hits as "historical docstring/comment mentions … same precedent as HARDEN-2's audit ('historical prose')". That precedent covers `tests/test_remediation_r16.py:1082` (a version map — genuine history), but for `defer_source:30` and `exclusion_durability:563` the cited precedent shows the opposite: HARDEN-2 itself moved them. The report therefore overclaims the precedent for 2 of the 3 hits.

*Impact.* No functional impact and no battery impact (the suite is green), but two shipped sentences in the repository are now false, they contradict the assertions immediately below them, and they contradict the convention the repo has followed at every prior bump. The repo's standing rule is that canonical doc/comment sentences must be true.

*Required change (acceptance-testable).* Update exactly the two stale sentences to the current constants, with the architect's explicit §4 carve-out extension (the same reasoning already applied to the adjudicated `tests/test_remediation_r15.py` set-pin edit — a §4 wording gap forced by the version bump):
* `tests/test_defer_source.py:30-31` → name `SCHEMA_VERSION 11` / `HARVESTER_VERSION tomb1` (keep the "the version literal moves with every bump" clause; the "schema stays 10 through HARDEN-1/2" clause must be reworded, e.g. "the schema moved 10 → 11 at TOMB-1");
* `tests/test_exclusion_durability.py:563-566` → "HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is 11 (TOMB-1 adds the `request_tombstones` table; HARDEN-1/2 added no table — …)".
* **Acceptance test:** after the change, `git grep -n "live14" tests/` must return **only** the r16 version-map sentence (`tests/test_remediation_r16.py:1082`), and no present-tense sentence anywhere in `tests/` may name a version/schema value different from the constant it documents; `python -m pytest tests -q` must stay at 1023 passed / 1 skipped; `qa_qc/tree_audit.py` must stay PASS (the two files are already inside the declared modified set, so scope is unchanged); CR = 0 in both files.

---

## 8. Open flags for the next role (auditor) — non-blocking

- **FLAG-1 — trailing-newline request id is accepted.** `_validate_request_id` uses `re.match` with a `$`-anchored pattern; Python's `$` matches before a final newline, so `REQ-2026-12-11-001\n` is accepted and stored (observed: rc 0, DB created, row written). **The CA's own validator accepts it identically** (`jsonschema` 4.26.0 → Python `re.search` on the same pattern; `Draft202012Validator` reports no `request_id` error for that value), so the harvester mirrors the CA's semantics exactly — no divergence, T3 satisfied as written. If the owner wants strict ECMA-262 semantics, the one-line change is `fullmatch`/`\Z` plus a CA-side change. *Not a failure; decide owner-side.*
- **FLAG-2 — `--list-requests` "read-only" wording vs the pre-v11 migration.** On a pre-v11 database the lever's `HarvesterStateDB` open performs the additive v11 migration (a write). The module comment at :11937-11943 discloses this explicitly; the README/help wording ("read-only inventory") mirrors the module's pre-existing `--list-deadletters` lever, which has the identical property. Under the concurrent-writer probe both levers fail/succeed identically (§4.6). *Not a failure; consistent with precedent.*
- **FLAG-3 — `tests/test_remediation_r16.py:1072-1086` version map does not list `tomb1`.** It is genuine history prose (a `liveNN` → task map) and the HARDEN-2 auditor explicitly blessed leaving `r16:1079` as history. The map is now incomplete (the current marker is `0.9.0-tomb1`, not a `liveNN`), and the module's own version-history comment *was* extended with the TOMB-1 entry. *Non-blocking; consider appending a `tomb1 = TOMB-1 …` entry for completeness.*
- **FLAG-4 — the malformed-id failure surfaces as a Python traceback** (exit 1, single bounded `ValueError` line at the end of stderr). This is the module's established pre-work `ValueError` window (same as `--workers`, `--timeout`, unknown `--category`), not a new behaviour. *Non-blocking; consistent with precedent.*
- **FLAG-5 — coder report nit:** the report says "20 functions; malformed-id fn parametrized ×13" — the file has **21** functions (20 single + 1 ×13 = 33 tests). The headline count 33 and the falsification result are correct; only the function tally is off by one. *Not a failure.*
- **FLAG-6 — the r15 set-pin deviation** (adjudicated ACCEPT by the architect) was independently re-verified by me: `git diff -U0` on `tests/test_remediation_r15.py` shows exactly the `"request_tombstones",` element plus the two comment tokens and nothing else; the pin is an exact `==` set of the tables a v4→current migration creates, so T1 forces the edit. My disposition is **ACCEPT** (see §9).

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 1433e05
HEAD_AT_RETURN: 5e005ae
TREE_AT_RETURN: 11 modified, 2 task-untracked (+ QAQC evidence under qa_qc/reports/)
REPORT_PATH: qa_qc/reports/TOMB-1_iter1_qa.md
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
  T1  MET — two-column request_tombstones + SCHEMA_VERSION 11; genuine v10 fixture (built by the base module) migrates with every table/row byte-preserved; re-open idempotent (§4.1)
  T2  MET — three levers in run()'s argparse + --help; real-CLI open→list→clear→list all rc 0 (§4.2)
  T3  MET — CA pattern byte-identical; validation in the pre-work window (before config read/lock/DB); 10 malformed shapes rc 1 with NO db/lock file (§4.2)
  T4  MET — opened_at preserved byte-exact; clear-absent rc 0 no-op; all other tables + on-disk views/staging byte-identical (§4.3)
  T5  MET — real lock holder: open/clear rc 2 with nothing written, list rc 0 under the lock, both proceed after release (§4.4)
  T6  MET — request_tombstones only in comments/CREATE/3 levers; 11-status taxonomy unchanged; harvest path untouched (§4.5)
  T7  MET — 0.9.0-tomb1; all 15 forced pins literal-only, no other existing-test edit (§4.8)
  T8  MET — one README block (17 lines), every claim verified against observed behaviour (§4.9)
  T9  MET — 33 tests; falsification 32 failed / 1 passed (pass = test_frozen_status_taxonomy_gains_nothing), right reasons; 5/5 mutations caught (§4.7, §4.10)
  T10 MET — 990 prior unweakened + 33 new; pyflakes 0; sentinel 0/13 exit 0; tree_audit PASS; CR=0 (§2)
FIRSTHAND:
  1 T1 storage surface   PASS — PRAGMA exactly 2 cols; base-module v10 fixture migrates byte-preserved; re-open idempotent
  2 T2/T3 CLI            PASS — 3 levers e2e on tmp DB; 10 malformed shapes rc 1, no DB/lock file created
  3 T4 idempotency      PASS — opened_at byte-exact; clear-absent rc 0; all other tables + views/staging byte-identical
  4 T5 lock matrix       PASS — real lock holder: open/clear rc 2 (nothing written), list rc 0, post-release proceeds
  5 T6 no coupling      PASS — 11 module hits, none in the harvest path; taxonomy 6+2+2, len(_KNOWN_STATUS_CODES)=11
  6 concurrent-writer   PASS — PRE-v11: bounded busy-timeout error (rc 1, "database is locked", ~9 s), no corruption/hang/torn migration; ALREADY-v11: clean read rc 0; identical to the pre-existing --list-deadletters lever
  7 T9 falsification     PASS — worktree 1433e05: 32 failed / 1 passed; pass = test_frozen_status_taxonomy_gains_nothing; worktree removed, no stash
  8 forced pins         PASS — 15/15 literal-only (r15 = set element + comment); no other existing-test edit
  9 README truthful     PASS — single 17-line block; every claim matches observed behaviour
  10 truthfulness sweep PASS — no print(), no swallowed exceptions, no probe special-casing; torn-window converges; 5/5 mutations caught
DISPOSITIONS:
  - r15 set-pin deviation   ACCEPT — forced by T1 (exact == set of migrated tables); diff shows only the set element + 2 comment tokens; architect already adjudicated ACCEPT
  - concurrent-writer probe ACCEPT — observed = busy-timeout error on a PRE-v11 DB (rc 1, "database is locked", bounded ~9 s, integrity ok, user_version unchanged, no torn migration) and a CLEAN read (rc 0) on an ALREADY-v11 DB; the module's pre-existing --list-deadletters lever behaves identically under the same held transaction, so this is established state-DB-open semantics, not a TOMB-1 regression
FAILURES:
  1. F1 — tests/test_exclusion_durability.py:563-566 and tests/test_defer_source.py:30-31 carry present-tense version/schema sentences that this bump made false ("HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION stays 10" above assertions now pinning "0.9.0-tomb1"/11; "SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here" while that file now pins 11/tomb1) — evidence: git show 7820d11/12b5e5d/3bec7b6 shows BOTH lines were moved at every prior bump (HARDEN-2 moved them to live14; its auditor's "git grep live13 -> history prose only" covered module:848/:8346 + r16:1079, NOT these two), so the coder's "same precedent as HARDEN-2 ('historical prose')" classification (report §4.4/§8-flag-4) is true only for r16:1082 and overclaims for the other two — required change: reword exactly those two sentences to the current constants (tomb1 / schema 11) under an explicit §4 carve-out extension; acceptance test: `git grep -n "live14" tests/` returns only the r16 version-map sentence, no present-tense sentence in tests/ names a stale version/schema, `python -m pytest tests -q` stays 1023 passed / 1 skipped, tree_audit stays PASS, CR=0
FLAGS_FOR_AUDITOR:
  - Trailing-newline id ("REQ-2026-12-11-001\n") is accepted (Python `$` semantics); the CA's own jsonschema validator accepts it identically, so the harvester mirrors CA semantics — owner decision, not a defect
  - "--list-requests" is called read-only although on a pre-v11 DB it performs the additive migration; disclosed in the module comment and identical to the pre-existing --list-deadletters lever
  - tests/test_remediation_r16.py:1072-1086 version map omits tomb1 (history prose; HARDEN-2 precedent leaves it) — completeness suggestion only
  - Malformed-id failure surfaces as a traceback (exit 1) — the module's established pre-work ValueError window
  - Coder report says "20 functions"; the file has 21 functions (20 single + 1x13 = 33 tests) — the totals are right
UNVERIFIED:
  - Behaviour under a genuine live harvest mid-transaction (the probe holds a SQLite write transaction, which is the worst case the harness can stage) — ASSERTED equivalent by the --list-deadletters precedent, not executed against a live harvest
VERDICT: FAIL
=== END RETURN ===
```
