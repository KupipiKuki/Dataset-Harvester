# QAQC Handoff — `TOMB-1` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `c7df31f`
> **Working tree at issue:** DIRTY — iteration-1 delivery + iteration-2 prose fix
> + evidence
> **Budget:** iteration 2 of 3.

---

## 1. Your role

You are **QAQC**, iteration 2 (MiniMax M3.1 Flash; coder: Qwen3.8 Flash).
Iteration 1: all ten criteria T1–T10 MET on your firsthand evidence; one FAIL
(F1: two present-tense version sentences made false by the bump). The coder
reworded exactly those two sentences. Verify F1's closure per its acceptance
test, confirm no regression, and apply the architect's FLAG-1 ruling below.
Write only under `qa_qc/reports/`; no commits; never modify task files.

---

## 2. Binding inputs

- `handoffs/TOMB-1_coder_handoff_iter2.md` — F1 verbatim, the extended
  carve-out, exact scope ("Nothing else"), fences.
- Your iteration-1 report: `qa_qc/reports/TOMB-1_iter1_qa.md` (F1 + acceptance
  test; both dispositions ACCEPT; flags for the auditor).
- Coder iteration-2 report: `qa_qc/reports/TOMB-1_iter2_coder.md` (verbatim §3).

**Architect adjudications (apply; flag with evidence if you disagree):**
- **FLAG-1 ACCEPTED:** `tests/test_defer_source.py:14` and `:476`
  ("Criterion 9 (schema v10): … at the current schema version …") are
  introduction tags + version-relative claims — TRUE as written (the ledger
  dates from v10; the claim follows the current version). Distinct from F1's
  absolute present-tense assertions ("is the live14 marker; stays 10"). The
  r16 version-map prose (`test_remediation_r16.py:1072-1086`) is history and
  stays. No edit to any of these is required or permitted this iteration.
- The iteration-1 accepted work (module, README, new tests, 15 forced pins,
  r15 set-pin) is fenced; iteration 2 touches ONLY the two F1 sentences.

---

## 3. Coder's iteration-2 report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/TOMB-1_iter2_coder.md`:

# TOMB-1 iteration 2 — CODER report

## 1. Header

- Task: **TOMB-1 — request tombstone** (iteration 2: F1 prose fix only)
- Role: **CODER**, iteration 2 (2 of 3 budget)
- Mode: A (repo access)
- Binding contract: `handoffs/TOMB-1_coder_handoff_iter2.md` (issued at HEAD `5e005ae`;
  dispatch base is `c7df31f`, the iter2 handoff-issue commit — both touch only `handoffs/`)
- HEAD at work: `c7df31f`
- Working tree at start: DIRTY with the iteration-1 delivery + QAQC evidence (accepted,
  fenced); no commits made by this iteration
- Date: 2026-12-11/12 (session crosses UTC midnight)
- Scope executed: handoff §3 items 1–3 exactly — two present-tense prose sentences
  reworded to the current constants. Nothing else.

**Prior FAIL item addressed:** F1 (`qa_qc/reports/TOMB-1_iter1_qa.md` §7) — the two
present-tense version/schema sentences that the TOMB-1 bump made false, under the
architect's explicit §4 carve-out extension. The r16 version-map sentence
(`tests/test_remediation_r16.py:1072-1086`) was left UNCHANGED as genuine history.

---

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q`

```
1023 passed, 1 skipped in 182.02s (0:03:02)
```

Identical to the iteration-1 QAQC figure — no test moved, no assertion changed.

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

### 2.4 `git grep -n "live14" tests/`  (F1 acceptance grep)

```
tests/test_remediation_r16.py:1082:    before dedup/split/presence/view writes; no schema change). live14 =
```

One hit only, and it is the r16 version-map sentence (inside `test_harvester_version_bumped`,
docstring lines 1072-1086) — the line the architect ruled stays unchanged. Pre-edit, the same
command returned three hits (`defer_source:30`, `exclusion_durability:563`, `r16:1082`); the
two prose hits are now gone.

### 2.5 `python qa_qc/tree_audit.py --expect "<11 tracked>" --allow-untracked "tests/test_request_tombstone.py,qa_qc/reports/"`

```
[1] SCOPE           tracked modified : 11 (expected 11)   scope: PASS
                    untracked        : 22 (all allowed)    untracked: PASS
[2] BYTE-IDENTITY   checked 717 tracked file(s); the only changes are the 11 declared file(s)  byte-identity: PASS
[3] EOL             checked 22 text file(s), 11 binary skipped    eol: PASS
=== VERDICT ===  TREE AUDIT: PASS
tree_audit exit: 0
```

(Run before this report file existed; re-run after writing it in §5.)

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
?? qa_qc/reports/... (iteration-1 QA evidence + this report)
?? tests/test_request_tombstone.py
```

Same 11 tracked modifications as the iteration-1 accepted delivery — the two prose edits land
inside files already in the declared modified set, so scope is unchanged.

### 2.7 CR byte-scan of both edited files

```
CR= 0 bytes= 25452 tests/test_exclusion_durability.py
CR= 0 bytes= 68064 tests/test_defer_source.py
```

(`tree_audit` [3] independently PASS over all modified/untracked text files.)

### 2.8 `python gemma_dataset_harvester.py --help` (supplementary; module is fenced/unchanged)

```
help exit: 0
[--open-request REQUEST_ID] / [--clear-request REQUEST_ID] / [--list-requests] [--unlock]
```

---

## 3. Per-acceptance-criterion table

| # | Acceptance item (handoff §2/§4) | Verdict | Evidence |
|---|---|---|---|
| A1 | `tests/test_exclusion_durability.py` docstring of `test_hardening_version_and_schema_pins` reworded to the current constants, HARDEN-1/2 explanation preserved as history, minimal edit | **MET** | `:563-566` (quoted §4.1); 4 lines replaced by 4 lines, assertion body untouched (`:567-573`) |
| A2 | `tests/test_defer_source.py` module docstring item 9 reworded to schema 11 / tomb1, surrounding items untouched | **MET** | `:30-31` (quoted §4.2); `git diff` hunk covers only those two lines; items 8 and 10 byte-identical (§4.5) |
| A3 | Nothing else changed — no assertion changes, no module/README/new-test changes | **MET** | §5.1 hash compare: 13 of 15 checked files UNCHANGED from the pre-edit baseline; only the two target files CHANGED; `git diff` shows no assertion edit added by this iteration (§4.4) |
| A4 | `git grep -n "live14" tests/` returns ONLY the r16 version-map sentence | **MET** | §2.4: single hit `tests/test_remediation_r16.py:1082` |
| A5 | No present-tense sentence in `tests/` names a stale version/schema | **MET** | §4.3 sweep: `git grep -E 'SCHEMA_VERSION (10\|stays)\|stays 10\|is the live\|user_version.{0,3}10\b' tests/` → exit 1 (no matches); every `0.9.0-` literal in `tests/` is `0.9.0-tomb1` |
| A6 | `python -m pytest tests -q` stays 1023 passed / 1 skipped | **MET** | §2.1: `1023 passed, 1 skipped in 182.02s` |
| A7 | pyflakes 0 | **MET** | §2.2: exit 0 |
| A8 | probes sentinel 0/13 exit 0 | **MET** | §2.3 |
| A9 | `tree_audit` stays PASS | **MET** | §2.5 + §5.2 (post-report re-run) |
| A10 | CR = 0 in both edited files | **MET** | §2.7 |

---

## 4. Firsthand checks

### 4.1 Edit 1 — `tests/test_exclusion_durability.py:563-566`

Before (stale; from the QAQC F1 evidence block):

```
    """Criterion 7: HARVESTER_VERSION is the live14 marker; SCHEMA_VERSION
    stays 10 (HARDEN-1/2 add no table — HARDEN-1 reads the two v9/v10
    ledgers, HARDEN-2 reorders the deferral writes and recovers the
    deferred_sources row from orphan provenance)."""
```

After (observed file bytes, `:563-566`):

```
    """Criterion 7: HARVESTER_VERSION is the tomb1 marker; SCHEMA_VERSION is
    11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table —
    HARDEN-1 reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral
    writes and recovers the deferred_sources row from orphan provenance)."""
```

The body below is untouched and still reads `assert gh.HARVESTER_VERSION == "0.9.0-tomb1"`
(:567), `assert gh.SCHEMA_VERSION == 11` (:568), `PRAGMA user_version ... == 11` (:570) — the
docstring now agrees with the assertions. The HARDEN-1/2 explanation is kept verbatim as history.

### 4.2 Edit 2 — `tests/test_defer_source.py:30-31`

Before:

```
9. SCHEMA_VERSION 10 / HARVESTER_VERSION live14 pins here (the version
   literal moves with every bump; schema stays 10 through HARDEN-1/2).
```

After (observed file bytes, `:30-31`):

```
9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the version
   literal moves with every bump; the schema moved 10 to 11 at TOMB-1).
```

The "the version literal moves with every bump" clause is kept (QAQC's required-change note);
the false "schema stays 10 through HARDEN-1/2" clause is replaced by the true statement of the
TOMB-1 move. The pins this item documents are `:320` (`"0.9.0-tomb1"`), `:478`, `:483`, `:510`
(`== 11`) — all match. Items 8 (:28-29) and 10 (:32-36) are byte-identical.

### 4.3 Stale-prose sweep over `tests/` (A5)

```
git grep -n -E "SCHEMA_VERSION (10|stays)|stays 10|is the live|user_version.{0,3}10\b" tests/  -> exit 1 (no hits)
git grep -n "0\.9\.0-" tests/  -> 5 hits, all "0.9.0-tomb1" (defer_source:320, duplicate_report:185,
                                   exclusion_durability:567, r16:1087, r6:434)
git grep -n -E "live1[0-3]|live9" tests/  -> 4 hits, all inside the r16 version map (r16:1076-1079)
git grep -n -E "schema v[0-9]+|schema [0-9]+" tests/  -> 11 hits, all introduction/past-era tags
```

Every remaining version/schema number in `tests/` is either (a) the current constant in an
assertion, (b) a fixture-stamped pre-migration version (`PRAGMA user_version = 4/5/8/9/10`
setup lines), or (c) genuine history prose naming the schema a table was *introduced* at
(r16:1079, defer_source:14/:476, near2:12/:236, r13:46/:837, p0:26, r5/r8 markers). None is a
present-tense claim that a constant *is* a stale value.

### 4.4 Minimality of the two edits (A3)

```
git diff --stat -- tests/test_defer_source.py tests/test_exclusion_durability.py
 tests/test_defer_source.py         | 12 ++++++------
 tests/test_exclusion_durability.py | 14 +++++++-------
 2 files changed, 13 insertions(+), 13 deletions(-)
```

Iteration-1's accepted diff for these files was `defer_source 8 +-` and
`exclusion_durability 6 +-` (QAQC §2.6). The deltas are exactly this iteration's 2 prose
lines in `defer_source` (8 → 12) and 4 prose lines in `exclusion_durability` (6 → 14); no
assertion line was added to the diff. Pre-edit vs post-edit SHA-256 (first 16) over the 15
delivery/fence files:

```
UNCHANGED  README.md  gemma_dataset_harvester.py  tests/test_duplicate_report.py
UNCHANGED  tests/test_remediation_near2.py  r13  r15  r16  r6  test_retire_source.py
UNCHANGED  tests/test_request_tombstone.py  qa_qc/probe_findings.py  qa_qc/cycle_log.md
CHANGED    tests/test_defer_source.py  A525B3707ABA066A -> BFB0AEFD925763AA
CHANGED    tests/test_exclusion_durability.py  654C4C837EF93134 -> E38A2B84F39C2DC8
```

### 4.5 Truthfulness of the new sentences against the code (mechanical probe)

`C:\Users\jmc53\AppData\Local\Temp\opencode\tomb1_iter2_truth.py` (run outside the checkout):

```
MODULE CONSTANTS   HARVESTER_VERSION = 0.9.0-tomb1 | SCHEMA_VERSION = 11
BASE 1433e05       HARVESTER_VERSION = 0.9.0-live14 | SCHEMA_VERSION = 10
schema moved 10 -> 11 at TOMB-1: True
version literal moved live14 -> tomb1: True
module creates request_tombstones table: True
ED 563-566 names tomb1 + 11: True      stale tokens (live14 / stays 10): (False, False)
DS 30-31 names tomb1 + 11: True        stale tokens (live14 / stays 10): (False, False)
ED assertions below the docstring: ['assert gh.HARVESTER_VERSION == "0.9.0-tomb1"',
  'assert gh.SCHEMA_VERSION == 11', 'db = HarvesterStateDB(...)',
  'assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11']
DS assertion at :320: assert sidecar["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-tomb1"
DS assertions at :478/:483/:510: ['assert gh.SCHEMA_VERSION == 11', '... == gh.SCHEMA_VERSION == 11',
  '... == gh.SCHEMA_VERSION == 11']
```

The em dash in `exclusion_durability:564` is preserved (line 564's only non-ASCII codepoint is
`U+2014`; file em-dash count 9, same as pre-edit). Both files decode as UTF-8 with LF only.

### 4.6 r16 history prose confirmed untouched (FENCE)

`tests/test_remediation_r16.py` hash `4E9797C8AA6AA48E` unchanged from the pre-edit baseline;
the surviving `live14` hit at :1082 sits in `test_harvester_version_bumped`'s version map, whose
past-tense entries ("live14 = HARDEN-2 (… no schema change)") are true as history and were
blessed by the HARDEN-2 audit and the architect's adjudication.

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

Exactly two files modified by this iteration, both already inside the iteration-1 declared
modified set ⇒ tracked-modified count stays 11 (expected 11). No commit made.

### 5.2 Post-report re-run (final tree state)

```
python qa_qc/tree_audit.py --expect "<11 tracked>" --allow-untracked "tests/test_request_tombstone.py,qa_qc/reports/"
[1] SCOPE           tracked modified : 11 (expected 11)   untracked : 23 (all allowed)   PASS
[2] BYTE-IDENTITY   checked 717 tracked file(s); the only changes are the 11 declared file(s)   PASS
[3] EOL             checked 23 text file(s), 11 binary skipped   PASS
=== VERDICT ===  TREE AUDIT: PASS
tree_audit exit: 0
git status --porcelain -> modified=11 untracked=23
CR scan: CR=0  qa_qc/reports/TOMB-1_iter2_coder.md (17845 b)
         CR=0  tests/test_exclusion_durability.py (25452 b)
         CR=0  tests/test_defer_source.py (68064 b)
```

### 5.3 Byte-identity / fences

`tree_audit` [2] PASS over 717 tracked files (only the 11 declared). Hash comparison in §4.4
shows the module, README, `tests/test_request_tombstone.py`, the other six forced-pin files,
`qa_qc/probe_findings.py`, `qa_qc/cycle_log.md` and `qa_qc/tree_audit.py` byte-identical to the
pre-edit baseline. The 15 forced pins stand as accepted (the r16/r6/duplicate/near2/r13/r15/
retire pins are untouched; `defer_source` and `exclusion_durability` pin *lines* untouched —
only their prose changed).

### 5.4 EOL

CR = 0 in both edited files (§2.7) and `tree_audit` [3] PASS over every modified/untracked text
file including this report.

### 5.5 Production-data fences

No writes to `harvested_datasets/`, `harvester_state.db`, or any rollback snapshot; the suite
runs on tmp paths only. No probe files executed against the checkout's state DB.

### 5.6 Coverage

N/A — no coverage gate in this contract; the change is prose-only and the 1023/1 suite result is
the regression evidence.

---

## 6. Falsification results

| check | expected | observed |
|---|---|---|
| Would the acceptance grep still fail if the prose were left? (necessity) | pre-edit grep shows the 2 stale hits | `git grep -n "live14" tests/` at the pre-edit baseline returned 3 hits (`defer_source:30`, `exclusion_durability:563`, `r16:1082`); post-edit returns 1 (`r16:1082`) ✔ |
| Docstring vs the assertions it documents (self-contradiction removed) | docstring numbers == assertion numbers | ED prose `tomb1`/`11`/user_version `11` vs body :567/:568/:570 = `"0.9.0-tomb1"`/`11`/`11` ✔; DS prose `11`/`tomb1` vs :320/:478/:483/:510 ✔ |
| New sentence claims are true of the code | "TOMB-1 adds request_tombstones", "schema moved 10 to 11 at TOMB-1" | §4.5: `module creates request_tombstones table: True`, `schema moved 10 -> 11: True` (base `1433e05` = 10, current = 11) ✔ |
| Prose-only edits left the suite intact | 1023 passed / 1 skipped, unchanged pins | §2.1 identical to iteration-1 QAQC ✔ |
| r16 history prose untouched | file hash unchanged | `4E9797C8AA6AA48E` before = after ✔ |

---

## 7. Findings

None against the contract: F1's two named sentences are reworded, the acceptance test is
green on all five sub-checks, and the fences held.

---

## 8. Open flags for the next role (non-blocking)

- **FLAG-1 — `tests/test_defer_source.py:476` reads `"""Criterion 9 (schema v10): a database
  created by this code has the ledger at the current schema version from the start, empty."""`**
  It sits directly above `assert gh.SCHEMA_VERSION == 11` (:478), so a strict reading of
  acceptance A5 could mistake "(schema v10)" for a present-tense stale claim. My judgment: it is
  an *introduction tag* (the `deferred_sources` ledger was introduced at schema v10 — true at
  base `1433e05`) and its operative claim is version-relative ("at the **current** schema
  version"), so it is true as written and was **not** named by QAQC's F1. I left it untouched
  because handoff §3 item 3 says "Nothing else". If the verifier reads it as present-tense, the
  one-line reword would be "(schema v10-era ledger, now carried at the current schema version)".
  Same class as `defer_source:14` and `r16:1079` — worth one consistent ruling for all three.
- **FLAG-2 — handoff §4 expects "`git grep live14 tests/` → only the r16 version-map sentence":**
  satisfied, and the QAQC §8 FLAG-3 completeness suggestion (append a `tomb1 = TOMB-1 …` entry to
  that r16 map) remains *not done* — it is a FENCED file this iteration and explicitly "carried,
  not required".
- **FLAG-3 — iteration-1's non-blocking flags (trailing-newline request id, `--list-requests`
  read-only wording, the malformed-id traceback shape, the coder-report function tally)** were
  untouched by this iteration and still stand for the auditor.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (iteration 2: F1 prose fix)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 5e005ae
HEAD_AT_RETURN: c7df31f
TREE_AT_RETURN: 11 modified, 23 untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter2_coder.md
BATTERY:
  pytest:           PASS 1023 passed, 1 skipped (182.02s)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  live14-grep:      PASS only r16 version-map (tests/test_remediation_r16.py:1082)
  scope:            CLEAN (11 tracked modified = the declared iteration-1 set; this iteration touched only defer_source + exclusion_durability)
  eol:              CLEAN (CR=0 in both edited files; tree_audit [3] PASS, exit 0)
PRIOR_ITEMS:
  - F1    CLOSED — reworded exactly the two present-tense sentences:
      tests/test_exclusion_durability.py:563-566 now "Criterion 7: HARVESTER_VERSION is the tomb1 marker;
      SCHEMA_VERSION is 11 (TOMB-1 adds the request_tombstones table; HARDEN-1/2 add no table — HARDEN-1
      reads the two v9/v10 ledgers, HARDEN-2 reorders the deferral writes and recovers the deferred_sources
      row from orphan provenance)."
      tests/test_defer_source.py:30-31 now "9. SCHEMA_VERSION 11 / HARVESTER_VERSION tomb1 pins here (the
      version literal moves with every bump; the schema moved 10 to 11 at TOMB-1)."
      grep: `git grep -n "live14" tests/` -> single hit "tests/test_remediation_r16.py:1082:    before
      dedup/split/presence/view writes; no schema change). live14 =" (the blessed r16 version-map sentence;
      pre-edit the same command returned 3 hits). pytest stays 1023 passed / 1 skipped; tree_audit PASS
      exit 0; CR=0 in both files.
FILES_CHANGED:
  - tests/test_exclusion_durability.py — docstring of test_hardening_version_and_schema_pins (:563-566) only:
    present-tense version/schema sentence reworded to tomb1 / schema 11 with the TOMB-1 request_tombstones note;
    HARDEN-1/2 explanation preserved as history; no assertion, no other line changed
  - tests/test_defer_source.py — module docstring item 9 (:30-31) only: reworded to SCHEMA_VERSION 11 /
    HARVESTER_VERSION tomb1, keeping the "version literal moves with every bump" clause; items 8 and 10 and all
    pins untouched
  - qa_qc/reports/TOMB-1_iter2_coder.md — this evidence file (untracked, allowed dir)
DEVIATIONS: NONE
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
git grep -n "live14" tests/
git status --porcelain
```

Expected: **1023 passed, 1 skipped**; pyflakes 0; sentinel 0/13 exit 0;
`git grep live14 tests/` = ONLY `test_remediation_r16.py:1082` (the blessed
history map); CR = 0 in the two edited files.

**Architect-observed at dispatch (compare, do not trust):** 1023/1 (183 s);
grep single hit r16:1082; CR=0 both files; both reworded sentences read in
full and verified true against the constants (tomb1 / 11 / request_tombstones;
HARDEN-1/2 explanation preserved as history).

---

## 5. Firsthand requirements

1. **F1 acceptance test (verbatim from your iter-1 report):** reword exactly
   the two sentences to current constants; `git grep -n "live14" tests/`
   returns only the r16 version-map sentence; NO present-tense sentence in
   tests/ names a stale version/schema (sweep beyond the grep: search for
   "stays 10", "live14", "schema 10", "SCHEMA_VERSION 10" in present-tense
   contexts; introduction tags and version-relative claims per the FLAG-1
   ruling are fine); pytest 1023/1; tree_audit PASS; CR=0.
2. **Minimal scope:** diff the two files against the iteration-1 state (your
   iter-1 evidence/hashes): ONLY the docstring sentences changed; no assertion
   touched; every other task file byte-identical (module, README, new test
   file, the other 7 pin files, probes, configs).
3. **Truthfulness of the new sentences:** read both in full; every clause true
   (tomb1 marker, schema 11, TOMB-1 adds request_tombstones, HARDEN-1/2 add no
   table, version literal moves with every bump, schema moved 10→11 at TOMB-1).
4. **No regression:** the iteration-1 accepted evidence stands — spot-check
   the two-column surface, one idempotency case, and the lock matrix quickly
   (your iter-1 probes may be replayed); the 33 tombstone tests still green.
5. **FLAG-1 consistency:** confirm defer_source:14/:476 and r16:1072-1086 are
   unchanged and read as introduction/history prose per the ruling.

---

## 6. Verdict rules

FAIL if F1's acceptance test is not met, any new false sentence, any scope
drift, any weakened test, EOL broken, or overclaim. PASS only when all clean.
Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/TOMB-1_iter2_qa.md`; end it and your chat reply with the
identical block:

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (iteration 2: F1 prose fix)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 5e005ae
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter2_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  live14-grep:      PASS only r16 version-map | FAIL <other hits>
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - F1    CLOSED | OPEN | PARTIAL — <evidence per the acceptance test>
FIRSTHAND:
  - <item 1..5>    PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES with evidence and an
acceptance-testable required change.
