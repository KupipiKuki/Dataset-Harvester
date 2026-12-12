# TOMB-1 iteration 2 - QAQC report

## 1. Header

- Task: **TOMB-1 - request tombstone** (iteration 2: F1 prose fix only)
- Role: **QAQC**, iteration 2 (independent verifier; coder = Qwen3.8 Flash, QAQC = MiniMax M3.1 Flash)
- Mode: A (repo access) - evidence only under `qa_qc/reports/`, no commits, no source/test/probe/config edits
- Base commit (contract): `5e005ae`; HEAD at return: `5d78312` (the two iteration-2 handoff-issue commits on top of the base: `c7df31f` coder handoff, `5d78312` QAQC handoff - both touch only `handoffs/`)
- Date: 2026-12-11/12 (session crosses UTC midnight)
- Tree at return: **11 tracked modified** (module, README, 9 forced-pin test files) + **31 untracked** (iteration-1/2 evidence under `qa_qc/reports/`, the new `tests/test_request_tombstone.py`, and this iteration's QAQC evidence files)
- Fences honoured: the checkout's `harvester_state.db` (mtime **12/02/2026 11:37**) and `harvested_datasets/` (newest mtime **12/02/2026 20:19**) were **not** written - every probe used tmp copies; the CA repo `C:\Git\Corpus Architect` is untouched (`git status --porcelain` empty, HEAD `e2f2981`); the falsification worktree was created outside the checkout and **removed** afterwards (`git worktree list` no longer lists it; no `git stash` used anywhere).
- Prior iteration: all ten criteria T1-T10 MET on my iteration-1 firsthand evidence; one **FAIL** (F1 - two present-tense version/schema sentences made false by the bump). This iteration verifies F1's closure per its acceptance test.

---

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (full suite)

```
1023 passed, 1 skipped in 194.17s (0:03:14)
```

`1024 tests collected`. The single skip is pre-existing and untouched:
`SKIPPED [1] tests\test_remediation_r15.py:402: could not import 'dataset_freshness_auditor': No module named 'dataset_freshness_auditor'`.
Identical to iteration 1 (1023/1) and to the architect's dispatch observation.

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

### 2.4 `git grep -n "live14" tests/` (F1 acceptance grep)

```
tests/test_remediation_r16.py:1082:    before dedup/split/presence/view writes; no schema change). live14 =
grep exit: 0
```

**One** hit - the r16 version-map sentence inside `test_harvester_version_bumped` (docstring :1072-1086), which the architect's FLAG-1 ruling keeps. Both F1 prose hits are gone.

### 2.5 `python qa_qc/tree_audit.py --expect "<11 tracked>" --allow-untracked "tests/test_request_tombstone.py,qa_qc/reports/"`

```
=== TREE AUDIT ===
repo: C:\Git\Dataset Harvester

[1] SCOPE
  tracked modified : 11 (expected 11)
  scope: PASS
  untracked        : 23 (all allowed)
  untracked: PASS

[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 718 tracked file(s); the only changes are the 11 declared file(s)
  byte-identity: PASS

[3] EOL (CR = 0 in every modified/untracked text file)
  checked 23 text file(s), 11 binary skipped
  eol: PASS

=== VERDICT ===
TREE AUDIT: PASS
tree_audit exit: 0
```

(Run before this report file existed; re-run after writing it in section 5.3.)

### 2.6 `git status --porcelain`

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
?? qa_qc/reports/... (iteration-1/2 evidence + this report)
?? tests/test_request_tombstone.py
```

11 tracked modified - the same declared iteration-1 set. No new tracked path.

### 2.7 CR byte-scan (independent of `tree_audit`)

```
CR=0 bytes=25452 nonascii=27  tests/test_exclusion_durability.py
CR=0 bytes=68064 nonascii=107 tests/test_defer_source.py
CR=0 bytes=26192 nonascii=58  tests/test_request_tombstone.py
CR=0 bytes=600477 nonascii=2222 gemma_dataset_harvester.py
CR=0 bytes=8229 nonascii=62   README.md
```

LF only in every task file. Em-dash (U+2014) count in `tests/test_exclusion_durability.py` = **9**, unchanged by the reword (the old and new prose blocks each contain exactly one em dash).

### 2.8 `python gemma_dataset_harvester.py --help` (supplementary)

```
[--open-request REQUEST_ID]
[--clear-request REQUEST_ID]
[--list-requests] [--unlock]
--open-request REQUEST_ID
--clear-request REQUEST_ID
--list-requests       TOMB-1 read-only inventory: list the open request
help exit: 0
```

### 2.9 `git diff --stat` (scope)

```
git diff --stat 5e005ae :
 README.md                              |  17 ++
 gemma_dataset_harvester.py             | 236 ++++++++++++++-
 handoffs/TOMB-1_coder_handoff_iter2.md | 118 ++++++++
 handoffs/TOMB-1_qaqc_handoff_iter2.md  | 519 +++++++++++++++++++++++++++++++++
 tests/test_defer_source.py             |  12 +-
 tests/test_duplicate_report.py         |   2 +-
 tests/test_exclusion_durability.py     |  14 +-
 tests/test_remediation_near2.py        |   4 +-
 tests/test_remediation_r13.py          |   2 +-
 tests/test_remediation_r15.py          |   4 +-
 tests/test_remediation_r16.py          |   2 +-
 tests/test_remediation_r6.py           |   2 +-
 tests/test_retire_source.py            |   2 +-
 13 files changed, 909 insertions(+), 25 deletions(-)

git diff --stat HEAD (working tree only, no handoff commits):
 README.md                              |  17 ++
 gemma_dataset_harvester.py             | 236 ++++++++++++++++++++++++++++++++++++-
 tests/test_defer_source.py             |  12 +-
 ... (same 9 test files)
 11 files changed, 272 insertions(+), 25 deletions(-)
```

The only deltas versus my iteration-1 record (iter-1 report section 2.6: `defer_source 8 +-`, `exclusion_durability 6 +-`, module `236 +-`, README `17 ++`) are `defer_source 8 -> 12` and `exclusion_durability 6 -> 14` - i.e. exactly the two prose blocks.

---

## 3. Per-criterion table

| # | Verdict | Evidence (firsthand) |
|---|---------|----------------------|
| **F1** | **CLOSED** | Both named sentences reworded to the current constants and verified true clause-by-clause (section 4.3); the acceptance grep returns only the r16 history map (2.4); the acceptance sweep finds no present-tense sentence in `tests/` that names a stale version/schema other than the one borderline migration-step sentence, which is classified as history prose under the repo's own ratified convention and is raised as FLAG-1 (section 4.1); pytest 1023/1 (2.1); `tree_audit` PASS (2.5); CR = 0 (2.7). |
| **A1** | **MET** | `tests/test_exclusion_durability.py:563-566` now reads "Criterion 7: HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is 11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table - HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral writes and recovers the deferred_sources row from orphan provenance)." - the HARDEN-1/2 explanation is preserved verbatim as history; the assertion body (:567-573) is byte-identical to the iteration-1 state. |
| **A2** | **MET** | `tests/test_defer_source.py:30-31` now reads "9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the version literal moves with every bump; the schema moved 10 to 11 at TOMB-1)." - the "version literal moves with every bump" clause F1 required to be kept is present; items 8 (:28-29) and 10 (:32-36) byte-identical; all pins (:320, :478, :483, :510) untouched. |
| **A3** | **MET** | Iter-1 state reconstructed independently (section 4.2): the reconstructed files hash **exactly** to the coder's reported pre-edit SHA-256 (`654C4C837EF93134` / `A525B3707ABA066A`); the iteration-1 delta vs base is 6 / 8 assertion lines (identical to my iter-1 record), and the iteration-2 delta is **only** the two prose blocks (8 and 4 changed lines). Assert-line multisets are identical between the reconstructed iteration-1 state and the current files (60 / 274 lines). The other 9 task files, the probes, the configs and the cycle log are byte-identical to their iteration-1 state (diff-vs-base content identical, 15/15 literal-only pins). |
| **A4** | **MET** | `git grep -n "live14" tests/` -> single hit `tests/test_remediation_r16.py:1082` (2.4). |
| **A5** | **MET** | Sweep over all of `tests/` (258 candidate lines, section 4.1): every remaining version/schema number is (a) the current constant in an assertion, (b) a fixture-stamped pre-migration version, or (c) history / introduction-tag prose. One borderline item (`defer_source:492` "bumps to v10") is classified as migration-step history prose under the repo's ratified floor-pin convention and is raised as a non-blocking FLAG-1. |
| **A6** | **MET** | `python -m pytest tests -q` -> `1023 passed, 1 skipped in 194.17s` (2.1). |
| **A7** | **MET** | pyflakes exit 0 (2.2). |
| **A8** | **MET** | sentinel `0/13 confirmed`, exit 0 (2.3). |
| **A9** | **MET** | `tree_audit` PASS, exit 0 (2.5). |
| **A10** | **MET** | CR = 0 in both edited files (2.7). |

---

## 4. Firsthand checks

### 4.1 F1 acceptance test (the iter-1 acceptance test, verbatim)

*Evidence: `_qa_iter2_scope_truth_out.txt`, `_qa_iter2_pre_state_out.txt`, `_qa_iter2_item1.txt`, `_qa_iter2_item3.txt`, `_qa_iter2_item4.txt`.*

**(a) The two sentences reworded to the current constants** - read from disk, in full:

```
tests/test_exclusion_durability.py
562: def test_hardening_version_and_schema_pins(tmp_path):
563:     """Criterion 7: HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is
564:     11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table -
565:     HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral
566:     writes and recovers the deferred_sources row from orphan provenance)."""
567:     assert gh.HARVESTER_VERSION == "0.9.0-tomb1"
568:     assert gh.SCHEMA_VERSION == 11
569:     db = HarvesterStateDB(str(tmp_path / "pin.db"))
570:     assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11
571:     tables = {row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
572:     assert {"retired_sources", "deferred_sources"} <= tables
573:     db.close()

tests/test_defer_source.py
30: 9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the version
31:    literal moves with every bump; the schema moved 10 to 11 at TOMB-1).
```

Each reworded sentence now agrees with the assertions immediately below it (`tomb1`/`11` == `"0.9.0-tomb1"`/`11`/`user_version 11`), and the self-contradiction that constituted F1 is gone.

**(b) The acceptance grep returns only the r16 version-map sentence** - 2.4: one hit, `tests/test_remediation_r16.py:1082`.

*Necessity check (would the grep still have failed without the fix?)* - materialised the iteration-1 state in a throwaway worktree at `5e005ae` (never the checkout, no stash):

```
=== F1 acceptance grep AT THE RECONSTRUCTED ITERATION-1 STATE ===
tests/test_defer_source.py:30:9. SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here (the version
tests/test_exclusion_durability.py:563:    """Criterion 7: HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION
tests/test_remediation_r16.py:1082:    before dedup/split/presence/view writes; no schema change). live14 =
(grep exit 0; hits = 3)

=== stale-prose sweep AT THE RECONSTRUCTED ITERATION-1 STATE ===
tests/test_defer_source.py:30:9. SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here (the version
tests/test_defer_source.py:31:   literal moves with every bump; schema stays 10 through HARDEN-1/2).
tests/test_exclusion_durability.py:563:    """Criterion 7: HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION
tests/test_exclusion_durability.py:564:    stays 10 (HARDEN-1/2 add no table - HARDEN-1 reads the two v9/v10
(sweep exit 0)
```

This reproduces the coder's claim exactly (3 hits pre-edit -> 1 hit post-edit) and confirms the fix was **necessary**, not cosmetic.

**(c) Sweep beyond the grep - no present-tense sentence in `tests/` names a stale version/schema.**
A 13-pattern regex sweep over every line of every `tests/*.py` returned **258 candidate lines**; each was read and classified:

| class | examples | verdict |
|---|---|---|
| current constant in an assertion | `defer_source:320/478/483/510`, `duplicate_report:185`, `exclusion_durability:567/568/570`, `near2:223/226/258`, `r13:878/885/922/931`, `r15:1421`, `r16:1087`, `r6:434`, `retire_source:494/499/524`, `test_request_tombstone:178/179/182/201/207/253` | all pin `11` / `0.9.0-tomb1` -> TRUE |
| fixture-stamped pre-migration version | `defer_source:502`, `near2:250`, `r13:865`, `r15:1379`, `request_tombstone:244/246`, `retire_source:516`, `r5:542`, `r8:761` (`PRAGMA user_version = 4/5/8/9/10` setup lines) | describes the fixture, not a constant -> TRUE |
| introduction tag / version-relative claim (architect FLAG-1 ruling) | `defer_source:14` ("deferred_sources ledger (schema v10)"), `defer_source:476` ("Criterion 9 (schema v10) ... at the current schema version"), `near2:12`, `r13:46`, `r13:837`, `p0:26`, `r16:1079` | names the schema a table was *introduced* at -> TRUE as written |
| history enumeration / version map | `near2:219-221` (schema-bump list, ends at v10 - incomplete, not false), `r15:1401-1407` (includes v11), `retire_source:492`, `r16:1072-1086` | history -> TRUE (one completeness note, FLAG-2) |
| migration-step prose naming the step's target schema | `near2:237` ("user_version bumps to 6"), `r5:546` ("this test pins the v2 -> v3 step", floor `>= 3`), `r8:773-776` ("This test pins the v3 -> v4 STEP", floor `>= 4`), **`defer_source:492` ("bumps to v10")** | repo-ratified step-prose convention -> see FLAG-1 (non-blocking) |
| unrelated matches (URLs `/v1/`, `sha-v3`, `gemma3:12b`, `provenance.v2`, dataset revision tags) | - | not version/schema claims |

No sentence of the class F1 named (an absolute present-tense claim about the *current* version/schema constants) survives in `tests/`. The literal patterns F1's acceptance test enumerated - "stays 10", "SCHEMA_VERSION 10" in a present-tense context - return **zero** hits; "schema 10"/"schema v10" return only the introduction-tag / history sites the architect ruled as TRUE as written.

**(d) pytest 1023/1** - 2.1. **(e) `tree_audit` PASS** - 2.5. **(f) CR = 0** - 2.7.

### 4.2 Minimal scope - the two files diffed against the iteration-1 state

*Evidence: `_qa_iter2_scope_truth_out.txt` (section A).*

I did **not** take the coder's hash table on trust. I reconstructed the iteration-1 state of both files myself (current bytes with the two prose blocks reverted to the base blobs - iteration 1 never touched those lines, as my iter-1 diff record shows) and then:

```
-- SHA-256 (first 16) : reconstructed iteration-1 state vs current state --
  tests/test_exclusion_durability.py
     reconstructed(iter1) = 654C4C837EF93134   coder-reported pre-edit = 654C4C837EF93134   MATCH=True
     current(iter2)       = E38A2B84F39C2DC8
  tests/test_defer_source.py
     reconstructed(iter1) = A525B3707ABA066A   coder-reported pre-edit = A525B3707ABA066A   MATCH=True
     current(iter2)       = BFB0AEFD925763AA
```

The reconstruction is validated a second time by the diff it produces against the base commit - it reproduces my iteration-1 record exactly:

```
-- diff: BASE  vs  reconstructed iteration-1 state (must be the iteration-1 diff) --
  tests/test_exclusion_durability.py: 6 changed line(s) vs BASE
     -    assert gh.HARVESTER_VERSION == "0.9.0-live14"      +    assert gh.HARVESTER_VERSION == "0.9.0-tomb1"
     -    assert gh.SCHEMA_VERSION == 10                   +    assert gh.SCHEMA_VERSION == 11
     -    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 10
                                                              +    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11
  tests/test_defer_source.py: 8 changed line(s) vs BASE
     -    assert sidecar["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-live14"   -> "0.9.0-tomb1"
     -    assert gh.SCHEMA_VERSION == 10                   ->  == 11            (x3)
```

(iter-1 report section 2.6 recorded exactly `defer_source 8 +-` and `exclusion_durability 6 +-`; the reconstruction reproduces both figures.)

The iteration-2 delta is **only** the two prose blocks:

```
-- diff: reconstructed iteration-1 state  vs  current (iteration-2 delta) --
  tests/test_exclusion_durability.py: 8 changed line(s)
     -    """Criterion 7: HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION
     -    stays 10 (HARDEN-1/2 add no table - HARDEN-1 reads the two v9/v10
     -    ledgers, HARDEN-2 reorders the deferral writes and recovers the
     -    deferred_sources row from orphan provenance)."""
     +    """Criterion 7: HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is
     +    11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table -
     +    HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral
     +    writes and recovers the deferred_sources row from orphan provenance)."""
  tests/test_defer_source.py: 4 changed line(s)
     -9. SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here (the version
     -   literal moves with every bump; schema stays 10 through HARDEN-1/2).
     +9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the version
     +   literal moves with every bump; the schema moved 10 to 11 at TOMB-1).

-- assertion lines: unchanged between reconstructed iter-1 and current? --
  tests/test_exclusion_durability.py: 60 assert lines in iter1 / 60 now -> identical multiset: True
  tests/test_defer_source.py: 274 assert lines in iter1 / 274 now -> identical multiset: True
```

**No assertion was touched.** No test was weakened, deleted, skipped or made vacuous: the assert-line multiset is identical, the pytest result is identical (1023/1), and the 33 new tombstone tests still pass individually (`33 passed in 26.90s`).

Every other task file is byte-identical to its iteration-1 state - proven by the diff-vs-base content, which is identical to my iteration-1 pin inventory (15/15 literal-only substitutions, no other existing-test edit):

```
tests/test_duplicate_report.py:185   "0.9.0-live14" -> "0.9.0-tomb1"
tests/test_remediation_near2.py:223  SCHEMA_VERSION == 10 -> == 11
tests/test_remediation_near2.py:226  version == gh.SCHEMA_VERSION == 10 -> == 11
tests/test_remediation_r13.py:878    SCHEMA_VERSION == 10 -> == 11
tests/test_remediation_r15.py:1406   comment += "request_tombstones (v11, TOMB-1's open-request tombstone - starts empty)"
tests/test_remediation_r15.py:1411   += "request_tombstones",      (the adjudicated r15 set-pin element)
tests/test_remediation_r16.py:1087   "0.9.0-live14" -> "0.9.0-tomb1"
tests/test_remediation_r6.py:434     "0.9.0-live14" -> "0.9.0-tomb1"
tests/test_retire_source.py:494      SCHEMA_VERSION == 10 -> == 11
+ defer_source.py:320 (version) and :478/:483/:510 (schema x3)
+ exclusion_durability.py:567 (version), :568 (schema), :570 (user_version)
= 15 forced pins, identical to iteration 1
```

Module (`236 +-`) and README (`17 ++`) diff-vs-base figures are identical to my iteration-1 record, and `tree_audit` [2] PASS over **718** tracked files shows the only content changes are the 11 declared files (probes, configs, `qa_qc/cycle_log.md`, `qa_qc/probe_findings.py`, `qa_qc/tree_audit.py` untouched).

### 4.3 Truthfulness of both new sentences - every clause, clause by clause

*Evidence: `_qa_iter2_scope_truth_out.txt` (section B).*

```
  current module : HARVESTER_VERSION='0.9.0-tomb1'  SCHEMA_VERSION=11
  BASE 5e005ae   : HARVESTER_VERSION='0.9.0-live14'  SCHEMA_VERSION=10
  'the schema moved 10 to 11 at TOMB-1'  -> base==10 and now==11 : True
  'the version literal moves with every bump' -> base 0.9.0-live14 -> now 0.9.0-tomb1 : True
  'TOMB-1 adds the request_tombstones table' -> CREATE TABLE present now: True
                                     -> absent in BASE module: True

  -- table sets / schema across the historical bumps --
    7820d11 (DEFER-UNVERIFIED-1): schema=10 version=0.9.0-live12 tables=13
    12b5e5d (HARDEN-1):           schema=10 version=0.9.0-live13 tables=13  NEW TABLES vs previous = NONE
    3bec7b6 (HARDEN-2):           schema=10 version=0.9.0-live14 tables=13  NEW TABLES vs previous = NONE
    5e005ae (base-at-iter1):      schema=10 version=0.9.0-live14 tables=13  NEW TABLES vs previous = NONE
    WORKTREE  (current):          schema=11 version=0.9.0-tomb1 tables=14  NEW TABLES vs previous = ['request_tombstones']
```

Clause-by-clause verdict:

| clause | verdict | evidence |
|---|---|---|
| "HARVESTER_VERSION is the tomb1 marker" | **TRUE** | module `HARVESTER_VERSION = "0.9.0-tomb1"` (:912); the marker recorded in the module's own version history at :900 (`# TOMB-1 -> "0.9.0-tomb1" (CA CONTRACT 9a ...)`) |
| "SCHEMA_VERSION is 11" | **TRUE** | module `SCHEMA_VERSION = 11`; the assertion right below pins 11 |
| "TOMB-1 adds the request_tombstones table" | **TRUE** | `CREATE TABLE IF NOT EXISTS request_tombstones (` at module :1357; the base module (`5e005ae`) contains no `request_tombstones` at all; the table-set delta base -> current is exactly `['request_tombstones']` |
| "HARDEN-1/2 add no table" | **TRUE** | table set is **identical** (13 tables) at `7820d11` -> `12b5e5d` (HARDEN-1) -> `3bec7b6` (HARDEN-2) -> `5e005ae`; the schema stays 10 across both |
| "HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral writes and recovers the deferred_sources row from orphan provenance" | **TRUE as history, byte-preserved** | the clause is carried over verbatim from the pre-edit text (only the version sentence around it changed); it matches the r16 version map (:1079-1086: HARDEN-1 "no schema change", HARDEN-2 "archive-first --defer-source write order ... orphan-provenance ledger recovery") |
| "SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here" | **TRUE** | the pins in that file are :320 (`"0.9.0-tomb1"`), :478, :483, :510 (`== 11`) |
| "the version literal moves with every bump" | **TRUE** | the literal moved `live14` -> `tomb1` in this very change (base `5e005ae` = `0.9.0-live14`, now = `0.9.0-tomb1`); historically it moved at `7820d11` (live12), `12b5e5d` (live13), `3bec7b6` (live14) |
| "the schema moved 10 to 11 at TOMB-1" | **TRUE** | base `5e005ae` = 10, current = 11, and the migration step is this task's |

No new false sentence was introduced. No canonical doc/comment sentence in the two edited files is false.

### 4.4 No regression - spot checks

*Evidence: `_qa_iter2_item1.txt`, `_qa_iter2_item3.txt`, `_qa_iter2_item4.txt` (my iteration-1 probes, replayed verbatim).*

**Two-column surface + v10 -> v11 migration (T1):**

```
SCHEMA_VERSION = 11 | HARVESTER_VERSION = 0.9.0-tomb1
fresh table_info (cid,name,type,notnull,dflt,pk) = [(0, 'request_id', 'TEXT', 0, None, 1), (1, 'opened_at', 'TEXT', 1, None, 0)]
fresh DDL = CREATE TABLE request_tombstones ( request_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL )
fresh user_version = 11
EXACTLY-TWO-COLUMNS PIN: PASS      user_version == 11: PASS
base module SCHEMA_VERSION = 10 | base HARVESTER_VERSION = 0.9.0-live14
after migration user_version = 11 | new table rows (must be empty) = []
every pre-existing table+row byte-preserved: PASS
only the new table added: PASS      only user_version changed (10 -> 11): PASS
re-open idempotent (snapshot identical): PASS
```

**Idempotency (T4):**

```
first open rc=0 rows=[('REQ-2026-12-11-001', '2026-12-12T03:51:17.602587+00:00')]
re-open  rc=0 rows=[('REQ-2026-12-11-001', '2026-12-12T03:51:17.602587+00:00')]
opened_at preserved byte-exact: PASS   re-open message says idempotent: PASS   single row: PASS
clear-absent rc=0 msg-has-noop=True msg-has-nothing-to-do=True
clear rc=0 msg-has-removed=True
ALL other tables byte-identical before/after open+list+clear: PASS   table set delta: set()
```

**Lock matrix (T5, real lock-holder subprocess):**

```
holder says: HELD
lock file exists: True | content: {"pid": 29260, "started_at": "...", "mode": "harvest"}
open under held lock  rc=2 | another harvester run holds the lock (mode harvest, pid 29260, ...) This instance exits without doing any work.
  locked message present: True
  tombstone rows written: 0 (must be 0)
clear under held lock rc=2
list under held lock  rc=0 | No open request tombstones - the harvester holds no open requests.
holder says: RELEASED   -> after release, lock file present: False
open after release rc=0   -> tombstone rows now: [('REQ-2026-12-11-001',)]
clear after release rc=0  -> tombstone rows now: []
```

**The 33 tombstone tests:** `python -m pytest tests/test_request_tombstone.py -q` -> `33 passed in 26.90s` (33 tests collected). Identical to iteration 1.

All four spot checks reproduce the iteration-1 observations byte-for-byte (only the `opened_at` timestamp / holder pid differ, as expected).

### 4.5 Falsification - the new tests still fail against the pre-fix commit, for the right reason

*Evidence: section 6.*

`git worktree add <tmp>\tomb1-iter2-pre 5e005ae` (never `git stash` on the dirty tree), the new test file copied in, the base module restored in the worktree (`SCHEMA_VERSION = 10`, `HARVESTER_VERSION = "0.9.0-live14"`), then:

```
32 failed, 1 passed in 19.60s
```

Right-reason failures (verbatim excerpts):

```
E   AssertionError: assert '--open-request REQUEST_ID' in 'usage: python.exe -m pytest [-h] ...'
E   AssertionError: assert '0.9.0-live14' == '0.9.0-tomb1'
E   AssertionError: assert 'request_tombstones' in {'canonical_owner', 'content_category', ...}
E   AssertionError: assert [] == [('request_id', ... 'TEXT', 1, 0)]
E   sqlite3.OperationalError: no such table: request_tombstones
python.exe -m pytest: error: unrecognized arguments: --open-request REQ-2026-12-11-001
```

The single pass is the deliberate T6 no-change guard (`test_frozen_status_taxonomy_gains_nothing`). The worktree was removed afterwards (`git worktree list` no longer lists it; the directory is gone). Iteration 2's prose edit cannot and does not weaken the suite.

### 4.6 FLAG-1 consistency - defer_source:14 / :476 and r16:1072-1086 unchanged

*Evidence: `_qa_iter2_scope_truth_out.txt` (section D).*

```
  tests/test_defer_source.py:14 identical-to-BASE=True  | 2. The ``deferred_sources`` ledger (schema v10; PK dataset+category; full
  tests/test_defer_source.py:476 identical-to-BASE=True  | """Criterion 9 (schema v10): a database created by this code has the
  tests/test_remediation_r16.py:1072..1086 identical-to-BASE=True (all 15 lines)

  -- git diff for those two files: which BASE line numbers are touched? --
    tests/test_defer_source.py: 5 hunk(s)
       @@ -30,2 +30,2 @@ Acceptance coverage (handoff 2):
       @@ -320 +320 @@ def test_defer_archive_integrity_matches_ledger_and_sidecar(tmp_path):
       @@ -478 +478 @@ def test_fresh_db_carries_the_deferred_sources_ledger(tmp_path):
       @@ -483 +483 @@ def test_fresh_db_carries_the_deferred_sources_ledger(tmp_path):
       @@ -510 +510 @@ def test_existing_v9_db_migrates_in_place(tmp_path):
    tests/test_remediation_r16.py: 1 hunk(s)
       @@ -1087 +1087 @@ def test_harvester_version_bumped():
```

Both ruled sites are byte-identical to the base commit and are **not** in the iteration-2 edit set (the r16 file's only diff hunk is the version literal at :1087, an iteration-1 forced pin; defer_source's :14 and :476 are untouched context). Read as prose:

* `:14` - "The ``deferred_sources`` ledger (schema v10; PK dataset+category; ...)" - an **introduction tag**: `deferred_sources` was indeed introduced at schema v10 (`7820d11`, table-set delta). TRUE as written.
* `:476` - "Criterion 9 (schema v10): a database created by this code has the ledger at the **current** schema version from the start, empty." - an introduction tag + a **version-relative** claim. TRUE as written, per the architect's FLAG-1 ruling.
* `r16:1072-1086` - the `liveNN = <task>` version map - **history**, with the past-tense entries ("live14 = HARDEN-2 (archive-first --defer-source write order ...; no schema change)"). TRUE as written.

No edit to any of these was made or required. FLAG-1 ruling applied as instructed.

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

11 tracked modified - exactly the iteration-1 declared set (module, README, 9 forced-pin test files). The two iteration-2 edits land inside files already in that set, so the scope count is unchanged. `tree_audit` [1] PASS. The two handoff-issue commits on top of the base touch only `handoffs/`. No commit made by me.

### 5.2 Byte-identity / fences

`tree_audit` [2] PASS over **718** tracked files - the only content changes are the 11 declared files. Independently confirmed by my own reconstruction (section 4.2): the only iteration-2 byte changes in the entire tree are the two prose blocks (8 + 4 changed lines); the module, README, the new test file, the other 7 pin files, `qa_qc/probe_findings.py`, `qa_qc/tree_audit.py` and `qa_qc/cycle_log.md` are unchanged.

### 5.3 EOL

CR = 0 in every modified/untracked text file (2.7, independent byte-scan; `tree_audit` [3] PASS). Both edited files decode as UTF-8, LF only; the em-dash count in `tests/test_exclusion_durability.py` is 9, unchanged by the reword.

### 5.4 Coverage

N/A - no coverage gate in this contract. The change is prose-only; the 1023/1 suite result plus the replayed T1/T4/T5 probes are the regression evidence.

### 5.5 Production-data fences

No writes to `harvested_datasets/` (newest mtime **12/02/2026 20:19**), `harvester_state.db` (mtime **12/02/2026 11:37**) or any rollback snapshot; every probe used tmp copies. The CA repo `C:\Git\Corpus Architect` was read only (`git status --porcelain` empty, HEAD `e2f2981`).

---

## 6. Falsification results

| check | expected | observed |
|---|---|---|
| new tests against the pre-fix commit (worktree at `5e005ae`, no stash) | 32 failed / 1 passed | **32 failed, 1 passed in 19.60s** ✔ |
| the single pass | `test_frozen_status_taxonomy_gains_nothing` | the only non-failing test ✔ |
| failure reasons | flags / table / pin absent | `unrecognized arguments: --open-request`, `no such table: request_tombstones`, `assert [] == [two-column pin]`, `'0.9.0-live14' == '0.9.0-tomb1'` ✔ |
| hygiene | no `git stash`; worktree removed | no stash used; `git worktree list` clean (the 10 remaining entries are pre-existing worktrees of earlier cycles, none of them mine) ✔ |
| necessity of the F1 fix | the acceptance grep fails at the iteration-1 state | reconstructed iteration-1 state -> **3 hits** (`defer_source:30`, `exclusion_durability:563`, `r16:1082`); current -> **1 hit** (`r16:1082`) ✔ |
| the reworded sentences contradict their own assertions | no contradiction | ED prose `tomb1`/`11` vs body :567/:568/:570; DS prose `11`/`tomb1` vs :320/:478/:483/:510 ✔ |
| new sentences are true of the code | every clause verified | module `0.9.0-tomb1`/`11`; base `0.9.0-live14`/`10`; table delta base->current = `['request_tombstones']`; HARDEN-1/2 table delta = NONE ✔ |
| prose-only edits left the suite intact | 1023/1, 15/15 pins unchanged | 1023 passed / 1 skipped; assert-line multisets identical (60/274); 15/15 literal-only pins ✔ |
| r16 history prose untouched | byte-identical | :1072-1086 identical-to-BASE = True ✔ |

---

## 7. Failures

**None.** F1's acceptance test is met on all of its sub-checks, the scope is minimal and verified by independent reconstruction, both reworded sentences are true clause-by-clause, the suite is unchanged and green, and the fences held.

---

## 8. Open flags for the next role (auditor) - non-blocking

- **FLAG-1 (highest-value flag; borderline, NOT a failure) - `tests/test_defer_source.py:490-492`** reads
  `"""Criterion 2: an existing v9 database (deferred_sources dropped, user_version 9, a real retired_sources row + state row) gains the empty ledger on open, bumps to v10, keeps every existing row, and the CLI lever then works on the migrated database."""`
  with the assertion at **:510** `assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION == 11`.
  Under TOMB-1's code the v9 DB now ends at **11**, so "bumps to v10" is stale *as a description of the current code* - it was true at base `5e005ae` (schema 10) and was made stale by this bump. **My disposition: history / migration-step prose, not an F1 instance, and therefore not a failure** - on three independent grounds:
  1. **The F1 evidence standard itself.** F1 was upheld because `git show 7820d11/12b5e5d/3bec7b6` shows *both* named lines were moved at every prior bump. Applying the same test to :492: it was authored at `7820d11` (the schema-10 bump) and is **byte-identical** at `12b5e5d`, `3bec7b6`, `5e005ae` and now - it has never been moved, which is the signature of the repo's history prose (r16's map, `near2:237`, `r5:546`, `r8:773-776`), not of the pin sentences.
  2. **The repo's own ratified convention for step-pinning tests** - `qa_qc/reports/R-13_iter1_qa.md` section 4.4 (D1 **RATIFIED**): *"The test is `test_migration_v3_to_v4_adds_license_column`: its subject is the **v3 -> v4 step** ... The point-in-time literal `== 4` contradicts the new schema floor"*, with the in-tree precedents `tests/test_remediation_r5.py:546` (`>= 3  # ... this test pins the v2 -> v3 step`) and `tests/test_remediation_r8.py:773-776` (`>= 4  # This test pins the v3 -> v4 STEP`). `tests/test_remediation_near2.py:236-237` uses the identical wording - *"user_version bumps to 6"* - and has been stale since the v7 bump, surviving four schema bumps (v7, v8, v9, v10) with four audit cycles ending "APPROVE 0 required changes".
  3. **The architect's FLAG-1 ruling**, which blesses introduction tags and history prose in this very file and forbids edits beyond the two named sentences.

  The honest counter-argument (so the auditor can rule on it): :492 sits directly above an **absolute** `== 11` pin, so the function reads "bumps to v10" over "== 11" - a visible internal tension that `near2:237` does not have (its assertion is version-relative). By the repo's own R-13 rule, the thing that a later bump would break here is the **point-in-time literal at :510**, not the step name in the prose; :510 is an iteration-1 forced pin (architect-adjudicated carve-out) and is fenced this iteration. If the auditor prefers the stricter reading, the minimal acceptance-testable change would be a one-line reword of :492 (e.g. "bumps to v11 (schema moved 10 to 11 at TOMB-1)") or, per the R-13 D1 precedent, converting :510 to a floor (`>= 10`). **I did not treat this as a failure** because the acceptance test F1 itself wrote names "stays 10", "live14", "schema 10", "SCHEMA_VERSION 10" in present-tense contexts (all clean here) and because a strict reading would also require re-opening `near2:237` and `r5`/`r8` step prose, which are fenced, pre-existing and auditor-approved in four prior cycles.
- **FLAG-2 - `tests/test_remediation_near2.py:219-221`** enumerates the schema bumps but stops at "DEFER-UNVERIFIED-1 to v10 (deferred_sources)"; TOMB-1's v11 is not listed. The sentence does not claim a current value ("the pin follows the constant" - true, the assertion below is `== 11`), so it is **incomplete, not false**. Completeness only; the file is fenced this iteration.
- **FLAG-3 - `tests/test_remediation_r16.py:1072-1086`** version map still has no `tomb1 = TOMB-1 ...` entry (my iteration-1 FLAG-3, carried, explicitly not required; the file is fenced).
- **FLAG-4** - iteration-1's non-blocking flags are untouched and still stand for the auditor: trailing-newline request id accepted (Python `$` semantics; the CA's own validator accepts it identically), `--list-requests` "read-only" wording vs the pre-v11 additive migration (identical to the pre-existing `--list-deadletters` lever), the malformed-id failure surfacing as a traceback (the module's established pre-work `ValueError` window), and the coder-report function tally (21 functions / 33 tests - the totals are right).
- **FLAG-5 - observation on the coder's iteration-2 report** - every quantitative claim I could test reproduced exactly (3-hit -> 1-hit grep, the pre-edit SHA-256 values, the `6 +-` / `8 +-` iteration-1 diff figures, the 13/15 unchanged-file hash table, `tree_audit` PASS, CR = 0, 1023/1). The report's `§4.4` sentence *"The deltas are exactly this iteration's 2 prose lines in `defer_source` (8 -> 12) and 4 prose lines in `exclusion_durability` (6 -> 14)"* is accurate in substance (2 and 4 lines replaced by 2 and 4 lines). One wording nit for the record: the coder's return block reports `HEAD_AT_RETURN: c7df31f`; the dispatch base is `5e005ae` and the QAQC handoff-issue commit `5d78312` landed after the coder's return - not a deviation, just a different point in the handoff chain.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: TOMB-1 - request tombstone (iteration 2: F1 prose fix)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 5e005ae
HEAD_AT_RETURN: 5d78312
TREE_AT_RETURN: 11 modified, 31 untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter2_qa.md
BATTERY:
  pytest:           PASS 1023 passed, 1 skipped (194.17s)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  live14-grep:      PASS only r16 version-map (tests/test_remediation_r16.py:1082)
  scope:            CLEAN (11 tracked modified = the declared iteration-1 set; this iteration touched only defer_source + exclusion_durability)
  byte-identity:    CLEAN (tree_audit [2] PASS over 718 tracked files; independent reconstruction: only the two prose blocks differ from the iteration-1 state)
  eol:              CLEAN (CR=0 in both edited files; tree_audit [3] PASS, exit 0)
PRIOR_ITEMS:
  - F1    CLOSED - both named sentences reworded to the current constants and verified true clause-by-clause:
      tests/test_exclusion_durability.py:563-566 now "Criterion 7: HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is
      11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table - HARDEN-1 reads the two v9/v10 ledgers,
      HARDEN-2 reorders the deferral writes and recovers the deferred_sources row from orphan provenance)."
      tests/test_defer_source.py:30-31 now "9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the version
      literal moves with every bump; the schema moved 10 to 11 at TOMB-1)."
      acceptance grep: git grep -n "live14" tests/ -> single hit "tests/test_remediation_r16.py:1082" (the blessed r16
      history map); at the reconstructed iteration-1 state the same command returns 3 hits (defer_source:30,
      exclusion_durability:563, r16:1082) => the fix was necessary. Sweep over all of tests/: no present-tense sentence
      names a stale version/schema (one borderline migration-step sentence classified as history prose -> FLAG-1).
      pytest 1023 passed / 1 skipped; tree_audit PASS exit 0; CR=0 in both files; assert-line multisets identical to
      the iteration-1 state (60 / 274); 15/15 forced pins untouched.
FIRSTHAND:
  1 F1 acceptance test   PASS - both sentences reworded and true; grep 3 hits -> 1 hit; full tests/ sweep clean; pytest 1023/1; tree_audit PASS; CR=0
  2 minimal scope        PASS - iteration-1 state reconstructed independently; reconstructed SHA-256 == coder's pre-edit hashes; iteration-2 delta = 2 prose blocks only; no assertion touched; all other task files byte-identical
  3 truthfulness         PASS - tomb1 marker / schema 11 / TOMB-1 adds request_tombstones (table delta = ['request_tombstones']) / HARDEN-1+2 add no table (delta NONE) / version literal moves / schema moved 10->11 at TOMB-1
  4 no regression        PASS - two-column surface + v10->v11 migration byte-preserved; re-open idempotent; lock matrix (real holder: open/clear rc 2, list rc 0, post-release proceeds); 33/33 tombstone tests green
  5 FLAG-1 consistency   PASS - defer_source:14/:476 and r16:1072-1086 byte-identical to base, read as introduction-tag / version-relative / history prose
FLAGS_FOR_AUDITOR:
  - tests/test_defer_source.py:490-492 "bumps to v10" (over the absolute pin at :510 "== 11") is stale as a description of the current code; classified by me as migration-step history prose under the repo's ratified R-13 D1 / r5 / r8 floor-pin convention (and never moved at any prior bump, unlike F1's two lines) -> NOT a failure; if the auditor prefers the stricter reading, the minimal change is a one-line reword of :492 or a floor at :510 (both fenced this iteration)
  - tests/test_remediation_near2.py:219-221 schema-bump enumeration stops at v10 - incomplete, not false (completeness only)
  - tests/test_remediation_r16.py:1072-1086 version map still omits a "tomb1 = TOMB-1 ..." entry (carried from iteration 1; fenced)
  - Iteration-1 non-blocking flags still stand: trailing-newline request id accepted (CA-identical semantics), "--list-requests" read-only wording vs the pre-v11 additive migration, malformed-id failure surfaces as a traceback, coder-report function tally (21 fn / 33 tests)
  - Coder report nit: its return block reports HEAD c7df31f (the QAQC handoff-issue commit 5d78312 landed afterwards); not a deviation
UNVERIFIED:
  - Behaviour under a genuine live harvest mid-transaction (the iteration-1 probe holds a SQLite write transaction, the worst case the harness can stage) - ASSERTED equivalent by the pre-existing --list-deadletters lever precedent, not executed against a live harvest
VERDICT: PASS
=== END RETURN ===
```
