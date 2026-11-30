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

VERDICT: PASS

Both new tests were read in full: they build the exact required states (a
migrated-v5 scar with two opposite-split `content_index` claims and an empty
`canonical_owner`; a crash-window canonical claim with no `content_index` claim
for the owner) and assert load-bearing, non-tautological facts — each is killed
by a concrete mutant. Battery green: 661 passed / 1 skipped, near2 file 19
passed, pyflakes 0, probes 0/13 (exit 1), sentinel exit 0. Mutant verification
in a TEMP sandbox (the repo was never mutated): the own-claim-precedence mutant
A2 fails **only** the new scar test (line 413, `'eval' != 'train'`) with 660/661
of the whole suite still green, and the own-sha-in-absent-branch mutant B fails
**only** the new crash-window test (line 452; the `lookup_content(V_sha) is None`
assertion is violated too) — the two new tests are the unique guards in the
entire suite, which is exactly the auditor's iteration-1 gap. Corpus unchanged
(train/eval/quarantine hashes byte-identical, meter still 60); scope is the test
file plus a 3→4 comment-line module delta (no behavior/schema/version change),
tree audit PASS with only the two orchestrator-owned files outside the coder's
declared set; the staging-order claim verified (sorted-by-path read, sanitized
dataset id dominates the sort key, the two file-name pairs genuinely encode
both orders, and an oldest-claim-wins mutant is caught by the mirror half).

Report: `qa_qc/reports/NEAR-2_iter1_qa.md` (Iteration 2 section appended).
