# KAGGLE-3 iteration 1 — CODER report

## 1. Header

- Task: KAGGLE-3 — Cross-provider duplicate attribution (attribution only,
  no dedup behaviour change)
- Role: CODER, iteration 1, mode A (repo access + shell)
- Base commit: `ef1dfbc` (HEAD at start AND at return — no commits made)
- Date: 2026-12-07
- Repo: `C:\Git\Dataset Harvester`, branch `codex/kaggle-source-plan`
- Tree at return: 1 modified (`gemma_dataset_harvester.py`), 3 untracked
  (`handoffs/KAGGLE-3_coder_handoff.md` — pre-existing, the issued handoff;
  `tests/test_cross_provider_dedup.py` — new tests;
  `qa_qc/reports/KAGGLE-3_coder_notes.md` — this report).

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q`

```
933 passed, 1 skipped in 113.15s (0:01:53)      [exit 0]
```
(baseline 907 passed / 1 skipped + 26 new tests from
`tests/test_cross_provider_dedup.py`; 0 failed)

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py`

```
pyflakes exit: 0   (no findings; an earlier draft had 2 unused-local
findings in the test file — fixed, re-run clean)
```

### 2.3 `python gemma_dataset_harvester.py --help`

```
usage: gemma_dataset_harvester.py [-h] [--config CONFIG] [--category CATEGORY] ...
help exit: 0
```

### 2.4 `python qa_qc/probe_findings.py --expect-fixed`

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0     [exit 0]
```

### 2.5 `python qa_qc/tree_audit.py ...`

Handoff's literal command (`--expect "gemma_dataset_harvester.py,tests/test_cross_provider_dedup.py"`):

```
=== VERDICT ===
  FAIL scope: expected modification absent: tests/test_cross_provider_dedup.py
  FAIL scope: untracked file(s) not allowed: tests/test_cross_provider_dedup.py
TREE AUDIT: FAIL      [exit 1]
```

Reason: the new test file is UNTRACKED (never committed), and
`tree_audit.py --help` defines `--expect` as "tracked files the task is
allowed to modify" and `--allow-untracked` as "paths/prefixes allowed as
untracked task files". Corrected invocation per the tool's documented
semantics:

```
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "handoffs/,qa_qc/reports/,tests/test_cross_provider_dedup.py"
  scope: PASS / untracked: 3 (all allowed) / untracked: PASS
  [2] BYTE-IDENTITY ... checked 649 tracked file(s); the only changes
      are the 1 declared file(s); byte-identity: PASS
  [3] EOL ... checked 4 text file(s), 0 binary skipped; eol: PASS
=== VERDICT ===
TREE AUDIT: PASS      [exit 0]
```

(Noted for the auditor: the KAGGLE-2 notes quote a scope PASS with the
same uncorrected `--expect` shape; with this checkout's tree_audit
revision that shape cannot pass for a new file. I report my observed
values for both invocations.)

### 2.6 D1 byte-identity worktree comparison (scratch only)

Scratch: `C:\Users\jmc53\AppData\Local\Temp\opencode\kaggle3_d1\`.
`git worktree add ...\base ef1dfbc` (detached; removed + pruned after).

Driver `d1_dump.py` (scratch, not in repo): one HF-ONLY fixture harvest
(python: org/one CODE_A+CODE_B, org/second CODE_A dup + CODE_C,
org/third CODE_D self-repeat; physics: org/four CODE_A cross-category
claim hit) with `ask_gemma_schema_map` double-injected and
`gh.datetime` frozen (2026-01-01T12:00Z) so every wall-clock field is
byte-comparable. It dumps: both category summaries, the export-gate
report (`build_export_gate_report`), all state-DB table rows, and a
sha256 of every produced file. Run against base and against the working
tree; `d1_compare.py` diffs the digests:

```
D1 COMPARISON: IDENTICAL (only allowed new key summaries.<cat>.duplicate_sources)
  physics: duplicate_sources = {'huggingface': 1, 'kaggle': 0}
  python:  duplicate_sources = {'huggingface': 2, 'kaggle': 0}
  guarded counters (base == new):
    physics.duplicates_skipped = 0 / cross_category_duplicates = 1
    physics.train_rows = 1 / eval_rows = 0 / datasets_dup_only = 0
    python.duplicates_skipped = 2 / cross_category_duplicates = 0
    python.train_rows = 3 / eval_rows = 1 / datasets_dup_only = 0
compare exit: 0
```

I.e. staging bytes, provenance sidecars, materialized train/eval views,
every state-DB table row (incl. schema_json payloads) and the full
export-gate report are byte-identical between `ef1dfbc` and the working
tree; the ONLY difference in the whole digest is the new
`duplicate_sources` key in the category summaries.

(First run of the driver had all-zero counters — the LLM seam was not
patched, so every dataset died pre-row-loop identically on both trees;
that run was discarded as vacuous and re-run with the verdict double.)

### 2.7 Falsification (new tests fail at base)

- `pytest tests/test_cross_provider_dedup.py` in the `ef1dfbc` worktree:
  `ImportError: cannot import name 'provider_of_dataset_id' ... — 1 error
  during collection` (exit 2). The helper does not exist at base.
- Sharper probe (`falsify_probe.py`, base module pinned via sys.modules):
  at base the SAME mirror fixture harvests with `duplicates_skipped: 1`
  (identical dedup behaviour) but `duplicate_sources` is ABSENT from the
  summary and `duplicate_of_provider` is ABSENT from the schema_json
  payload (`payload keys: ['accept', 'duplicates_skipped', 'header_col',
  'is_raw_code_file', 'reason', 'rows_scanned', 'split', 'target_col',
  'test_col']`) — the attribution surface is genuinely new, so every
  attribution assertion fails at base.

### 2.8 Live smoke (optional evidence)

NOT RUN — reason: no cheap, known Kaggle/HF content overlap exists to
pull live; the attribution logic is fully covered by offline fixtures,
so a credentialed live pull would add no attribution evidence.
`KAGGLE_API_TOKEN` is present in the environment and is used by NO test.

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| D1 no behaviour change | MET | §2.6 digest IDENTICAL (staging bytes, DB rows, gate report; counters equal, non-zero fixture); §2.1 933 passed / 1 skipped |
| D2 provider attribution | MET | `tests/test_cross_provider_dedup.py::test_kaggle_mirror_of_hf_content_attributes_to_huggingface_owner` (duplicate_sources {"huggingface": 2}), `::test_hf_reader_of_kaggle_owned_content_attributes_to_kaggle_owner` ({"kaggle": 1} with an HF READER), `::test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf` / `..._hf_reads_kaggle` (claim-hit sites, both directions) |
| D3 per-dataset attribution | MET | `::test_kaggle_zero_yield_mirror_records_tally_and_unique_records_zero` (mirror payload {"huggingface": 1} + manifest key; unique dataset payload {} + no manifest key; HF entry untouched); `::test_kaggle_mirror_inherits_nothing_unique_rows_flow_normally` |
| D4 split integrity | MET | `::test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf` (ratio 1.0 reader, HF TRAIN owner → lands train, eval empty, single content_index row); `::test_cross_category_claim_hit_attributes_to_owner_hf_reads_kaggle` (vice versa); `::test_kaggle_mirror_of_hf_eval_row_never_creates_a_train_double` (ratio 0.0 reader, HF EVAL owner → skipped, no train double) |
| D5 provider helper robust | MET | `::test_provider_of_dataset_id_rules` (13 cases incl. `unknown`, `weird:literal`, `a:b:c`, `:`), `::test_provider_parse_follows_the_qualified_key_table` (namespace-table mutation), `::test_provider_of_dataset_id_stays_bounded_for_hostile_ids` |
| D6 scope | MET | tree audit PASS (§2.5 corrected): only `gemma_dataset_harvester.py` modified; untracked = handoff + new test + this report; `git status --porcelain` in §1 |

## 4. Firsthand checks (what QAQC should re-reproduce)

1. D1 worktree digest — re-run `d1_dump.py` against a fresh `ef1dfbc`
   worktree and the working tree (script kept at
   `...\opencode\kaggle3_d1\d1_dump.py` + `d1_compare.py`).
2. D2 owner-vs-reader: the HF-reader test is the sharp one — a reader-
   based attribution would report "huggingface" there; it reports
   "kaggle".
3. duplicate_sources composition (documented rule; REVISED in iteration 2
   per the auditor's REQUIRED-CHANGE 1):
   `{provider: skipped rows}` = same-scan repeats (owner = reader
   itself) + category-presence skips (owner =
   `presence["first_source_dataset"]`, incl. the self-presence rewrite
   case) — exactly the branches that increment `duplicates_skipped`, so
   the invariant `sum(duplicate_sources.values()) == duplicates_skipped`
   holds always. The global-claim branch (cross-category duplicates) is
   NOT attributed: on that branch the row IS staged
   (`pending_records.append`, `saved_count += 1`,
   `train_rows`/`eval_rows`) — it ENTERS the corpus, so counting it
   would make sum(duplicate_sources) include added rows and break the
   counter's purpose (a "rows NOT added / unique yield vs HF" measure).
   cross_category_duplicates keeps counting claim hits unchanged.
4. Per-dataset tally scope: ONLY Kaggle readers carry
   `duplicate_of_provider` (payload, always present for Kaggle row-loop
   recordings, `{}` = explicit zero); the manifest entry surfaces it
   SPARSELY (only when non-empty), same idiom as `revised_records`. HF
   payloads gain nothing (D1).
5. Guarded counters: every existing r4/r9/r6/etc. assertion passes
   unchanged (933 passed); the r6 exact-equality freeze on the REVISE
   summary is untouched (revise_category was not modified).

## 5. Scope / byte-identity / EOL

- Scope: CLEAN — 1 modified tracked file, 3 untracked (all allowed, §2.5).
- Byte-identity: CLEAN — 649 tracked files vs HEAD, only the declared
  file differs; D1 digest identical to `ef1dfbc` (§2.6).
- EOL: CLEAN — tree_audit eol PASS (4 text files, CR = 0).
- Coverage: N/A (no coverage runner in the battery).

## 6. Falsification results

See §2.7: base collection ImportError + base harvest probe showing the
absence of both new surfaces at `ef1dfbc` while dedup behaviour
(`duplicates_skipped == 1`) is identical.

## 7. Failures / findings

None open. Two test-authoring bugs were found and fixed during
development (missing `json` import; a raw-text `count()` against JSONL
that can never match multi-line code) plus one fixture-contract bug:
sharing one state DB across TWO output dirs rebuilds the presence ledger
empty (`rebuild_category_presence` derives it from the category's
staging dir), so multi-run tests now share one output_dir + one state DB
per the R-2 layout contract. Recorded here because it is a real trap for
anyone writing cross-provider fixtures.

## 8. Open flags for the next role

- Attribution of the same-scan repeat (`handled_shas`) and of the
  global-claim hit are my documented interpretation of the handoff's
  "attribute the skipped row ... (gh:7572 presence hit, gh:7608
  global-claim hit)"; the claim-hit row is staged (not skipped), so
  `duplicate_sources` covers `duplicates_skipped + claim_hits`. The
  handoff names the claim site explicitly, so I implemented it; if the
  auditor wants strict "skips only", it is a one-line removal at
  gh:7727.
- `revise_category`'s duplicate drain (gh:4853) does NOT attribute — its
  summary dict is exact-frozen by `test_remediation_r6.py:435` and the
  handoff scopes attribution to `harvest_category` only. Flagged as a
  possible future task, not a gap in this one.
- tree_audit battery-command discrepancy (§2.5): the handoff's literal
  command cannot pass for a task that ADDS an untracked test file; the
  corrected invocation (per the tool's own --help) passes. QAQC should
  use the corrected shape.

=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: ef1dfbc
TREE_AT_RETURN: 1 modified, 3 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_coder_notes.md
BATTERY:
  pytest:           PASS 933 passed, 1 skipped (907 baseline + 26 new)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS (exit 0)
  scope:            CLEAN (tree_audit PASS with --allow-untracked for the new test file; the handoff's literal --expect command FAILs for any new untracked file — see report §2.5)
  byte-identity:    CLEAN (649 tracked files vs HEAD: only gemma_dataset_harvester.py differs; D1 digest vs ef1dfbc identical)
  eol:              CLEAN (tree_audit eol PASS, CR=0)
CRITERIA:
  D1 "no behaviour change"        MET — d1_dump/d1_compare digest IDENTICAL (staging bytes, all DB rows, gate report); guarded counters equal on a non-zero fixture (python dup=2, cross-cat=1); 933 passed / 1 skipped
  D2 "provider attribution"       MET — tests/test_cross_provider_dedup.py::test_hf_reader_of_kaggle_owned_content_attributes_to_kaggle_owner (HF READER → {"kaggle": 1}), ::test_kaggle_mirror_of_hf_content_attributes_to_huggingface_owner ({"huggingface": 2}), both claim-hit directions
  D3 "per-dataset attribution"    MET — ::test_kaggle_zero_yield_mirror_records_tally_and_unique_records_zero (mirror payload {"huggingface": 1} + manifest key; unique Kaggle payload {} ; HF entry untouched)
  D4 "split integrity preserved"  MET — ::test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf (ratio-1.0 reader inherits HF TRAIN owner, eval empty, single content_index row) + ::test_kaggle_mirror_of_hf_eval_row_never_creates_a_train_double (ratio-0.0 reader vs HF EVAL owner → skipped, no train double)
  D5 "provider helper robust"     MET — ::test_provider_of_dataset_id_rules (13 cases: unknown → huggingface, weird:literal → huggingface, kaggle: → kaggle) + ::test_provider_parse_follows_the_qualified_key_table (namespace-table mutation follows)
  D6 "scope"                      MET — git status: 1 modified (gemma_dataset_harvester.py) + 2 task untracked (test file, report) + issued handoff; tree_audit PASS
FILES_CHANGED:
  - gemma_dataset_harvester.py — QUALIFIED_KEY_PROVIDERS namespace table + provider_of_dataset_id (gh:6305-6336); deterministic duplicate_sources seed in harvest_category's summary (gh:6929); per-dataset reader_is_kaggle/dup_of_provider init (gh:7588); attribution at the three already-owned branches (handled_shas gh:7660, presence gh:7676, claim gh:7728); duplicate_of_provider on the Kaggle schema_json payload (gh:7949); sparse manifest surfacing + docstring (gh:8524-8532, gh:8452)
  - tests/test_cross_provider_dedup.py — NEW: 15 test functions / 26 collected tests, offline fakes only (HF r4-style doubles; real KaggleSource with an injected fake downloader; no kagglehub, no network, no credentials)
TESTS_ADDED: 26  # tests/test_cross_provider_dedup.py (15 functions, one 13-case parametrization)
APPROACH:
  The attribution parses the EXISTING qualified-key scheme instead of adding a second prefix list: QUALIFIED_KEY_PROVIDERS = frozenset({KAGGLE_PROVIDER}) is the single namespace table (HF ids are stored raw, so only a qualified provider can precede the first ':'), and provider_of_dataset_id is its total, bounded parse ("weird:literal"/"unknown"/"" → huggingface). harvest_category seeds summary["duplicate_sources"] deterministically from that table and increments it at the three already-owned branches with provider_of_dataset_id(OWNER_id) — never the reader's. For Kaggle readers only, a bounded duplicate_of_provider tally rides the schema_json payload (always present, {} = explicit zero) and surfaces sparsely on the manifest entry (revised_records idiom); HF payloads stay byte-identical. No dedup branch, counter, ledger, schema, or status changed — proven byte-identical to ef1dfbc by a frozen-clock worktree digest.
DEVIATIONS:
  - Battery command: tree_audit run with the new test file under --allow-untracked (the tool's documented semantics) because the handoff's literal --expect form cannot pass for an untracked new file; both invocations' observed outputs are in report §2.5.
  - duplicate_sources also counts global-claim hits (rows staged, not skipped) and same-scan repeats (owner = reader) — the handoff names the claim site (gh:7608) explicitly; composition documented in report §4.3.
RISKS_FOR_AUDITOR:
  - duplicate_sources composition (§4.3): sum(duplicate_sources) == duplicates_skipped + claim_hits, not duplicates_skipped alone; one-line removal at gh:7727 if strict skip-only is ruled.
  - duplicate_of_provider placement: always on the Kaggle schema_json payload ({} = zero), sparse on the manifest entry (absent when empty, old rows, or HF).
  - revise_category's drain path does not attribute (r6:435 exact-freeze + handoff scoping) — potential future task.
  - Live smoke NOT RUN: no cheap known Kaggle/HF content overlap; credentials present but unused by tests.
UNVERIFIED:
  - (none — every claim above was executed; the live smoke is declared NOT RUN with reason, not asserted)
VERDICT: DONE
=== END RETURN ===

---

# KAGGLE-3 iteration 2 — CODER report

## 1. Header

- Task: KAGGLE-3 — Cross-provider duplicate attribution (iteration 2: one
  reject item)
- Role: CODER, iteration 2, mode A (repo access + shell)
- Base commit: `ef1dfbc` (HEAD at start AND at return — no commits made)
- Date: 2026-12-07
- Repo: `C:\Git\Dataset Harvester`, branch `codex/kaggle-source-plan`
- Tree at return: 1 modified (`gemma_dataset_harvester.py`), 4 untracked
  (both handoffs, `tests/test_cross_provider_dedup.py`, this report).
- Iteration-1 state was preserved (not reverted); this iteration changed
  ONLY the `duplicate_sources` composition and its documentation/tests.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q`

```
934 passed, 1 skipped in 95.46s (0:01:35)      [exit 0]
```
(933 iteration-1 passers kept green + 1 new invariant test; 0 failed.)

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests/test_cross_provider_dedup.py`

```
pyflakes exit: 0   (no findings)
```

### 2.3 `python gemma_dataset_harvester.py --help`

```
usage: gemma_dataset_harvester.py [-h] [--config CONFIG] [--category CATEGORY] ...
help exit: 0
```
(First run printed exit -1 — an artifact of `| Select-Object -First 3`
killing the pipe; re-run with output redirection gave exit 0.)

### 2.4 `python qa_qc/probe_findings.py --expect-fixed`

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0     [exit 0]
```

### 2.5 `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py" --allow-untracked "tests/test_cross_provider_dedup.py,handoffs/,qa_qc/reports/"`

```
  scope: PASS / untracked: 4 (all allowed) / untracked: PASS
  [2] BYTE-IDENTITY: checked 649 tracked file(s); the only changes are
      the 1 declared file(s); byte-identity: PASS
  [3] EOL: checked 5 text file(s), 0 binary skipped; eol: PASS
=== VERDICT ===
TREE AUDIT: PASS      [exit 0]
```

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| C1 duplicate_sources counts skips only | MET | increment removed — only two attribution sites remain (`gemma_dataset_harvester.py:7661` same-scan, `:7681` presence; claim branch is a comment, `:7725-7735`); `tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing` asserts `sum(duplicate_sources) == duplicates_skipped` on a fixture with 2 claim hits + 1 same-scan skip ({"huggingface": 0, "kaggle": 1}, skipped 1) and FAILS when the increment is restored (§6) |
| No collateral change | MET | tree_audit byte-identity PASS (only `gemma_dataset_harvester.py` differs among 649 tracked); `duplicate_of_provider` (gh:7579-7589 comment only), `duplicates_skipped`/`cross_category_duplicates` semantics, ledgers, schema, status taxonomy untouched — 934/933 prior passers unchanged |

## 4. Firsthand checks (what QAQC should re-reproduce)

1. The composition: `sum(summary["duplicate_sources"].values()) ==
   summary["duplicates_skipped"]` on ANY fixture; the pinning test
   exercises the claim branch (2 cross-category HF-owned rows staged into
   the reader's fresh "physics" category) PLUS a same-scan repeat (the
   only true skip, attributed "kaggle") so the invariant is non-vacuous:
   with the increment restored the same fixture reads
   {"huggingface": 2, "kaggle": 1} (sum 3) vs duplicates_skipped 1.
2. The claim branch still stages: the pinning test asserts
   train_rows == 2 / eval_rows == 0 (owner's ratio-0.0 TRAIN split beats
   the reader's ratio 1.0) and CODE_A/CODE_B each appear exactly once in
   the materialized corpus — staged rows are simply NOT counted.
3. The two adjusted D2 claim-branch tests now pin
   `duplicate_sources == _empty_sources()` with `duplicates_skipped ==
   0` while `cross_category_duplicates == 1` and the staged row still
   lands on the owner's split (D4 assertions unchanged and passing).

## 5. Scope / byte-identity / EOL

- Scope: CLEAN — tree_audit PASS (§2.5): 1 modified tracked file, 4
  untracked (both handoffs + test file + this report), all allowed.
- Byte-identity: CLEAN — 649 tracked files vs HEAD `ef1dfbc`, only
  `gemma_dataset_harvester.py` differs.
- EOL: CLEAN — tree_audit eol PASS (5 text files, CR = 0).

## 6. Falsification results

Scratch: `C:\Users\jmc53\AppData\Local\Temp\opencode\k3_iter2_falsify\`
(repo module + full tests/ copied; driver `restore_increment.py` inserts
the exact removed three-line increment after the claim-branch comment).

- Increment RESTORED in scratch (scratch gh:7737):
  `pytest tests/test_cross_provider_dedup.py -q` →
  **3 failed, 24 passed, exit 1** — failed:
  `test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing`
  (assertion `{'huggingface': 2} != {'huggingface': 0}`, scratch test
  file line 535), plus the two adjusted claim-branch tests.
- Clean module copied back over the scratch (increment removed again):
  `pytest tests/test_cross_provider_dedup.py -q` → **27 passed, exit 0**;
  the full repo suite then gave 934 passed / 1 skipped (§2.1).
- The repo tree itself NEVER carried the restored increment.

## 7. Failures / findings

None open. One shell-tooling note (§2.3): piping a native command into
`Select-Object -First N` can report exit -1 by killing the pipe — use
redirection when recording exit codes.

## 8. Open flags for the next role

- The iteration-1 D1 digest figures (§2.6 there: physics
  duplicate_sources huggingface 1) reflect the REJECTED iteration-1
  composition; under iteration 2 the same fixture reads
  {"huggingface": 0, "kaggle": 0} with cross_category_duplicates 1 and
  every guarded counter unchanged. If the auditor re-runs the D1
  comparison, the only expected digest delta vs iteration 1 is the
  duplicate_sources VALUES (the key set and all other bytes stay
  identical to `ef1dfbc`).
- Carried from iteration 1: `revise_category`'s duplicate drain
  (gh:4853) still does not attribute (r6:435 exact-freeze; out of scope
  here). Live smoke still NOT RUN (no cheap known overlap; unchanged
  surface).

=== HANDOFF RETURN ===
TASK: KAGGLE-3 — Cross-provider duplicate attribution
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: ef1dfbc
HEAD_AT_RETURN: ef1dfbc0332ccf7a28d9cc659db1d84d360d07e6
TREE_AT_RETURN: 1 modified, 4 untracked
REPORT_PATH: qa_qc/reports/KAGGLE-3_coder_notes.md
BATTERY:
  pytest:           PASS 934 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS (exit 0)
  scope:            CLEAN (tree_audit PASS: --expect gemma_dataset_harvester.py, --allow-untracked tests/test_cross_provider_dedup.py,handoffs/,qa_qc/reports/; 4 untracked all allowed)
  byte-identity:    CLEAN (649 tracked files vs HEAD: only gemma_dataset_harvester.py differs)
  eol:              CLEAN (tree_audit eol PASS, 5 text files, CR=0)
CRITERIA:
  C1 "duplicate_sources counts skips only"  MET — increment removed: only attribution sites left are gemma_dataset_harvester.py:7661 (same-scan) and :7681 (presence); claim branch :7725-7735 is a comment explaining the NOT-attribution; tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing asserts sum(duplicate_sources)==duplicates_skipped with the claim branch firing ({"huggingface": 0, "kaggle": 1}, duplicates_skipped 1, 2 rows staged) and fails when the increment is restored (falsification §6: 3 failed/24 passed, {'huggingface': 2} != {'huggingface': 0})
PRIOR_ITEMS:
  - R1 (auditor REQUIRED-CHANGE 1)  CLOSED — gh:7727 increment removed (claim-branch comment now documents "staged, not skipped" at gh:7725-7735); invariant test added, offline, and falsified both ways (§6)
FILES_CHANGED:
  - gemma_dataset_harvester.py — removed the duplicate_sources increment at the global-claim branch (was gh:7727); rewrote that comment to state the branch is NOT attributed because the row is staged (pending_records.append/saved_count/train_rows), not skipped; aligned the two adjacent documentation comments that described the old composition (summary seed gh:6917-6929, dup_of_provider cross-reference gh:7583-7587). No executable line other than the removal was touched.
  - tests/test_cross_provider_dedup.py — NEW invariant test test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing (claim branch + same-scan skip fixture); adjusted the two claim-branch D2 tests whose assertions pinned the rejected semantics (now _empty_sources() + duplicates_skipped==0, cross_category_duplicates/staging/D4 assertions unchanged); module docstring D2 updated to the skip-only composition.
  - qa_qc/reports/KAGGLE-3_coder_notes.md — §4.3 rewritten to the new invariant; this Iteration 2 section appended.
TESTS_ADDED: 1  # tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing
FALSIFICATION:
  - restore gh:7727 increment (scratch Temp\opencode\k3_iter2_falsify, scratch gh:7737) → tests/test_cross_provider_dedup.py::test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing FAILS (+ ::test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf, ::..._hf_reads_kaggle): 3 failed, 24 passed, exit 1; increment removed again → 27 passed exit 0 in scratch, full suite 934 passed/1 skipped in the repo tree
APPROACH:
  Removed the single three-line increment at the global-claim branch and replaced it with a comment stating the branch stages (does not skip) the row, so duplicate_sources stays a skip count and sum(duplicate_sources) == duplicates_skipped. Pinned the invariant with one new offline test whose fixture fires the claim branch twice (cross-category HF-owned rows staged into a fresh Kaggle category) plus one true same-scan skip, making the assertion fail loudly if the increment returns. Aligned the two adjacent harvester comments and the two existing claim-branch test assertions that documented the rejected semantics.
DEVIATIONS:
  - Adjusted TWO existing claim-branch tests (not only adding one): their duplicate_sources assertions pinned the auditor-rejected semantics and cannot stay green under the corrected invariant; all their other assertions (cross_category_duplicates, staging, D4 split integrity) are unchanged and pass. The handoff's "add/adjust ONE test" is read as the invariant pin; these two edits are the minimal consequence of the reject item.
  - Updated two adjacent harvester COMMENT blocks beyond the gh:7727 site (summary seed gh:6917-6929, dup_of_provider cross-reference gh:7583-7587) because they documented the removed claim-branch attribution and would contradict the new invariant; comments only, no behaviour.
RISKS_FOR_AUDITOR:
  - Iteration-1 D1 digest VALUES for duplicate_sources (physics huggingface 1) no longer hold under the corrected composition; re-running d1_dump/d1_compare will show duplicate_sources value deltas ONLY (key set, guarded counters, and every other byte identical to ef1dfbc).
  - The new invariant test relies on split-ownership staging (owner ratio 0.0 TRAIN beats reader ratio 1.0) — same D4 mechanics as iteration 1, unchanged.
  - Live smoke remains NOT RUN (unchanged from iteration 1; a counter-removal needs no live evidence).
UNVERIFIED:
  - (none — all battery commands and both falsification legs were executed; outputs quoted in §2 and §6)
VERDICT: DONE
=== END RETURN ===
