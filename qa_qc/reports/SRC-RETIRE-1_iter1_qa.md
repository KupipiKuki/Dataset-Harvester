# SRC-RETIRE-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
| --- | --- |
| Task | SRC-RETIRE-1 — `--retire-source` operator CLI lever + `retired_sources` ledger + export-gate surfacing |
| Role | QAQC (independent verifier; deliberate model-family skeptic) |
| Mode | A (repo access) |
| Base commit | dispatch base `8bb744c` (HEAD `4872fc8` = docs-only handoff commit; coder work uncommitted in the dirty tree, as required) |
| Date | 2026-12-04 (local; battery UTC stamps show 2026-12-05T01Z) |
| Tree state | dirty — 6 modified tracked files + new `tests/test_retire_source.py` + evidence files under `qa_qc/reports/` |
| **Provider substitution** | The configured `mistral` integration rejects its key (`Invalid API Key`), so this execution runs `opencode/glm-5.3-flash` — the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Roster unchanged; environment workaround only. **Independence from the coder (Qwen family) is intact.** |
| Verdict | **PASS** |

## 2. Commands run + trimmed output (all executed firsthand this session)

```text
> python -m pytest tests/ -q                                  # sample 1 (alone)
1 failed, 767 passed, 1 skipped in 127.97s   PYTEST_EXIT=1
   FAILED tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup

> python -m pytest tests -q -m "not parallel_speed"           # release-gate split
767 passed, 1 skipped, 1 deselected in 98.19s   EXIT=0

> python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
run A: 1 failed in 28.20s     EXIT=1
run B: 1 passed in 28.40s     EXIT=0
run C: 1 passed in 27.13s     EXIT=0
baseline worktree @8bb744c, run D: 1 failed in 28.83s   EXIT=1

> python -m pytest tests/ -q                                  # sample 2 (alone)
1 failed, 767 passed, 1 skipped in 128.68s   PYTEST_EXIT=1   (same single r14 failure)

> python -m pytest tests/test_retire_source.py -v
13 passed in 1.81s   EXIT=0   (13 collected: help surface, required flags, byte-exact
removal, no-rewrite no-op, idempotency, re-materialization re-record, gate drop+section,
sweep, viewless 0/0, held lock, fresh DB, v8 migration, validators)

> python -m pyflakes gemma_dataset_harvester.py
(no output)   PYFLAKES_EXIT=0

> python gemma_dataset_harvester.py --help
HELP_EXIT=0 — [--retire-source DATASET_ID] [--retire-note RATIONALE] [--retired-by IDENTITY]

> python qa_qc/reports/SRC-RETIRE-1_fixture_probe.py
PROBE-OK ... PROBE_EXIT=0   (one line shows ok=False — explained in §4.1; probe asserts do not depend on it)

> git status --porcelain
 M gemma_dataset_harvester.py / near2 / r13 / r15 / r16 / r6
 ?? SRC-RETIRE-1_fixture_probe.py / iter1_coder.md / iter1_orchestrator_verify.md /
    iter1_qa_eol_audit.py / iter1_qa_verify.py / tests/test_retire_source.py

> git diff --stat 8bb744c
gemma_dataset_harvester.py +484/−13; 5 pin files 11/6/6/5/2; handoffs/+150 (the
architect's own committed QAQC handoff, not coder drift); diff --check exit 0.

> python qa_qc/reports/SRC-RETIRE-1_iter1_qa_eol_audit.py
CR=0 LF/utf8 OK on all 10 new/modified text files   EOL-AUDIT OK, EXIT=0

> python qa_qc/reports/SRC-RETIRE-1_iter1_qa_verify.py
QAQC-VERIFY OK: all 25 checks passed   EXIT=0
```

### r14 `parallel_speed` samples (full disclosure)

| # | Tree | Context | Result |
| --- | --- | --- | --- |
| 1 | modified | full suite, alone | FAIL (127.97s suite) |
| 2 | modified | isolated | FAIL 28.20s |
| 3 | modified | isolated | PASS 28.40s |
| 4 | modified | isolated | PASS 27.13s |
| 5 | modified | full suite #2, alone | FAIL (128.68s suite) |
| 6 | **baseline `8bb744c`** | **isolated, same machine, this session** | **FAIL 28.83s** |

Reading: the modified tree and the UNMODIFIED baseline both fail and pass this test
interchangeably at ~27–29s wall clock against the `ratio >= 3.0` assertion
(`tests/test_remediation_r14.py:1189`); the change touches nothing on the harvest path
(`git diff 8bb744c -- tests/test_remediation_r14.py` = 0 lines). **Pre-existing
machine-load flake, NOT a regression.** The rest of the suite is green on both full
samples, and the release-gate split (`-m "not parallel_speed"`) is green:
**767 passed, 1 skipped, 1 deselected, exit 0.**

## 3. Per-criterion table

| # | Criterion | Verdict | Evidence (firsthand) |
| --- | --- | --- | --- |
| 1 | Removes every (dataset, category) row from train/eval views; atomic temp+rename; survivors byte-for-byte incl. line endings | **MET** | Read `_retire_strip_view_rows` (`:8058-8125`): (content, terminator) segment split, filter on `str(rec.get("source_dataset")) == dataset_id` (the gate's own key, `:7752`), sibling `.tmp` + fsync + `os.replace`. My verify checks 2a-2e: survivors byte-identical with mixed CRLF/LF, blank line, torn line, U+2028 payload, unterminated tail; retired rows gone at BOTH revisions (shaR+shaOLD); no `.tmp` residue; fully-retired eval view **emptied, not deleted** |
| 2 | `retired_sources` ledger (dataset, category, revision, per-view counts, retired_by, note, UTC) + migration safe on fresh AND existing DB | **MET** | Table DDL `:1179-1191` (PK (dataset_id,category), NOT NULL retired_by/note), `set/get/list` `:1665-1778`, `SCHEMA_VERSION = 9` `:752` with the documented v8→v9 rationale (`:743-751`). Verify 2g (row fields incl. `+00:00` timestamp), 7a (fresh DB @ v9), 3a-3d (DROP TABLE + `user_version=8` → reopen → table back, version 9, data intact, **CLI retires on the migrated DB**) |
| 3 | `--export-check` no longer counts the retired dataset; report surfaces the retirement with rationale | **MET** | Report key initialized `:7735`, populated `:7875` via `list_retired_sources(categories)` (scoped), console line `:8239-8246`. Verify 5a/5b: pre `["org/bye","org/keep"]` + empty key present; post `["org/keep"]` rc=0 with `retired_sources[0]` carrying dataset/category/sha/counts/note/retired_by |
| 4 | Idempotent: re-retire = 0-row no-op, ledger uncorrupted | **MET** | No-op branch `:8159-8168` (existing row + 0 removed → no rewrite, no ledger touch). Verify 4a-4c (exit 0, views byte-identical, ledger row equality incl. original `retired_at`, count==1) and 4d (re-materialized rows re-record ONE row with fresh counts — upsert `:1706-1731`) |
| 5 | Staging not deleted; quarantine untouched | **MET** | Lever touches only `train.jsonl`/`eval.jsonl` (`:8155-8156`). Verify 2f: staging file, provenance sidecar, `quarantine.jsonl`, `revised.jsonl` byte-identical pre→post; gate test additionally pins the state row intact |
| 6 | Refuses under a held harvest lock (distinct mode), exits after the action | **MET** | `_acquire_run_lock(lock_path, "retire-source")` `:8146`; dispatch returns at `:8623-8624`. Verify 6a-6d: held lock → `RUN_EXIT_LOCKED`(2), nothing removed, DB **not created**; after success the lock file is gone |

## 4. Firsthand checks

### 4.1 Views→contributor mapping + fixture

Read `build_export_gate_report` (`:7667-7876`) and `_run_export_check` (`:8211-8269`):
contributors group ONLY from the strict scan of the materialized views
(`_scan_gate_view`, grouping `ds = str(rec.get("source_dataset"))` at `:7752`); the
state DB is consulted only to RESOLVE a grouped contributor's verdict. A dataset with
zero view rows can therefore never group. My own fixture (`SRC-RETIRE-1_iter1_qa_verify.py`,
check 1a/1b): a fully-valid `org/keep` contributor plus a state-row-only `org/ghost`
(0 view rows) → `contributors == ["org/keep"]`; `org/ghost` absent. An empty-but-present
view is valid to the strict scanner (`VIEW_MISSING` only when the file is gone,
`:7527-7528`) — the lever's "empty, never delete" is the correct call.

Probe observation recorded honestly: the coder's probe prints
`ok=False` on the post-retirement line. `ok` is `all_resolved`; in that minimal fixture
`org/keep` has no state row/sidecar/license decision, so it cannot resolve — a fixture
artifact, not a lever defect (the probe's asserts never depend on `ok`, and the suite's
gate test builds fully-valid contributors and asserts rc=0 on BOTH sides).

### 4.2 Byte identity (independent fixture, not the coder's probe)

Check 2 built `keep_lf + gone_crlf + gone_old + keep_crlf + torn + blank + u2028 +
tail_gone`, retired `org/retire`, and asserted the exact survivor bytes
`keep_lf + keep_crlf + torn + blank + u2028` — content AND per-line terminator —
plus: retired rows absent across all revisions, `.tmp` residue absent, eval emptied
not deleted, staging/sidecar/quarantine/revised byte-identical, ledger fields complete.

### 4.3 Ledger + migration

v8 DB reproduced by hand (DROP TABLE + `PRAGMA user_version = 8`): reopen recreates the
table, bumps to 9, preserves the pre-existing row, and the CLI then retires through the
migrated DB (check 3a-3d). Fresh DB lands at v9 with the table (check 7a).

### 4.4 Idempotency + re-materialization

Second call: exit 0, views byte-identical, ledger row equal to the first event (no
re-stamp, no duplicate). After rows reappear, a re-retirement re-records ONE row with
the fresh counts. Incidentally exercised the documented sha fallback: with NO state row,
the ledger's `sha` comes from the first removed view row (my check 4d initially asserted
the wrong literal — my script's bug; the code's behavior matches its documented
contract). With a state row, the state row's revision wins (`:8177-8180`).

### 4.5 Preservation

Verify 2f + the suite's gate test: staging file, provenance sidecar, `quarantine.jsonl`,
`revised.jsonl`, and the state row are all untouched by a retirement.

### 4.6 Lock

Held lock (pid 999999, mode "harvest") → `RUN_EXIT_LOCKED` (2), view bytes unchanged,
DB never created. After releasing the foreign lock, the action succeeds and its own lock
file is gone (check 6a-6d).

### 4.7 Test adequacy (all 13 read)

Every test drives the CLI boundary (`gh.run([...])`); assertions pin the INVARIANT, not
the fixture: exact survivor bytes against a hand-computed expectation (not a re-read),
removal across two revisions, ledger field values, DROP+version migration with a CLI
follow-up, ledger row EQUALITY for the idempotent no-op, one-row upsert semantics,
pre/post contributor lists, `RUN_EXIT_LOCKED` + no-DB-created + lock release, ValueError
before any lock/DB file exists. No vacuous asserts, no xfail/skip, no fixture
special-casing. The offline discipline is pinned (`HfApi` monkeypatched to
`pytest.fail`). The five pin-file diffs move ONLY version/schema literals
(`== 8`→`== 9` ×3 sites, `"0.9.0-live9"`→`"0.9.0-live10"` ×2) and extend r15's
migrated-table EXACT-SET with `"retired_sources"` — no assertion weakened, removed, or
skipped; `git diff 8bb744c -- tests/test_remediation_r14.py` = 0 lines.

### 4.8 Judgment items (handoff §7) — dispositions

1. **Compaction re-materialization — ACCEPT (DEFER hardening).** Staging is preserved
   BY criterion 5; a later harvest's compaction therefore re-materializes retired rows.
   The ruling's order is retire → check → promote, the gate report's `retired_sources`
   section cross-checks the views against the ledger, and the re-record semantics are
   tested. Compaction-side enforcement is not in the acceptance criteria — an owner
   decision for the auditor, not a defect.
2. **Second write path — ACCEPT.** Criterion 1's "byte-for-byte (line-ending discipline
   included)" is unsatisfiable with `_atomic_write_jsonl` (re-serializes via
   `json.dumps`) or `_atomic_write_lines` (normalizes terminators). `_retire_strip_view_rows`
   uses the IDENTICAL sibling-`.tmp` + fsync + `os.replace` discipline (compared directly
   against `_atomic_write_jsonl` at `:3442-3449`) and never re-serializes. The flag was
   honest and the justification is binding-criterion-derived.
3. **Per-file atomicity — ACCEPT.** "Writing atomically (temp file + rename)" is
   satisfied per file; a crash between the two view rewrites is recoverable because the
   lever is idempotent (re-run converges). The ledger lands after both files.
4. **Silent combined-flag precedence — ACCEPT.** Dispatch returns at `:8623` before
   `--export-check` is consulted, exactly like `--recover` at `:8583`. Matches the
   "composable with nothing else, like `--recover`" convention.
5. **Lock release on DB-open failure — ACCEPT (nit).** `HarvesterStateDB(...)` at
   `:8148` sits before the `try/finally` (`:8149-8207`); an open failure would leak the
   lock file. This is the same shape as the neighbouring `--decide-*` actions, and the
   stale-lock sweeper (`RUN_LOCK_STALE_AFTER_SECONDS`) bounds the damage. Not material;
   auditor may note it.
6. **Revision evidence — ACCEPT.** The state row's revision is "the revision current at
   retirement"; the first-removed-row fallback keeps a ledger row recordable for a
   dataset the state DB never knew (I exercised the fallback myself in check 4d). The
   removal scope is (dataset, category) at every revision, which matches the exclusion
   semantics ("what the corpus pointed at" is evidence, not scope).

## 5. Scope / byte-identity / EOL / coverage

- **Scope**: `git status --porcelain` = 6 modified tracked + new test file + QAQC/
  coder/orchestrator evidence under `qa_qc/reports/` — matches the handoff's expected
  set (my two evidence scripts are additionally mine, both under `qa_qc/reports/`).
  `git diff 8bb744c -- qa_qc/probe_findings.py configs/` = 0 lines; production
  `harvested_datasets/` (2026-12-02 23:19) and `harvester_state.db` (2026-12-02 14:37)
  mtimes unchanged; no `.tmp` residue in the tree. Diff hunks in the harvester map
  1:1 to: docstring, schema block, version block, table DDL, set/get/list, report
  section (docstring + key + population), lever + filter, console line, argparse flags,
  dispatch. Only ONE `except` in the entire +484-line diff — the documented
  "unattributable lines are preserved verbatim" path; no swallowed failures, no
  fixture special-casing, no gate-logic changes.
- **EOL audit** (`SRC-RETIRE-1_iter1_qa_eol_audit.py`): CR=0 and UTF-8-decodable on all
  10 new/modified text files (module 8830 LF; test file 554; pins 562/1117/2165/1109/1143;
  probe 94; coder report 227; orchestrator verify 135). `git diff --check 8bb744c` exit 0.
- **Coverage**: the 13 tests exercise every new function and all six criteria (table §3);
  battery has no coverage-tool requirement.

## 6. Falsification results

`git worktree add` at `8bb744c` (detached), copied ONLY `tests/test_retire_source.py`,
ran the file:

```text
13 failed in 3.99s   FALSIFY_EXIT=1
```

Right reasons verified on sampled failures: `assert '--retire-source DATASET_ID' in out`
(help surface absent pre-fix) and `sqlite3.OperationalError: no such table:
retired_sources`. The same 13 pass on the modified tree. Worktree removed afterward
(the `.git/worktrees/*` metadata deletion fails with permission denied on this machine
for ALL historical worktrees — pre-existing environment condition, including the
architect's `src_retire_base_8bb744c`; `git worktree list` shows only main and
`git status` is unaffected). `git stash` was never used.

## 7. Failures (QAQC)

None. All battery items pass under the handoff's documented r14 rule: the only red is
the `parallel_speed` wall-clock flake, which fails IDENTICALLY on the unmodified
baseline worktree in this session (28.83s isolated), while the release-gate split and
the rest of the suite are green in every sample taken. No acceptance criterion is
unmet; no test was weakened; no scope drift; no EOL violation; no canonical sentence
found false (checked: module docstring §SRC-RETIRE-1 claims, schema docstring v9
rationale, lever docstring, table comment, report-section docstring — all match the
observed behavior).

## 8. Open flags for the next role

1. **Compaction vs ledger (owner decision, documented):** a future harvest can
   re-materialize retired rows from preserved staging; the gate report's
   `retired_sources` section is the cross-check. Hardening `_compact_category` to consult
   the ledger is a policy choice beyond this handoff's criteria.
2. **Lock-file leak on DB-open failure** (judgment item 5) — pre-existing shape shared
   with `--decide-*`; cosmetic, bounded by the stale-lock sweeper.
3. **Post-retire gate exit 0** — retirement is an exclusion, not a gate failure; if the
   auditor wants an informational non-zero, that is a policy call.
4. **Operator execution** of the 9 real retirements against the ops candidate tree
   remains the operator's step post-audit (fence §8).

## 9. === HANDOFF RETURN === block

```text
=== HANDOFF RETURN ===
TASK: SRC-RETIRE-1
ROLE: QAQC
MODE: A (repo access)
BASE_COMMIT: 8bb744c (dispatch base; HEAD 4872fc8 is the docs-only QAQC-handoff commit; coder work uncommitted in the dirty tree as required)
VERDICT: PASS
PROVIDER_SUBSTITUTION: configured mistral integration rejects its key (Invalid API Key); this execution ran opencode/glm-5.3-flash — same GLM-5.3-Flash family as the intended mistral/zai-glm-5-3-flash; roster unchanged; independence from the coder (Qwen family) intact.
BATTERY (all run firsthand this session):
  - pytest tests/ -q : sample 1 = 1 failed (r14 parallel_speed), 767 passed, 1 skipped; sample 2 = same. Rest of suite green in BOTH samples.
  - pytest tests -q -m "not parallel_speed" : 767 passed, 1 skipped, 1 deselected, exit 0 (release-gate split green).
  - isolated r14 speed test: modified tree FAIL 28.20s / PASS 28.40s / PASS 27.13s; UNMODIFIED baseline worktree @8bb744c FAIL 28.83s -> environmental machine-load flake, NOT a regression (diff to r14 file = 0 lines; change is not on the harvest path).
  - pytest tests/test_retire_source.py -v : 13 passed, exit 0.
  - pyflakes gemma_dataset_harvester.py : exit 0, silent.
  - --help : exit 0, lists --retire-source DATASET_ID / --retire-note RATIONALE / --retired-by IDENTITY.
  - fixture probe : PROBE-OK, exit 0 (one ok=False line explained in report §4.1: minimal-fixture org/keep has no state row/sidecar -> all_resolved False; probe asserts do not depend on it).
  - git status --porcelain / git diff --stat 8bb744c : expected 6 modified + new test file + evidence files only; diff --check exit 0; probe/config diffs 0 lines; production mtimes unchanged.
QA_EVIDENCE:
  - qa_qc/reports/SRC-RETIRE-1_iter1_qa_verify.py : 25/25 checks OK (views->contributor authority incl. no-rows-dataset-not-a-contributor; byte-identical survivors with mixed CRLF/LF/blank/torn/U+2028/unterminated tail across ALL revisions; .tmp discipline; emptied-not-deleted; ledger fields; v8 DROP+version migration with CLI follow-up; idempotent no-op ledger equality; re-materialization upsert re-record; contributor drop + retired_sources section + key-present-when-empty; staging/sidecar/quarantine/revised untouched; RUN_EXIT_LOCKED with nothing removed and no DB created; success releases its own lock).
  - qa_qc/reports/SRC-RETIRE-1_iter1_qa_eol_audit.py : CR=0 + UTF-8 on all 10 new/modified text files.
FALSIFICATION: git worktree @8bb744c + ONLY tests/test_retire_source.py -> 13 failed, exit 1, for the right reasons (missing help surface; no such table: retired_sources); no git stash used; worktree removed.
TEST_ADEQUACY: 13/13 read; CLI-boundary tests pinning invariants (byte-exact survivors incl. terminators, all revisions, migration, ledger equality, upsert, lock, report); five pin files move only version/schema literals + extend r15's exact table-set; no test weakened, skipped, or made vacuous.
JUDGMENT_ITEMS: compaction re-materialization ACCEPT-DEFER (documented boundary, owner decision); second byte-verbatim write path ACCEPT (criterion 1 mandates it; discipline identical to _atomic_write_jsonl); per-file atomicity ACCEPT (idempotent convergence); silent combined-flag precedence ACCEPT (matches --recover at :8583); lock release on DB-open failure ACCEPT as pre-existing shape (nit for auditor); revision-evidence choice ACCEPT (state-row revision preferred, view-row fallback exercised firsthand).
FAILURES: none.
=== END HANDOFF RETURN ===
```
