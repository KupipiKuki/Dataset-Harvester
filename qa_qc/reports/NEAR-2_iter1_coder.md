# NEAR-2 iteration 1 — CODER report

Task: canonical-content split ownership (formatting variants of the same code
share their first-seen owner's split). Base commit `cb5d1ca`. Windows, Python 3.14.

## Files changed

| File | Change |
|---|---|
| `gemma_dataset_harvester.py` | `_canonical_content_key` (pure tokenize-based key + whitespace-normalized fallback); `canonical_owner` table (schema v6) + `lookup_canonical_owner` / `claim_canonical_owner` (first-wins, INSERT OR IGNORE); `_compact_category` resolves each record's split through the canonical owner; `SCHEMA_VERSION` 5→6; `HARVESTER_VERSION` → `"0.9.0-live5"`; docstring/comment updates. |
| `tests/test_remediation_near2.py` | NEW — 17 regression tests (key purity/equality/difference/fallback; v6 schema + migration; owner lookup/claim round-trip + first-wins; compaction unification, count preservation, unique-record split preservation, exact-dedup untouched, idempotence; end-to-end zero-cross-split check). |
| `tests/test_remediation_r6.py` | Version literal only (`0.9.0-live4` → `0.9.0-live5`, line 434 pin). |
| `tests/test_remediation_r16.py` | Version literal only (`0.9.0-live4` → `0.9.0-live5`, line 1076 pin). |
| `tests/test_remediation_r13.py` | DEVIATION (fence conflict): `assert gh.SCHEMA_VERSION == 5` → `== 6` (line 856) — a version literal that the mandated SCHEMA_VERSION 5→6 bump cannot coexist with. |
| `tests/test_remediation_r15.py` | DEVIATION (fence conflict): line 1371 "only new table" set assertion `{schema_map_cache}` → `{schema_map_cache, canonical_owner}` — a schema-shape pin that the mandated new v6 table cannot coexist with. Nothing else in that file touched. |

Nothing committed. `COMPLETION_SUBPLAN.md` was already modified by the owner
session before this iteration started (NEAR-2 decision table) and was not touched.

## Approach

Root cause: split ownership was keyed on exact `sha256(full_code)`, which by
design gives two formatting variants of the same code two different ownership
rows — so whitespace/indentation/comment variants can straddle train/eval
(the 69 measured cross-split near-dup pairs). Fix: a second, canonical identity
level. `_canonical_content_key` hashes the tokenize token stream minus
COMMENT/NL/NEWLINE/INDENT/DEDENT/ENCODING/ENDMARKER tokens (token strings
verbatim, so string content stays in the key); a whitespace-normalized sha256
fallback covers text the tokenizer cannot stream. Compaction resolves every
record's split through the canonical owner: the first-seen variant (in the
existing deterministic staging order) claims the key and its exact-sha
content_index row remains the split authority; variants never get their own
content_index claim, are never deleted or merged, and keep their own exact
sha in the presence ledger. The row loop (`harvest_category`), `_content_sha256`,
presence/dedup behavior, and the record schema are unchanged.

## Acceptance criteria (task rows)

1. **Pure helper `_canonical_content_key`** — implemented exactly as specified
   (tokenize → skip formatting tokens → join with single space → sha256;
   `TokenError`/`SyntaxError`/`IndentationError` → `re.sub(r"\s+", " ", …)`
   fallback; documented that AST-verified corpus records take the token path).
   Evidence: `test_canonical_key_*` (7 tests). One refinement pinned by test:
   plain prose tokenizes fine, so the fallback only fires for tokenizer-hostile
   prose (odd quote count) or invalid code — see test docstring.
2. **Schema v6 + canonical owner table** — `SCHEMA_VERSION = 6`; DDL per spec;
   `lookup_canonical_owner` / `claim_canonical_owner` mirror the claim helpers.
   Evidence: `test_fresh_db_sets_schema_v6_and_creates_canonical_owner`,
   `test_migration_v5_to_v6_creates_canonical_owner`,
   `test_lookup_claim_canonical_owner_roundtrip`,
   `test_claim_canonical_owner_first_wins`. Real DB: `user_version = 6`,
   13,636 owner rows, all distinct.
3. **Compaction unifies splits** — owner routing implemented with the exact
   guard structure preserved. Evidence:
   `test_compaction_routes_variant_into_owner_split` (counterfactual: variant's
   own sha is eval-holdout at 0.25 while owner is train — both materialize in
   train), `test_compaction_keeps_unique_record_prechange_split`,
   `test_compaction_preserves_record_count`,
   `test_compaction_exact_content_dedup_untouched`,
   `test_compaction_idempotent`, `test_end_to_end_two_cross_split_pairs_unified`.
4. **Row loop untouched** — `harvest_category` / `_content_sha256` /
   presence-dedup diffs: none. Evidence: full suite green (659 passed, 1 skipped);
   `quarantine.jsonl` byte-identical after two real-corpus compactions
   (sha256 `1298B0FA…31C44` before == after).
5. **Tests** — `tests/test_remediation_near2.py`, 17 tests (≥ 12 required).
6. **Version** — `HARVESTER_VERSION = "0.9.0-live5"`; docstring + comment +
   both named pins updated; no other test edits (two exceptions declared above).

## Falsification (executed)

Worktree at `cb5d1ca` (base), only `tests/test_remediation_near2.py` copied in,
base conftest:

```
python -m pytest tests/test_remediation_near2.py -q
→ 17 failed in 2.06s   (17 failed, 0 passed — every new test fails)
```

Failure modes at base: `AttributeError: _canonical_content_key`,
`assert gh.SCHEMA_VERSION == 6` → `5`, canonical_owner table absent
(sqlite3.OperationalError), and variant-routed-to-eval assertions.
Worktree removed (`git worktree prune` clean; `git worktree list` shows only
the main tree). No stash used.

## Acceptance measurement on the REAL corpus (executed)

Backups: `$env:TEMP\near2_backup\{train,eval,quarantine}.jsonl, harvester_state.db`
(+ a copy under `python_backup\` used for the before-analysis).

**BEFORE** (matches NEAR-1 exactly):

```
python qa_qc/near_dup_measure.py harvested_datasets/python
→ records 13657, candidate_pairs 4303, pairs_ge_0.9 94,
  pairs_threshold_to_0.9 178, cross_split_pairs 69
```

**Record counts**: before train 12,302 / eval 1,355 (13,657 total);
after train 12,307 / eval 1,350 (**13,657 total — unchanged**; 5 formatting-
variant records moved eval→train to follow their owners). quarantine.jsonl
byte-identical.

**AFTER** (one compaction, no network):

```
→ records 13657, candidate_pairs 4303, pairs_ge_0.9 94,
  pairs_threshold_to_0.9 178, cross_split_pairs 60
```

**Residual 60 pairs — analyzed, not forced.** Direct same-canonical-key check
over every cross-split candidate pair:

| | Before | After |
|---|---|---|
| cross-split pairs total | 69 | 60 |
| — same canonical key (in-scope, unifiable) | **9** | **0** |
| — different canonical key (token-differing) | 60 | 60 |

All 9 in-scope formatting-variant pairs collapsed (100% of the class NEAR-2
targets; **0 cross-split pairs remain under the same-canonical-key notion**).
All 60 residuals differ at the TOKEN level, e.g.:

- J=0.8906 `ot_find_studies(...)` vs `ot_find_tree(...)` — renamed identifier
  (semeru/code-text-python, train↔eval);
- J=0.8281–0.875 autogenerated parser headers whose bodies differ in real
  code lines (jtatman/python-github-code-instruct-filtered-5k, train↔eval);
- J=0.8438 two scraper functions differing in the URL string
  (`translasi.sanusi.me` vs `ortatranslations.blogspot.com`).

These are near-duplicates by shingle Jaccard but NOT formatting variants of one
piece of code; the mandated design (canonical key over exact tokens, no record
deletion, no approximate clustering) cannot and should not unify them. The
task's premise "the 69 measured pairs are formatting variants" was optimistic:
only 9 pairs (11 records' worth) were in-scope. Dropping the residual 60
requires an approximate-duplicate ownership rule (MinHash/LSH clustering),
explicitly the deferred alternative in the NEAR-1 recommendation.

**Idempotence on the real corpus**: second compaction produced byte-identical
`train.jsonl` + `eval.jsonl` (SHA256 compare) and a stable `canonical_owner`.

**Corpus left in the unified state** (backups retained in TEMP).

## Battery (executed)

```
python -m pytest tests -q
  → 659 passed, 1 skipped in 72.78s        (642 base + 17 new; base was 642+1)
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
  → exit 0 (clean)
python qa_qc/probe_findings.py
  → PROBES COMPLETE: 0/13 suspected defects confirmed. (exit 1 by design)
python qa_qc/probe_findings.py --expect-fixed
  → SENTINEL: all probes fixed (0 confirmed) - exit 0
python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,
  tests/test_remediation_r6.py,tests/test_remediation_r16.py" \
  --allow-untracked "tests/test_remediation_near2.py,.github/,pyproject.toml,
  handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" \
  --ignore-untracked "qwen-filesystem-mcp-reference.md"
  → FAIL scope: COMPLETION_SUBPLAN.md (pre-existing owner-session edit),
    tests/test_remediation_r13.py + tests/test_remediation_r15.py
    (mandated schema-pin adaptations — see deviations)
  → Re-run declaring those three files: TREE AUDIT: PASS
```

The prompt's expected count (654 = 642+12) assumed 12 new tests; the file
carries 17 (≥ 12 required), hence 659.

## Deviations (auditor attention)

1. **`tests/test_remediation_r13.py:856`** — `SCHEMA_VERSION == 5` → `== 6`.
   Frozen-suite literal pin in direct conflict with the mandated v6 bump; the
   task's "no other test edits" fence cannot be satisfied simultaneously.
   Single-line version-literal change only.
2. **`tests/test_remediation_r15.py:1371`** — "only new table" set assertion
   extended with `canonical_owner`. Same conflict class (schema-shape pin vs
   mandated new table). Single-line change; the rest of the migration compare
   (byte-identical pre-existing rows) still passes unmodified.
3. **Acceptance number** — `cross_split_pairs` measured 60, not 0; residual
   decomposed above (0 in-scope pairs remain). Reported with samples, not forced.

## Risks / decisions to scrutinize

- **First-owner-wins ordering**: the owner is the first record for a canonical
  key in the deterministic staging order (sorted staging paths, in-file order).
  Re-materialized corpora where variant order differs across datasets could
  assign the split differently than a re-harvest would; ownership is stable
  once claimed (INSERT OR IGNORE, never rewritten).
- **Comment-insensitive canonicalization**: a record whose only difference from
  another is comments/whitespace follows its peer's split — deliberate. Docstring
  CONTENT is part of STRING tokens and is NOT collapsed (only pure `#` comments
  are); two code samples differing in docstring text keep different keys.
- **Fallback asymmetry**: tokenizer-hostile text keys on whitespace-normalized
  raw text (comment content stays in the key); valid Python keys on the token
  stream (comments out). Same-key guarantee only within one path.
- **Crash window**: `claim_canonical_owner` commits before the owner's
  `claim_content`; a crash between them leaves a canonical row whose owner sha
  is claimless. Recovery is convergent (next compaction assigns + claims), but
  that assignment keys `is_eval_holdout` on the CLAIMING record rather than the
  original owner record — a one-in-2^32-ish split flip per affected key.
  Single-process runs + per-row commits keep the window tiny.
- **Stale aliases**: `content_index` rows for variants (claimed by older runs
  before NEAR-2) are now never consulted by compaction but remain in the table
  (content_index is never rebuilt/purged, per R-4). Harmless; adds a few KB.
- **Corpus state**: left unified. `pairs_ge_0.9` unchanged at 94 — the meter's
  near-dup pairs still exist as records (no deletion, by design); only the
  split boundary changed. Backups in `$env:TEMP\near2_backup\`.

## Iteration 2 (QAQC/auditor remediation — test-adequacy gaps only)

Rejected findings addressed: (a) no test reproduced the migrated-v5 scar state
(conflicting pre-existing content_index claims on one canonical key); (b) no
test killed the crash-window mutant (absent branch claiming the record's own
sha); (c) the R-16 bounded-growth note did not enumerate `canonical_owner`.

Module behavior, schema, version: **unchanged** (one comment line only).

Changes:

1. `tests/test_remediation_near2.py` — two new tests (17 -> 19):
   - `test_scar_state_migrated_v5_conflicting_claims`: fresh DB, both exact
     shas of one canonical key pre-claimed with OPPOSITE splits
     (owner_sha -> train, variant_sha -> eval), `canonical_owner` empty. Owner
     staged first -> both materialize in train; the variant's stale eval claim
     survives unconsulted; count preserved (2); second compaction byte-stable
     (read_bytes compare). Mirror half: variant staged first (its staging FILE
     sorts first — compaction reads staging in sorted-filename order) -> the
     group follows the VARIANT's eval claim, pinning first-seen-in-staging-order
     precedence, not "oldest claim" (canonical_owner row == variant sha there).
   - `test_crash_window_claim_without_content_index_converges`: pre-seed
     `claim_canonical_owner(K, O_sha)` with NO `content_index` claim for O_sha;
     stage only V; compact -> `lookup_content(O_sha)` present and
     `lookup_content(V_sha)` absent (kills the own-sha-claim mutant; the split
     comes from V's holdout bucket, eval at 0.25). Then add O to staging and
     re-compact -> O and V share one split, `canonical_owner` row still O_sha.
2. `gemma_dataset_harvester.py` — comment-only: the R-16 bounded-growth note's
   enumeration now reads "content_index / content_category / canonical_owner
   rows — one per distinct content sha (or canonical key) ever claimed".

Fixture note (found while building the mirror): staging-call order is
irrelevant — `_corpus_staging_files` reads sorted paths — so the tests encode
the intended first-seen order in the staging FILENAMES (`org/a_*` vs
`org/z_*`), matching the production reader exactly.

Battery (observed):
- `python -m pytest tests/test_remediation_near2.py -v` -> 19 passed
- `python -m pytest tests -q` -> 661 passed, 1 skipped
- pyflakes (module + tests + probe_findings) -> 0
- probes default -> 0/13 confirmed, exit 1; `--expect-fixed` -> SENTINEL exit 0
- real-corpus meter -> records 13657, pairs_ge_0.9 94, cross_split_pairs 60
  (unchanged from iteration 1; no code change touched the pipeline)
- tree audit declaring the full change set (gemma_dataset_harvester.py, r6/r16
  + iteration-1 r13/r15 adaptations, tests/test_remediation_near2.py untracked)
  -> PASS; still-failing files WITHOUT those declarations are the orchestrator's
  concurrent edits only: COMPLETION_SUBPLAN.md and
  qa_qc/reports/NEAR-1_corpus_measurement.md (NEAR-2 measurement correction +
  NEAR-3 scheduling, made by the owner session during this iteration; not mine).

## Iteration 3 — Python 3.11 ERRORTOKEN fallback

CI was red on 3.11: `test_canonical_key_non_python_prose_fallback_stable`
failed. Confirmed locally on 3.11.18 (`$env:TEMP\venv311`): the tokenizer is
lenient and YIELDS a non-whitespace `ERRORTOKEN` (observed strings `'?'` and
`"'"`) for the prose fixture where the 3.14 tokenizer RAISES `TokenError`,
so the documented "non-Python -> whitespace-collapse fallback" contract was
version-dependent (different keys per interpreter).

Module fix (behavior of valid-Python keys unchanged): in
`_canonical_content_key`, a NON-WHITESPACE `ERRORTOKEN` in the stream now
routes to the same whitespace-collapse fallback as the exception path
(whitespace-only ERRORTOKENs ignored). Docstring documents the rule and the
3.11-vs-3.12+ leniency (why the explicit check exists, not just the except).
Nothing else changed: string contents preserved, token differences preserved,
comments/formatting ignored, fallback regex unchanged. Observed: the prose
fixture now keys `27f388d7…` on BOTH interpreters; valid Python keys
(`2961b5dd…` for the CODE fixture) are identical on both and untouched.

Tests: the existing 19 kept unweakened; one new
`test_canonical_key_prose_fallback_and_valid_python_token_path` pins (a) the
prose key == whitespace-normalized hash on BOTH interpreters, (b) the fallback
SIGNAL is exactly one of the two shapes (raises, or yields a non-whitespace
ERRORTOKEN — asserted by probing the stream), (c) valid Python does NOT take
the fallback (key != whitespace-normalized hash) and token-path variants still
share the key. NEAR-2 file: 20 tests.

Version: `HARVESTER_VERSION` -> `"0.9.0-live6"`; docstring + version comment +
r6:434 and r16:1076 literals updated.

Cross-version verification (observed):
- 3.14: `python -m pytest tests -q` -> **662 passed, 1 skipped**;
  `tests/test_remediation_near2.py -v` -> **20 passed**; pyflakes 0;
  probes 0/13 exit 1; `--expect-fixed` SENTINEL exit 0.
- 3.11.18 venv: `pytest tests -q` -> **661 passed, 2 skipped** (same 663
  collected, zero failures). The skip delta is pre-existing and documented,
  not a regression: `test_remediation_r15.py:1442` is version-gated by design
  ("3.12+ tokenizer ... on <=3.11 — R-16 CI matrix must cover 3.11"), plus the
  freshness-auditor `importorskip` in that venv.
  `tests/test_remediation_near2.py` -> 20 passed on 3.11. 3.11 pyflakes 0.
- Real-corpus meter unchanged: records 13657, pairs_ge_0.9 94,
  cross_split_pairs 60.

Falsification (executed): worktree detached at `002177d`, only the new
`tests/test_remediation_near2.py` copied in, run with the 3.11 venv:
**2 failed, 18 passed** — the existing prose test AND the new ERRORTOKEN pin
both fail there (reproducing the CI failure); worktree removed
(`git worktree list` shows only main), no stash.

Tree audit: PASS declaring `gemma_dataset_harvester.py,
tests/test_remediation_near2.py, tests/test_remediation_r6.py,
tests/test_remediation_r16.py` (+ report under the qa_qc/reports/ allowance).
The orchestrator's `COMPLETION_SUBPLAN.md` edit was committed at fecc8ed and
is no longer dirty. No live harvest run; nothing committed.

## Iteration 3 — commit-gate docstring

Auditor APPROVE with one required correction: the `_canonical_content_key`
docstring's clause "corpus keys are identical across interpreters" was FALSE —
the auditor's fingerprints show **253 AST-valid corpus records (~1.85%)** key
differently on 3.11 vs 3.12+ because the token stream itself is
CPython-version dependent (PEP 701 f-string tokenization from 3.12; 3.11 CR
leniency). Only the narrower clause "unchanged by this check" was true.

Hunk (docstring only — no behavior, no test, no version change):

```diff
@@ def _canonical_content_key docstring @@
-        to the same fallback (whitespace-only ERRORTOKENs, which 3.11
-        can emit for stray layout characters, are ignored). Valid
-        Python — the AST-verified corpus — never produces a
-        non-whitespace ERRORTOKEN, so corpus keys are identical across
-        interpreters and unchanged by this check; it exists because the
-        leniency alone would make the documented "non-Python -> fallback"
-        contract version-dependent (observed: 3.14 key != 3.11 key for
-        the same prose, before the explicit check).
+        to the same fallback (whitespace-only ERRORTOKENs, which 3.11
+        can emit for stray layout characters, are ignored). Valid
+        Python — the AST-verified corpus — never produces a
+        non-whitespace ERRORTOKEN, so this check changes NO corpus key
+        on ANY interpreter (fingerprint-verified on 3.11 and 3.14); it
+        exists because the leniency alone would make the documented
+        "non-Python -> fallback" contract version-dependent (observed:
+        3.14 key != 3.11 key for the same prose, before the explicit
+        check).
+
+    Canonical keys are PER-INTERPRETER by construction: the token stream
+    itself is CPython-version dependent (PEP 701 f-string tokenization
+    from 3.12; 3.11's CR leniency), so ~1.85% of the live corpus (253
+    AST-valid records at the fingerprint measurement) keys differently
+    on 3.11 than on 3.14. This is accepted, not hidden: the state DB and
+    staging tree are environment-local, the production runtime is 3.14,
+    and split ownership is stable within one environment. NO
+    cross-interpreter key identity is claimed or guaranteed.
```

Residual-claim sweep of the module (no other interpreter-identity claim):
- module docstring line ~196 and version comment line ~700 say "the canonical
  key's NON-PYTHON FALLBACK is interpreter-stable" — scoped to the fallback
  path, where both interpreters route the same non-Python text to the same
  whitespace-collapse hash (TRUE; the 253 differing records are token-path,
  AST-valid records, not fallback records). Not a corpus-key-identity claim.
- `_canonical_content_key`'s docstring now explicitly disclaims
  cross-interpreter key identity.

Verification (observed):
- `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`
  -> exit 0
- 3.14: `python -m pytest tests -q` -> **662 passed, 1 skipped**
- 3.11.18 venv: `pytest tests -q` -> **661 passed, 2 skipped** (same 663
  collected, 0 failures; extra skip = pre-existing documented r15:1442 3.12+
  gate + freshness-auditor importorskip)
- Doc-only change: no test edited, no code path touched.

Note for the auditor: while this docstring edit was in the working tree, the
orchestrator committed the in-flight iteration-3 state as `7970e19`, which
therefore ALSO contains this commit-gate docstring fix; the remaining dirty
file `PROJECT_STATE_HANDOFF.md` is the orchestrator's (not mine). Nothing
committed by this session.
