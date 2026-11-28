# R-15 — QAQC verification report (iteration 1)

**Task:** R-15 — Test expansion & harness hardening (P2, ~2 dd)
**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**HEAD at verification:** `0c3b654` (R-11, audited) · tree DIRTY (coder's changes present)
**Verifier:** QAQC subagent (independent of the coder's model family) — no source/test file was modified; all artifacts live under `qa_qc/reports/R-15_iter1_*`.

---

## 0. Scope of what was verified

The rebased binding target (REMEDIATION_PLAN.md §3 R-15 + the task row) was verified item by item:

| # | Criterion (source) | Verdict |
|---|---|---|
| C1 | §4 untested paths — all covered (AUDIT_REPORT §4 "Untested paths", 7 bullets) | **PASS** |
| C2 | `HAS_FRESHNESS_AUDITOR` injectable (monkeypatch, not environment-dependent) | **PASS** |
| C3 | mock API mirrors hub 1.x `DatasetInfo` incl. `datetime` `last_modified` (L-7) | **PASS** |
| C4 | regression tests from probes P1–P8 | **PASS (with flag F7)** |
| C5 | ≥ 25 tests (rebase: already exceeded) | **PASS** (462 → 556 collected) |
| C6 | **coverage ≥ 85 % of the harvester module** | **PASS (99 %)** |
| C7 | **suite green with AND without `dataset_freshness_auditor` importable** | **PASS** (555+1 skip / 556) |
| C8 | carried pins: R-1, R-3, R-4, R-6, R-7, R-10, R-12, R-13, R-11 (doc+pin), §4, probes | **PASS (1 flag F6)** |
| C9 | module delta prose-only | **PASS** (two independent proofs) |
| C10 | frozen files byte-identical · scope = 6 files · CR 0 | **PASS (1 pre-existing note F8)** |
| C11 | no weakened / removed assertions | **PASS** (0 removed test IDs, 0 removed asserts) |
| C12 | falsification against the pre-fix baseline | **PASS** (70 F / 21 P / 1 S reproduced) |

Overall: **12/12 criteria PASS**, with 8 non-blocking flags for the auditor (F1–F8). No FAIL condition from the gate list was met.

---

## 1. Commands run (battery) + trimmed outputs

### 1.1 Full suite — default environment

```
$ python -m pytest tests -q
555 passed, 1 skipped in 25.48s
$ python -m pytest tests -q -rs
SKIPPED [1] tests\test_remediation_r15.py:371: could not import 'dataset_freshness_auditor': No module named 'dataset_freshness_auditor'
555 passed, 1 skipped in 22.08s
```

The single skip is the `pytest.importorskip("dataset_freshness_auditor")`-gated test
(`test_package_importable_world_routes_through_the_package`) — it skips in the default
environment and PASSES under the stub (§1.3). Reproduced twice, stable.

### 1.2 Full suite — with a contract-plausible `dataset_freshness_auditor` importable

Stub site: `C:\Users\jmc53\AppData\Local\Temp\opencode\r15_stub_site` (outside the repo; the
r15 file's own `_write_stub_package()` writes an equivalent tree into a pytest tmp dir).

```
$ $env:PYTHONPATH="...r15_stub_site"; python -m pytest tests -q
556 passed in 19.68s          # 555 + the previously-skipped importorskip test
```

Stub package content audited (read in full): `dataset_freshness_auditor/__init__.py`,
`scripts/audit_and_revise.py` (`audit_python_record`, `revise_python_record`),
`scripts/multilang_auditors.py` (`audit_java_record`). The stub answers from **its own AST
walk**, it is deliberately **not** built-in-identical (its docstring says so) — i.e. it is
contract-plausible, which is what the L-6 criterion needs. It is never written into the repo
(temp dir only), and `requirements.txt` is untouched (§3.2).

### 1.3 pyflakes (module + tests + qa_qc)

```
$ python -m pyflakes gemma_dataset_harvester.py tests qa_qc
(no output)   exit=0
```

### 1.4 Probe battery — per-line interpretation (never the exit code)

Default environment — all 13 assertions print `INFO`:

```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path ...
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate ...
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record ...
[INFO] P2a decorated function sliced WITHOUT its decorator ...
[INFO] P2b async def functions are never harvested ...
[INFO] P3 substring deprecation check quarantines VALID code ...
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping ...
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run ...   (x3 lines)
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records ...
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist ...
[INFO] P8 identical full_code with different headers lands in BOTH splits ...
PROBES COMPLETE: 0/13 suspected defects confirmed.
```

With the stub package on `PYTHONPATH` — **byte-identical per-probe output**, still
`0/13 confirmed`, no line flipped to `BUG-CONFIRMED` → **no regression**.
No probe is mapped to R-15 in AUDIT_REPORT.md §7 Appendix A (all 13 map to earlier DONE
tasks: P1a–P1c/P4 → R-1, P2a/P2b → R-10, P3 → R-7, P5 → R-1/R-3, P6 → R-3, P7 → R-2,
P8 → R-4); all of those probes print INFO, which is the required state.

### 1.5 Coverage — independent re-measure

```
$ python -m coverage run -m pytest tests -q
555 passed, 1 skipped in 19.37s
$ python -m coverage report -m --include=gemma_dataset_harvester.py
Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
gemma_dataset_harvester.py    1426     13    99%   140-141, 150-151, 162-163, 168-169, 2316, 2354, 2795, 4459, 4463
TOTAL                         1426     13    99%
```

**99 % ≥ 85 % → criterion C6 PASS.** The `.coverage` artifact was deleted afterwards
(`Test-Path .coverage` → False) and no `.coverage` file was present in the tree before my
run either (the coder cleaned up).

**Residue classification — verified line by line (not taken on trust):**

| Line(s) | What it is | Coder's claim | My independent finding |
|---|---|---|---|
| 140-141, 150-151, 162-163 | `except ImportError:` sentinels for `yaml`, `huggingface_hub`, `huggingface_hub.errors` | "import guards subprocess-covered" | **CONFIRMED as exercised out-of-process**: `test_subprocess_missing_pyyaml_guard_fires` blocks `yaml` (`sys.modules['yaml']=None`) and asserts `gh.yaml is None` + the friendly RuntimeError; `test_subprocess_missing_hub_guard_blocks_harvest_not_revise` blocks `huggingface_hub` and asserts `gh.HfApi is None`, `gh._HubBadRequestError is None`, the harvest-mode RuntimeError **and** that `--revise` still completes. (Subprocess coverage is not merged into the parent's `.coverage`, hence the lines stay "missed" — the claim is about *exercise*, not about the coverage table.) |
| 168-169 | the `dataset_freshness_auditor` import success path | covered in the with-stub world | CONFIRMED — the module's import block binds the hooks and sets the flag True (proved in-process by the stub run, where `test_package_importable_world_routes_through_the_package` asserts `gh.HAS_FRESHNESS_AUDITOR is True` and `gh.audit_python_record.__module__ == "dataset_freshness_auditor.scripts.audit_and_revise"`) |
| 4459, 4463 | `main()` body + `if __name__ == "__main__"` | "main() subprocess-covered" | CONFIRMED — `test_subprocess_cli_main_entry_revise_mode` runs `python gemma_dataset_harvester.py --config … --revise` as a script and asserts rc=0 + the manifest's `run.mode == "revise"`, `category_scope`, `categories_failed == 0` |
| 2316 | `_codemod_rules`: `if attr not in dotted_attrs: continue` | "defensive by construction" | **CONFIRMED unreachable**: `dotted_attrs` is produced by `_deprecated_symbol_patterns()` from the *same* `DEPRECATED_SYMBOLS` set that the loop iterates; for the shipped set every dotted symbol's attr is a `dotted_attrs` key (`{'bool','int'}` ⊇ {bool,int}) — the branch cannot be taken. (`qa_qc/reports/R-15_iter1_residue_probe.py`) |
| 2354 | `_apply_token_edits`: `if not (1 <= row_idx <= len(lines)): continue` | "defensive by construction" | **CONFIRMED unreachable**: edits come from `tokenize.generate_tokens(io.StringIO(source).readline)`; `StringIO.readline` splits on `\n` only, so token rows count `\n` occurrences and `row_idx ≤ len(source.split("\n"))` always. Probed with a bare-`\r` source: the codemod still applied (`iteritems->items`) and 2354 was NOT executed. |
| 2795 | revise pass 2: `if content_sha is None or content_sha in existing: continue` | "defensive by construction" | **WRONG — the line IS reachable** (flag F1). I constructed the input: revise once (the revised content lands in the corpus staging file and is claimed in the DB) → delete the `content_index` / `content_category` rows (DB restored / rows lost) → re-seed the stale quarantine slot → revise again: the re-revised candidate's content sha is already in the destination staging file → **line 2795 executes** (tracer-verified, `qa_qc/reports/R-15_iter1_residue_2795.py`). The `content_sha is None` half is indeed unreachable (a candidate always carries a `str` `full_code`). Behaviourally the branch is a correct idempotence guard, so this is a **coverage-classification defect + a missing test opportunity**, not a correctness bug. Per the gate: flag, not fail. |

---

## 2. Acceptance-criteria audit — criterion-by-criterion evidence

### C1 — §4 untested paths (AUDIT_REPORT §4 "Untested paths")

| §4 bullet | Evidence (test id) | Verdict |
|---|---|---|
| `normalize_row` edges: missing/empty `target_col`, oversize drop, `test_col` string vs list, non-python categories | `test_normalize_row_edge_matrix` (6 params), `test_normalize_row_non_python_category_generic_path`, `test_normalize_row_lenient_coercion_never_raises_on_garbage`, oversize drop in `test_truncation_and_rows_scanned_parity_on_cache_hit` | PASS |
| LLM-output adversarial cases (fenced JSON, string booleans, hallucinated columns) | `test_parse_schema_map_fence_escape_and_reason_coercions` (4 params), `test_parse_schema_map_balanced_but_invalid_json_is_loud`, `test_parse_schema_map_rejects_numeric_is_raw_code_file` (4 params), `test_parse_schema_map_rejects_non_string_columns` (9 params) + the R-1 suite | PASS |
| `needs_harvest` matrix for LOAD_ERROR / GEMMA_ERROR / EMPTY_DATASET | R-5 suite (pre-existing) + `test_last_modified_only_change_reenables_and_restarts_the_streak`, `test_needs_harvest_treats_a_naive_next_eligible_as_utc` | PASS |
| `slice_python_functions`: decorators, async, syntax error, one-liners, >40 lines, docstring-only bodies | R-10 suite + `test_slice_python_functions_degenerate_inputs_yield_nothing` (8 params), `test_decorated_follows_undecorated_adjacency`, `test_exotic_decorator_with_blank_line_pulls_start_to_the_at_line` | PASS |
| `check_freshness` both branches (with/without auditor) | r15 L-6 matrix (6 marked tests) + `tests/conftest.py` pin + out-of-process proof (§4 below) | PASS |
| `main()`: config loading, unknown `--category`, manifest writing, missing-yaml path | `test_subprocess_cli_main_entry_revise_mode` (CLI + `__main__` + argparse), `test_missing_config_file_surfaces_file_not_found`, `test_revise_mode_category_failure_is_isolated` (incremental manifest + per-category isolation), `test_run_harvest_mode_hub_guard_in_process`; unknown `--category` pre-existing in `tests/test_remediation_r9.py` | PASS |
| no stale rows after re-harvest (C-2) | R-2/R-4 suites + `test_cross_category_duplicates_refire_after_bumps_owner_split_stable`, `test_staging_write_crash_window_leaves_prior_state_intact` | PASS |

### C2 — `HAS_FRESHNESS_AUDITOR` injectable, machine-independent (L-6)

`tests/conftest.py` (new, 67 lines) registers the marker `freshness_auditor_world` and adds an
**autouse, function-scoped** fixture that pins `gh.HAS_FRESHNESS_AUDITOR = False` for every
test **without** that marker; marked tests are skipped by the pin and own the flag.

I did not accept this on the coder's word — I built an adversarial scratch suite **outside the
repo** (`%TEMP%\opencode\R15_scratch\{conftest.py copy, test_scratch_pin.py}`) with 4 assertions
and ran it in **both worlds**:

| Assertion | default env | stub world (import-time True) |
|---|---|---|
| unmarked test sees the built-in world (False) | PASS | PASS (import-time was True → the pin really overrides it) |
| marked test is NOT pinned (sees the import-time value) | PASS | PASS |
| unmarked test's **own** `monkeypatch.setattr(..., True)` wins over the pin (LIFO) | PASS | PASS |
| the pin does not leak: a later **marked** test sees the import-time value again | PASS | PASS |

So the pin is LIFO-correct, does not leak across tests, and genuinely makes the frozen suites
machine-independent — the mechanism is not "the suite happens to pass here".

### C3 — hub 1.x mock contract (L-7)

`HubDatasetInfo` (r15:588) carries `id`, `sha`, `last_modified: datetime` (a **real**
`datetime(2026,3,14,12,30, tzinfo=utc)`), `gated`, `card_data`. `HubApi.list_datasets` (r15:613)
**honours** the kwargs the frozen `MockHfApi` ignored: `search` selects a registered catalog
(an unregistered query answers zero results, like the Hub), `sort` selects the rank list,
`limit` slices the answer, `expand` is accepted and recorded.

* The recorded `expand` set asserted by the test (`["cardData","gated","lastModified","sha"]`)
  equals the module's own constant `_LICENSE_EXPAND_PROPERTIES = ("cardData","gated","lastModified","sha")`
  (module:2912) which `_list_datasets_enriched` passes as `expand=list(...)` (module:3055) — **exact match**.
* `limit == top_k * 2` matches `fetch_top_datasets` (module:3120) — the test asserts `limit == 10` for `top_k=5`.
* `str(datetime)` sensitivity (AUDIT_REPORT Appendix B) is pinned end-to-end:
  `test_datetime_last_modified_stringified_into_state_row` asserts `db.dataset_row(...)["last_modified"] == str(stamp)`
  **and** the manifest entry — the value really flows through `fetch_top_datasets` → state row.
* Both sort-key spellings are covered: `test_trending_camel_case_fallback_serves_0x_contract`
  (primary `trending_score` raises → 0.x `trendingScore` answers; `api.sorts == ["downloads","likes","trending_score","trendingScore"]`;
  **no** error recorded) and `test_trending_both_spellings_fail_records_primary_error_only`
  (both fail → only the **primary** attempt's exception is recorded — matches module:3122-3128).

### C4 — regression tests from probes P1–P8

No probe is mapped to R-15 in Appendix A (all 13 map to earlier DONE tasks) and the probe file
is **unmodified** (git-clean) and prints INFO for all 13 in both worlds. The r15 file carries
probe-class regressions explicitly (`test_parse_schema_map_rejects_numeric_is_raw_code_file` —
"the P1a class"; `test_parse_schema_map_rejects_non_string_columns` — "the P1c class"), and the
remaining probe regressions live in their owning suites (R-1/R-2/R-3/R-4/R-7/R-10 — all green,
byte-identical). Flag F7 records that no explicit P1–P8 → test-ID table exists inside the repo.

### C5/C6/C7 — test count, coverage, green with/without the auditor

* collected: HEAD 462 → worktree **556** (+92 in the new r15 file, +2 in r11); **0 removed**.
* coverage **99 %** (1426 stmts, 13 missed) — see §1.5.
* green with **and** without the package importable: 555+1 skip / 556 — see §1.1/§1.2.

---

## 3. Scope, byte-identity, EOL

### 3.1 Changed files (git, worktree vs HEAD `0c3b654`)

```
 M gemma_dataset_harvester.py        12+/4-
 M tests/test_remediation_r10.py     15+/7-
 M tests/test_remediation_r11.py    154+/16-
 M tests/test_remediation_r9.py       5+/3-
?? tests/conftest.py
?? tests/test_remediation_r15.py
```

Exactly the six expected paths — **no scope creep**. (Everything else under `qa_qc/reports/` is my
own QA artifact set, `R-15_iter1_*`.)

### 3.2 Frozen-file byte identity vs HEAD (18 files checked)

`tests/test_harvester.py`, `tests/test_remediation_r{1,2,3,4,5,6,7,8,12,13}.py`,
`categories.yaml`, `requirements.txt`, `qa_qc/probe_findings.py`, `qa_qc/cycle_log.md`,
`README.md`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md` → **all IDENTICAL** (`git diff --exit-code`
= 0 and raw-byte compare; the probe file differs only by a **pre-existing** worktree CRLF state,
see F8).

`requirements.txt` is **unchanged** — `coverage` was **not** added to it (flag F2).

### 3.3 EOL audit (CR count must be 0)

```
gemma_dataset_harvester.py    bytes=216360  CR=0  CRLF=0  LF=4463
tests/conftest.py             bytes=  3123  CR=0  CRLF=0  LF=  67
tests/test_remediation_r15.py bytes= 92356  CR=0  CRLF=0  LF=2003
tests/test_remediation_r10.py bytes= 24900  CR=0  CRLF=0  LF= 642
tests/test_remediation_r11.py bytes= 51913  CR=0  CRLF=0  LF=1158
tests/test_remediation_r9.py  bytes= 25962  CR=0  CRLF=0  LF= 616
```
All six touched files are pure LF. No CRLF flip.

### 3.4 Module delta is PROSE-ONLY (two independent proofs)

`qa_qc/reports/R-15_iter1_verify_ast.py`:

```
AST-equal after docstring normalization: True
CODE-token-stream identical (comments+docstrings stripped): True
```

* Proof 1: `ast.dump()` of HEAD vs worktree module after every docstring is replaced by a
  placeholder → **identical** ⇒ no executable statement, no non-docstring literal, no constant
  changed.
* Proof 2: the `tokenize` stream of both files with comments **and** docstrings removed
  (docstring spans located via the AST) → **identical** ⇒ the code is byte-identical outside prose.
* Diff shape: 3 hunks — (i) module docstring §"operator impact", (ii) `slice_python_functions`
  docstring, (iii) the `derive_max_chars` block comment. All three are J1 scoping clauses
  ("the GENERIC paired-Q&A path; the python raw-code path budgets each SLICED function's
  full_code against max_chars alone, no secondary threshold") + the R-10 byte-identical scoping.

**Truthfulness of the new prose (checked against the code, not accepted on trust):**
* "the python raw-code path budgets each SLICED function's full_code against max_chars alone,
  no secondary threshold" → **TRUE**: module:1396-1409 (`if len(full_code) <= max_chars`) vs the
  generic path module:1412 (`len(header)+len(raw_target) > max_chars * 1.5`).
* "undecorated functions are byte-identical to pre-R-10 behavior on sources free of
  \f/\v/\x1c-class page terminators … pre-R-10's splitlines over-split" → **TRUE**: module:1267
  `lines = re.split(r"\r\n|\r|\n", source_code)` with the matching block comment (1250-1266).
* The r10 test prose ("The SHIPPED row model is `re.split(r"\r\n|\r|\n")` … the interim iter-2
  variant was REJECTED by QAQC F1") → **TRUE** vs module:1267 and module:1256-1261.
* The r9 test prose ("seq_len/verifier optional with defaults — WIRED and strictly checked
  since R-11") → **TRUE** (validate_config + derive_max_chars; r11 suite green).
* The 1536 threshold is disclosed at exactly two sites (module:100 module docstring,
  module:1340 `derive_max_chars` comment) and **both** now carry the J1 scoping clause, as the
  carried R-11 bullet requires ("at disclosure sites").

---

## 4. The three edits to previously-frozen test files (r9 / r10 / r11)

`qa_qc/reports/R-15_iter1_verify_testmods.py` (AST compare, docstrings normalized):

```
tests/test_remediation_r9.py    HEAD 35 defs → WORK 35 defs | ADDED [] REMOVED [] CHANGED []
tests/test_remediation_r10.py   HEAD 36 defs → WORK 36 defs | ADDED [] REMOVED [] CHANGED []
tests/test_remediation_r11.py   HEAD 64 defs → WORK 67 defs
   ADDED   : test_module_disclosure_prose_names_the_operator_impact_numbers,
             _live_key_reads_outside_validator,
             test_g3_ast_scan_ignores_comments_docstrings_and_validator_reads
   REMOVED : []
   CHANGED : test_shipped_seq_len_disclosure_budget_is_1024_for_every_category  (the ONE sanctioned edit)
             test_non_string_harvester_key_is_a_config_error_not_a_crash        (A2: additive assert)
             test_non_string_local_llm_key_is_a_config_error_not_a_crash        (A2: additive assert)
             test_non_string_category_key_is_a_config_error_not_a_crash          (A2: additive assert)
             test_each_category_key_has_a_live_read_in_code                     (G3: stricter)
             test_each_harvester_key_has_a_live_read_in_code                    (G3: stricter)
             test_each_local_llm_key_has_a_live_read_in_code                    (G3: stricter)
             test_each_top_level_key_has_a_live_read_in_code                    (G3: stricter)
```

* **r9 / r10 are PROSE/COMMENT-ONLY** — proven by AST identity (not by eyeballing the diff):
  zero changed top-level definitions, zero changed statements. The diff hunks are the module
  docstring (r9:9-13), the r10 header docstring (:7-14), one r10 test docstring (:132-136) and
  the stale iter-2 comment block (:468-477) — the latter now describes the **shipped**
  `re.split(r"\r\n|\r|\n")` model and names the rejected iter-2 variant.
* **r11**: exactly one assertion-site edit — the sanctioned one:
  `entry["seq_len"]` → `seq_len = entry.get("seq_len")` +
  `assert seq_len is not None and gh.derive_max_chars(seq_len) == 1024` with the disclosure
  re-visit message. **Semantics preserved** (a present-but-wrong `seq_len` fails exactly as
  before; a *missing* `seq_len` now fails with the instructive message instead of a bare
  `KeyError` — strictly more informative, not weaker). The three A2 edits **add** an
  `"(allowed: …)"` assertion (the previous "top_k" spot-check is kept). The four G3 edits
  **tighten** the grep-acceptance half from a raw substring scan to an AST scan
  (constant-key subscript/`.get` reads outside `validate_config`; comments/docstrings cannot
  satisfy it). A self-test (`test_g3_ast_scan_ignores_comments_docstrings_and_validator_reads`)
  proves the new scan is discriminating (comment-only mention excluded, validator-only read
  excluded, real subscript/`.get` reads counted).
* **No weakened / deleted assertions anywhere**: collected-ID diff HEAD(462) → worktree(556)
  shows **0 removed IDs**; the AST compare shows **0 removed definitions**; every changed
  assertion is either additive or stricter.

---

## 5. Mock-contract truth (HubApi / HubDatasetInfo) — details

See §C3 above. Additional notes:

* `HubApi` is not a no-op parameter sink: `list_datasets` indexes
  `self.catalogs.get(search, {}).get(sort, [])[:limit]` → search/sort/limit are load-bearing,
  and `expand` is captured per call and asserted. The frozen `MockHfApi` in the older suites
  ignored them (the L-7 finding) — that class is now covered.
* The doubles are used with the **real** `harvest_category` / `revise_category` /
  `fetch_top_datasets` code paths (not just in isolation), e.g.
  `test_datetime_last_modified_stringified_into_state_row` and
  `test_cached_vs_llm_records_byte_identical_modulo_harvested_at` drive the full pipeline.
* The 0.x/1.x sort-key fallback is pinned **both ways** (success path and both-fail path) and the
  error-recording rule matches the module (primary attempt's exception only).

---

## 6. Carried-pin checklist audit (spot-verification of 10+ items)

All listed test IDs exist in `tests/test_remediation_r15.py` (or in the owning, unchanged suite)
and are **green**; a 38-case selection run (`-k` filter over 22 pin names, incl. parametrizations)
reported `38 passed, 54 deselected`.

| Carried pin | Test id | Green | Body substance |
|---|---|---|---|
| R-1 strict negatives (numeric/garbage `is_raw_code_file`, non-string columns) | `test_parse_schema_map_rejects_numeric_is_raw_code_file` / `..._non_string_columns` | ✔ | asserts the exact `SchemaMapError` message, not just "raises" |
| R-3 last_modified-only reset | `test_last_modified_only_change_reenables_and_restarts_the_streak` | ✔ | asserts `needs_harvest` False→True on the version change **and** `attempts == 1` (streak restart) |
| R-3 interleaved-error streak | pre-existing `tests/test_remediation_r5.py::test_interleaved_error_and_zero_yield_share_one_streak` | ✔ | one shared consecutive-failure streak (pre-existing, unchanged) |
| R-4 cross-category refire | `test_cross_category_duplicates_refire_after_bumps_owner_split_stable` | ✔ | asserts `cross_category_duplicates == 1` (never 2) after a sha bump + a new dataset, `duplicates_skipped == 0`, and **split-owner stability across bumps** |
| R-6 revise-hook contract | `test_revise_hook_kwarg_shape_gets_identity_symbols_and_a_record_copy` | ✔ | captures the call: `deprecated_symbols is gh.DEPRECATED_SYMBOLS` (identity), the record is a **copy**, and the external result is authoritative (rules ride `revision_log`) |
| R-7 non-mutation (BINDING) | `test_audit_python_record_cannot_mutate_deprecated_symbols` | ✔ | the stub attempts `add/update/discard/__ior__` on the frozenset and each must raise `AttributeError`; identity + content asserted |
| R-6 3.12 tokenization floor | `test_fstring_interpolation_codemod_observed_on_312_plus_tokenizer` | ✔ | `skipif(<3.12)` with the R-16 CI-matrix note; asserts the detector is version-invariant and the codemod rewrites inside the f-string on 3.12+ |
| R-12 all-fail-no-heal | `test_all_fail_discovery_performs_no_heal_calls_staging_intact` | ✔ | spies on `_migrate_legacy_tree` / `_reconcile_staging_versions` / `_compact_category` (must not run) + staging bytes unchanged + no state rows |
| R-12 2-fail + answering-zero | `test_two_sources_fail_answering_source_zero_no_abort` | ✔ | 2 bounded errors, no abort, `datasets_harvested == 0` |
| R-12 cleanup-only closer + F2/F7 | `test_cleanup_only_closer_double_and_raising_closer_swallowed` | ✔ | a `cleanup()`-only `IterableDataset`-shaped double; `len(streams) == 2` (preview + fresh bulk); a raising closer is swallowed |
| R-12 mid-scan error class | `test_mid_scan_non_stopiteration_error_current_surface` | ✔ | the error lands in the bulk scan and propagates (R-16 routing decision documented) |
| R-13 cached-vs-LLM byte identity | `test_cached_vs_llm_records_byte_identical_modulo_harvested_at` | ✔ | seeds the cache table from run 1 and compares the materialized records **modulo `harvested_at`** + staging content + quarantine emptiness |
| R-13 hits+misses == consultations | `test_hits_plus_misses_equals_verdict_consultations_including_failures` | ✔ | 1 hit + 3 misses == 4 consultations (the failed attempt counts), `license_blocked == 1` counts in neither |
| R-13 cache hit writes nothing | `test_cache_hit_performs_no_db_write` | ✔ | `created_at`/`updated_at` unchanged after a hit run |
| R-13 v4→v5 full-field | `test_migration_v4_to_v5_preserves_every_field_full_compare` | ✔ | **full** table compare of every pre-v5 table + a per-row field compare + the designed delta asserted exactly |
| R-10 degenerate inputs + adjacency | `test_slice_python_functions_degenerate_inputs_yield_nothing` (8) / `test_decorated_follows_undecorated_adjacency` | ✔ | 8 degenerate shapes incl. decorator-without-def and class-after-decorator; adjacency asserts all three slices byte-exactly |
| L-7 hub contract | `test_hub_double_honors_search_sort_limit_expand_contract` / `..._search_and_limit_semantics` / `test_datetime_last_modified_stringified_into_state_row` | ✔ | see §C3 |
| R-11 disclosure prose | `test_module_disclosure_prose_names_the_operator_impact_numbers` | ✔ | asserts `1024`, `1200`, `1536`, `seq_len: 256` **and** the J1 scoping clause `raw-code path budgets` in `gh.__doc__` |
| R-11 G3 AST scan | `test_g3_ast_scan_ignores_comments_docstrings_and_validator_reads` | ✔ | self-test with a probe source; also asserts the excluded anchors are present in the raw text (exclusion comes from AST context, not from missing text) |
| R-13 four rewordings | module:82-84 (MISS/coercion bullet), module:459-471 (operator recovery + `DELETE FROM schema_map_cache`), module:3282-3290 (hits/misses comment), module:694/701 (`reason` length NOT bounded → cap carried to R-16) | ✔ | all four **already landed** → the coder's "no-op" claim is correct |
| R-7 "AST-based" docstring qualification | module:19 "AST-based in the built-in detector", module:24 "delegated and unverified here - the built-in path is the pinned one" | ✔ | pre-existing, present |

---

## 7. Falsification (independent)

Worktree method (never `git stash` on a dirty tree): `git worktree add --detach <tmp> 0a9b8c6`,
copy `tests/test_remediation_r15.py` in, run it there.

```
$ python -m pytest tests/test_remediation_r15.py -q
70 failed, 21 passed, 1 skipped, 7 warnings in 8.84s
```

**Reproduced exactly the coder's claim (70 F / 21 P / 1 S; 92 = the r15 file's test count).**

* **No collection/setup errors** — every failure is an assertion failure or an API-absence
  `AttributeError` (`module 'gemma_dataset_harvester' has no attribute '_read_jsonl' / 'run' /
  '_HubBadRequestError' / '_atomic_write_jsonl'`) or a behavioural diff
  (`'def b(x):\n' != '@cache\ndef b(x):\n'`). This is the required "API-absence, not collection
  error" property.
* The 21 that pass at baseline are the **coverage-glue / unchanged-behaviour** class — I listed
  them and checked each: `test_builtin_world_is_pinned_for_ordinary_tests`,
  `test_audit_java_record_world_receives_record_and_verdict_propagates`,
  `test_fetch_top_datasets_caps_candidates_at_top_k_per_source`,
  `test_slice_python_functions_degenerate_inputs_yield_nothing[×8]`,
  `test_mid_scan_non_stopiteration_error_current_surface`,
  `test_normalize_row_edge_matrix[×6]`, `test_normalize_row_non_python_category_generic_path`,
  `test_harvest_without_any_loader_raises_clear_error`,
  `test_row_loop_inner_break_on_multirecord_row`. Every one of them pins behaviour that was
  already true before the remediation (normalize_row edges, the slicer's degenerate-input
  contract, the top_k cap, the missing-loader error, the multi-record inner cap) — none of them
  is a pin of *new* machinery.
* **No falsification collapse**: every fixed-behaviour pin of new machinery **fails** at the
  baseline, including the R-7 non-mutation pin (the baseline `DEPRECATED_SYMBOLS` was mutable),
  the R-10 adjacency pin (the baseline slicer dropped the decorator), the R-1 strict negatives,
  the R-3/R-4/R-6/R-12/R-13 pins and the whole L-6/L-7 hub-contract block.
* The 1 skip is the importorskip-gated auditor-world test (correct at baseline: the package is
  absent there too).

---

## 8. Quality spot-check of the new/changed code

* **No probe-input special-casing.** The doubles are general (catalog/sort/limit semantics), the
  stub package is generic (its own AST walk over whatever symbols it is handed), and the
  parametrized cases are shapes, not literals copied from a probe.
* **No swallowed exceptions.** The only `except` blocks in the new file are in *test doubles*
  whose contract is "report the failure, do not crash" (the mutating stub records
  `AttributeError`; the raising closer is swallowed by the module, and the test asserts the
  harvest still completes).
* **No public-behaviour change.** The module diff is prose-only (§3.4); the only behavioural
  surface introduced is in the *test* tree: `tests/conftest.py` (new global fixture) — see the
  adversarial proof in §C2 (it pins, it does not alter, and it does not mask a real environment
  regression: the marked-world tests exercise the **True** branch through injected doubles and
  the import-time-True path is proven out-of-process).
* **Grep of the suites for direct flag reads**: `tests/test_remediation_r7.py` (5 reads),
  `tests/test_remediation_r6.py` (1), `tests/test_remediation_r11.py` (1),
  `tests/test_remediation_r15.py` (many) — **all** are `monkeypatch.setattr` injections
  (never environment reads), so they keep their meaning in both worlds.
* **No dependency additions**: `requirements.txt` untouched; the repo code does not import
  `coverage` (the only hit in `tests/` is the word "coverage" in the r15 docstring).
* **The stub never touches the repo**: written under a pytest `tmp_path`; the battery stub lives
  in `%TEMP%\opencode\r15_stub_site`.

---

## 9. Flags for the auditor (non-blocking, judgment calls)

* **F1 — residue classification for module line 2795 is inaccurate.** The coder declared
  2316/2354/2795 "defensive-by-construction continues". 2316 and 2795's `content_sha is None`
  half are indeed unreachable; **2795 IS reachable** (constructible: staging survives, DB content
  rows lost ⇒ re-revise ⇒ duplicate-content skip). Behaviourally correct (idempotence guard),
  but the coverage residue is a reachable branch, not dead code, and the class deserves either a
  corrected claim or a test. Evidence: `qa_qc/reports/R-15_iter1_residue_2795.py` +
  `_out.txt`.
* **F2 — dev-only `coverage 7.17.5` is installed but not in `requirements.txt`** (safety rail:
  dependency additions need auditor approval). It is a QAQC tool only (no repo import), so the
  request is "installed, not required" — the auditor should ratify explicitly. `.coverage` is
  also **not** in `.gitignore`; the coder cleaned up their artifact (none present), but R-16
  should add the ignore entry.
* **F3 — the skip pattern.** Exactly one assertion of the auditor world runs in-process, and it
  is `importorskip`-gated (skips by default, passes under the stub). Everything else about the
  auditor world is proven **out-of-process** (subprocess with a temp-dir stub, subprocess with
  blocked imports, subprocess CLI). Sound, but the in-process auditor-world coverage is
  stub-dependent.
* **F4 — the 21 baseline-passing "coverage-glue" pins.** I listed and checked each (§7): all pin
  pre-existing behaviour. The auditor may want this class recorded explicitly in the cycle log,
  since it is the only place where "a test that passes at the pre-fix baseline" is legitimate.
* **F5 — stub-package philosophy.** The stub is a hand-written contract-plausible double, not the
  real package (unavailable here). It proves the module is not coupled to the *built-in*
  detector's internals; it does **not** prove the module works with the real
  `dataset_freshness_auditor`. That limitation is inherent to the environment and was anticipated
  by the plan ("the package is not installed in this environment; R-15 owns the green-with-auditor
  test matrix") — the real-package leg stays open.
* **F6 — carried R-11 bullet "pin non-string category-NAME via validate_config type check
  (closes run() `', '.join(categories)` TypeError class for free)" was NOT implemented as a type
  check.** Instead `test_non_string_category_name_current_surface_pinned` **pins the current
  defect surface** (validator passes → `run()` raises the `TypeError`) and defers the fix to
  R-16 (whose brief lists the type check as *optional*). I did **not** fail this, because the
  task prompt's own expected state mandates a **prose-only** module delta for R-15 (adding a
  validator check would have violated it) and the R-11 auditor had already ruled the class a
  pre-existing A-1 record — but the literal bullet is unmet and the auditor should rule
  (accept the deferral, or order the type check into R-16 explicitly).
* **F7 — no explicit "probe P1–P8 → test-ID" mapping table inside the repo.** The mapping lives
  in `AUDIT_REPORT.md` §7 Appendix A (unchanged; all 13 probes map to earlier DONE tasks; none
  maps to R-15), and the r15 file carries a "Coverage map of this file" docstring section with
  per-carry citations plus two explicit probe-class references (P1a/P1c). If the rebased target
  expects a written P1–P8 table as a deliverable, its location should be stated (cycle log /
  completion report) rather than left implicit.
* **F8 — pre-existing CRLF in `qa_qc/probe_findings.py` (worktree).** The blob is LF (CR=0) but
  the working copy is CRLF (235 CR). This **pre-dates R-15** (file mtime 2026-11-27 11:28:22,
  i.e. the R-1 era) and git considers the file clean (`git diff` empty, `git ls-files --eol`
  → `i/lf w/crlf`), so it is **not** an R-15 scope violation — but it is an EOL-hygiene item for
  R-16 (the probe file must stay byte-stable; the CRLF working copy is a latent trap for the
  "frozen file" comparison).

---

## 10. Cleanup performed by this verifier

* `.coverage` artifact deleted (the repo tree is free of it; `.coverage` is not in `.gitignore`).
* Both scratch worktrees removed (`R15_head`, `R15_base`) and `git worktree prune` run;
  `git worktree list` shows only the primary worktree.
* No source or test file was modified. `git status --porcelain` shows only the four coder-modified
  files, the two new test files, and my own `qa_qc/reports/R-15_iter1_*` artifacts.

## 11. Verdict

All twelve acceptance criteria are met with reproduced evidence: 555+1 skip (default) / 556 (with
the auditor importable), 99 % module coverage (≥ 85 %), probes 0/13 in both worlds with no flip,
pyflakes 0, a prose-only module delta proven twice, byte-identical frozen files, CR-0 EOL,
no removed/weakened assertions, and the baseline falsification reproduced (70 F / 21 P / 1 S with
API-absence failures, not collection errors). The eight flags above are judgment calls for the
auditor; none of them is a FAIL condition from the gate list.

VERDICT: PASS
