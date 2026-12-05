# Auditor Handoff — `SRC-RETIRE-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 4, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `8bb744c`
> **Recorded handoff base:** `3509e73` (docs-only delta)
> **Working tree at issue:** DIRTY — task change set only (list in §4). Workflow and
> handoff commits after `8bb744c` are not part of the task; use `git status --porcelain`
> and `git diff HEAD --stat` for scope, not `git diff 8bb744c` alone.

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate. QAQC has already verified the
battery and every acceptance criterion mechanically. You have no write access to source,
tests, probes, or config; you may write only
`qa_qc/reports/SRC-RETIRE-1_iter1_audit.md`. Read the code yourself and judge.

## 2. Objective and acceptance criteria (verbatim from the handoff)

**Objective:** add an operator CLI lever `--retire-source` that removes one dataset's
contribution from the exported corpus and records the exclusion as evidence.

1. `python gemma_dataset_harvester.py --config <cfg> --category <cat> --retire-source <dataset_id> --retire-note "<rationale>" --retired-by "<identity>"` removes every row of `(dataset_id, category)` from the category's `train.jsonl` and `eval.jsonl` views under `harvester.output_dir`, writing atomically (temp file + rename) and preserving every other row byte-for-byte (line-ending discipline included).
2. The retirement is recorded in the state DB as a new `retired_sources` ledger (dataset, category, revision at retirement, rows removed per view, retired_by, note, retired_at UTC) — including a state-schema migration with a version bump, or a documented additive-table decision if the existing machinery supports it; the migration must be safe against both an existing DB and a fresh one.
3. A subsequent `--export-check` no longer counts the retired dataset as a contributor (no view rows → no contributor entry), and the export report/manifest surfaces the retirement (e.g. a `retired_sources` section) so the promotion decision sees the exclusion with its rationale.
4. The lever is idempotent: retiring an already-retired dataset succeeds as a no-op (0 rows removed) without corrupting the ledger.
5. Staging behavior: the dataset's staging files are **not** deleted (mirrors `--recover`'s preserve-staging discipline); retirement removes only the exported rows and records evidence. The quarantine view is untouched.
6. The lever refuses to run concurrently with a harvest (reuse the run-lock discipline, lock name distinct per action), and exits after the retirement — composable with nothing else, like `--recover`.

**Ruling context:** the promotion review excluded 9 unvalidatable sources (8 upstream
train-split removals + 1 model rejection, 532 legacy rows). The lever executes the
exclusion on the frozen candidate; the ruling order is retire → check → promote.

## 3. Evidence artifacts (read all)

- Coder report: `qa_qc/reports/SRC-RETIRE-1_iter1_coder.md` (verdict DONE).
- QAQC report: `qa_qc/reports/SRC-RETIRE-1_iter1_qa.md` (verdict **PASS**; 25/25 independent checks; falsification 13 failed at `8bb744c`; release-gate split 767 passed / 1 skipped / 1 deselected).
- QAQC evidence scripts: `qa_qc/reports/SRC-RETIRE-1_iter1_qa_verify.py`, `..._qa_eol_audit.py`.
- Coder fixture probe: `qa_qc/reports/SRC-RETIRE-1_fixture_probe.py`.
- Architect verification: `qa_qc/reports/SRC-RETIRE-1_iter1_orchestrator_verify.md`.
- Binding handoff: `handoffs/SRC-RETIRE-1_coder_handoff.md`; QAQC handoff: `handoffs/SRC-RETIRE-1_qaqc_handoff.md`.

**Provider substitution (recorded):** the configured `mistral` integration rejects its
key; this audit runs as `opencode/mistral-large-4` — the same Mistral Large 4 family as
the intended `mistral/mistral-large-latest`. Independence from coder (Qwen) and QAQC
(GLM) is intact. Note it in your report header.

## 4. Changed files (task only)

Working-tree change set (`git status --porcelain`):

```
 M gemma_dataset_harvester.py
 M tests/test_remediation_near2.py
 M tests/test_remediation_r13.py
 M tests/test_remediation_r15.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? tests/test_retire_source.py
?? qa_qc/reports/SRC-RETIRE-1_fixture_probe.py
?? qa_qc/reports/SRC-RETIRE-1_iter1_coder.md
?? qa_qc/reports/SRC-RETIRE-1_iter1_orchestrator_verify.md
?? qa_qc/reports/SRC-RETIRE-1_iter1_qa.md
?? qa_qc/reports/SRC-RETIRE-1_iter1_qa_eol_audit.py
?? qa_qc/reports/SRC-RETIRE-1_iter1_qa_verify.py
```

`gemma_dataset_harvester.py` +484/−13: module/schema docstrings, `SCHEMA_VERSION` 8→9,
`HARVESTER_VERSION` live9→live10, `retired_sources` table + `set/get/list` methods,
`_retire_strip_view_rows` + `_run_retire_source`, report section + console line, CLI
flags + dispatch. The five pin files move only version/schema literals and extend the
exact migrated-table set. Probes and configs are untouched; production tree mtimes are
unchanged.

## 5. QAQC dispositions to review

QAQC ruled ACCEPT on all judgment items, with two carried as nits:

- **Compaction re-materialization** — ACCEPT-DEFER: a later harvest's compaction can
  rebuild views from preserved staging; the documented order is retire→check→promote and
  the `retired_sources` report section is the cross-check. Hardening `_compact_category`
  to consult the ledger is a policy choice outside this handoff's criteria.
- **Second byte-verbatim write path** — ACCEPT: criterion 1's byte-for-byte requirement
  rules out the re-serializing/normalizing existing writers; the atomic discipline is
  the same.
- **Per-file atomicity** — ACCEPT: each view is replaced atomically; a crash between the
  two views leaves the operation convergent on re-run (rows already gone are 0-row).
- **Silent combined-flag precedence** — ACCEPT: `--retire-source` exits after itself,
  matching `--recover` + `--export-check` today.
- **Lock release on DB-open failure** — ACCEPT as pre-existing shape (nit).
- **Revision evidence** — ACCEPT: state-row revision preferred, view-row fallback.

## 6. Review dimensions (weigh in this order)

1. **Root cause vs symptom.** Is "remove the dataset's rows from the materialized views"
   the correct mechanism for an exclusion, given the gate groups contributors only from
   the views? Does the ledger + report make the exclusion evidence-grade, or can a
   promotion reader mistake the dataset for simply absent?
2. **Data-integrity invariants.** Byte-for-byte survivor preservation, all-revision
   removal, emptied-not-deleted views, staging/sidecar/quarantine preservation,
   idempotent convergence, additive migration safety, atomic writes. Does anything
   weaken leak-free splits, provenance, freshness, or idempotent re-harvest?
3. **Compaction boundary.** The lever is not durable across a later harvest: staging is
   preserved by criterion 5, so compaction can re-materialize the rows, and the gate
   would then count the dataset again (while the ledger section still lists it). Is this
   acceptable for the ruling's retire→check→promote order on a frozen candidate, or a
   material invariant gap that must be closed in this task?
4. **New risk surface.** The raw-byte splitter (CR/LF/CRLF, blank/torn/undecodable lines,
   unterminated tails, U+2028), matching key parity with the gate, `.tmp` collision,
   crash windows, lock acquisition/release, schema migration on fresh and existing DBs,
   sqlite behavior, unbounded ledger growth.
5. **Test adequacy.** Do the 13 tests pin the invariant rather than the fixture? Are the
   negative/crash-window cases covered? Is the pre-fix falsification proof sound? Are
   the pin-file edits honest (no weakened assertions)?
6. **Craft.** Naming, comments matching behavior, dead code, style consistent with the
   module; truthful docstrings (the repo has rejected false canonical sentences before).

## 7. Checks you may run (read-only; no edits outside your report)

```powershell
python -m pytest tests/test_retire_source.py -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pyflakes gemma_dataset_harvester.py
git status --porcelain
git diff HEAD --stat
git diff 8bb744c -- gemma_dataset_harvester.py tests/
```

The r14 `parallel_speed` test is a known machine-load flake (it failed on the unmodified
baseline in this session); judge it per samples, not one wall-clock run.

## 8. Verdict rules

- **REJECT** only for material problems: root-cause gap, invariant weakening, incoherence
  that will cost later work, a migration/atomicity defect, missing negative coverage for
  the fixed class, or a false canonical sentence. Each REJECT needs numbered
  REQUIRED-CHANGES the coder can execute unambiguously.
- Do not reject for taste; record non-blocking observations as SUGGESTIONS.
- **APPROVE** means the task is done to audit standard and may be committed.

## 9. Return contract

Write `qa_qc/reports/SRC-RETIRE-1_iter1_audit.md` using the section order in
`handoffs/README.md` §7.6, and end both the file and your chat reply with the identical
`=== HANDOFF RETURN ===` block (ROLE: AUDITOR; verdict `APPROVE` / `REJECT`). Tag findings
`[material]` / `[observation]` with `file:line`. Do not modify anything except your
report.