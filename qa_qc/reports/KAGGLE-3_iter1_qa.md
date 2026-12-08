# KAGGLE-3 iteration 1 — QAQC report

## 1. Header

- Task: KAGGLE-3 — Cross-provider duplicate attribution (attribution only, zero dedup change)
- Role: QAQC (Mistral Large 4; coder was GLM-5.3-Flash — different family)
- Mode: A (repo access + shell). Verifying the coder's **iteration 2** return.
- Base commit: `ef1dfbc`; HEAD at return: `ef1dfbc0332ccf7a28d9cc659db1d84d360d07e6` (unchanged — no commits made)
- Repo: `C:\Git\Dataset Harvester`, branch `codex/kaggle-source-plan`
- Date: 2026-12-07
- Tree at return: 1 modified (`gemma_dataset_harvester.py`), 35 untracked (all under the
  allowed prefixes `handoffs/`, `qa_qc/reports/`, plus `tests/test_cross_provider_dedup.py`)
- Binding contract: `handoffs/KAGGLE-3_qaqc_handoff.md`. Raw logs/JSON:
  `qa_qc/reports/logs/KAGGLE-3_iter1_qa_*.log|.json`; evidence scripts:
  `qa_qc/reports/kaggle3_qa_*.py` (all UTF-8, LF, CR=0).

## 2. Commands run + trimmed output

All run with cwd `C:\Git\Dataset Harvester`. Exit codes captured via `$LASTEXITCODE`.

### 2.1 `python -m pytest tests -q` (run twice)

```
934 passed, 1 skipped in 108.32s (0:01:48)      log 01
934 passed, 1 skipped in 105.15s (0:01:45)      log 01b, PYTEST_LASTEXIT=0
```

Matches the coder's claimed 934/1. 0 failed.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py`

```
(no output)   PYFLAKES=0
```

### 2.3 `python gemma_dataset_harvester.py --help`

```
usage: gemma_dataset_harvester.py [-h] [--config CONFIG] [--category CATEGORY] ...   HELP=0
```

### 2.4 `python qa_qc/probe_findings.py --expect-fixed`

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0     PROBES=0
```

### 2.5 `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "tests/test_cross_provider_dedup.py,handoffs/,qa_qc/reports/"`

(The untracked new test file is taken under `--allow-untracked`, per the handoff's own NOTE —
not `--expect`.)

```
[1] SCOPE          tracked modified : 1 (expected 1)  scope: PASS
                   untracked        : N (all allowed)  untracked: PASS
[2] BYTE-IDENTITY  checked 649 tracked file(s); the only changes are the 1 declared file(s)  byte-identity: PASS
[3] EOL            checked text file(s), binary skipped, CR = 0 everywhere  eol: PASS
TREE AUDIT: PASS     TREE=0
```

Final run (log 18, after all my evidence files existed): 649 tracked checked, only the
declared file differs; eol PASS; exit 0.

### 2.6 `git diff ef1dfbc --stat` / `git status --porcelain` (log 06)

```
 gemma_dataset_harvester.py | 147 ++++++++++++++++++++++++++++++++++++++++++++++++-
 1 file changed, 146 insertions(+), 1 deletion(-)
 M gemma_dataset_harvester.py
 ?? handoffs/KAGGLE-3_*.md (3), qa_qc/reports/... , tests/test_cross_provider_dedup.py
```

### 2.7 New test file alone on HEAD

`python -m pytest tests/test_cross_provider_dedup.py -v` → **27 passed, EXIT=0** (log 12;
all 27 ids listed, incl. the 13-case D5 parametrization and
`test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing`).

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| D1 no behaviour change | MET | §4.1 firsthand base-vs-HEAD fixture: IDENTICAL beyond `duplicate_sources` (staging file sha256s, every state-DB table row incl. schema_json, manifests, export-gate report); 934 passed/1 skipped unchanged; at base `ef1dfbc` the same fixture yields `duplicates_skipped=1` with `duplicate_sources` ABSENT |
| D2 owner's provider, never reader's | MET | `test_kaggle_mirror_of_hf_content_attributes_to_huggingface_owner` → `{"huggingface": 2, "kaggle": 0}` (Kaggle reader); `test_hf_reader_of_kaggle_owned_content_attributes_to_kaggle_owner` → `{"huggingface": 0, "kaggle": 1}` with an **HF reader**, `first_source_dataset == "kaggle:acme/mirror"` — all 27 passed |
| D3 per-dataset tally | MET | `test_kaggle_zero_yield_mirror_records_tally_and_unique_records_zero`: mirror payload `duplicate_of_provider == {"huggingface": 1}` + manifest key present; unique Kaggle dataset payload `{}` and manifest key **absent** (sparse zero); HF entry has no key; `test_kaggle_mirror_inherits_nothing_unique_rows_flow_normally` |
| D4 split integrity both directions | MET | `test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf` / `..._hf_reads_kaggle` (owner's TRAIN beats reader's ratio-1.0 draw; eval.jsonl empty; exactly one content_index row) and `test_kaggle_mirror_of_hf_eval_row_never_creates_a_train_double` (EVAL owner vs ratio-0.0 reader → skipped, no train double); leak-catch proven by mutation §6.3 |
| D5 helper robust | MET | Firsthand hostile-id probe §4.6: `unknown`, `weird:literal`, `a:b:c`, `""`, `":"`, `"::"`, `"KAGGLE:x"`, `"kagglex:acme"`, 500-char, `"\n:x"` → `huggingface`; `kaggle:x`, `kaggle:acme/mirror`, `kaggle:` → `kaggle`; never raises; output bounded by `{HF} \| QUALIFIED_KEY_PROVIDERS` |
| D6 scope | MET | tree_audit PASS: 1 modified tracked file, 649 tracked byte-identical otherwise, untracked all under allowed prefixes; diff = 146 insertions/1 deletion, all attribution-only |

Iteration-2 invariant (handoff §2.2): `sum(duplicate_sources) == duplicates_skipped` — MET,
proven structurally and dynamically: in `harvest_category` there are exactly two
`duplicates_skipped` increments (gh:7656, gh:7670), each immediately paired with a
`duplicate_sources` increment (gh:7661 same-scan, gh:7681 presence); the global-claim branch
(gh:7715-7735) carries **no** increment, only the comment. Dynamic proof: §4.2.

## 4. Firsthand checks (reproduced myself, not trusted)

### 4.1 D1 — own two-dataset HF-only fixture, `ef1dfbc` worktree vs HEAD

Script `qa_qc/reports/kaggle3_qa_d1_dump.py` (clock frozen 2026-01-01T12:00Z, schema-map
double injected). Fixture: category `python` with `org/one` = [CODE_A, CODE_B] and `org/second`
= [CODE_A (cross-dataset duplicate), CODE_C]; category `physics` with `org/three` = [CODE_A]
(global-claim branch fires). Worktree: `C:\Users\jmc53\AppData\Local\Temp\opencode\k3_qa_base_ef1dfbc`
(detached `ef1dfbc`).

- Base dump (log 09): `python: duplicates_skipped=1, duplicate_sources ABSENT`;
  `physics: cross_category_duplicates=1, duplicates_skipped=0, duplicate_sources ABSENT` —
  non-vacuous; the attribution surface is genuinely new at HEAD.
- Head dump (log 10): `python: duplicate_sources={"huggingface": 1, "kaggle": 0}`,
  `duplicates_skipped=1`; `physics: duplicate_sources={"huggingface": 0, "kaggle": 0}`,
  `cross_category_duplicates=1`, `duplicates_skipped=0` → invariant holds **with the claim
  branch firing** (staged claim hit not counted).
- Compare (log 11, script `kaggle3_qa_d1_compare.py`): **D1 COMPARISON: IDENTICAL beyond
  duplicate_sources** — summaries minus that key, every staging/view/sidecar file sha256,
  every row of every state-DB table (schema_json payloads included), both category manifests,
  and the full export-gate report are byte-identical between `ef1dfbc` and HEAD. Exit 0.

### 4.2 Invariant + falsification both ways

- HEAD: `tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing`
  PASSES (27/27 file run, log 12); fixture fires the claim branch twice (2 staged rows,
  `cross_category_duplicates == 2`, `train_rows == 2`) plus one same-scan skip
  (`duplicates_skipped == 1`, `duplicate_sources == {"huggingface": 0, "kaggle": 1}`).
- Restored increment (scratch only, `C:\Users\jmc53\AppData\Local\Temp\opencode\k3_qa_falsify`,
  built by `qa_qc/reports/kaggle3_qa_restore_increment.py`, which inserts
  `summary["duplicate_sources"][provider_of_dataset_id(claim["first_source_dataset"])] += 1`
  after gh:7724): **3 failed, 24 passed, EXIT=1** (log 13) — the invariant test fails at
  test-file line 535 with `{'huggingface': 2} != {'huggingface': 0}`, plus both claim-branch
  D2 tests. The repo tree never carried the increment (verified: `git status` unchanged after).

### 4.3 New tests fail at the pre-fix commit, for the right reason

`ef1dfbc` worktree + the new test file copied in: collection error
`ImportError: cannot import name 'provider_of_dataset_id' ... (exit 2)` (log 08) — the helper
does not exist at base. Combined with §4.1 (same fixture harvests identically at base, only the
attribution keys are absent), the failure reason is exactly "feature absent", not a behaviour
regression.

### 4.4 D2 both directions

Covered by the passing tests named in §3; the sharp direction (HF **reader** of Kaggle-owned
content → `{"kaggle": 1}`, `first_source_dataset == "kaggle:acme/mirror"`) passes, so
attribution is by owner, not reader. Source sites: gh:7678-7681
(`provider_of_dataset_id(presence["first_source_dataset"])`), gh:7661-7663 (same-scan owner =
reader itself).

### 4.5 D3 zero-yield mirror vs unique

`test_kaggle_zero_yield_mirror_records_tally_and_unique_records_zero` PASSES: mirror Kaggle
dataset (all rows HF-owned, `datasets_dup_only == 1`) records payload
`duplicate_of_provider == {"huggingface": 1}` and the manifest entry carries the key; the
unique Kaggle dataset records payload `{}` (explicit zero) and the manifest key is absent
(sparse); the HF dataset's entry/payload gain nothing. Source: gh:7682-7685, gh:7953-7957,
gh:8530-8538.

### 4.6 D5 hostile ids (firsthand probe, log 14)

```
'unknown' -> 'huggingface'      'weird:literal' -> 'huggingface'
'a:b:c' -> 'huggingface'        'kaggle:x' -> 'kaggle'
'org/raw-hub-id' -> 'huggingface'   'kaggle:acme/mirror' -> 'kaggle'
'' -> 'huggingface'  ':' -> 'huggingface'  '::' -> 'huggingface'
'KAGGLE:x' -> 'huggingface'  'kagglex:acme' -> 'huggingface'
' ' -> 'huggingface'  'a'*500 -> 'huggingface'  '\n:x' -> 'huggingface'  'kaggle:' -> 'kaggle'
QUALIFIED_KEY_PROVIDERS = frozenset({'kaggle'})
```

Total, bounded, no raise. The 13-case parametrized test plus the namespace-table mutation
test (`test_provider_parse_follows_the_qualified_key_table`) also pass — no second hard-coded
prefix list (grep: `provider_of_dataset_id` defined once at gh:6308, parsing
`QUALIFIED_KEY_PROVIDERS` at gh:6330).

### 4.7 Deviations — the two adjusted claim-branch tests and the comment blocks

Read in full (`tests/test_cross_provider_dedup.py:378-452`):
`test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf` and
`..._hf_reads_kaggle`. Their non-`duplicate_sources` assertions are all present and strict:
`cross_category_duplicates == 1`, `train_rows == 1 and eval_rows == 0`, `duplicates_skipped == 0`,
materialized corpus `== [CODE_A]` exactly once, `train.jsonl` exists with eval.jsonl empty,
exactly one `content_index` row with the owner as `first_source_dataset`. Only the
`duplicate_sources` assertion moved to `_empty_sources()` (the corrected skip-only semantics);
nothing else was weakened. (The test file is untracked, so no git diff exists against
iteration 1; the iteration-1 coder notes §4.3/§8 record the old composition, and the current
assertions match the corrected one.)

Comment accuracy (all verified against the code): the claim-branch comment gh:7725-7735 is
true — the row is staged at gh:7741 (`pending_records.append`), gh:7747 (`saved_count += 1`),
gh:7743-7746 (`train_rows`/`eval_rows`); the summary-seed comment gh:6917-6932 states the
skip-only invariant and names the two attributing branches — matches gh:7661/7681; the
`dup_of_provider` comment gh:7583-7591 and the manifest docstring gh:8452-8460 ("sparse,
non-empty, Kaggle readers only") match gh:7682-7685, gh:7953-7957, gh:8530-8538.

### 4.8 Probe-specific special-casing / swallowed exceptions scan

The diff (146+/1-) adds no `try`/`except`, no fixture names (`acme`/`mirror` appear only as
generic prose in comments, never as literals in code), and no behaviour change outside the
attribution sites. `duplicate_sources` is written at exactly two sites (gh:7661, gh:7681) and
seeded once (gh:6930); `duplicate_of_provider` at gh:7683 and gh:7955; nothing else in the
module references them except the manifest reader gh:8530-8538 (defensive coercion, degrades
to absent, never raises).

## 5. Scope / byte-identity / EOL

- Scope: CLEAN — `git status --porcelain`: 1 modified (`gemma_dataset_harvester.py`);
  untracked = 3 handoffs + coder notes + my `qa_qc/reports/` evidence (report, logs, scripts)
  + `tests/test_cross_provider_dedup.py` — all under the handoff's allowed set.
- Byte-identity: CLEAN — tree_audit: 649 tracked files checked, only the declared file
  differs from HEAD; `git diff ef1dfbc --stat` = 1 file, 146 insertions/1 deletion.
- EOL: CLEAN — tree_audit eol PASS (CR=0 in every modified/untracked text file; final run
  log 18 exit 0). My own evidence files verified byte-level: CR=0, valid UTF-8.
- Coverage: N/A (no coverage runner in this battery).

## 6. Falsification results

1. New tests at pre-fix commit `ef1dfbc` (worktree, never stash): collection `ImportError:
   provider_of_dataset_id`, exit 2 — right reason (§4.3).
2. Claim-branch increment restored in a scratch copy: 3 failed / 24 passed, exit 1, invariant
   test fails with `{'huggingface': 2} != {'huggingface': 0}` (§4.2, log 13). Repo tree
   untouched throughout.
3. D4 leak-catch mutation (scratch `k3_qa_falsify_d4`,
   `qa_qc/reports/kaggle3_qa_d4_leak_mutant.py`: `split = claim["split"]` → reader's holdout
   draw at the claim branch): **3 failed / 24 passed, exit 1** (log 16) — exactly the three
   cross-category/split tests fail, proving the D4 assertions would catch a train/eval leak.

## 7. Failures

None. (PASS verdict — no FAILURES entries.)

## 8. Open flags for the next role

- `revise_category`'s duplicate drain (gh:4853) still does not attribute — out of scope here
  (r6 exact-frozen summary; handoff scopes attribution to `harvest_category`); carried as a
  possible future task, not a defect.
- Live smoke NOT RUN by fence (no credentialed calls); the attribution surface is fully
  covered by the offline fixtures above.
- Log-capture note: Windows PowerShell 5.1 wrote the `>` captures as cp1252+CRLF and the `>>`
  exit-code appends as UTF-16LE; I recovered them byte-exactly to UTF-8/LF with
  `qa_qc/reports/kaggle3_qa_fix_logs.py` (content unedited, NUL/CR removed). Real exit codes
  were captured separately via `$LASTEXITCODE` and are quoted in §2.
- `tree_audit` invocation shape: the untracked new test file goes under `--allow-untracked`
  (the handoff's NOTE), not `--expect` — used accordingly, PASS exit 0.

## 9. Return block

```
=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: ef1dfbc0332ccf7a28d9cc659db1d84d360d07e6
TREE_AT_RETURN: 1 modified, 35 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_iter1_qa.md
BATTERY:
  pytest:           PASS 934 passed, 1 skipped (exit 0; two runs 108.32s / 105.15s)
  pyflakes:         PASS exit 0 (gemma_dataset_harvester.py + tests/test_cross_provider_dedup.py, no findings)
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0
  scope:            CLEAN (tree_audit PASS exit 0: 1 modified tracked, untracked all allowed; new test file under --allow-untracked per handoff NOTE)
  byte-identity:    CLEAN (649 tracked vs HEAD: only gemma_dataset_harvester.py differs; git diff ef1dfbc = 146 insertions/1 deletion)
  eol:              CLEAN (tree_audit eol PASS, CR=0; my evidence files verified CR=0 UTF-8)
CRITERIA:
  D1 "no behaviour change"        MET — own HF-only fixture (org/one A+B, org/second A-dup+C, physics org/three A claim hit) on ef1dfbc worktree vs HEAD: IDENTICAL beyond duplicate_sources (file sha256s, all DB rows incl schema_json, manifests, gate report); base shows duplicates_skipped=1 with key ABSENT; 934/1 suite unchanged
  D2 "owner's provider, never reader's"  MET — Kaggle reader of HF content -> {"huggingface": 2}; HF reader of Kaggle-owned -> {"kaggle": 1}, first_source_dataset kaggle:acme/mirror; sites gh:7661/7678-7681
  D3 "per-dataset tally"          MET — zero-yield mirror payload {"huggingface": 1} + manifest key; unique Kaggle {} payload, manifest key absent; HF untouched
  D4 "split integrity"            MET — both claim directions: owner TRAIN beats ratio-1.0 reader, eval empty, 1 content_index row; eval-owner vs ratio-0.0 reader: skipped, no train double; leak-catch mutation fails 3 tests
  D5 "helper robust"              MET — firsthand hostile ids all bounded, never raise; kaggle: -> kaggle, everything else incl unknown/weird:literal/a:b:c -> huggingface; parses QUALIFIED_KEY_PROVIDERS (no second prefix list)
  D6 "scope"                      MET — tree_audit PASS; only gemma_dataset_harvester.py modified among 649 tracked; no schema/ledger/status change
FIRSTHAND:
  - D1 fixture ef1dfbc-worktree vs HEAD  PASS — compare exit 0, IDENTICAL beyond duplicate_sources (logs 09/10/11)
  - invariant sum(duplicate_sources)==duplicates_skipped with claim branch firing  PASS — pinned test passes on HEAD; scratch-restored increment -> 3 failed/24 passed exit 1, {'huggingface': 2} != {'huggingface': 0} (log 13)
  - new tests at pre-fix commit  PASS — ef1dfbc worktree: ImportError provider_of_dataset_id, exit 2 (log 08); same fixture dedups identically at base, keys absent
  - D2 both directions  PASS — 27/27 new tests (log 12), incl. HF-reader-of-Kaggle direction
  - D3 mirror vs unique  PASS — test_kaggle_zero_yield_mirror_records_tally_and_unique_records_zero
  - D4 both split directions + leak-catch  PASS — claim-split mutation (reader draw wins) -> 3 failed/24 passed exit 1 (log 16)
  - D5 hostile ids  PASS — probe log 14 quoted in report §4.6
  - deviations (2 adjusted claim-branch tests + comment blocks)  PASS — non-duplicate_sources assertions intact and strict (cross_category_duplicates/train/eval/staging/single-claim); comments true vs code gh:7725-7746, 6917-6932, 7583-7591, 8452-8460
DISPOSITIONS:
  - iteration-2 correction (auditor REQUIRED-CHANGE 1 / R1: duplicate_sources counts skips only)  ACCEPT — claim-branch increment absent (gh:7715-7735 comment only); exactly two increment sites gh:7661/7681, each paired with a duplicates_skipped increment; invariant sum(duplicate_sources)==duplicates_skipped holds on HEAD fixtures with the claim branch firing (physics: cross_category_duplicates=1, duplicate_sources all-zero) and the pinning test fails when the increment is restored (falsified both ways)
FLAGS_FOR_AUDITOR:
  - revise_category drain gh:4853 remains unattributed (out of scope, r6 exact-freeze) — carried, not a failure
  - live smoke NOT RUN by fence (no credentialed calls)
  - tree_audit used with the untracked test file under --allow-untracked (handoff NOTE); PS5.1 log capture re-encoded to UTF-8/LF byte-exactly (qa_qc/reports/kaggle3_qa_fix_logs.py)
UNVERIFIED:
  - live Kaggle/HF overlap smoke — NOT RUN (fence: no credentialed live calls)
VERDICT: PASS
=== END RETURN ===
```
