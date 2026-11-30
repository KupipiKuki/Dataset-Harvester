# Auditor report - LIVE-3 (iteration 1)

TASK: LIVE-3
VERDICT: APPROVE

Base: `18b301d` (LIVE-1 closure); working HEAD `2bf7f9f` + uncommitted change set
(3 tracked modified, new test file, 2 reports). All battery items below were
re-run by the auditor firsthand, and every differential/quarantine/corpus number
in this report comes from auditor-executed scripts against the working tree, the
base module loaded read-only from `git show 18b301d:...`, and the real LIVE-2
production data on disk (`harvested_datasets/python/`).

Auditor firsthand battery: `python -m pytest tests -q` -> **631 passed, 1
skipped** (exit 0); `python -m pyflakes gemma_dataset_harvester.py tests
qa_qc/probe_findings.py` -> exit 0; `python qa_qc/probe_findings.py
--expect-fixed` -> `0/13 confirmed`, SENTINEL exit 0; `python
qa_qc/tree_audit.py --expect "...3 files..." --allow-untracked "...live3
tests + reports..."` -> **TREE AUDIT: PASS**.

## FINDINGS

1. [observation] **Root cause is eliminated at the single choke point, and the
   choke point is still single.** `grep` confirms exactly one definition and one
   call of the singular helper: def `gemma_dataset_harvester.py:1698`, call
   `:1798` in `normalize_row` - before the raw-code slicing branch (`:1802`)
   and record construction (`:1829`); the call line itself is untouched from
   LIVE-1, so all four downstream consumers (slicer, `full_code`, freshness,
   `sha256`) see the extracted text by construction. The plural
   `_strip_code_fences` (`:346`, schema-JSON reply path at `:413`) is a
   different function and correctly out of scope - no second normalization
   copy, no missed LLM-output consumer.

2. [observation] **The differential claim is true, verified independently.**
   Auditor fuzz (40,000 inputs over 14 tokens incl. fenced/unbalanced/
   whitespace/string-literal/CRLF shapes, seed 20261129, independent of
   QAQC's 20,000-input run): 4,995 inputs differ from base, **0 violations**
   of the invariant "differs only where base was a byte-identical no-op".
   Whenever rule 1 fired, new == base bit-for-bit - criterion 11 (LIVE-1
   unchanged) holds beyond the sample. The back-to-back case
   `` ```python\nprint(1)\n```\n```python\nx = 2\n``` `` returns the identical
   malformed body as base, and the auditor confirmed end-to-end that
   `check_freshness` rejects it (`SyntaxError line 2`) -> quarantined, never
   a corrupt record. The rule-order question (wrapping wins) is **spec-
   mandated, not a choice**: COMPLETION_SUBPLAN.md:330 ("no change for the
   pure-wrapping case") and criterion 11 together admit only this order -
   first-block-wins would alter rule-1 territory and break criterion 11.
   The LIVE-2 quarantine partition (499 + 2,213 = 2,712 exactly,
   live/LIVE_RUN_NOTES.md finding 1) leaves **zero room** for the back-to-
   back shape in the current roster, so OBS-A is a yield opportunity with no
   observed impact - correctly an observation, not a defect.

3. [observation] **Over-extraction on real data: bounded, disclosed, and zero
   corrupted records.** The definitive corpus check: applying the new helper
   to all 13,009 stored LIVE-2 records (`train.jsonl` + `eval.jsonl`) changes
   **exactly 2** records - both are the docstring-fence class
   (`kejian/codesearchnet-python-linelen40-full`, `Nan-Do/code-search-net-
   python`, fenced examples inside function docstrings), and **both extracted
   bodies fail to parse** -> those rows quarantine instead of harvesting a
   wrong record. 0/13,009 previously-correct records flip to different
   parseable content; 0 corpus records are non-idempotent under the new
   helper. Quarantine queue check (4,745 unique): 0 carry a wrapping pair
   (confirms the "0 wrapping" live finding), 284 now extract, **280 pass
   `normalize_row` + `check_freshness` + max_chars end-to-end** -> the
   realistic re-run recovery is ~280 unique records, not the 499 headline
   (event count with cross-pass duplication); the 499-vs-4,745 gap is
   dedup, consistent with DOC-2.

4. [observation] **Criterion 7 holds in the single-line sense only; the multi-
   line (triple-quoted) class is a real, confirmed, bounded limitation.** The
   auditor demonstrated the worst-case variant firsthand: a module with a
   flush-left fenced example in its docstring (`"""Doc.\n\n```python\n
   print(1)\n```\n"""\ndef compute...`) harvested the full module (fresh) at
   base and now harvests `full_code == "print(1)"` - fresh, valid, and
   **truncated to the example**. Line-based detection cannot satisfy the
   literal multi-line reading for a language-agnostic target, and the
   owner-adopted mechanism ("extract the first fenced block when a fence
   exists anywhere", COMPLETION_SUBPLAN.md:330) mandates exactly this rule,
   so it is not fixable without a spec change - the common corpus shape
   (indented fences inside function docstrings) produces un-parsing bodies
   that the AST gate quarantines (finding 3's two real instances), and the
   flush-left corrupt variant occurs 0 times in 13,009 records. The test
   suite pins the single-line reading only (`test_remediation_live3.py::
   test_fence_inside_string_literal_is_not_an_opener`, :206-227) and does
   not pin the multi-line limitation; the LIVE-1 audit set the precedent of
   treating the nested/whitespace classes as documented residuals (D3,
   LIVE-1_iter1_audit.md:62-76). Not a rejection basis; recorded here and
   under SUGGESTIONS for the `code_fence_policy` follow-up and the final
   report.

5. [observation] **Invariants strengthened or unchanged; no new leak vector.**
   Content hash follows the extracted code (criterion 10 pinned and auditor-
   confirmed), so prose-form and clean-form of one code map to ONE sha ->
   dedup and split ownership unify (same strengthening the LIVE-1 audit
   booked, LIVE-1_iter1_audit.md finding 3). Quarantined rows never reached
   the corpus, so the ~280 recovered records introduce no stale twins. The
   raw-code path slices the extracted text, and the fenced-file records are
   byte-equal to the clean-file records (test C9, :241-262) - no fence text
   can reach a sliced record. Whitespace-only bodies (flag (b)) are the
   already-adjudicated LIVE-1 D3(c) class: auditor re-confirmed `full_code
   == "   "` harvests, but `sha256("   ")` is constant -> at most one record
   per category. No new try/except, no silent drops beyond the mandated
   []-on-empty rule, no unbounded growth, regexes anchored (no backtracking
   hazard), LF discipline preserved (byte-identical class does not normalize
   CRLF; extracted class normalizes - per contract, pinned at C3/C5).

6. [observation] **Truthfulness is clean inside the permitted file (no
   R-11-RC1 repeat).** `HARVESTER_VERSION = "0.9.0-live3"` (:697), the
   module docstring (:187) and the version comment block (:679-681) are
   accurate in place - the live1 -> live3 skip is truthful (LIVE-2 was a
   run at live1, not a code state), and the LIVE-1 commit-gate reword
   ("this constant is consulted by NO eligibility path", :683-693) is
   untouched and still true. The block comment above the helper
   (:1655-1682) now matches the shipped two-rule behavior exactly (the
   auditor verified each documented claim against execution, including the
   docstring's idempotence parenthetical: rule-2 output provably contains no
   closer-shaped line, so re-entry is always a no-op; the pre-existing
   nested-pair counterexamples live solely in rule-1 output - OBS-D's
   "imprecise" note applies only to that inherited class). Stale
   `0.9.0-live1` references remain only in operational docs
   (`PROJECT_STATE_HANDOFF.md:12` claims it as current;
   `COMPLETION_SUBPLAN.md:118`; `LIVE_WORK_PLAN.md:61` is historical task
   prose) - explicitly out of scope under "nothing else touched" and
   already routed to DOC-2 (OBS-E upheld, not a defect of this change).

7. [observation] **Tests pin the defect class, not the probe sample.** 12
   tests map 1:1 to the 12 criteria with negative cases covering every
   must-stay-identical shape (prose-only incl. padded + hash pin, three
   unbalanced shapes + closer-only tail, same-line string-literal fences
   + surviving-fence-in-body, empty block, degenerate single `` ``` ``,
   wrapping-pair regression incl. the mandated rule-order pin at :299-305,
   purity/idempotence census over all four shapes). The independently built
   `_qa_record` byte-identity harness (mirrored from LIVE-1, not borrowed)
   keeps the identity pins from using the code under test. Both parties
   executed falsification at `18b301d` (12F/0P); the auditor's differential
   (finding 2) independently proves non-vacuity of the base-side asserts.
   Deviation D1 (contrast assertions added so base-failing holds for C5/
   C6/C7/C11) strengthens rather than weakens the suite. Gaps recorded,
   non-blocking: no multi-line-string-literal limitation pin (finding 4),
   no whitespace-body pin (inherited D3c), no end-to-end harvest-loop
   dedup/re-harvest scenario (the same gap the LIVE-1 audit accepted).

8. [observation] **Scope and craft clean.** `git status` shows exactly the
   declared files; the two test-file diffs are single-line sanctioned version
   literals (r6:434, r16:1076); no probe/config/doc edits; naming and comment
   density match the module's LIVE-1 idiom; the coder's boundary flags (a)-
   (c) and QAQC's OBS-A..F are all honest and all resolved above as
   observations. The whitespace-body, prose-tail-drop, and wrapping-wins
   decisions are documented in both the helper docstring and the tests, not
   silently taken.

## SUGGESTIONS

- Owner live step (OBS-F): re-qualify via the documented lever - the version
  bump is NOT an eligibility key; DELETE / `--recover` the `HARVESTED` rows
  that should re-attempt, then expect roughly **+280 unique recovered
  records** (auditor forecast, finding 3), not 499, and note the ~2
  codesearchnet-style rows currently in the corpus will drop to quarantine
  if their datasets re-harvest (finding 3 - truncation bodies fail the AST
  gate; acceptable, but worth one line in the re-run notes).
- Follow-up (`code_fence_policy` knob, already sketched in
  LIVE_RUN_NOTES finding 2 / LIVE-1 audit D3): (a) first-block extraction
  from rule 1 territory would close the back-to-back yield gap OBS-A;
  (b) add the finding-4 limitation pin (fence-in-docstring -> extraction
  happens; outcome bounded by freshness) so the next reader of criterion 7
  sees the documented boundary in code, not in this report;
  (c) add the D3c whitespace-body pin then too.
- DOC-2: refresh `PROJECT_STATE_HANDOFF.md:12` and `COMPLETION_SUBPLAN.md:118`
  to `0.9.0-live3` (OBS-E); do not touch the historical LIVE-1 prose in
  LIVE_WORK_PLAN.md.
- Cycle bookkeeping: mark LIVE-3 code task DONE at this APPROVE; the LIVE-3
  row in LIVE_WORK_PLAN.md:11 stays open until the live re-run is recorded.
