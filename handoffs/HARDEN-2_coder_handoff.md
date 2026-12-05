# Coder Handoff — `HARDEN-2` (iteration 1) — archive-first deferral + crash recovery

> **Execution mode:** A (repo access)
> **Issued:** December 5, 2026 by the architect (session)
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `623e017` on `main`
> **Working tree at issue:** clean

---

## 1. Your role

CODER. Implement exactly one hardening task + regression tests. QAQC follows.

## 2. Objective

`--defer-source` currently rewrites the train/eval views **before** writing the archive,
provenance and `deferred_sources` ledger. A crash in that window loses the deferral event
from the views with no archive/ledger; a re-defer of a state-row-less dataset silently
no-ops. Make the preservation path durable:

1. **Plan** each view read-only (survivors + removed raw segments + shas) without writing.
2. Write the **archive blob + provenance sidecar first** (the preserved evidence).
3. Atomically rewrite the views with the survivors.
4. Write the ledger row after the strip.
5. **Recover** a crash that lands after the strip but before the ledger from the orphan
   provenance: if the views hold no rows for the dataset, no ledger row exists, and a
   matching provenance sidecar exists under `<category>/deferred/`, record the ledger from
   that provenance (same archive/path/sha/counts/identity/note/UTC), so the event is not
   silently lost.
6. A crash **before** the strip (archive/provenance written, views unchanged) must be
   recoverable by re-running: the re-run strips the rows and records the event; a
   duplicate archive is acceptable and remains additive evidence (no row loss). Document
   this explicitly in the module block comment.

**Acceptance criteria:**

1. The write order is **archive + provenance → view rewrite → ledger**; the provenance
   line map/sha/bytes/counts are computed from the same read-only plan that produces the
   survivor bytes. No view byte changes before the archive is durable.
2. Crash window A (after archive/provenance, before/during the view rewrite): the views
   may still contain the rows; a re-run completes the strip and records the event. No row
   loss; a duplicate archive is allowed (both preserved) and the ledger points at the
   completing event.
3. Crash window B (after the view rewrite, before the ledger): the archive + provenance
   exist; a re-run detects the orphan provenance (views hold no rows, ledger missing) and
   records the ledger from it; no second archive is required; the event is recovered.
4. Normal path is unchanged in observable behavior: exact removed raw segments (train then
   eval) in a fresh archive, provenance line map, ledger fields, gate drops the
   contributor, `deferred_sources` section, staging/quarantine/revised/state untouched,
   idempotent second call no-op.
5. The `deferral_history`/re-materialization path still works: a deliberate re-materialization
   followed by a re-defer creates a new archive and chains the prior archive(s).
6. `HARVESTER_VERSION` bumps `0.9.0-live13` → `0.9.0-live14`; `SCHEMA_VERSION` stays 10.
   Update all literal version pins; no assertion weakened.
7. Module block comments: rewrite the DEFER-UNVERIFIED-1 CRASH WINDOW paragraph to the new
   order + recovery (remove the "archive-first is future hardening" note). Keep the
   retirement block truthful (it already reflects the HARDEN-1 compaction filter).
8. `--help`/CLI surface unchanged.

## 3. Binding context

- `_run_defer_source` (~`:8680` after HARDEN-1) is the action; `_strip_dataset_view_rows`
  (~`:8330`) splits+rewrites and returns `(removed, shas, removed_segments)`. Factor a
  **read-only planner** (e.g. `_plan_dataset_view_strip(path, ds) -> (removed, shas,
  removed_segments, survivors_blob)`) and have `_strip_dataset_view_rows` reuse it + write
  the survivors, preserving the retirement lever's byte behavior.
- `_atomic_write_blob` / `_atomic_write_json` are the atomic writers; `_defer_archive_path`
  is the fresh archive path; `set_deferred_source`/`get_deferred_source` are the ledger.
- Orphan provenance: sidecar `<archive>.provenance.json` carries dataset_id, category,
  revision, counts, archive_path/sha/bytes, duplicate_profile, identity, note, UTC, status.
  Recovery should be idempotent, scoped to `(dataset, category)`, and must not invent
  values.
- The old order test `tests/test_defer_source.py::test_defer_crash_window_write_order_and_staging_recovery`
  pins **views-first**; it must be updated to the new order and both crash windows. The
  historical QA probe `qa_qc/reports/DEFER-UNVERIFIED-1_iter1_qa_probe.py` (K1 views-first)
  is a pre-HARDEN-2 artifact and must not be treated as a regression; the new test is the
  authority (do not edit that historical probe).
- The 5 deferred sources/release package are frozen; do not touch the candidate.

## 4. Tests (new/updated)

- Update the order test: archive + provenance are written **before** any train/eval
  rewrite; assert the spy order.
- Crash A: monkeypatch the view writer to raise after the archive/provenance; assert the
  views still contain the rows, the archive/provenance exist, no ledger; restore and
  re-run; assert the views are stripped, the ledger recorded, and the rows are preserved
  in an archive (duplicate allowed, documented).
- Crash B: monkeypatch `set_deferred_source` to raise after the strip; assert the views are
  stripped, archive/provenance exist, no ledger; restore and re-run; assert the ledger is
  recovered from the provenance, the event is complete, and no new archive is required.
- Normal path: exact archive bytes/line map/ledger/gate; idempotent no-op; re-materialization
  history still chains.
- Pre-fix falsification: at least one new/updated test fails at `623e017` for the right
  reason (views-first/no recovery).
- No existing test weakened; all literal pins updated.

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

## 6. Falsification

`git worktree` at `623e017` + only `tests/test_defer_source.py`; the new/updated tests must
fail for the right reason. Never `git stash`.

## 7. Return contract

Write `qa_qc/reports/HARDEN-2_iter1_coder.md` (handoffs/README §7.6 order) and end both it
and your chat reply with the identical `=== HANDOFF RETURN ===` block (ROLE: CODER;
DONE/BLOCKED/NEEDS-DECISION; FILES_CHANGED, TESTS_ADDED, APPROACH, PROBES, DEVIATIONS,
RISKS_FOR_AUDITOR, UNVERIFIED).

## 8. Fences

- Never write the candidate/release package, `harvested_datasets/`, `harvester_state.db`,
  or the snapshot.
- No config/policy/probe changes; no dependency additions; no test weakening.
- Do not edit historical QA probes/reports. UTF-8/LF; no commit; leave the tree dirty.