# LIVE-1 — iter 1 — CODER report

Task row (`LIVE_WORK_PLAN.md` §LIVE-1): "Strip one wrapping markdown code fence
before AST/exec verification and record construction." Live evidence:
`live/LIVE_RUN_NOTES.md` finding 2 (130 quarantined, 103 from
`flytech/python-codes-25k`, all `SyntaxError: invalid syntax (<unknown>, line 1)`,
dataset ended `HARVESTED_EMPTY`).

Base commit: `12e46db` (R-16 closure). HEAD at return: `555ef7e`. Tree left dirty
for QAQC (no commit, no stash).

## Files changed

- `gemma_dataset_harvester.py` — (a) new pure module-level helper
  `_strip_code_fence(text: str) -> str` + the two compiled regexes
  (`_FENCE_OPEN_RE`, `_FENCE_CLOSE_RE`) and the R-10 tokenizer-mirroring line
  split `_ROW_LINE_SPLIT_RE`, placed immediately before `normalize_row`;
  (b) the single choke-point call
  `raw_target = _strip_code_fence(str(row[target_col] or "").strip())`
  (was `raw_target = str(row[target_col] or "").strip()`), with the existing
  `if not raw_target: return []` kept after it; (c) `HARVESTER_VERSION`
  `"0.9.0-r16"` -> `"0.9.0-live1"` (comment updated in place).
- `tests/test_remediation_live1.py` — NEW, 10 tests (§5 matrix of the handoff).
- `tests/test_remediation_r6.py` — line 434 version literal only:
  `"0.9.0-r16"` -> `"0.9.0-live1"`.
- `tests/test_remediation_r16.py` — line 1076 version literal only:
  `"0.9.0-r16"` -> `"0.9.0-live1"`.

Nothing else touched: the AST slicer, freshness verifier, schema parser, record
schema, configs, docs, live notes, audit report, and `qa_qc/probe_findings.py`
are byte-identical to HEAD (tree-audit byte-identity check: 389 tracked files,
only the 3 declared modified files differ). No new dependency. Not committed.

## Approach

Root cause: instruction-style rows carry a wrapping markdown fence in the target
column; `normalize_row` fed that raw text both to the record's `full_code` and
(via the record) to the `python_ast` freshness check, whose `ast.parse` raised
`SyntaxError` on the opening backticks, so every fenced record quarantined and
the dataset dead-lettered `HARVESTED_EMPTY`. Fix: one pure helper,
`_strip_code_fence`, removes exactly one leading/trailing fence pair (open regex
`^\s*```[A-Za-z0-9_+.#-]*\s*$`, close regex `^\s*```\s*$`, blank lines outside
the pair ignored), returns the input byte-identical when no pair is found,
normalizes `\r\n`/`\r` -> `\n` only in a stripped result, `.strip("\n")`s the
body (internal indentation preserved), and returns `""` for an empty body. The
helper is applied at the single `normalize_row` choke point BEFORE both the
`is_raw_code_file` slicing path and record construction, so sliced records, the
stored `full_code`, the freshness check, and `sha256(full_code)` (split
ownership / dedup / presence) all see the same clean text; the verifier and
slicer needed no change. The version bump doubles as the documented
re-qualification lever for the `HARVESTED_EMPTY` state rows (per the plan's
live re-run section).

## Acceptance criteria -> evidence

| # | Criterion | Evidence |
|---|---|---|
| 1 | fenced ` ```python\nprint(1)\n``` ` -> one record, `full_code == "print(1)"`, passes the `python_ast_exec` freshness check | `test_fenced_python_snippet_is_stripped_and_harvestable` — record equals the pre-change record shape, `check_freshness(rec, "python") == (True, [])` (the `python_ast_exec` config spelling maps to the `python_ast` strategy; built-in world pinned by conftest) |
| 2 | bare ` ```\nprint(1)\n``` ` identical | `test_bare_fence_is_stripped` — same record, helper agrees |
| 3 | CRLF fences strip to LF | `test_crlf_fence_strips_to_lf` — one record, `"\r" not in full_code`, helper output byte-equal to the LF-fenced result; interior bare-`\r` also normalizes |
| 4 | surrounding blank lines strip | `test_fence_with_surrounding_blank_lines` — outside-pair blanks ignored, inside-pair blanks removed by the `.strip("\n")` rule, internal indentation preserved |
| 5 | unfenced `print(1)` byte-identical (hash unchanged) | `test_unfenced_text_is_byte_identical` — record equals the independently constructed pre-LIVE-1 record; `_content_sha256(full_code) == sha256("print(1)")`; whitespace-padded unfenced body returned byte-identical by the helper |
| 6 | internal ``` not over-stripped | `test_internal_triple_backticks_are_not_stripped` — `print("```")` first line => byte-identical (trailing fence alone never strips); triple-backtick line inside a fenced body survives |
| 7 | empty fenced block -> `[]` | `test_empty_fenced_block_yields_no_record` — `normalize_row` returns `[]`; helper returns `""`; open-tag-only `"```python"` stays byte-identical |
| 8 | `is_raw_code_file=True` + fenced full file slices the inner function | `test_fenced_raw_code_file_slices_inner_function` — records byte-equal to slicing the unfenced clean file; no backticks in the slice; slice is fresh |
| 9 | content hash computed on stripped code | `test_content_hash_uses_clean_code` — `sha256(full_code) == sha256("print(1)")` and `!=` sha of the fenced text; raw-file path hashes the fence-free slice |
| 10 | full battery green; new tests fail at `12e46db` | Battery: 619 passed + 1 skipped, pyflakes exit 0, probes 0/13 (default exit 1), sentinel exit 0, tree audit PASS. Falsification: 10/10 new tests FAILED at `12e46db`, 0 passed |

## Falsification (executed)

`git worktree add "$env:TEMP\opencode\live1_falsify" 12e46db`; copied
`tests/test_remediation_live1.py` in; ran against the unmodified module with the
base conftest:

```
FAILED ...test_fenced_python_snippet_is_stripped_and_harvestable
FAILED ...test_bare_fence_is_stripped
FAILED ...test_crlf_fence_strips_to_lf
FAILED ...test_fence_with_surrounding_blank_lines
FAILED ...test_unfenced_text_is_byte_identical
FAILED ...test_internal_triple_backticks_are_not_stripped
FAILED ...test_empty_fenced_block_yields_no_record
FAILED ...test_fenced_raw_code_file_slices_inner_function
FAILED ...test_content_hash_uses_clean_code
FAILED ...test_strip_helper_is_pure_and_idempotent
10 failed in 0.61s
```

**Exact counts: 10 failed, 0 passed.** Record-level tests fail on assertion (the
fence survives in `full_code` at base); helper-level tests fail with
`AttributeError: module 'gemma_dataset_harvester' has no attribute
'_strip_code_fence'`. Worktree removed afterwards (`git worktree remove --force`
+ stale `.git/worktrees/live1_falsify` admin dir deleted after a Windows
file-handle denial; `git worktree list` shows only the main tree). No
`git stash` was used at any point.

## Verification (mandatory battery, exact observed output)

```
python -m pytest tests -q
  -> 619 passed, 1 skipped in 59.15s   (PYTEST_EXIT=0; baseline pre-change: 609 passed, 1 skipped)
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
  -> (no output)   PYFLAKES_EXIT=0
python qa_qc/probe_findings.py
  -> "PROBES COMPLETE: 0/13 suspected defects confirmed."   PROBES_DEFAULT_EXIT=1
python qa_qc/probe_findings.py --expect-fixed
  -> "SENTINEL: all probes fixed (0 confirmed) - exit 0"   PROBES_SENTINEL_EXIT=0
python qa_qc/tree_audit.py --expect <corrected list> ... (see Deviation D2)
  -> "TREE AUDIT: PASS"   TREE_AUDIT_EXIT=0
```

The 13 probe assertions are untouched (byte-identity PASS covers
`qa_qc/probe_findings.py`); all probes print INFO post-fix, as expected.

## Deviations

- **D1 (none in code):** the change set matches §8 exactly; no drive-by edits.
- **D2 (tree-audit invocation):** the handoff §6 battery line passes
  `--expect ".gitignore,README.md,gemma_dataset_harvester.py,qa_qc/probe_findings.py,
  requirements.txt,tests/conftest.py,tests/test_remediation_r14.py,
  tests/test_remediation_r15.py,tests/test_remediation_r6.py,
  tests/test_remediation_r9.py,tests/test_remediation_r16.py,
  tests/test_remediation_live1.py"`. `qa_qc/tree_audit.py` documents `--expect`
  as "tracked files the task is allowed to modify" and FAILS when a listed file
  is NOT modified vs HEAD. Run literally, it fails:
  `FAIL scope: expected modification absent: .gitignore, README.md,
  qa_qc/probe_findings.py, requirements.txt, tests/conftest.py,
  tests/test_remediation_live1.py, tests/test_remediation_r14.py,
  tests/test_remediation_r15.py, tests/test_remediation_r9.py` +
  `FAIL byte-identity: declared file is not actually modified: <same 9>` +
  `UNTRACKED-NOT-ALLOWED tests/test_remediation_live1.py` — i.e. it demands I
  modify nine files that the SAME handoff's §8 fences forbid ("Forbidden: every
  other file", "Do not touch qa_qc/probe_findings.py"), and demands the brand-new
  test file be a tracked modification before any commit. The list is a stale copy
  of R-16's audit invocation (R-16 genuinely touched those files). I ran the
  literal command (FAIL, output above), then re-ran with the invocation that
  encodes §8's own fences: `--expect "gemma_dataset_harvester.py,
  tests/test_remediation_r6.py,tests/test_remediation_r16.py"
  --allow-untracked "tests/test_remediation_live1.py,.github/,pyproject.toml,
  handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/"
  --ignore-untracked "qwen-filesystem-mcp-reference.md"` -> PASS exit 0.
  QAQC should use the corrected invocation (or the orchestrator should fix the
  handoff line). No repo file was modified to accommodate this.
- **D3 (documented boundary decisions, no spec text changed):** (a) input whose
  ONLY non-blank line is a bare ``` matches both fence regexes and is treated as
  an empty fenced block -> `""` (no record) rather than quarantining on the raw
  backticks; a one-line `"```python"` (open-tag only) is NOT a pair and stays
  byte-identical. (b) A fence pair is anchored at the FIRST non-blank / LAST
  non-blank line per the brief's "ignoring blank lines before the opening and
  after the closing" — NOT CommonMark's next-fence semantics; a fence line
  inside the body therefore survives (criterion 6), and a text that merely ENDS
  with a bare fence but does not OPEN with one is never stripped.
  (c) Whitespace-only fence bodies (e.g. `"```python\n   \n```"`) strip to
  `"   "` (truthy) per the literal `.strip("\n")` rule — they would harvest a
  whitespace-only record rather than dropping; flagging for the auditor in case
  the intended reading was `.strip()`-to-empty.

## Notes / risks for the auditor

- Name proximity: the module already had `_strip_code_fences` (plural, :344) —
  the R-1-era schema-parser helper that strips a fence around an LLM's JSON
  payload. The new `_strip_code_fence` (singular, :1665 area) is a different
  function with different semantics (one wrapping pair around CODE; byte-identical
  no-pass-through guarantee; CRLF normalization only on strip). The handoff
  mandates the singular name; the plural helper is schema-parser surface and is
  out of scope. Worth a glance so the two are never conflated.
- The helper normalizes line endings ONLY in a stripped result; unfenced text
  (including its `\r\n`) passes through untouched, so pre-LIVE-1 unfenced records
  and their hashes are byte-stable (criterion 5 pins this).
- Nested-fence inputs (a fenced body that itself opens and closes with a fence)
  strip one pair per call by design; `test_strip_helper_is_pure_and_idempotent`
  pins idempotence for the unfenced-result cases, not for the nested case (where
  a second call would legitimately strip the inner pair). Documented in the
  helper docstring.
- Split-ownership consequence (inherent to the fix, per criterion 9): fenced and
  unfenced forms of the same code now map to ONE content sha instead of two, and
  previously quarantined fenced records were never written to the corpus, so no
  stale-content migration concern. The `HARVESTER_VERSION` bump
  (`0.9.0-live1`) is the re-qualification lever for the `HARVESTED_EMPTY`
  `flytech/python-codes-25k` row per the plan's live re-run section (owner step,
  post-APPROVE).

## Unverified (asserted, not executed here)

- The live re-run yield improvement (`flytech/python-codes-25k` records instead
  of `HARVESTED_EMPTY`) — owner step after APPROVE (`LIVE_WORK_PLAN.md` §LIVE-1
  "Live re-run"); this iteration covers the regression tests, not the Hub run.

## Auditor commit-gate comment fix

Auditor verdict: **APPROVE** with one commit-gate directive — a
documentation-only fix in `gemma_dataset_harvester.py` (two comments contradicted
the shipped code, R-11-RC1 truthfulness class). Applied in the same iteration-1
working tree; **no code, string literal, test, probe, config, or other file
changed** (the only non-comment bytes in the two edited hunks are pre-existing
iteration-1 changes already verified above; `HARVESTER_VERSION = "0.9.0-live1"`
is byte-identical before and after).

### Edit 1 — module docstring (was :186-187)

Falsified `HARVESTER_VERSION is 0.9.0-r16` replaced with the shipped value:

```diff
@@ -185,5 +185,6 @@
   summary gains per-category max_chars + freshness_strategy scalars
   (the G4 passthrough-visibility closure). HARVESTER_VERSION is
-  0.9.0-r16 (the twice-deferred bump, landed with its r6 pin move).
+  0.9.0-live1 (LIVE-1 fence stripping; the R-16 bump landed with its
+  r6 pin move).
 """
```

### Edit 2 — `HARVESTER_VERSION` comment block (was :673-681)

The false claim "the version bump is also the documented re-qualification lever
for the HARVESTED_EMPTY live rows" removed and replaced with the truthful
eligibility facts (verified against the code before writing:
`needs_harvest()` :1009-1043 keys only on `(sha, last_modified)` + status and
never reads `HARVESTER_VERSION`; the constant appears only in the run/revise
manifest writes; `HARVESTED` ∈ `TERMINAL_STATUSES` :635-642;
`HARVESTED_EMPTY` ∈ count-capped `ZERO_YIELD_STATUSES` :644,
`MAX_ZERO_YIELD_ATTEMPTS = 3`; `--recover` deletes the row so `needs_harvest`
returns True via the row-is-None branch — :5400, :5423-5434):

```diff
@@ -674,8 +675,22 @@
 # remediation task that changes observable behavior. R-16 -> "0.9.0-r16"
 # (the twice-deferred bump, r10-era -> r13-era -> now, landed together
-# with the r6:434 literal-pin move it was waiting on). Still
+# with the r6:434 literal-pin move it was waiting on). LIVE-1 ->
+# "0.9.0-live1" (fence stripping at the normalize_row input boundary).
+#
+# Re-qualification truthfulness (LIVE-1 auditor commit-gate): this
+# constant is consulted by NO eligibility path — needs_harvest() keys
+# only on (sha, last_modified) + status; HARVESTER_VERSION appears only
+# in the run/revise manifest writes. A version bump therefore
+# re-qualifies nothing by itself:
+#   - HARVESTED rows are version-stable (TERMINAL_STATUSES) and need the
+#     documented --recover / DELETE-row owner step (live smoke:
+#     iamtarun/python_code_instructions_18k_alpaca,
+#     jtatman/python-code-dataset-500k).
+#   - HARVESTED_EMPTY is COUNT-CAPPED (ZERO_YIELD_STATUSES) and already
+#     re-eligible by construction (live smoke: flytech/python-codes-25k).
+# Still
 # deliberately NOT a package version: pyproject owns packaging
 # metadata; this marker names the code state that produced a corpus.
-HARVESTER_VERSION = "0.9.0-r16"
+HARVESTER_VERSION = "0.9.0-live1"
```

(The `-/+HARVESTER_VERSION` lines are the pre-existing iteration-1 bump shown
for hunk context; the constant's value was not touched by this follow-up. The
R-9 opening, R-16 history, LIVE-1 description, and the "deliberately NOT a
package version" sentence are all preserved.)

### Verification (post-fix, exact observed output)

```
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
  -> (no output)   PYFLAKES_EXIT=0
python -m pytest tests -q
  -> 619 passed, 1 skipped in 63.39s   PYTEST_EXIT=0
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,
  tests/test_remediation_r16.py" --allow-untracked "tests/test_remediation_live1.py,.github/,
  pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/"
  --ignore-untracked "qwen-filesystem-mcp-reference.md"
  -> TREE AUDIT: PASS   TREE_AUDIT_EXIT=0
```

### Out-of-fence housekeeping (disclosed)

The first post-fix tree-audit run FAILED on `eol: CR=1
qa_qc/reports/LIVE-1_iter1_audit.md` — a stray CRLF in the final line of the
AUDITOR's own report file (written after the iteration-1 battery run; the other
120 newlines in it are LF). The EOL gate scans every untracked file, so the
stray byte blocked the commit gate for a reason unrelated to the code change. I
normalized that single `\r\n` -> `\n` (7805 -> 7804 bytes; zero content
characters touched) and re-ran: PASS. Flagged here because the file is outside
this task's declared fences; its content is the auditor's, unchanged.

### No-other-change confirmation

- The two edits above are the ONLY modifications made to
  `gemma_dataset_harvester.py` since the iteration-1 battery run; both
  oldString/newString pairs differ exclusively in comment/docstring text.
- `git status` at return: the same 3 modified tracked files as iteration 1
  (`gemma_dataset_harvester.py`, `tests/test_remediation_r6.py`,
  `tests/test_remediation_r16.py`); new untracked files are QAQC/auditor
  reports and logs under `qa_qc/reports/` (allow-listed) plus
  `tests/test_remediation_live1.py`. No test, probe, config, doc, or live-notes
  file modified. Nothing committed.
- The full diff vs HEAD for `gemma_dataset_harvester.py` contains exactly four
  hunks: the two comment fixes above + the unchanged iteration-1 hunks (fence
  helper + choke point).

