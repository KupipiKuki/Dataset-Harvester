# NEAR-2 iteration 1 — QA/QC verification report

Verifier: independent QA/QC (not the coder). Repo: `O:\Data\Programming\Github\Dataset Harvester`.
Base commit of the task: `cb5d1ca` ("tooling: reproducible near-duplicate meter").
Working tree at verification time: 6 tracked files modified + 2 untracked (see §6).
Python 3.14.6, Windows. No source or test file was modified by this verification;
all one-off scripts were written to `%TEMP%\near2_qa\` and the repository was only
read (one re-compaction was executed on a TEMP copy of the staging tree + the
backup DB).

---

## 0. Summary of what the task actually claims

Task statement (as given to the verifier):

> Eliminate near-duplicate split leakage by assigning split ownership at the
> **canonical content** level (formatting variants follow their first-seen
> owner's split), without deleting records or changing `full_code`/exact dedup.
> **Stated acceptance:** `python qa_qc/near_dup_measure.py
> harvested_datasets/python` reports **0 cross-split pairs** (the NEAR-1
> measurement was 69).

Coder's declared deviations (from `qa_qc/reports/NEAR-2_iter1_coder.md`):
1. `tests/test_remediation_r13.py:856` — `SCHEMA_VERSION == 5` → `== 6`.
2. `tests/test_remediation_r15.py:1371` — "only new table" set pin extended with
   `canonical_owner`.
3. **The acceptance number is 60, not 0**: 69 = 9 same-canonical-key + 60
   token-differing, before; after 60 = 0 same-canonical-key + 60 token-differing.

Everything below verifies those three statements independently.

---

## 1. Mandatory battery

| # | Command | Expected | Observed | Verdict |
|---|---------|----------|----------|---------|
| 1 | `python -m pytest tests -v` | 659 passed / 1 skipped | **659 passed, 1 skipped in 75.90s** | PASS |
| 2 | `python -m pyflakes gemma_dataset_harvester.py tests` | 0 findings | **exit 0, no output** (also clean with `qa_qc/{near_dup_measure,probe_findings,tree_audit,run_battery}.py`) | PASS |
| 3 | `python qa_qc/probe_findings.py` | 0/13 confirmed, default exit 1 | **13× `[INFO]`, `PROBES COMPLETE: 0/13 suspected defects confirmed.`, exit 1** | PASS |
| 3b | `python qa_qc/probe_findings.py --expect-fixed` | exit 0 | **`SENTINEL: all probes fixed (0 confirmed) - exit 0`** | PASS |
| 4 | `python qa_qc/tree_audit.py --expect "<real change set>"` | PASS | See §6 | PASS (one orchestrator-owned file outside the coder's set — expected) |
| 5 | Falsification at `cb5d1ca` | 17 failed / 0 passed | **17 failed in 0.77s, 0 passed** | PASS |

No probe that was previously `INFO` flipped to `BUG-CONFIRMED` → **no regression**.
The probe suite is untouched by the diff (the module diff contains no probe-file
changes and `qa_qc/probe_findings.py` is byte-identical to HEAD — §6).

Verbatim probe output (all 13 `INFO`, none `BUG-CONFIRMED`):

```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: bool schema yields 1 record(s); string 'false' schema yields 1
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: parsed accept=False (must be literal False to reject)
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record: choke-point header_col=None (must be None); normalize_row treats 'null' like None: True
[INFO] P2a decorated function sliced WITHOUT its decorator (semantics change): sliced code starts: '@functools.lru_cache(maxsize=32)'
[INFO] P2b async def functions are never harvested (only ast.FunctionDef checked): slice_python_functions(async src) == []
[INFO] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' in a docstring: fresh=True, reasons=[]
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping; raw json.loads crashes on typical LLM output: choke point parsed fenced reply: accept=True, target_col='content'
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=False
[INFO] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=False
[INFO] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run (no backoff/cap): needs_harvest=False
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: status/records=('SCHEMA_INVALID', 0), needs_harvest_on_rerun=True
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist in output files (append-only, no versioning): total_records=1, stale_v1=0, records carry sha/version=True
[INFO] P8 identical full_code with different headers lands in BOTH splits (content-hash uses header+code): header 'variant None' -> train, header 'variant 0' -> eval, same code
PROBES COMPLETE: 0/13 suspected defects confirmed.
```

---

## 2. Decomposition of the 69 → 60 (the core of this verification)

All numbers below were produced by an **independent** script
(`%TEMP%\near2_qa\decompose.py`) that re-implements the meter's candidate-pair
semantics (importing `qa_qc/near_dup_measure.py` so the candidate set is
identical) and then classifies every cross-split pair by
`gh._canonical_content_key` equality. The backup corpus was used read-only.

### 2.1 The meter on the pre-compaction backup

```
python qa_qc/near_dup_measure.py "$env:TEMP\near2_backup"
{ "records": 13657, "candidate_pairs": 4303, "pairs_ge_0.9": 94,
  "pairs_threshold_to_0.9": 178, "threshold": 0.8, "cross_split_pairs": 69 }
```
→ **69 confirmed**, identical to the NEAR-1 measurement.

### 2.2 The meter on the current corpus

```
python qa_qc/near_dup_measure.py harvested_datasets/python
{ "records": 13657, "candidate_pairs": 4303, "pairs_ge_0.9": 94,
  "pairs_threshold_to_0.9": 178, "threshold": 0.8, "cross_split_pairs": 60 }
```
→ **60 confirmed**; `records`, `candidate_pairs`, `pairs_ge_0.9` and
`pairs_threshold_to_0.9` are **unchanged** (no record deleted, no near-dup pair
destroyed — only the split boundary moved).

### 2.3 Same-canonical-key vs token-differing

| Measurement | Before (backup) | After (current) |
|---|---|---|
| cross-split pairs (meter, J≥0.8) | **69** | **60** |
| — sharing the **same** `_canonical_content_key` | **9** | **0** |
| — **token-differing** (different canonical key) | **60** | **60** |
| canonical-key groups that straddle train/eval (corpus-level, all records) | **4** | **0** |
| canonical-key groups total / multi-member groups / records in multi groups | 13,636 / 11 / 32 | 13,636 / 11 / 32 |

Independent corroboration of the "4 → 0" corpus-level view
(`%TEMP%\near2_qa\corpus_paths.py`):

```
== BACKUP   records=13657  path histogram {'token': 13655, 'fallback:TokenError': 2}
            canonical-key groups 13636  multi-member groups 11  MIXED-path groups 0  straddling groups 4
== CURRENT  records=13657  path histogram {'token': 13655, 'fallback:TokenError': 2}
            canonical-key groups 13636  multi-member groups 11  MIXED-path groups 0  straddling groups 0
```

**The coder's characterization is exact and reproducible: 9 in-scope pairs before,
0 in-scope pairs after; the 60 residuals are the same token-differing set before
and after.**

### 2.4 The 9 in-scope pairs (all formatting variants) — sample

All 9 are the `factorial` family, e.g.

```
J=1.0000 train ronantakizawa/python-code-instructions-japanese
         'def factorial(n): \n    if n == 0: \n        return 1 \n ...'      (trailing spaces)
   vs  eval Arjun-G-Ravi/Python-codes
         'def factorial(n):\n  if n == 0:\n    return 1\n  else: ...'          (2-space indent)
```

The 11 multi-member canonical groups and the 5 records that moved (every one a
non-owner member of a group whose first-seen owner is in `train`):

| canonical key (12 hex) | size | before splits | after splits | DB owner | staging-order first record |
|---|---|---|---|---|---|
| e3b0c44298fc | 8 | train×7, **eval×1** | train×8 | b881d7d8 | b881d7d8 |
| 3655d520ffaa | 6 | train×4, **eval×2** | train×6 | ba07ef7b | ba07ef7b |
| 6b08145a9320 | 2 | train×2 | train×2 | d8793e37 | d8793e37 |
| aa4a1cc6b312 | 2 | train×2 | train×2 | bdc2f559 | bdc2f559 |
| 5f67fb6b1b8b | 2 | train, **eval** | train×2 | 42a41aac | 42a41aac |
| db560a21b3c8 | 2 | train×2 | train×2 | e5d66b54 | e5d66b54 |
| 9daa0a85233b | 2 | train×2 | train×2 | 7033610c | 7033610c |
| c2ec78356554 | 2 | train, **eval** | train×2 | 9193b20d | 9193b20d |
| eb86b30d1bac | 2 | train×2 | train×2 | b99179a7 | b99179a7 |
| 8540d94b6b45 | 2 | train×2 | train×2 | 1d6182ac | 1d6182ac |
| 477c6a5994ed | 2 | train×2 | train×2 | 9ae507e9 | 9ae507e9 |

`violations: NONE` — for every group the live DB's `canonical_owner` row equals
the staging-order first-seen record, and every member carries the owner's split.

### 2.5 Residual examples (token-differing, first differing line shown)

```
J=0.9688  jtatman/python-github-code-instruct-filtered-5k[train] vs [eval]
    line 9  train: '\tresult.template = "object/.../shared_clothing_armor_mandalorian_bracer_r.iff"'
            eval : '\tresult.template = "object/.../shared_clothing_dress_formal_26.iff"'
J=0.9531  code-rag-bench/github-repos-python[train] vs [eval]
    line 0  train: 'def _zeros(default_dtype):'
            eval : 'def _ones(default_dtype):'
J=0.9375  jtatman/python-github-code-instruct-filtered-5k[train] vs [eval]
    line 0  train: 'def extractJstranslationBlogspotCom(item):'
            eval : 'def extractOrtatranslationsBlogspotCom(item):'
```

These are **different programs / different data**, not formatting variants: a
renamed identifier, a renamed function, and a parser template that references a
different asset file. No canonical-content (exact-token) rule can unify them.

---

## 3. Independent helper-boundary tests

`%TEMP%\near2_qa\boundaries.py` — **47 checks, 47 PASS** (the only stderr noise
was a Windows file-lock during my own `TemporaryDirectory` cleanup; every check
printed PASS; re-running with `ignore_cleanup_errors` is cosmetic).

| Group | Checks | Result | Evidence |
|---|---|---|---|
| (a) whitespace / indent / comment / blank-line variants → same key | 11 | PASS | base, double-indent, tab-indent, leading-2-spaces, spaces-around-newlines, CRLF, blank-lines, leading-comment, inline-comment, trailing-comment, no-trailing-newline — all 11 → one key `2961b5dde472…` |
| (b) string-literal difference → different key | 5 | PASS | `'a'` vs `'b'`; `"a"` vs `'a'`; `"1"` vs `1`; `"a" "b"` vs `"ab"`; two different URLs |
| (c) identifier difference → different key | 5 | PASS | renamed function, renamed variable, `+` vs `-`, `if` vs `while`, case difference |
| (d) non-Python prose → stable fallback | 7 | PASS | prose with an unmatched quote → documented fallback = sha256 of whitespace-normalized text; whitespace-variant prose → same key; plain prose → **token** path (documented asymmetry); empty / whitespace-only stable; fallback key space disjoint from token key space |
| (e) purity / idempotence | 12 | PASS | repeated calls identical on 7 texts; no global-state leakage after interleaving other inputs; key is 64-hex sha256 |
| schema/migration | 12 | PASS | see §5 |

**Path map observed** (tokenize vs fallback):

```
path=token                 key=2961b5dde472  'def add(a, b):\n    return a + b\n'
path=token                 key=2961b5dde472  '  def add(a, b):\n    return a + b\n'   <- variant unifies
path=fallback(TokenError)  key=27f388d79e65  "What is the capital of France? It's Paris."
path=token                 key=ec97e36061aa  'The quick brown fox jumps over the lazy dog.'
path=fallback(TokenError)  key=e624178e19e8  "s = 'unterminated"
path=fallback(IndentationError) key=bf3450f3e4e2  'if x:\n    y = 1\n  z = 2\n'
```

**Limitation found (not a contract violation, disclosed by the coder):** the
token path and the fallback path are *disjoint key spaces*, so a text whose
formatting variant is tokenizer-hostile (e.g. an inconsistent dedent →
`IndentationError`) does not unify with its tokenizable twin. Corpus impact:
**2 of 13,657 records** take the fallback path (both `dipesh/python-code-ds-mini`
prose, one in train / one in eval, different canonical keys), and **0 canonical
groups mix the two paths** — so the hole is not exercised by the corpus. The
task contract is "formatting variants of the same code", and the corpus is
AST-verified, so every corpus record is on the token path.

---

## 4. Compaction invariants (real corpus)

`%TEMP%\near2_qa\invariants.py` + `invariants2.py` — **33 checks, 31 PASS on the
first run; the 2 FAILs were bugs in MY script** (an inverted set comparison and
an inverted dict in the owner lookup), re-verified as PASS in `invariants2.py`.
Final state: **all invariants hold**.

| Invariant | Expected | Observed | Verdict |
|---|---|---|---|
| Record count unchanged | 13,657 | before 12,302+1,355=13,657 → after 12,307+1,350=**13,657** | PASS |
| No deletion / no addition | identical content-sha multiset | only_before=0, only_after=0 | PASS |
| Exact-content dedup unchanged | no sha twice; train∩eval=∅ | train 12,307 distinct, eval 1,350 distinct, **intersection 0** | PASS |
| Unique records keep their pre-change split | 0 violations | **0 violations** (every changed record is a member of a multi-member group) | PASS |
| Shared-key groups unified | 1 split per group | **0 violating groups** | PASS |
| First-owner-wins | owner keeps its split | **0 violations**; DB owner == staging-order first record for all 11 groups | PASS |
| Moved records | eval→train only | **5 moved, all eval→train** | PASS |
| `quarantine.jsonl` byte-identical | identical bytes | `1298b0fa4d628303…` before == after | PASS |
| Re-compaction reproduces the live corpus | byte-identical | train `90b6bda10a95f021…` == live, eval `9ecf2a593635478f…` == live (re-compacted from the **backup DB** + the staging tree) | PASS |
| Second compaction idempotent | byte-identical | train/eval byte-identical; `canonical_owner` stable 13,636 → 13,636; recomp owners == live DB owners | PASS |
| Live DB `canonical_owner` | 13,636 rows, all distinct | 13,636 rows, 13,636 distinct owner shas, key set == corpus canonical-key groups | PASS |

The re-compaction is the strongest single piece of evidence: starting from the
pre-change DB (`$env:TEMP\near2_backup\harvester_state.db`) and the staging
tree, one compaction reproduces the live `train.jsonl`/`eval.jsonl` **byte for
byte**, and a second compaction changes nothing.

---

## 5. Schema / migration

| Check | Observed | Verdict |
|---|---|---|
| Fresh DB → `PRAGMA user_version` | **6** | PASS |
| Fresh DB → `canonical_owner` present | yes; columns `['canonical_key','content_sha256','first_seen_at']` | PASS |
| v5 DB (pre-condition: only `content_index`, `user_version=5`) opens | `user_version` → **6**, table created | PASS |
| v5 legacy rows intact | `lookup_content('deadbeef')['split'] == 'train'` | PASS |
| v5 migration starts with an empty owner table | row count **0** (compaction claims on the first pass) | PASS |
| `claim_canonical_owner` first-wins | 1st → `True`, 2nd → `False`, owner stays `sha-1` | PASS |
| `lookup_canonical_owner` unknown key | `None` | PASS |

---

## 6. Scope check and the two deviation pins

### 6.1 Tree audit

```
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,
  tests/test_remediation_r16.py,tests/test_remediation_r13.py,tests/test_remediation_r15.py" \
  --allow-untracked "tests/test_remediation_near2.py,qa_qc/reports/" \
  --ignore-untracked "qwen-filesystem-mcp-reference.md"
→ FAIL scope: modified file(s) outside --expect: COMPLETION_SUBPLAN.md
   byte-identity: change outside --expect: COMPLETION_SUBPLAN.md
```
Re-run with the orchestrator-owned file declared:
```
python qa_qc/tree_audit.py --expect "...,COMPLETION_SUBPLAN.md" ...
→ tracked modified : 6 (expected 6)      scope: PASS
→ untracked : 2 (all allowed)           untracked: PASS
→ checked 432 tracked file(s); the only changes are the 6 declared file(s)   byte-identity: PASS
→ checked 8 text file(s), 0 binary skipped                                  eol: PASS
TREE AUDIT: PASS
```

`COMPLETION_SUBPLAN.md` is the orchestrator's own edit, **not** the coder's:
its diff is the "2026-11-30 — final decisions (owner)" table that *defines*
the NEAR-2 task, and its mtime (03:41:43) precedes every coder-touched file
(04:05–04:13). **No genuine scope issue.** The real change set is exactly:
`gemma_dataset_harvester.py`, `tests/test_remediation_r6.py`,
`tests/test_remediation_r16.py`, `tests/test_remediation_r13.py`,
`tests/test_remediation_r15.py`, plus the new untracked
`tests/test_remediation_near2.py` and the coder report. All 432 other tracked
files are byte-identical to HEAD; CR = 0 in every touched text file.

### 6.2 The two deviation pins — read and judged

```diff
--- a/tests/test_remediation_r13.py
+++ b/tests/test_remediation_r13.py
@@ -853,7 +853,7 @@ def test_migration_v4_to_v5_creates_cache_table(tmp_path):
-    assert gh.SCHEMA_VERSION == 5
+    assert gh.SCHEMA_VERSION == 6
```
* Single literal, forced by the mandated `SCHEMA_VERSION` 5→6 bump. The rest of
  the test is untouched and still asserts: `schema_map_cache` exists,
  `user_version == gh.SCHEMA_VERSION`, the legacy `harvested_datasets` row is
  intact (status/records_saved/license/schema_json), the backoff row is intact,
  and the backfill mirror is exactly `[("deadbeef","python")]`. **Not weakened.**

```diff
--- a/tests/test_remediation_r15.py
+++ b/tests/test_remediation_r15.py
@@ -1368,7 +1368,9 @@ def test_migration_v4_to_v5_preserves_every_field_full_compare(tmp_path):
-    assert set(after) - set(before) == {"schema_map_cache"}  # the only new table
+    # the only new tables: schema_map_cache (v5) + canonical_owner (v6,
+    # NEAR-2's canonical-content split-ownership table)
+    assert set(after) - set(before) == {"schema_map_cache", "canonical_owner"}
```
* The assertion stays an **exact set equality** (not relaxed to a subset test);
  it simply admits the mandated second table. The **byte-identical row compare
  still runs unchanged** immediately below:
  `for table, rows in before.items(): … assert after[table] == rows, f"{table} rows changed across the migration"`,
  together with the `content_category` delta assertion and the full mapped-column
  `legacy == {…}` / `backoff == {…}` compares. **Not weakened.**
* Both affected tests were re-run explicitly and PASS (not skipped):
  `r15::test_migration_v4_to_v5_preserves_every_field_full_compare`,
  `r13::test_migration_v4_to_v5_creates_cache_table`,
  `r6::test_revise_manifest_drained_counters_and_mode`,
  `r16::test_harvester_version_bumped` → **4 passed**.
* The two other edits (`r6:434`, `r16:1076`) are the declared
  `HARVESTER_VERSION "0.9.0-live4" → "0.9.0-live5"` literal pins.

### 6.3 Code-quality spot-check of the new/changed code

| Check | Finding |
|---|---|
| Root cause vs probe special-casing | The fix is a general mechanism (tokenize-based canonical key + a `canonical_owner` ownership table + owner routing in `_compact_category`). No branch keys on any particular dataset, filename or code sample. |
| Swallowed exceptions | Only `except (tokenize.TokenError, SyntaxError, IndentationError)` → documented whitespace-normalized fallback. No bare `except`, no `pass`-on-error elsewhere in the diff. |
| Public behavior beyond the task | The row loop (`harvest_category`, line ~4879), `_content_sha256`, the presence ledger rows (`presence_rows.append((content_sha, …))` — still the record's own sha), the record schema and `full_code` are untouched (verified by the module diff). The only behavior change is the split resolution at compaction, plus the schema bump and the version marker. |
| Weakened / deleted assertions | None (see §6.2; tree-audit byte-identity over all 432 other tracked files). |
| Test count | `tests/test_remediation_near2.py` collects **17** tests (≥ 12 required); 659 = 642 base + 17. |
| Test independence | The new file imports only `gemma_dataset_harvester` (no `qa_qc` import) — the acceptance notion is re-derived in-test, not borrowed from the meter. |
| Residual risk (disclosed by the coder, judged immaterial) | `claim_canonical_owner` commits before the owner's `claim_content`; a crash in between would let the *next* pass assign the split from the claiming record instead of the owner — a one-off flip on a tiny window. Recovery is convergent. |
| Minor documentation gap (not a stated criterion) | `README.md:118` still describes content hashes as "(split ownership, dedup)"; NEAR-1's recommendation item 3 asked for a "migration note" and none was added to `README.md`/`docs/` (the module docstring and inline comments were updated). The live `harvest_manifest.json` still reads `state_schema_version: 5` (a regenerated, git-ignored artifact). |

---

## 7. Falsification at the base commit `cb5d1ca`

```
git worktree add "$env:TEMP\near2_qa\wt_base" cb5d1ca     # base conftest
Copy-Item tests/test_remediation_near2.py "$wt\tests\..."
python -m pytest tests/test_remediation_near2.py -q
→ 17 failed in 0.77s        (17 failed, 0 passed)
```
Failure modes at base: `AttributeError: module 'gemma_dataset_harvester' has no
attribute '_canonical_content_key'`, `assert gh.SCHEMA_VERSION == 6` → `5`,
`sqlite3.OperationalError` (no `canonical_owner` table), and the variant-routed
-to-eval assertions.

Cleanup: `git worktree remove --force` + `git worktree prune` (the metadata dir
needed a second manual `Remove-Item -Recurse -Force` because of a Windows file
handle). Final state: `git worktree list` → only the main tree; `git stash list`
→ empty; `git status --short` → identical to the pre-verification state.
**No `git stash` was used at any point.**

---

## 8. Judging the acceptance miss (facts for the auditor)

Simulated ownership rules over the **current** corpus (all 13,657 records, the
meter's own candidate-pair set):

| Ownership rule | Resulting cross-split pairs |
|---|---|
| A) current corpus (canonical ownership as implemented) | **60** |
| B) canonical key + first-owner-wins, simulated from scratch | **60** (NEAR-2 is already at the canonical-key optimum) |
| C) **aggressive** exact key (identifiers / numbers / strings → placeholders) + first-owner-wins | **10** — still not 0, and it over-merges **1,725 records corpus-wide** (12,418 groups vs 13,636; 1,703 records the canonical key keeps distinct are collapsed) |
| D) **approximate** ownership over the meter's candidate-graph components (the NEAR-1 alternative: "MinHash/LSH with a split-ownership rule") | **0** |

Conclusions, stated plainly:

1. **The stated acceptance (meter = 0 cross-split pairs) is NOT met: it is 60.**
   The coder did not claim otherwise — the deviation is declared in the coder
   report and in this report it is confirmed exactly.
2. **The coder's "0 in-scope / 60 residual" characterization is ACCURATE and
   independently reproducible** (69 = 9 + 60 before; 60 = 0 + 60 after; 4 → 0
   straddling canonical-key groups; the same 60 token-differing pairs on both
   sides).
3. **The 60 residuals are genuinely outside the canonical-formatting contract.**
   They differ at the token level in ways that are *semantic*, not cosmetic:
   a renamed identifier (`_zeros` / `_ones`), a renamed function
   (`extractJstranslationBlogspotCom` / `extractOrtatranslationsBlogspotCom`), a
   different data string (`...armor_mandalorian_bracer_r.iff` /
   `...dress_formal_26.iff`). Unifying them is a *near-duplicate clustering*
   decision, not a formatting decision.
4. **"0" is reachable only with approximate (MinHash/LSH) ownership** — row D
   above reaches 0; no exact canonical-key rule reaches 0, not even a much more
   aggressive one (row C = 10). This is precisely the alternative the NEAR-1
   report deferred ("or MinHash/LSH with a split-ownership rule").
5. **The optimistic premise came from NEAR-1, not from the coder.**
   `qa_qc/reports/NEAR-1_corpus_measurement.md` characterizes the 69 as
   "whitespace, indentation and formatting variants of the same code", and its
   two representative examples (the `factorial` pairs) are exactly the 9
   in-scope pairs. The remaining 60 were never formatting variants. The task
   row in `COMPLETION_SUBPLAN.md` (orchestrator-owned) then set the acceptance
   to "the NEAR-1 meter reports 0 cross-split pairs".
6. **Scope question for the auditor (not a QA/QC defect):** the mechanism the
   task specifies — "canonical content level … formatting variants follow their
   first-seen owner's split" — is implemented correctly and completely, and it
   provably cannot reach 0 under the meter. Either (i) the acceptance is
   re-specified as "0 cross-split pairs sharing a canonical content key" (which
   the corpus now satisfies: 0 of 0), or (ii) a *new* task is opened for
   approximate (MinHash/LSH) split ownership, which is a different mechanism
   from the one NEAR-2 was chartered to build and would require its own
   acceptance/decomposition analysis.

---

## 9. Per-criterion table

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| 1 | Full suite green (659 passed / 1 skipped) | **PASS** | §1 battery #1 |
| 2 | `pyflakes` clean (0 findings) | **PASS** | §1 battery #2 (module+tests, and module+tests+qa_qc) |
| 3 | Probes 0/13 (default exit 1), sentinel exit 0, no re-confirmation | **PASS** | §1 battery #3/#3b — 13× `[INFO]`, 0 `BUG-CONFIRMED` |
| 4 | Tree audit: only the declared change set | **PASS** | §6.1 — PASS with the orchestrator file declared; byte-identity over 432 tracked files |
| 5 | Decomposition: backup meter = 69; same-key 9 / token-differing 60; current meter = 60; same-key cross-split = 0 | **PASS** | §2.1–§2.5 — all four numbers reproduced exactly |
| 6 | Helper boundaries (a)–(e) | **PASS** | §3 — 47/47 independent checks |
| 7 | Compaction invariants (count, unique split, exact dedup, quarantine bytes, idempotence, owner stability) | **PASS** | §4 — all invariants hold; re-compaction reproduces the live corpus byte-for-byte |
| 8 | Schema/migration (fresh v6, v5→v6, first-wins) | **PASS** | §5 |
| 9 | Deviation pins are single-line literal/set adaptations, no assertion weakened | **PASS** | §6.2 — r13:856 literal; r15:1371 exact set equality retained + byte-identical row compare still runs; both tests PASS |
| 10 | Falsification at `cb5d1ca` = 17 failed / 0 passed; worktree removed; no stash | **PASS** | §7 |
| 11 | Stated acceptance "meter reports 0 cross-split pairs" | **NOT MET (60)** — accurately declared by the coder; mechanism-as-specified is complete; "0" provably needs approximate ownership | §8 — facts confirmed; the scope call is the auditor's |
| 12 | Coder's "0 in-scope / 60 residual" characterization accurate | **YES — CONFIRMED** | §2.3 (9 → 0 same-key; 60 → 60 token-differing; 4 → 0 straddling groups) |

---

## 10. Commands executed (all from the repo root unless noted)

```
python --version                                   # 3.14.6
python -m pytest tests -v                          # 659 passed, 1 skipped (75.90s)
python -m pytest tests/test_remediation_near2.py -q --collect-only   # 17 tests collected
python -m pyflakes gemma_dataset_harvester.py tests                 # exit 0
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/near_dup_measure.py qa_qc/probe_findings.py qa_qc/tree_audit.py qa_qc/run_battery.py   # exit 0
python qa_qc/probe_findings.py                     # 0/13, exit 1
python qa_qc/probe_findings.py --expect-fixed      # sentinel exit 0
python qa_qc/near_dup_measure.py "$env:TEMP\near2_backup"                # cross_split_pairs 69
python qa_qc/near_dup_measure.py harvested_datasets/python              # cross_split_pairs 60
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py,tests/test_remediation_r13.py,tests/test_remediation_r15.py" --allow-untracked "tests/test_remediation_near2.py,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
python qa_qc/tree_audit.py --expect "<same + COMPLETION_SUBPLAN.md>" ...  # TREE AUDIT: PASS
python "$env:TEMP\near2_qa\decompose.py"  BEFORE "$env:TEMP\near2_backup"   # 69 = 9 + 60
python "$env:TEMP\near2_qa\decompose.py"  AFTER  harvested_datasets/python  # 60 = 0 + 60
python "$env:TEMP\near2_qa\corpus_paths.py"                              # path histogram / straddling groups
python "$env:TEMP\near2_qa\boundaries.py"                                # 47/47
python "$env:TEMP\near2_qa\invariants.py"                                # 31/33 (2 script bugs, re-verified)
python "$env:TEMP\near2_qa\invariants2.py"                               # corrected checks: all PASS
python "$env:TEMP\near2_qa\acceptance_judge.py"                         # aggressive-key + component analysis
python "$env:TEMP\near2_qa\simulate.py"                                 # ownership-rule simulation A-D
git worktree add "$env:TEMP\near2_qa\wt_base" cb5d1ca ; pytest there    # 17 failed / 0 passed
git worktree remove --force ... ; git worktree prune                    # cleanup; git stash list empty
```

One-off scripts (outside the repository, `$env:TEMP\near2_qa\`):
`decompose.py`, `corpus_paths.py`, `boundaries.py`, `invariants.py`,
`invariants2.py`, `acceptance_judge.py`, `simulate.py`.

---

> **Iteration 1 outcome: PASS** (QA/QC gate). The **auditor** nevertheless REJECTED
> iteration 1 on two test-adequacy gaps (the mechanism was judged correct, no
> behavior change). Those gaps are closed in **Iteration 2** below, which
> supersedes this section as the current gate.

---

# Iteration 2 — QA/QC verification report (NEAR-2)

Verifier: independent QA/QC (not the coder, not the iteration-1 verifier for
this section). Same repo, same working tree as the iteration-1 audit.
Base commit of the task: `cb5d1ca`. Python 3.14.6, Windows.
**No source or test file was modified by this verification.** The mutant
verification ran entirely in a TEMP sandbox copy
(`%TEMP%\near2_iter2_mutants\sandbox`); the repository was only read.

## I2.0 What iteration 2 changed (claimed vs. observed)

| Claimed change | Observed | Verdict |
|---|---|---|
| `test_scar_state_migrated_v5_conflicting_claims` — new | present, `tests/test_remediation_near2.py:365-428` | OK |
| `test_crash_window_claim_without_content_index_converges` — new | present, `tests/test_remediation_near2.py:431-467` | OK |
| One comment line in the R-16 bounded-growth note | present: the only new module hunk is `@@ -2172,3 +2236,4 @@`, **3 comment lines → 4 comment lines**, every line starts with `#` | OK |
| No behavior / schema / version change | `SCHEMA_VERSION = 6` (line 683) and `HARVESTER_VERSION = "0.9.0-live5"` (line 711) unchanged; the `_compact_category` hunk `@@ -2645 +2787 @@` is byte-identical to iteration 1 (`claim_content(content_sha → owner_sha)`); module diffstat 165 → **172** changed lines = exactly the +7 of that comment hunk | OK |
| 17 → 19 tests | 19 collected; the **line numbers of all 16 pre-existing tests are unchanged** (86/103/116/123/131/142/156/171/186/217/226/239/269/291/314/334 — identical to iteration 1), so the first 364 lines of the file are byte-identical to iteration 1 and the end-to-end test simply moved 365 → 469 | OK (purely additive) |

Cosmetic observation (non-blocking): the two new tests were inserted under the
existing section banner `# ==== 4. end-to-end: zero cross-split pairs`
(line 362) although they belong to section 3 (compaction). The banner now
covers three tests, two of which are not end-to-end. No functional impact.

## I2.1 Reading the two new tests in full — are they load-bearing?

### `test_scar_state_migrated_v5_conflicting_claims` (lines 365-428)

**State actually constructed** (both halves of the loop, `owner_first` ∈ {True, False}):
* fresh `HarvesterStateDB` per half (`scar-{owner_first}.db`);
* `o_sha = sha256(CODE)`, `v_sha = sha256(CODE_VARIANT)`; asserted
  `canonical_key(CODE) == canonical_key(CODE_VARIANT)` and `o_sha != v_sha`;
* **the scar**: `db.claim_content(o_sha, "train", "org/owner", "python")` and
  `db.claim_content(v_sha, "eval", "org/variant", "python")` — two conflicting
  per-exact-sha claims, opposite splits;
* asserted `db.lookup_canonical_owner(canonical_key) is None` → the
  migrated-v5 shape (empty owner table);
* staging order encoded in the **file names**: owner-first uses
  `org/a_owner` (CODE) + `org/z_variant` (CODE_VARIANT); the mirror uses
  `org/a_variant` (CODE_VARIANT) + `org/z_owner` (CODE).

**Load-bearing facts asserted** (each depends on an implementation choice, not
on a tautology):
1. `len(train) + len(ev) == 2` — count preserved;
2. `group == {CODE: expected, CODE_VARIANT: expected}` with
   `expected = "train" if owner_first else "eval"` — **both records land in the
   FIRST-SEEN record's claim split**, i.e. the moved record follows the owner
   and the stale opposite claim is NOT consulted;
3. `db.lookup_content(v_sha)["split"] == "eval"` and
   `db.lookup_content(o_sha)["split"] == "train"` — the stale claims survive
   **unconsulted and never rewritten**;
4. `db.lookup_canonical_owner(canonical_key) == (o_sha if owner_first else v_sha)`
   — ownership went to the first-seen record in staging order;
5. second compaction → `before == after` on `read_bytes()` — byte-stable no-op.

The two halves are **not** symmetric expectations of the same fact: they differ
only in the staging file names while the pre-existing claims stay identical, so
the owner-first half expects `train` and the mirror expects `eval`. That can
only both hold if the staging order really flips which record is first-seen.

### `test_crash_window_claim_without_content_index_converges` (lines 431-467)

**State actually constructed**: fresh DB; `db.claim_canonical_owner(key, o_sha)`
returns True and `db.lookup_content(o_sha) is None` — the exact
claim_canonical_owner → claim_content crash window; **only the variant V** is
staged.

**Load-bearing facts asserted**:
1. after one compaction `db.lookup_content(o_sha) is not None` — the absent
   branch claimed the **OWNER's** sha;
2. `db.lookup_content(v_sha) is None` — the variant's **own** sha was never
   claimed;
3. `db.lookup_content(o_sha)["split"] == "eval"` — the split came from the
   **variant's** holdout bucket. This expectation is grounded, not guessed:
   the module-level pin at line 53 asserts
   `gh.is_eval_holdout({"full_code": CODE_VARIANT}, 0.25) is True`, so a change
   in `is_eval_holdout` would break the import, not silently flip the test;
4. after staging the owner O and re-compacting: `len(train)+len(ev) == 2`,
   `len(set(group.values())) == 1` (O and V converge to ONE split — the leak
   shape is gone), and `db.lookup_canonical_owner(key) == o_sha` (the owner row
   survived both compactions unchanged).

Minor (non-blocking) observation: item 4 asserts *one* split but not *which*
split; a stronger form would be `group == {CODE: "eval", CODE_VARIANT: "eval"}`.
The stronger fact is nevertheless implied by assertion 3 plus the unchanged
owner row, and the earlier assertions are what kill the mutants (§I2.3).

**Verdict on adequacy**: neither test is tautological. Both are killed by
concrete mutants (§I2.3) and neither can pass under an implementation that
resolves the split through the record's own claim or that claims the wrong sha.

## I2.2 Battery (iteration 2)

| # | Command | Expected | Observed | Verdict |
|---|---|---|---|---|
| 1 | `python -m pytest tests -q` | 661 passed / 1 skipped | **661 passed, 1 skipped in 71.76s** | PASS |
| 2 | `python -m pytest tests/test_remediation_near2.py -v` | 19 passed | **19 passed in 1.29s** (all listed) | PASS |
| 3 | `python -m pyflakes gemma_dataset_harvester.py tests` | 0 findings | **exit 0, no output** | PASS |
| 4 | `python qa_qc/probe_findings.py` | 0/13, default exit 1 | **13× `[INFO]`, `PROBES COMPLETE: 0/13 suspected defects confirmed.`, exit 1** | PASS |
| 5 | `python qa_qc/probe_findings.py --expect-fixed` | exit 0 | **`SENTINEL: all probes fixed (0 confirmed) - exit 0`** | PASS |
| 6 | `python qa_qc/near_dup_measure.py harvested_datasets/python` | 60 cross-split | **records 13657, candidate_pairs 4303, pairs_ge_0.9 94, pairs_threshold_to_0.9 178, cross_split_pairs 60** | PASS |
| 7 | Tree audit (§I2.5) | PASS with the real change set | **TREE AUDIT: PASS** | PASS |

No probe flipped to `BUG-CONFIRMED`; the probe file is untouched.

## I2.3 Mutant verification (independent, outside the repo)

**Method** (the repo was never mutated): `%TEMP%\near2_iter2_mutants\sandbox`
received a copy of `gemma_dataset_harvester.py`, `tests/`, `pyproject.toml`,
`categories.yaml`, `configs/`, `qa_qc/`. The sandbox reproduces the repo
exactly — full suite **661 passed, 1 skipped**. Each mutant patches only the
sandbox's module copy; the original is restored afterwards (verified by byte
comparison). Scripts: `%TEMP%\near2_iter2_mutants\{mutants2.py, full_suite_mutants.py, probe_crash.py}`.

| Mutant | Patch | NEAR-2 file (19 tests) | **Full suite (661 tests)** | Caught by |
|---|---|---|---|---|
| **A2 — own-claim precedence** (the exact refactor the auditor described: the canonical owner is still claimed, but the record's **own** `content_index` claim wins the split) | `own_claim = lookup_content(content_sha); claim = own_claim if own_claim is not None else lookup_content(owner_sha)` | **1 failed, 18 passed** | **1 failed, 660 passed, 1 skipped** | **ONLY** `test_scar_state_migrated_v5_conflicting_claims` — failing assertion at `tests/test_remediation_near2.py:413`: `assert group == {CODE: expected, CODE_VARIANT: expected}` → observed `{'  def add(a, b):\n    return a + b\n': 'eval'}` (the variant kept its own stale **eval** claim) vs expected **'train'** |
| **A — own-claim precedence, canonical path skipped when the own claim exists** | `if own_claim is not None: split = own_claim["split"] else: <canonical path>` | **2 failed, 17 passed** | (not run; superset of A2) | `test_scar_state_migrated_v5_conflicting_claims` (line 413, same assertion) **and** `test_compaction_keeps_unique_record_prechange_split` (line 284: `lookup_canonical_owner(...) == <own sha>` → `None`, because the canonical row was never claimed) |
| **B — own-sha in the absent branch** | `claim_content(owner_sha → content_sha, split, …)` | **1 failed, 18 passed** | **1 failed, 660 passed, 1 skipped** | **ONLY** `test_crash_window_claim_without_content_index_converges` — failing assertion at line **452** `assert db.lookup_content(o_sha) is not None` → `lookup_content('ba1a531f…')` returned **None** (the claim landed on the variant's sha) |
| **D — oldest-claim wins instead of first-seen** (bonus: owner chosen as the group member with the earliest `content_index.first_seen_at`) | pre-pass over the corpus + owner selection by claim age | **1 failed, 18 passed** | — | `test_scar_state_migrated_v5_conflicting_claims` line 413 — observed `{'def add(a, b):\n    return a + b\n': 'train', '  def add(a, b):\n    return a + b\n': 'train'}` vs expected **'eval'** → the **mirror half** pins *first-seen* precedence, not *oldest-claim* precedence |

**Direct probe of mutant B's DB state** (both crash-window assertions are
violated; the test aborts on the first one, one line earlier than the
`lookup_content(V_sha) is None` assertion named in the brief):

```
BASELINE : lookup_content(o_sha) -> {'split': 'eval', …}   lookup_content(v_sha) -> None
            assertion 1 'lookup_content(o_sha) is not None' -> PASS
            assertion 2 'lookup_content(v_sha) is None'     -> PASS
MUTANT B : lookup_content(o_sha) -> None                   lookup_content(v_sha) -> {'split': 'eval', …}
            assertion 1 'lookup_content(o_sha) is not None' -> FAIL
            assertion 2 'lookup_content(v_sha) is None'     -> FAIL
```

**Interpretation (this is the decisive result of iteration 2):** under mutant
A2 — the precise "exact-sha wins, canonical only for unclaimed" refactor — the
**entire rest of the 661-test suite passes**; the only thing in the repository
that kills it is the new scar-state test. Under mutant B the only thing that
kills it is the new crash-window test. The auditor's iteration-1 mutation
reasoning ("own-claim-first passes all 17 tests") is therefore confirmed
empirically, and iteration 2's two tests demonstrably close exactly that gap:
they are the unique guards, not redundant assertions.

(Transparency note: a first attempt at a "not-first-seen" mutant that kept the
*smallest sha seen so far* was degenerate — with only one member seen, that
expression is identical to first-seen — and it correctly survived. It was
replaced by mutant D, which is the semantically meaningful "oldest-claim wins"
alternative and is caught.)

## I2.4 Corpus unchanged (iteration 2 touches no pipeline code)

| Artifact | Iteration-1 value | Iteration-2 value | Verdict |
|---|---|---|---|
| `harvested_datasets/python/train.jsonl` sha256 | `90b6bda10a95f021…` | `90b6bda10a95f0215a05d316f9f089dbd44adfd74017f91bb709159b527a79f6` | identical |
| `harvested_datasets/python/eval.jsonl` sha256 | `9ecf2a593635478f…` | `9ecf2a593635478f9c1e9f2fd758a7d4ff2f1ec0d52da3df3eba4cdc76dad4ad` | identical |
| `harvested_datasets/python/quarantine.jsonl` sha256 | `1298b0fa4d628303…` | `1298b0fa4d6283034123afadd94ebed19808f6c44506d25f4a39b28576031c44` | identical |
| `harvested_datasets/python/revised.jsonl` sha256 | — | `e3b0c44298fc1c1…` (empty file, sha256 of the empty string) | unchanged |
| live DB | user_version 6, 13,636 `canonical_owner` rows | user_version 6, **13,636** `canonical_owner` rows, 13,762 `content_index` rows | unchanged |
| meter | cross_split_pairs 60 | **cross_split_pairs 60** (records 13657, candidate_pairs 4303, pairs_ge_0.9 94, pairs_threshold_to_0.9 178 — all identical) | unchanged |

The corpus is byte-identical to the iteration-1 state; the iteration-2 change is
test + comment only.

## I2.5 Scope

```
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,
  tests/test_remediation_r16.py,tests/test_remediation_r13.py,tests/test_remediation_r15.py" \
  --allow-untracked "tests/test_remediation_near2.py,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
→ FAIL scope: modified file(s) outside --expect: COMPLETION_SUBPLAN.md,
               qa_qc/reports/NEAR-1_corpus_measurement.md
```
Both flagged files are the **orchestrator's** edits (the NEAR-2 decision table;
the NEAR-1 measurement correction that re-scopes NEAR-3) — explicitly declared
as such in the brief, and neither is touched by the coder (their content is the
owner's decision prose / report revision, not code). Declaring them:

```
python qa_qc/tree_audit.py --expect "<the 5 above + COMPLETION_SUBPLAN.md + qa_qc/reports/NEAR-1_corpus_measurement.md>" ...
→ tracked modified : 7 (expected 7)        scope: PASS
→ untracked : 4 (all allowed)              untracked: PASS
→ checked 432 tracked file(s); the only changes are the 7 declared file(s)   byte-identity: PASS
→ checked 11 text file(s), 0 binary skipped                                  eol: PASS
TREE AUDIT: PASS
```

Real change set: `gemma_dataset_harvester.py` (comment-only delta this
iteration), `tests/test_remediation_near2.py` (2 additive tests),
`tests/test_remediation_{r6,r13,r15,r16}.py` (iteration-1 pins, unchanged this
iteration), plus the coder report. **No genuine scope issue.**

## I2.6 The staging-order claim (file name ⇒ first-seen order)

`_corpus_staging_files(out_dir)` = `sorted(staging.glob("*.jsonl"))`
(module line 2298-2300) → **sorted by path**; the staging file name is
`<_sanitize_dataset_id(dataset_id)>__<sha256(dataset_id)[:10]>@<sha>.jsonl`
(`_staging_stem`, line 2276-2287), so the **sanitized dataset id dominates the
sort key**. Measured in the sandbox:

```
org/a_owner    -> sanitize=org_a_owner    stem=org_a_owner__aa93350b6a
org/z_variant  -> sanitize=org_z_variant  stem=org_z_variant__ef0f68a925
org/a_variant  -> sanitize=org_a_variant  stem=org_a_variant__489957fe08
org/z_owner    -> sanitize=org_z_owner    stem=org_z_owner__0ba4b2f4eb

owner_first  : files sorted -> org_a_owner__aa93350b6a@sha1.jsonl FIRST
               first-seen record = 'def add(a, b):\n    return a + b\n'   -> the OWNER
variant_first: files sorted -> org_a_variant__489957fe08@sha1.jsonl FIRST
               first-seen record = '  def add(a, b):\n    return a + b\n' -> the VARIANT
```

So the two file-name pairs genuinely encode the two orders, the staging read
order is the sorted file order (not the call order — the coder's fixture note is
correct), and the test's two halves assert **different** expected splits
(`train` vs `eval`) from identical pre-existing claims. Mutant D (§I2.3) proves
the mirror half is load-bearing on that ordering.

## I2.7 Per-criterion table (iteration 2)

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| 1 | Both new tests construct the exact required states | **PASS** | §I2.1 — conflicting opposite-split `content_index` claims + empty `canonical_owner` (scar); pre-seeded `claim_canonical_owner(K, O_sha)` with `lookup_content(O_sha) is None` and only V staged (crash window) |
| 2 | Both new tests assert the load-bearing facts (not tautologies) | **PASS** | §I2.1 + §I2.3 — each is killed by a specific mutant; none passes under an own-claim-first or own-sha-claim implementation |
| 3 | `pytest tests -q` → 661 passed / 1 skipped | **PASS** | §I2.2 #1 |
| 4 | `pytest tests/test_remediation_near2.py -v` → 19 passed | **PASS** | §I2.2 #2 |
| 5 | pyflakes 0 | **PASS** | §I2.2 #3 |
| 6 | probes 0/13 (default exit 1); sentinel exit 0; no re-confirmation | **PASS** | §I2.2 #4/#5 |
| 7 | Mutant (a) own-claim precedence caught | **PASS** | §I2.3 — A2: full suite 660 passed / **1 failed** = the scar test only, at line 413 (`'eval' != 'train'`) |
| 8 | Mutant (b) own-sha in the absent branch caught | **PASS** | §I2.3 — B: full suite 660 passed / **1 failed** = the crash-window test only, at line 452 (`lookup_content(o_sha)` is None); the V_sha assertion is violated too (direct probe) |
| 9 | Corpus unchanged (meter 60) | **PASS** | §I2.4 — file hashes and DB state byte-identical to iteration 1 |
| 10 | Scope: only the test file + one comment + the coder report; no behavior/schema/version change | **PASS** | §I2.0 + §I2.5 — module delta is 3→4 comment lines; `SCHEMA_VERSION`/`HARVESTER_VERSION` unchanged; tree audit PASS |
| 11 | Staging-order claim verified | **PASS** | §I2.6 — sorted-by-path read, sanitized id dominates the key, both orders genuinely encoded; mutant D caught |
| 12 | No existing test weakened/removed | **PASS** | §I2.0 — the 16 pre-existing test line numbers are byte-identical to iteration 1; the file grew purely additively (406 → 510 lines) |

---

> **Iteration 2 outcome: PASS** (QA/QC gate). Summary of that section: both new
> tests were read in full and build the exact required states with load-bearing
> assertions; battery green (661 passed / 1 skipped, near2 file 19 passed,
> pyflakes 0, probes 0/13 exit 1, sentinel exit 0); mutant verification in a
> TEMP sandbox (the repo was never mutated) showed the own-claim-precedence
> mutant fails **only** the new scar test and the own-sha-in-absent-branch
> mutant fails **only** the new crash-window test — the two new tests are the
> unique guards in the whole 661-test suite; corpus unchanged; scope = test file
> plus a comment-only module delta; staging-order claim verified. The
> iteration-2 section is superseded by **Iteration 3** below.

---

# Iteration 3 — QA/QC verification report (NEAR-2, Python 3.11 CI fix)

Verifier: independent QA/QC. Repo `O:\Data\Programming\Github\Dataset Harvester`,
base commit of this iteration `002177d` (HEAD `fecc8ed`). Interpreters used:
**3.14.6** (repo `python`) and **3.11.18** (`$env:TEMP\venv311` — the CI matrix
leg). No 3.13 interpreter is installed locally, so the middle CI leg could not
be executed here (noted as a limitation in I3.8).
**No source or test file was modified by this verification**; the falsification
ran in a detached worktree that was removed afterwards (no stash, ever).

## I3.0 What iteration 3 changed (claimed vs. observed)

| Claimed change | Observed | Verdict |
|---|---|---|
| `_canonical_content_key`: a **non-whitespace** `tokenize.ERRORTOKEN` routes to the same whitespace-collapse fallback as the exception path; whitespace-only ERRORTOKENs do not trigger the fallback | module diff, `gemma_dataset_harvester.py` — the helper now streams the tokens in a loop, sets `tokens = None` and breaks on a non-whitespace ERRORTOKEN, and keeps the existing `except (TokenError, SyntaxError, IndentationError) -> tokens = None` path | OK |
| `HARVESTER_VERSION` -> `"0.9.0-live6"` (+ module docstring / version comment) | `HARVESTER_VERSION = "0.9.0-live6"` (line 720); `SCHEMA_VERSION = 6` **unchanged**; r6:434 and r16:1076 literals updated | OK |
| New test `test_canonical_key_prose_fallback_and_valid_python_token_path`; 20 tests in the NEAR-2 file | present at `tests/test_remediation_near2.py:158-198`; 20 collected | OK |
| No other test changed | `git diff --stat`: only `gemma_dataset_harvester.py`, `qa_qc/reports/NEAR-2_iter1_coder.md`, `tests/test_remediation_near2.py`, `tests/test_remediation_r6.py`, `tests/test_remediation_r16.py`. **r13/r15 are untouched this iteration** (their iteration-1 adaptations were committed at `002177d`). The 19 pre-existing NEAR-2 tests are byte-identical: their line numbers shift by exactly **+2** (the two added imports `io`, `tokenize`) before the insertion point and by exactly **+45** (+2 imports + 43 lines of the new test block) after it — 88/105/118/125/133/144 then 201/216/231/262/271/284/314/336/359/379/410/476/514, against iteration 2's 86/103/116/123/131/142 then 156/171/186/217/226/239/269/291/314/334/365/431/469 | OK (purely additive) |

## I3.1 Battery on BOTH interpreters

| # | Command | Expected | Observed | Verdict |
|---|---|---|---|---|
| 1 | 3.14 `python -m pytest tests -q` | 662 passed / 1 skipped | **662 passed, 1 skipped in 67.17s** | PASS |
| 2 | 3.11 `venv311\python.exe -m pytest tests -q` | 661 passed / 2 skipped | **661 passed, 2 skipped in 63.27s** | PASS |
| 3 | 3.14 `pytest tests/test_remediation_near2.py -v` | 20 passed | **20 passed in 1.53s** | PASS |
| 4 | 3.11 `pytest tests/test_remediation_near2.py -v` | 20 passed | **20 passed in 1.08s** | PASS |
| 5 | 3.14 `pyflakes gemma_dataset_harvester.py tests` | 0 | **exit 0** | PASS |
| 6 | 3.11 `pyflakes gemma_dataset_harvester.py tests` | 0 | **exit 0** | PASS |
| 7 | probes default (3.14 **and** 3.11) | 0/13, exit 1 | **`PROBES COMPLETE: 0/13 suspected defects confirmed.`, exit 1** on both | PASS |
| 8 | probes `--expect-fixed` (3.14 **and** 3.11) | exit 0 | **`SENTINEL: all probes fixed (0 confirmed) - exit 0`** on both | PASS |

**The 3.11 skip delta is pre-existing, not new** (`-rs` output on 3.11):

```
SKIPPED [1] tests/test_remediation_r15.py:402: could not import 'dataset_freshness_auditor': No module named 'dataset_freshness_auditor'
SKIPPED [1] tests/test_remediation_r15.py:1442: 3.12+ tokenizer: f-string interpolations are token streams; on <=3.11 they are STRING content (R-16 CI matrix must cover 3.11).
661 passed, 2 skipped
```

* `r15:402` is the **same** skip the 3.14 leg has (1 skipped there) — an
  environmental `importorskip` for the external auditor package, which is not
  installed in the 3.11 venv.
* `r15:1442` is the pre-existing `@pytest.mark.skipif(sys.version_info < (3, 12), ...)`
  gate — a test that was already in the tree at `002177d` (r15 is untouched this
  iteration). **The extra skip is that pre-existing 3.12+-gated test, not a new
  skip.** (Its skip reason is itself the CPython f-string asymmetry — see I3.7.)

## I3.2 Key equivalence across interpreters (independent computation)

`%TEMP%\near2_iter3\keys.py` computes, per interpreter, the helper key, the
whitespace-normalized hash and the token-stream hash, plus this interpreter's
tokenizer signal:

| case | 3.14.6 | 3.11.18 | verdict |
|---|---|---|---|
| (a) prose fixture `"What is the capital of   France?\nIt's Paris."` | key `27f388d79e65...` = **whitespace hash**, `used_fallback=true`; signal `raises:TokenError` | key `27f388d79e65...` = **whitespace hash**, `used_fallback=true`; signal `error_token:'?'` | **identical across versions**; the two fallback triggers are exactly the two shapes the docstring describes |
| (b) valid CODE `"def add(a, b):\n    return a + b\n"` | key `2961b5dde472...` = **token-stream hash** (`is_token_path=true`), not equal to the whitespace hash `498c767f...`; signal `clean` | key `2961b5dde472...` = **token-stream hash**, not equal to the whitespace hash; signal `clean` | **identical across versions; token path on both** |
| (c) comment/whitespace variant `"# note\n  def add(a, b):\n    return a + b\n"` | key `2961b5dde472...` (token path) | key `2961b5dde472...` (token path) | **identical across versions; same key as (b)** |

The prose fixture is the case that was red on CI: before the fix its 3.11 key
was the token-stream hash `09a0d2f56634...`; after the fix it is the
whitespace hash `27f388d79e65...` on **both** interpreters.

## I3.3 The fix's boundary

`%TEMP%\near2_iter3\boundary.py` (run on both interpreters):

| Input | 3.14 signal -> path | 3.11 signal -> path | verdict |
|---|---|---|---|
| prose fixture | raises -> **fallback** | error_token `?` -> **fallback** | non-whitespace ERRORTOKEN -> fallback |
| `'He said "hello and left'` | raises -> fallback | error_token `"` -> fallback | OK (and the whitespace-only ERRORTOKEN ` ` seen before it did **not** trigger the fallback) |
| backtick prose `"use \`code\` here"` | clean -> **token path** | error_token `` ` `` -> **fallback** | residual divergence — but **not valid Python** (`ast.parse` -> SyntaxError on both) |
| `"x = 1\xa0\n"` (nbsp) | clean -> token path | clean + **whitespace-only** ERRORTOKEN `\xa0` -> **token path** | **not misrouted** (the whitespace-only ERRORTOKEN does not trigger the fallback) |
| `"x = 1\x0b\n"` (vertical tab) | raises -> fallback | clean + whitespace-only ERRORTOKEN `\x0b` -> token path | residual divergence — `ast.parse` fails on both (not valid Python) |
| `"x = 1\x0c\n"` (form feed) | clean -> token path | clean -> token path | identical (and `ast.parse` accepts it — valid Python) |
| comment / blank-line / CRLF / tab-indent variants of CODE | token path, all one key `2961b5dde472...` | identical | **comments/blank lines still unify** |

So the two properties the fix must guarantee hold:

* **(a)** a text whose only tokenizer complaint is a non-whitespace ERRORTOKEN
  now takes the fallback on 3.11 exactly as it does on 3.12+;
* **(b)** a whitespace-only ERRORTOKEN is **not** treated as a fallback trigger
  (`\xa0`, `\x0b` cases) — valid Python is not misrouted;
* **(c)** comments / blank lines / CRLF / tabs still collapse to one key.

**Residual (documented, pre-existing, out of this iteration's scope):** the
*tokenizer's acceptance* is itself version-dependent, so some **non-Python**
text still keys differently across versions (backtick prose: token path on
3.12+ vs fallback on 3.11). The fix equalizes the *fallback trigger*, not the
tokenizer. The canonical key's cross-version contract is therefore: valid
Python -> identical (verified exhaustively on the corpus, I3.4); the pinned
prose fixture -> identical; arbitrary prose -> **not** guaranteed. No AST-valid
text tested here diverges.

## I3.4 Corpus stability and the `canonical_owner` table

```
python qa_qc/near_dup_measure.py harvested_datasets/python
-> records 13657, candidate_pairs 4303, pairs_ge_0.9 94, pairs_threshold_to_0.9 178, cross_split_pairs 60
```

**60**, unchanged, as required.

**Does the fix change any corpus key?** Fingerprint of the sorted corpus key set
(sha256 over all distinct canonical keys) for the **base module `002177d`** and
for the **fixed module**, on each interpreter:

| module | Python | distinct keys | corpus key fingerprint | `canonical_owner` rows orphaned by these keys |
|---|---|---|---|---|
| base `002177d` | 3.14 | 13,636 | `39ebf8471248d3bbdb462f651fcf54f9cca7d2a38e121bce91ec50e144e66113` | 0 |
| **fixed (iteration 3)** | 3.14 | 13,636 | `39ebf8471248d3bbdb462f651fcf54f9cca7d2a38e121bce91ec50e144e66113` | **0** |
| base `002177d` | 3.11 | 13,631 | `272f6df309f27779537afd1001fea606d519f1ba0788a99200bdcd949faacae0` | 253 |
| **fixed (iteration 3)** | 3.11 | 13,631 | `272f6df309f27779537afd1001fea606d519f1ba0788a99200bdcd949faacae0` | 253 |

**The fingerprints are identical between the base and the fixed module on each
interpreter: the fix changes NO corpus key on either interpreter.** (The
whitespace-only ERRORTOKEN branch does not remove those tokens from the hashed
stream — it only suppresses the fallback trigger — which is why the fingerprints
match.)

**Is the existing `canonical_owner` table orphaned?** On the project's
interpreter (3.14): **13,636 rows, 0 orphaned keys, 0 owner shas pointing at a
different key, and all 13,636 owner shas resolve to their own key** — a full
check, not a sample. The fix does not orphan the table.

**Pre-existing finding (see I3.7):** on 3.11, 253 of the 13,636 rows do not
match a 3.11-computed key — **identically so at the base commit**, i.e. not
caused by this iteration.

**Does the divergence affect the leak closure?** No:

| | 3.14 | 3.11 |
|---|---|---|
| canonical groups straddling train/eval | **0** | **0** |
| multi-member canonical groups / records in them | 11 / 32 | 11 / 32 |
| diverging records that belong to a multi-member group | **0** | **0** |

All 253 diverging records are **singletons** in the canonical grouping, so the
split-ownership structure is identical on both interpreters and the NEAR-2
closure holds on both.

## I3.5 Falsification at `002177d` (CI reproduction)

```
git worktree add "$env:TEMP\near2_iter3\wt_base" 002177d
Copy-Item tests/test_remediation_near2.py <wt>\tests\      # iteration-3 test file only
venv311\python.exe -m pytest tests/test_remediation_near2.py -q
-> FAILED tests/test_remediation_near2.py::test_canonical_key_non_python_prose_fallback_stable   (line 152)
-> FAILED tests/test_remediation_near2.py::test_canonical_key_prose_fallback_and_valid_python_token_path   (line 172)
   both: assert '09a0d2f56634...f2192ccb32781' == '27f388d79e65...f3c36b52f633c'
-> 2 failed, 18 passed in 1.11s
```

**Exactly the expected 2 failed / 18 passed**: the CI failure is reproduced at
the base commit and the fix is what removes it. (The failing value `09a0d2f5...`
is the 3.11 token-stream hash — the pre-fix behaviour.)

## I3.6 Is the new test vacuous?

`test_canonical_key_prose_fallback_and_valid_python_token_path` (lines 158-198):

* asserts the prose key == the whitespace-normalized hash (and the same for a
  whitespace variant of the prose) — **this is the assertion that fails on 3.11
  without the fix** (proved by the falsification above);
* pins the fallback SIGNAL as one of exactly two shapes (raises, or a
  non-whitespace ERRORTOKEN) by probing the tokenizer directly — a property of
  the input/interpreter, not of the implementation, and it holds on both legs;
* asserts valid Python does **not** take the fallback (key != whitespace hash)
  — this kills an over-routing mutant (a "route everything to the fallback"
  implementation would fail here);
* asserts the token-path variants still share the key — this kills a mutant
  that stopped skipping comments/whitespace.

The test is **not vacuous**: it is killed by the pre-fix module on 3.11, and it
pins three distinct implementation properties. It partially overlaps the
pre-existing `test_canonical_key_non_python_prose_fallback_stable` (assertion 1
is the same fact), but adds the signal-shape pin and the two negative pins.

## I3.7 Pre-existing finding, NOT introduced by iteration 3 (for the auditor)

**Fact.** 253 of the 13,657 corpus records (1.85%) get a **different canonical
key on 3.11 than on 3.14** — even though all 253 are `ast.parse`-valid Python.
Breakdown (measured, `%TEMP%\near2_iter3\classify.py`):

* **250** are *token-stream* divergences: both interpreters take the token path,
  but the streams differ. Cause: **PEP 701 f-string tokenization** — 3.12+
  tokenizes an f-string into `FSTRING_START/MIDDLE/END` tokens while 3.11 keeps
  it as a single `STRING` token (247 of the 253 contain an f-string literal
  textually; 248 corpus records contain `FSTRING_*` tokens on 3.14).
* **3** are *path* divergences (one interpreter falls back, the other does not):
  the CR-bearing prose records (`\r` line endings) — 3.14's tokenizer raises
  (-> fallback), 3.11 tokenizes them (-> token path).

**Causality.** The base module `002177d` shows the *identical* 253 divergences
and the identical per-interpreter fingerprints (I3.4 table) — this iteration
neither introduced nor worsened them. The repo already knows this asymmetry for
the R-6 codemod: `tests/test_remediation_r15.py:1442` is gated
`sys.version_info < (3, 12)` with the reason *"3.12+ tokenizer: f-string
interpolations are token streams; on <=3.11 they are STRING content"*.

**Operational impact today: none.** All 253 are canonical singletons; the
canonical group structure (11 multi-member groups / 32 records) and the leak
closure (0 straddling groups) are identical on both interpreters. The exposure
is bookkeeping-only: a `canonical_owner` table materialized on 3.11 would hold
253 rows that a 3.12+ run would re-key (the rows are stale, not wrong), and
vice-versa. The project materializes the corpus on 3.14 and CI never
materializes it.

**One sentence in the new module docstring is inaccurate in general** (it is a
comment, not a behavior): *"Valid Python — the AST-verified corpus — never
produces a non-whitespace ERRORTOKEN, so corpus keys are identical across
interpreters and unchanged by this check."* The first clause is **true**
(verified: no corpus record produces a non-whitespace ERRORTOKEN on either
interpreter) and "unchanged by this check" is **true** (identical fingerprints),
but "corpus keys are identical across interpreters" is **false for those 253
records** — the f-string tokenizer change, not ERRORTOKENs, is the cause.
Recommended (non-blocking) wording fix: replace *"so corpus keys are identical
across interpreters"* with *"so this check cannot change a corpus key; note that
CPython 3.12+ tokenizes f-strings into FSTRING_* tokens (3.11 keeps one STRING
token), so 1.85% of the corpus keys differ between 3.11 and 3.12+ for that
independent reason."*

## I3.8 Scope

```
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,qa_qc/reports/NEAR-2_iter1_coder.md,
  tests/test_remediation_near2.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py" \
  --allow-untracked "qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
-> tracked modified : 5 (expected 5)      scope: PASS
-> untracked : 0 (all allowed)            untracked: PASS
-> checked 437 tracked file(s); the only changes are the 5 declared file(s)   byte-identity: PASS
-> checked 5 text file(s), 0 binary skipped                                   eol: PASS
TREE AUDIT: PASS
```

* `COMPLETION_SUBPLAN.md` is **committed and clean** (committed at `fecc8ed`),
  as stated in the brief — verified: it no longer appears in `git status`.
* No other test file changed this iteration (r13/r15 adaptations are committed
  at `002177d`).
* No behavior/schema change beyond the ERRORTOKEN branch: `SCHEMA_VERSION`
  stays 6; the only executable delta is the ERRORTOKEN test inside
  `_canonical_content_key`; the corpus fingerprints are unchanged (I3.4).
* **No genuine scope issue.** (This QA report itself is a tracked file edited by
  the verifier; it is the only artifact outside the coder's set.)

**Limitation of this verification:** only 3.14.6 and 3.11.18 are installed
locally, so CI's 3.13 leg was not executed here. By the repo's own r15 pin,
3.12/3.13/3.14 share the f-string tokenization, so the 3.13 leg should match
3.14 (the 253-record divergence is a 3.11-only phenomenon); this is an
inference from the repo's documented behavior, not a measurement.

## I3.9 Per-criterion table (iteration 3)

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| 1 | 3.14 `pytest tests -q` -> 662 passed / 1 skipped | **PASS** | I3.1 #1 |
| 2 | 3.11 `pytest tests -q` -> 661 passed / 2 skipped, extra skip = the pre-existing r15 3.12+-gated test (not a new skip) | **PASS** | I3.1 #2 + `-rs` output (`r15:402` importorskip + `r15:1442` skipif) |
| 3 | NEAR-2 file `-v` -> 20 passed on both | **PASS** | I3.1 #3/#4 |
| 4 | pyflakes 0 on both | **PASS** | I3.1 #5/#6 |
| 5 | probes 0/13 (default exit 1), sentinel exit 0, on both | **PASS** | I3.1 #7/#8 — no probe re-confirmed |
| 6 | Key equivalence: prose == whitespace hash and identical across versions; valid CODE and its comment/whitespace variant identical across versions and on the token path | **PASS** | I3.2 — `27f388d79e65...` / `2961b5dde472...` on both interpreters |
| 7 | Fix boundary: non-whitespace ERRORTOKEN -> fallback; whitespace-only ERRORTOKEN not misrouted; comments/blank lines still unify | **PASS** | I3.3 — `\xa0`/`\x0b` stay on the token path; the variant set collapses to one key on both |
| 8 | Corpus unchanged (meter 60); no corpus key changed by the fix; `canonical_owner` table not orphaned | **PASS** | I3.4 — meter 60; base-vs-fixed fingerprints identical on both interpreters; 13,636 rows / 0 orphans / every owner sha resolves on 3.14 |
| 9 | Falsification at `002177d` with the 3.11 venv -> 2 failed / 18 passed | **PASS** | I3.5 — exactly the two prose/ERRORTOKEN tests fail with the pre-fix token-stream key |
| 10 | New test non-vacuous | **PASS** | I3.6 — killed by the pre-fix module on 3.11; pins three distinct properties |
| 11 | Scope: only the module, the NEAR-2 test file, r6/r16 literals, the report; no other test changed; `COMPLETION_SUBPLAN.md` committed and clean | **PASS** | I3.0 + I3.8 — tree audit PASS, 437 tracked files byte-identical apart from the 5 declared |
| 12 | (Pre-existing, not iteration-3) 253 AST-valid corpus records key differently on 3.11 vs 3.12+ (PEP 701 f-string tokenizer + 3 CR-prose path records) | **REPORTED — not a regression** | I3.7 — identical at the base commit; 0 of them are canonical singletons; leak closure identical on both interpreters |

---

VERDICT: PASS

The 3.11 CI fix is correct and complete: both interpreters are green (3.14
662 passed / 1 skipped; 3.11 661 passed / 2 skipped, the extra skip being the
pre-existing r15 3.12+-gated test), the NEAR-2 file is 20/20 on both, pyflakes
is 0 on both and the probes/sentinel are unchanged on both. The prose fixture
now keys `27f388d79e65...` (the whitespace hash) identically on 3.11 and 3.14,
while valid Python and its comment/whitespace variant key `2961b5dde472...` via
the token path on both; whitespace-only ERRORTOKENs are not misrouted and
comments/blank lines still unify. The fix changes **no** corpus key — the
base-commit and fixed corpus fingerprints are identical on each interpreter
(`39ebf847...` on 3.14, `272f6df3...` on 3.11) — the `canonical_owner` table is
intact on 3.14 (13,636 rows, 0 orphans, every owner sha resolves to its own
key) and the meter still reports 60. Falsification at `002177d` with the 3.11
venv reproduces the CI failure exactly (2 failed / 18 passed), so the new test
is non-vacuous. Scope is clean (tree audit PASS; only the module, the NEAR-2
test file, the r6/r16 version literals and the report; `COMPLETION_SUBPLAN.md`
committed and clean). One pre-existing, non-regression finding is escalated in
I3.7: 253 AST-valid corpus records key differently on 3.11 vs 3.12+ because of
CPython's PEP 701 f-string tokenization (identically at the base commit; all
253 are canonical singletons, so the leak closure is unchanged) — plus one
docstring sentence that should be reworded.

Report: `qa_qc/reports/NEAR-2_iter1_qa.md` (Iteration 3 section appended).

---

# CORRECTION (2026-11-30, post-audit) — to the Iteration 3 section above

**Trigger.** `qa_qc/reports/NEAR-2_iter3_audit.md` — finding **F2** (*"QA's
I3.7 impact claim is wrong in its second half"*, material) and finding **F3**
(*"Empty-key aliasing is a latent design wart, not a live defect"*), plus the
auditor's commit-gate directive **REQUIRED-CHANGES item 2** (*"I3.7: correct the
impact statement to match measurement"*). The auditor's verdict on iteration 3
is **APPROVE**; the correction below is to **this QA report's wording**, not to
the code, and it does not change the iteration-3 verdict.

**Nothing in the Iteration 3 section above has been rewritten.** This section
records what was wrong, why it was wrong, and the corrected measurements.

## C1. What I wrote, and the root cause of my error

Two statements in the Iteration 3 section are wrong for the **3.11** view:

* I3.4, table *"Does the divergence affect the leak closure?"* —
  *"canonical groups straddling train/eval | **0** | **0**"* (columns 3.14 / 3.11);
* I3.7 — *"All 253 are canonical singletons, so the split-ownership structure is
  identical on both interpreters and the NEAR-2 closure holds on both"*, and the
  same claim repeated in the closing summary (*"all 253 are canonical singletons,
  so the leak closure is unchanged"*).

**Root cause — a defect in my own measurement script, not a dispute about
facts.** The iteration-3 helper `%TEMP%\near2_iter3\severity.py` loaded the
**3.14 key dump unconditionally** (`k314 = json.load(...)`) and built the
canonical grouping from it on *both* legs. The "0 straddling groups on 3.11"
line was therefore a **3.14 measurement printed under the 3.11 heading** — the
3.11 key view was never grouped at all. The auditor's F2 is correct; that
claim was never measured. (Corroboration: the auditor's own fingerprints count
13,636 groups on 3.14 and 13,631 on 3.11 — the same two counts I measured.)

## C2. Corrected measurement — each interpreter grouped with **its own** keys

`%TEMP%\near2_iter3\correction_check.py` (run under 3.14 and 3.11; each leg
computes and groups its **own** keys):

| measurement | 3.14.6 (production runtime) | 3.11.18 |
|---|---|---|
| records | 13,657 | 13,657 |
| canonical groups | 13,636 | 13,631 |
| **straddling groups (train<->eval)** | **0** | **1** |
| empty-key group `e3b0c44298fc…` (= `sha256("")` = `sha256(" ".join([]))`) | **8 members**, all `train` (8 comment-only `jtatman/python-github-code-instruct-filtered-5k` records) | **13 members**, `train`×12 + `eval`×1 |
| the 5 extra members (3.11 only) | — | `dipesh/python-code-ds-mini`, comment- and CR-heavy, **4 train + 1 eval**: `ca4677236a57`, `6d14f8f40cc7`, `82b36ca3984b`, `d1696da089b7` (train) and `0166ce2feb0a` (eval, *"# Write a Python program to sort a list of elements using Tr…"*) |
| why they merge | they key **distinctly** on 3.14 (`3d4e724a…`, `d4baa3b6…`, `beb9800e…`, `02faff0c…`, `ceeaa4ca…`) | their content is pure COMMENT/NL noise after 3.11's coarser tokenizer → **empty token stream** → the same digest as the empty join |
| all 5 are members of the 253-divergence set | yes | yes (verified individually) |

**The 253-record divergence count reproduces** (auditor F2(a)): 250 are
token-stream divergences (247 of them with visible f-string syntax — PEP 701:
3.12+ splits f-strings into `FSTRING_*` runs, 3.11 keeps one `STRING` token) and
3 are path divergences (CR-bearing prose that 3.14's tokenizer rejects).

**Nature of the 3.11 group — FALSE MERGE, not a missed leak.** The 13 members
are genuinely *different* programs (different comment bodies: *"iterates the
integers from 1 to a given number"*, *"reads a given expression and evaluates
it"*, *"removes sublists …"*, *"sorts unsorted strings using natural sort"*,
*"sorts a list of elements using Tree sort"*, plus the 8 one-line comment
programs). Unifying them is conservative, not a leak.

**The concrete hazard, measured.** A **3.11 compaction over the live staging
tree + the live state DB** (copied to TEMP, `%TEMP%\near2_iter3\rehome.py`):

```
interpreter 3.11.18: compaction over the live staging+DB
   records before=13657 after=13657 ; SPLIT CHANGED = 1
      sha 0166ce2feb0a  eval -> train   ds=dipesh/python-code-ds-mini
   records only in the materialized output: 0
```

and a **3.14 compaction over that same (already 3.11-mutated) tree**:

```
interpreter 3.14.6: compaction over the 3.11-mutated TEMP tree
   records=13657 ; SPLIT vs committed corpus = 0
```

→ the cross-interpreter split instability is **bounded (exactly 1 record) and
self-limiting** (it reverses on return to 3.14); no record is lost either way
(13,657 → 13,657).

## C3. The corrected impact statement (this is the text that should stand)

> **253** corpus records key differently on 3.11 than on 3.12+ (PEP 701
> f-strings; 3.11 CR leniency) — reproduced, identical at the base commit.
> **In the 3.14 (production runtime) key view all 253 are canonical singletons
> and there are 0 straddling groups (13,636 groups).** In the **3.11 key view**
> 5 of those 253 (the comment/CR-heavy `dipesh/python-code-ds-mini` records,
> 4 train + 1 eval) are **not** singletons: 3.11 tokenizes them to pure
> COMMENT/NL noise → an empty token stream → the empty-join key `e3b0c442…`,
> where they join the 8 existing empty-key records into **one 13-member
> straddling group** (train×12 + eval×1); 3.11 computes 13,631 groups with
> **1** straddling group. That group is a **false-merge artifact of 3.11's
> coarser tokenizer, not a missed leak**. A 3.11 compaction over the same
> staging + DB re-homes **1** eval record to train (bounded, self-limiting,
> reverses on return to 3.14); the committed 3.14 state is unaffected.
> **NEAR-2's guarantee is PER-INTERPRETER: "0 same-canonical-key cross-split
> pairs under the key the running interpreter computes at compaction time".**
> The production runtime is 3.14; the state DB and the staging tree are
> environment-local, and CI never runs the pipeline.

## C4. Empty-key aliasing (auditor F3) — and a correction to my own iteration-1/2 claim

Verified on **both** interpreters (`%TEMP%\near2_iter3\empty_alias.py`):

| input | path taken | key |
|---|---|---|
| `""` (empty text) | token path, empty join | `e3b0c44298fc…` |
| `"   \n\t  "` (whitespace-only text) | **fallback** path, `re.sub(r"\s+"," ",…).strip()` → `""` | `e3b0c44298fc…` |
| `"# only a comment\n"` (comment-only program) | token path, all tokens skipped → empty join | `e3b0c44298fc…` |
| `"## header\n#import x\n"` | token path, empty join | `e3b0c44298fc…` |

`e3b0c44298fc…` == `sha256("")` == `sha256(" ".join([]))` — so the **token path
of comment-only code and the fallback path of whitespace-only text alias onto
the same digest**. This falsifies my own iteration-1/2 claim in §3 of this
report (*"d/fallback-vs-token-disjoint — different paths → different key
spaces"*): that held for the sample I checked (`"It's Paris."` vs
`"It ' s Paris ."`) but is **false at the empty string**. Corrected statement:
**the two key spaces are disjoint except that both collapse to the empty join.**

On 3.14 this is **benign** — the 8 comment-only records already share the empty
key and 3.14 straddling stays 0 — but it is the **amplifier** that turns 3.11's
CR leniency into the single straddling group above.

**Carried to NEAR-3 as a design input** (auditor F3 / suggestion 1):
**path-tag the hash input** (e.g. hash `"T:" + join` for the token path and
`"F:" + normalized_text` for the fallback) so the two key spaces can never
alias. That change re-keys the live 13,636-row owners table, so it belongs in
NEAR-3's design, not in a new NEAR-2 iteration (auditor F4: *document, do not
iterate*).

## C5. Effect on the iteration-3 verdict

**Unchanged.** The iteration-3 *code* remains correct and was not touched by
this correction: the non-whitespace-ERRORTOKEN rule is right, the corpus
fingerprints are base == fixed on both interpreters (no corpus key changed by
the fix), both batteries are green (3.14 662 passed / 1 skipped; 3.11 661
passed / 2 skipped), the falsification signature is right (2 failed / 18 passed
at `002177d` on 3.11), and the scope is clean. The correction concerns **one
impact clause in this QA report** (and, separately, the module docstring
sentence the auditor gated in its own REQUIRED-CHANGES item 1 — a source change
that is the coder's/auditor's to apply, not this report's). No source or test
file was modified by this correction.

**Status of the auditor's other two gate items at the time of this correction**
(factual, for the record - neither was done by this report): the module
docstring was reworded by the owner/coder session at 07:55:47 on 2026-11-30 and
now states *"this check changes NO corpus key on ANY interpreter
(fingerprint-verified on 3.11 and 3.14)"* and *"Canonical keys are
PER-INTERPRETER by construction: the token stream itself is CPython-version
dependent (PEP 701 f-string tokenization from 3.12; 3.11's CR leniency), so
~1.85% of the live corpus (253 AST-valid records at the fingerprint measurement)
keys differently on 3.11 than on 3.14 ... the state DB and staging tree are
environment-local, the production runtime is 3.14 ... NO cross-interpreter key
identity is claimed or guaranteed"* - i.e. it now matches the corrected
per-interpreter guarantee in C3. The cycle-log DONE row (auditor
REQUIRED-CHANGES item 3) was likewise touched by the owner session at 07:56
(qa_qc/cycle_log.md). Both edits are outside the change set of this
correction, which touches only this report.

VERDICT: PASS

Iteration 3 remains **PASS** (the auditor's verdict: APPROVE). This correction
fixes my own wording only: the iteration-3 I3.4/I3.7 impact clause was wrong
because my severity helper grouped the corpus with the 3.14 key dump on both
legs, so the 3.11 view was never measured. Re-measured per interpreter: 3.14
(production runtime) has 13,636 canonical groups and **0 straddling**; 3.11 has
13,631 groups and **1 straddling** — the empty-token-stream key `e3b0c442…`,
where 5 comment/CR-heavy `dipesh` records (4 train + 1 eval) that 3.14 keys
distinctly false-merge with the 8 comment-only empty-key records (different
programs, so a false merge, not a missed leak). A 3.11 compaction over the live
staging + DB re-homes exactly **1** eval record to train and a following 3.14
compaction restores the committed assignment exactly — bounded and
self-limiting. The 253-record cross-interpreter divergence count reproduces
(PEP 701 f-strings + 3 CR-prose records) and is unchanged by the fix. I also
correct my own iteration-1/2 claim that the fallback and token key spaces are
disjoint: both alias to the empty join (`e3b0c442…`), verified on both
interpreters — benign on 3.14, the amplifier of the 3.11 false merge, and a
**path-tagged-hashing design input for NEAR-3**. NEAR-2's guarantee is
**per-interpreter** (0 same-canonical-key cross-split pairs under the key the
running interpreter computes); 3.14 is the production runtime. No source or
test file was modified.

Report: `qa_qc/reports/NEAR-2_iter1_qa.md` (Correction section appended).
