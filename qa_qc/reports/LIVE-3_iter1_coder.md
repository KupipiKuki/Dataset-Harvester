# LIVE-3 — iter 1 — CODER report

Task row (`LIVE_WORK_PLAN.md` §LIVE-3): "Extract the **first** fenced markdown
block when prose precedes it (499 of 2,712 python quarantine events)". Live
evidence: `live/LIVE_RUN_NOTES.md` finding 1 (2026-11-30 LIVE-2 production
run): 2,712 python records quarantined — 0 still carry a wrapping fence
(LIVE-1 works), 499 contain a fenced block preceded by prose (recoverable),
2,213 have no fence at all (must stay quarantined).

Base commit: `18b301d` (LIVE-1 closure) per the task brief; working HEAD was
`2bf7f9f` (LIVE-2 commits landed on top, zero test-file changes between
`18b301d` and `2bf7f9f` — verified `git diff --stat 18b301d..2bf7f9f -- tests/`
→ empty). Tree left dirty for QAQC (no commit, no stash).

## Files changed

- `gemma_dataset_harvester.py` — (a) `_strip_code_fence` extended with the
  LIVE-3 first-fenced-block rule AFTER the unchanged LIVE-1 wrapping-pair
  rule (same function, same single `normalize_row` choke point at ~:1750 —
  no second copy of the logic; the choke-point call line itself is
  untouched); (b) block comment above the helper and the choke-point comment
  updated to name LIVE-1+LIVE-3 (comments only); (c) module docstring line
  and `HARVESTER_VERSION` comment block updated, `HARVESTER_VERSION`
  `"0.9.0-live1"` -> `"0.9.0-live3"`.
- `tests/test_remediation_live3.py` — NEW, 12 tests (the §-mandated matrix).
- `tests/test_remediation_r6.py` — line 434 version literal only:
  `"0.9.0-live1"` -> `"0.9.0-live3"`.
- `tests/test_remediation_r16.py` — line 1076 version literal only:
  `"0.9.0-live1"` -> `"0.9.0-live3"`.

Nothing else touched: the AST slicer, freshness verifier, schema parser,
record schema, configs, docs, live notes, probe file, and `categories.yaml`
are byte-identical to HEAD (tree audit: 407 tracked files, only the 3
declared files differ; 1 untracked = the new test file, allow-listed). No new
dependency. Not committed.

## Approach

Root cause: LIVE-1's wrapping-pair rule only strips when the fence opens the
FIRST non-blank line, so prose-preceded rows (499 of LIVE-2's 2,712
quarantine events) fell through byte-identical and quarantined on the backtick
SyntaxError / on prose. Fix: inside the SAME helper, after the wrapping-pair
rule fails, the split lines are scanned in order for the first
`_FENCE_OPEN_RE` match and then for the NEXT `_FENCE_CLOSE_RE` match after
it; the body between them is returned with the same `.strip("\n")` and
LF-normalization contract. No opener, or opener with no closing line, ->
byte-identical input (the 2,213 prose-only records stay quarantined). The
wrapping rule still WINS when both apply (mandated rule order), so LIVE-1
behavior is preserved by construction and pinned by regression. Extraction
still happens at the one `normalize_row` choke point BEFORE slicing /
record construction / freshness / `sha256(full_code)`, so all four surfaces
see the same clean text; the slicer and verifier needed no change. The
version bump (`0.9.0-live3`) follows the LIVE-1 bump procedure (docstring +
comment block + both sanctioned literal pins).

## Acceptance criteria -> evidence

| # | Criterion | Evidence |
|---|---|---|
| 1 | prose + fenced block -> one record, `full_code == "print(1)"`, passes freshness | `test_prose_then_fenced_python_is_extracted` — `check_freshness(rec, "python") == (True, [])` (built-in AST world per conftest) |
| 2 | prose + bare ``` fence extracted | `test_prose_then_bare_fence_is_extracted` — first bare ``` opens, next ``` closes; record equals the tagged-fence record; helper agrees |
| 3 | extracted CRLF block -> LF | `test_extracted_crlf_block_normalizes_to_lf` — `"\r" not in full_code`; helper LF/CRLF variants byte-equal; interior bare-`\r` normalizes |
| 4 | first block wins when two blocks | `test_first_block_wins_when_two_blocks` — prose before the blocks defeats the wrapping rule; first body only, prose tail + second block dropped |
| 5 | prose-only byte-identical; record shape unchanged from pre-change | `test_no_fence_prose_is_byte_identical` — helper no-op incl. padded text; `normalize_row` output equals the independently built `_qa_record` (mirrored from LIVE-1, not borrowed); hash over untouched prose |
| 6 | unbalanced fence byte-identical | `test_unbalanced_fence_is_byte_identical` — opener-only / no-closer / closer-only-tail cases all unchanged (normalize_row included); balanced contrast extracts |
| 7 | fence inside string literal never opens/closes | `test_fence_inside_string_literal_is_not_an_opener` — `print("```")`, `s = "```"`, `'"```"'` lines never match either regex; string-literal fence lines inside a block survive; real-fence contrast extracts |
| 8 | empty extracted block -> no record | `test_empty_extracted_block_yields_no_record` — `normalize_row` returns `[]`; helper returns `""` |
| 9 | raw-code-file with prose + fenced file slices the function | `test_fenced_raw_code_file_with_prose_slices_inner_function` — records byte-equal to slicing the unfenced clean file; no backticks/prose in the slice; slice is fresh |
| 10 | content hash uses extracted code | `test_content_hash_uses_extracted_code` — `sha256(full_code) == sha256("print(1)")` and `!=` hash of the full prose+text |
| 11 | pure wrapping pair regression (LIVE-1 preserved) | `test_pure_wrapping_pair_still_behaves` — tagged/bare/CRLF/padded pairs strip as in LIVE-1; wrapping rule wins over first-block (back-to-back blocks keep LIVE-1 semantics); LIVE-1 C6/C7 edges unchanged |
| 12 | helper pure and idempotent | `test_helper_is_pure_and_idempotent` — extracting twice == once for all four prose-block shapes; deterministic; clean text no-op |

Rule-order invariants pinned inside the tests: rule 1 (wrapping) wins when
both rules apply; rule 2 (first block) only after rule 1 fails; rule 3
(no pair) -> byte-identical.

## Falsification (executed)

`git worktree add "$env:TEMP\opencode\live3_falsify" 18b301d`; copied ONLY
`tests/test_remediation_live3.py` in; ran against the unmodified module with
the base conftest:

```
FAILED tests/test_remediation_live3.py::test_prose_then_fenced_python_is_extracted
FAILED tests/test_remediation_live3.py::test_prose_then_bare_fence_is_extracted
FAILED tests/test_remediation_live3.py::test_extracted_crlf_block_normalizes_to_lf
FAILED tests/test_remediation_live3.py::test_first_block_wins_when_two_blocks
FAILED tests/test_remediation_live3.py::test_no_fence_prose_is_byte_identical
FAILED tests/test_remediation_live3.py::test_unbalanced_fence_is_byte_identical
FAILED tests/test_remediation_live3.py::test_fence_inside_string_literal_is_not_an_opener
FAILED tests/test_remediation_live3.py::test_empty_extracted_block_yields_no_record
FAILED tests/test_remediation_live3.py::test_fenced_raw_code_file_with_prose_slices_inner_function
FAILED tests/test_remediation_live3.py::test_content_hash_uses_extracted_code
FAILED tests/test_remediation_live3.py::test_pure_wrapping_pair_still_behaves
FAILED tests/test_remediation_live3.py::test_helper_is_pure_and_idempotent
12 failed in 0.39s
```

**Exact counts: 12 failed, 0 passed.** Failure modes are the expected ones:
record tests fail on `full_code` still carrying the prose + fence text at
base; helper tests fail on the un-extracted body (C4: 0 slices; C8: record
survives where `[]` required). Worktree removed afterwards
(`git worktree remove --force` printed a benign "failed to delete
'.git/worktrees/live3_falsify': Permission denied" on the admin-dir cleanup —
the stale `.git/worktrees` admin dir was deleted with `Remove-Item`, then
`git worktree prune`; `git worktree list` shows only the main tree and
`git stash list` is empty). No `git stash` was used at any point.

## Verification (mandatory battery, exact observed output)

```
python -m pytest tests -q
  -> 631 passed, 1 skipped in 58.68s   (PYTEST_EXIT=0)
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
  -> (no output)   PYFLAKES_EXIT=0
python qa_qc/probe_findings.py
  -> "PROBES COMPLETE: 0/13 suspected defects confirmed."   PROBES_DEFAULT_EXIT=1
python qa_qc/probe_findings.py --expect-fixed
  -> "SENTINEL: all probes fixed (0 confirmed) - exit 0"   PROBES_SENTINEL_EXIT=0
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,
  tests/test_remediation_r6.py,tests/test_remediation_r16.py"
  --allow-untracked "tests/test_remediation_live3.py,.github/,pyproject.toml,
  handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/"
  --ignore-untracked "qwen-filesystem-mcp-reference.md"
  -> "TREE AUDIT: PASS"   TREE_AUDIT_EXIT=0
```

**Pass count arithmetic (observed, not the brief's 629):** the brief expected
"629 passed, 1 skipped". Observed **631 passed, 1 skipped**. Baseline: the
LIVE-1 closure battery was 619 passed, 1 skipped
(`qa_qc/reports/LIVE-1_iter1_coder.md` §Verification), and
`git diff --stat 18b301d..2bf7f9f -- tests/` is empty (no test files changed
between the base commit and the working HEAD). 619 + 12 new tests = 631 — the
brief's 629 expectation undercounts by 2; every pre-existing test still
passes unchanged. All 12 probes print INFO (0 confirmed), as expected.

## Deviations

- **D1 (test-file strengthenings for falsifiability):** four tests
  (C5, C6, C7, C11) carry byte-identity / LIVE-1-preserved assertions that
  would trivially PASS at the base commit (LIVE-1 already guarantees them),
  which would have broken the mandated "every new test must fail at base".
  Each was strengthened with a natural CONTRAST assertion that touches the
  new first-block path without changing the test's meaning — e.g. C6 adds
  "balancing the same shape DOES extract", C7 adds "a REAL fence line in the
  same prose position DOES extract", C11 adds "the same body preceded by
  prose lands on the IDENTICAL record". Result: 12/12 fail at base, reported
  above. No existing test weakened or deleted.
- **D2 (observed-vs-expected pass count):** 631 vs the brief's 629 — see the
  arithmetic above; no test was altered to chase the number.
- **D3 (no spec text changed):** the change set matches the fences exactly;
  the mandated rule order (wrapping wins over first-block) is implemented
  verbatim and pinned.

## Boundary decisions (documented, for the auditor)

- **Back-to-back fenced blocks** (no prose before the first): rule 1 wins ->
  the body spans first-opener..last-closer ("print(1)\n```\n```python\nx =
  2"), exactly the LIVE-1 semantics, per the mandated "wins when both apply".
  Pinned in C11. If the intended reading was "always the first block", that
  would be a spec change to rule 1 — flagged, not silently taken.
- **Prose tail after the first block** is dropped (closer search takes the
  FIRST closer after the opener, not the last) — this is what makes
  "prose\nblock\nprose tail" recoverable; pinned in C4.
- **Whitespace-only extracted bodies** (e.g. "prose\n```python\n   \n```")
  strip to "   " (truthy) per the literal `.strip("\n")` rule and would
  harvest a whitespace-only record — same LIVE-1 D3(c) class, unchanged
  behavior, flagged for the auditor.
- The first-block scan matches openers on ANY line (blank lines cannot match
  either regex, so skipping non-blank filtering is equivalent and simpler).

## Notes / risks for the auditor

- The plural `_strip_code_fences` (:345, R-1-era schema-parser JSON helper)
  is a different function with different semantics; untouched, out of scope.
- Unfenced text (incl. its `\r\n`) still passes through byte-identical — the
  2,213 prose-only LIVE-2 quarantine events and their hashes are stable
  (criterion 5 pins this).
- Split-ownership consequence (inherent, same class as LIVE-1): the
  prose+fenced form and the clean form of the same code now map to ONE
  content sha; quarantined LIVE-2 rows were never written to the corpus, so
  no stale-content migration concern. The `HARVESTER_VERSION` bump is the
  re-qualification lever per the LIVE-1 precedent; eligibility itself keys
  only on (sha, last_modified) + status (documented in the version comment
  block, untouched in its truthfulness claims).
- Version bump touched exactly the four mandated locations: docstring line,
  comment block, constant, and the two literal pins (r6:434, r16:1076).

## Unverified (asserted, not executed here)

- The live re-run yield improvement (the 499 prose-preceded records
  harvesting instead of quarantining) — owner step after APPROVE, per the
  task row's "live re-run shows the drop"; this iteration covers the code +
  regression tests, not the Hub run.

=== HANDOFF RETURN ===
TASK: LIVE-3 — Extract the first fenced markdown block when prose precedes it (499 of 2,712 python quarantine events)
ROLE: CODER
ITERATION: 1
MODE: post-closure live task (LIVE_WORK_PLAN.md §LIVE-3), coder→qaqc→auditor cycle
BASE_COMMIT: 18b301d (task brief; working HEAD 2bf7f9f, no test changes between them)
HEAD: 2bf7f9f + uncommitted changes (tree left dirty for QAQC; nothing committed, no stash)
TREE: 3 tracked modified (gemma_dataset_harvester.py, tests/test_remediation_r6.py, tests/test_remediation_r16.py) + 1 untracked (tests/test_remediation_live3.py, allow-listed); tree audit PASS
REPORT_PATH: qa_qc/reports/LIVE-3_iter1_coder.md
BATTERY: pytest 631 passed, 1 skipped (PYTEST_EXIT=0); pyflakes exit 0; probes 0/13 confirmed, default exit 1; sentinel exit 0; tree audit PASS (TREE_AUDIT_EXIT=0)
CRITERIA C1: PASS (test_prose_then_fenced_python_is_extracted; check_freshness True)
CRITERIA C2: PASS (test_prose_then_bare_fence_is_extracted)
CRITERIA C3: PASS (test_extracted_crlf_block_normalizes_to_lf; no \r in record)
CRITERIA C4: PASS (test_first_block_wins_when_two_blocks; first body only)
CRITERIA C5: PASS (test_no_fence_prose_is_byte_identical; byte-identical + pre-change record shape)
CRITERIA C6: PASS (test_unbalanced_fence_is_byte_identical)
CRITERIA C7: PASS (test_fence_inside_string_literal_is_not_an_opener)
CRITERIA C8: PASS (test_empty_extracted_block_yields_no_record; [])
CRITERIA C9: PASS (test_fenced_raw_code_file_with_prose_slices_inner_function; byte-equal to clean-file slices)
CRITERIA C10: PASS (test_content_hash_uses_extracted_code; sha256("print(1)") != full-text hash)
CRITERIA C11: PASS (test_pure_wrapping_pair_still_behaves; LIVE-1 regression + rule-order pin)
CRITERIA C12: PASS (test_helper_is_pure_and_idempotent)
FILES_CHANGED: gemma_dataset_harvester.py (helper extension + comments + version bump), tests/test_remediation_live3.py (NEW, 12 tests), tests/test_remediation_r6.py (line 434 literal only), tests/test_remediation_r16.py (line 1076 literal only)
TESTS_ADDED: 12 (all fail at 18b301d: 12 failed, 0 passed — falsification executed in a removed worktree)
APPROACH: Rule 1 (LIVE-1 wrapping pair) unchanged and still wins; rule 2 added in the SAME helper — first _FENCE_OPEN_RE line anywhere opens, the NEXT _FENCE_CLOSE_RE line closes, body returned with the LIVE-1 strip("\n")/LF contract; rule 3 — no opener or no closer -> byte-identical input. Applied at the unchanged single normalize_row choke point (call line untouched), so slicing, records, freshness, and sha256(full_code) all see the extracted text. Version bumped to 0.9.0-live3 in the four mandated locations.
PROBES: 13/13 INFO — 0/13 confirmed (qa_qc/probe_findings.py; not this task's probes, all still fixed)
DEVIATIONS: D1 four tests strengthened with contrast assertions so every test fails at base (meaning unchanged); D2 observed 631 passed vs brief's 629 (619 baseline + 12 new; brief undercounts); D3 none — change set matches the fences
RISKS: back-to-back fenced blocks keep LIVE-1 wrapping semantics (rule 1 wins per mandate; spec-change flag if "always first block" was intended); whitespace-only extracted bodies harvest a whitespace-only record (LIVE-1 D3(c) class, unchanged); prose tail after the first block is dropped by design; plural _strip_code_fences is a different function (untouched)
UNVERIFIED: live re-run yield improvement (owner step after APPROVE; Hub run not executed in this iteration)
VERDICT: READY_FOR_QAQC
