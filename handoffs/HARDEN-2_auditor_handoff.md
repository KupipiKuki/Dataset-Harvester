# Auditor Handoff — `HARDEN-2` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `47b52a5`
> **Recorded handoff base:** `623e017`
> **Working tree at issue:** DIRTY — module + deferral test rewrite + literal pins + evidence

---

## 1. Your role

AUDITOR — final judgment gate. No write access to source/tests/probes/config or the
candidate/release package; write only `qa_qc/reports/HARDEN-2_iter1_audit.md`.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key; this audit runs `opencode/mistral-large-4` (same Mistral Large 4 family
as the intended `mistral/mistral-large-latest`). Independence from coder/QAQC is intact.

## 2. Objective and acceptance criteria (verbatim from the handoff)

**Objective:** eliminate the `--defer-source` data-loss crash window. Order:
(1) plan read-only; (2) archive blob + provenance first; (3) rewrite views with survivors;
(4) ledger last; (5) recover a strip-before-ledger crash from the orphan provenance;
(6) a pre-strip crash is recoverable by re-running (duplicate archive allowed/additive).

1. Order is **archive + provenance → view rewrite → ledger**; the provenance line map/sha/bytes/counts are computed from the same read-only plan that produces the survivor bytes. No view byte changes before the archive is durable.
2. Crash A (after archive/provenance, before/during the view rewrite): views may still hold rows; a re-run completes the strip and records the event; no row loss; a duplicate archive is allowed and the ledger points at the completing event.
3. Crash B (after the view rewrite, before the ledger): archive/provenance exist; a re-run detects the orphan provenance and records the ledger from it; no second archive required; event recovered.
4. Normal path unchanged: exact removed raw segments (train then eval) in a fresh archive, provenance line map, ledger fields, gate drops the contributor, `deferred_sources` section, staging/quarantine/revised/state untouched, idempotent no-op.
5. `deferral_history`/re-materialization still works (new archive, prior chained).
6. `HARVESTER_VERSION` live13→live14; `SCHEMA_VERSION` stays 10; all literal pins; no assertion weakened.
7. Module CRASH WINDOW paragraph rewritten to the new order + recovery (future-hardening note removed); retirement block truthful.
8. `--help`/CLI unchanged.

## 3. Evidence

- Coder: `qa_qc/reports/HARDEN-2_iter1_coder.md` (DONE).
- QAQC: `qa_qc/reports/HARDEN-2_iter1_qa.md` (**PASS**; own 32-check probe; crash A/B;
  malformed refusal; release split 837/1; falsification 5/33 at `623e017`; judgment:
  crash-A history ACCEPT, re-defer crash-B DEFER, multiple orphans ACCEPT, crash model
  ACCEPT).
- Architect: `qa_qc/reports/HARDEN-2_iter1_orchestrator_verify.md`.
- Binding handoff: `handoffs/HARDEN-2_coder_handoff.md`; QAQC: `handoffs/HARDEN-2_qaqc_handoff.md`.

## 4. Changed files

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-2_iter1_coder.md
?? qa_qc/reports/HARDEN-2_iter1_orchestrator_verify.md
?? qa_qc/reports/HARDEN-2_iter1_qa.md
```

Module: `_plan_dataset_view_strip`, `_strip_dataset_view_rows` reuse, orphan recovery,
`_run_defer_source` reorder, CRASH WINDOW docs, live14. Test file 33 tests. Literal pins.

## 5. Review dimensions

1. **Order and durability** — is the archive/provenance durable before any view write?
   Ledger last? Does the planner produce exactly the survivor bytes and archive segments?
2. **Crash A** — re-run convergence, duplicate archive, ledger at completing event; no
   row loss. Is the un-chained orphan history acceptable?
3. **Crash B** — orphan recovery validation (schema/scope/archive present/fields), verbatim
   ledger record, no new archive, malformed refusal. Any way recovery can record defective
   evidence or a wrong dataset/category?
4. **Re-defer crash B residual** — a crash after a re-defer strip with a prior ledger leaves
   the new archive/provenance orphaned and the ledger stale; rows preserved. QAQC DEFERred
   it as future hardening. Is that material for the operator's verification register?
5. **Normal path / history** — exact bytes, line map, ledger, gate, idempotency,
   re-materialization chain.
6. **Tests/falsification** — 33 tests; 5/28 at `623e017` for the right reasons; no
   weakening; version pins honest.
7. **Docs/truthfulness** — CRASH WINDOW matches the code; retirement block truthful;
   no false canonical sentence.
8. **Residuals** — multiple orphans newest-first; crash model exceptions; historical
   `DEFER-UNVERIFIED-1_iter1_qa_probe.py` views-first expectation is pre-HARDEN-2 (not a
   regression).

## 6. Checks you may run (read-only)

```powershell
python -m pytest tests/test_defer_source.py -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per samples.

## 7. Verdict rules

REJECT only for material problems: a reachable data-loss window, recovery that can record
defective evidence, a wrong-scope recovery, non-excluded behavior drift, missing negative
coverage for the class, a false canonical sentence, or scope drift. Each REJECT needs
numbered REQUIRED-CHANGES. Do not reject for taste; record observations as SUGGESTIONS.
APPROVE means the task is done to audit standard.

## 8. Return contract

Write `qa_qc/reports/HARDEN-2_iter1_audit.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: AUDITOR;
APPROVE/REJECT; REJECT requires numbered REQUIRED-CHANGES; findings tagged
`[material]`/`[observation]` with `file:line`; header records the provider substitution).