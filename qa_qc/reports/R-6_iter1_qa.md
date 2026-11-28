# QA/QC Report — R-6, iteration 1

- Task: `R-6 | P1 | Implement the revision stage: deterministic codemods (libcst) for quarantined records → re-audit → revised.jsonl with revision_log; wire in audit_and_revise module's revision entry points if available | H-2`
- Acceptance criteria (verbatim): "Quarantined `iteritems`/`np.bool` records come back revised and pass `check_freshness`; quarantine file becomes a work queue with drained counter in manifest"
- Repo: HEAD `4ca534c`, tree DIRTY: `gemma_dataset_harvester.py` (+844/−16, now 3477 lines) + `tests/test_remediation_r6.py` (new, 1122 lines, 35 tests). Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| Gate | Result |
|---|---|
| `pytest` 281 (246+35) / pyflakes 0 / probes 2/13 no flips | **PASS** |
| Byte-identity wall (r1–r5, r7–r9, `test_harvester.py`, probes, `categories.yaml`, `requirements.txt`) | **PASS** — all empty diffs |
| Scope: exactly 2 files | **PASS** |
| Acceptance 1: quarantined `iteritems`/`np.bool` revised + FRESH + on owned splits | **PASS** |
| Acceptance 2: quarantine as work queue + drained counters in manifest | **PASS** |
| Codemod adversarial (38 checks incl. sync over every symbol) | **PASS** |
| Queue invariants (idempotency, crash convergence, unlink safety) | **PASS** |
| revised.jsonl derived view (purge, re-revision dedup) | **PASS** |
| DB/streak (YIELD_EXHAUSTED self-heal, verdicts untouched, continuity) | **PASS** |
| Split ownership / .corrupt / external hook / run() relocation | **PASS** |
| Falsification at 4ca534c | **PASS** — 35/35 fail |

**Overall: PASS.** The revision stage works end to end on top of the layers already verified, with no schema bump and no new bookkeeping. Flags in §7 are judgment/edge items, none acceptance-level.

---

## 1. Battery

```
> python -m pytest tests -q        281 passed in 13.38s   (246 prior + 35 new)
> python -m pyflakes … tests qa_qc  0
> python qa_qc/probe_findings.py   2/13 (P2a/P2b only), no flips
> git diff 4ca534c -- <all existing suites, probe file, categories.yaml, requirements.txt>
(empty)
> git status --porcelain            M gemma_dataset_harvester.py ; ?? tests/test_remediation_r6.py
```

`SCHEMA_VERSION` stays 4, taxonomy stays 11 statuses, `HARVESTER_VERSION = "0.9.0-r10"`, `__main__` unchanged.

## 2. Acceptance end-to-end (firsthand, `R-6_iter1_verify.py`, 42/42 PASS)

Harvest of `[CLEAN, iteritems, np.bool, syntax-broken]` → 3 quarantined, row `HARVESTED/1`; then `revise_category`:

```
summary: revised_records=2  revision_failed=1  quarantine_remaining=1
both revised full_codes -> check_freshness == (True, [])
revision_log == {rules, revised_at, source_dataset, source_sha}; audit_failures/revision_attempted dropped
rules observed: ['iteritems->items'], ['np.bool->bool']
corpus staging + train/eval carry both records on their content_index split; revised.jsonl == exactly those 2
quarantine.jsonl == only the syntax-broken record + revision_attempted {"at","rules"}
row re-recorded HARVESTED, records_saved=3 (present-in-corpus), quarantined=1
stale originals never claimed (content_index/content_category absent); revised content claimed once each
```

Manifest/CLI (offline): a subprocess that sets `gh.HfApi = None` before `gh.run([... , "--revise"])` returns 0 and writes `run.mode == "revise"` with the drained counters; the real CLI (`python gemma_dataset_harvester.py --config … --revise`) also exits 0 with the same manifest shape; `--category` scope respected; unknown category raises `ValueError` before DB/network.

## 3. Codemod adversarial (beyond the coder's cases)

```
[PASS] multiple occurrences on one line rewritten; rule ids sorted+unique
[PASS] nested call form df.groupby(x).iteritems() -> .items()
[PASS] strings/comments/docstrings untouched byte-identically (rules=[])
[PASS] f-string literal mention untouched; f-string EXPRESSION rewritten on this runtime
       (f"{np.bool}" -> f"{bool}", observed on 3.14)
[PASS] annotation + default-arg references rewritten (np.bool -> bool, np.int(3) -> int(3))
[PASS] numpy.* long form rewritten
[PASS] near-misses untouched: np.bool_, np.int64, iteritems2(), uncalled .iteritems
[PASS] formatting/extra spacing preserved byte-exactly around the splice
[PASS] tokenize-broken source unchanged; CRLF preserved
[PASS] unmapped bare symbol -> _codemod_rules raises naming it
[PASS] every DEPRECATED_SYMBOLS entry is detector-flagged AND codemod-cleared (sync pin)
```

## 4. Queue invariants

- **Drained-queue idempotency:** second pass → `revised_records=0`; train/eval/revised/quarantine bytes identical; DB row (`updated_at`, `records_saved`, `attempts`) and `content_index` unchanged. (The compaction still rewrites the same bytes — mtime changes only; the coder's "no writes" is true at byte level.)
- **Marker refresh:** a still-stale record is re-attempted, marker overwritten, no new records, no DB write.
- **Crash window:** forced a raise on the queue drain *after* corpus staging and claims → next pass re-processes, presence consult absorbs the already-staged content (`duplicates_skipped=1`), queue empties, corpus has exactly one copy per content.
- **Drained-slot unlink loses nothing** — all three channels constructed: content in corpus staging (normal revision), content owned elsewhere (dup-drain → slot unlinked, modern form still in the owner's corpus file, dataset row stays truthful `HARVESTED_EMPTY/0`), raw lines in `.corrupt` (all-torn queue file unlinked after preservation).

## 5. revised.jsonl

Derived view equals the corpus-staged records carrying `revision_log`; a version bump that purges the source-sha corpus file removes the revised row from the view; a simulated **re-quarantine of the same stale content** drains as a duplicate (`duplicates_skipped=1`), leaving exactly one corpus copy and one view line — no re-revision duplication.

## 6. DB / streak / ownership / hygiene / hooks

```
[PASS] YIELD_EXHAUSTED -> HARVESTED on reintegration; attempts reset to 0; needs_harvest False afterwards
[PASS] REJECTED_BY_GEMMA verdict untouched while its queue drains physically into the corpus (documented asymmetry)
[PASS] all-dup drain keeps the truthful row (HARVESTED_EMPTY/0, never HARVESTED with 0)
[PASS] schema_json continuity: version_bump_purged_to_zero survives the reintegration re-record
       (observed True -> True while the row became HARVESTED/1 — coder's flagged R-16 precision item)
[PASS] foreign-category owner's split respected for revised content; cross_category_duplicates=1
[PASS] .corrupt: torn lines moved verbatim, staging cleaned, warning counted; merge idempotent by line text;
       all-torn quarantine slot unlinked, all-torn corpus file kept EMPTY and warned by the next reconcile
[PASS] external hook preferred; exception degrades loudly to the builtin with a bounded staging warning;
       successful no-change is authoritative; positional-only signature works; hook not consulted when absent
[PASS] run(): harvest mode still guards the missing hub; --revise offline; unknown --category pre-work;
       docstring matches the code (PyYAML -> config -> category -> hive guard); r10 version
```

Falsification: scratch worktree at `4ca534c` + the r6 suite → **35 failed, 0 passed** (matches the coder's claim); sampled acceptance, sync, idempotency, self-heal, corrupt and hook tests all fail pre-fix.

## 7. Flags (non-blocking; for the auditor)

1. **libcst declined** for the token-level codemod — justified (new dependency, cycle safety rail, span-splice suffices) and documented; the brief said "deterministic codemods (libcst)", so the auditor should ratify the material choice explicitly.
2. **`version_bump_purged_to_zero` persists onto a reintegrated row** (verified True→True while `records_saved` became 1). The manifest entry then pairs a "purged to zero" flag with a non-zero corpus count. Cheap fix: drop that key when the re-record sets `records_saved > 0`, or rename to a historical event field — R-16 precision item.
3. **Codemod/detector grammar divergence (new observation):** `obj.np.bool` is NOT flagged by the R-7 detector (fresh) but the token codemod WOULD rewrite `obj.np.bool` → `obj.bool` if such a chain appeared inside a quarantined record. Contrived (needs an attribute chain plus another violation), but the sync pin only covers detector→codemod, not the converse. Consider requiring the preceding token to be a statement boundary/space rather than any token, or add a converse sync case.
4. **f-string internals depend on 3.12+ tokenization** (works here on 3.14, observed); not pinned in `requirements.txt`/CI — R-16.
5. **Marker refresh semantics** — one attempt per run, timestamp overwritten, no attempt counter: as designed; no backoff or dead-letter for permanently unfixable queue records (they can be retried forever at operator cadence). Acceptable for an offline maintenance mode; note for R-16 (a `--revise --max-passes` or age-based skip could be added later).
6. **`.corrupt` reads use `errors="replace"`** — undecodable bytes are not preserved byte-for-byte (only line text after replacement). Documented; fine for a diagnostic channel.
7. **Drained-slot unlink policy** differs from R-2's corpus "never delete content" stance — verified content-preserving in all three channels; the unlink only removes an empty queue slot. Recorded for the auditor.
8. **Corpus present-count is per file** (`seen` reset per staging file) while compaction dedups globally — a content spanning two corpus files would over-count `records_saved` on reintegration. Rare (presence dedup normally prevents it); worth a global-seen fix if R-16 touches this.
9. **Channel conflation:** external-hook failures reuse `staging_warnings` (a staging-integrity channel). Visible and bounded; R-9 counters could split it later.
10. **Pre-row-loop verdict asymmetry** (drain proceeds, row untouched) is deliberate and documented; confirms no LLM-era decision is silently overwritten by maintenance.

## QA artifacts

- `qa_qc/reports/R-6_iter1_verify.py` — 42 checks, all PASS (exit 0)

VERDICT: PASS