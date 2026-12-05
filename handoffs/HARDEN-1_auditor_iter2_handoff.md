# Auditor Handoff — `HARDEN-1` (iteration 2)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `310788b`
> **Iteration-1 base:** `6e038eb` (iter1 work still uncommitted)
> **Working tree at issue:** DIRTY — iter1 code + iter2 doc/comment reconciliation

---

## 1. Your role

AUDITOR re-reviewing iteration 2. No write access to source/tests/probes/config or the
candidate/release package; write only `qa_qc/reports/HARDEN-1_iter2_audit.md`.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key; this audit runs `opencode/mistral-large-4` (same Mistral Large 4 family
as the intended `mistral/mistral-large-latest`). Independence from coder/QAQC is intact.

## 2. Prior REJECT (your iteration-1 findings)

> **F1 [material]** `gemma_dataset_harvester.py:8338-8345` — present-tense canonical
> sentence "a LATER harvest's compaction ... would re-materialize the retired dataset's
> rows; the lever is therefore executed AFTER the final harvest of the release line" is
> FALSE since live13 (compaction filters retired `(dataset, category)` rows at `:4042-4043`)
> and contradicts the new `_compact_category` docstring / changelog in the same module.
>
> **F2 [material]** `gemma_dataset_harvester.py:8583-8585` — "When rows come back (a future
> compaction) ..." attributes re-materialization to a future compaction; for a ledgered row
> that path no longer exists (crash-window recovery where no ledger row was written remains
> valid).
>
> **F3 [material]** `gemma_dataset_harvester.py:1771, :1902` — "e.g. after a later
> harvest/compaction re-materialized them" examples can no longer occur for ledgered rows.
>
> **Required change:** comment/docstring-only reconciliation ... state that a later
> harvest/revise compaction can no longer re-materialize ledgered rows; retire->check->
> promote ordering no longer required for durability; crash-window/manual re-materialization
> remain the only re-appearance paths. Acceptance: no present-tense compaction-re-
> materializes-ledgered-row claim remains (changelog excepted); corrected text cites
> `:4042-4043`; `--help` byte-identical; release split green; durability 9/9; falsification
> 8/9 at `6e038eb`; pyflakes 0; CR=0.

Suggestion 9 (test comment) and the same-class test comments
(`tests/test_retire_source.py:313`, `tests/test_exclusion_durability.py:512`) were folded
in at the architect's request.

## 3. What changed

- Module: retirement block, deferral block, `set_retired_source` and `set_deferred_source`
  docstrings — each states the live13 filter at `:4042-4043`, the true re-appearance paths,
  and the retire→check→promote durability note.
- Tests: `tests/test_defer_source.py` docstring + comment, `tests/test_retire_source.py:313`
  docstring, `tests/test_exclusion_durability.py:512` comment — prose only, no assertions.
- No executable/CLI/version/schema change (still live13); iter1 coder/QA/auditor reports
  untouched.

Evidence:
- Coder iter2: `qa_qc/reports/HARDEN-1_iter2_coder.md` (F1/F2/F3 CLOSED).
- QAQC iter2: `qa_qc/reports/HARDEN-1_iter2_qa.md` (**PASS**; four module blocks + three
  test locations read; no false claim; doc-only; release split 834/1; 9/9; falsification
  8/9; `--help` byte-identical; EOL).
- Architect iter2: `qa_qc/reports/HARDEN-1_iter2_orchestrator_verify.md`.
- Iter1 reports: `HARDEN-1_iter1_{coder,qa,audit,orchestrator_verify}.md` (untouched).

## 4. Review dimensions

1. **Truthfulness** — do the four module blocks and three test comments now state the
   live13 behavior exactly? Cite `:4042-4043`; no present-tense re-materialization claim;
   the "future compaction … now filters" test sentence is accurate.
2. **Doc-only** — no executable/CLI/schema/version change; iter2 module hunks are prose;
   the only executable changes are iter1's version constant + filter; no assertions
   weakened.
3. **Completeness** — are there other same-class false sentences outside the corrected
   set? Grep the module/tests and review in context (accurate "filters" phrasing is not a
   violation).
4. **Evidence integrity** — iter1 reports byte/mtime-unchanged; candidate/release package
   untouched; battery/falsification unchanged.
5. **Residual nits** — the QAQC note that the coder report §4.1 "zero `:NNNN` hits" is stale
   wording (4 new citations exist); iter1 report line references shifted +2 below the
   deferral block. Are these material?

## 5. Checks you may run (read-only)

```powershell
python -m pytest tests/test_exclusion_durability.py -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per samples.

## 6. Verdict rules

APPROVE if the corrected text is truthful, the changes are doc-only, no false same-class
sentence remains, and the evidence is intact. REJECT only for a material remaining false
canonical sentence or a scope/test integrity breach; list numbered REQUIRED-CHANGES.
Non-blocking report nits → SUGGESTIONS.

## 7. Return contract (iteration ≥ 2)

Write `qa_qc/reports/HARDEN-1_iter2_audit.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: AUDITOR;
APPROVE/REJECT; `PRIOR_ITEMS: F1/F2/F3 CLOSED | OPEN | PARTIAL — evidence`; findings tagged
`[material]`/`[observation]` with `file:line`; header records the provider substitution).