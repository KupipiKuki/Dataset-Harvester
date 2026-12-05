# QAQC Handoff — `HARDEN-1` (iteration 1)

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (dispatch):** `d796f58`
> **Recorded handoff base:** `6e038eb`
> **Working tree at issue:** DIRTY — module + 4 literal version pins + the new
> `tests/test_exclusion_durability.py` + evidence

---

## 1. Your role

QAQC: independent verifier, different model family from the coder. Do not modify source,
tests, probes, config, or the candidate/release package; write evidence scripts and your
report only under `qa_qc/reports/`.

**Provider substitution (record in your header):** the configured `mistral` integration
rejects its key; this execution uses `opencode/glm-5.3-flash` (same GLM-5.3-Flash family
as the intended `mistral/zai-glm-5-3-flash`). Independence from the coder (Qwen) is intact.

## 2. Objective and acceptance criteria (verbatim from the handoff)

**Objective:** the exclusion ledgers (`retired_sources`, `deferred_sources`) currently
record the rulings, but `_compact_category` rebuilds train/eval from all staging and does
not consult them. A future harvest/compaction could re-materialize excluded rows. Make
the ledgers durable at the materialization boundary: compaction (and the `--revise`
reintegration path that ends in it) must never write a row whose
`(source_dataset, category)` is in either ledger.

1. `_compact_category` loads the retired/deferred `(dataset, category)` sets for the category being compacted and excludes those staging records **before** content dedup, canonical split ownership, presence-row building, and the atomic view writes. Excluded rows must be absent from `train.jsonl`, `eval.jsonl` and `revised.jsonl`; non-excluded rows must be byte/semantics-identical to the current behavior.
2. `--revise` reintegration: a revised record staged for an excluded source must not be materialized by the compaction at the end of the revise pass; the revised view also excludes it. Staging/sidecars are not deleted.
3. Scope is `(dataset, category)`: retirement/deferral in one category does not exclude the same dataset in another category.
4. The exclusion sets are read once per compaction (no per-row DB query); the ledgers are never mutated by compaction; the presence ledger (`content_category`) is rebuilt without excluded rows.
5. Idempotent: a second compaction is byte-stable; the export gate stays clean for a valid fixture; staging, sidecars, quarantine, revised and state rows are untouched apart from the derived views/presence.
6. Existing behavior for non-excluded sources is unchanged (NEAR-2 canonical ownership, exact dedup, split assignment, revision view). No gate weakening.
7. `HARVESTER_VERSION` bumps `0.9.0-live12` → `0.9.0-live13`; `SCHEMA_VERSION` stays 10. Update all literal version pins (including `tests/test_retire_source.py`, `tests/test_duplicate_report.py`, `tests/test_remediation_r6.py`, `r16.py`); no assertion weakened.
8. `--help`/CLI surface unchanged.

## 3. Evidence

- Coder report: `qa_qc/reports/HARDEN-1_iter1_coder.md`.
- Architect verification: `qa_qc/reports/HARDEN-1_iter1_orchestrator_verify.md` (scope,
  battery 834/1, new 9/9, falsification 8/9 at `6e038eb`, code review).
- Binding handoff: `handoffs/HARDEN-1_coder_handoff.md`.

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
```

`tests/test_retire_source.py` holds no literal live12 pin (only dynamic
`gh.HARVESTER_VERSION` and the schema-10 pin); no edit was needed.

## 5. Mandatory battery

```powershell
python -m pytest tests/ -q
python -m pytest tests -q -m "not parallel_speed"
python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -q
python -m pytest tests/test_exclusion_durability.py -v
python -m pyflakes gemma_dataset_harvester.py
python gemma_dataset_harvester.py --help
git status --porcelain
git diff HEAD --stat
```

The r14 `parallel_speed` test is the known machine-load flake; judge per sample.

## 6. Firsthand requirements

1. Read `_compact_category` and confirm the exclusion set is loaded **once**, scoped by
   the current category, and checked **before** the dedup slot, canonical/split claims,
   presence append and view writes.
2. Fixture with retired + deferred + normal staging: only the normal source materializes
   into train/eval/revised and the presence ledger; excluded staging/sidecars survive
   byte-for-byte; the ledgers are unchanged.
3. Dedup-slot position: an excluded exact-content duplicate staged first must not consume
   the slot; the normal record survives and owns the split/presence.
4. Category scoping: retirement in physics does not exclude the dataset in chemistry
   (and the deferral variant).
5. `--revise` CLI boundary: a revised record for an excluded source is not materialized;
   staging survives.
6. Idempotent second compaction (every view byte-stable; staging/ledgers/state unchanged).
7. Valid-gate fixture: CLI retirement + re-compaction + `--export-check` exits 0, the
   excluded dataset is not a contributor, and no view failures appear.
8. Empty-ledger behavior unchanged (NEAR-2/canonical/dedup) — the no-weakening pin.
9. Version/schema pins are literal-only; `--help` unchanged; no test weakened.
10. Falsification at `6e038eb` + only the new test file: 8 failed / 1 passed (the pass is
    the empty-ledger pin) for the right reason.

## 7. Judgment items (not automatic failures)

- The **quarantine view** still materializes excluded datasets' queue records; the release
  corpus/gate is train/eval/revised and the levers document quarantine untouched. Is the
  scope acceptable?
- `--revise` `harvested_datasets` re-recording counts excluded staging bytes in
  `records_saved`/present counts (unchanged); outside the materialization boundary.
- `content_index`/`canonical_owner` claims from an excluded dataset survive (never-purged
  invariant); a surviving formatting variant can follow the old split claim. No excluded
  bytes ship.
- Exclusion key uses `source_dataset or "unknown"`; conservative.
- The ledger set is read at compaction; a row added mid-run is honored next compaction.

## 8. Return contract

Write `qa_qc/reports/HARDEN-1_iter1_qa.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: QAQC;
PASS/FAIL; FAIL requires numbered FAILURES with evidence and an acceptance-testable
required change; include the r14 samples and the release-gate split; record the provider
substitution in the header).