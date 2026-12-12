# ID-LOCKSTEP-1 iteration 1 — CODER report (cross-repo)

## 1. Header

| Field | Value |
|---|---|
| Task | ID-LOCKSTEP-1 — request-id full-match lockstep (harvester + Corpus Architect) |
| Role | CODER |
| Mode | A (repo access) |
| Issued handoff | `handoffs/ID-LOCKSTEP-1_coder_handoff.md` (binding) |
| Dispatch base | harvester `a43c5ad` (only diff vs recorded base `7d0997b` is the handoff file — `git diff --stat 7d0997b a43c5ad` = `handoffs/ID-LOCKSTEP-1_coder_handoff.md | 206 +`) |
| Recorded bases | harvester `7d0997b` (baseline 1239 passed/1 skipped — RE-CONFIRMED firsthand below); CA `e2f2981` (baseline 59 passed — RE-CONFIRMED firsthand below) |
| Date | 2026-12-12 |
| Trees at return | harvester 9 modified + 1 untracked (this report); CA 3 modified / 0 untracked; BOTH UNCOMMITTED |

## 2. Commands run + trimmed output (verbatim key lines)

Pre-edit baselines (both recorded values reproduced before any edit):

```
harvester: python -m pytest tests -q      -> 1239 passed, 1 skipped in 180.75s
CA:        python -m pytest tests -q      -> 59 passed in 0.53s
```

Post-edit battery:

```
harvester: python -m pytest tests -q
  -> 1243 passed, 1 skipped in 186.50s (0:03:06)          [1239 prior unweakened + 4 new]
harvester: python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
  -> pyflakes-exit=0                                       [no output]
harvester: python gemma_dataset_harvester.py --help  (> $null)
  -> help-exit=0
harvester: python qa_qc/probe_findings.py --expect-fixed
  -> "PROBES COMPLETE: 0/13 suspected defects confirmed." / "SENTINEL: all probes fixed (0 confirmed) - exit 0"
  -> sentinel-exit=0
harvester: python qa_qc/probe_findings.py                 [default; NOT a gate per README §9]
  -> "PROBES COMPLETE: 0/13 suspected defects confirmed." -> default-exit=1
harvester: python qa_qc/tree_audit.py --expect <9 files> --allow-untracked qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md
  -> "byte-identity: PASS" / "eol: PASS" / "TREE AUDIT: PASS" / audit-exit=0
CA:        python -m pytest tests -q
  -> 63 passed in 0.65s                                    [59 prior unweakened + 4 new]
CA:        python -c "import json,jsonschema; [Draft202012Validator.check_schema(...)...]"
  -> "schemas compile" / ca-schemas-exit=0
CR byte-scan (both repos, all modified+untracked files):
  -> C:\Git\Dataset Harvester scanned 9 ... CR-offenders CLEAN (CR=0)
  -> C:\Git\Corpus Architect scanned 3 ... CR-offenders CLEAN (CR=0)
orphan python processes: (Get-Process python).Count -> 0
```

Newline-id CLI probe (real subprocess against a TEMP config, never the checkout DB):

```
python gemma_dataset_harvester.py --config $cfg --open-request "REQ-2026-12-12-001`n"
  -> ValueError: --open-request: "REQ-2026-12-12-001
  " is not a valid request id - expected the Corpus Architect pattern
    ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$ (REQ-YYYY-MM-DD-NNN)
  -> open-nl-exit=1 ; db-exists=False ; lock-exists=False
python ... --clear-request "REQ-...`n"   -> clear-nl-exit=1 ; no DB
python ... --open-request  "REQ-2026-12-12-001" -> open-plain-exit=0 ("recorded open-request tombstone")
python ... --list-requests               -> list-exit=0 ("REQUEST REQ-2026-12-12-001 opened_at=...")
python ... --clear-request plain         -> clear-plain-exit=0 ; final-rows 0 (nothing stranded)
temp dir removed: temp-removed=True
```

## 3. Per-criterion table

| Criterion | Verdict | Evidence (observed) |
|---|---|---|
| A1 harvester fullmatch | MET | `gemma_dataset_harvester.py:10237` `if not _REQUEST_ID_RE.fullmatch(value):` (old `.match` site gone — grep `"_REQUEST_ID_RE.match(value)"` = 0 hits); `_REQUEST_ID_PATTERN` :10225 unchanged shared spelling `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$`; block comment :10213-10223 + docstring :10229-10236 name the fullmatch enforcement, ID-LOCKSTEP-1 lockstep and the TOMB-1 finding-1 hazard |
| A2 boundary tests | MET | `tests/test_request_tombstone.py` section 3b: `test_trailing_newline_id_rejected_before_any_work` (ValueError both levers, no DB/lock), `test_cli_subprocess_trailing_newline_id_exits_1_without_db` (rc==1 pinned), `test_boundary_whitespace_and_embedded_newline_ids_rejected_plain_accepted` (10 shapes rejected: trailing `\n`/`\n\n`/`\r\n`/space/tab, leading space/tab/newline, 2 embedded newlines; plain accepted); existing 13 shapes untouched — collect `-k malformed_ids_rejected` -> `13/37 tests collected`; file run: 37 passed |
| A3 hazard closed | MET | `test_newline_id_cannot_strand_a_tombstone_row`: open plain -> 1 row; open newline -> ValueError, rows unchanged; clear newline -> ValueError, rows unchanged; clear plain -> `assert _tombstone_rows(db_path) == []` — no stranded newline row possible (passes; fails at base, §6) |
| A4 version + forced pins | MET | `gemma_dataset_harvester.py:970` `HARVESTER_VERSION = "0.9.0-idlock1"` + history annotation :958-967; 16 test pins moved 1:1 (FORCED_PINS in §9); post-sweep `git grep guard1` in tests = 0 hits; residue = only module:942 (LEVER-GUARD-1 history prose, stays per precedent) |
| A5 harvester battery | MET | 1243 passed, 1 skipped (1239 prior + 4 new, none weakened); pyflakes exit 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate); `--help` exit 0; tree_audit PASS exit 0; CR=0; falsification at 7d0997b in a worktree (never stash) with the hazard reproduced, worktree removed; newline-id CLI probe rc 1 / no DB (§2) |
| B1 CA schema description | MET | `schemas/harvest_request.schema.json` request_id `pattern` line UNCHANGED (diffstat: schema = 1 changed line, the description only); description now states: full-string contract (no trailing newline/whitespace), harvester enforces fullmatch (ID-LOCKSTEP-1), jsonschema `$` accepts one trailing newline (known artifact), CA implementation MUST full-match/normalize — pinned by `test_harvest_request_schema_description_states_the_full_match_contract` |
| B2 CA boundary tests | MET | `tests/test_schemas.py`: `test_request_id_pattern_is_the_shared_ecma_spelling` (pattern literal == shared ECMA spelling), `test_request_id_full_match_intent` (`re.fullmatch` — plain accepted, 9 padded shapes incl. `\n` rejected), `test_jsonschema_dollar_artifact_accepts_the_newline_id` (jsonschema 4.26.0 ACCEPTS the newline id — 0 errors — with pattern-rejection controls for space/leading-space/extra-digit); both behaviors pinned |
| B3 CA contract note | MET | `docs/HARVEST_HANDOFF.md` §2 (after the jsonc block): "**`request_id` full-match contract (ID-LOCKSTEP-1, 2026-12-12).**" paragraph — full-match contract, harvester fullmatch safety net, jsonschema `$` artifact, byte-identical lockstep; diffstat +13/0, no other doc change |
| B4 CA battery | MET | `python -m pytest tests -q` -> 63 passed (59 prior + 4 new; diff of tests/test_schemas.py has 0 deleted lines — existing tests unweakened); both schemas compile (exit 0); CR=0 (scan §2) |
| C1 lockstep | MET | `idlock_c1_check.py` observed: `CA pattern: '^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$'` == `HV pattern: ...` -> `identical : True`; harvester enforces fullmatch (`fullmatch enforced: True | old .match site gone: True`); CA documents intent+artifact (B1/B2/B3); newline row impossible (A3 test + §2 CLI probe) |

## 4. Firsthand checks

- 4.1 jsonschema artifact measured, not assumed: jsonschema 4.26.0, Python 3.14.6 —
  `list(REQUEST_VALIDATOR.iter_errors(request_id + "\n"))` -> 0 errors (accepted),
  trailing-space -> 1 pattern error, leading-space -> 1, extra digit -> 1. The pin
  asserts exactly these observed values.
- 4.2 Python `$` semantics measured: `re.match(pat, "REQ-2026-12-12-001\n")` -> truthy
  (hazard), `re.fullmatch(pat, same)` -> None (fix), `re.fullmatch(pat, plain)` -> truthy.
- 4.3 Pre-edit suites re-run firsthand before editing: harvester 1239/1, CA 59 — match
  the handoff's recorded baselines exactly.
- 4.4 Checkout-data fence: `harvester_state.db` mtime 12/02/2026 and `harvested_datasets/`
  mtime 12/07/2026 — untouched today (probes/tests used tmp_path/TEMP configs only).
- 4.5 `--help` exit 0 re-verified post-edit; probe sentinel 0/13 exit 0.
- 4.6 CA repo has a `qa_qc/` dir; per the handoff's carve-out ("new evidence may live in
  the harvester report ... or a CA qa_qc/reports/ note — declare it"), ALL evidence is
  declared to live in THIS harvester report; no CA-side evidence file was created,
  keeping the CA tree at exactly its 3 declared modifications.

## 5. Scope / byte-identity / EOL / coverage

- Harvester: `git status --porcelain` = exactly the 9 expected modified files
  (module + 8 test-pin files incl. test_request_tombstone.py) + 1 untracked (this report).
  `tree_audit.py` (scope + byte-identity vs HEAD for all 902 tracked files + EOL):
  **TREE AUDIT: PASS**, exit 0. Fenced set (probes, categories.yaml, configs, README,
  cycle log, .github, pyproject, requirements, live/ configs, all other tests) —
  content-identical to HEAD per the audit.
- CA: `git status --porcelain` = exactly `docs/HARVEST_HANDOFF.md`,
  `schemas/harvest_request.schema.json`, `tests/test_schemas.py` (3 modified, 0 untracked).
  Everything else (README, LICENSE, .gitattributes, attempt_record.schema.json, pyproject,
  ci.yml, .gitignore, fixtures, cycle log, docs/CONTRACT.md) untouched.
- EOL: CR=0 in every modified/untracked text file in BOTH repos (§2 scan).
- Coverage: NOT RUN — not part of this handoff's battery (README §7.1 allows N/A).
- No orphan processes (0 python); my TEMP dirs (idlock-cli-probe, idlock-hazard,
  idlock-falsify-wt worktree) all removed. One-off falsification/C1 scripts live in
  the shared approved temp area (`%TEMP%\opencode\idlock_falsify_probe.py`,
  `idlock_c1_check.py`), outside both repos — not repo orphans. Pre-existing worktrees
  listed by `git worktree list` (defer_iter2_base_…, dup_check_base_…, harden1/2, …)
  predate this task and belong to earlier cycles; not touched.

## 6. Falsification results

`git worktree add --detach %TEMP%\idlock-falsify-wt 7d0997b`, modified
`tests/test_request_tombstone.py` copied in, run against the PRE-FIX module:

```
python -m pytest tests/test_request_tombstone.py -q -k "newline or strand or boundary or version"
  -> 5 failed, 32 deselected
  FAILED test_version_constants_follow_the_bump                      (base pins guard1 — expected)
  FAILED test_trailing_newline_id_rejected_before_any_work           E Failed: DID NOT RAISE ValueError
  FAILED test_cli_subprocess_trailing_newline_id_exits_1_without_db  E assert 0 == 1   (base ACCEPTED the id)
  FAILED test_boundary_whitespace_and_embedded_newline_ids_rejected_plain_accepted  E DID NOT RAISE
  FAILED test_newline_id_cannot_strand_a_tombstone_row               E DID NOT RAISE
```

Hazard reproduced directly at base (`idlock_falsify_probe.py`, base module):

```
base version: 0.9.0-guard1
open plain rc 0
open NEWLINE id rc 0
rows after both opens: ["'REQ-2026-12-12-001'", "'REQ-2026-12-12-001\\n'"]
clear plain rc 0
STRANDED rows after plain clear: ["'REQ-2026-12-12-001\\n'"]
HAZARD REPRODUCED AT BASE
```

The four new tests fail at base for the right reason (the `.match` validator accepted
"REQ-…\n", opened the distinct row and stranded it) and pass post-fix. Worktree removed
(`git worktree remove --force`, exit 0; never `git stash`), temp DB dir removed.

## 7. Failures / findings this iteration

None. All A1–A5, B1–B4, C1 met with observed evidence; both batteries green.

## 8. Open flags for the next role (QAQC / auditor)

- The `$` inside `_REQUEST_ID_PATTERN` is intentionally REDUNDANT under fullmatch — it
  persists as the byte-identical shared contract string (handoff A1 + C1). Do not read
  it as a leftover `.match` dependence.
- The CA artifact test pins jsonschema 4.26.0 ACCEPTING the newline id. If QAQC upgrades
  jsonschema, that test failing is the designed alarm, not a regression to "fix".
- `module:942` (`LEVER-GUARD-1 -> "0.9.0-guard1"`) is history prose and stays per the
  LEVER-GUARD-1 sweep precedent (module:936 precedent).
- The newline CLI probe shows the multi-line echo of the bad id in the traceback
  (message quotes the raw value) — bounded and single ValueError; TOMB-1's "bounded
  single-line message" claim refers to the message construction (fixed flag/pattern text
  + the supplied value), unchanged semantics from T3.

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: ID-LOCKSTEP-1 — request-id full-match lockstep (harvester + CA)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7d0997b (harvester) / e2f2981 (CA)
HEAD_AT_RETURN: a43c5ad / e2f2981
TREE_AT_RETURN: harvester 9 modified/1 untracked; CA 3 modified/0 untracked
REPORT_PATH: qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md
BATTERY:
  harvester-pytest: PASS 1243 passed, 1 skipped
  harvester-pyflakes: PASS exit 0
  harvester-sentinel: PASS exit 0 (0/13 confirmed)
  harvester-help:   PASS exit 0
  ca-pytest:        PASS 63 passed
  ca-schemas:       PASS compile
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  A1 MET — module:10237 _REQUEST_ID_RE.fullmatch(value); pattern :10225 shared spelling; comments :10213-10223 + docstring name ID-LOCKSTEP-1 + hazard
  A2 MET — test_request_tombstone.py 3b: newline rc==1+no DB/lock; plain accepted; 8 whitespace + 2 embedded-newline shapes rejected; 13/37 malformed still collected, 37 passed
  A3 MET — test_newline_id_cannot_strand_a_tombstone_row: 1 row plain, newline open/clear ValueError, clear plain -> table empty; passes
  A4 MET — HARVESTER_VERSION :970 "0.9.0-idlock1"; 16 test pins moved 1:1 (list below); grep guard1 in tests -> 0 hits
  A5 MET — 1243/1 post-edit; pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not gate); --help 0; tree_audit PASS; CR=0; falsification 5 failed at 7d0997b worktree (removed), newline probe rc 1 no DB
  B1 MET — schema pattern line unchanged (diff: description 1 line); contract note incl. jsonschema `$` artifact + MUST full-match/normalize; pinned by description test
  B2 MET — test_request_id_full_match_intent (re.fullmatch: plain ok, 9 padded incl. "\n" rejected) + test_jsonschema_dollar_artifact_accepts_the_newline_id (4.26.0 accepts newline, rejects space shapes — both pinned)
  B3 MET — docs/HARVEST_HANDOFF.md §2 full-match contract note (+13 lines, pattern/harvester/artifact/lockstep); no other doc change
  B4 MET — ca-pytest 63 passed (59 prior, 0 deleted lines in test_schemas.py); schemas compile exit 0; CR=0
  C1 MET — idlock_c1_check.py: CA pattern == HV pattern ('^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$') -> identical True; fullmatch enforced; newline row impossible (A3 + CLI probe rc 1)
FILES_CHANGED:
  - gemma_dataset_harvester.py — _validate_request_id .match -> re.fullmatch + ID-LOCKSTEP-1/hazard comments (block 10213-10223, docstring) + HARVESTER_VERSION -> 0.9.0-idlock1 + version history annotation
  - tests/test_request_tombstone.py — T8 docstring, 3b boundary+hazard tests (4 new), 3 pins
  - tests/test_defer_source.py / test_duplicate_report.py / test_exclusion_durability.py / test_exec1a_payload_census.py / test_exec1b_io_exec.py / test_remediation_r16.py / test_remediation_r6.py — forced version pins only (13 lines)
  - Corpus Architect: schemas/harvest_request.schema.json — request_id description ONLY (full-match contract + artifact; pattern untouched)
  - Corpus Architect: tests/test_schemas.py — ID-LOCKSTEP-1 section, 4 new tests (additive)
  - Corpus Architect: docs/HARVEST_HANDOFF.md — §2 full-match contract note
FORCED_PINS:
  - gemma_dataset_harvester.py:970 — "0.9.0-guard1" -> "0.9.0-idlock1" (the bump; new annotation :958-967 added; module:942 LEVER-GUARD-1 history prose STAYS)
  - tests/test_request_tombstone.py:31 — prose T7 "0.9.0-guard1" -> "0.9.0-idlock1"
  - tests/test_request_tombstone.py:185 — prose "the guard1 build" -> "the idlock1 build"
  - tests/test_request_tombstone.py:187 — literal -> "0.9.0-idlock1"
  - tests/test_defer_source.py:30 — prose "guard1 pins here" -> "idlock1 pins here"
  - tests/test_defer_source.py:320 — literal -> "0.9.0-idlock1"
  - tests/test_duplicate_report.py:185 — literal -> "0.9.0-idlock1"
  - tests/test_exclusion_durability.py:563 — prose "the guard1 marker" -> "the idlock1 marker"
  - tests/test_exclusion_durability.py:567 — literal -> "0.9.0-idlock1"
  - tests/test_exec1a_payload_census.py:30 — prose "bump (0.9.0-guard1)" -> "(0.9.0-idlock1)"
  - tests/test_exec1a_payload_census.py:703 — prose "the guard1 build" -> "the idlock1 build"
  - tests/test_exec1a_payload_census.py:706 — literal -> "0.9.0-idlock1"
  - tests/test_exec1b_io_exec.py:36 — prose B8 "0.9.0-guard1" -> "0.9.0-idlock1"
  - tests/test_exec1b_io_exec.py:837 — prose "the guard1 build" -> "the idlock1 build"
  - tests/test_exec1b_io_exec.py:840 — literal -> "0.9.0-idlock1"
  - tests/test_remediation_r16.py:1087 — literal -> "0.9.0-idlock1"
  - tests/test_remediation_r6.py:434 — literal -> "0.9.0-idlock1"
  - tests/test_lever_guard.py — ENUMERATED: no version token present (grep 0 hits), nothing to pin
  - prose sweep post-move: git grep "guard1" -- gemma_dataset_harvester.py tests qa_qc/probe_findings.py -> ONLY module:942 (history); git grep "0.9.0" -- pyproject/README/configs -> packaging 0.9.0 untouched (fenced byte-identical)
TESTS_ADDED: 4 harvester + 4 CA
APPROACH:
  The hazard (TOMB-1 finding 1) is Python re's `$` accepting one trailing newline under
  .match, so "REQ-…\n" and the plain id stored as distinct tombstone rows and a plain-id
  clear stranded the newline row. The load-bearing fix is the harvester validator:
  _validate_request_id now uses _REQUEST_ID_RE.fullmatch while _REQUEST_ID_PATTERN keeps
  the shared ECMA-`$` spelling byte-identical to the CA schema (lockstep). The CA schema
  is NOT tightened (ECMA portability); instead its request_id description states the
  full-string contract, names the harvester fullmatch safety net and the known jsonschema
  `$` artifact. Four harvester boundary/hazard tests pin rejection (rc 1, no DB/lock) and
  strand-impossibility; four CA tests pin the pattern spelling, the re.fullmatch intent,
  the jsonschema artifact (acceptance of the newline id, measured on 4.26.0) and the
  contract note in schema + docs. Version moved to 0.9.0-idlock1 with 16 travelling pins.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Confirm the CA artifact test's jsonschema-version dependence is acceptable as a pinned
    alarm (4.26.0 accepts the newline id; a tightening release fails the pin by design).
  - The redundant `$` under fullmatch — verify it is read as the shared contract string,
    not dead anchor cleanup fuel.
  - Confirm history prose module:942 correctly stays (guard1) and only :970 moved.
UNVERIFIED:
  - None — every battery line above was executed and read from output in this session.
VERDICT: DONE
=== END RETURN ===
```
