# R-11 — Iteration 1 — QAQC Verification Report

**Task row (AUDIT_REPORT.md §6, verbatim):**
> `R-11 | P2 | Wire seq_len→max_chars derivation and verifier→freshness-strategy selection, or delete from config | M-2 | 0.5 dd | grep shows every config key read by code, or keys removed from categories.yaml`

**Repo:** `O:\Data\Programming\Github\Dataset Harvester` · **HEAD:** `053c96b` (R-13, audited) · **tree:** DIRTY
**Verifier:** QAQC subagent (independent model family) — no source/test/probe edits; all scripts under `qa_qc/reports/R-11_iter1_*`.

---

## 1. Verdict summary

**VERDICT: FAIL** — 2 blocking findings; everything else is clean.

The *substance* of R-11 is delivered and verified end-to-end: `seq_len` really drives the row-loop
budget, `verifier` really selects the freshness strategy, the full config schema is enforced, the
license pair is unified, the grep-acceptance is materially TRUE, the falsification reconciles
**exactly**, and every battery item is green. Two defects block acceptance:

| # | Finding | Severity |
|---|---|---|
| **F1** | **NEW crash class:** a non-string config key makes `validate_config` raise a raw `TypeError` instead of the promised `ConfigError`, and it escapes `run()` uncaught (3 of the 4 levels). Pre-R-11 the same config was tolerated (no crash). | blocking |
| **F2** | **False guarantee in newly written docs + the coder report:** "a verifier-less run leaves the table exactly at its import-time contents" is false when a category is *removed* from the config — the previous run's strategy entry survives in the module-global table. | blocking (docstring/report truthfulness) |

Both fixes are small and local; iteration 2 should be quick. Nine non-blocking flags (G1–G9,
§9) are recorded for the auditor — including the 1200 → 1024 corpus-shape change, the
operator-visibility gap for a passthrough `verifier`, and the fact that the grep-acceptance
"live read" pin is a substring scan that a comment can satisfy.

---

## 2. Standing battery — commands run and raw output

### 2.1 `python -m pytest tests -q`

```
........................................................................ [ 16%]
........................................................................ [ 32%]
........................................................................ [ 48%]
........................................................................ [ 64%]
........................................................................ [ 81%]
........................................................................ [ 97%]
............                                                             [100%]
444 passed in 17.14s
```

Collection counts (independent re-measurement):

```
$ python -m pytest tests/test_remediation_r11.py --collect-only -q
84 tests collected in 0.32s

$ python -m pytest <the 13 pre-existing files> --collect-only -q
360 tests collected in 0.50s
```

`360 + 84 = 444` ✔ — the coder's count is exact; **zero adaptations** to the 360 existing tests.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`

```
PYFLAKES_EXIT=0
```
Zero findings ✔ (module + all 14 test files + `qa_qc/`).

### 2.3 `python qa_qc/probe_findings.py` — per-probe lines (exit code ignored per mandate)

Full output saved to `qa_qc/reports/R-11_iter1_probe_out.txt`. Per-line reading:

```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: ...
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: ...
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record: ...
[INFO] P2a decorated function sliced WITHOUT its decorator ...
[INFO] P2b async def functions are never harvested ...
[INFO] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' ...
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping ...
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=False
[INFO] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=False
[INFO] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=False
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: ...
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist in output files ...
[INFO] P8 identical full_code with different headers lands in BOTH splits ...

PROBES COMPLETE: 0/13 suspected defects confirmed.
```

**13 INFO, 0 BUG-CONFIRMED. No probe flipped INFO → BUG-CONFIRMED. No regression.**
(`probe_findings.py` exits 1 by design — the exit code is *not* the signal, per the plan's R-16 note.)

### 2.4 Byte-identity wall vs `053c96b`

```
$ git diff --stat 053c96b -- categories.yaml requirements.txt qa_qc/probe_findings.py
(empty)   ✔
$ git diff --stat 053c96b -- tests/test_harvester.py tests/test_remediation_r1.py \
    ... r2 r3 r4 r5 r6 r7 r8 r9 r10 r12 r13
(empty)   ✔
$ git diff --name-status 053c96b
M	gemma_dataset_harvester.py
```

`categories.yaml`, `requirements.txt`, `qa_qc/probe_findings.py` and **all 13 pre-existing test
files** are byte-identical to HEAD. No existing test was edited, weakened or deleted.

### 2.5 `git status --porcelain --untracked-files=all`

```
 M gemma_dataset_harvester.py
?? qa_qc/reports/R-11_iter1_cfgscan.py
?? qa_qc/reports/R-11_iter1_cfgscan_out.txt
?? qa_qc/reports/R-11_iter1_module.diff
?? qa_qc/reports/R-11_iter1_module_u0.diff
?? qa_qc/reports/R-11_iter1_pin_probe.py
?? qa_qc/reports/R-11_iter1_pre_r11_results.txt
?? qa_qc/reports/R-11_iter1_verify.py
?? qa_qc/reports/R-11_iter1_verify2.py
?? qa_qc/reports/R-11_iter1_verify2_out.txt
?? qa_qc/reports/R-11_iter1_verify3.py
?? qa_qc/reports/R-11_iter1_verify3_out.txt
?? qa_qc/reports/R-11_iter1_verify_out.txt
?? tests/test_remediation_r11.py
```

Exactly the two expected paths (`M gemma_dataset_harvester.py`, `?? tests/test_remediation_r11.py`)
plus this verifier's own reports. ✔

---

## 3. Acceptance-criteria audit (per criterion)

### C1 — Row criterion: "grep shows every config key read by code, or keys removed from `categories.yaml`" → **PASS**

The coder chose *wiring* (the plan's preferred option) — no key was removed.

**(a) Every shipped yaml key is registered** — `CONFIG_TOP_LEVEL_KEYS` / `CONFIG_HARVESTER_KEYS` /
`CONFIG_LOCAL_LLM_KEYS` / `CONFIG_CATEGORY_KEYS` cover them exactly, and
`test_shipped_yaml_uses_every_registry_key` pins registry ↔ yaml in both directions.

**(b) Every registry key is genuinely read IN CODE** — I did not rely on the coder's substring scan.
`qa_qc/reports/R-11_iter1_cfgscan.py` tokenizes the module, blanks COMMENT tokens, excludes matches
that fall inside string literals, and enumerates every `cfg["k"]` / `cfg.get("k")` read:

```
  cat_cfg:   read=[modality, search_query, seq_len, verifier]   registry=[same]   UNREGISTERED=[] UNREAD=[]
  cfg:       read=[categories, harvester]                        registry=[same]   UNREGISTERED=[] UNREAD=[]
  global_cfg:read=[eval_holdout_ratio, license_allowlist, license_missing_policy, local_llm,
                   max_samples_per_dataset, output_dir, state_db, top_k]            registry=[same]
  llm_cfg:   read=[api_key, base_url, model]                    registry=[same]   UNREGISTERED=[] UNREAD=[]
MATCH: every code-read key is registered AND every registered key is read in code.
```

This is the **stronger** form of the criterion and it holds: the registry is *complete* (no
false-rejection of a config the code can use) and *free of dead entries* (no "every key read" lie).

Hand-verified read sites (all real code, none comment-only): `cfg["harvester"]`/`cfg["categories"]`
@4276/4277 · `global_cfg["top_k"]` @3266 · `global_cfg["output_dir"]` @3163 ·
`global_cfg["state_db"]` @4302/4342 · `global_cfg["local_llm"]` @3166 ·
`global_cfg.get("license_allowlist")` @3183 (consumed by `_license_allowed` @3371) ·
`global_cfg.get("license_missing_policy")` @3185 · `cat_cfg["search_query"]` @3266 ·
`cat_cfg["modality"]` @3463 (→ `ask_gemma_schema_map`) · `cat_cfg.get("seq_len", …)` @3177 ·
`cat_cfg["verifier"]` @1641 · `llm_cfg["model"|"base_url"|"api_key"]` @3465–3467 (→ `ask_gemma_schema_map`).

**(c) The pin BITES** — verified in a scratch worktree holding the *new* module + the new test file
(`C:\...\opencode\R11_iter1_post`), mutating a **copy** of the yaml (the shipped file was never
touched):

```
$ (add `dead_key: 123` to categories.physics) → pytest -k "read_by_code or uses_every_registry"
E  AssertionError: dead key(s) ['dead_key'] in category 'physics' - R-11 grep acceptance: ...
FAILED tests/test_remediation_r11.py::test_shipped_yaml_every_key_is_read_by_code
FAILED tests/test_remediation_r11.py::test_shipped_yaml_uses_every_registry_key
2 failed
```
✔ The permanent pin is not vacuous.

### C2 — Plan brief §3 R-11: "Prefer wiring: `max_chars` derives from per-category `seq_len` (documented formula)" → **PASS**

Documented formula, in the module (lines 1289–1345): `clamp(seq_len * 4, 200, 8000)`, constants
`CHARS_PER_SEQ_TOKEN=4`, `MAX_CHARS_FLOOR=200`, `MAX_CHARS_CAP=8000`, `DEFAULT_SEQ_LEN=300`.
The plan's suggestion (×4 with floor/cap) is adopted verbatim.

Edge matrix (first-hand, `qa_qc/reports/R-11_iter1_verify_out.txt`):

```
[PASS] derive_max_chars clamp matrix                 (300→1200, 256→1024, 50→200, 49→200, 1→200,
                                                       2000→8000, 2001→8000, 1e9→8000)
[PASS] derive_max_chars rejects non-positive-int shapes loudly (ValueError)
       (True, False, "256", 256.0, 3.5, None, 0, -1, [], {})
[PASS] validator accepts well-formed seq_len values  (1, 50, 256, 300, 2000, 100000)
[PASS] validator rejects malformed seq_len with ConfigError
       (True, False, "256", 256.0, None, 0, -1)
```

### C3 — Plan brief: "grep acceptance … R-9's config validation must then enforce the full schema" → **PASS (with F1 on the error path)**

Unknown keys are rejected at all **four** levels, each naming the key, the scope and the allowed set:

```
[PASS] unknown key rejected at top level      :: unknown top-level key(s): notes (allowed: categories, harvester)
[PASS] unknown key rejected at harvester       :: unknown 'harvester' key(s): topk (allowed: eval_holdout_ratio, …)
[PASS] unknown key rejected at local_llm       :: unknown 'harvester.local_llm' key(s): modell (allowed: api_key, base_url, model)
[PASS] unknown key rejected at category        :: unknown 'categories.python' key(s): seq_lent (allowed: modality, search_query, seq_len, verifier)
```

Bounded messages:
```
[PASS] 5000-char yaml value bounded to a 100-char repr + truncation marker :: len=213
[PASS] 80-violation config caps at 30 listed + suppression count :: lines=31 len=3713
       tail="  - (+50 more violations suppressed; fix the listed ones and re-run)"
[PASS] 300-char unknown key -> ConfigError (message bounded) :: len=212
```
⚠️ But at the *error path* itself there is a hole — see **F1**.

### C4 — Plan brief: "`verifier` selects the R-7 strategy (`python_ast_exec`, `java_static`, `sympy_symbolic`→passthrough, `factual_qa`→passthrough)" → **PASS**

```
[PASS] python_ast_exec quarantines np.bool body :: fresh=False reasons=['Deprecated API pattern: np.bool at line 2']
[PASS] java_static routes to java_external strategy
[PASS] java_external (auditor absent) -> (True, []) [documented R-7 gap]
[PASS] java_external (auditor present) dispatches to audit_java_record :: got=(False, ['java stale']) calls=1
[PASS] sympy_symbolic -> passthrough: nothing quarantined even with np.bool / iteritems
[PASS] factual_qa   -> passthrough: nothing quarantined even with np.bool / iteritems
[PASS] unknown verifier 'python_ast' / 'java_external' / 'passthrough' / 'nope' / '' / 42 / None
       rejected, message listing all four accepted spellings
```

Truthfulness of the `java_static` mapping was checked against R-7's *actual* java handling
(`_freshness_java_external`, module :1532): there is **no built-in java fallback** — with the
external auditor absent java records pass freshness, with it present `audit_java_record` governs.
The config spelling is honoured exactly, no silent fallback. ✔

### C5 — The wiring is genuinely LIVE (not a read-only key) → **PASS**

End-to-end through `run()`:
```
[PASS] run wires verifier and routes freshness e2e:
       python_ast_exec -> quarantined=1, corpus rows=0 ; sympy_symbolic -> quarantined=0, corpus rows=1
[PASS] --revise under passthrough reintegrates the unparseable revised record
       :: {"revised_records": 1, "revision_failed": 0, "quarantine_remaining": 0}
```

Budget wiring, end-to-end through the **real row loop**:
```
[PASS] seq_len=50  -> budget 200 : 150-char row KEPT, 201-char row DROPPED
[PASS] absent seq_len -> 1200 budget : 1200-char row KEPT, 1201-char row DROPPED  (pre-R-11 parity, full pipeline)
[PASS] two categories with different seq_len get different budgets
[PASS] normalize_row receives the derived budget AT THE CALL SITE (77*4=308) :: seen=[308]
```

### C6 — Carried R-7: "adopt-or-explicitly-reject the per-call `set(DEPRECATED_SYMBOLS)` copy" → **PASS (explicit rejection, as the binding set allows)**

The rejection is documented at the seam (module :1557–1566) with the loud-fail rationale, and the
contract is unchanged and verified:
```
[PASS] external auditor receives THE frozenset object (identity) through the wiring
[PASS] mutating external auditor fails LOUDLY (frozenset)  -> AttributeError at the call site
[PASS] r7 identity pin present in the (untouched) r7 suite  (r7:152-168 test_auditor_path_receives_the_identical_constant)
```
r7's suite is green (40 passed) and byte-identical. ✔

### C7 — Carried R-8/R-9: "reconcile license module-constants vs config (no duplication) + unify validator asymmetry" → **PASS** (DEFAULT-BOTH)

```
[PASS] shipped yaml license_allowlist == DEFAULT_LICENSE_ALLOWLIST (ordered)   # 12 entries, exact order
[PASS] shipped yaml license_missing_policy == DEFAULT_LICENSE_MISSING_POLICY
[PASS] config allowlist wins over the module default        (["apache-2.0"] -> ["apache-2.0"])
[PASS] missing allowlist falls back to the module default
[PASS] missing policy falls back to the module default
[PASS] explicitly-empty license_allowlist is a hard ConfigError   (R-8 directive intact)
[PASS] DEFAULT-BOTH: missing license_missing_policy is valid
[PASS] DEFAULT-BOTH: missing license_allowlist is valid
```
The "no duplication" half is implemented as *module-constant-is-the-default + yaml-mirror-pinned-equal*
(the yaml still repeats the 12 patterns literally — see G-note in §9), which satisfies the carried
R-8 mirror pin and makes drift impossible.

### C8 — Unknown-key behaviour explicit (coder went strict) → **PASS as a policy**, see G7

The strictness policy is authorized by the binding acceptance set ("hard ConfigError at 4 levels
with bounded messages") and is recorded in the `validate_config` docstring.

---

## 4. Falsification + reconciliation (battery 6)

Scratch worktree at the pre-fix commit:
`git worktree add --detach C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter1_pre 053c96b`,
then the new r11 test file copied in.

```
$ python -m pytest tests -q            # pre-fix module + new r11 file
60 failed, 371 passed in 26.79s
```

### 4.1 The 60 / 11 / 13 arithmetic — **reconciled EXACTLY**

| quantity | value | derivation |
|---|---|---|
| post-fix total | **444** | 360 existing + 84 r11 |
| r11 file, post-fix | **84** | `--collect-only` |
| r11 file, pre-fix | **71** | 84 − 13 (see below) |
| pre-fix r11 outcomes | **60 failed + 11 passed** | = 71 ✔ |
| pre-fix total | **431** | 360 + 71 = 60 failed + 371 passed ✔ |
| **unaccounted** | **13** | **fully explained — see below** |

The 13 "missing" tests are **not** errors/skips: they are **extra parametrisations that do not
exist pre-fix**, because the r11 suite's registry-driven `@pytest.mark.parametrize` sources its
parameter list from the module's `CONFIG_*` registries, which do not exist at `053c96b` (the file
falls back to a single `_MISSING_REGISTRY` placeholder so collection cannot crash):

| parametrised test | pre-fix params | post-fix params | delta |
|---|---|---|---|
| `test_each_category_key_has_a_live_read_in_code` | 1 | 4 | +3 |
| `test_each_harvester_key_has_a_live_read_in_code` | 1 | 8 | +7 |
| `test_each_local_llm_key_has_a_live_read_in_code` | 1 | 3 | +2 |
| `test_each_top_level_key_has_a_live_read_in_code` | 1 | 2 | +1 |
| | | | **+13** |

`444 − 13 = 431 = 60 + 371` ✔ **The coder's report arithmetic is correct; the 13 are accounted for.**

### 4.2 The 11 pre-fix passers are genuine both-sides parity pins — no vacuous pin

```
PASSED test_missing_seq_len_keeps_the_pre_r11_budget                    (parity: 1200 both sides)
PASSED test_run_without_verifier_keys_preserves_default_dispatch         (parity: default table)
PASSED test_seq_len_and_verifier_are_optional_with_defaults              (parity: optional)
PASSED test_verifier_known_values_pass[python_ast_exec|java_static|sympy_symbolic|factual_qa]  (parity)
PASSED test_license_policy_invalid_value_still_loud                      (parity: present-but-invalid still errors)
PASSED test_shipped_categories_yaml_still_validates                      (parity)
PASSED test_shipped_license_values_mirror_module_defaults               (parity: mirror unchanged)
PASSED test_config_wins_when_present_module_default_otherwise           (parity: mirror unchanged)
```
Each asserts behaviour that R-11 does **not** change. ✔

### 4.3 All 60 pre-fix failures fail for a NEW-BEHAVIOUR reason (no vacuous pin)

Failure-reason census (`--tb=line`, pre-fix):
* `AttributeError: module 'gemma_dataset_harvester' has no attribute 'derive_max_chars'` (×16),
  `'CHARS_PER_SEQ_TOKEN'`, `'_apply_verifier_strategies'` (×13), `'VERIFIER_STRATEGIES'`,
  `'CONFIG_TOP_LEVEL_KEYS'`, `'CONFIG_CATEGORY_KEYS' / 'CONFIG_HARVESTER_KEYS' / 'CONFIG_LOCAL_LLM_KEYS'`
  → the new API does not exist yet;
* `Failed: DID NOT RAISE ConfigError` (×25) → the new strict validator does not exist yet;
* `assert (1 + 0) == 0` → the budget is not yet derived (row kept under the old 1200);
* `assert 'python_ast' == 'passthrough'` → the verifier is not yet wired;
* `gemma_dataset_harvester.ConfigError: invalid categories.yaml structure:` → the *new* strict
  validator rejects a config the old one accepted (the intended new behaviour).

**Every one of the 60 failures is a new-behaviour failure.** ✔

### 4.4 Existing 360 green pre- AND post-fix

Pre-fix run: only `tests/test_remediation_r11.py` failed (all 60 FAILED lines are in that file);
the 360 existing tests were green. Post-fix: 444 passed. ✔

### 4.5 4-way cross-check

| | pre-fix module (053c96b) | post-fix module | verdict |
|---|---|---|---|
| 360 existing tests | green | green | no regression |
| r11 file (71 pre-fix cases) | 60 fail / 11 pass | 84/84 pass | every new case is a real new-behaviour pin |

Scratch worktree with the **new** module + new test file reproduces `444 passed` exactly.

---

## 5. Firsthand adversarial matrix — results

Scripts: `qa_qc/reports/R-11_iter1_verify.py` (57 checks),
`R-11_iter1_verify2.py` (25), `R-11_iter1_verify3.py` (5), `R-11_iter1_cfgscan.py`,
`R-11_iter1_pin_probe.py`. Raw outputs: `R-11_iter1_verify*_out.txt`, `R-11_iter1_cfgscan_out.txt`.

### (i) FORMULA MATRIX — **PASS**
Clamp matrix, non-integer/negative/zero/bool shapes, and the validator's acceptance of every
`seq_len` shape written into a temp YAML: all as expected (see C2). R-1's coercion class is
respected — `bool` is rejected even though it is an `int` subclass (`isinstance(value, bool)` check).

### (ii) LIVE BUDGET — **PASS**
Budget reaches `normalize_row` at the actual call site (spy captured `max_chars=308` for
`seq_len=77`); per-category budgets are independent inside one run; the absent-`seq_len` parity
(1200) holds through the **full** pipeline, not just the helper.

### (iii) VERIFIER DISPATCH TRUTHFULNESS — **PASS**
`python_ast_exec` quarantines an `np.bool` body; `java_static` routes to `java_external` and the
built-in-AST path is *not* used for java (matching R-7's documented gap: no built-in java
fallback; `audit_java_record` when the auditor is installed, `(True, [])` otherwise);
`sympy_symbolic` / `factual_qa` quarantine nothing even for obviously stale code; `--revise` under
passthrough reintegrates the revised-but-unparseable fixture (operator-risk disclosure: see G4).

### (iv) STRATEGY TABLE HYGIENE — **PARTIAL (F2)**
```
[PASS] verifier-less run restores the import-time table (same category set)
[PASS] fresh-import table == in-process table after the runs
[PASS] non-default category entry removed on re-wire without verifier
[FAIL] removed-from-config category does NOT keep a stale strategy entry
[FAIL] table byte-equal to the import-time default after a verifier-less run
```
→ F2. Module-global mutation under threading: documented only (R-14 carries it) — G5.

### (v) VALIDATOR STRICTNESS SURFACES — **PARTIAL (F1)**
Four-level unknown-key rejection ✔ · 100-char value-repr cap ✔ · 30-error cap + suppression count ✔ ·
missing yaml → `FileNotFoundError` (pre-existing class) ✔ · yaml `null` top-level → `ConfigError` ✔ ·
`categories` not-a-dict → `ConfigError` ✔ · missing PyYAML → `RuntimeError` (R-9 surface intact) ✔ ·
unknown `--category` → `ValueError` **before** any Hub/DB work (`hfapi_calls=0`) ✔ ·
manifest `error_text` still capped at 500 chars ✔ ·
**non-string keys → raw `TypeError` (F1)** ✘.

### (vi) LICENSE — **PASS** (see C7).

### (vii) GREP-ACCEPTANCE TEST INTEGRITY — **PASS with a method caveat (G3)**
* The pin bites on a dead key added to a **copy** of the yaml ✔ (2 failures, §3-C1c).
* A registry key whose *only* read is removed (`global_cfg["top_k"]`) **does** break the pin ✔.
* **But** the scan is a source-substring scan, so it is methodologically weak:
  * commenting the read out (`# top_k=global_cfg["top_k"], …`) → **pin still passes**;
  * deleting the *harvest-path* read of `license_allowlist` → **pin still passes**, because
    `global_cfg["license_allowlist"]` still appears in `validate_config`'s type-check.
  The underlying claim is nonetheless TRUE today (proved independently by the AST-ish scan in §3-C1b).

### (viii) DEPRECATED_SYMBOLS — **PASS** (see C6). r7:152-168 pin untouched and green.

### (ix) TRUNCATION / INTERACTION REGRESSIONS — **PASS**
* `rows_scanned` is still recorded when every row is dropped — the state row shows
  `status=HARVESTED_EMPTY, records_saved=0, schema_json={… "rows_scanned": 1}` ✔ (my first probe
  looked in the category summary; the R-12 signal lives on the state row's `schema_json` — the
  script was corrected and now passes.)
* The schema-cache fingerprint is column-keyed and does **not** embed `seq_len`/`max_chars` — a
  `seq_len` change does not invalidate the schema cache. **Judgement: CORRECT** — the cache is
  about *columns* (which columns map to what), the budget is about *rows*. Flagged to the auditor
  for documentation only (G-note in §9): the independence is currently implicit.
* License gate ordering unaffected (the gate at :3371 is still before the row loop; the budget is a
  pure computation at :3177) ✔ · `--revise` honours the config strategy ✔.

### (x) FENCE SUITE — **PASS**
```
test_remediation_r7.py   40 passed     test_remediation_r12.py  23 passed
test_remediation_r8.py   78 passed     test_remediation_r13.py  24 passed
test_remediation_r9.py   22 passed     test_harvester.py          3 passed
```
All byte-identical to HEAD (no adaptations).

---

## 6. Scope check — the 28 hunks, hunk by hunk

`git diff --unified=0` yields exactly **28 hunks** (matching the coder's claim; `-U3` yields 17 —
the count is a context artefact, not a discrepancy). Full diffs saved:
`qa_qc/reports/R-11_iter1_module.diff` (-U3) and `R-11_iter1_module_u0.diff` (-U0).

| # | hunk (module lines) | surface | claimed? |
|---|---|---|---|
| 1 | +92..108 module docstring — R-11 wiring summary | module docstring | ✔ |
| 2 | +1289..1347 derivation block, 4 constants, `derive_max_chars` | derivation block | ✔ |
| 3 | -1277 +1353 `max_chars: int = 1200` → `derive_max_chars(DEFAULT_SEQ_LEN)` (+4 comment lines) | normalize_row default | ✔ |
| 4 | -1468 +1549 seam comment rewrite (R-7 seam + R-11 wiring + the R-7 copy ruling) | seam comment | ✔ |
| 5 | +1578..1646 `_FRESHNESS_STRATEGY_DEFAULTS`, `VERIFIER_STRATEGIES`, `_apply_verifier_strategies` | seam/wiring | ✔ |
| 6 | -1492 +1653 `check_freshness` docstring (2 lines) | seam comment | ✔ |
| 7 | -2680 +2842 license section comment in `revise_category` | license reconciliation comment | ✔ |
| 8 | -2786 +2951 `_license_allowlist_from_config` docstring | license reconciliation comment | ✔ |
| 9 | -3002 +3169 `max_chars = derive_max_chars(cat_cfg.get("seq_len", DEFAULT_SEQ_LEN))` + license comment | harvest wiring | ✔ |
| 10 | -3414 +3593 `normalize_row(..., max_chars=max_chars)` at the row loop | harvest wiring | ✔ |
| 11 | +3859..3917 `CONFIG_*` registries, `_bounded_repr`, `_unknown_keys_message`, `_verifier_names` | validator | ✔ |
| 12 | -3685 +3924 `validate_config` docstring rewrite (incl. the carried R-9 "numbered"→"bulleted" nit) | validator docstring | ✔ |
| 13 | -3708 +3969 `extra_top` check | validator | ✔ |
| 14 | -3712 +3977 `extra_harvester` check | validator | ✔ |
| 15–21 | -3717/-3726/-3736/-3744/-3754/-3762/-3783/-3801 → `_bounded_repr` substitutions in 8 existing error messages | bounded error lines | ✔ (declared: "100-char value-repr cap") |
| 22 | -3746 +4018 `extra_llm` check | validator | ✔ |
| 23 | -3756 +4034 `license_missing_policy` → DEFAULT-BOTH | validator | ✔ |
| 24 | -3805 +4089 `extra_cat` + `seq_len` + `verifier` checks | validator | ✔ |
| 25 | -3809 +4111 30-item cap + suppression count | validator | ✔ |
| 26 | -3937 +4245 `run()` docstring (+4 lines) | run() docstring | ✔ |
| 27 | -3976 +4288 `_apply_verifier_strategies(categories)` call + comment | run() wiring | ✔ |

**Every hunk lies in a claimed surface. No unclaimed hunk.**

**Fence surfaces — verified untouched:** staging/compaction, the slicer (`slice_python_functions`),
the cache tables, the discovery shape, the taxonomy/status set, `HARVESTER_VERSION` (unchanged —
still the R-16 deferred bump), `normalize_row` behaviour beyond the default value (the oversize
predicate is byte-identical; only the *value* it compares against is now derived), the probe file,
`requirements.txt`, `categories.yaml`, and all 13 pre-existing test files.

---

## 7. Spot-check quality — root cause vs probe-shaped fix

* **Root cause addressed, not probe-shaped.** `derive_max_chars` is a general formula with
  documented clamps, not a special-case for the probe input. The verifier wiring uses the R-7
  registry seam exactly as the R-7 note sketched. The grep acceptance is enforced by a *general*
  registry + a *general* validator, not by a hand-written allowlist of the shipped keys.
* **No swallowed exceptions.** The new code raises (`ValueError` from `derive_max_chars`,
  `ConfigError` from the validator); the only `except` in the diff is pre-existing
  (`run()`'s per-category isolation).
* **Public behaviour changes are deliberate and declared:** `normalize_row`'s default is still
  numerically 1200 (verified); `validate_config` is now strict about unknown keys and permissive
  about a missing `license_missing_policy` (both recorded in its docstring).
* **No weakened/deleted assertions** — zero edits to the 360 existing tests (byte-identical).
* **The one soft spot:** the grep-acceptance "live read" pin is a *substring* scan (G3), so it is a
  weaker guarantee than its docstring ("a live READ in the module source") implies. The claim is
  true today, but the pin would not catch a comment-only or validator-only "read".

---

## 8. Findings (blocking)

### F1 — NEW crash class: a non-string config key produces a raw `TypeError`, not a `ConfigError`

**Where:** `gemma_dataset_harvester.py:3907` (new code):

```python
def _unknown_keys_message(where, extra, allowed) -> str:
    """
    ...
    key=repr) keeps the sort total for pathological non-string keys.   <-- the author's stated intent
    """
    listed = ", ".join(sorted(extra, key=repr))     # <-- but the RAW keys are joined, not their reprs
```

`sorted(extra, key=repr)` makes the *sort* total for non-string keys, but the joined items are the
raw keys, so a non-`str` key raises `TypeError: sequence item 0: expected str instance, int found`.
The author explicitly anticipated this case in the docstring and then defeated it in the code.

**Evidence** (`qa_qc/reports/R-11_iter1_verify2_out.txt`, `R-11_iter1_verify3_out.txt`):

```
[FAIL] int key at TOP level    -> ConfigError (not TypeError) :: CRASH TypeError: sequence item 0: expected str instance, int found
[FAIL] int key in 'harvester'  -> ConfigError (not TypeError) :: CRASH TypeError: … int found
[FAIL] int key in 'local_llm'  -> ConfigError (not TypeError) :: CRASH TypeError: … int found
[FAIL] int key in a CATEGORY   -> ConfigError (not TypeError) :: CRASH TypeError: … int found
[FAIL] bool key at TOP level   -> CRASH TypeError: sequence item 0: expected str instance, bool found
[FAIL] None key at TOP level   -> CRASH TypeError: sequence item 0: expected str instance, NoneType found
[FAIL] run() with a non-string top-level key   -> RAW CRASH out of run(): TypeError: …
[FAIL] run() with a non-string category key     -> RAW CRASH out of run(): TypeError: …
[FAIL] run() with a non-string harvester key    -> RAW CRASH out of run(): TypeError: …
```

The crash **escapes `run()`**: `validate_config` is called outside any try/except in `run()`
(:4275), so the operator gets a bare traceback instead of the promised clear ConfigError, and
**no state DB / Hub work is done** (which is good) but the message is useless.

**It is a NEW crash class introduced by this task.** Same config at `053c96b` (pre-fix worktree):
```
PRE-R11: no error            # the unknown key was silently tolerated, the run proceeded
```
So R-11 turns a silently-ignored key into a hard crash — with the *wrong* exception type.

**Why it matters (acceptance):** the binding acceptance set for this task is "unknown-key
behaviour explicit — hard ConfigError at 4 levels with bounded messages". At 4 levels the hard
`ConfigError` is raised for a *string* key; for a non-string key the error path itself crashes.
It also contradicts the module's own new comment (`gemma_dataset_harvester.py:3885-3888`):
*"yaml values are untrusted content, so no error line may embed an unbounded repr, and a
pathological config cannot balloon the message"* — the untrusted-content error path must not crash.

**Reachability is not purely theoretical:** PyYAML's `safe_load` follows YAML 1.1, so a mapping key
spelled `no:`, `yes:`, `on:` or `off:` becomes a **bool** key, and `1:` becomes an **int** key —
a plain operator typo reaches this path.

**Required change:**
1. In `_unknown_keys_message`, join *stringified* keys, e.g.
   `listed = ", ".join(sorted((repr(k) for k in extra), key=repr))`
   (keeps the "sorted by repr" intent and is type-safe for any YAML key type); the same treatment
   for the `allowed` set is already safe (registry keys are `str`).
2. Add regression tests to `tests/test_remediation_r11.py` (the coder's own new file — allowed)
   asserting that a **non-string** key at each of the four levels raises **`gh.ConfigError`**
   (not `TypeError`) and that the message names the key.
3. Optional hardening: guard `sorted(cfg)`/`set(cfg)` in `validate_config` so a non-dict key type
   cannot reach the message builder at all.

### F2 — False guarantee: a verifier-less run does **not** leave the strategy table at its import-time contents

**Where:** `gemma_dataset_harvester.py:1639-1645` (`_apply_verifier_strategies`):

```python
for cat, cat_cfg in categories.items():
    if "verifier" in cat_cfg:  FRESHNESS_STRATEGIES[cat] = VERIFIER_STRATEGIES[cat_cfg["verifier"]]
    elif cat in _FRESHNESS_STRATEGY_DEFAULTS: FRESHNESS_STRATEGIES[cat] = _FRESHNESS_STRATEGY_DEFAULTS[cat]
    else: FRESHNESS_STRATEGIES.pop(cat, None)
```

The loop iterates **only the current config's categories**. A category that was wired by an
*earlier* run's config and is **absent from the current config** keeps its stale entry, because
nothing ever pops it.

**Evidence** (`qa_qc/reports/R-11_iter1_verify2_out.txt`):

```
[FAIL] removed-from-config category does NOT keep a stale strategy entry
   :: after run3={'python':'python_ast','power_systems':'python_ast','java':'java_external','physics':'python_ast'}
      after run4={'python':'python_ast','power_systems':'python_ast','java':'java_external','physics':'python_ast'}
[FAIL] table byte-equal to the import-time default after a verifier-less run
   :: {'python':'python_ast','power_systems':'python_ast','java':'java_external','physics':'python_ast'}
      vs {'python':'python_ast','power_systems':'python_ast','java':'java_external'}
```

**Contradicted claims (all newly written by this task):**
* module seam comment (:1553-1555): *"a verifier-less run leaves the table exactly at those contents"*;
* `_apply_verifier_strategies` docstring (:1626-1631): *"Removing the entry — not writing an explicit
  'passthrough' — keeps the table exactly at its import-time contents after a verifier-less run, so a
  stale override from a PREVIOUS run's config can never leak into this one and the table never grows
  entries the defaults did not have"*;
* the coder's report: *"pop/restore keeping import-time table byte-equal for verifier-less configs
  (r7 pin can't observe it)"*.

**Impact:** functionally benign *today* — a category removed from the config is never harvested or
revised, so the stale entry is never consulted (and a fresh process is clean: verified by a
subprocess import comparison). But it is (i) a false invariant in three places, (ii) a cross-run
leak of module-global state that R-14's threading work will amplify, and (iii) exactly the kind of
"guarantee that does not hold" that this audit cycle exists to remove.

**Required change (pick one):**
* **(a) make it true** — reset the table to the import-time snapshot before applying the config:
  `FRESHNESS_STRATEGIES.clear(); FRESHNESS_STRATEGIES.update(_FRESHNESS_STRATEGY_DEFAULTS)` then
  apply the per-category overrides. This makes "byte-equal to the import-time contents" true for
  every verifier-less run, at the cost of one dict rebuild per run; or
* **(b) amend the truth** — change the three sentences above (and the report) to the precise
  statement: *"categories present in the current config are reset to their default or removed;
  entries for categories no longer present in the config are left as they were"*, and add a test
  pinning the actual behaviour.

  Either way, add a regression test in `tests/test_remediation_r11.py` for the
  "category removed from the config" sequence.

---

## 9. Flags (non-blocking — for the auditor / iteration 2)

* **G1 — the 1200 → 1024 budget change is real and not surfaced to the operator.** All 7 shipped
  categories carry `seq_len: 256` → effective budget **1024** (and the secondary
  `header + target > max_chars * 1.5` threshold tightens 1800 → 1536). Records of 1025–1200 chars
  are now dropped (verified e2e: `shipped seq_len=256 -> 1200-char row DROPPED (pre-R-11 it was KEPT)`).
  `categories.yaml` is byte-fenced by this task's acceptance wall, so the disclosure has to live in
  the module: the docstring sentence *"a missing key keeps the pre-R-11 universal 1200 … so pre-R-11
  configs harvest identically"* (:94-97 and :1321-1323) is **misleading for the shipped config**,
  which *is* a pre-R-11 config but carries `seq_len: 256` and therefore does **not** harvest
  identically. Recommendation: state the shipped effective budget (and the 1200→1024 change)
  explicitly in the module docstring and/or a one-line manifest note.
* **G2 — the verifier dispatch is behaviour-neutral for the shipped config (good news, worth
  recording).** The four science categories were *already* passthrough pre-R-11 (they are absent
  from `FRESHNESS_STRATEGIES`, so `check_freshness`'s `.get(cat, "passthrough")` applied);
  `python_ast_exec → python_ast` and `java_static → java_external` are exactly the pre-existing
  defaults for `python`/`power_systems`/`java`. So **no freshness-behaviour change** ships with the
  shipped yaml — only the budget changed. Recommend this be stated in the module docstring next to
  G1 so operators know the change is budget-only.
* **G3 — the "live read" pin is a source-substring scan and is methodologically weak.** It can be
  satisfied by a comment (`comment_topk_read` → pin passes) and by a **validator-only** read
  (`remove_allowlist_read` → pin passes, because `global_cfg["license_allowlist"]` still appears in
  `validate_config`). It *does* catch a removed single-occurrence read. The claim is true today
  (proved independently — §3-C1b), but the pin is weaker than its docstring implies.
  Recommendation: replace the substring scan with a comment/string-excluded AST scan (or require the
  read to occur outside `validate_config`), so the pin cannot be satisfied by a comment.
* **G4 — operator-risk disclosure for `--revise` under passthrough.** Under `verifier:
  sympy_symbolic|factual_qa` the quarantine gate is a no-op for **both** harvest and revise, and
  `--revise` then reintegrates records that never passed a freshness check
  (`revised_records=1, quarantine_remaining=0` — verified). The behaviour is pinned as intended by
  `test_revise_mode_re_audits_under_config_selected_strategy`, and the code documents it, but there
  is **no operator-visible signal** that the gate is off. Recommendation: add one bounded scalar to
  the per-category summary (e.g. `freshness_strategy`) so the effective strategy is visible in the
  manifest — the summary surface already exists, so this is one field.
* **G5 — module-global mutation under threading (R-14's problem, not R-11's).** `run()` mutates the
  process-global `FRESHNESS_STRATEGIES`; the plan's R-14 brief lists the *DB* threading constraint
  but not this one. Flagging for R-14 so the pool design accounts for it.
* **G6 — `normalize_row`'s default is now a call, not a literal.** `max_chars: int =
  derive_max_chars(DEFAULT_SEQ_LEN)` evaluates the helper at import time. Numerically identical to
  the old `1200` (verified, and pinned by the r11 test) — informational only.
* **G7 — the strict unknown-key policy is a compatibility break for existing operator configs.** A
  config carrying any extra key (e.g. a `notes:` or `version:` top-level key) now aborts the run
  with a `ConfigError`, where it previously ran fine. The task's binding acceptance set authorized
  strictness, so this is **not** a violation — but the auditor may want to decide whether a
  warn-and-continue mode should be offered for keys outside the schema.
* **G8 — `tests/test_remediation_r9.py:12-13` is now stale prose**: *"dead keys seq_len/verifier
  tolerated (R-11 owns them)"* — after R-11 they are wired and validated. The coder correctly did
  **not** edit it (the 13 existing test files are byte-fenced by this task's wall); the doc tidy
  belongs to the next task that touches that file (R-15/R-16). Routing confirmed, no action now.
* **G9 — the license "no duplication" half is a mirror, not a deletion.** `categories.yaml` still
  repeats the 12 `DEFAULT_LICENSE_ALLOWLIST` patterns literally; the de-duplication is
  "module constant is the default + yaml mirror pinned equal by a test", which prevents drift but
  does not remove the textual duplication. Acceptable given the byte-fence on `categories.yaml`;
  recorded so the auditor knows which reading was implemented.

---

## 10. Artefacts produced by this verification (all under `qa_qc/reports/`)

| file | content |
|---|---|
| `R-11_iter1_qa.md` | this report |
| `R-11_iter1_verify.py` | adversarial pass 1 — formula matrix, live budget, verifier dispatch, strategy hygiene, validator strictness, license, symbol identity, interactions (57 checks) |
| `R-11_iter1_verify_out.txt` | raw output of pass 1 |
| `R-11_iter1_verify2.py` / `_out.txt` | pass 2 — corrected hygiene baseline, removed-category leak, `rows_scanned`, exotic keys, 1024 shape change, fence suites (25 checks; the 8 residual FAILs are exactly F1 ×6 and F2 ×2) |
| `R-11_iter1_verify3.py` / `_out.txt` | pass 3 — R-9 crash-class surfaces + the exotic-key blast radius through `run()` (5 checks) |
| `R-11_iter1_cfgscan.py` / `_out.txt` | independent comment/string-excluded scan of every config read vs the `CONFIG_*` registries |
| `R-11_iter1_pin_probe.py` | module mutator used to test whether the grep-acceptance pin bites (remove/comment read) |
| `R-11_iter1_module.diff` / `R-11_iter1_module_u0.diff` | the 28-hunk module diff (-U3 and -U0) |
| `R-11_iter1_pre_r11_results.txt` | per-test PASSED/FAILED census of the r11 file against the pre-fix module (60 F / 11 P) |
| `R-11_iter1_probe_out.txt` | the probe run (13 INFO / 0 BUG-CONFIRMED) |

Scratch worktrees (outside the repo, removed after use):
`C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter1_pre` (pre-fix module + new r11 file — falsification)
and `C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter1_post` (new module + new r11 file — pin-integrity mutations).
**No source, test, probe or `categories.yaml` file was modified by this verification.**

---

VERDICT: FAIL
