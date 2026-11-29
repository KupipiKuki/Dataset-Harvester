# Coder Handoff — LIVE-1 (fence stripping)

> **Execution mode:** Mode A (repo access + shell).
> **Issued:** 2026-11-29
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (pre-change):** `12e46db` (R-16 closure)
> **HEAD:** the commit that contains this handoff — run `git rev-parse --short HEAD`.
> **Working tree:** clean except the owner file `qwen-filesystem-mcp-reference.md`.
> **Precondition:** the live smoke finding in `live/LIVE_RUN_NOTES.md` (finding 2)
> and the task row in `LIVE_WORK_PLAN.md` §LIVE-1.

---

## 1. Your role

You are the **CODER** for post-closure task **LIVE-1**. Implement exactly this
task and its regression tests. You do not verify your own work; an independent QAQC
pass follows, then the auditor.

- Do not rewrite or weaken existing tests.
- Do not touch `qa_qc/probe_findings.py` (its 13 assertions are frozen).
- Work only inside the change set named in §8.
- Do not commit; leave the tree dirty for QAQC.

---

## 2. Objective (verbatim from `LIVE_WORK_PLAN.md`)

> **LIVE-1** — Strip one wrapping markdown code fence before AST/exec
> verification and record construction.

**Problem.** Instruction-style datasets store code inside a markdown fence:

````
```python
print("hi")
```
````

`normalize_row` passes the raw target column to the record and to the
`python_ast_exec` verifier. The verifier executes the fence text, raises
`SyntaxError`, and the record is quarantined. In the 2026-11-29 live smoke, 130
records were quarantined — 103 from `flytech/python-codes-25k` — and that dataset
ended `HARVESTED_EMPTY`.

**Acceptance criteria (testable):**

1. A target of ` ```python\nprint(1)\n``` ` yields one record with
   `full_code == "print(1)"` and passes the `python_ast_exec` freshness check.
2. Bare ` ```\nprint(1)\n``` ` behaves identically.
3. CRLF fences strip to LF.
4. Leading/trailing blank lines around the fence strip correctly.
5. Unfenced `print(1)` is byte-identical to the pre-change output.
6. A code string containing an internal ``` is not over-stripped.
7. An empty fenced block yields no record.
8. `is_raw_code_file=True` with a fenced full file slices the inner function (the
   fence is removed before `slice_python_functions`).
9. The content hash is computed on the stripped code (split ownership follows the
   clean text).
10. The full battery is green (see §6) and the new tests fail at `12e46db` (see §7).

---

## 3. Current state and the single choke point

`gemma_dataset_harvester.py` `normalize_row()` (~:1639-1700):

```python
raw_target = str(row[target_col] or "").strip()      # ~:1661
if not raw_target:
    return []
if category == "python" and is_raw_code_file:
    for hdr, full_code in slice_python_functions(raw_target):   # fenced file fails here
        ...
...
"full_code": raw_target,                              # fenced snippet stored here
```

Both paths take `raw_target`. Put the fix **there**, once, so the raw and sliced
paths see the same cleaned text. Do not duplicate the logic in the verifier.

`python_ast_exec` executes `record["full_code"]`; `check_freshness` calls the
`python_ast` strategy. Neither needs changing if `full_code` is clean.

---

## 4. Design requirements

**Helper.** Add a pure module-level function near `normalize_row`:

```python
def _strip_code_fence(text: str) -> str:
    ...
```

- Match a leading fence line `^\s*```[A-Za-z0-9_+.#-]*\s*$` and a trailing
  `^\s*```\s*$`, ignoring blank lines before the opening and after the closing.
- Remove **exactly one** wrapping pair. If the opening/closing pair is absent,
  return the input unchanged (byte-identical).
- Normalize `\r\n` and `\r` to `\n` **only when a pair is stripped**.
- Never strip an internal fence: `print("```")` as the first line is not a fence
  line (it has `print(` before the backticks), and a triple-backtick line inside
  the body must survive.
- The stripped result is `.strip("\n")`-ed but its internal indentation is
  preserved.
- An empty body returns `""`; the caller then returns `[]` as it does for an
  empty target.

**Application.** In `normalize_row`:

```python
raw_target = _strip_code_fence(str(row[target_col] or "").strip())
```

Keep the existing `if not raw_target: return []` after the call.

**Version.** Bump `HARVESTER_VERSION` (`gemma_dataset_harvester.py` ~:679) to
`"0.9.0-live1"` and update the two literal pins:
`tests/test_remediation_r6.py:434` and `tests/test_remediation_r16.py:1076`.
No other test edits.

**Do not** change the AST slicer, the freshness verifier, the schema parser, or
the record schema. This is a normalization at the input boundary.

---

## 5. Test matrix (new file `tests/test_remediation_live1.py`)

Pin the invariant, not just the live inputs:

1. `test_fenced_python_snippet_is_stripped_and_harvestable` — ` ```python\nprint(1)\n``` `
   → one record, `full_code == "print(1)"`, `_freshness_python_ast` True.
2. `test_bare_fence_is_stripped` — bare ` ``` `.
3. `test_crlf_fence_strips_to_lf` — CRLF input, LF output, one record.
4. `test_fence_with_surrounding_blank_lines` — blank lines before/after.
5. `test_unfenced_text_is_byte_identical` — `print(1)` unchanged, hash unchanged.
6. `test_internal_triple_backticks_are_not_stripped` — code containing ``` in a
   string, no leading fence → unchanged.
7. `test_empty_fenced_block_yields_no_record` — ` ```python\n\n``` ` → `[]`.
8. `test_fenced_raw_code_file_slices_inner_function` — `is_raw_code_file=True`
   with a fenced `def f(): ...` file → the function is sliced.
9. `test_content_hash_uses_clean_code` — sha differs from the fenced text and
   equals `sha256("print(1)")` for the simple case.
10. `test_strip_helper_is_pure_and_idempotent` — stripping clean code is a no-op;
    stripping twice does not double-strip.

Use the existing test helpers/fixtures where they fit; do not copy a private
fixture into the new file if a public helper exists.

---

## 6. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/tree_audit.py --expect ".gitignore,README.md,gemma_dataset_harvester.py,qa_qc/probe_findings.py,requirements.txt,tests/conftest.py,tests/test_remediation_r14.py,tests/test_remediation_r15.py,tests/test_remediation_r6.py,tests/test_remediation_r9.py,tests/test_remediation_r16.py,tests/test_remediation_live1.py" --allow-untracked ".github/,pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
```

Expected: the suite green (609 + new), pyflakes exit 0, probes 0/13 (default
exit 1 is the expected post-fix state; sentinel exit 0), tree audit PASS.

---

## 7. Falsification

In a worktree at `12e46db`, copy `tests/test_remediation_live1.py` in and run it
against the unmodified module. **Every new test must fail** (the helper and the
stripping do not exist). Remove the worktree afterwards; never `git stash` on the
dirty tree.

---

## 8. Change set (fences)

Allowed:

- `gemma_dataset_harvester.py` — `_strip_code_fence`, the one call in
  `normalize_row`, and the `HARVESTER_VERSION` bump.
- `tests/test_remediation_live1.py` — new.
- `tests/test_remediation_r6.py` — version literal only.
- `tests/test_remediation_r16.py` — version literal only.

Forbidden: every other file. Do not touch probes, configs, docs, live notes, the
audit report, or the cycle log. Do not commit.

---

## 9. Return contract

End with this block, appended to `qa_qc/reports/LIVE-1_iter1_coder.md` and pasted
in your reply:

```
=== HANDOFF RETURN ===
TASK: LIVE-1 — fence stripping before code verification
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 12e46db
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/LIVE-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  tree-audit:       PASS exit 0 | FAIL <which check>
CRITERIA:
  C1 fenced python snippet      MET | UNMET — <evidence>
  C2 bare fence                 MET | UNMET — <evidence>
  C3 CRLF                       MET | UNMET — <evidence>
  C4 surrounding blanks         MET | UNMET — <evidence>
  C5 unfenced byte-identical    MET | UNMET — <evidence>
  C6 internal fence preserved   MET | UNMET — <evidence>
  C7 empty block -> no record   MET | UNMET — <evidence>
  C8 raw-code slicing path      MET | UNMET — <evidence>
  C9 hash on clean code         MET | UNMET — <evidence>
  C10 battery green             MET | UNMET — <evidence>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # tests/test_remediation_live1.py:<ids>
APPROACH:
  <3-6 sentences: root cause -> fix mapping>
PROBES:
  - <id> EXPECTED INFO OBSERVED <...>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Report observed values, not expected ones. `NOT RUN` needs a reason.
