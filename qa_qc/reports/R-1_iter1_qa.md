# R-1 — Iteration 1 — QA/QC Verification

**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**Task:** R-1 (P0) — `parse_schema_map(raw, preview_columns)` choke point; fence stripping, strict bool/null coercion, column-existence validation, single repair re-prompt; used in `ask_gemma_schema_map`; `SCHEMA_INVALID` on failure.
**Baseline:** `0a9b8c6` (pre-fix). Working tree dirty and uncommitted (per protocol).
**Verifier:** DeepSeek V4.1 Flash (independent of coder model).

---

## 1. Battery results

### 1.1 Full test suite — `python -m pytest tests -v`

```
platform win32 -- Python 3.14.6, pytest-9.2.0, pluggy-1.7.0
collected 20 items

tests/test_harvester.py::test_discovery_deduplication_and_gated_filter PASSED
tests/test_harvester.py::test_python_ast_slicer PASSED
tests/test_harvester.py::test_end_to_end_harvest_quarantine_and_update_tracking PASSED
tests/test_remediation_r1.py::  ... 17 tests ... all PASSED

============================= 20 passed in 1.10s ==============================
```

**Pre-existing tests unchanged:** `git diff 0a9b8c6 -- tests/test_harvester.py` → **empty output**. All 3 original tests still present and passing.

### 1.2 Pyflakes — `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`

```
(no output)
PYFLAKES-EXIT=0
```
Zero findings (re-run after adding this iteration's QA check script: still 0).

### 1.3 Probes — `python qa_qc/probe_findings.py`

```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: bool schema yields 1 record(s); string 'false' schema yields 1
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: parsed accept=False (must be literal False to reject)
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record: choke-point header_col=None (must be None); normalize_row treats 'null' like None: True
[BUG-CONFIRMED] P2a decorated function sliced WITHOUT its decorator (semantics change)
[BUG-CONFIRMED] P2b async def functions are never harvested (only ast.FunctionDef checked)
[BUG-CONFIRMED] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' in a docstring
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping; raw json.loads crashes on typical LLM output: choke point parsed fenced reply: accept=True, target_col='content'
[BUG-CONFIRMED] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap)
[BUG-CONFIRMED] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap)
[BUG-CONFIRMED] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run (no backoff/cap)
[BUG-CONFIRMED] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever
[BUG-CONFIRMED] P7 after SHA-change re-harvest, STALE v1 rows persist in output files (append-only, no versioning)
[BUG-CONFIRMED] P8 identical full_code with different headers lands in BOTH splits

PROBES COMPLETE: 9/13 suspected defects confirmed.
PROBE-EXIT=1   <-- expected once a fix lands; judged per-probe lines only
```

Mapping check:
| Probe | Required now | Observed | Verdict |
|---|---|---|---|
| P1a | INFO | INFO | OK |
| P1b | INFO | INFO | OK |
| P1c | INFO | INFO | OK |
| P4 | INFO | INFO | OK |
| P2a, P2b, P3, P5×3, P6, P7, P8 (9) | BUG-CONFIRMED | all BUG-CONFIRMED | OK |

9/13 confirmed = exactly the 9 assertions that belong to later tasks. **No probe flipped INFO → BUG-CONFIRMED** (baseline was 13/13 confirmed).

### 1.4 Baseline cross-check (correct method — not `git stash`)

```
git worktree add "$env:TEMP\r1_baseline" 0a9b8c6          # created (detached HEAD)
Copy-Item <current qa_qc\probe_findings.py> -> worktree   # re-anchored probes
Select-String <worktree>\gemma_dataset_harvester.py -Pattern "parse_schema_map|SchemaMapError" | Measure -> 0
python "$env:TEMP\r1_baseline\qa_qc\probe_findings.py" "$env:TEMP\r1_baseline"
git worktree remove "$env:TEMP\r1_baseline" --force        # removed; Test-Path -> False
```

Worktree run output:

```
[BUG-CONFIRMED] P1a ... bool schema yields 1 record(s); string 'false' schema yields 0
[BUG-CONFIRMED] P1b ... bool('false')=True -> rejection ignored (baseline: no parse_schema_map)
[BUG-CONFIRMED] P1c ... header='' (baseline: no parse_schema_map)
[BUG-CONFIRMED] P4  ... Expecting value: line 1 column 1 (char 0) (baseline: no parse_schema_map)
... (P2a/P2b/P3/P5×3/P6/P7/P8 confirmed)
PROBES COMPLETE: 13/13 suspected defects confirmed.
```

**The re-anchored P1b/P1c/P4 probes still reproduce the original defects on pre-fix code** (via their legacy-fallback branches), so the re-anchoring did not neuter them; and they now pass on the fixed code. Baseline module confirmed authentic (`parse_schema_map` occurrence count = 0 in the worktree source).

### 1.5 Scope check

```
git status --porcelain -uall
 M gemma_dataset_harvester.py
 M qa_qc/probe_findings.py
?? tests/test_remediation_r1.py
?? qa_qc/reports/R-1_iter1_checks.py    <-- written by this QA/QC run (one-off adversarial checker)
?? qa_qc/reports/R-1_iter1_qa.md        <-- this report

git diff --name-only 0a9b8c6  ->  gemma_dataset_harvester.py, qa_qc/probe_findings.py
git diff --stat 0a9b8c6 -- .opencode AUDIT_REPORT.md categories.yaml requirements.txt README.md qa_qc/cycle_log.md  -> (empty)
```

Coder's footprint = the 3 expected files only. `AUDIT_REPORT.md`, `requirements.txt`, `categories.yaml`, `README.md`, `.opencode/**`, `qa_qc/cycle_log.md` untouched. `tests/test_harvester.py` untouched.

Probe-file diff hunks (`git diff -U0 0a9b8c6 -- qa_qc/probe_findings.py`):
```
@@ -44,0 +45,2 @@   (P1b block: comment + branch)
@@ -45,0 +48,11 @@  (P1b block: new parse_schema_map/legacy branches)
@@ -47,2 +60 @@   (P1b report call)
@@ -50,0 +63,2 @@   (P1c block: comment)
@@ -52,4 +66,22 @@  (P1c block: new branches)
@@ -86,0 +119,2 @@  (P4 block: comment)
@@ -88,7 +122,16 @@  (P4 block: new branches)
@@ -96 +139 @@     (P4 report call)
```
Every hunk falls inside the P1b, P1c or P4 blocks. **P1a, P2a/P2b, P3, P5, P6, P7, P8 bodies are byte-identical.** P4's payload and anchors preserved (fenced ```json reply, `accept`/`target_col` assertions).

---

## 2. Acceptance-criteria audit

| # | Criterion (verbatim) | Verdict | Evidence |
|---|---|---|---|
| 1 | "Probes P1a–P1c, P4 fail-to-reproduce" | **PASS** | §1.3: all four print `INFO`; per-probe details show the corrected values (`string 'false'` schema yields 1 record like bool; `accept=False`; `header_col=None`; fenced reply parsed). §1.4 proves they reproduced (`BUG-CONFIRMED` 13/13) at `0a9b8c6` with the same probe file, so this is a real fail-to-reproduce, not probe drift. |
| 2 | "new unit tests for fenced / string-bool / hallucinated-column inputs" | **PASS** | `tests/test_remediation_r1.py`: `test_parse_schema_map_strips_json_fence` (L53), `..._strips_bare_fence_with_surrounding_prose` (L61), `..._extracts_object_from_plain_prose` (L72), `test_parse_schema_map_string_booleans_coerced_to_literal_bools` (L79, incl. `"False"`/`"TRUE"` casing), `test_parse_schema_map_rejects_hallucinated_columns` (L100, loops target/header/test). All pass. Meaningfulness verified by mutation test (§4). |
| 3 | "no dataset accepted with `accept != True` (literal bool)" | **PASS** | `gemma_dataset_harvester.py:608` → `if schema_map.get("accept") is not True:` → records `REJECTED_BY_GEMMA`. `ask_gemma_schema_map` only ever returns `parse_schema_map` output where `accept` is a literal `bool` (L195 `accept = _coerce_llm_bool(...)`; invalid values raise instead of being accepted). `test_accept_gate_requires_literal_bool_true` (L286-307) asserts `REJECTED_BY_GEMMA`/0 records for `"true"`, `"false"`, `"yes"`, `1`. Independent end-to-end check through the **real** (non-monkeypatched) `ask_gemma_schema_map` with a canned HTTP reply `{"accept": "false", ...}` → `('REJECTED_BY_GEMMA', 0)`, 1 LLM call, output files empty. |
| 4 | Task text: `parse_schema_map(raw, preview_columns)` exists with fence stripping, strict bool/null coercion, column-existence validation, single repair re-prompt, used by `ask_gemma_schema_map`, `SCHEMA_INVALID` on failure | **PASS** | Impl L165-218; `ask_gemma_schema_map` L328-362 calls it, catches `SchemaMapError`, re-prompts once (`_gemma_chat_completion` ×2 max), re-parses, else re-raises `SchemaMapError("schema map invalid after repair attempt: ...")`. `harvest_category` L593-603 catches `SchemaMapError` → status `"SCHEMA_INVALID"` (14 chars) with `schema_map={"reason": str(exc)[:500]}` (bounded detail; 5000-char error ⇒ 514-byte JSON payload), then `continue`. Generic `except Exception` comes after, so ordering is correct and schema failures are no longer mislabelled `GEMMA_ERROR`. |
| 5 | "single repair re-prompt" specifically | **PASS** | `test_ask_gemma_repairs_once_with_concrete_validation_error`: 3-canned-reply harness would allow more calls, but asserts `len(endpoint.requests) == 2` and that call #2's user message contains `"not present in the dataset rows"`. `test_ask_gemma_raises_schema_map_error_after_failed_repair` supplies 3 bad replies and asserts exactly 2 calls (no third attempt). Both re-run green. |

---

## 3. Root-cause spot checks

### 3.1 `normalize_row` coercion is general, not probe-special-cased
`normalize_row` (L401-404) routes **all** three column fields through `_coerce_llm_column_lenient` and the boolean through `_coerce_llm_bool_lenient` — the same helpers used by `parse_schema_map` (in their strict form). No branch keys off probe literals, dataset names, or specific inputs. Probes P1a/P1c exercise this generically.

Verified generality with inputs unrelated to the probes:

```
normalize_row is_raw_code_file='FALSE'/False/'false'/None/0  -> 1,1,1,1,1 records (all treated as False)
normalize_row test_col 'Null'/'NONE'/' ' /'tests'            -> [],[],[],['t']
normalize_row target_col='NULL'                              -> []   (no phantom row.get("NULL"))
```

### 3.2 Adversarial inputs through `gh.parse_schema_map` (script: `qa_qc/reports/R-1_iter1_checks.py`)

```
[OK ] nested fences (fence inside fence)                -> parsed, accept=True, target_col='solution'
[OK ] fence + trailing prose after closing fence        -> parsed correctly
[OK ] closing fence on same line as object              -> parsed correctly
[OK ] uppercase TRUE / mixed False                      -> accept=True, is_raw_code_file=False
[OK ] header_col='NULL' (uppercase), target_col valid   -> header_col=None
[RAISE SchemaMapError] trailing comma in JSON           -> "reply is not valid JSON: Illegal trailing comma ..."
[RAISE SchemaMapError] empty-string reply               -> "reply contains no JSON object"
[RAISE SchemaMapError] whitespace reply                 -> "reply contains no JSON object"
[RAISE SchemaMapError] prose with a stray '{' before the object -> "reply contains an unbalanced JSON object"
[OK ] missing is_raw_code_file (defaults False)          -> is_raw_code_file=False
[OK ] missing header_col/test_col (defaults None)        -> None/None
[OK ] preview_columns=None escape hatch                 -> no existence check (target_col='made_up' accepted)
[OK ] accept="false" with no target_col                 -> accept=False, target_col=None (gate rejects later)
[RAISE SchemaMapError] accept=1 (int)                   -> "field 'accept' must be boolean true/false, got 1"
[OK ] column name with surrounding whitespace           -> stripped to 'solution'
[OK ] bytes with BOM + fence                            -> parsed correctly
```

No adversarial input is silently accepted with a wrong mapping: unresolvable replies raise → the harvester re-prompts once → `SCHEMA_INVALID` (fail-safe, dataset re-eligible), never `HARVESTED`.

End-to-end through the real HTTP path (urlopen stubbed):

```
accept='false' string via real path        -> status/records=('REJECTED_BY_GEMMA', 0), calls=1, output empty
accept=1 int via real path                 -> status/records=('SCHEMA_INVALID', 0), calls=2, output empty
fenced+hallucinated then good reply        -> status/records=('HARVESTED', 1), calls=2, 1 row written
```

### 3.3 `SCHEMA_INVALID` status is short/bounded; detail in `schema_json`
`harvest_category` L600-601: `"SCHEMA_INVALID"` (14 chars) is the status column; `schema_map={"reason": str(exc)[:500]}` lands in `schema_json`. Asserted by `test_harvest_records_schema_invalid_on_hallucinated_column` (`len(status) <= 64`, `"repair" in detail["reason"]`, `"code" in detail["reason"]`).

### 3.4 Test meaningfulness (mutation check, throwaway copy in `%TEMP%`, source untouched)
Mutated a copy at `%TEMP%\r1_mut` (4 mutations: disable fence strip, disable column-existence check, restore old truthy accept gate, restore raw `is_raw_code_file` in `normalize_row`):

```
FAILED test_parse_schema_map_rejects_hallucinated_columns
FAILED test_ask_gemma_repairs_once_with_concrete_validation_error
FAILED test_ask_gemma_raises_schema_map_error_after_failed_repair
FAILED test_harvest_records_schema_invalid_on_hallucinated_column
FAILED test_accept_gate_requires_literal_bool_true
FAILED test_normalize_row_coerces_string_booleans
6 failed, 11 passed
```

Tests are non-tautological and pin the intended behaviors. (Notable, non-blocking: with `_strip_code_fences` disabled the fence tests still pass, because `_extract_first_json_object` alone also recovers a fenced object. Fence handling is therefore correct *behaviorally* but `_strip_code_fences` is redundant; see notes.)

---

## 4. Coder NOTES/RISKS assessment

| Note | Assessment |
|---|---|
| (1) Column-existence validation lives in `ask_gemma_schema_map`, not `harvest_category`, so P6/P7 (monkeypatched `ask_gemma_schema_map`) still confirm for R-2/R-3. | **Acceptable, not an R-1 violation.** R-1's text is "use it in `ask_gemma_schema_map`"; its acceptance list does not require P6 to pass, and R-3 owns P6 (`HARVESTED_EMPTY`/`SCHEMA_INVALID` with capped re-eligibility). Real-path behaviour verified end-to-end: hallucinated column ⇒ `SCHEMA_INVALID`, never `HARVESTED`. Flag for the auditor: the backstop for a monkeypatched/misbehaving `ask_gemma_schema_map` is only the literal-bool gate. |
| (2) Hallucinated `target_col` ⇒ `SCHEMA_INVALID` (not `REJECTED_BY_GEMMA`); missing `is_raw_code_file` ⇒ `False`; `preview_columns=None` skips existence validation. | **Acceptable.** R-1 prescribes `SCHEMA_INVALID` "on failure". Safe defaults documented. `preview_columns=None` is an escape hatch **not used by the harvester** (L343 always passes the preview column union) — flag as a tightening candidate (make the parameter required), not a failure. |
| (3) `SCHEMA_INVALID` retried uncapped each run, deferred to R-5. | **Acceptable.** Not part of R-1's acceptance; R-3/R-5 rows own capped re-eligibility/backoff. Dataset remains re-eligible (`needs_harvest=True`, asserted), so no permanent data loss. Flag only. |
| (4) `normalize_row` uses lenient never-raising coercion (garbage → safe defaults). | **Acceptable and correct layering.** Strict validation happens in the choke point; the lenient layer prevents a raw/legacy dict from producing wrong records. Verified general (§3.1). |
| (5) stdlib only; existing tests untouched. | **Confirmed** — diff has no new imports beyond existing ones; `tests/test_harvester.py` diff empty. |

Judgment-call observations (non-blocking, surfaced for the auditor):
- Strict bool rejects numeric `1`/`0`; a model emitting those triggers the repair path and may end in `SCHEMA_INVALID`. Safety is preserved (never accepted); it is a recall/robustness trade-off, matching R-1's "strict bool" wording.
- `_strip_code_fences` is redundant given `_extract_first_json_object` (mutation evidence). Harmless; could be simplified in a later pass.
- The repair prompt restates the validation error but does not echo the model's previous reply; the error text already names the offending column and lists available columns, so the model has actionable information.

---

## 5. Regression notes

- No previously passing test was modified, skipped, or weakened (`tests/test_harvester.py` diff empty; suite 20/20 green).
- No probe that was `BUG-CONFIRMED` at baseline became `BUG-CONFIRMED` after being `INFO` (baseline 13/13 confirmed → now 9/13; the 4 deltas are exactly P1a/P1b/P1c/P4).
- `ask_gemma_schema_map`'s public signature and return shape are preserved (dict with `accept`/`reason`/`header_col`/`target_col`/`test_col`/`is_raw_code_file`); `harvest_category`'s signature is unchanged; `HarvesterStateDB` untouched.
- Behavioural change (intended, per R-1): unparseable LLM replies now yield `SCHEMA_INVALID` instead of `GEMMA_ERROR: <JSONDecodeError>`, and a rejected-but-string-typed `accept` now yields `REJECTED_BY_GEMMA` instead of being harvested.

## 6. Files inspected

`gemma_dataset_harvester.py`, `tests/test_remediation_r1.py`, `tests/test_harvester.py` (unchanged), `qa_qc/probe_findings.py`, `AUDIT_REPORT.md` §6 R-1 row + Appendix A/B notes, `.gitignore`.
QA artifacts written this iteration: `qa_qc/reports/R-1_iter1_checks.py` (one-off adversarial/end-to-end checks), this report.

---

## Verdict

All battery items pass; all acceptance criteria verified directly; baseline cross-check proves the re-anchored probes still capture the original defects; scope is clean; tests are non-tautological; no legitimate root-cause doubt. Open items are documentation/scope-boundary judgments delegated to later tasks, not R-1 acceptance gaps.

VERDICT: PASS