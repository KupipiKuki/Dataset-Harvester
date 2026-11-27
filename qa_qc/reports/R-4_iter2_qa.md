# QA/QC Report — R-4, iteration 2 (re-verification after F-1 rework)

- Task: `R-4 | P0 | Split ownership by sha256(full_code) via SQLite index; dedup duplicate content across datasets/categories | C-4`
- Acceptance criteria (verbatim): "Probe P8 fails-to-reproduce: same code + different headers always lands in the same split; cross-dataset exact duplicates counted and skipped"
- Repo: `O:\Data\Programming\Github\Dataset Harvester`, HEAD `1831c91`, working tree DIRTY (protocol): `gemma_dataset_harvester.py` (+188/−3), `tests/test_remediation_r3.py` (ratified 8/1 hunk), `tests/test_remediation_r4.py` (untracked, 18 tests)
- Verifier: DeepSeek V4.1 Flash 1017 (independent; no source/test edits)

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 51 passed (3 + 17 + 13 + 18) |
| 2 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 findings |
| 3 | Probes per mapping | **PASS** — P8 INFO, P1a/P1b/P1c/P4/P6 INFO, rest BUG-CONFIRMED, tally 7/13, exit 1 expected |
| 4 | Byte-identity / probe integrity | **PASS** — `test_harvester.py`, `test_remediation_r1.py`, `probe_findings.py` identical to 1831c91; r3 diff still exactly the ratified hunk |
| 5 | Scope | **PASS** — only the expected files; cumulative diff +188/−3 (harvester) |
| 6 | Iteration-1 verifier script re-run | **PASS** — `FAILURES: 0`, exit 0 (was 3 failures) |
| 7 | F-1 closure, new adversarial variants (x)(y)(z)(w)(v) | **PASS** — 16/16 acceptance-relevant checks |
| 8 | Coder design notes 1–4 | **Accepted** — note 1 unreachability confirmed and branch is safe if reached; note 2 fallback sane; note 3 bound verified empirically; note 4 correctness-neutral |
| 9 | Acceptance criteria re-audit | **PASS** — both criteria hold, including the cross-category destination case that failed at iter 1 |
| — | Robustness-only check (fi) | **FAIL (non-blocking, flagged)** — claim-before-write leaves a phantom presence row if the file write raises |

**Overall: PASS**, with three non-blocking items for the auditor (§Flags).

---

## Commands run (trimmed evidence)

### 1. Full suite + per-file counts

```
> python -m pytest tests -q
51 passed in 2.14s

> pytest --collect-only
tests/test_harvester.py: 3
tests/test_remediation_r1.py: 17
tests/test_remediation_r3.py: 13
tests/test_remediation_r4.py: 18      (was 14 at iter 1 -> +4: h2, h3, h4, backfill)
```

### 2. Lint

```
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc
pyflakes-exit=0
```

(One finding in **my own** new script — an unused `sqlite3` import — was removed before this run; repo files lint clean.)

### 3. Probes

```
[INFO] P1a … yields 1 record(s) for both schemas
[INFO] P1b … parsed accept=False
[INFO] P1c … header_col=None; normalize_row treats 'null' like None: True
[BUG-CONFIRMED] P2a / P2b / P3            (R-2 territory)
[INFO] P4 … choke point parsed fenced reply
[BUG-CONFIRMED] P5 GEMMA_ERROR / LOAD_ERROR / EMPTY_DATASET (R-5)
[INFO] P6 … ('SCHEMA_INVALID', 0), needs_harvest_on_rerun=True
[BUG-CONFIRMED] P7 … total_records=2, stale_v1=1 (R-2, expected)
[INFO] P8 … header 'variant None' -> train, header 'variant 0' -> eval, same code   <-- R-4
PROBES COMPLETE: 7/13 suspected defects confirmed.    (exit 1, expected)
```

No probe flipped INFO → BUG-CONFIRMED.

### 4. Byte-identity / scope

```
> git diff 1831c91 -- tests/test_harvester.py tests/test_remediation_r1.py qa_qc/probe_findings.py
(empty)

> git diff 1831c91 -- tests/test_remediation_r3.py
@@ -265,7 +265,14 @@  <only the ratified split-agnostic read hunk: 8+/1->

> git status --porcelain --untracked-files=all
 M gemma_dataset_harvester.py
 M tests/test_remediation_r3.py
?? tests/test_remediation_r4.py
?? qa_qc/reports/…   (verifier artifacts only)

> git diff --numstat 1831c91
188  3  gemma_dataset_harvester.py
  8  1  tests/test_remediation_r3.py
```

Item D (ratification check): **no further edits** to any existing test since iteration 1 — the r3 hunk is byte-identical to what I ratified, and `test_harvester.py` / `test_remediation_r1.py` are untouched.

### 5. Iteration-1 verifier re-run

```
> python qa_qc/reports/R-4_iter1_verify.py
[PASS] (a) 500 header variants constant split @0.0/0.05/0.1/0.25/0.5/1.0
[PASS] (b) ratio 0.25 -> 1.0 -> 0.0 leaves each content on its original side; copies [1,1,1,1]
[PASS] (b) cross-category write obeys owner split under flipped ratio
[PASS] (c) one physical copy + duplicates_skipped==1; owner metadata intact; partial overlap OK
[PASS] (d) cross-category content in both dirs on owner's split; ownership not stolen
[PASS] (e) quarantined content leaves no index entry; later fresh identical content claims normally
[PASS] (f) claim survives reopen and is immutable; legacy DB migrates; harvest on migrated DB works
[PASS] (g) content-sha disjointness; 4 distinct contents; every record's side == its claim
[PASS] (h) within-dataset dup rows not double-counted
[PASS] (h2) two datasets in destination category -> physical=1, dups=1, cross_cat=1   <-- was FAIL
[PASS] (h3) repeated cross-category re-harvest appends nothing                            <-- was FAIL
[PASS] (h4) within-dataset dup rows in foreign category written once                      <-- was FAIL
FAILURES: 0        (exit 0; iteration 1 was 3 failures / exit 1)
```

### 6. New adversarial verification — `python qa_qc/reports/R-4_iter2_verify.py`

```
[PASS] (x) 3 datasets bring X-owned content -> 1 copy, dups==2, cross_cat==1
          physical=1, summary={duplicates_skipped:2, cross_category_duplicates:1, train_rows:1}
[PASS] (x) the single copy's writer is the first dataset; python side == physics side
[PASS] (x) content_category has exactly one row for (sha, python)
[PASS] (y) owner re-harvest after sha bump: before=2 after=2 rows, dups=2, state=('HARVESTED',2)
[PASS] (z) iter-1 DB (content_index only) reopened -> backfill mirrors ownership for both contents
[PASS] (z) post-backfill harvest skips (physical=2 unchanged, dups=2, 0 rows written)
[PASS] (z) split ownership untouched by backfill+skip (A=train, B=eval)
[PASS] (w) quarantined foreign-owned content claims no presence row; global claim untouched
[PASS] (v) claim_category_occurrence True once, False after (same handle / other category / reopen; presence writer kept)
[PASS] (n2) global claim in this category, no presence row: stored split used, cross_cat==0, record written
[PASS] (n1) simulated read->claim race: nothing written, 1 skip, no crash (dataset HARVESTED_EMPTY)
[PASS] (n3) backfill does not fabricate a python presence row for the iter-1 foreign write
[PASS] (n3) at most ONE extra copy on upgrade, then stable: copies=2 after upgrade, 2 after 3 more re-harvests
[PASS] (n4) three reopen/backfill cycles leave content_category identical
[PASS] (iv) each content on exactly one side per category; sides agree across python/physics
[PASS] (iv) on-disk side == global claim's split for every content
[NOTE] (fi) simulated write failure propagated; presence_row was already inserted, physical_rows=0
[NOTE] (fi) retry: physical_rows=0, dups=1, state=('HARVESTED', 1) -> phantom_record=True
[FAIL] (fi) [robustness only] retry re-writes the lost record  <-- non-blocking; see Flags
FAILURES: 1 (robustness-only)
```

---

## Per-criterion re-audit

| Acceptance criterion | Verdict | Evidence |
|---|---|---|
| "same code + different headers always lands in the same split" | **PASS** | Probe P8 → INFO; iter-1 check (a) 500 header variants constant at 6 ratios; `is_eval_holdout` (`:735-746`) keys only on `_content_sha256(full_code)`. New check (iv): after a mixed python+physics harvest where `org/a` supplies CODE_A under 3 different headers, every content sits on exactly one side in **each** category and the on-disk side equals the global claim's split. |
| "cross-dataset exact duplicates counted and skipped" | **PASS** | Same-category: iter-1 (c)/(g) unchanged. **Cross-category destination case (iter-1 F-1)**: (h2) 1 copy / dups=1, (h3) no append on re-harvest, (h4) 1 copy / dups=1; new (x) with **three** datasets → `physical=1, duplicates_skipped=2, cross_category_duplicates=1` and exactly one `content_category` row. Root cause fixed by the `(content_sha256, category)` presence ledger (`:306-311`, `:465-489`) consulted pre-freshness (`:869`) with the split owner still living in `content_index` (`:911`). |

## Implementation review (root cause, not probe-shaped patches)

- **Unified dedup key**: dedup now keys on `(sha256(full_code), category)`, independent of the global owner. The previous branch (`claim["first_category"] == category`) — the F-1 root cause — is gone; `content_index` is now used *only* for split ownership, which is the correct separation.
- **Ordering preserved**: presence read at `:869` before `check_freshness` (`:887`); the quarantine path continues at `:893` before either ledger is written → quarantined rows still claim nothing (verified (w)); already-present content is never re-audited (ratified iter-1 behavior).
- **Counter semantics**: `cross_category_duplicates` increments only on the *first* write of foreign-owned content into the category (`:919-920`); subsequent occurrences take the skip branch (`:870-885`) → verified (x)/(h2) `cross_cat==1`.
- **`records_saved` accounting**: `counted_shas` (per dataset per category) plus `presence["first_source_dataset"] == ds_id` means only rows the dataset actually contributed to a category count, and only once — (x), (y), (h) all consistent, no inflation.
- **Backfill** (`:317-325`) is `INSERT OR IGNORE … SELECT` from `content_index`; idempotent (n4: three reopens byte-identical) and it preserves `content_index` untouched (z).
- **No special-casing of probe inputs**, no swallowed exceptions (the new `except`-free paths propagate), no public-behavior change beyond the task: `is_eval_holdout` signature unchanged; `harvest_category` gained two summary keys.
- **New tests are additive and strict**: the 4 new tests assert exact counts (`cross_cat==1`, `dups==1`, one physical copy, `HARVESTED`/`records_saved` values). The 14 iter-1 tests are unchanged — I compared them line-by-line against the iteration-1 transcript (assertions at 158-190, 197-218, 280-319, 325-346, 352-383 are byte-for-byte the same). No assertion was weakened to accommodate the fix.

## Coder design notes 1–4 — assessment

1. **Read-then-claim / "unreachable" defensive branch — claim accepted.** Between the presence read (`:869`) and the insert (`:895`) only `check_freshness` executes, and datasets are processed sequentially in one process; the same content appearing twice hits the presence read first, so the `claim_category_occurrence() is False` branch is indeed unreachable single-process. I also forced the branch by pretending the read missed a concurrent claim (n1): the outcome is safe — nothing written, one `duplicates_skipped`, no crash, dataset `HARVESTED_EMPTY` when a foreign writer won. *Gap:* the branch has **no repo test** (nothing in `tests/` exercises `rowcount == 1` returning False); my n1 simulation would lift cleanly into `tests/test_remediation_r4.py`. Minor, flagged.
2. **`claim.first_category == category` with no presence row — sane fallback.** Verified (n2): stored split honoured, `cross_category_duplicates` stays 0, record written. This path is reachable only through direct `claim_content` API use (or a claim inserted after the last backfill), and the behavior is exactly what a backfill-less upgrade should do.
3. **Backfill drift "at most once more" — bound holds.** Constructed the worst case (iter-1 `content_index` claim for physics + an iter-1 foreign copy already in `python/train.jsonl`, no presence row): after upgrade the python harvest writes exactly one additional copy (2 total), and three further re-harvests with sha bumps add nothing (n3). The bound is structural: the presence row is created by the first post-upgrade write, and every later occurrence is skipped. Pre-existing duplicated lines in iter-1 output files are **not** cleaned (append-only by design) — correctly deferred to R-2.
4. **Backfill on every open, no `PRAGMA user_version` gate — correctness-neutral.** Verified (n4) and reasoned: `INSERT OR IGNORE … SELECT` cannot change state after the first run, only cost O(rows) per `HarvesterStateDB(...)`. Fine to defer; suggest recording it as a perf item for the auditor (bounded by corpus size, not dataset count).

## Flags (non-blocking, for the auditor)

1. **F2-1 (low/medium) — phantom presence row if the output write fails after the claim.** `qa_qc/reports/R-4_iter2_verify.py` check (fi): with `json.dumps`/`f.write` injected to raise, the `content_category` row is already committed (presence inserted at `:895`, write at `:926-931`). On retry the harvest skips the content (`duplicates_skipped=1`), records `('HARVESTED', 1)` while **zero** rows exist on disk; the loss survives sha changes because the presence key is content-only, and `record_result` is never reached on the failing run. This is inherent to the claim-before-write ordering I prescribed in iter 1 (claiming after the write trades this for duplicate-on-crash), and only triggers on I/O failure. Recommended cheap hardening: wrap claim+write so that an exception deletes the presence row before re-raising (or fold into R-2's output rebuild). Not an acceptance-criteria violation → not blocking.
2. **F2-2 (low) — defensive race branch untested** (see note 1). Suggest a regression test that injects a missed read.
3. **Carried: all-duplicate dataset → `YIELD_EXHAUSTED` dead-letter** (iter-1 flag 3) — unchanged by design, `R-4_iter1_dup_dataset_probe.py` still reproduces; belongs to R-5/R-9 (suggest `HARVESTED_DUP_ONLY`).
4. **Carried: `records_saved` means "records present in corpus"** — now documented in code comments (`:874-882`); auditor should record the semantic in the audit report so R-2/R-5 don't misread it.
5. **Carried: L-8 concurrency** (lookup-then-insert not atomic; two processes can double-write / split-straddle) — commented at `:517-519`; out of scope.

## Regression notes

- P1a/P1b/P1c/P4/P6 remain INFO; P2a/P2b/P3/P5×3/P7 remain BUG-CONFIRMED (owners R-2/R-5 unchanged). No probe flipped to BUG-CONFIRMED.
- No existing test weakened; no probe or harness file edited; no source outside `gemma_dataset_harvester.py` touched.
- Net effect of the rework on the previously ratified behaviors: none — all iter-1 checks still green, including split stability under ratio flips and quarantine-never-claims.

## QA artifacts

- `qa_qc/reports/R-4_iter2_verify.py` — 17 adversarial checks (16 acceptance-relevant PASS; (fi) robustness-only FAIL)
- `qa_qc/reports/R-4_iter1_verify.py` — re-run: `FAILURES: 0`, exit 0
- `qa_qc/reports/R-4_iter1_dup_dataset_probe.py` — unchanged carried flag

VERDICT: PASS