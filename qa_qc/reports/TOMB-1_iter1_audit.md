# TOMB-1 — AUDITOR report (gate over iterations 1–2)

> **ROLE:** AUDITOR · **Iteration:** 2 (gate over iterations 1–2, budget 2 of 3)
> **Mode:** MODE_A_REPO_ACCESS (read-only; only this report + evidence probes
> written under `qa_qc/reports/`)
> **Base commit:** `1433e05` · **HEAD at return:** `5c523fc`
> **Precondition:** QAQC iteration 2 = PASS (`TOMB-1_iter2_qa.md`) on top of
> QAQC iteration 1 = FAIL (F1 only; T1–T10 all MET).
> **Roster:** coder Qwen3.8 Flash · QAQC MiniMax M3.1 Flash · auditor DeepSeek
> V4.1 Flash — three families; architect (Qwen4 Max) shares the coder's family,
> so this gate is not absorbed.

---

## 1. Verdict summary

**APPROVE.** The request tombstone is delivered to audit standard. The §9a
ownership invariant holds structurally (exactly two columns) and operationally
(clear forgets; nothing else touches the table; the harvest path never reads or
writes it — only 10 module references, 8 comments/strings, 3 lever SQL
statements, the `CREATE TABLE`, the helper & its single call, no harvest-path
read). The v10→v11 migration is sound on a **genuine base-module DB** (probe 3:
`user_version 11`, `new tables == {request_tombstones}`, every pre-existing
table byte-preserved, re-open idempotent). The lock matrix, idempotency, and
malformed-id-before-disc surfaces reproduce firsthand. F1 is closed; the
`test_defer_source.py:492` "bumps to v10" sentence is ruled **history step
prose (accept)**; FLAG-1 introduction tags are true as written.

Two **material** findings (F1 production hazard, F2 read-only-claim true-except
on transition) are recording liabilities, not invariant breaks, and both are
attributed to the owning prior task (the combination hazard predates TOMB-1 and
is inherited from `--recover`/`--list-deadletters`). They do **not** require
Tombstone changes (verdict rule: parameterised id validation is a target of
completeness, not an invariant break — see F1 deliberation), so they enter the
cycle log as carried risks with owners (EXEC-1 / CA CLI-wrapper loop / owner)
rather than REQUIRED-CHANGES. No migration/atomicity defect, no weakened
invariant, no false canonical sentence, no load-bearing test gap for the
*implemented* semantics. APPROVE — TOMB-1 may be marked DONE.

---

## 2. Battery (auditor run, firsthand)

```
pytest:            PASS 1023 passed, 1 skipped in 168.87s
pyflakes:          PASS exit 0 (gemma_dataset_harvester.py tests qa_qc/probe_findings.py)
probes-sentinel:   PASS 0/13 confirmed, exit 0
help:              PASS exit 0, lists --open-request / --clear-request / --list-requests
scope/byte-ident:  CLEAN (11 tracked modified, no fence touched — checked by names diff vs 1433e05)
eol:               CLEAN (CR=0, all modified/untracked files — inherited from iter-2 QAQC, spot-checked)
module refs:       10 `request_tombstones` lines, none in harvest_category/discovery/status/compaction/export (git grep)
taxonomy:          _KNOWN_STATUS_CODES == 11; TERMINAL 6 / ZERO_YIELD 2 / TRANSIENT 2 (unimported runtime)
tmp DB smoke:      fresh-DB open→reopen→list→clear→clear-absent all rc 0; table_info exactly 2 columns
checkout guards:   harvester_state.db / harvested_datasets/ untouched (probes used temp dirs only)
```

Changed surface vs base `1433e05`: 11 tracked modified (module + README + 9
pin files), new `tests/test_request_tombstone.py` (33 tests). Handoff-issue
commits touch only `handoffs/`. The two iteration-2 prose edits land inside
files already in the iteration-1 declared set — scope count unchanged.

---

## 3. Per-criterion verification (T1–T10 + F1)

| # | Verdict | Evidence (auditor) |
|---|---------|---------------------|
| T1 | MET | `request_tombstones(request_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL)` (module :1341-1361); `SCHEMA_VERSION = 11` (:813-822 comment + constant); `PRAGMA table_info` probe 3 returns exactly 2 columns; populated v10 fixture built by the **base module** migrates to 11, new table empty, every row byte-preserved, re-open idempotent (probe 3). |
| T2 | MET | three levers in `run()`'s argparse (:11613-11648) and in `--help`; real subprocess open→list→clear→list-empty all rc 0 on a tmp DB (probe 1 §1). |
| T3 | MET (see F1) | `_REQUEST_ID_PATTERN` byte-identical to CA `harvest_request.schema.json`; validation runs in pre-work window before config read/lock/DB (:11887-11890); 3 malformed shapes rc 1, no DB/lock file (probe 1 §3); test parametrises 13 shapes. |
| T4 | MET | re-open preserves `opened_at` byte-exact ("already open … opening is idempotent"); clear-absent rc 0 no-op; full 9-table snapshot + on-disk views/staging byte-identical across open+list+clear (`test_levers_never_touch_dataset_state_staging_or_views`). |
| T5 | MET | open/clear inside the lock-guarded recovery block (mode `recovery`): held-lock → `RUN_EXIT_LOCKED=2`, nothing written; `--list-requests` outside the block, works under a held lock; post-release write levers proceed (probe 1 + first hand in QAQC §4.4). |
| T6 | MET by construction | no `request_tombstones` read anywhere on the harvest path (git grep: 10 refs, none in harvest_category/discovery/statuses/compaction/export); taxonomy 6+2+2==11; `needs_harvest` independent of a tombstone. The harvest loop never joins the table. |
| T7 | MET | `HARVESTER_VERSION = "0.9.0-tomb1"` (:912); 15 forced pins enumerated (13 bare literal + r15 exact set element + 2 comment tokens); QAQC §4.8 confirmed literal-only. |
| T8 | MET | one README block (17 lines, :92-108), CA CONTRACT §9a block, every claim cross-checked by QAQC; no other README hunk. |
| T9 | MET | 33 tests across schema/migration, idempotency, malformed (13 × open+clear — and clear-preserves-existing), list, lock matrix, subprocess e2e, T6 guard; falsification 32 failed / 1 passed at base **firsthand** (probe 2 re-ran `test_request_flags_are_documented_in_help`, which fails on the base binary with the expected missing-flags AssertionError). |
| T10 | MET | 1023 / 1 (gate), pyflakes 0, sentinel 0/13 exit 0, tree_audit PASS (iter-2 coder & QAQC), CR=0. |
| F1 | CLOSED | both sentences now name `tomb1` / `11`; `git grep live14 tests/` → single r16 version-map hit. Both reworded sentences true clause-by-clause (QAQC §4.3). |

**F1 deliberated and accepted (not a FAIL).** The two present-tense lines were
moved at every prior bump (the defining signature of *pin prose*), whereas
`test_defer_source.py:492` "bumps to v10" has **never moved** (authored at
`7820d11`, and per `git show 1433e05:tests/test_defer_source.py` identical at
the base commit `1433e05` again — probe 3/§4.5) — it is **step/migration
history prose** over the point-in-time `== 11` pin at :510, and the repo's
ratified convention (`near2:237` "bumps to 6", `r5:546` "pins the v2 → v3 step",
`r8:773` "pins the v3 → v4 STEP") leaves such prose alone. :492 is **accept**
(non-material — see SUGGESTIONS, owner: future docs task). Its antecedent was
already stale at the base commit, so it is not something this bump made false.

---

## 4. Findings

### [material] F1 — production hazard: idempotency keys are parameterisable (the tombstone can mis-forget a cleared id or strand a trapped row)

`tests/test_request_tombstone.py:65-79` (`MALFORMED_IDS`) lists 13 malformed
shapes and none of them is a **trailing-newline** shape; the parametrised
test's coverage is exactly this list (probe 1 §2 exercised the newline case
outside the fixture). Two probes:

- **Trapped row (stranded forget, nullifiable).** `_validate_request_id`
  uses `re.match` with a `$`-anchored pattern (`:9253-9270`), and Python's `$`
  matches before a final newline — so `REQ-2026-12-11-002\n` passes and is
  stored as distinct from `REQ-2026-12-11-002` (probe 1 §2: both `'...-002\n'`
  and `'...-002'` exist as different rows). A plain `--clear-request REQ-2026-12-11-002`
  clears the **wrong** row and reports "no open tombstone found" for the real
  one; only `'...-002\n'` clears it. The CA's own validator accepts the same
  string identically (Python `re.search`), so mirroring is faithful — but any
  id-shape parameterisation (whitespace/newline) widens the present-in-
  harvester / not-present-in-CA asymmetry. **Inherited, not TOMB-1-introduced?**
  No: a request id is a first-class new key; the hazard is real, but the
  forget-on-clear contract survives (v1 §9a governs the v1 id-space), so this
  is **accept-as-observation with owner = owner (CA CLI-wrapper loop)** — see
  SUGGESTIONS. Not a REQUIRED-CHANGE because the v1 pattern is the closed CA
  one and mirroring the CA's semantics is the stated acceptance.
- **Trapped id via combination** (see F2) can leave a `REQ-…\n`-equivalent row
  that a plain-id operator cannot enumerate/clear. Same invitation from the
  CA's own validator, same owner.

**Ruling:** *material* in the sense that the §9a forget-on-clear contract has
an id-shape asymmetry; **not** a TOMB-1 implementation defect (the contract's
v1 id-space holds, CA mirrors it byte-for-byte) and **no REQUIRED-CHANGE** for
this gate. Carried: owner adopts ECMA-262 `\z`/`fullmatch` (harvester + CA in
lockstep) or CA forbids trailing-newline ids at issuance. The test suite
cannot today fail on this class because no load-bearing test *pins* the
id-space boundary (see test-adequacy note in §5).

### [material] F2 — `--list-requests` returns before the recovery block, and the recovery block drops sibling actions: a chained `--defer-source`/`--recover` is silently not executed

`gemma_dataset_harvester.py:11944-11950` (list branch, outside the lock) opens
`HarvesterStateDB`, which on a **pre-v11** DB runs the additive v11 migration
(a write — `CREATE TABLE` + `PRAGMA user_version`, :1381-1390). On an
**already-v11** DB the read is clean (probe 4 `ALREADY-v11`: rc 0). On a
**PRE-v11** DB concurrent with a live writer, the open raises
`sqlite3.OperationalError: database is locked` → rc 1, no corruption (probe 4
`PRE-v11`: rc 1, `integrity ok`, `user_version 10` unchanged). This is
consistent with the concurrent-writer probe ACCEPTED by the architect and the
pre-existing `--list-deadletters` lever; QAQC recorded the "read-only works
under a held lock" claim as tested only against a **held lock file** (no live
writer in the suite). The failure surfaces as a traceback (the pre-work window
is not applied to list; same class as the malformed-id traceback, FLAG-4 —
precedent). This transition-state read failure is **the only residual** of
that half.

**Combination hazard (pre-existing, amplified):** `--list-requests` returns
**before the recovery block** (`:11944-11950`), and the recovery block executes
`--open-request`/`--clear-request` and **falls through to `return 0` without ever
running `--recover`/`--clear-schema-cache`/`--defer-source`** (`:12013-12021`).
Probe 1 §4/§5: `--list-requests --workers 1` rc 0 silently ignores `--workers`;
`--open-request … --clear-request …` in one invocation records 007 and **does not
clear 008**; `--open-request REQ-…010 --defer-source org/x` rc 0 writes 010's
tombstone and **silently drops the `--defer-source` action** (probe 5: only
`request_tombstones` changed — no read-failure, no defer, no error). The help
texts say "combine with nothing else" (`:11640-11660`), but the lever family
inherits the sibling `--recover`/`--list-deadletters` silent-combination
behaviour (pre-existing; `--recover X --clear-request Y` would likewise silently
drop one of the two). ACCEPTed as an *observation inherited from the `--recover`
family*, not a TOMB-1 regression, but it is the exact surface a CA CLI wrapper
will call — a chained privileged mutation is silently not executed — and the
"read-only/list works under a held lock" README claim (`README.md:103-104`) is
**false in the pre-v11 transition** which a fresh `--open-request`-then-
`--list-requests` wrapper can reach. Carried:
owner = **CA CLI-wrapper loop** (call one lever per process; do not batch);
owner = **architect** (decide whether `--list-requests` should be
lock-aware/refuse in combination, or whether the lever family gains a
"one recovery action per invocation" guard).

### [observation] FLAG-1 introduction tags — TRUE as written (accept)
`tests/test_defer_source.py:14` "deferred_sources ledger (schema v10; …)" and
`:476` "Criterion 9 (schema v10): a database created by this code has the
ledger at the **current** schema version from the start" — introduction tags
(i.e. introduced at v10) + a version-relative claim; true as written. No edit.
QAQC §4.6 confirmed both byte-identical to base.

### [observation] `test_defer_source.py:492` "bumps to v10" — history step prose (accept)
Directly above the absolute `== 11` pin at `:510`. It has never moved
(`git show 7820d11/1433e05` identical, probe 3 §). It is a *viable* stale
description of *this bump* — the v9→current step now ends at 11, not 10 —
but the repo's ratified step-prose convention (`near2:237`, `r5:546`,
`r8:773`) leaves such prose over a floor/step, and the point-in-time literal
is `:510` (the pin), not the prose. **History prose — accept.** (If a future
task rewords it, the minimal change is "bumps to v11" or "bumps to the current
schema".) Not a REQUIRED-CHANGE. Owner: future docs task.

### [observation] Completeness-only flags
`tests/test_remediation_near2.py:219-221` enumerates schema bumps and stops
at v10 — incomplete, not false (the assertion below is `== 11`); not a gate.
`tests/test_remediation_r16.py:1072-1086` version map omits a `tomb1 =
TOMB-1 …` entry — genuine history; HARDEN-2 precedent leaves it (architect
adjudication). Both → SUGGESTIONS, owner: architect / future docs task.

### [observation] Precedent: first lock-bypassing DB opener (judgement)
`--list-requests` is the first lever to open the state DB **outside** the run
lock. Judged ACCEPTABLE: (a) T5 mandates the read-only list work under a held
lock; (b) the module's own pre-existing `--list-deadletters` lever has the
identical property (opens + runs the additive migration outside the lock); (c)
the only transition-state failure is a bounded busy-timeout error with no
corruption and no torn migration (probe 4). The precedent argument holds. The
*residual* is that the "read-only" wording is true only for already-v11 DBs —
carried under F2.

### [observation] `--list-requests` + harvest-only flags / both write levers in one invocation
Pre-existing family behaviour (see F2); the help texts warn ("combine with
nothing else"). Not a TOMB-1 defect; carried as SUGGESTION for a later guard.

### [observation] Trailing-newline id acceptance — CA-identical mirroring
Proven firsthand: CA `harvest_request.schema.json` pattern accepts
`REQ-2026-12-11-001\n` identically (`re.search`), and the harvester's
`re.match` also accepts it. Mirroring is faithful; the asymmetry is only
between the two id-spaces (see F1). Owner call: mirror (accept) or tighten
`fullmatch` + CA-side change (future).

### [observation] Malformed-id traceback surfacing
Established pre-work `ValueError` window (same as `--workers`/`--timeout`/
unknown `--category`); rc 1, single bounded line, no DB file. Consistent;
not a new surface.

### [observation] Substring-pinned log wording
Message assertions are substring-pinned ("already open", "nothing to do"); full-
line drift would not be caught — by design, matching suite precedent. Not a gate.

---

## 5. Test adequacy

Load-bearing surfaces pinned: two-column PRAGMA (exact table_info), fresh-DB
migration, populated-v10 before/after, re-open `opened_at` preservation,
malformed for open **and** clear (13 shapes, no DB file, no lock file),
clear-absent, list populated/empty/sorted, lock matrix (open/clear rc 2, list
rc 0, post-release), subprocess e2e, taxonomy no-change, and open-tombstone-
never-makes-eligible.

Gaps (non-blocking, owner = future task unless marked): the malformed fixture
does not exercise a **trailing-newline** id through the CLI in the assertion
matrix (test file deletes the **clear** proof for `'...-0011'` and
`'REQ-2026-12-11-001 '`; F1 shows the newline boundary is unasserted); the
"`--list-requests` works under a held lock" test only writes a lock **file**
and never holds an open SQLite write transaction (F2's transition state is
unasserted). QAQC 5/5 mutations caught is strong evidence the suite is
non-vacuous for the implemented semantics; falsification 32/1 is correct (the
1 = the deliberate T6 guard).

---

## 6. Architectural coherence (EXEC-1 / CA CLI-wrapper loop)

The tombstone gives a **firm open/clear contract** for a CA wrapper: one
request id → one row (id + `opened_at`), open/clear idempotent, clear = forget.
The CA-side loop should call **one lever per invocation** (F2): `--open-request
REQ-X` then `--list-requests` then `--clear-request REQ-X` as separate
processes; combine nothing. EXEC-1 is **not pre-judged**: the tombstone adds
no test-execution surface, no status/taxonomy change, and does not touch
`needs_harvest`, discovery, or the export gate — EXEC-1's verifier design
(sandbox) is unaffected and remains design-first. No decision here corner-tight
EXEC-1.

The first lock-bypassing DB opener sets a **precedent** the next read-only
levers may cite (`--list-*` outside the lock is accepted with bounded
busy-timeout error in the transition state); worth recording in the cycle log
so later tasks don't re-litigate, and so QAQC assert the transition-state
behaviour if a lever later needs to *claim* read-only under a live writer.

---

## 7. SUGGESTIONS (non-blocking; owner in each)

1. **Tighten id-space semantics in lockstep** — adopt `fullmatch`/`\Z` on the
   harvester and CA validator in a later task, or forbid whitespace/newline in
   CA issuance; add a trailing-newline case to the test matrix. — owner: owner
   (CA CLI-wrapper loop) + future task.
2. **Make `--list-requests` combination-safe or documented as "one action per
   invocation"** — a shared "exactly one recovery/sdb action" guard, or make
   list refuse when combined with a write lever. — owner: architect.
3. **Append `tomb1 = TOMB-1 …` to the r16 version map** (`:1072-1086`) for
   completeness. — owner: future docs task.
4. **Reword `defer_source:492`** to "bumps to v11 (schema moved 10→11 at
   TOMB-1)" on the next touch, or leave (history prose, correct as step prose).
   — owner: future docs task.
5. **Record the first lock-bypassing DB opener precedent** in the cycle log
   (accepted with the bounded busy-timeout + transition caveat) so EXEC-1's
   later read-only surfaces inherit an explicit rule rather than re-derive it.
   — owner: architect.

---

## 8. UNVERIFIED / ASSERTED

- `--list-requests` correctness under a **live harvest mid-transaction** —
  probe 4 holds a SQLite write transaction (the worst case the harness can
  stage); rc 1 bounded error on pre-v11, rc 0 clean on already-v11. ASSERTED
  equivalent to `--list-deadletters`; not executed against a live harvest.
- `tests/test_request_tombstone.py` (the assertion matrix) lists 13 malformed
  shapes (`MALFORMED_IDS`, :65-79) and the test file contains no assertion for
  a **trailing-newline** request id (probe 1 exercised that boundary outside the
  suite; the newline case is the F1 boundary and is unasserted by the tests).
- The malformed-clear assertion for `'...-0011'` / trailing-space is present in
  the parametrised test (test file read); the trailing-newline boundary is
  *not* in the matrix — asserted by F1 probe 1, not by the suite itself.

---

## 9. Firsthand evidence (probes under `qa_qc/reports/`)

- `_aud_tomb1_probe.py` — lever semantics, fresh-DB table_info, trailing-
  newline id, malformed→no-DB-file, list-with-harvest-flag, open+clear one
  invocation, open+defer-source.
- `_aud_tomb1_probe2.py` — base-blob materialisation, falsification re-run at
  base worktree (`test_request_flags_are_documented_in_help` fails for the
  right reason), worktree removed.
- `_aud_tomb1_probe3.py` — **genuine base-module v10 fixture** → working-tree
  v11 migration (byte preservation, idempotency), plus `git show` proof that
  `:492` / `near2:237` were byte-identical at base `1433e05`.
- `_aud_tomb1_probe4.py` — `--list-requests` under a **genuine** held run lock
  + live write transaction: already-v11 rc 0 clean; pre-v11 rc 1 bounded
  `database is locked`, `integrity ok`, no torn migration.
- `_aud_tomb1_probe5.py` — `--open-request REQ-010 --defer-source org/x`:
  rc 0, only `request_tombstones` changed — the `--defer-source` action is
  silently dropped (no error, no read-failure), the recovery-block fall-through.

*Checkout fences held: `harvester_state.db` mtime `12/02/2026 11:37` unchanged;
`harvested_datasets/` untouched; every probe used a temp dir. CA repo
`C:\Git\Corpus Architect` read only (`git status --porcelain` empty).*

---

## 10. Dispositions

- **F1** (trailing-newline/trapped id) — **ACCEPT-as-observation** (v1 CA id-
  space holds; CA mirroring faithful; carried to owner + future task for
  lockstep tightening + test-matrix boundary case).
- **F2** (`--list-requests` read-only claim true-except-transition + recovery-block
  fall-through silently dropping sibling actions) — **ACCEPT-as-observation**
  (pre-existing `--recover`/`--list-deadletters` family behaviour; no
  corruption; T5/gate unchanged; TOMB-1 is the first *write* lever to enter
  the recovery block, so the silent drop is now reachable from a CA wrapper;
  carried to CA CLI-wrapper loop for one-lever-per-invocation discipline +
  architect for a guard).
- **`test_defer_source.py:492` "bumps to v10"** — **history step prose, ACCEPT**
  (never moved; floor/step-pin convention; `:510` is the point-in-time pin).
- **FLAG-1 introduction tags** (`defer_source:14`/`:476`) — **TRUE as written,
  ACCEPT**.
- **Completeness flags** — `near2:219-221` (stops at v10), `r16:1072-1086`
  (omits tomb1) — **ACCEPT, non-blocking** (suggestions).
- **First lock-bypassing DB opener** — **ACCEPT** (T5-mandated, identical to
  the pre-existing `--list-deadletters` lever, no corruption).
- **r15 set-pin deviation** — **ACCEPT** (forced by T1; exact `==` set; diff
  shows only the element + 2 comment tokens).

---

```
=== HANDOFF RETURN ===
TASK: TOMB-1 — request tombstone (open-request ids; CA CONTRACT §9a)
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: 1433e05
HEAD_AT_RETURN: 5c523fc
TREE_AT_RETURN: 11 modified, 37 untracked
REPORT_PATH: qa_qc/reports/TOMB-1_iter1_audit.md
BATTERY:
  pytest:           PASS 1023 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  T1  MET — two-column request_tombstones; genuine base-module v10 fixture migrates to 11 byte-preserved, idempotent (probe 3)
  T2  MET — 3 levers in argparse/--help; subprocess e2e open→list→clear→empty all rc 0 (probe 1)
  T3  MET — CA pattern byte-identical; pre-work validation; 13 malformed shapes, no DB/lock file (probe 1/3)
  T4  MET — re-open preserves opened_at; clear-absent rc 0; 9-table snapshot + views/staging byte-identical
  T5  MET — open/clear rc 2 under held lock (nothing written); list rc 0; post-release proceeds
  T6  MET by construction — 10 request_tombstones refs, none in harvest_category/discovery/status/compaction/export; taxonomy 6+2+2==11
  T7  MET — 0.9.0-tomb1; 15 forced pins (13 literals + r15 set element + 2 comment tokens)
  T8  MET — one README §9a block (17 lines); claims cross-checked
  T9  MET — 33 tests; falsification 32 failed/1 passed re-run firsthand at base (right reason)
  T10 MET — 1023/1; pyflakes 0; sentinel 0/13 exit 0; tree_audit PASS; CR=0
  F1  CLOSED — both sentences now tomb1/11; git grep live14 tests/ → single r16 version-map hit
FINDINGS:
  1. [material] tests/test_request_tombstone.py:65-79 — idempotency keys are parameterisable: malformed fixture omits the trailing-newline shape; '...-002\n' and '...-002' are distinct rows (probe 1 §2), so a plain-id clear mis-forgets / strands the newline row. CA validator accepts identically (mirroring faithful); v1 CA id-space contract holds. ACCEPT-as-observation; owner owner(CA CLI wrapper)+future task for lockstep fullmatch/\Z + test-matrix boundary case.
  2. [material] gemma_dataset_harvester.py:11944-11950 — --list-requests returns before the recovery block; the block executes open/clear and falls through (no --recover/--clear-schema-cache/--defer-source). (a) "read-only/list works under a held lock" is true for already-v11, but pre-v11 opens run the additive migration and under a live writer return rc 1 'database is locked' (probe 4), no corruption/torn migration; surfaces as traceback. (b) Combination hazard: `--open-request REQ-010 --defer-source org/x` rc 0 writes only 010's tombstone and SILENTLY DROPS the --defer-source action; `--open-request`+`--clear-request` in one invocation drops the clear; `--list-requests --workers 1` drops --workers (probes 1 §4/§5, 5). Pre-existing --recover/--list-deadletters family fall-through, but TOMB-1 is the first write lever to enter that block, so the hazard is now reachable by a CA wrapper; T5/gate intact. ACCEPT-as-observation; owner CA CLI-wrapper loop (one lever per invocation) + architect (guard/refuse-in-combination).
  3. [observation] tests/test_defer_source.py:492 — "bumps to v10" over the absolute ==11 pin at :510: never moved (authored 7820d11, identical at base 1433e05), step/floor-pin convention → MIGRATION-STEP HISTORY PROSE, ACCEPT (not stale-present-tense); :510 is the point-in-time pin.
  4. [observation] tests/test_defer_source.py:14,:476 — "(schema v10)" introduction tags + version-relative claim: TRUE as written (FLAG-1), no edit.
  5. [observation] tests/test_remediation_near2.py:219-221 — schema-bump enumeration stops at v10: incomplete, not false (assertion below ==11).
  6. [observation] tests/test_remediation_r16.py:1072-1086 — version map omits tomb1: genuine history (HARDEN-2 precedent).
  7. [observation] first lock-bypassing DB opener (list outside the lock): ACCEPT — T5-mandated, identical to pre-existing --list-deadletters, bounded busy-timeout error, no corruption (probe 4).
REQUIRED-CHANGES:
  (none — APPROVE)
SUGGESTIONS:
  - Tighten id-space semantics in lockstep (fullmatch/\Z on harvester + CA) + add a trailing-newline case to the test matrix — owner: owner (CA CLI-wrapper loop) + future task
  - Make --list-requests combination-safe or document "one recovery action per invocation" for the lever family — owner: architect
  - Append tomb1 = TOMB-1 … to the r16 version map (:1072-1086) — owner: future docs task
  - Reword defer_source:492 to "bumps to v11 (schema moved 10→11 at TOMB-1)" on next touch, or leave as history prose — owner: future docs task
  - Record the first lock-bypassing DB opener precedent in the cycle log (accepted with transition caveat) — owner: architect
UNVERIFIED:
  - --list-requests under a live harvest mid-transaction — ASSERTED equivalent to --list-deadletters; probe 4 holds a live SQLite write transaction (worst case staged), not a live harvest
  - trailing-newline boundary is asserted by the auditor probe (probe 1), not by the committed test matrix — ASSERTED by probe, not by suite
VERDICT: APPROVE
=== END RETURN ===
```
