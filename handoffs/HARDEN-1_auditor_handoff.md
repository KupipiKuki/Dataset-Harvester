# Auditor Handoff — `HARDEN-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `d796f58`
> **Recorded handoff base:** `6e038eb`
> **Working tree at issue:** DIRTY — module + 4 literal version pins + the new
> `tests/test_exclusion_durability.py` + evidence

---

## 1. Your role

AUDITOR — final judgment gate. QAQC has verified the battery and every criterion. You
have no write access to source/tests/probes/config or the candidate/release package; you
may write only `qa_qc/reports/HARDEN-1_iter1_audit.md`. Read the code and judge.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key; this audit runs `opencode/mistral-large-4` (same Mistral Large 4 family
as the intended `mistral/mistral-large-latest`). Independence from coder (Qwen) and QAQC
(GLM) is intact.

## 2. Objective and acceptance criteria (verbatim from the handoff)

**Objective:** the exclusion ledgers (`retired_sources`, `deferred_sources`) record the
rulings, but `_compact_category` rebuilt train/eval from all staging and did not consult
them; a future harvest/compaction could re-materialize excluded rows. Make the ledgers
durable at the materialization boundary: compaction (and the `--revise` reintegration path
that ends in it) must never write a row whose `(source_dataset, category)` is in either
ledger.

1. `_compact_category` loads the retired/deferred `(dataset, category)` sets for the category being compacted and excludes those staging records **before** content dedup, canonical split ownership, presence-row building, and the atomic view writes. Excluded rows must be absent from `train.jsonl`, `eval.jsonl` and `revised.jsonl`; non-excluded rows must be byte/semantics-identical to the current behavior.
2. `--revise` reintegration: a revised record staged for an excluded source must not be materialized by the compaction at the end of the revise pass; the revised view also excludes it. Staging/sidecars are not deleted.
3. Scope is `(dataset, category)`: retirement/deferral in one category does not exclude the same dataset in another category.
4. The exclusion sets are read once per compaction (no per-row DB query); the ledgers are never mutated by compaction; the presence ledger (`content_category`) is rebuilt without excluded rows.
5. Idempotent: a second compaction is byte-stable; the export gate stays clean for a valid fixture; staging, sidecars, quarantine, revised and state rows are untouched apart from the derived views/presence.
6. Existing behavior for non-excluded sources is unchanged (NEAR-2 canonical ownership, exact dedup, split assignment, revision view). No gate weakening.
7. `HARVESTER_VERSION` bumps `0.9.0-live12` → `0.9.0-live13`; `SCHEMA_VERSION` stays 10. Update all literal version pins; no assertion weakened.
8. `--help`/CLI surface unchanged.

## 3. Evidence

- Coder report: `qa_qc/reports/HARDEN-1_iter1_coder.md` (DONE).
- QAQC report: `qa_qc/reports/HARDEN-1_iter1_qa.md` (PASS; independent probe P1-P6; 9/9 tests;
  release split 834/1; falsification 8/9 at `6e038eb`; all five judgment items ACCEPT).
- Architect verification: `qa_qc/reports/HARDEN-1_iter1_orchestrator_verify.md`.
- Binding handoff: `handoffs/HARDEN-1_coder_handoff.md`; QAQC handoff:
  `handoffs/HARDEN-1_qaqc_handoff.md`.

## 4. Changed files (task only)

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py            (literal live13 pin)
 M tests/test_duplicate_report.py        (literal live13 pin)
 M tests/test_remediation_r16.py         (literal live13 pin + docstring)
 M tests/test_remediation_r6.py          (literal live13 pin)
?? tests/test_exclusion_durability.py    (9 tests)
?? qa_qc/reports/HARDEN-1_iter1_coder.md
?? qa_qc/reports/HARDEN-1_iter1_orchestrator_verify.md
?? qa_qc/reports/HARDEN-1_iter1_qa.md
```

Module +39 lines: version marker/comment; `_compact_category` docstring; the exclusion
set load + filter. No schema/CLI/config/probe change; candidate/release package untouched.

## 5. Review dimensions

1. **Durability at the right boundary.** Is the filter before the dedup slot, canonical
   split ownership, presence append, and atomic writes? Can an excluded row still
   materialize through any path (harvest, revise, compaction, category start/end)?
2. **Scope and identity.** `(dataset, category)` exactness; the `source_dataset or
   "unknown"` projection; category-filtered ledger reads.
3. **Data integrity.** Excluded rows absent from train/eval/revised and presence; no
   excluded claim/de-dup shadow; staging/sidecars/quarantine/state untouched; ledgers
   read-only. Is the quarantine-scope decision acceptable?
4. **Non-excluded behavior.** NEAR-2 canonical ownership, exact dedup, split assignment,
   revised view unchanged; empty-ledger path identical.
5. **Residuals.** `content_index`/`canonical_owner` claim survival (never-purged
   invariant); a surviving formatting variant following an excluded owner's split;
   `--revise` counts including excluded staging.
6. **Tests.** Do the 9 tests pin the invariant (not the fixture)? Is the 8/9 falsification
   sound, and is the one pass a legitimate no-weakening pin? Are version pins honest?
7. **Craft/truthfulness.** Docstring matches behavior; no false canonical sentence; no
   scope creep.

## 6. Checks you may run (read-only)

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

## 7. Verdict rules

REJECT only for material problems: a path that can still re-materialize an excluded row,
a category/identity gap, a data-integrity breach, non-excluded behavior drift, missing
negative coverage for the class, a false canonical sentence, or scope drift. Each REJECT
needs numbered REQUIRED-CHANGES. Do not reject for taste; record observations as
SUGGESTIONS. APPROVE means the task is done to audit standard.

## 8. Return contract

Write `qa_qc/reports/HARDEN-1_iter1_audit.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: AUDITOR;
APPROVE/REJECT; REJECT requires numbered REQUIRED-CHANGES; findings tagged
`[material]`/`[observation]` with `file:line`; header records the provider substitution).