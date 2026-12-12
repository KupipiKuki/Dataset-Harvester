# ID-LOCKSTEP-1 iteration 1 — QAQC report (cross-repo)

## 1. Header

| Field | Value |
|---|---|
| Task | ID-LOCKSTEP-1 — request-id full-match lockstep (harvester + Corpus Architect) |
| Role | QAQC (MiniMax M3.1 Flash — distinct family from the coder, Qwen3.8 Flash) |
| Mode | A (repo access) |
| Issued handoff | `handoffs/ID-LOCKSTEP-1_qaqc_handoff.md` (binding) — read in full; task contract `handoffs/ID-LOCKSTEP-1_coder_handoff.md` |
| Coder report read | `qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md` (verbatim §3 of the QAQC handoff) |
| Bases | harvester `7d0997b` (baseline 1239 passed / 1 skipped) · CA `e2f2981` (baseline 59 passed) |
| HEAD at QAQC return | harvester `0177521` · CA `e2f2981` (no commits made in either repo by me) |
| Tree at QAQC return | harvester 9 modified + 4 untracked · CA 3 modified + 0 untracked |
| Date | 2026-12-12 |
| Python | 3.14.6 (win32) · jsonschema 4.26.0 (CA) · pytest 9.2.0 |
| **Evidence location** | ALL CA evidence lives in THIS harvester report, per the handoff carve-out ("CA evidence may go in the harvester report or a CA `qa_qc/reports/` note — declare it"). **No CA-side file was created**; the CA tree remains at exactly its 3 declared modifications. |
| **Files I created (harvester only, all under `qa_qc/reports/`)** | `ID-LOCKSTEP-1_iter1_qa.md` (this report), `ID-LOCKSTEP-1_iter1_qaqc_probe.py` (CLI boundary probe), `ID-LOCKSTEP-1_iter1_qaqc_hazard.py` (base-vs-fixed hazard reproducer). No source/test/probe/config file was touched. |

---

## 2. Commands run + trimmed output (verbatim key lines)

All commands run by me in this session. `cwd` = the repo named.

### 2.1 Harvester battery

```
PS> cd "C:\Git\Dataset Harvester"; python -m pytest tests -q
1243 passed, 1 skipped in 180.65s (0:03:00)          <- run 1
1243 passed, 1 skipped in 170.37s (0:02:50)          <- run 2 (independent re-run)
1244 tests collected in 0.82s
SKIPPED [1] tests\test_remediation_r15.py:402: could not import 'dataset_freshness_auditor': No module named 'dataset_freshness_auditor'
   (pre-existing optional-module skip; unrelated to this task; skip count unchanged 1 vs the 1239/1 baseline)

PS> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
PYFLAKES_EXIT=0            (no output)

PS> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENTINEL_EXIT=0

PS> python qa_qc/probe_findings.py                # default; exit code is NOT a gate (README 9)
PROBES COMPLETE: 0/13 suspected defects confirmed.
DEFAULT_EXIT=1

PS> python gemma_dataset_harvester.py --help > $null
HELP_EXIT=0

PS> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_exec1a_payload_census.py
 M tests/test_exec1b_io_exec.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_request_tombstone.py
?? qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md
?? qa_qc/reports/ID-LOCKSTEP-1_iter1_qaqc_hazard.py
?? qa_qc/reports/ID-LOCKSTEP-1_iter1_qaqc_probe.py
?? qa_qc/reports/ID-LOCKSTEP-1_iter1_qa.md

PS> git diff --stat 7d0997b
 gemma_dataset_harvester.py              |  29 ++-
 handoffs/ID-LOCKSTEP-1_coder_handoff.md | 206 ++++++++++++++++
 handoffs/ID-LOCKSTEP-1_qaqc_handoff.md  | 419 ++++++++++++++++++++++++++++++++
 tests/test_defer_source.py              |   4 +-
 tests/test_duplicate_report.py          |   2 +-
 tests/test_exclusion_durability.py      |   4 +-
 tests/test_exec1a_payload_census.py     |   6 +-
 tests/test_exec1b_io_exec.py            |   6 +-
 tests/test_remediation_r16.py           |   2 +-
 tests/test_remediation_r6.py            |   2 +-
 tests/test_request_tombstone.py         | 106 +++++++-
 11 files changed, 767 insertions(+), 19 deletions(-)
(the two handoff/*.md entries are the ISSUED-handoff commits  a43c5ad / 0177521, i.e. workflow,
 not task work.  git diff --stat HEAD == the same 9 task files only.)

PS> python qa_qc/tree_audit.py --expect "<the 9 task files>" --allow-untracked "qa_qc/reports/"
=== TREE AUDIT ===
repo: C:\Git\Dataset Harvester
[1] SCOPE      tracked modified : 9 (expected 9)   scope: PASS
               untracked        : 3 (all allowed)   untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
               checked 903 tracked file(s); the only changes are the 9 declared file(s)
               byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
               checked 12 text file(s), 0 binary skipped      eol: PASS
=== VERDICT ===  TREE AUDIT: PASS        TREE_AUDIT_EXIT=0
```

### 2.2 Corpus Architect battery

```
PS> cd "C:\Git\Corpus Architect"; python -m pytest tests -q
...............................................................          [100%]
63 passed in 0.43s          CA_PYTEST_EXIT=0
63 tests collected in 0.15s

PS> python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile        CA_SCHEMA_EXIT=0

PS> git status --porcelain
 M docs/HARVEST_HANDOFF.md
 M schemas/harvest_request.schema.json
 M tests/test_schemas.py
(3 modified, 0 untracked — `git status --porcelain --untracked-files=all` identical)

PS> git diff --stat e2f2981
 docs/HARVEST_HANDOFF.md             | 13 ++++++
 schemas/harvest_request.schema.json |  2 +-
 tests/test_schemas.py               | 80 +++++++++++++++++++++++++++++++++++++
 3 files changed, 94 insertions(+), 1 deletion(-)
```

### 2.3 EOL (CR) byte-scan — both repos

```
harvester (all 9 modified + 3 untracked text files): CR=0 for every file   scanned 11 (pre-report) / 12 (post-report)
CA (all 3 modified files)                          : CR=0 for every file   scanned 3
CR-offenders: CLEAN (CR=0) in BOTH repos.
```

### 2.4 Orphan / temp census (end of session)

```
python processes (Get-Process python).Count           -> 0
git worktree list | Select-String idlock              -> (empty; the falsification worktree is removed)
git stash list                                       -> stash@{2026-12-04 ...} only  (PRE-EXISTING, 2026-12-04, commit 8bb744c,
                                                      an ancestor of 7d0997b; NOT created by this task — no stash was taken by me)
%TEMP%\idlock_qaqc_* dirs                            -> (none; all my temp dirs removed)
%TEMP%\opencode\idlock_qaqc_falsify_wt               -> removed (git worktree remove --force, exit 0)
```

---

## 3. Per-criterion table

| Criterion | Verdict | Evidence (observed) |
|---|---|---|
| **A1** harvester fullmatch | **MET** | `gemma_dataset_harvester.py:10245` `if not _REQUEST_ID_RE.fullmatch(value):` (the old `_REQUEST_ID_RE.match(value)` site is gone — `git grep "_REQUEST_ID_RE.match"` = 0 hits). `_REQUEST_ID_PATTERN` at `:10233` is the UNCHANGED shared spelling `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$`. New block comment `:10222-10231` + docstring `:10238-10244` name the fullmatch enforcement, the ID-LOCKSTEP-1 lockstep, the TOMB-1 finding-1 hazard, and the byte-identical shared-contract role of the redundant `$`. My CLI probe (§4.1) observed rc 1 + no DB + no lock for the newline id, rc 0 for the plain id, and rc 1 for every whitespace/embedded-newline shape. |
| **A2** boundary tests | **MET** | `tests/test_request_tombstone.py` section 3b (`:351-439`): `test_trailing_newline_id_rejected_before_any_work` (ValueError from BOTH levers, no DB, no lock), `test_cli_subprocess_trailing_newline_id_exits_1_without_db` (rc == 1 pinned), `test_boundary_whitespace_and_embedded_newline_ids_rejected_plain_accepted` (AST-counted `BOUNDARY_REJECTED_IDS` = **10** shapes: trailing `\n`/`\n\n`/`\r\n`/space/tab, leading space/tab/newline, 2 embedded newlines; plain id accepted, exactly one row). The pre-existing `MALFORMED_IDS` list is **AST-counted = 13 entries and byte-unchanged**; `-k malformed_ids_rejected` → **13 passed / 24 deselected**; whole file → **37 passed**. |
| **A3** hazard closed | **MET** | `test_newline_id_cannot_strand_a_tombstone_row` (`:421-439`) replays the hazard: open plain → 1 row; open newline → ValueError, rows unchanged; clear newline → ValueError, rows unchanged; clear plain → `assert _tombstone_rows(db_path) == []`. I replayed it (37 passed) AND independently reproduced the hazard at base and its absence at the fix (§4.2, §6). |
| **A4** version + forced pins | **MET** | `HARVESTER_VERSION = "0.9.0-idlock1"` at `gemma_dataset_harvester.py:970`; the new history annotation at `:958-966`; the pre-existing LEVER-GUARD-1 history prose at `:942` correctly STAYS. Forced-pin census: exactly **17 removed lines** contain `guard1` — 1 module bump + **16** test pins (9 literal `assert` lines + 7 travelling prose lines), matching the coder's FORCED_PINS list 1:1 with no extra and none missed. Prose sweep: `git grep -n "guard1"` over module+tests+`qa_qc/probe_findings.py` → **only `gemma_dataset_harvester.py:942`** (history). `tests/test_lever_guard.py` holds **0** version tokens (coder's "nothing to pin" claim confirmed). Packaging: `pyproject.toml:55 version = "0.9.0"` — untouched and byte-identical (tree_audit byte-identity PASS over 903 tracked files). |
| **A5** harvester battery | **MET** | 1243 passed / 1 skipped (two independent runs, 180.65 s and 170.37 s); pyflakes exit 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate); `--help` exit 0; tree_audit PASS exit 0; CR=0; falsification worktree at `7d0997b` (never stash) — all 4 new tests fail there for the right reason (§6); my own CLI probe (rc 1 / no DB / no lock). |
| **B1** CA schema description | **MET** | `schemas/harvest_request.schema.json:12` `"pattern": "^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"` — **byte-unchanged** vs `e2f2981` (the diff shows ONE changed line and it is the `description`). The new description states: full-string contract (no leading/trailing whitespace, no trailing newline); the ECMA-portable `$` kept (ECMA `$` is end-of-input); the known Python-`jsonschema` `$` artifact (one trailing newline accepted, so schema validation alone does NOT enforce the contract); the harvester `re.fullmatch` safety net; and "the CA implementation MUST enforce full-match (e.g. Python re.fullmatch) or normalize ids before issuing them". No `\Z` anywhere (grep `\Z` in both patterns → False). |
| **B2** CA boundary tests | **MET** | 4 new tests in `tests/test_schemas.py` (`:376-454`), all 4 pass. `test_request_id_pattern_is_the_shared_ecma_spelling` pins the literal shared spelling; `test_request_id_full_match_intent` pins `re.fullmatch` intent (plain accepted; **AST-counted 8** padded shapes incl. the newline id rejected); `test_jsonschema_dollar_artifact_accepts_the_newline_id` pins the artifact (jsonschema ACCEPTS the newline id; the space/leading-space/extra-digit controls ARE rejected at the `pattern` keyword); `test_harvest_request_schema_description_states_the_full_match_contract` pins the note. I measured the artifact independently (§4.6): jsonschema **4.26.0**, newline id → **0 errors (ACCEPTED)**, every control shape → 1 error with `validator == "pattern"`. |
| **B3** CA contract note | **MET** | `docs/HARVEST_HANDOFF.md:89-100`, inside §2 ("## 2. The request" at `:21`; the next heading "## 3. Mapping to the harvester" is at `:102`). The note states the full-match contract, the ECMA-portable `$`, the jsonschema `$` artifact, the harvester `re.fullmatch` safety net, the MUST-full-match/normalize obligation on the CA, and the byte-identical lockstep. Every sentence is true against my measurements. Diffstat +13/0; no other doc line changed (diffstat shows exactly one file, one hunk). |
| **B4** CA battery | **MET** | `python -m pytest tests -q` → **63 passed** (59 prior + 4 new); `git diff e2f2981 -- tests/test_schemas.py` contains **0 deleted lines** (additive only) → the existing 59 are unweakened; both schemas compile (exit 0); CR=0 in all 3 CA files; `schemas/attempt_record.schema.json` byte-identical (empty diff); `pyproject.toml` version `0.1.0` unchanged (no CA version bump, as required). |
| **C1** lockstep | **MET** | The two patterns are **literally identical** (compared as strings): HV `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$` == CA `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$` → IDENTICAL: True; neither contains `\Z`. The harvester enforces `fullmatch` (`:10245`). The CA documents the intent + the artifact (B1/B2/B3). A newline id cannot create a distinct harvester tombstone row — proven by my CLI probe (newline open → rc 1, rows unchanged) and by the base-vs-fixed hazard reproducer (§4.2, §6). |

---

## 4. Firsthand checks (one subsection per handoff §5 item)

### 4.1 (A1) fullmatch + my CLI probe — **PASS**

I wrote my own probe (`qa_qc/reports/ID-LOCKSTEP-1_iter1_qaqc_probe.py`, real subprocesses, private temp dir, never the checkout DB). Observed output:

```
tmp dir: C:\Users\jmc53\AppData\Local\Temp\idlock_qaqc_probe_61jd5o2e
[OK  ] open-newline rc==1 :: rc=1
[OK  ] open-newline stderr names the rejection
[OK  ] open-newline created NO db
[OK  ] open-newline created NO lock
[OK  ] clear-newline rc==1 :: rc=1
[OK  ] clear-newline created NO db
[OK  ] clear-newline created NO lock
[OK  ] open-plain rc==0 :: rc=0
[OK  ] open-plain created the db
[OK  ] open-plain -> exactly one row :: [('REQ-2026-12-12-001', '2026-12-12T19:14:46.966675+00:00')]
[OK  ] open-plain row id is the PLAIN id (no newline suffix)
[OK  ] re-open-newline rc==1 :: rc=1
[OK  ] re-open-newline added NO row :: [('REQ-2026-12-12-001', ...)]
[OK  ] clear-newline rc==1 :: rc=1
[OK  ] clear-newline removed NO row
[OK  ] list-requests rc==0 :: rc=0
[OK  ] list-requests shows exactly ONE request line :: ['REQUEST REQ-2026-12-12-001 opened_at=...']
[OK  ] list-requests shows the PLAIN id (no newline suffix)
[OK  ] list-requests header count == 1 :: ['OPEN REQUESTS (1):']
[OK  ] shape[trailing-newline]     rejected rc==1 / NO db / NO lock
[OK  ] shape[trailing-double-newline] rejected rc==1 / NO db / NO lock
[OK  ] shape[trailing-crlf]         rejected rc==1 / NO db / NO lock
[OK  ] shape[trailing-space]        rejected rc==1 / NO db / NO lock
[OK  ] shape[trailing-tab]          rejected rc==1 / NO db / NO lock
[OK  ] shape[leading-space]         rejected rc==1 / NO db / NO lock
[OK  ] shape[leading-tab]           rejected rc==1 / NO db / NO lock
[OK  ] shape[leading-newline]       rejected rc==1 / NO db / NO lock
[OK  ] shape[embedded-newline-1]    rejected rc==1 / NO db / NO lock
[OK  ] shape[embedded-newline-2]    rejected rc==1 / NO db / NO lock
[OK  ] clear-plain rc==0
[OK  ] clear-plain -> table EMPTY (nothing stranded) :: []
checkout harvester_state.db exists: True mtime: 1796229448.0
tmp removed: True
PROBE RESULT: PASS (all checks)     PROBE_EXIT=0
```

Transcription note on my own probe: the FIRST run of my probe reported one FAIL — `list-requests shows only the plain id` — because my assertion was `NEWLINE.strip() not in stdout`, and `NEWLINE.strip()` *is* the plain id. That was a bug in MY assertion, not in the code. I corrected the probe to count `REQUEST ` lines and compare the id token exactly, and re-ran: all checks PASS. Both the bug and the correction are mine; no task file was touched.

Cross-check of the rejection message (real CLI, observed):

```
ValueError: --open-request: "REQ-2026-12-12-001
" is not a valid request id - expected the Corpus Architect pattern ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$ (REQ-YYYY-MM-DD-NNN)
```

The raw value is echoed verbatim, so a newline id produces a two-line stderr. This is the PRE-EXISTING message construction (unchanged code path, unchanged since T3) — see FLAG-3.

### 4.2 (A2/A3) boundary + hazard replay — **PASS**

* `-k malformed_ids_rejected` → **13 passed, 24 deselected** (the 13 pre-existing malformed shapes all still rejected; the `MALFORMED_IDS` list is AST-counted at 13 and byte-unchanged in the diff).
* Whole file → **37 passed**; whole suite → **1243 passed, 1 skipped**.
* `test_newline_id_cannot_strand_a_tombstone_row` passes post-fix (see the pytest run above; it is one of the 37).
* Independent hazard reproducer (`qa_qc/reports/ID-LOCKSTEP-1_iter1_qaqc_hazard.py`), run against both checkouts:

```
########## AT BASE (7d0997b worktree) ##########
version: 0.9.0-guard1
validator uses: match (PRE-FIX)
open plain rc 0
open NEWLINE id rc 0
rows after both opens: [('REQ-2026-12-12-001',), ('REQ-2026-12-12-001\n',)]
clear plain rc 0
rows after plain clear: [('REQ-2026-12-12-001\n',)]
HAZARD REPRODUCED: the newline row was STRANDED

########## AT FIXED (working tree) ##########
version: 0.9.0-idlock1
validator uses: fullmatch
open plain rc 0
open NEWLINE id rc 1
rows after both opens: [('REQ-2026-12-12-001',)]
clear plain rc 0
rows after plain clear: []
NO HAZARD: the newline id never became a row
```

### 4.3 (A4) forced pins + prose sweep + version grep + packaging — **PASS**

```
$ git diff HEAD | Select-String -Pattern "^-.*guard1"   -> 17 lines (1 module bump + 16 test pins)
 1. -HARVESTER_VERSION = "0.9.0-guard1"                                   module:970
 2. -9. SCHEMA_VERSION 11 / HARVESTER_VERSION guard1 pins here ...        test_defer_source.py:30
 3. -    assert sidecar["harvester_version"] ... == "0.9.0-guard1"        test_defer_source.py:320
 4. -    assert report["harvester_version"] ... == "0.9.0-guard1"         test_duplicate_report.py:185
 5. -    """Criterion 7: HARVESTER_VERSION is the guard1 marker ...       test_exclusion_durability.py:563
 6. -    assert gh.HARVESTER_VERSION == "0.9.0-guard1"                    test_exclusion_durability.py:567
 7. -- E7  version pins follow the bump (0.9.0-guard1).                    test_exec1a_payload_census.py:30
 8. -    """E7: the code-state marker is the guard1 build ...              test_exec1a_payload_census.py:703
 9. -    assert gh.HARVESTER_VERSION == "0.9.0-guard1"                    test_exec1a_payload_census.py:706
10. -- B8  HARVESTER_VERSION == "0.9.0-guard1".                           test_exec1b_io_exec.py:36
11. -    """B8: the code-state marker is the guard1 build ...              test_exec1b_io_exec.py:837
12. -    assert gh.HARVESTER_VERSION == "0.9.0-guard1"                    test_exec1b_io_exec.py:840
13. -    assert gh.HARVESTER_VERSION == "0.9.0-guard1"                    test_remediation_r16.py:1087
14. -    assert manifest["run"]["harvester_version"] ... == "0.9.0-guard1" test_remediation_r6.py:434
15. -T7. HARVESTER_VERSION == "0.9.0-guard1", SCHEMA_VERSION == 11.       test_request_tombstone.py:31
16. -    """T7/T1 pins: the code-state marker is the guard1 build ...     test_request_tombstone.py:185
17. -    assert gh.HARVESTER_VERSION == "0.9.0-guard1"                    test_request_tombstone.py:187

$ git grep -n "guard1" -- gemma_dataset_harvester.py tests qa_qc/probe_findings.py
gemma_dataset_harvester.py:942:# LEVER-GUARD-1 -> "0.9.0-guard1" (TOMB-1 auditor finding 2, owner
   -> ONLY the history prose; module/tests/probes are otherwise clean.
$ git grep -n "0\.9\.0" -- pyproject.toml README.md configs .github requirements.txt
pyproject.toml:55:version = "0.9.0"     -> packaging 0.9.0 untouched (byte-identical per tree_audit)
$ git grep -n "0\.9\.0" -- tests/test_lever_guard.py   -> 0 hits (coder's "nothing to pin" confirmed)
```

Each pin is a minimal 1:1 literal/prose substitution. No test assertion was loosened, deleted or skipped to accommodate the bump: every moved line still asserts the SAME thing about the same object, with only the version token swapped.

### 4.4 (A5) harvester battery + falsification — **PASS** (falsification detail in §6)

Battery in §2.1. 1243/1 twice; pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1; `--help` exit 0; tree_audit PASS; CR=0; checkout data fence untouched (`harvester_state.db` mtime **12/2/2026 11:37:28 AM**, `harvested_datasets/` mtime **12/7/2026 12:49:55 AM**, 162 files — identical before and after every one of my runs).

### 4.5 (B1) CA schema — pattern byte-unchanged, diff description-only — **PASS**

```
$ git diff e2f2981 -- schemas/harvest_request.schema.json
-      "description": "Stable identity minted by the Corpus Architect."
+      "description": "Stable identity minted by the Corpus Architect. FULL-STRING contract (ID-LOCKSTEP-1, 2026-12-12): ...
$ git show e2f2981:schemas/harvest_request.schema.json | grep '"pattern"'
      "pattern": "^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$",      <- unchanged
```
The diff contains **exactly one** changed line pair, and it is the `description`. The `pattern` line is untouched.

### 4.6 (B2) CA full-match-intent + jsonschema-artifact tests — **PASS** (version-dependence ruled ACCEPTABLE)

The 4 new CA tests, selected by name: `4 passed, 59 deselected`.

My independent measurement of the artifact (not the test's own output):

```
python 3.14.6 | jsonschema 4.26.0
pattern      : '^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$'
base id      : 'REQ-2026-12-11-001'
plain        jsonschema_errors= 0 | pattern_kw_errs= 0 | re.fullmatch= True  | re.match= True
newline      jsonschema_errors= 0 | pattern_kw_errs= 0 | re.fullmatch= False | re.match= True   <- ARTIFACT (jsonschema ACCEPTS)
double-nl    jsonschema_errors= 1 | pattern_kw_errs= 1 | re.fullmatch= False | re.match= False
crlf         jsonschema_errors= 1 | pattern_kw_errs= 1 | re.fullmatch= False | re.match= False
trail-space  jsonschema_errors= 1 | pattern_kw_errs= 1 | re.fullmatch= False | re.match= False
lead-space   jsonschema_errors= 1 | pattern_kw_errs= 1 | re.fullmatch= False | re.match= False
extra-digit  jsonschema_errors= 1 | pattern_kw_errs= 1 | re.fullmatch= False | re.match= False
embedded-nl  jsonschema_errors= 1 | pattern_kw_errs= 1 | re.fullmatch= False | re.match= False
```

The pin is truthful and non-vacuous: the newline id is ACCEPTED by jsonschema 4.26.0 (0 errors) while `re.fullmatch` rejects it — the exact divergence the handoff asks to be pinned. The control shapes ARE rejected at the `pattern` keyword, so the pin cannot pass for the wrong reason (a broken pattern would reject the newline id too).

**Ruling on the version-dependence — ACCEPT (as the binding design decision requires).** The pin is a deliberate alarm: a future jsonschema that tightens `$` to end-of-input turns the test red, which is the designed signal to re-review the contract note. Note for the auditor: the CA's dev dependency is `jsonschema>=4,<5` (`.github/workflows/ci.yml` → `pip install -e ".[dev]"`), so CI installs the newest 4.x — the alarm is live, not theoretical. This is the architect's binding call and it is correctly implemented; it is recorded as FLAG-1, not a failure.

### 4.7 (B3) CA doc note — **PASS**

The note sits at `docs/HARVEST_HANDOFF.md:89-100`, inside §2 ("## 2. The request" `:21` → "## 3. Mapping to the harvester" `:102`). No other doc line changed (diffstat: one file, +13/−0, one hunk). Each claim checked against observation:

| Claim in the note | Verified by |
|---|---|
| the id must match the pattern as the **full string** | my CLI probe: every padded shape rejected, plain accepted |
| the schema keeps the ECMA-portable `$` anchors (ECMA `$` is end-of-input) | `schemas/harvest_request.schema.json:12` unchanged; ECMA-262 `$` without `m` is end-of-input |
| Python `jsonschema` evaluates the pattern with Python `re`, whose `$` accepts one trailing newline | my measurement above (newline → 0 errors) |
| the harvester enforces `re.fullmatch` as the safety net | `gemma_dataset_harvester.py:10245` + my probe |
| a newline-carrying id is refused before any state is written | probe: rc 1, NO db, NO lock |
| it can never strand a request tombstone row | base-vs-fixed hazard reproducer (§4.2) |
| the two repos keep this pattern byte-identical in lockstep | literal string comparison → IDENTICAL: True |

### 4.8 (B4) CA battery + existing-59 unweakened — **PASS**

63 passed; both schemas compile (exit 0); `git diff e2f2981 -- tests/test_schemas.py` contains **0 deleted lines**; `schemas/attempt_record.schema.json` byte-identical; `pyproject.toml` version `0.1.0` unchanged (no CA version bump, as the handoff requires); CA tree = 3 modified / 0 untracked.

### 4.9 (C1) lockstep — **PASS**

```
HV RAW : _REQUEST_ID_PATTERN = r"^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"
CA RAW : "pattern": "^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$",
HV PAT : [^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$]
CA PAT : [^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$]
IDENTICAL: True
HV has \Z: False      CA has \Z: False
```

Harvester fullmatch enforced (`_REQUEST_ID_RE.fullmatch` at `:10245`; old `.match` site gone). A newline id cannot create a distinct harvester tombstone row (probe + base-vs-fixed reproducer).

### 4.10 (no regression / scope / truthfulness) — **PASS**

* **Harvester guard untouched & still working** — spot-replay via the REAL CLI:
  * multi-action refusal: `--open-request X --clear-request Y` → `ValueError: one action lever per invocation: --open-request + --clear-request are mutually exclusive actions … (LEVER-GUARD-1)`, **rc 1**.
  * guard ORDER preserved: `--open-request "<newline>" --defer-source org/x` → the request-id guard fires FIRST (`… is not a valid request id`), **rc 1**.
  * neither created a DB or a lock (`db exists: False`, `lock exists: False`).
  * `tests/test_lever_guard.py` + `tests/test_exec1b_io_exec.py` → **193 passed** (this is the io_exec happy-path file plus the guard file).
* **Executor / census untouched** — `git diff HEAD -- gemma_dataset_harvester.py` has exactly **three hunks**: the version-history annotation (`:955-970`), the `_validate_request_id` block comment (`:10222-10231`), and the validator body/docstring (`:10237-10245`). No change in the guard, the executor, the census, or the IO-exec surface.
* **Only ONE write path to a tombstone row** — `_record_request_tombstone` / `_delete_request_tombstone` are called only at `:13227` / `:13229`, which are downstream of the pre-work validation at `:13092-13095`. There is no bypass route for an unvalidated id.
* **CA** — `schemas/attempt_record.schema.json` untouched; only the 3 declared files changed; no other CA test touched.
* **No `print()`** — `git diff HEAD | grep -c '^+.*\bprint('` = **0** (harvester); `git diff e2f2981 | grep -c '^+.*\bprint('` = **0** (CA). (The harvester also carries a pre-existing permanent AST guard pinning zero `print()` calls in the module — `tests/test_static_ast_sites.py` / `tests/test_remediation_r16.py` — and it passes.)
* **Every added comment/docstring/note is TRUE** — I read each one and checked it against observation:
  * module `:10223-10231` — "validation below is re.fullmatch, NOT re.match" ✓; "Python's `$` inside re.match accepts a single trailing newline" ✓ (measured: `re.match` truthy, `re.fullmatch` None); "…were DISTINCT stored rows - a plain-id clear stranded the newline row" ✓ (base reproduction); "the `$` stays … byte-identical to the CA schema pattern, redundant under fullmatch" ✓; "rejected before any lock/DB work" ✓.
  * module `:958-966` (version annotation) — "…enforces re.fullmatch instead of re.match" ✓; "The shared CA schema pattern keeps its ECMA-portable spelling" ✓; "the CA documents the full-match contract and pins the jsonschema $ artifact" ✓; "No other behavior change; schema stays 11" ✓ (`SCHEMA_VERSION = 11`, `:955`).
  * module `:10238-10244` (docstring) — "bounded single-line message, raised before any lock/DB work" ✓ (the message text is one f-string; the echoed *value* may contain a newline — see FLAG-3); "Returns the id unchanged when valid" ✓.
  * `--help` text `:12819-12821` — "REQUEST_ID must match ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$ (malformed ids are rejected before any DB work)" — TRUE under fullmatch, and now *more* accurate than under `.match`.
  * `tests/test_request_tombstone.py` T8 docstring `:31-40` — each sentence matches the observed behaviour ✓.
  * CA test-file section comment `:376-390` and the four test docstrings — each matches my measurement ✓ (including "jsonschema 4.26.0 evaluates the ECMA-`$` pattern with Python re, so \"…\\n\" is ACCEPTED while the full-match contract rejects it").
* **No behaviour change beyond the fullmatch rejection** — the only semantic delta in the product code is `.match` → `.fullmatch` in one predicate. The version string and comments are non-semantic.

---

## 5. Scope / byte-identity / EOL / coverage

| Check | Result | Evidence |
|---|---|---|
| Harvester scope | **CLEAN** | `git status --porcelain` = exactly the 9 declared task files (module + 8 test files) + 4 untracked evidence files, all under `qa_qc/reports/`. tree_audit `[1] SCOPE` → scope PASS / untracked PASS. |
| Harvester byte-identity | **CLEAN** | tree_audit `[2]` checked **903** tracked files; the only changes are the 9 declared files. Every fenced item (probes, `categories.yaml`, configs, README, cycle log, `.github`, pyproject, requirements, `live/` configs, all other tests) is content-identical to HEAD. |
| Harvester EOL | **CLEAN** | tree_audit `[3]` → 12 text files checked, **CR = 0**; independent byte-scan: CR=0 in all 11 files present before this report was written. |
| CA scope | **CLEAN** | `git status --porcelain --untracked-files=all` = exactly `docs/HARVEST_HANDOFF.md`, `schemas/harvest_request.schema.json`, `tests/test_schemas.py`; **0 untracked** (I created no CA file — declared). |
| CA byte-identity | **CLEAN** | `git diff --stat e2f2981` shows only those 3 files; `schemas/attempt_record.schema.json`, README, LICENSE, .gitattributes, pyproject, ci.yml, .gitignore, fixtures, docs/CONTRACT.md and the other tests are unchanged. |
| CA EOL | **CLEAN** | CR=0 in all 3 CA files. |
| Coverage | **NOT RUN** | Not part of this handoff's battery; README §7.1 allows N/A. Not claimed by the coder either. |
| Orphans / temp | **CLEAN** | 0 python processes; falsification worktree removed (`git worktree remove --force`, exit 0); all my temp dirs removed; `git stash list` holds only a **pre-existing** 2026-12-04 stash (commit `8bb744c`, an ancestor of `7d0997b`) — no stash was taken by the coder or by me for this task. |

**Stray artifacts outside both repos (declared, not repo orphans):** the shared approved temp area `%TEMP%\opencode\` contains `idlock_c1_check.py`, `idlock_falsify_probe.py` (the coder's one-offs) and `idlock_probe.py`, `idlock_qaqc_part1.md`, `idlock_qaqc_part2.md` (not written by me — they predate my first command by ~30 s and carry another session's timestamps; they are outside both repositories and do not affect the trees, the byte-identity audit, or the verdict). No file of mine was left outside `qa_qc/reports/`.

---

## 6. Falsification results (git worktree at `7d0997b`, never `git stash`)

```
PS> git worktree add --detach %TEMP%\opencode\idlock_qaqc_falsify_wt 7d0997b
HEAD is now at 7d0997b bookkeeping: LEVER-GUARD-1 DONE at e2b5ba8 ...
WORKTREE_ADD_EXIT=0
PS> Copy-Item "<repo>\tests\test_request_tombstone.py" "<wt>\tests\test_request_tombstone.py" -Force
   (base module confirmed: :961 HARVESTER_VERSION = "0.9.0-guard1";
                           :10222 if not _REQUEST_ID_RE.match(value):)
PS> python -m pytest tests/test_request_tombstone.py -q -k "trailing_newline_id_rejected_before_any_work or
   cli_subprocess_trailing_newline_id_exits_1_without_db or boundary_whitespace_and_embedded_newline_ids_rejected_plain_accepted
   or newline_id_cannot_strand_a_tombstone_row"

E       Failed: DID NOT RAISE ValueError
tests\test_request_tombstone.py:432: Failed
FAILED tests/test_request_tombstone.py::test_trailing_newline_id_rejected_before_any_work
FAILED tests/test_request_tombstone.py::test_cli_subprocess_trailing_newline_id_exits_1_without_db
FAILED tests/test_request_tombstone.py::test_boundary_whitespace_and_embedded_newline_ids_rejected_plain_accepted
FAILED tests/test_request_tombstone.py::test_newline_id_cannot_strand_a_tombstone_row
4 failed, 33 deselected in 3.94s
```

**All four new tests fail at the pre-fix base, and for the RIGHT reason.** The captured stdout of the failing hazard test shows the mechanism directly — TWO "recorded open-request tombstone" lines at base (the plain id AND the newline id), i.e. the old `.match` validator accepted the newline id and opened the distinct second row; the assertion `pytest.raises(ValueError)` therefore does not raise. The base module's own line is `if not _REQUEST_ID_RE.match(value):` (`:10222`), confirming the old `.match` dependence.

The 5th failure the coder reports (`test_version_constants_follow_the_bump`) is the forced version pin: the base module pins `"0.9.0-guard1"` while the copied test asserts `"0.9.0-idlock1"`. I did not need to run it — the base value is visible at base `:961` — and it is a pin, not a hazard test.

The base module's hazard was additionally reproduced end-to-end by my own script (§4.2): two distinct rows, and the newline row **STRANDED** after a plain-id clear.

Cleanup: `git worktree remove --force <wt>` → exit 0; path no longer exists; `git worktree list` shows no `idlock` entry; temp DB dir removed. `git stash list` unchanged.

---

## 7. Failures

**None.** No A/B/C criterion is unmet, the newline hazard is closed and independently proven unreachable, no existing test was weakened beyond the declared forced pins, there is no scope drift, no false doc sentence, EOL is clean, there are no orphans, and the coder's report does not overclaim substance.

### Claim audit — the coder's report vs what the output shows

Every substantive claim in `qa_qc/reports/ID-LOCKSTEP-1_iter1_coder.md` reproduces. Three **citation-level** inaccuracies were found (no effect on any criterion; recorded for the orchestrator's claim audit, NOT failures):

| Coder report says | Observed | Nature |
|---|---|---|
| §3 A1 / §9: fullmatch at `gemma_dataset_harvester.py:10237`; `_REQUEST_ID_PATTERN` at `:10225`; block comment `:10213-10223`; docstring `:10229-10236` | fullmatch at **`:10245`**; pattern at **`:10233`**; block comment **`:10222-10231`**; docstring **`:10238-10244`** | stale line numbers, uniformly 8 low (the coder's numbers correspond to the module state before the 9-line version annotation was added). The code IS the claimed code, just 8 lines further down. The architect's own dispatch observation (10245 / 10233) matches reality. |
| §3 A4 / §9: "history annotation :958-967" | the annotation is **`:958-966`** (9 lines) | off-by-one on a range end. |
| §3 B2 / §9: "9 padded shapes incl. `\n` rejected" (CA `test_request_id_full_match_intent`) | the tuple has **8** entries (AST-counted) | count off by one. The harvester side's "10 shapes" IS correct (AST-counted 10). |
| §5: tree_audit "for all 902 tracked files" | **903** at my HEAD (`0177521`) | the +1 is the QAQC handoff committed after the coder's return — correct at the time, superseded now. |
| §2: CR scan "scanned 9" | 9 modified + the coder's own untracked report = 10 files present then | count quibble; substance (CR=0 everywhere) verified by tree_audit + my own byte-scan. |

---

## 8. Open flags for the next role (auditor) — judgment calls, explicitly NOT failures

* **FLAG-1 — the CA artifact pin is version-dependent (ACCEPT).** `test_jsonschema_dollar_artifact_accepts_the_newline_id` asserts that jsonschema **4.26.0** ACCEPTS the newline id. The CA dev dependency is `jsonschema>=4,<5` and CI installs the newest 4.x, so a future 4.x that tightens `$` to end-of-input turns the CA suite red until the contract note is re-reviewed. This is precisely the "pinned alarm" the binding design decision asks for and the coder flagged it. I rule it ACCEPTABLE (the pin cannot pass for the wrong reason — the control shapes are still rejected at the `pattern` keyword, so the test genuinely measures the artifact). The auditor should confirm the alarm is acceptable as a permanent CI-red risk, and might consider pinning `jsonschema==4.26.0` in the CA dev extras if a red CI is too costly — that would be a *new* task, not a change to ID-LOCKSTEP-1.
* **FLAG-2 — the redundant `$` is intentional.** `_REQUEST_ID_PATTERN` keeps `^…$` although `fullmatch` already anchors both ends. It is the byte-identical shared contract string required by A1 + C1, and the module comment (`:10227-10229`) says so. It must NOT be read as leftover `.match` dependence, and it must NOT be "cleaned up" into `\Z` in either repo (that would break the lockstep and the CA's ECMA portability).
* **FLAG-3 — the rejection message echoes the raw id verbatim, so a newline id yields a two-line stderr.** `ValueError: --open-request: "REQ-2026-12-12-001\n" is not a valid request id …`. The message CONSTRUCTION is unchanged (one f-string, fixed flag/pattern text + the supplied value) and the verbatim echo of the raw value is pre-existing T3 behaviour for every malformed id (e.g. an embedded-newline id echoed the same way before this task). The only new fact is that a *trailing* newline is now rejected rather than accepted. Bounded, single exception, exit 1 — but if the auditor wants strictly single-line stderr, that is a small, separate hardening item (escape/strip the echoed value), deliberately NOT done here because it would change the message semantics the TOMB-1 T3 work owns.
* **FLAG-4 — `module:942` history prose.** `gemma_dataset_harvester.py:942` still reads `LEVER-GUARD-1 -> "0.9.0-guard1"`. That is correct history prose (the LEVER-GUARD-1 annotation, per the LEVER-GUARD-1 sweep precedent at module:936); only `:970` moved to `0.9.0-idlock1`. The auditor should confirm the reading rather than "fix" it.
* **FLAG-5 — a second QAQC session's scratch files exist OUTSIDE both repos.** `%TEMP%\opencode\idlock_probe.py`, `idlock_qaqc_part1.md`, `idlock_qaqc_part2.md` are not mine (their timestamps precede my first command) and are not repo artifacts. The CA tree stays at exactly 3 modified / 0 untracked and the harvester tree at 9 modified + 4 declared untracked, so this is hygiene only; the orchestrator may wish to sweep the shared temp area before the next cycle.
* **FLAG-6 — pre-existing stash.** `git stash list` holds one entry dated 2026-12-04 (base commit `8bb744c`, an ancestor of `7d0997b`). It is NOT from this task (neither the coder nor I stashed — falsification used `git worktree add --detach` only), but the orchestrator's bookkeeping should not be confused by it.

---

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: ID-LOCKSTEP-1 — request-id full-match lockstep (harvester + CA)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7d0997b (harvester) / e2f2981 (CA)
HEAD_AT_RETURN: 0177521 / e2f2981
TREE_AT_RETURN: harvester 9 modified/4 untracked; CA 3 modified/0 untracked
REPORT_PATH: qa_qc/reports/ID-LOCKSTEP-1_iter1_qa.md
BATTERY:
  harvester-pytest: PASS 1243 passed, 1 skipped (180.65s / 170.37s, two runs)
  harvester-pyflakes: PASS exit 0
  harvester-sentinel: PASS exit 0 (0/13 confirmed)
  harvester-probes-default: 0/13 confirmed, exit 1 (NOT a gate per README 9)
  harvester-help:   PASS exit 0
  ca-pytest:        PASS 63 passed
  ca-schemas:       PASS compile
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  A1 MET — module:10245 _REQUEST_ID_RE.fullmatch(value); pattern :10233 shared spelling unchanged; block comment :10222-10231 + docstring :10238-10244 name the lockstep + TOMB-1 hazard; my CLI probe: newline rc 1 / no DB / no lock, plain rc 0, 10 padded shapes rc 1
  A2 MET — test_request_tombstone.py 3b (:351-439): newline rc==1 + no DB/lock; plain accepted (1 row); BOUNDARY_REJECTED_IDS AST-counted 10; pre-existing MALFORMED_IDS AST-counted 13 and byte-unchanged, -k malformed_ids_rejected -> 13 passed, file -> 37 passed
  A3 MET — test_newline_id_cannot_strand_a_tombstone_row passes; independently: base -> 2 distinct rows + newline row STRANDED after a plain clear; fixed -> newline rc 1, 1 row, clear plain -> table empty
  A4 MET — HARVESTER_VERSION :970 "0.9.0-idlock1"; exactly 17 removed "guard1" lines = 1 module bump + 16 minimal test pins (coder's list 1:1, none missed); git grep guard1 -> only module:942 history; tests/test_lever_guard.py 0 version tokens; pyproject 0.9.0 byte-identical
  A5 MET — 1243/1 (x2); pyflakes 0; sentinel 0/13 exit 0; default 0/13 exit 1; --help 0; tree_audit PASS; CR=0; falsification worktree at 7d0997b (never stash): 4 new tests FAILED for the right reason (DID NOT RAISE ValueError; base :10222 still used .match), worktree removed
  B1 MET — schemas/harvest_request.schema.json:12 pattern byte-unchanged (ECMA $, no \Z); the diff is ONE changed line = the description (full-string contract + ECMA note + jsonschema artifact + harvester fullmatch net + MUST full-match/normalize)
  B2 MET — 4 new CA tests pass; independent measurement on jsonschema 4.26.0: newline id -> 0 errors (ACCEPTED), controls -> 1 pattern error; re.fullmatch intent pinned over 8 padded shapes
  B3 MET — docs/HARVEST_HANDOFF.md:89-100, inside section 2 (21->102); full-match contract + ECMA + jsonschema artifact + harvester fullmatch net + MUST normalize + byte-identical lockstep; +13/-0, one hunk, no other doc change
  B4 MET — ca-pytest 63 passed; 0 deleted lines in tests/test_schemas.py (existing 59 unweakened); both schemas compile exit 0; CR=0; attempt_record schema byte-identical; CA pyproject version 0.1.0 unchanged (no CA version bump)
  C1 MET — literal comparison: HV '^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$' == CA same -> IDENTICAL True (neither contains \Z); harvester enforces fullmatch; a newline id cannot create a distinct tombstone row (probe + base/fixed reproducer)
FIRSTHAND:
  1 A1 fullmatch + CLI probe   PASS — my own probe: newline open/clear rc 1 with NO db and NO lock; plain open rc 0 (1 row); 10 padded/embedded shapes rc 1; list-requests shows exactly the plain id; clear plain -> table empty
  2 A2/A3 boundary + hazard    PASS — 13 pre-existing malformed shapes still rejected (13 passed); 37/37 in the file; hazard test passes post-fix; base-vs-fixed reproducer shows the strand at base and no strand at the fix
  3 A4 forced pins             PASS — 17 removed guard1 lines = 1 + 16, all minimal literal/prose; prose sweep -> only module:942 history; version grep clean; packaging 0.9.0 untouched (byte-identical)
  4 A5 battery + falsification  PASS — battery green (values above); worktree at 7d0997b: 4 new tests fail right-reason (DID NOT RAISE; base still .match); worktree removed; no stash taken
  5 B1 CA schema               PASS — pattern line byte-unchanged; diff is description-only; no \Z
  6 B2 CA tests                PASS — full-match-intent (plain ok, 8 padded rejected) + jsonschema-artifact pin measured on 4.26.0 (newline ACCEPTED, controls rejected at pattern); version-dependence ruled ACCEPTABLE as the designed alarm
  7 B3 CA doc note             PASS — note inside section 2; every sentence verified true; no other doc change
  8 B4 CA battery              PASS — 63 green; schemas compile; 0 deleted lines in test_schemas.py; attempt_record untouched
  9 C1 lockstep                PASS — patterns literally identical; fullmatch enforced; newline id cannot create a distinct row
  10 no regression/scope/truth  PASS — multi-action refusal and the request-id-first guard ORDER re-played live (rc 1, no db/lock); lever_guard + exec1b io_exec 193 passed; module diff = 3 hunks (version comment, validator comment, validator body); only tombstone write path is downstream of the pre-work validation (:13092-13095 -> :13227/:13229); 0 print() added in either repo; every added comment/docstring/note verified true
FLAGS_FOR_AUDITOR:
  - The CA artifact pin is version-dependent by design (jsonschema>=4,<5 in CI; a tightening 4.x turns the CA suite red). ACCEPTED here per the binding design decision; the auditor should confirm that permanent CI-red alarm is acceptable, or open a separate task to pin jsonschema==4.26.0.
  - The redundant '$' in _REQUEST_ID_PATTERN is the byte-identical shared contract string, not leftover .match dependence; it must NOT be "cleaned" to \Z in either repo.
  - The rejection message echoes the raw id verbatim, so a newline id yields a two-line stderr. Message construction is unchanged and pre-existing (same verbatim echo for any embedded-newline id); a strictly single-line stderr would be a separate hardening item.
  - module:942 history prose stays as guard1; only :970 moved.
  - %TEMP%\opencode\idlock_probe.py + idlock_qaqc_part{1,2}.md are another session's scratch files outside both repos; hygiene only, no effect on the trees or the verdict.
  - git stash list holds ONE pre-existing stash dated 2026-12-04 (base 8bb744c); no stash was taken by the coder or by me for this task.
UNVERIFIED:
  - The coder's claim that the CA repo "has a qa_qc/ dir" — ASSERTED (not executed as a scope item) — I observed qa_qc/reports/CA-SCHEMA-1_* present, which corroborates it, but I did not treat it as a required check.
  - Coverage — NOT RUN (not in this handoff's battery; README 7.1 allows N/A).
VERDICT: PASS
=== END RETURN ===
```
