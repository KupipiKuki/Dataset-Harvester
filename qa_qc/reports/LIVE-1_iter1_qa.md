# QAQC Report — LIVE-1 (iteration 1)

**Task:** LIVE-1 — Strip one wrapping markdown code fence before AST/exec verification and record construction.
**Role:** QAQC (independent gate; different model family from the coder). No source/test file was modified by QAQC.
**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**Base commit (falsification target):** `12e46db` · **HEAD:** `555ef7e`
**Coder report:** `qa_qc/reports/LIVE-1_iter1_coder.md` · **Binding handoff:** `handoffs/LIVE-1_coder_handoff.md`
**QAQC probe script:** `qa_qc/reports/logs/LIVE-1_iter1_independent_probe.py` (read-only)
**QAQC logs:** `qa_qc/reports/logs/LIVE-1_iter1_*.log`

---

## 0. Summary

All six mandatory battery items pass. All ten acceptance criteria are met (C7 with one
non-blocking observation, §5 OBS-1). Falsification was executed independently: the 10 new
tests fail **10/10** at base commit `12e46db` with the base `conftest.py`. No probe regressed
(13/13 `INFO` post-fix, identical to the base-commit baseline of 0/13 confirmed). Scope is clean:
exactly the 3 permitted tracked files differ from HEAD, and `qa_qc/probe_findings.py` is
byte-identical to HEAD (blob `f64d650…`). No existing test was weakened — the only test edits
are the two mandated version-literal pins.

---

## 1. Mandatory battery — commands, outputs, exit codes

| # | Command | Result | Exit |
|---|---------|--------|------|
| 1a | `python -m pytest tests -q` | `619 passed, 1 skipped in 60.34s` | **0** |
| 1b | `python -m pytest tests/test_remediation_live1.py -v` | `10 passed in 0.22s` (all 10 ids PASSED) | **0** |
| 2 | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | no output (0 findings) | **0** |
| 3 | `python qa_qc/probe_findings.py` | 13 × `[INFO]`, `PROBES COMPLETE: 0/13 suspected defects confirmed.` | **1** (expected post-fix) |
| 4 | `python qa_qc/probe_findings.py --expect-fixed` | `SENTINEL: all probes fixed (0 confirmed) - exit 0` | **0** |
| 5 | corrected tree audit (see §3) | `TREE AUDIT: PASS` (scope PASS, byte-identity PASS, EOL PASS) | **0** |
| 6 | `python gemma_dataset_harvester.py --help` | usage banner printed, 3277 chars, no traceback | **0** |

### 1a — full suite

```
$ python -m pytest tests -q
........................................................................ [ 11%]
...
619 passed, 1 skipped in 60.34s (0:01:00)
EXIT=0
```

Baseline control (same tree, new file excluded) confirms the coder's arithmetic:

```
$ python -m pytest tests -q --ignore=tests/test_remediation_live1.py
609 passed, 1 skipped in 57.97s     EXIT=0
```

609 + 10 new = 619. ✔ No pre-existing test was deleted, skipped or weakened by the change.

### 1b — new regression file

```
$ python -m pytest tests/test_remediation_live1.py -v
tests/test_remediation_live1.py::test_fenced_python_snippet_is_stripped_and_harvestable PASSED
tests/test_remediation_live1.py::test_bare_fence_is_stripped PASSED
tests/test_remediation_live1.py::test_crlf_fence_strips_to_lf PASSED
tests/test_remediation_live1.py::test_fence_with_surrounding_blank_lines PASSED
tests/test_remediation_live1.py::test_unfenced_text_is_byte_identical PASSED
tests/test_remediation_live1.py::test_internal_triple_backticks_are_not_stripped PASSED
tests/test_remediation_live1.py::test_empty_fenced_block_yields_no_record PASSED
tests/test_remediation_live1.py::test_fenced_raw_code_file_slices_inner_function PASSED
tests/test_remediation_live1.py::test_content_hash_uses_clean_code PASSED
tests/test_remediation_live1.py::test_strip_helper_is_pure_and_idempotent PASSED
10 passed in 0.22s
```

### 3 — probes (per-probe lines, exit code interpreted not obeyed)

All thirteen probes print `[INFO]`; **0/13 confirmed**. Full lines:

```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: ...
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: ...
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record: ...
[INFO] P2a decorated function sliced WITHOUT its decorator (semantics change): ...
[INFO] P2b async def functions are never harvested (only ast.FunctionDef checked): ...
[INFO] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' ...
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping; raw json.loads crashes ...: ...
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): ...
[INFO] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): ...
[INFO] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run (no backoff/cap): ...
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: ...
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist in output files ...: ...
[INFO] P8 identical full_code with different headers lands in BOTH splits ...: ...
PROBES COMPLETE: 0/13 suspected defects confirmed.
```

**Regression baseline established independently.** The same probe file was run inside the
`12e46db` worktree (probe file is unchanged between `12e46db` and HEAD — `git diff
12e46db HEAD -- qa_qc/` touches only `qa_qc/cycle_log.md`):

```
BASE (12e46db):  13 x [INFO],  PROBES COMPLETE: 0/13 suspected defects confirmed.  (exit 1)
POST-FIX (HEAD): 13 x [INFO],  PROBES COMPLETE: 0/13 suspected defects confirmed.  (exit 1)
```

→ **No probe flipped `INFO` → `BUG-CONFIRMED`. No regression.** No probe maps to LIVE-1.

---

## 2. Acceptance-criteria audit (handoff §2)

Evidence below is from the QAQC probe script (`qa_qc/reports/logs/LIVE-1_iter1_independent_probe.log`),
the new test file, and direct reads of `gemma_dataset_harvester.py`.

| Criterion | Verdict | Evidence |
|---|---|---|
| **C1** `` ```python\nprint(1)\n``` `` → one record, `full_code == "print(1)"`, passes `python_ast_exec` freshness | **MET** | `normalize_row({"content": "```python\nprint(1)\n```"}, "python", …)` → 1 record, `full_code == 'print(1)'`; `check_freshness(rec, "python")` → `(True, [])`; record equals the independently hand-built `{domain, header:"", full_code, unit_tests:[], source_dataset}`. Test `test_fenced_python_snippet_is_stripped_and_harvestable` PASSED. Realistic live shape (from `live/LIVE_RUN_NOTES.md` finding 2) also verified: 1 record, clean `full_code`, `fresh=True`, `reasons=[]`. |
| **C2** Bare `` ```\nprint(1)\n``` `` behaves identically | **MET** | Same record dict as C1 (`out[0] == _qa_record("print(1)")`), `gh._strip_code_fence("```\nprint(1)\n```") == "print(1)"`. Test PASSED. |
| **C3** CRLF fences strip to LF | **MET** | `_strip_code_fence("```python\r\nprint(1)\r\n```") == "print(1)"`; no `\r` in `full_code`; bare-`\r` form `"```python\rprint(1)\r```"` → `"print(1)"`. Test PASSED. |
| **C4** Leading/trailing blank lines around the fence strip correctly | **MET** | `_strip_code_fence("\n\n```python\nprint(1)\n```\n\n\n") == "print(1)"`; inner blank lines `"\n\n\n"` stripped; **internal indentation preserved**: `"```python\n    x = 1\n    y = 2\n```"` → `"    x = 1\n    y = 2"`. Test PASSED. |
| **C5** Unfenced `print(1)` is byte-identical to the pre-change output | **MET** | Helper returns the input unchanged for every unfenced shape probed (12 cases incl. plain, trailing bare fence with no opener, opener-only, CRLF, 4-backtick fence, trailing prose, whitespace-only). `git diff` shows the **only** change inside `normalize_row` is the `raw_target` assignment line, so the record construction is provably unchanged. Record equals the pre-change construction; `sha256("print(1)")` unchanged. Test PASSED. |
| **C6** A code string containing an internal ``` is not over-stripped | **MET** | `'print("```")\nx = 1\n```'` → byte-identical (the trailing fence alone is never stripped — there is no opener). `"```python\ns = '```\nprint(s)\n```"` → `"s = '```\nprint(s)"` (inner fence survives). `"x = \"```python\""` → unchanged (not a fence line). `"````python\n…\n````"` → unchanged (4 backticks are not a 3-backtick fence). Test PASSED. |
| **C7** An empty fenced block yields no record | **MET** (canonical) | `"```python\n\n```"` → `normalize_row` returns `[]`; helper → `""`; also `"```\n```"` → `""`. Test PASSED. **See OBS-1 (§5)** for the whitespace-only sub-case. |
| **C8** `is_raw_code_file=True` with a fenced full file slices the inner function (fence removed before `slice_python_functions`) | **MET** | Fenced vs unfenced raw-code-file output compared independently: `fenced_out == clean_out` (byte-identical lists) for a 4-line-span function → 1 record, `header` starts `def add(`, no ``` in `full_code`, `unit_tests == []`, `check_freshness` → `(True, [])`. Choke-point ordering proven by source inspection: `_strip_code_fence(` at :1738 precedes `slice_python_functions(` at :1744. Test PASSED. |
| **C9** The content hash is computed on the stripped code (split ownership follows the clean text) | **MET** | `_content_sha256(full_code) == sha256(b"print(1")` — verified exactly: equals `hashlib.sha256(b"print(1)").hexdigest()` and **differs** from `sha256("```python\nprint(1)\n```")`. Raw-path slice hash equals the clean slice hash. `_content_sha256` is `sha256(full_code)` only (module :2043) and `full_code` is the stripped text, so split ownership follows the clean text. Test PASSED. |
| **C10** Full battery green AND the new tests fail at base commit `12e46db` | **MET** | Battery §1: all green. Falsification §4: **10 failed, 0 passed** at `12e46db`. |

---

## 3. Scope check

### 3.1 Tracked-file delta vs HEAD

```
$ git diff --name-only HEAD
gemma_dataset_harvester.py
tests/test_remediation_r16.py
tests/test_remediation_r6.py

$ git status --porcelain=v1
 M gemma_dataset_harvester.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/LIVE-1_iter1_coder.md
?? qa_qc/reports/logs/...            (QAQC evidence logs)
?? tests/test_remediation_live1.py
```

Exactly the 3 permitted tracked files. Untracked set is exactly `tests/test_remediation_live1.py`
plus `qa_qc/reports/` (allowed).

### 3.2 Corrected tree audit (orchestrator-adjudicated invocation)

```
$ python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py" --allow-untracked "tests/test_remediation_live1.py,.github/,pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
=== TREE AUDIT ===
[1] SCOPE
  tracked modified : 3 (expected 3)      scope: PASS
  untracked        : 5 (all allowed)     untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 389 tracked file(s); the only changes are the 3 declared file(s)
  byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 5 text file(s), 3 binary skipped      eol: PASS
=== VERDICT ===
TREE AUDIT: PASS
TREE_AUDIT_EXIT=0
```

(D2 is a handoff defect — the handoff §6 literal `--expect` list is a stale R-16 copy demanding
9 §8-forbidden files. Orchestrator adjudicated this; the corrected invocation above passes.)

### 3.3 `qa_qc/probe_findings.py` byte-identity (independent check)

```
$ git hash-object qa_qc/probe_findings.py
f64d650a5142ed5e7071abd69cd251aad2562b0c
$ git rev-parse HEAD:qa_qc/probe_findings.py
f64d650a5142ed5e7071abd69cd251aad2562b0c     -> IDENTICAL
```

### 3.4 Forbidden files identical to HEAD

`git diff --quiet HEAD -- <file>` → exit `0` (identical) for every one of:
`AUDIT_REPORT.md`, `LIVE_WORK_PLAN.md`, `qa_qc/probe_findings.py`, `qa_qc/cycle_log.md`,
`live/LIVE_RUN_NOTES.md`, `categories.yaml`, `configs/production_categories.yaml`,
`tests/conftest.py`, `docs/FRESHNESS_AUDITOR_CONTRACT.md`, `qa_qc/tree_audit.py`.

No change to configs, docs, live notes, the audit report, the cycle log, the probes, or
`tests/conftest.py`.

### 3.5 Version pins

```
gemma_dataset_harvester.py:682   HARVESTER_VERSION = "0.9.0-live1"
tests/test_remediation_r16.py:1076  assert gh.HARVESTER_VERSION == "0.9.0-live1"
tests/test_remediation_r6.py:434    assert manifest["run"]["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-live1"
```

`git diff` on the two test files is exactly **one literal line each** — no assertion removed,
relaxed or reordered. `tests/test_remediation_r9.py:406` compares against `gh.HARVESTER_VERSION`
(symbolically) and needed no edit. No other `0.9.0-r16` literal remains in any test file.

---

## 4. Adversarial results (executed, not read)

### 4.1 Falsification at `12e46db` — EXECUTED INDEPENDENTLY

```
$ git worktree add C:\Users\jmc53\AppData\Local\Temp\opencode\live1_falsify 12e46db
HEAD is now at 12e46db R-16: repo/CI/ops baseline …
$ cp tests/test_remediation_live1.py <wt>/tests/test_remediation_live1.py     # from the MAIN tree
$ git -C <wt> status --porcelain
?? tests/test_remediation_live1.py
# base conftest used (NOT the new one) — byte-identical hashes:
D5522AA3602726316F50624F959FDC293FA8741C6402489E23AFB72C3F06AD93  <wt>/tests/conftest.py
D5522AA3602726316F50624F959FDC293FA8741C6402489E23AFB72C3F06AD93  main/tests/conftest.py
$ cd <wt>; python -m pytest tests/test_remediation_live1.py -v
10 failed in 0.40s
FALSIFY_EXIT=1
```

**Exact result: 10 failed, 0 passed.** Every one of the 10 new tests fails at base:
`test_fenced_python_snippet_is_stripped_and_harvestable`, `test_bare_fence_is_stripped`,
`test_crlf_fence_strips_to_lf`, `test_fence_with_surrounding_blank_lines`,
`test_unfenced_text_is_byte_identical` (`AttributeError: module 'gemma_dataset_harvester' has no
attribute '_strip_code_fence'. Did you mean: '_strip_code_fences'?`),
`test_internal_triple_backticks_are_not_stripped` (same AttributeError),
`test_empty_fenced_block_yields_no_record` (`assert [...] == []`),
`test_fenced_raw_code_file_slices_inner_function` (`assert 0 == 1`),
`test_content_hash_uses_clean_code`, `test_strip_helper_is_pure_and_idempotent` (AttributeError).

Cleanup: worktree removed (`git worktree remove --force` → git hit a Windows
`Permission denied` deleting the `.git/worktrees/live1_falsify` metadata dir; the dir was
removed with `rmdir /s /q` afterwards). Final state:
`git worktree list` → only the main worktree; `git stash list` → **empty** (no `git stash` was
ever used).

### 4.2 Independent helper probe (`qa_qc/reports/logs/LIVE-1_iter1_independent_probe.py`)

**34 / 35 local checks PASSED.** Per requirement:

| Req | Result | Detail |
|---|---|---|
| (a) no wrapping pair → byte-identical | **PASS** | 12/12 shapes returned the input unchanged, incl. a trailing bare fence with no opener (`'print("```")\nx = 1\n```'`), opener-only (`"```python\nprint(1)"`), closer-only (`"x = 1\n```"`), unfenced CRLF (`"print(1)\r\nprint(2)"`), CRLF + trailing fence, mid-body fence, fence-looking text not on its own line, 4-backtick fence, trailing prose after a fence, `""`, whitespace-only. |
| (b) nested fences → one pair stripped | **PASS** | `"```python\n```\nprint(1)\n```\n```"` → `"```\nprint(1)\n```"` — exactly one pair removed. |
| (c) lone single-line ``` → `""` | **PASS** | `_strip_code_fence("```") == ""`; `"```python"` (open tag only) correctly left unchanged. |
| (d) whitespace-only body | **PASS w/ OBS-1** | `"```python\n   \n```"` → `"   "` (truthy) → `normalize_row` returns **1** record `full_code='   '`; `check_freshness` → `(True, [])` because `ast.parse("   ")` yields an empty `Module()` (verified). Pre-change, an *unfenced* whitespace-only target yields **0** records (outer `.strip()` → `""`), so the fenced/unfenced symmetry is not preserved. Adjudication in §5 OBS-1. |
| (e) unfenced CRLF byte-identical | **PASS** | `"print(1)\r\nprint(2)"` → unchanged (no normalization when no pair); fenced CRLF and bare-CR forms → LF. |
| (f) singular vs plural helper distinct; plural untouched | **PASS** | `_strip_code_fence is not _strip_code_fences`; the plural helper still lives at module :344 (the schema-JSON helper, used by `parse_schema_map` at :411) and still works: `_strip_code_fences('```json\n{"a": 1}\n```')` → `'{"a": 1}\n'`. `git diff` shows the plural helper's region untouched. |

The single "FAIL" line in the probe log is **my own mis-specified expectation**, not a defect:
I asserted that a second `_strip_code_fence` pass over the nested-fence result is a no-op, but
that result (`"```\nprint(1)\n```"`) *is itself* a valid fence pair, so the second pass strips it.
This matches the handoff §4 contract ("remove **exactly one** wrapping pair") and the coder's
declared risk ("nested fences strip one pair per call"). Not a defect; recorded as OBS-7.

### 4.3 Boundary — single choke point

```
_strip_code_fence( occurrences (excluding def):
  [(1673, 'def _strip_code_fence(text: str) -> str:'),
   (1738, '    raw_target = _strip_code_fence(str(row[target_col] or "").strip())')]
```

- `normalize_row` calls it **exactly once** (`count == 1`).
- The call at :1738 precedes **both** the raw-code-file slicing branch (`slice_python_functions` at :1744) **and** the record construction (`"full_code": raw_target` at :1773).
- `_strip_code_fence` does **not** appear in `check_freshness` or `slice_python_functions` — no duplicated logic in the verifier or the slicer.
- The AST slicer, the freshness verifier, the schema parser and the record schema are untouched (diff confirms).
- `slice_python_functions` splits rows with `re.split(r"\r\n|\r|\n", source_code)` (module :1539); the new helper's `_ROW_LINE_SPLIT_RE = re.compile(r"\r\n|\r|\n")` is **identical** to that tokenizer-mirroring pattern — the code comment is accurate (no \f over-split).

### 4.4 Spot-check quality — no shortcutting found

- **Not a probe-input special-case.** The helper is a generic, regex-driven, pure function; no dataset id, no column name, no sample string is referenced anywhere in the new code. The regexes are exactly the ones the handoff §4 prescribed.
- **No swallowed exceptions.** The new code contains no `try/except`; `_strip_code_fence` raises nothing on `str` input.
- **No public-behavior change beyond the task.** The only semantic delta is: a *wrapping* fence pair is removed. Unfenced inputs are byte-identical (proved above). The AST slicer, verifier, schema parser and record schema are untouched.
- **No weakened/deleted assertions.** Both test diffs are single literal lines; the new file adds 10 new tests; the suite grew 609 → 619 passed with the same 1 skip.
- **Root cause addressed, not masked.** The defect was that fence text reached `ast.parse` → `SyntaxError` → quarantine. The fix removes the fence at the input boundary so the verifier, the hash and the record all see clean code — verified end-to-end with a realistic `flytech`-shaped cell (1 record, `fresh=True`, `reasons=[]`).
- **Naming.** `_strip_code_fence` (new, singular, :1673) vs `_strip_code_fences` (pre-existing, plural, :344, schema-JSON). Distinct functions, plural untouched, no call-site cross-wiring. Maintainability nit only (OBS-2).

---

## 5. Observations (non-blocking; for the auditor's record)

- **OBS-1 — whitespace-only fenced body harvests a whitespace record.** `"```python\n   \n```"` → `"   "` → 1 record with `full_code="   "`, which *passes* freshness because `ast.parse("   ")` returns an empty `Module()` (no `SyntaxError`). Canonical C7 (`"```python\n\n```"` → `[]`) is met, and the handoff §4 wording is "an **empty** body returns `''`", which is satisfied. But the pre-change symmetry is broken: an *unfenced* whitespace-only target still yields 0 records (outer `.strip()`), so a whitespace-only **fenced** cell now lands in the corpus where it previously landed in quarantine. Impact is low (a 3-byte whitespace row; no data loss, no quarantine loop, no dedup/split hazard beyond hashing `"   "`), and the coder declared it (D3 / RISKS). **Adjudication: acceptable, non-blocking.** If the owner wants strict symmetry, the one-line follow-up is to strip the body with `.strip()` instead of `.strip("\n")` — but that would also strip leading indentation of the first body line, so it must be done as `.strip("\n").strip()`-style handling, and it is **not** required by the criteria as written. Flagged for the auditor's awareness only.
- **OBS-2 — name proximity** `_strip_code_fence` (new) vs `_strip_code_fences` (pre-existing, plural). Distinct, plural untouched. Naming nit only.
- **OBS-3 — stale doc.** `PROJECT_STATE_HANDOFF.md:10` still reads `HARVESTER_VERSION = "0.9.0-r16"`. That file is forbidden by handoff §8, so it is correctly out of scope for LIVE-1 — but it is now factually stale. Suggest a doc-refresh task (not a LIVE-1 defect).
- **OBS-4 — category scope.** The strip is applied for *all* categories in `normalize_row` (the handoff §4 expression is category-agnostic). No category in `categories.yaml` (physics, chemistry, biology, electrical, power_systems, python, java) legitimately stores a markdown fence as its payload, so no content is corrupted.
- **OBS-5 — `max_chars` now measures the stripped text.** Fenced records that previously exceeded the length budget (fence bytes counted) can now pass the filter. This is favorable and correct — the *stored* record is the clean code, and it is the clean code's length that is checked against the budget.
- **OBS-6 — a fence followed by non-blank trailing prose is not stripped** (`"```python\nprint(1)\n```\nsome prose"` → unchanged, so it stays quarantined). This follows the handoff's "one *wrapping* pair" contract and matches the live evidence shape (the fence is at line 1, per `live/LIVE_RUN_NOTES.md` finding 2).
- **OBS-7 — nested fences strip one pair per call** (per the handoff contract; a nested fence still leaves a fence in `full_code` and would be quarantined). Documented by the coder as a risk.

---

## 6. Regression notes

| Check | Base (`12e46db`) | Post-fix | Verdict |
|---|---|---|---|
| Probe P1a / P1b / P1c / P2a / P2b / P3 / P4 / P5×3 / P6 / P7 / P8 | 13 × `INFO`, 0/13 confirmed | 13 × `INFO`, 0/13 confirmed | **No regression** (identical) |
| Probe sentinel `--expect-fixed` | — | exit 0 | PASS |
| Suite (excluding the new file) | 609 passed, 1 skipped | 609 passed, 1 skipped | No pre-existing test affected |
| Suite (full) | — | 619 passed, 1 skipped | PASS |
| `check_freshness` / `slice_python_functions` / schema parser / record schema | unchanged | unchanged (diff-verified) | No verifier/slicer drift |
| `_strip_code_fences` (plural, :344) | unchanged | unchanged (diff-verified) | No regression to the schema-JSON path |
| CLI | `--help` works | `--help` works (exit 0) | PASS |
| Tracked-file delta | — | 3 permitted files only | No scope creep |
| `qa_qc/probe_findings.py` | blob `f64d650…` | blob `f64d650…` | Byte-identical |

---

## 7. Verdict

**All mandatory battery items pass. All ten acceptance criteria are met. Falsification was
executed and confirms 10/10 new tests fail at `12e46db`. No probe regressed, no existing test was
weakened, scope is exactly the permitted change set, and the root cause (fence text reaching
`ast.parse`) is fixed at the input boundary rather than masked in the verifier.**

**VERDICT: PASS**
