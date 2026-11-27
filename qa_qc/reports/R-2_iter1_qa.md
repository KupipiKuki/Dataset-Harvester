# QA/QC Report — R-2, iteration 1

- Task: `R-2 | P0 | Versioned outputs: per-(dataset, sha) staging files + compaction into splits; add sha, harvested_at to every record; purge superseded staging on re-harvest | C-2`
- Acceptance criteria (verbatim): "Re-harvest after SHA change leaves **zero** stale-v1 rows (probe P7 scenario as a regression test); every record has non-empty `sha`"
- Binding handoff from the R-4 auditor (acceptance-level): (a) claim↔write atomicity; (b) legacy-tree migration with content-hash dedup + phantom-presence repair; (c) `PRAGMA user_version` gating of the R-4 backfill; (d) quarantine idempotency.
- Repo: `O:\Data\Programming\Github\Dataset Harvester`, HEAD `2927d05`, tree DIRTY: `gemma_dataset_harvester.py` (+650/−193), `tests/test_remediation_r4.py` (+55/−14), `tests/test_remediation_r2.py` (new, 19 tests). Nothing committed; repo root free of `.db`/`.jsonl` artifacts.
- Verifier: DeepSeek V4.1 Flash 1017 (independent; no source/test edits).

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 70 passed (3+17+19+13+18) |
| 2 | byte-identity (`test_harvester.py`, `r1`, `r3`, probes) vs 2927d05 | **PASS** — all empty diffs |
| 3 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 findings |
| 4 | Probes per mapping | **PASS** — P7 INFO (`stale_v1=0`, `sha/version=True`), P8 INFO, tally 6/13, confirmed set exactly {P2a,P2b,P3,P5×3} |
| 5 | Scope | **PASS** — only the 3 expected files; no DB/JSONL leakage at repo root |
| 6 | Deviations E-1/E-2 | **RATIFIED** — edits confined to those 2 tests, old expectations genuinely contradicted the handoff, new ones pin it, other 16 r4 tests untouched |
| 7 | Firsthand (a)–(l): P7 end-to-end, staging, unchanged-content trap, dropped content, crash windows, phantom repair, legacy migration, quarantine idempotency, user_version, dedup authority, R-4 invariants, ordering | **PASS** — 28/28 checks |
| 8 | Firsthand (m): staging-filename sanitization collision | **FAIL** — see F-1 |
| 9 | Root-cause spot checks | **PASS** except the collision claim, which is factually wrong (F-1) |

**Overall: FAIL** — one blocking defect (F-1). Everything else in the remediation is solid: both acceptance criteria and all four handoff items (a)–(d) are verified, and the R-4 phantom-presence flag I raised is closed.

---

## Commands run (trimmed evidence)

### 1. Suite + scope

```
> python -m pytest tests -q
70 passed in 8.20s
per-file: test_harvester 3, test_remediation_r1 17, test_remediation_r2 19, test_remediation_r3 13, test_remediation_r4 18

> git diff 2927d05 -- tests/test_harvester.py tests/test_remediation_r1.py tests/test_remediation_r3.py qa_qc/probe_findings.py
(empty)

> git status --porcelain --untracked-files=all
 M gemma_dataset_harvester.py
 M tests/test_remediation_r4.py
?? tests/test_remediation_r2.py
?? qa_qc/reports/… (verifier artifacts)

> git diff --numstat 2927d05
650  193  gemma_dataset_harvester.py
 55   14  tests/test_remediation_r4.py

root listing: no *.db, no harvested_datasets/, no *.jsonl/tmp artifacts
```

### 2. Lint

```
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc
pyflakes-exit=0
```

(Two findings in my own new scripts — unused imports — were removed before this run.)

### 3. Probes

```
[INFO] P1a / P1b / P1c / P4 / P6        (retired by R-1/R-3 — unchanged)
[BUG-CONFIRMED] P2a / P2b / P3          (other findings — slicer/freshness, untouched here)
[BUG-CONFIRMED] P5 GEMMA_ERROR / LOAD_ERROR / EMPTY_DATASET
[INFO] P7 ... total_records=1, stale_v1=0, records carry sha/version=True     <-- R-2 fixed
[INFO] P8 ... header 'variant None' -> train, header 'variant 0' -> eval
PROBES COMPLETE: 6/13 suspected defects confirmed.        (exit 1, expected)
```

Confirmed set is exactly `{P2a, P2b, P3, P5×3}`; no INFO → BUG-CONFIRMED regression.

### 4. Deviations E-1 / E-2 — ratification ruling

`git diff 2927d05 -- tests/test_remediation_r4.py` contains **exactly two hunks**, one per flagged test; the other 16 r4 tests are byte-identical, r4 still collects 18 tests.

**E-1 — `test_quarantined_stale_records_never_claim_the_content_index` (quarantine lines 2 → 1): RATIFIED.**
The old assertion (`== 2`) encoded append-only accumulation of duplicate quarantine lines, which handoff (d) explicitly forbids; the new assertion (`== 1`) pins idempotency. The test's original intent is intact and still asserted: `res1["quarantined"] == 1`, `res2["quarantined"] == 1`, `res2["duplicates_skipped"] == 0`, and `db.lookup_content(_sha(stale)) is None` (never claimed). I reproduced the new behaviour independently (§6(h): 1 line across same-sha re-run and sha change). Nothing else was weakened.

**E-2 — `test_content_category_backfill_for_midflight_dbs`: RATIFIED.**
Old construction (`claim_content` on a fresh DB) can no longer represent a mid-flight DB because fresh DBs are versioned at creation (handoff (c)); the new construction creates a genuine `user_version=0` DB with a `content_index` table and no presence ledger. The old behavioural tail ("skip + empty files") *was* the phantom-presence loss vector; the new tail asserts the handoff (b) outcome — content physically written exactly once on the preserved owner's split, `sha` present, `records_saved == 1`, and presence reconciled to the physical corpus. I verified both halves independently (§6(f) phantom repair, §6(g)/(i) backfill gating) — the new expectations match the code and the handoff, not a weakened substitute.

---

## Per-criterion audit

| Criterion | Verdict | Evidence |
|---|---|---|
| "Re-harvest after SHA change leaves **zero** stale-v1 rows" | **PASS** | Probe P7 → `[INFO] … stale_v1=0, records carry sha/version=True`. Firsthand (a): v1 harvest → v2 sha-bump with changed content → corpus = 1 record, 0 stale-v1, exactly the v2 row; staging physically replaced (b). Also verified the harder variants: unchanged content survives the bump exactly once with the new revision sha (c); a v1-only record disappears from the corpus (d); the crash window that leaves two staging versions self-heals to the new version only (e). |
| "every record has non-empty `sha`" | **PASS** | (a) all materialized records have a non-empty `sha` and a parseable ISO `harvested_at`; stamped sha == the dataset revision. (g) legacy records get `sha`/`harvested_at` from the state DB. (h) quarantine records stamped. Edge probe `p3`: upstream sha `None` → sentinel `unknown` (non-empty), replaced by the real sha on the next version. |
| handoff (a) claim↔write atomicity (no phantom presence) | **PASS** | Ordering trace (l): `staging write → purge → record_result` in exactly that sequence. Code: `pending_records` buffered in the row loop, `_atomic_write_jsonl` (temp + flush + fsync + `os.replace`, `:900-913`) at `:1372-1375`, `_purge_superseded_staging` at `:1380`, claims at `:1383-1384`. My R-4-iter2 failure injection now shows `presence_row=None` after the failed write and the retry re-writes the record (`phantom_record=False`) — my earlier phantom flag is **closed**. (f): a hand-inserted presence row with no physical backing is deleted by compaction and `content_index` is untouched. |
| handoff (b) legacy-tree migration with content-hash dedup + phantom repair | **PASS** | (g): I built an append-era tree myself (duplicate corpus lines, a separate eval dataset, duplicate sha-less quarantine lines) over a pre-R-2 DB. Result: 3 corpus records with per-content count 1, stamped from the DB (`legacySha`/`legacySha2`, DB `updated_at`), quarantine deduped to 1 line, staging strictly per-(dataset, sha) (`org_legacy@legacySha.jsonl`, `org_legacy2@legacySha2.jsonl`, `quarantine/org_legacy@legacySha.jsonl`); one-shot flag honoured — a later sha-less line is **not** re-ingested. Phantom presence repaired (f). |
| handoff (c) `PRAGMA user_version` gating | **PASS** | (i): fresh DB is `user_version == SCHEMA_VERSION == 2`; a pre-R-2 DB (`user_version 0`, `content_index` rows, no presence table) backfills once and bumps to 2; after wiping `content_category` and reopening, the backfill does **not** re-run (no phantom re-creation). Code `:350-359`; test `test_pre_r2_db_backfills_exactly_once_and_bumps_version`. |
| handoff (d) quarantine idempotency | **PASS** | (h): stale row harvested at sha1, re-run at the same sha (`HARVESTED_EMPTY` re-eligible) and re-run at sha2 → `quarantine.jsonl` holds exactly 1 line throughout, one quarantine staging file for the current revision. Old superseded quarantine staging purged with the corpus class (`_purge_superseded_staging` covers both dirs, `:928-935`). |

## Firsthand verification details — `qa_qc/reports/R-2_iter1_verify.py` (30 checks, 29 PASS)

```
[PASS] (a) zero stale-v1 rows / only v2 rows; sha + parsed harvested_at on every record; sha == revision
[PASS] (b) superseded staging gone, new present, no .tmp leftovers
[PASS] (c) unchanged content survives the bump exactly once (per_content [1,1], HARVESTED/2, sha2)
[PASS] (c) foreign writer does not resurrect/park content in its own staging file
[PASS] (d) v1-only content gone; content_index claim persists; v3 return lands on the SAME split under ratio 0.0
[PASS] (e) crash between staging write and purge: both files + DB on old revision -> next run self-heals (one file, new corpus)
[PASS] (e) torn materialized file heals from staging (materialized == staging content set)
[PASS] (f) phantom presence row repaired; content_index rows 1 -> 1
[PASS] (g) legacy migration dedup/stamping/quarantine/one-shot (details above)
[PASS] (h) quarantine idempotency (1,1,1 lines)
[PASS] (i) user_version fresh=2, pre-R-2 backfilled once -> 2, no re-backfill after the bump
[PASS] (j) duplicate line injected into staging collapses to one materialized row (staging still 2)
[PASS] (k) ratio flip 1.0 -> 0.0 never reshuffles claims (all stay eval)
[PASS] (k) content-sha train/eval disjointness in python AND physics; sides == content_index splits
[PASS] (l) order: stage org_ord@sha1.jsonl -> purge org/ord -> record_result org/ord
[PASS] (l) compaction/rebuild leaves content_index byte-identical
[PASS] (m) documented non-injective sanitization reproduces (org/a_b == org/a/b)
[FAIL] (m) sanitization collision deletes a distinct dataset's staged content
FAILURES: 1
```

## Root-cause spot checks (code read)

- `_atomic_write_jsonl` (`:900-913`): temp + `flush` + `os.fsync` + `os.replace` — genuine atomic/durable write; torn-file healing confirmed (e).
- Purge ordering (`:1370-1401`): staging write → purge → `record_result`, traced at runtime (l) and consistent with the crash-window self-heal (e).
- `_reconcile_staging_versions` (`:938-967`): only deletes when the DB records `HARVESTED` at a different revision **and** the authorized file exists (conservative); verified by the crash replay (e).
- `rebuild_category_presence` (`:563-580`) touches only `content_category` (DELETE by category + reinsert); `content_index` untouched (l) — split stability is preserved.
- Compaction split assignment (`:1087-1094`) reads `content_index` exclusively for claimed content and claims claimless legacy content under the current ratio; split never derives from the record header or a re-hash against the ratio for claimed content (k).
- Self-presence rewrite guard (`:1318`) is keyed on `presence["first_source_dataset"] == ds_id`, so a foreign writer cannot re-stage another dataset's content (c).
- Defensive claim-race branch removed: no `claim_category_occurrence() is False` path exists any more; the claim loop cannot fail single-process, so nothing is lost (my iter2 race simulation now simply writes the record because the phantom presence row is repaired first) — see flags.
- Sanitization: `_sanitize_dataset_id` (`:811-825`) and the purge glob (`:926-931`) are **not** injective, and the docstring's mitigation claim is wrong — F-1.

---

## Blocking failure

### F-1 — staging filenames are not injective, so "purge superseded staging" deletes a *different* dataset's current staging (silent corpus data loss)

The staging key is `f"{_sanitize_dataset_id(ds_id)}@{sha}"`, and `_sanitize_dataset_id` collapses every run of `[^A-Za-z0-9._-]+` to `_`. Two valid Hub ids can therefore share one staging stem, e.g. `"org_a/model"` and `"org/a_model"` → both `"org_a_model"`. `_purge_superseded_staging` globs `<stem>@*.jsonl` and deletes everything except the current revision, regardless of which dataset wrote it.

Reproduction (`qa_qc/reports/R-2_iter1_collision.py`, verbatim output):

```
sanitize('org_a/model') = 'org_a_model'
sanitize('org/a_model') = 'org_a_model'
collision = True

After run 1 (A then B):
  staging=['org_a_model@shaB.jsonl']  corpus=['def sub(a: i']
  db=[('org/a_model','shaB','HARVESTED',1), ('org_a/model','shaA','HARVESTED',1)]

After run 2 (A sha-bumped; B unchanged and skipped by needs_harvest):
  staging=['org_a_model@shaA2.jsonl']  corpus=['def add(a: i']
  db=[('org/a_model','shaB','HARVESTED',1), ('org_a/model','shaA2','HARVESTED',1)]

B's content still materialized: False
B needs_harvest (unchanged sha): False
B DB row: status=HARVESTED sha=shaB records_saved=1
```

Consequences:
1. In run 1 the **second** dataset's purge deletes the first dataset's freshly written staging file, so dataset A's record never reaches the corpus although its DB row says `HARVESTED`, `records_saved=1` — this breaks the ratified "`records_saved` = records of this dataset present in the corpus" semantic and the task-verbatim requirements "per-(**dataset**, sha) staging files" and "purge **superseded** staging" (A's staging was not superseded).
2. B's content is now gone from the corpus and B is `HARVESTED` at its current sha, so `needs_harvest` is `False` forever until the upstream revision changes: silent, permanent loss with no self-heal (reconcile only sees the surviving file).
3. The coder's documented mitigation ("a collision only matters when the colliding datasets also share a sha, and the per-content compaction dedup then absorbs the duplicate lines anyway", `:819-822`) is **false**: with different shas the collision deletes data before compaction ever sees it; the same-sha case only merges.

Required change:
1. Make the staging key injective, e.g. add a stable digest of the raw id to the stem:
   `stem = f"{_sanitize_dataset_id(ds_id)}__{hashlib.sha256(ds_id.encode('utf-8')).hexdigest()[:10]}"`, file `f"{stem}@{_dataset_sha_key(sha)}.jsonl"`; derive an `_staging_stem(dataset_id)` helper and use it in `_corpus_staging_path`, `_quarantine_staging_path`, `_purge_superseded_staging`'s prefix, and `_reconcile_staging_versions`'s authorized-file probe. (`_staging_sha_key_from_name`'s `@` split keeps working.)
2. Replace the false docstring claim in `_sanitize_dataset_id` with the actual guarantee (uniqueness of the staging stem) or delete it.
3. Add a regression test: two colliding ids (`"org_a/model"`, `"org/a_model"`) with different shas harvested into one category → both contents materialized, both staging files exist; re-harvest one at a new sha → the other's content and staging survive, and `records_saved` matches corpus presence for both.
4. Update the r2 tests that hard-code staging filenames (`org_ds@sha1.jsonl`, `org_geom@sha2.jsonl`, `test_dataset_id_sanitized_deterministically_in_staging_paths`, …) to go through the helper.

---

## Non-blocking flags (for the auditor)

1. **Purge on an all-stale / zero-yield version destroys the last good corpus** (`qa_qc/reports/R-2_iter1_edges.py`, p2): v1 good → v3 where every row is stale → staging `[]`, corpus `[]`, DB `HARVESTED_EMPTY`. This is the declared policy ("version-bump-to-zero-rows DOES purge") and matches "purge superseded staging", but a transient upstream regression can therefore wipe a category's rows for that dataset (recoverable only once the upstream revision changes). Pre-row-loop failures are safe (p1: `LOAD_ERROR` on v2 leaves `org_p@sha1.jsonl` and the v1 corpus intact), which is good. Consider making the purge conditional on a `HARVESTED` (non-zero-yield) outcome, or keeping the previous version until a version yields rows.
2. **DB `sha` after a pre-row-loop failure describes the failed version, not the corpus** (p1: status `LOAD_ERROR: gated 401`, `sha=sha2`, corpus still sha1). Harmless today (reconcile only acts on `HARVESTED`; `needs_harvest` re-runs), but the row no longer describes the on-disk version — worth documenting.
3. **Compaction cost**: two full corpus scans (read all staging, rewrite three files) per category per run, plus a presence-ledger rebuild; O(corpus) each. Fine at current volume; flag as a scaling item.
4. **Defensive race branch removed**: acceptable — under stage-then-claim the post-read claim can't fail single-process, and compaction derives presence from the corpus, so I could not construct a loss path. This moots the R-15 "pin the race branch" suggestion; record that in the audit report.
5. **`train_rows`/`eval_rows` are now "new corpus rows staged this run"** (self-presence rewrites are silent). Documented in code; record the semantic change alongside the R-4 `records_saved` note.
6. **Carried R-4 items**: all-duplicate dataset → `HARVESTED_EMPTY` → `YIELD_EXHAUSTED` dead-letter (unchanged; R-5/R-9), and L-8 concurrency remains out of scope. Quarantine-class staging collision shares F-1's root cause.
7. **Legacy corpus/quarantine overlap**: migration keeps a legacy quarantine line for content that is also a live corpus record (both are ingested into their own class and compaction does not cross-dedup). Quarantine is never trained on, so this is hygiene only — noted, not tested as a defect.

## Regression notes

- My R-4 iteration-2 script's failures against this tree are all *superseded expectations*, not regressions: (z)/(n3)/(n4) assumed the every-open backfill (now intentionally user_version-gated and presence-derived), (n1) assumed a defensive race branch (now intentionally removed + phantom repair), (fi) now passes the opposite way (`phantom_record=False`). My R-4 iteration-1 script still reports `FAILURES: 0`.
- No existing test was weakened; only the two ratified r4 hunks changed, and the new r2 tests are strict (exact counts, crash windows, one-shot gating).
- P7 → INFO with `stale_v1=0`; P8 remains INFO; the other six assertions remain confirmed.

## QA artifacts

- `qa_qc/reports/R-2_iter1_verify.py` — 30 checks (29 PASS; (m) FAIL = F-1)
- `qa_qc/reports/R-2_iter1_collision.py` — focused collision reproduction
- `qa_qc/reports/R-2_iter1_edges.py` — purge-policy edges + sha sentinel

VERDICT: FAIL