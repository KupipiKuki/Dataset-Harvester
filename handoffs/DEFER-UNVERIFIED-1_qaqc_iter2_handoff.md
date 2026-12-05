# QAQC Handoff — `DEFER-UNVERIFIED-1` (iteration 2)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `0d62c46`
> **Iteration-1 base:** `fede8b9` (iter-1 work still uncommitted)
> **Working tree at issue:** DIRTY — the iteration-1 change set plus the correction
> artifact, the iteration-2 report, and the new invariant test

---

## 1. Your role

You are **QAQC** re-verifying iteration 2. Do not modify source, tests, probes, config, or
historical evidence; write evidence scripts and your report only under `qa_qc/reports/`.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key (`Invalid API Key`), so this execution uses `opencode/glm-5.3-flash` —
the same GLM-5.3-Flash family as the intended `mistral/zai-glm-5-3-flash`. Independence
from the coder (Qwen) is intact.

## 2. Prior FAIL item (verbatim from your iteration-1 report)

> **FAIL-1** — coder report crash-window claim inverted: DEVIATIONS item 4 /
> RISKS_FOR_AUDITOR say "archive + sidecar are written BEFORE the view rewrite … crash …
> orphan archive (no data loss; a re-defer completes the event)"; probe K1 proves views
> are rewritten BEFORE the archive write, and K2 proves a crash in that window leaves rows
> stripped from the views with NO archive and NO ledger row, after which a re-defer of a
> state-row-less dataset silently no-ops ("nothing to defer", ledger row None) — the event
> is lost unless the operator re-materializes from staging.
>
> **REQUIRED CHANGE:** correct the coder report (DEVIATIONS 4 + RISKS_FOR_AUDITOR) and add
> a CRASH WINDOW paragraph to the module's DEFER-UNVERIFIED-1 block comment stating the
> true order and recovery path; acceptance = corrected text present, no "archive …
> BEFORE the view rewrite" claim remains, probe K1/K2 passes, battery green. (Recommended,
> optional: reorder archive-before-strip; re-run battery + falsification if done.)

**No-rewrite rule applied:** the iteration-1 coder report is historical evidence and was
**not edited** (per `handoffs/README.md` §8.4: never edit the old artifact; add a
correction note and a new artifact). The correction lives in
`qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md` and is repeated in the
iteration-2 report; the module comment and the new test carry the truth. Acceptance for
"no false claim remains" applies to the **new artifacts + module**, not the immutable
iteration-1 report (whose false sentence is explicitly superseded).

## 3. What the coder changed (iteration 2)

- `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_coder_correction.md` (new): true order
  (views rewritten first; archive blob/provenance/ledger after), crash consequence (rows
  out of views, no archive, no ledger; re-defer of state-row-less dataset silently
  no-ops, `rc=0`, ledger `None`), recovery (re-materialize/harvest from preserved staging
  before re-deferring), explicit supersession of iter-1 DEVIATIONS 4 / RISKS.
- Module **CRASH WINDOW** paragraph in the DEFER-UNVERIFIED-1 block comment
  (`gemma_dataset_harvester.py:8550` area) with the same truth and a future archive-first
  hardening note.
- `tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery`
  (30th test): order spies, simulated crash at the archive write, no-op trap, staging
  re-materialization and successful re-defer; docstring typo `--retired-by` ->
  `--deferred-by` fixed.
- No behavior change; writes were deliberately not reordered (future hardening).

Coder report: `qa_qc/reports/DEFER-UNVERIFIED-1_iter2_coder.md` (DONE; PRIOR_ITEMS:
FAIL-1 CLOSED). Architect verification:
`qa_qc/reports/DEFER-UNVERIFIED-1_iter2_orchestrator_verify.md`.

## 4. Battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_defer_source.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
python qa_qc/reports/DEFER-UNVERIFIED-1_firsthand.py
python qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per sample.

## 5. Firsthand requirements

1. **Correction truth** — read the correction artifact and the module CRASH WINDOW
   paragraph; confirm they match the shipped order (views before archive/provenance/
   ledger), the crash consequence, and the staging-recovery path; confirm the supersession
   is explicit.
2. **No false claim** — grep the module, the new test, the correction artifact, and the
   iteration-2 report for the old ordering claim; expect zero matches. Confirm the
   iteration-1 coder report is byte/mtime-unchanged (the correction supersedes it; do not
   edit it).
3. **Invariant test non-vacuity** — confirm the new test pins the true order via call-time
   spies, simulates the crash, proves the no-op trap, and re-materializes from staging to
   complete the event. Mutation-check it: in a temporary copy, reverse the spy/order
   expectation (or patch the order) and confirm the test fails; do not modify the repo.
4. **Behavior unchanged** — the only code change since iteration 1 is the comment + test;
   re-run the 30 deferral tests, the QA probe (47/47), the firsthand script, and confirm
   the lever still archives/ledgers/gates as in iteration 1.
5. **Battery/falsification** — full suite, release split, 30 tests, pyflakes, help,
   probe; falsification at `941b520` with only the new test file: whole file 29 failed /
   1 passed (bare-audit guard), new test fails alone for the right reason; CR=0.
6. **PRIOR_ITEMS** — rule FAIL-1 CLOSED only if the correction is truthful, the module
   matches, the test is non-vacuous, and the battery is green.

## 6. Judgment items

- Documentation-only fix vs archive-first reorder: the architect accepted the documented
  shipped order + invariant test, with reordering as a future hardening task. Concur or
  dissent; a dissent must be a material, acceptance-testable finding.
- The invariant test intentionally polices the shipped order; a future reorder must
  re-pin it. Is that acceptable?
- The iter-1 coder report retains the false sentence as historical evidence; the
  correction artifact supersedes it. Is the supersession clear enough for an operator?

## 7. Verdict rules

FAIL if the correction is inaccurate, the module comment contradicts the code, the new
test is vacuous, a battery item fails (allowing the documented r14 flake only when the
isolated speed check and the rest of the suite are green), a test was weakened, scope
drifted, EOL is broken, or a fence/historical artifact was touched. PASS only when all of
the above are clean.

## 8. Return contract (iteration ≥ 2)

Write `qa_qc/reports/DEFER-UNVERIFIED-1_iter2_qa.md` (handoffs/README §7.6 order) and end
both it and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE:
QAQC; PASS/FAIL; include `PRIOR_ITEMS: FAIL-1 CLOSED | OPEN | PARTIAL — evidence`; FAIL
requires numbered failures with evidence and an acceptance-testable required change;
include the r14 samples and the release-gate split; header records the provider
substitution).