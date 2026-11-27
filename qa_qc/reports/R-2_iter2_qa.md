# QA/QC Report — R-2, iteration 2 (re-verification after F-1 rework)

- Task: `R-2 | P0 | Versioned outputs: per-(dataset, sha) staging files + compaction into splits; add sha, harvested_at to every record; purge superseded staging on re-harvest | C-2`
- Acceptance criteria (verbatim): "Re-harvest after SHA change leaves **zero** stale-v1 rows (probe P7 scenario as a regression test); every record has non-empty `sha`"
- Binding handoff (acceptance-level): (a) claim↔write atomicity; (b) legacy migration + phantom repair; (c) `PRAGMA user_version` gating; (d) quarantine idempotency.
- Repo: `O:\Data\Programming\Github\Dataset Harvester`, HEAD `2927d05`, tree DIRTY: `gemma_dataset_harvester.py` (+710/−192 vs HEAD incl. iter-1 work), `tests/test_remediation_r4.py` (iter-1 ratified hunks, byte-identical to my ratification), `tests/test_remediation_r2.py` (22 tests: 19 + 3). Nothing committed; repo root free of `.db`/`.jsonl`/`.tmp` artifacts.
- Verifier: DeepSeek V4.1 Flash 1017 (independent; no source/test edits).

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 73 passed (3+17+22+13+18) |
| 2 | byte-identity (`test_harvester.py`, `r1`, `r3`, `r4`, probes) vs 2927d05 | **PASS** — r4 diff is byte-identical to the two hunks I ratified in iteration 1; other three files empty diffs |
| 3 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 findings |
| 4 | Probes | **PASS** — P7 `[INFO]` (`stale_v1=0`, `sha/version=True`), P8 `[INFO]`, tally 6/13, confirmed set exactly {P2a,P2b,P3,P5×3} |
| 5 | Scope | **PASS** — harvester + r2 test only (r4 untouched this iteration) |
| 6 | F-1 closure (collision replay + new adversarial variants) | **PASS** — injective stems, all four construction sites shared, purge anchored |
| 7 | Orphan re-home policy (extra design decision) | **PASS** — rename/merge/no-resurrection/conservative ordering all verified; two external-corruption edges flagged |
| 8 | Mechanical renames audit (r2 tests) | **PASS** — all expected filenames via `_stem()`; no assertion weakened; switched test still pins determinism + stem embedding |
| 9 | Iteration-1 accepted surface spot-check | **PASS** — P7, phantom repair, legacy migration, quarantine idempotency, ratio flip, user_version all green on iter-2 code |

**Overall: PASS.** F-1 is closed end to end; the orphan re-home design decision is sound for every producible state I could construct. Non-blocking flags for the auditor in §Flags.

---

## Commands run (trimmed evidence)

```
> python -m pytest tests -q
73 passed in 7.11s
per-file: test_harvester 3, r1 17, r2 22, r3 13, r4 18

> git diff 2927d05 -- tests/test_harvester.py tests/test_remediation_r1.py tests/test_remediation_r3.py qa_qc/probe_findings.py
(empty)
> git diff 2927d05 -- tests/test_remediation_r4.py
@@ -341,7 +341,13 @@   (E-1 quarantine 2 -> 1)
@@ -454,15 +460,43 @@  (E-2 backfill/phantom tail)
(identical to the iteration-1 ratified hunks -> r4 untouched this iteration)

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc
pyflakes-exit=0

> python qa_qc/probe_findings.py
[INFO] P7 ... total_records=1, stale_v1=0, records carry sha/version=True
[INFO] P8 ... header 'variant None' -> train, header 'variant 0' -> eval, same code
[BUG-CONFIRMED] P2a, P2b, P3, P5 x3
PROBES COMPLETE: 6/13 suspected defects confirmed.      (exit 1, expected)

> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_remediation_r4.py      (iter-1 ratified hunks only)
?? tests/test_remediation_r2.py
?? qa_qc/reports/...               (verifier artifacts)
```

## F-1 closure (iteration-1 blocking defect)

Replayed my exact iteration-1 reproduction (`qa_qc/reports/R-2_iter1_collision.py`):

```
sanitize('org_a/model') = 'org_a_model'
sanitize('org/a_model') = 'org_a_model'
collision = True
staging_path(A) == staging_path(B) = False            <-- was True
run1: staging=['org_a_model__0638c03d11@shaA.jsonl', 'org_a_model__cb2af116ff@shaB.jsonl']
      corpus=['def add(a: i', 'def sub(a: i']
      db=[('org/a_model','shaB','HARVESTED',1), ('org_a/model','shaA','HARVESTED',1)]
run2: staging=['org_a_model__0638c03d11@shaA2.jsonl', 'org_a_model__cb2af116ff@shaB.jsonl']
      corpus=['def add(a: i', 'def sub(a: i']
B's content still materialized: True                  <-- was False
B needs_harvest (unchanged sha): False
B DB row: status=HARVESTED sha=shaB records_saved=1
```

Both datasets persist, purges are strictly per-dataset, and `records_saved` matches corpus presence for both.

New adversarial variants (`qa_qc/reports/R-2_iter2_verify.py`, 26/26 PASS):

```
[PASS] (x) 3 ids share one sanitized prefix -> 3 distinct stems (org_a_model__0638c03d11 / __76dcb99460 / __cb2af116ff)
[PASS] (x) run 1: three contents materialized, three staging files
[PASS] (x) interleaved sha bumps purge strictly per dataset; all three datasets persist
           rows={org_a/model:(HARVESTED,1), org/a_model:(HARVESTED,1), org/a model:(HARVESTED,1)}
[PASS] (y) stems injective for 12 adversarial/unicode ids; no @ / \ : * ? " < > | or spaces; no '..'; unicode id end-to-end
[PASS] (y) _staging_sha_key_from_name parses an @-containing-id file correctly (sha1)
[PASS] (z) _sanitize_dataset_id has exactly ONE call site (line 846, inside _staging_stem)
[PASS] (z) every staging filename '@' construction lives in an allowed helper
           (:850 corpus path, :854 quarantine path, :950 purge prefix, :995 reconcile probe)
[PASS] (w) purge glob '<stem>@*' cannot match prefix-of-prefix siblings
           (synthetic 'stem0@shaW.jsonl' and 'stem_x@shaW.jsonl' both survive the purge)
```

`_staging_stem` = `f"{_sanitize_dataset_id(id)}__{sha256(id)[:10]}"` (:835-846); the sanitizer's docstring now states the prefix is NOT injective and that stem identity is mandatory (:820-830) — the false iteration-1 claim is gone.

## Orphan re-home policy (extra design decision beyond my prescription)

Code: `_reconcile_staging_versions` (:962-1023) attributes each file by its first record's `source_dataset`, and when the filename does not start with that dataset's injective stem, re-homes it (atomic `os.replace` when the target is free, content-deduped merge with the target authoritative when it exists), then applies the unchanged superseded-version rule. All verified:

| Case | Result | Evidence |
|---|---|---|
| (a) rename | **PASS** | (ra): old-stem `org_other@shaX.jsonl` re-homed to `org_other__293fe70334@shaX.jsonl`, content preserved; a later upstream bump purges it normally and materializes only the new version. |
| (b) merge | **PASS** | (rb): target holds CODE_A with header "TARGET", orphan holds same content with header "ORPHAN" + a unique CODE_F → merged file keeps the TARGET copy (orphan's duplicate dropped), keeps CODE_F once, orphan file gone; materialized corpus = 2 rows. |
| (c) no resurrection | **PASS** | (rc): orphan carrying the OLD sha content while the DB is `HARVESTED@sha-new` and the authorized file exists → re-homed to `<stem>@sha-old.jsonl` then deleted by the superseded rule; corpus = new content only; staging = one file. No C-2 regression. |
| (c2) conservative | **PASS** | (rc2): authorized replacement missing on disk → re-homed file kept, content preserved, nothing deleted. |
| (d) mixed-source orphan | **FLAG** | (rd): first-record attribution re-homes a 2-dataset file under dataset A's stem; A's next version bump then deletes B's content, with B's DB row still `HARVESTED@shaB, records_saved=1` and `needs_harvest=False`. Harm is real but requires a **hand-crafted** mixed file — the writer never produces one (all staging writes are per-dataset: :1372-1375, migration groups per dataset, merge target is per-dataset). Documented in-code; auditor should decide whether attribution should instead split/refuse mixed files. |
| (e) unattributable | **FLAG** | (re): empty file and torn-first-line file are left untouched, no crash; a torn-first-line file's valid records **are materialized** by compaction but the file can never be re-homed or purged (permanent stale channel) — again only from external corruption, since `_atomic_write_jsonl` cannot emit a torn first line. |
| (f) ordering | **PASS** | (rf): category-start order traced as `migrate → reconcile → compact`, then end-of-harvest `compact`. |

Residual risk assessment: every re-home scenario I could construct from states the code itself can produce resolves correctly (rename, merge, no resurrection, conservative keep). The two flagged edges need files the writer cannot create (§Flags 1-2).

## Mechanical renames audit (r2 tests)

- Helper: `_stem(ds_id) = gh._staging_stem(ds_id)` (test file :156-158). Every hard-coded staging filename in the suite now goes through it (lines 236, 250, 257, 284, 299, 413-414, 421, 437, 442, 507-508, 510, 551, 574-575, 583-584, 612, 662, 667-668, 677-678, 715-716, 736, 743, 751); orphan tests construct iteration-1-era names deliberately via `gh._sanitize_dataset_id(...)` (:701, :743).
- Switched-expectation test (`test_dataset_id_sanitized_deterministically_in_staging_paths`, :240-259) still pins: deterministic stem, no `@`/`/` in the stem, the exact staging filename, one record, **and** adds `gh._sanitize_dataset_id(weird_id) in expected_stem` + still exercises the version-bump purge. Strengthened, not weakened.
- Assertion inventory unchanged in substance: quarantine line counts (1), purge sets, crash-window staging sets, legacy migration sets, user_version gating all assert the same facts with stem names.
- Test inventory: 19 original test functions all present + 3 new (`test_colliding_sanitized_ids_never_purge_each_other`, `test_pre_injective_stem_orphan_is_rehomed`, `test_pre_injective_stem_orphan_merges_when_target_exists`) = 22, all green.

## Iteration-1 accepted surface (spot re-check on iter-2 code)

```
[PASS] (s1) P7 end-to-end: zero stale-v1 rows, sha stamp present
[PASS] (s2) injected write failure -> no presence row; retry writes the record (phantom repair still closed)
[PASS] (s3) legacy migration dedups duplicate lines, stamps sha, sets the one-shot flag
[PASS] (s4) quarantine stays one line across re-runs and sha change
[PASS] (s5) ratio flip 1.0 -> 0.0 does not reshuffle claimed content
[PASS] (s6) fresh DB versioned at 2 (backfill gating intact)
[PASS] (s7) superseded staging replaced under the injective stem, no .tmp leftovers
[PASS] (s8) duplicate staging line collapses in the materialized output
```

`qa_qc/reports/R-2_iter1_edges.py` re-run with stem names: p1 failed v2 keeps `org_p__f55b038388@sha1.jsonl` + the v1 corpus (LOAD_ERROR site comment now accurate); p2 zero-yield version still purges (policy unchanged); p3 sentinel `unknown` → `realSha`.

Note: my iteration-1 ratchet (`R-2_iter1_verify.py`) now reports 7 FAILs that are **name-expectation drift only** (it pins the pre-rework `org_x@shaY.jsonl` names). I checked each: staging physicality, foreign-writer isolation, crash-window staging, legacy layout, quarantine staging and compaction dedup all behave correctly under the new stems (the printed actuals are the correct ones), and the same behaviours are re-asserted stem-aware in (s7)/(s8)/(ra). Its collision check — the actual F-1 criterion — now **PASSes** ("org/a/b staged file survived=True, corpus_has_B=True"). No behavioural regression.

## Flags (non-blocking, for the auditor)

1. **Mixed-source orphan attribution** (rd): a hand-crafted file whose records belong to several datasets is re-homed under the first record's stem, so a later purge of that dataset deletes the other datasets' records (permanent, `needs_harvest=False`). Not producible by the writer; documented in the reconcile docstring. Optional hardening: split by `source_dataset` instead of attributing by the first record, or leave mixed files untouched.
2. **Torn-first-line / unreadable staging files are materialized but never re-homed or purged** (re): their records enter the corpus permanently. Not producible by the writer (`_atomic_write_jsonl`), external corruption only. Optional hardening: quarantine such files (rename to `.corrupt`) so the channel is visible.
3. **Stem digest is 40 bits** (`sha256(id)[:10]`): collisions between distinct ids are negligible at corpus scale but not zero; if the auditor wants a hard guarantee, widen to 16 hex chars at the cost of filename length.
4. **Carried iteration-1 flags unchanged by design** (coder correctly reserved them): (a) purge on an all-stale/zero-yield version wipes the last good corpus; (c) compaction O(corpus)×2 per category plus presence rebuild; (d) removal of the defensive race branch (safe — I could not construct a loss path; moots the R-15 pin suggestion); (e) `train_rows`/`eval_rows` = "new corpus rows staged this run" (self-presence rewrites silent); (f) all-duplicate dataset → `YIELD_EXHAUSTED` dead-letter (R-5/R-9) and L-8 concurrency.
5. **DB `sha` after a pre-row-loop failure describes the failed version** (p1): comment added at the LOAD_ERROR site; behaviour unchanged.

## QA artifacts

- `qa_qc/reports/R-2_iter2_verify.py` — 26 checks, all PASS (`FAILURES: 0`)
- `qa_qc/reports/R-2_iter1_collision.py` — replay of the F-1 reproduction (now correct)
- `qa_qc/reports/R-2_iter1_edges.py` — purge-policy edges + sha sentinel (unchanged semantics)
- `qa_qc/reports/R-2_iter1_verify.py` — iteration-1 ratchet; 7 name-pinned FAILs, collision/behavioural checks pass (see note)

VERDICT: PASS