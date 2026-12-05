# HARDEN-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | `HARDEN-1` — exclusion-ledger durability at the view-materialization boundary |
| Role | QAQC (independent verifier; does not repair) |
| Execution mode | A (repo access) |
| Base commit | dispatch `d796f58`; HEAD at verification `c72e314` (handoff commit); coder work UNCOMMITTED |
| Falsification base | `6e038eb` (release package commit, via `git worktree`) |
| Date | 2026-12-05 |
| Tree at verification | dirty — 5 modified + new `tests/test_exclusion_durability.py` + reports (matches handoff §4 exactly) |
| Python | 3.14.6 (win32), pytest 9.2.0, pyflakes clean |
| **Provider substitution** | **The configured `mistral` integration rejects its key (`Invalid API Key`); this execution ran `opencode/glm-5.3-flash` — same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence from the coder (Qwen) is intact.** |

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests/ -q` (battery 1)

```
835 passed, 1 skipped in 131.82s (0:02:11)
EXIT=0
```

Matches the coder's 2.2 exactly (826 pre-existing + 9 new; the skip is the suite's
existing collection-time skip). The r14 `parallel_speed` leg PASSED inside this run.

### 2.2 `python -m pytest tests -q -m "not parallel_speed"` (battery 2)

```
834 passed, 1 skipped, 1 deselected in 97.17s (0:01:37)
EXIT=0
```

### 2.3 `python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q` — 3 isolated samples (battery 3)

```
sample 1: 1 passed in 26.16s   exit=0
sample 2: 1 passed in 28.32s   exit=0
sample 3: 1 passed in 27.55s   exit=0
```

Plus the pass inside the full suite (2.1): **4/4 green in this session**.
(Coder saw 1/3 pass at 2.95x; architect 2/3 fail.) Every failing sample ever
observed is only the 3x wall-clock ratio bound at the boundary — the functional
seven-category legs are green in every sample across all sessions. Known
machine-load flake, judged per sample per the handoff; the release split
(2.2) is fully green.

### 2.4 `python -m pytest tests/test_exclusion_durability.py -v` (battery 4)

```
collected 9 items
test_compaction_excludes_retired_and_deferred_sources PASSED
test_excluded_duplicate_does_not_consume_dedup_slot PASSED
test_exclusion_scoped_to_dataset_category PASSED
test_exclusion_sets_read_once_and_ledgers_not_mutated PASSED
test_second_compaction_byte_stable_with_exclusions PASSED
test_revise_reintegration_of_excluded_source_is_not_materialized PASSED
test_valid_gate_stays_clean_after_retirement_recompaction PASSED
test_empty_ledgers_keep_existing_semantics PASSED
test_hardening_version_and_schema_pins PASSED
9 passed in 3.34s
```

### 2.5 `python -m pyflakes gemma_dataset_harvester.py` (battery 5)

```
(no output) PYFLAKES_EXIT=0
```
Also clean on the new test file (run together: `gemma_dataset_harvester.py
tests/test_exclusion_durability.py` → exit 0).

### 2.6 `python gemma_dataset_harvester.py --help` (battery 6)

```
CURRENT_EXIT=0
```
Base comparison: `git show 6e038eb:gemma_dataset_harvester.py` extracted via
byte-faithful `cmd /c` redirection to
`%TEMP%\opencode\harden1_qa\gemma_dataset_harvester.py`, `--help` →
`BASE_EXIT=0`, `Compare-Object` of the two outputs → **HELP IDENTICAL**.
Raw outputs: `qa_qc/reports/logs/HARDEN-1_iter1_01_help_current.log` (current)
and `HARDEN-1_iter1_02_help_base.log` (base).
(A first base extraction via PowerShell `>` produced a UTF-16 file and a
spurious syntax error — QAQC tooling artifact, redone with cmd redirection.)

### 2.7 `git status --porcelain` and `git diff HEAD --stat` (batteries 7–8)

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-1_iter1_coder.md
?? qa_qc/reports/HARDEN-1_iter1_orchestrator_verify.md
?? tests/test_exclusion_durability.py
(+ QAQC's own evidence files under qa_qc/reports/ only)
```

```
 gemma_dataset_harvester.py     | 39 ++++++++++++++++++++++++++++++++++++++-
 tests/test_defer_source.py     |  6 +++---
 tests/test_duplicate_report.py |  2 +-
 tests/test_remediation_r16.py  |  7 +++++--
 tests/test_remediation_r6.py   |  2 +-
 5 files changed, 48 insertions(+), 8 deletions(-)
```

### 2.8 Falsification — `git worktree` at `6e038eb` + only the new test file

```
git worktree add %TEMP%\opencode\harden1_qa_falsify 6e038eb
Copy-Item tests\test_exclusion_durability.py <worktree>\tests\
python -m pytest tests/test_exclusion_durability.py -v
-> 8 failed, 1 passed in 2.35s
```

### 2.9 QAQC independent probe — `python qa_qc\reports\harden1_iter1_qa_probe.py`

QAQC-written fixture (different codes/datasets than the coder's file):

```
PASS  P1 retired+deferred+normal -> only normal materializes
PASS  P2 excluded first-seen duplicate does not consume the slot
PASS  P3 scoping: physics exclusion does not touch chemistry (retire+defer)
PASS  P4 second compaction byte-stable (views/presence/ledgers/claims/staging)
PASS  P5 quarantine view still materializes the excluded dataset (unchanged)
PASS  P6 empty ledgers: NEAR-2 pairing + dedup collapse + idempotent
PROBE OVERALL: PASS   PROBE_EXIT=0
```

## 3. Per-criterion table

| # | Criterion (abridged) | Verdict | Evidence |
|---|---|---|---|
| 1 | Sets loaded once, category-scoped, excluded before dedup / canonical+split claims / presence / view writes; absent from train/eval/revised; non-excluded unchanged | MET | Code: `gemma_dataset_harvester.py:4033-4037` (two list calls, hoisted), filter at `:4042-4043` before `_record_content_sha` (`:4044`) and the dedup-slot guard (`:4045`); canonical owner/split claims at `:4064-4074` and presence append at `:4076-4078` are only reachable via `corpus`, which excludes them; `revised_records` derives from `corpus` (`:4093`); views written `:4095-4098`. Probe P1/P2 + tests 1–2 (2.4) all PASS |
| 2 | `--revise` reintegration of an excluded source not materialized; staging survives | MET | Test `test_revise_reintegration_of_excluded_source_is_not_materialized` (full `gh.run` CLI boundary with doubled Hub/LLM) PASSED 2.4; falsified pre-fix (6.1: revised view contained the retired dataset's records). Revise path ends in the same `_compact_category` (`:4960`) — single choke point |
| 3 | Scope is exactly `(dataset, category)` | MET | `list_retired_sources`/`list_deferred_sources` filter `WHERE category IN (?)` (`:1853`, `:2009`); probe P3 + test 3 PASSED (physics excludes, chemistry keeps rows + presence; deferral variant too) |
| 4 | Read once per compaction, no per-row query; ledgers never mutated; presence rebuilt without excluded rows | MET | Test 4 asserts exactly `[("retired", ["python"]), ("deferred", ["python"])]` calls + byte-identical ledger dumps; `rebuild_category_presence` (`:2125-2131`) deletes+inserts per category from the filtered rows; probe P1/P4 confirm |
| 5 | Idempotent second compaction; gate stays clean; staging/sidecars/quarantine/revised/state untouched | MET | Test 5 (four views byte-stable; presence/ledgers/canonical_owner/content_index/staging identical; excluded absent) + test 7 (`--export-check` exit 0, contributors == {org/clean}, `view_failures_total` 0, retirement surfaced) PASSED; probe P4 |
| 6 | Non-excluded behavior unchanged; no gate weakening | MET | Probe P6 + test 8 (NEAR-2 pairing, exact dedup collapse, count 3, byte-stable second pass) PASSED on BOTH modules (it is the falsification pass); gate region untouched — module diff has exactly two hunks (version block, `_compact_category`) |
| 7 | live12 → live13; SCHEMA_VERSION stays 10; all literal pins updated; no assertion weakened | MET | `:864` `HARVESTER_VERSION = "0.9.0-live13"`, `SCHEMA_VERSION = 10` untouched; pins moved literal-only in r6/r16/duplicate_report/defer_source (diff review: same assertion chains, comments only); `grep live12 tests/` → one historical docstring mention in r16 (not a pin); `test_retire_source.py` holds NO literal pin (grep: only dynamic `gh.HARVESTER_VERSION`, `SCHEMA_VERSION == 10`) — coder deviation is accurate; no root `r16.py` exists (glob) |
| 8 | `--help`/CLI surface unchanged | MET | 2.6: both exit 0, HELP IDENTICAL |

## 4. Firsthand checks (handoff §6)

1. **Read `_compact_category`** — PASS. Exclusion set built once from two
   category-scoped SELECTs (`:4033-4037`); the 2-line filter (`:4042-4043`) is the
   first statement in the staging loop, before `_record_content_sha` and the
   `content_sha in corpus` dedup guard; excluded records therefore never reach
   `lookup_canonical_owner`/`claim_canonical_owner`/`lookup_content`/`claim_content`
   (`:4064-4074`), the split bucketing (`:4075`), the presence append
   (`:4076-4078`), `revised_records` (`:4093`) or the four atomic view writes
   (`:4095-4098`). All three call sites (`:4960` revise, `:6191`/`:7019` harvest)
   route through this single function — grep-verified, no bypass.
2. **Retired+deferred+normal fixture** — PASS (probe P1 + test 1): only the
   normal source in train/eval; revised empty; presence holds only the normal
   row; no `content_index`/`canonical_owner` claim for excluded content; excluded
   staging bytes survive byte-for-byte; ledger dumps identical.
3. **Dedup-slot position** — PASS (probe P2 + test 2): an excluded
   exact-content duplicate staged FIRST does not consume the slot; the normal
   record materializes, owns the split claim, the canonical owner and the
   presence row (`first_source_dataset == org/normal`).
4. **Category scoping** — PASS (probe P3 + test 3): retirement in physics
   leaves the same dataset's chemistry rows and presence intact; deferral variant
   behaves identically.
5. **`--revise` CLI boundary** — PASS (test 6, executed firsthand 2.4): full
   `gh.run` harvest → retire the queue's dataset → `--revise`; revised records
   survive in corpus staging, are absent from train/eval/revised and presence;
   the non-excluded dataset materializes unchanged; ledger dump identical
   across the pass.
6. **Idempotent second compaction** — PASS (probe P4 + test 5): all four views
   byte-stable; presence/ledgers/canonical_owner/content_index/staging unchanged.
7. **Valid-gate fixture** — PASS (test 7, executed firsthand 2.4): CLI
   `--retire-source` → re-compaction → `--export-check` exits 0; contributors ==
   {org/clean}; `view_failures_total == 0`; the retirement is surfaced in
   `retired_sources`; `contributors_blocked == 0`.
8. **Empty-ledger pin** — PASS (probe P6 + test 8, and test 8 is the ONE test
   that also passes at `6e038eb` — the correct no-weakening shape).
9. **Version/pins literal-only; `--help` unchanged; no test weakened** — PASS:
   pins are literal string moves inside unchanged assertion chains; no
   `skip`/`xfail`/`mark` added anywhere (grep on the new file + the full test
   diff → no matches); HELP IDENTICAL (2.6).
10. **Falsification** — PASS: `6e038eb` worktree + only the new test file →
    **8 failed, 1 passed in 2.35s**; the pass is
    `test_empty_ledgers_keep_existing_semantics`; one-line failure reasons of
    all eight are the re-materialization defect, e.g. `:138
    assert ['org/normal'...org/deferred'] == ['org/normal']`, `:180
    assert 'org/retired' == 'org/normal'` (excluded duplicate owns the slot),
    `:264 assert [] == [('retired', ['python']), ('deferred', ['python'])]`
    (zero ledger reads), `:424` revised view contains the retired dataset's
    records, `:517 assert ['org/clean', 'org/ghost'] == ['org/clean']` (gate),
    `:564 assert '0.9.0-live12' == '0.9.0-live13'`. Worktree removed
    afterwards (dir gone, unregistered; a stale `.git/worktrees/harden1_qa_falsify`
    metadata dir could not be rmdir'd — the same pre-existing admin-dir
    permission condition that affects earlier iterations' worktrees, noted by
    the coder too; `git worktree list` no longer lists it and the main tree is
    unaffected).

## 5. Scope / byte-identity / EOL / coverage

- Scope is exactly handoff §4: 5 modified tracked files + the new test file;
  the two pre-existing reports are the other roles' untracked artifacts; my
  additions are `qa_qc/reports/` only (probe script + two help logs + this
  report). No probe/config/policy/candidate/release-package/`harvested_datasets/`/
  `harvester_state.db`/snapshot change in porcelain.
- Module diff = two hunks: version constant + changelog comment, and the
  `_compact_category` docstring + hoisted set build + 2-line loop guard. No
  argparse, gate, ledger-writer or quarantine-loop change.
- Test diffs reviewed hunk-by-hunk: literal `0.9.0-live12` → `0.9.0-live13`
  moves inside unchanged assertion chains; one header-note comment rewrite
  (`test_defer_source.py:30`) and one docstring extension
  (`test_remediation_r16.py:1076-1080`). No condition removed or weakened.
- EOL/encoding audit (QAQC byte check, not the coder's): all six touched files
  decode UTF-8 with **CR=0** — `gemma_dataset_harvester.py` (504,618 B),
  `tests/test_exclusion_durability.py` (25,231 B), `tests/test_remediation_r6.py`,
  `tests/test_duplicate_report.py`, `tests/test_defer_source.py`,
  `tests/test_remediation_r16.py`.
- No new dependency; no test deleted, skipped, marked or made vacuous; the new
  tests carry real value assertions (exact dataset ids, exact presence tuples,
  exact ledger call shapes, byte comparisons) — nothing vacuous found.

## 6. Falsification results

See 2.8 + §4.10. 8 failed / 1 passed at `6e038eb` + only the new file; the
single pass is the deliberate empty-ledger no-weakening pin; all eight failures
are for the right reason (re-materialization of excluded rows, slot theft,
zero ledger reads, version pin). Worktree cleaned up.

## 7. Failures

None. All battery items green in this session (r14 leg 4/4 including the
in-suite run; the release split 834/1 skip is fully green).

## 8. Open flags for the next role

**DISPOSITIONS (handoff §7 judgment items):**

- Quarantine view still materializes excluded datasets' queue records —
  **ACCEPT**. The objective's boundary is the release corpus
  (train/eval/revised + presence); both levers document quarantine untouched
  (`--retire-source` strips only train/eval view rows, `:8480-8481`); probe P5
  confirms the behavior is unchanged pre/post fix; the gate reads the
  train/eval views, so no excluded bytes can reach the release package.
- `--revise` `harvested_datasets` re-recording counts excluded staging bytes in
  `records_saved`/present counts — **ACCEPT** (reporting counter outside the
  materialization boundary; the gate does not treat it as a contributor,
  proven by test 7: `contributors == {"org/clean"}` after retirement).
- `content_index`/`canonical_owner` claims from an excluded dataset survive —
  **ACCEPT** (documented never-purged invariant, `:2121-2123`; HARDEN-1
  prevents NEW claims by excluded datasets — tests+probe assert
  `lookup_content(...)/lookup_canonical_owner(...) is None` for excluded
  content; no excluded bytes ship since the views never contain them).
- Exclusion key `source_dataset or "unknown"` — **ACCEPT** (identical to the
  presence-row projection at `:4076`; conservative direction: only a
  retirement literally recorded for the id `"unknown"` gains extra filtering).
- Ledger set read at compaction; mid-run ledger rows honored next compaction —
  **ACCEPT** (read-once is criterion 4; the gate is the authority for current
  views).

**FLAGS_FOR_AUDITOR:**

- r14 `parallel_speed`: 4/4 green in this session (coder 1/3, architect 2/3
  fail). The assertion is a 3x wall-clock ratio bound; recommend treating
  persistent green as load-dependent luck, not a fix — the release split
  (deselecting it) is the authoritative gate.
- Coder's falsification worktree metadata dir and several older
  `.git/worktrees/*` admin dirs are permission-locked and cannot be pruned
  (pre-existing, benign, outside the task's file set).
- Historical `qa_qc` probes/build scripts still carry older version literals —
  other roles' artifacts, deliberately not edited (also beyond QAQC's write
  fence).

## 9. Return block

=== HANDOFF RETURN ===
ROLE: QAQC
TASK: HARDEN-1
ITERATION: 1
VERDICT: PASS
FIRSTHAND:
  - _compact_category read (sets once :4033-4037, filter :4042-4043 before dedup/claims/presence/views; single choke point :4960/:6191/:7019) — PASS
  - retired+deferred+normal fixture (QAQC probe P1 + coder test 1): only normal materializes; staging bytes + ledgers survive — PASS
  - dedup-slot position (probe P2 + test 2): excluded first-seen duplicate does not take the slot; normal owns split/presence — PASS
  - category scoping retire+defer variants (probe P3 + test 3) — PASS
  - --revise CLI boundary (test 6 executed firsthand): revised record staged, not materialized; ledger untouched — PASS
  - idempotent second compaction (probe P4 + test 5): all views byte-stable; state identical — PASS
  - valid-gate fixture (test 7 executed firsthand): --export-check exit 0, contributors == {org/clean}, view_failures 0, retirement surfaced — PASS
  - empty-ledger NEAR-2/dedup pin (probe P6 + test 8; test 8 also passes at 6e038eb — correct shape) — PASS
  - pins literal-only; --help byte-compared HELP IDENTICAL; no skip/xfail/mark added — PASS
  - falsification worktree 6e038eb + new file only: 8 failed / 1 passed, all right reasons (re-materialization, slot theft, zero ledger reads, live12 pin) — PASS
  - EOL/byte audit (QAQC's own): 6 touched files UTF-8, CR=0 — PASS
BATTERY:
  - pytest tests/ -q: 835 passed, 1 skipped (131.82s, exit 0)
  - pytest tests -q -m "not parallel_speed": 834 passed, 1 skipped, 1 deselected (97.17s, exit 0) — RELEASE-GATE SPLIT GREEN
  - r14 parallel_speed isolated samples: 3/3 PASSED (26.16s / 28.32s / 27.55s) + PASSED inside the full suite = 4/4 this session; known machine-load flake (coder 1/3, architect 2/3 fail), judged per sample, no behavioral failure
  - pytest tests/test_exclusion_durability.py -v: 9/9 PASSED
  - pyflakes gemma_dataset_harvester.py: exit 0, zero findings (new test file also clean)
  - --help: exit 0, HELP IDENTICAL vs 6e038eb base
  - git status --porcelain / diff HEAD --stat: exactly handoff §4 file set, 5 files +48/-8
DISPOSITIONS:
  - quarantine view materializes excluded queue records — ACCEPT (release corpus is train/eval/revised + presence; levers document quarantine untouched; probe P5)
  - --revise harvested_datasets counts excluded staging bytes — ACCEPT (reporting counter outside the boundary; gate proven unaffected by test 7)
  - content_index/canonical_owner claim survival — ACCEPT (never-purged invariant :2121-2123; no NEW excluded claims; no excluded bytes ship)
  - source_dataset or "unknown" key — ACCEPT (presence-row projection, conservative direction)
  - ledger read at compaction; mid-run rows honored next compaction — ACCEPT (criterion 4; gate is the current-views authority)
PROVIDER_SUBSTITUTION: mistral key rejected (Invalid API Key) -> opencode/glm-5.3-flash (same GLM-5.3-Flash family); independence from coder (Qwen) intact
FAILURES: none
FLAGS_FOR_AUDITOR:
  - r14 parallel_speed green 4/4 this session is load luck, not a fix; the deselected release split remains the authoritative gate
  - stale .git/worktrees admin dirs (incl. this session's falsify metadata) are permission-locked, pre-existing, benign, outside the task file set
  - historical qa_qc probe literals (live12-) are other roles' artifacts, untouched by design
=== HANDOFF RETURN ===
