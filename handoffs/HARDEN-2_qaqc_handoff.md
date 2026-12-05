# QAQC Handoff — `HARDEN-2` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `0c42e8f`
> **Recorded handoff base:** `623e017`
> **Working tree at issue:** DIRTY — module + deferral test rewrite + literal pins + evidence

---

## 1. Your role

QAQC: independent verifier, different model family from the coder. Do not modify source,
tests, probes, config, or the candidate/release package; write evidence scripts and your
report only under `qa_qc/reports/`.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key; this execution uses `opencode/glm-5.3-flash` (same GLM-5.3-Flash family
as the intended `mistral/zai-glm-5-3-flash`). Independence from the coder (Qwen) is intact.

## 2. Objective and acceptance criteria (verbatim from the handoff)

**Objective:** eliminate the `--defer-source` data-loss crash window. New order:
(1) plan each view read-only; (2) archive blob + provenance first; (3) atomically rewrite
the views with survivors; (4) ledger last; (5) recover a strip-before-ledger crash from
the orphan provenance; (6) a pre-strip crash is recoverable by re-running (duplicate
archive allowed/additive, documented).

1. The write order is **archive + provenance → view rewrite → ledger**; the provenance line map/sha/bytes/counts are computed from the same read-only plan that produces the survivor bytes. No view byte changes before the archive is durable.
2. Crash window A (after archive/provenance, before/during the view rewrite): the views may still contain the rows; a re-run completes the strip and records the event. No row loss; a duplicate archive is allowed (both preserved) and the ledger points at the completing event.
3. Crash window B (after the view rewrite, before the ledger): the archive + provenance exist; a re-run detects the orphan provenance (views hold no rows, ledger missing) and records the ledger from it; no second archive is required; the event is recovered.
4. Normal path is unchanged in observable behavior: exact removed raw segments (train then eval) in a fresh archive, provenance line map, ledger fields, gate drops the contributor, `deferred_sources` section, staging/quarantine/revised/state untouched, idempotent second call no-op.
5. The `deferral_history`/re-materialization path still works: a deliberate re-materialization followed by a re-defer creates a new archive and chains the prior archive(s).
6. `HARVESTER_VERSION` bumps `0.9.0-live13` → `0.9.0-live14`; `SCHEMA_VERSION` stays 10. Update all literal version pins; no assertion weakened.
7. Module block comments: rewrite the DEFER-UNVERIFIED-1 CRASH WINDOW paragraph to the new order + recovery (remove the "archive-first is future hardening" note). Keep the retirement block truthful (HARDEN-1 compaction filter).
8. `--help`/CLI surface unchanged.

## 3. Evidence

- Coder report: `qa_qc/reports/HARDEN-2_iter1_coder.md` (DONE).
- Architect verification: `qa_qc/reports/HARDEN-2_iter1_orchestrator_verify.md` (scope,
  battery 837/1, defer 33/33, falsification 5/33 at `623e017`, code review, residuals).
- Binding handoff: `handoffs/HARDEN-2_coder_handoff.md`.

## 4. Changed files

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/HARDEN-2_iter1_coder.md
```

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_defer_source.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per sample.

## 6. Firsthand requirements

1. **Order** — spy on the planner/archive/view/ledger calls; assert archive + provenance
   are written before any train/eval rewrite, and the ledger last.
2. **Plan/read-only** — `_plan_dataset_view_strip` changes no view bytes and returns the
   exact survivor bytes/removed segments; `_strip_dataset_view_rows` reuses it and the
   retirement lever's bytes are unchanged.
3. **Normal path** — archive exact bytes/line map/sha, ledger fields, gate contributor drop
   + `deferred_sources` section, staging/quarantine/revised/state untouched, idempotent
   no-op.
4. **Crash A** — inject a failure at the view writer after archive/provenance: views still
   contain rows, archive/provenance exist, no ledger; re-run strips and records; no row
   loss; duplicate archive allowed; ledger points at the completing event.
5. **Crash B** — inject a failure at `set_deferred_source` after the strip: views stripped,
   archive/provenance exist, no ledger; re-run recovers the ledger from the orphan
   provenance, no new archive; a malformed/archive-gone sidecar is refused (loud warning,
   no ledger).
6. **Re-defer crash B residual** — a crash after a *re-defer* strip (prior ledger exists)
   leaves the new archive/provenance orphaned and the ledger pointing at the prior archive;
   rows are preserved. Is this material? Rule.
7. **Re-materialization/history** — normal re-defer chains prior archives.
8. **Docs/pins** — CRASH WINDOW rewritten; "future hardening" note gone; retirement block
   truthful; live14/schema 10; all literal pins; `--help` identical; no test weakened.
9. **Falsification** — at `623e017` + only `tests/test_defer_source.py`: 5 failed / 28
   passed for the right reasons (new planner/order/recovery shapes).
10. **Historical probe** — the old `DEFER-UNVERIFIED-1_iter1_qa_probe.py` (views-first K1)
    is a pre-HARDEN-2 artifact; do not treat its order expectation as a regression. Do not
    edit it.

## 7. Judgment items

- Crash A orphan history not chained (both archives stand; ledger at completing event).
- Re-defer crash B residual (rows preserved; ledger stale; recovery predicate only when
  `existing is None`). Material now or future hardening?
- Multiple orphans resolve newest; deterministic; only single-orphan exercised.
- Crash model = injected exceptions, not process kills; pre-existing atomic writers.
- Live14/schema 10; no schema change; quarantine unchanged by scope.

## 8. Return contract

Write `qa_qc/reports/HARDEN-2_iter1_qa.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: QAQC;
PASS/FAIL; FAIL requires numbered FAILURES with evidence and an acceptance-testable
required change; include the r14 samples and the release-gate split; header records the
provider substitution).