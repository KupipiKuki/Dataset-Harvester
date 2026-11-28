# R-13 — Iteration 1 — QAQC Verification Report

**Task:** R-13 | P2 | Schema-map cache keyed by column fingerprint (skip LLM when unchanged) |
Opt-1, cost | 0.5 dd | Second run with identical columns makes 0 LLM calls (counter in manifest)

**Verifier:** QAQC (independent of the coder; **no** source/test/probe file was modified — my
artifacts are `qa_qc/reports/R-13_iter1_*` only)
**HEAD under test:** `2902a06` (R-12), tree DIRTY (expected)
**Date:** 2026-11-28

---

## 1. Verdict summary

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | Standing battery 1 — `python -m pytest tests -q` | **PASS** | `360 passed in 14.81s` (336 pre-existing + 24 new r13) |
| 2 | Standing battery 2 — `python -m pyflakes <module> tests qa_qc` | **PASS** | `exit=0`, **zero** findings (my own QAQC scripts included) |
| 3 | Standing battery 3 — frozen probes (13) | **PASS** | `PROBES COMPLETE: 0/13 suspected defects confirmed` — **13/13 `[INFO]`, 0 `BUG-CONFIRMED`, no regression flip** |
| 4 | Standing battery 4 — byte-identity wall vs `2902a06` | **PASS** | diff over the 11 frozen paths = **EMPTY**; r8/r6 diffs = **exactly** the two declared adaptation hunks |
| 5 | Standing battery 5 — falsification (22F/2P) + 4-way deviation matrix | **PASS** | `22 failed, 2 passed` reproduced in a scratch worktree at `2902a06`; both passers independently judged legitimate; 4-way matrix executed |
| 6 | Standing battery 6 — `python qa_qc/reports/R-1_iter1_checks.py` | **PASS** | `ok` / `EXIT=0` — choke-point regression suite still green |
| 7 | Own adversarial matrix — `qa_qc/reports/R-13_iter1_verify.py` | **PASS** | **158/158** checks pass |
| 8 | Own structural matrix — `qa_qc/reports/R-13_iter1_struct.py` | **PASS** | **5/5** pass (single choke point, canonical map reaches `normalize_row`, no third parsing layer) |
| 9 | Acceptance C1 — schema-map cache keyed by **column fingerprint** | **PASS** | §3-A1, §5-C1 |
| 10 | Acceptance C2 — LLM **skipped when columns unchanged** | **PASS** | §3-A2 (`http` delta = 0, `hits=2`) |
| 11 | Acceptance C3 — "second run with identical columns makes **0 LLM calls**" | **PASS** (both readings) | §3-A3 — literal (skip-driven) **and** cache-driven (version-bump) measured at the HTTP boundary |
| 12 | Acceptance C4 — **counter in the manifest** | **PASS** | §3-A4 — `schema_cache_hits`/`schema_cache_misses` ride `manifest["categories"][]` verbatim |
| 13 | Binding C5 — [carried R-1] rehydrated entries re-pass `parse_schema_map`; **no third parsing layer** | **PASS** | §5-C5 — 14 poison shapes, parse-spy proves the choke point runs on the cached bytes |
| 14 | Binding C6 — R-3 harvest-site re-validation unchanged and still runs on cached maps | **PASS** | §5-C6 — AST: re-validation is downstream of the cache lookup and **not** inside an `if cache_hit` branch |
| 15 | Binding C7 — cache in the state DB; `SCHEMA_VERSION` bump for the new table | **PASS** | §5-C7 — `schema_map_cache` table, `SCHEMA_VERSION 4 → 5`, real v4→v5 migration verified |
| 16 | Binding C8 — [carried R-12] pipeline shape `preview → close → verdict → FRESH bulk open` | **PASS** | §5-C8 — own event-armed loader: `[open s1, close s1, open s2, close s2]` on a hit |
| 17 | Binding C9 — a cache hit must **not** reuse the preview iterator | **PASS** | §5-C9 — preview pulled exactly 3 rows, bulk re-opened a fresh stream (10 pulls) |
| 18 | Binding C10 — `rows_scanned` / `scan_cap` / truncation **cache-independent** | **PASS** | §5-C10 — identical on hit vs miss, incl. a genuinely truncated catalog |
| 19 | Binding C11 — cache-hit counter = bounded scalar in the category summary, `manifest["categories"]` verbatim | **PASS** | §5-C11 — `int` counters; manifest top-level and `run{}` key sets byte-identical to the R-12 shape |
| 20 | Fence F1 — staging/compaction, slicer, license-gate ordering, revision stage, 11-status taxonomy, `categories.yaml`, `requirements.txt`, probe file | **PASS** | §5-F1 |
| 21 | Fence F2 — `HARVESTER_VERSION` stays `0.9.0-r10` | **PASS** | `gh.HARVESTER_VERSION == '0.9.0-r10'` |
| 22 | Deviation D1 — `tests/test_remediation_r8.py` floor-pin (`== 4` → `>= 4`) | **RATIFIED** | §4-D1 (R-5's own `>= 3` precedent at r5:546) |
| 23 | Deviation D2 — `tests/test_remediation_r6.py` run-2 column-set change | **RATIFIED** | §4-D2 (zero assert lines changed; pin preserved) |
| 24 | Scope — diff confined to the 4 claimed paths; no new deps | **PASS** | §6 |

**No acceptance miss, no weakened assertion, no scope violation, no truthfulness violation found.**
8 non-blocking flags are recorded in §8 for the auditor.

---

## 2. Standing battery — commands run and raw output

### 2.1 `python -m pytest tests -q`
```
........................................................................ [ 60%]
........................................................................ [ 80%]
........................................................................ [100%]
360 passed in 14.81s
```
Baseline at `2902a06` was 336; `tests/test_remediation_r13.py` adds **24** → 360. ✔

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`
```
PYFLAKES_EXIT=0
```
Zero findings (my own QAQC scripts were cleaned of unused-import/unused-local findings before the
final run, so the sweep is a genuine whole-tree check).

### 2.3 `python qa_qc/probe_findings.py` — per-probe lines (exit code ignored by mandate)
```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record
[INFO] P2a decorated function sliced WITHOUT its decorator
[INFO] P2b async def functions are never harvested
[INFO] P3 substring deprecation check quarantines VALID code
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run
[INFO] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run
[INFO] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist
[INFO] P8 identical full_code with different headers lands in BOTH splits

PROBES COMPLETE: 0/13 suspected defects confirmed.
```
**13/13 INFO, 0 BUG-CONFIRMED.** No probe previously `INFO` flipped to `BUG-CONFIRMED` →
**no regression**. (Exit code 1 is the probe file's normal sentinel; ignored per mandate.)
Full capture: `qa_qc/reports/R-13_iter1_probe_out.txt`.

### 2.4 Byte-identity wall vs `2902a06`
```
git diff 2902a06 --stat -- categories.yaml requirements.txt qa_qc/probe_findings.py \
  tests/test_remediation_r1.py r3 r4 r5 r7 r9 r10 r12 tests/test_harvester.py
-> EMPTY (byte-identical)

git diff 2902a06 --numstat -- tests/
   16  1  tests/test_remediation_r6.py
    7  1  tests/test_remediation_r8.py
```
Only r6/r8 carry diffs, and both are the **declared** adaptation hunks (§4).

### 2.5 `git status --porcelain --untracked-files=all`
```
 M gemma_dataset_harvester.py
 M tests/test_remediation_r6.py
 M tests/test_remediation_r8.py
?? qa_qc/reports/R-13_iter1_diag.py          (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_diag2.py         (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_grep.py          (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_module.diff      (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_struct.py        (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_verify.py        (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_verify_out.txt   (QAQC artifact — mine)
?? qa_qc/reports/R-13_iter1_probe_out.txt    (QAQC artifact — mine)
?? tests/test_remediation_r13.py
```
**Exactly** the four expected paths plus my own `qa_qc/reports/R-13_iter1_*` artifacts. No other
file touched. `git diff 2902a06 --stat`: `gemma_dataset_harvester.py | 263 +++--`,
`tests/test_remediation_r6.py | 17 +-`, `tests/test_remediation_r8.py | 8 +-`
(3 files changed, 253 insertions, 35 deletions; the new r13 file is untracked).

### 2.6 `python qa_qc/reports/R-1_iter1_checks.py`
```
... (all [OK ] lines) ...
ok
EXIT=0
```
The carried R-1 choke-point regression suite (including its explicit-`None` probe) is still green
against the widened signature.

---

## 3. Acceptance-criteria audit (per-criterion)

### C1 — A schema-map cache exists, keyed by **column fingerprint** → **PASS**
Implementation: `schema_map_cache` table, `PRIMARY KEY (category, dataset_id, col_fingerprint)`;
`_column_fingerprint(columns) = json.dumps(sorted(columns))` (module line 1132).

Evidence (`R-13_iter1_verify.py` §(vii)):
```
[OK ] (vii) :: order-only permutation -> same key
[OK ] (vii) :: delimiter-collision class stays distinct
[OK ] (vii) :: unicode column names: distinct + stable -- ["caf\u00e9", "\u00e8l\u00e8ve"]
[OK ] (vii) :: superset/subset -> different keys
[OK ] (vii) :: unicode columns end-to-end: same key -> cache hit, 0 new LLM calls
```
The delimiter-collision class the coder documented (`{"a,b","c"}` vs `{"a","b,c"}`) is genuinely
distinguished by the JSON-array encoding — a naive `",".join` would collide.

### C2 — The LLM is **skipped when the columns are unchanged** → **PASS**
See C3 (A2) — the version-bump re-harvest with identical columns made **0 new LLM calls** and
recorded **2 cache hits**.

### C3 — "Second run with identical columns makes **0 LLM calls**" → **PASS** (both readings)
This is the criterion the prompt flagged for scrutiny ("skip-driven vs cache-driven"). I ran
**both** myself with the LLM spy at the **HTTP boundary** (`_gemma_chat_completion`, the real
`ask_gemma_schema_map` restored), through the real `run()`:

**A1 — literal identical second run (same sha, unchanged catalog):**
```
[OK ] (A) :: A1 identical second run: 0 NEW LLM (HTTP) calls -- run1=2 run2=2 delta=0
[OK ] (A) :: A1 identical second run: SKIP-driven (datasets_skipped=2, counters 0/0, verdict block never reached)
```
→ 0 LLM calls, but **skip-driven**: `needs_harvest` returns False, the verdict block is never
reached, so `schema_cache_hits == schema_cache_misses == 0`. The counter in the manifest is
therefore *not* evidence of the cache in this reading.

**A2 — version bump + identical columns (the cache's own contribution):**
```
[OK ] (A) :: A2 version bump + identical columns: 0 NEW LLM (HTTP) calls -- run1=2 run2=2 delta=0
[OK ] (A) :: A2 version bump + identical columns: CACHE-driven (hits=2, misses=0, harvested=2, skipped=0)
[OK ] (A) :: A2 the row loops genuinely re-ran (sha bumped, rows_scanned recorded)
           -- {'org/one': ('sha2', 1), 'org/two': ('sha2', 1)}
```
→ 0 LLM calls, **cache-driven**: `schema_cache_hits == 2`, `schema_cache_misses == 0`,
`datasets_harvested == 2`, `datasets_skipped == 0`, both shas bumped to `sha2` and
`rows_scanned == 1` per dataset — the re-harvest genuinely re-ran; it was not a skip.

**Judgement:** the row's wording is *"second run with **identical columns**"* — that is the
column-fingerprint reading, i.e. exactly scenario A2, and A2 is the reading in which the manifest
counter is non-zero and therefore *meaningful*. A2 is CACHE-driven and verified at the HTTP
boundary. The literal "identical catalog" reading (A1) is also satisfied but is skip-driven; the
coder's test-file header states this distinction explicitly rather than claiming A1 as cache
evidence, and the coder's own test suite pins **both** (`test_run_second_run_identical_catalog_zero_llm_calls`
and `test_run_version_bump_same_columns_zero_llm_calls_and_manifest_counters`).

**Verdict: the acceptance criterion is met, and the evidence is truthful about *which* mechanism
delivers it.** No truthfulness violation.

### C4 — A **counter in the manifest** → **PASS**
```
[OK ] (A) :: A1 manifest carries the counters verbatim under categories[]
[OK ] (A) :: A2 manifest categories[] counters are ints riding verbatim -- 2 0
[OK ] (A) :: manifest top-level key set unchanged vs the R-12 shape
           -- keys=['categories','datasets','records_saved_semantics','retention_policy','run']
[OK ] (A) :: manifest run{} key set unchanged vs the R-12 shape
           -- keys=['categories_failed','category_scope','config','generated_at',
                   'harvester_version','mode','state_schema_version']
[OK ] (viii) :: category summary = R-12 shape + exactly the 2 new counters
[OK ] (A) :: two categories in one run: each accumulates its own counters (2 hits total, 0 new LLM calls)
           -- per_cat={'python': (1, 0), 'physics': (1, 0)} total_hits=2 http=2
```
`harvest_category`'s summary dict is appended verbatim (`manifest["categories"].append(res)`,
module line 4029); the manifest top-level and `run{}` shapes are unchanged; the only manifest
delta is **two bounded `int` scalars** inside the per-category summary.

---

## 4. Falsification + deviation matrix

Scratch worktree created at `C:\Users\jmc53\AppData\Local\Temp\opencode\R13_scratch`
(`git worktree add --detach … 2902a06`), `tests/test_remediation_r13.py` copied in, the pre-fix
module left untouched.

### 4.1 Falsification (battery 5)
```
=== R-13 suite vs PRE-FIX module (2902a06) ===
22 failed, 2 passed in 2.47s
```
**The coder's 22F/2P claim reproduces exactly.**

### 4.2 The 2 both-sides pins — independently judged
| Pin | Pre-fix | My independent judgement |
|---|---|---|
| `test_fence_llm_path_lifecycle_unchanged` | PASS | **Legitimate both-sides fence.** Pins the R-12 pipeline order on the MISS path (`open → close → llm → open → close`). R-13 must not disturb it. I independently re-verified the same order with my own event-armed loader (§5-C8) — the pin is real, not vacuous, and it guards a surface this task is forbidden to change. |
| `test_fence_parse_schema_map_strictness_unchanged` | PASS | **Legitimate both-sides fence.** Pins the R-1 choke-point contract (hallucinated column raises, non-boolean `accept` raises, canonical round-trip). R-13 widens the *signature* but must not weaken the *contract*; this pin is exactly the right guard. |

Both are correctly declared in the test file's "Falsification inventory" header.

### 4.3 4-way deviation matrix

| test sources | OLD module (`2902a06`) | NEW module (working tree) |
|---|---|---|
| **original** `r8.py` + `r6.py` (at `2902a06`) | **PASS** — `113 passed` (baseline) | **FAIL (2)** — see below ⇒ the adaptations were **necessary** |
| **adapted** `r8.py` + `r6.py` (coder's versions) | **PASS** — `113 passed` | **PASS** — included in the 360 |

*Original r8 + r6 vs NEW module* (run in a separate copy of the tree with the two files restored
from `git show 2902a06:…`):
```
FAILED tests/test_remediation_r8.py::test_migration_v3_to_v4_adds_license_column
FAILED tests/test_remediation_r6.py::test_revise_leaves_pre_row_loop_verdicts_untouched
2 failed, 111 passed
```
Failure reasons are **exactly** the two R-13 consequences:
* r8 → `assert gh.SCHEMA_VERSION == 4` (now 5) — the schema floor moved.
* r6 → the run-2 re-attempt now **hits the R-13 cache** (`schema_cache_hits: 1` visible in the
  captured summary), so the patched REJECT LLM is never consulted and the row stays
  `HARVESTED_EMPTY` instead of `REJECTED_BY_GEMMA`.

### 4.4 D1 — `tests/test_remediation_r8.py` floor-pin (`== 4` → `>= 4`) → **RATIFIED**
The test is `test_migration_v3_to_v4_adds_license_column`: its subject is the **v3 → v4 step**
(the `license` column landing). The point-in-time literal `== 4` contradicts the new schema floor.
**Exact precedent already in the tree**: `tests/test_remediation_r5.py:546`
`assert gh.SCHEMA_VERSION >= 3  # R-8 raised the floor to 4; this test pins the v2 -> v3 step`.
The adaptation is a **floor-pin**, not a weakening: the behavioural assertions (the `license`
column lands, `user_version == gh.SCHEMA_VERSION`, legacy rows readable) are untouched, and
`tests/test_remediation_r13.py:856` now pins the exact live value `SCHEMA_VERSION == 5`. No
duplicate-assertion gap is left open.

### 4.5 D2 — `tests/test_remediation_r6.py` run-2 column-set change → **RATIFIED**
The diff touches **only** the run-2 preview fixture; **zero assert lines** were changed. The
test's actual pin — *"REJECTED_BY_GEMMA (a pre-row-loop verdict) keeps its row even though its
retained quarantine staging drains physically"* — is preserved verbatim at lines 533 and 545
(`assert row["status"] == "REJECTED_BY_GEMMA"`), as is the `--revise` drain assertion
(`REVISED_ITERITEMS` in train/eval, remainder `== STALE_REVISED_BUT_BROKEN`). The change
(adding `extra_col` to the run-2 preview rows) forces a **genuine cache MISS**, so the reject
verdict is still bought through the real gate — exactly as pre-R-13. The added column does not
touch the sliced `content`, so the staged/quarantined corpus is unchanged (the test passes on
both sides). The adaptation is intent-preserving.

**Both adaptations are Item-D class, minimal, declared, and verified in both directions.**

---

## 5. Binding-acceptance audit (the carried R-1 / R-12 / fences)

### C5 — [carried R-1] rehydrated entries re-pass `parse_schema_map`; NO third parsing layer → **PASS**
*(a) The choke point is genuinely called on the cached bytes* — a monkey-patch spy on
`gh.parse_schema_map` observed **the exact cached text** and the **live preview keys** on every
poison shape:
```
[OK ] (i) :: poison[ghost_column]: choke point called on the CACHED text -- spy_calls=1
[OK ] (i) :: poison[ghost_column]: LIVE preview keys passed to the choke point -- cols=[['content']]
```
*(b) 14 poison shapes, each written DIRECTLY into `schema_map_cache` (bypassing the API):*
| poison | classification | outcome |
|---|---|---|
| `ghost_column` (hallucinated col) | MISS | LLM consulted, LLM verdict stands, row healed by overwrite |
| `bool_yes` (`"yes"`) | MISS | same |
| `bool_maybe` (`"maybe"`) | MISS | same |
| `broken_json` (torn row) | MISS | same |
| `missing_accept` | MISS | same |
| `missing_target_when_accept` | MISS | same |
| `list_value_target` | MISS | same |
| `int_accept` / `float_accept` | MISS | same |
| `null_string_target` (`"null"` + accept) | MISS | same |
| `header_ghost` | MISS | same |
| `accept_false_string` | **HIT** | coerces to literal `False` → `REJECTED_BY_GEMMA`, **0 LLM calls** (documented R-1 leniency) |
| `extra_keys` / `nested_object_value` / `huge_schema_json` | **HIT** | `parse_schema_map` ignores unknown keys and coerces `reason` to `str` → the **canonical 6-key map** reaches the pipeline |

No poison ever reached the pipeline in a non-canonical form:
```
[OK ] (i) :: poison[extra_keys]: HIT -> the CANONICAL rehydrated map reaches the pipeline (6 canonical keys, literal types)
[OK ] (i) :: poison[nested_object_value]: HIT -> the CANONICAL rehydrated map reaches the pipeline (6 canonical keys, literal types)
```
*(c) No third parsing-helper layer* — AST comparison of the module at `2902a06` vs now:
```
[OK ] S1 exactly ONE parse_schema_map call site inside harvest_category -- call lines=[3255]
[OK ] S1 the single call site passes the LIVE preview key union (2nd positional arg) -- Name(id='preview_keys')
[OK ] S4 exactly ONE new module-level function (_column_fingerprint, a pure key encoder)
[OK ] S4 exactly two NEW class methods, both cache accessors -- {'HarvesterStateDB': ['lookup_schema_map','store_schema_map']}
[OK ] S4 no new module-level validation/parsing helper was introduced
[OK ] S2 the cache-hit path hands a CANONICAL literal-typed map to normalize_row
       -- {'accept': True, 'reason': 'r', 'header_col': None, 'target_col': 'content',
           'test_col': None, 'is_raw_code_file': True}
```

### C6 — R-3 harvest-site re-validation unchanged and still runs on cached maps → **PASS**
```
[OK ] (xi) :: R-3 harvest-site re-validation still present and DOWNSTREAM of the cache lookup
              -- cache_lookup_line=3240 r3_revalidation_line=3314
[OK ] (xi) :: R-3 re-validation is NOT inside an `if cache_hit` branch (runs on BOTH paths)
```
The guard's *code* is unchanged (only `preview_keys` was hoisted above the verdict block so the
same union feeds both the cache key and the re-validation — one computation, two consumers). It
is downstream of the verdict on both the hit and the miss path.
*Observation (not a defect):* because `parse_schema_map` already enforces `target_col ∈
preview_keys` with the **same** `preview_keys` set, the R-3 guard is now unreachable on the
cache path (it can only fire for an *injected* map that bypassed `parse_schema_map`). It remains
a live, provenance-independent guard — belt-and-braces, as the brief requires.

### C7 — Cache stored in the state DB; `SCHEMA_VERSION` bump for the new table → **PASS**
```
[OK ] (vi) :: pre-fix module built a REAL v4 DB (user_version=4, no cache table) -- PRE-FIX harvested: 1
[OK ] (vi) :: new module upgrades the v4 DB: user_version=5, cache table created, legacy row + license column intact
[OK ] (vi) :: cache table usable right after the upgrade
[OK ] (vi) :: content_category backfill did not duplicate on reopen (idempotent) -- mirrors=1->1 content_index=1 uv=5->5
[OK ] (vi) :: fresh DB created directly at schema v5
```
The v4 DB was built by the **real pre-fix module** in the scratch worktree (not hand-seeded):
`user_version=4`, no `schema_map_cache`, a `HARVESTED` legacy row with the `license` column.
Opening it with the new module yields `user_version=5`, the cache table present and immediately
usable, the legacy row intact (`status=HARVESTED`), and the version-gated `content_category`
backfill re-running exactly once on the 4→5 transition and **not** again on reopen.

### C8 / C9 / C10 — [carried R-12] pipeline shape, no preview-iterator reuse, cache-independent scan stats → **PASS**
My own event-armed loader (independent of the coder's `_SpyStream`):
```
[OK ] (iii) :: MISS path shape: open -> close -> llm -> open -> close
               -- [('open','s1'),('close','s1'),('llm',),('open','s2'),('close','s2')]
[OK ] (iii) :: HIT path shape: open -> close -> (NO llm) -> open -> close
               -- [('open','s1'),('close','s1'),('open','s2'),('close','s2')]
[OK ] (iii) :: HIT path made zero additional LLM calls -- miss=1 hit=1
[OK ] (iii) :: rows_scanned identical hit-vs-miss (cache-independent scan) -- miss=10 hit=10
[OK ] (iii) :: truncated flag: True on BOTH paths for a capped catalog (cache-independent)
[OK ] (iii) :: cache-hit path re-opened a FRESH bulk stream (preview iterator not reused)
               -- streams=2 pulls=[3, 10]
[OK ] (iii) :: hit counters: hits=1 misses=0 on run 2
[OK ] S5 preview_rows is not indexed/sliced anywhere in harvest_category (the preview iterator is never reused for the bulk pass)
```
The preview stream pulls exactly its 3 preview rows and is **closed before** the verdict; the bulk
pass opens a **fresh** stream and pulls from row 0. `rows_scanned` and `truncated` are identical
on the hit and miss paths, including a catalog that genuinely truncates.

### C11 — Cache-hit counter = bounded scalar in the category summary riding `manifest["categories"]` verbatim → **PASS**
See C4. Counter discipline verified end-to-end:
```
[OK ] (viii) :: counters are ints (bounded scalars), not strings/collections
[OK ] (viii) :: hits+misses == datasets that consulted the verdict
[OK ] (iv)  :: LICENSE_BLOCKED: 0 cache hits, 0 cache misses, 0 LLM calls, no cache row
```
Datasets that never reach the verdict block (skipped / `LICENSE_BLOCKED` / `EMPTY_DATASET` /
`LOAD_ERROR`) count in neither counter, so `hits + misses` == *verdicts attempted* — exactly the
invariant the task prompt asked me to check.

### F1 — Fences → **PASS**
```
[OK ] (xi) :: tracked diff confined to the 3 expected modified paths
[OK ] (xi) :: no fenced function DEFINITION touched (staging/compaction/slicer/revision/license/normalize/ask/needs_harvest/record_result/coerce) -- []
[OK ] (xi) :: no new import statements added -- []
[OK ] (xi) :: requirements.txt byte-identical
[OK ] (xi) :: categories.yaml byte-identical
[OK ] (xi) :: qa_qc/probe_findings.py byte-identical
[OK ] (ix)  :: _KNOWN_STATUS_CODES still has exactly 11 entries
[OK ] (ix)  :: no CACHE_* / SCHEMA_CACHED status token introduced
[OK ] (ix)  :: cache counters are not wired into _STATUS_SUMMARY_KEYS (no 12th status)
[OK ] (iv)  :: LICENSE_BLOCKED on a version bump: still 0/0 counters, no cache row, no LLM call
```
License-gate **ordering** is unchanged (the gate still precedes the stream open and the LLM;
the cache is consulted strictly after it). The 33 removed module lines are all accounted for:
the `parse_schema_map` signature, the `SCHEMA_VERSION` comment/assignment, the LLM-call block
(re-indented into the new miss branch — the `SCHEMA_INVALID`/`GEMMA_ERROR` handlers are
byte-identical, just moved), the hoisted `preview_keys` line and one re-worded comment.

### F2 — `HARVESTER_VERSION` → **PASS**
```
[OK ] (xi) :: HARVESTER_VERSION still 0.9.0-r10 -- 0.9.0-r10
```

### (x) — `parse_schema_map` required-parameter widening → **PASS**
```
[OK ] (x) :: preview_columns has NO default (required) -- (raw: Any, preview_columns: Iterable[str] | None) -> Dict[str, Any]
[OK ] (x) :: preview_columns is POSITIONAL_OR_KEYWORD (not keyword-only)
[OK ] (x) :: one-arg call raises TypeError -- parse_schema_map() missing 1 required positional argument: 'preview_columns'
[OK ] (x) :: keyword form parse_schema_map(raw, preview_columns=...) still works
[OK ] (x) :: positional form still works
[OK ] (x) :: explicit None escape hatch still works (R-1 checks rely on it)
[OK ] (x) :: every parse_schema_map caller passes preview_columns (module + tests; the single intentional 1-arg call is inside pytest.raises(TypeError)) -- no offenders
```
The only one-argument call anywhere is `tests/test_remediation_r13.py:778`, which is deliberately
inside `pytest.raises(TypeError)`. The R-1 semantics for the other arguments are unchanged
(positional/keyword mix preserved, the explicit-`None` no-validation branch still available for
the R-1 unit probes).

### (v) — Nothing cached on failure paths → **PASS**
```
[OK ] (v) :: SCHEMA_INVALID (REAL llm path): cache table empty, status SCHEMA_INVALID, no cache row -- schema_invalid=1 rows=[] status=SCHEMA_INVALID http=2
[OK ] (v) :: SCHEMA_INVALID (REAL llm path): the LLM was consulted (reply + repair attempt) and NOTHING cached -- http=2 misses=1
[OK ] (v) :: SCHEMA_INVALID retry: LLM re-consulted (no cache interference), still nothing cached -- http=2 misses=1 rows=[]
[OK ] (v) :: injected SchemaMapError: SCHEMA_INVALID, cache table empty, no cache row
[OK ] (v) :: GEMMA_ERROR: cache table empty, status GEMMA_ERROR -- rows=[] status=GEMMA_ERROR misses=1
[OK ] (v) :: R-5 backoff semantics unchanged (GEMMA_ERROR + unchanged sha -> not eligible)
```
Tested against the **real** `ask_gemma_schema_map` (only `_gemma_chat_completion` doubled), so
the reply + repair-attempt path is genuinely exercised. Neither failure path writes a cache row,
so a flaky endpoint or an unusable reply never poisons the cache, and the next eligible attempt
re-buys the verdict naturally.

### (ix) — Cache-vs-LLM record equivalence → **PASS**
```
[OK ] (ix) :: REJECTED_BY_GEMMA via cache == via LLM (status + schema_json identical)
[OK ] (ix) :: HARVESTED via cache == via LLM over the SAME sha2 re-harvest (status + schema_json identical)
       -- llm=(status=HARVESTED, hits=0, misses=1, payload={... 'duplicates_skipped': 1, 'rows_scanned': 1})
          cache=(status=HARVESTED, hits=1, misses=0, payload={... 'duplicates_skipped': 1, 'rows_scanned': 1})
```
The comparison is apples-to-apples: the same `sha2` re-harvest over the same corpus, once with
the cache row deleted (LLM path) and once with the cache hit.

---

## 6. Scope check

```
git diff 2902a06 --name-only
  gemma_dataset_harvester.py
  tests/test_remediation_r6.py
  tests/test_remediation_r8.py
(+ untracked tests/test_remediation_r13.py)
```
Exactly the four claimed paths. No staging/compaction, slicer, revision-stage, license-gate or
status-taxonomy internals touched (AST symbol check on the added lines, §F1). No new imports, no
dependency changes, `requirements.txt` byte-identical. The manifest's top-level and `run{}` key
sets are unchanged; the only manifest delta is two bounded `int` scalars in the per-category
summary.

---

## 7. Spot-check quality (root-cause vs probe-shaped fix)

Read line-by-line (`qa_qc/reports/R-13_iter1_module.diff`, 230 added / 33 removed lines):

* **Not probe-shaped.** The cache is keyed by a real, semantically-motivated fingerprint
  (sorted preview-column union, JSON-array encoded to avoid delimiter collisions), it is
  consulted at the right point in the pipeline (after the preview is closed, before the blocking
  LLM call), and it is re-validated through the pre-existing choke point. Nothing in the diff
  special-cases a probe input or a probe-shaped string.
* **No swallowed exceptions.** The only `except` added is
  `except SchemaMapError:` around the rehydration, and it is *not* swallowed: it falls through to
  the miss/LLM branch, counts a miss, and overwrites the poisoned row. Nothing is hidden.
* **No public behaviour change beyond the task.** The `parse_schema_map` signature change is
  mandated by the brief (carried R-1) and is a *widening* of the requirement, not a loosening of
  the contract; the `SCHEMA_INVALID`/`GEMMA_ERROR` handlers, the accept gate
  (`schema_map.get("accept") is not True`), the `REJECTED_BY_GEMMA` record shape and the R-3
  guard are all byte-identical to `2902a06`.
* **No weakened/deleted existing assertions.** The two existing-test edits are the two declared
  adaptations (§4-D1/D2), each preserving the tested behaviour; 113 pre-existing r8/r6 tests
  still pass, and the whole 336-test baseline is intact (360 = 336 + 24).
* **Self-healing property confirmed empirically.** A poisoned row is overwritten by the fresh
  validated map on the next miss; the canonical map is re-derived on every read.

---

## 8. Flags (non-blocking, for the auditor)

| # | Flag | Assessment | Recommendation |
|---|---|---|---|
| F-1 | **Coercible-string leniency in a tampered cache row can flip a verdict.** A cached row with `accept:"true"` rehydrates to literal `True` and is accepted with **zero** LLM calls; `accept:"false"` rehydrates to literal `False` and is rejected. Verified: `hits=1 llm=0 status=HARVESTED`. | **Not a defect against the brief.** The brief mandates rehydration *through* `parse_schema_map`; that function's contract is to coerce `"true"/"false"` — exactly what an LLM reply gets. The coder documented and pinned this honestly (`test_coercible_string_boolean_row_normalizes_canonical`), and the brief's alternative ("store post-validation canonical form + re-validate columns only") would have been *stricter* against this specific tamper. The threat model (a locally-tampered state DB) is the same trust level as a compromised LLM endpoint. | Optional hardening: on a cache hit, re-store the **rehydrated canonical** map so the stored bytes self-normalize (also removes the "non-canonical row is never healed in place" observation below). Not required for R-13. |
| F-2 | **A cache HIT does not rewrite a non-canonical stored row in place.** `poison[extra_keys]`, `poison[nested_object_value]`, `poison[huge_schema_json]` stay byte-identical in the table forever (the canonical form is re-derived on every read, so behaviour is correct). | Cosmetic / write-amplification trade-off, documented in the module comment. | Same optional hardening as F-1 (re-store on hit). |
| F-3 | **No eviction policy; the cache table grows monotonically.** Every distinct column-set a dataset ever presents leaves a row (~a few hundred bytes). The module documents this as a deliberate decision ("no eviction policy — rows bounded by construction"). | Acceptable for a per-category, per-dataset key space; a long-lived state DB with churning schemas could accumulate rows. | Consider a size/age-based sweep (or reuse of the `harvest_meta` KV) as a later R-16/R-11 item. |
| F-4 | **`schema_cache_misses` is an addition beyond the literal brief** (which names only the hit counter). | Benign and clearly documented; it is what makes `hits + misses == verdicts attempted` auditable. The manifest's *top-level* shape is unchanged. | None — accept as a documented extension. |
| F-5 | **The cache is bypassed in the steady state.** With an unchanged `(sha, last_modified)`, `needs_harvest` returns False (R-5) and the verdict block is never reached, so the cache only pays off when the upstream version churns but the columns do not. The plain "identical second run" therefore shows `hits=0`. | Correct and unavoidable given R-5's eligibility semantics (the R-5 fence was not to be touched); the feature's value is the *version-churn-without-schema-churn* case, which is exactly what the row's "identical **columns**" wording targets. | None. Note it in the backlog narrative so R-14's cost model uses the version-bump scenario. |
| F-6 | **`preview_columns` remains `Optional`**, so an explicit `None` still skips existence validation. | The brief says "consider making `preview_columns` a **required positional** param … so no caller can silently **skip**". It now has **no default**, so skipping requires an explicit, greppable `None`; the only such caller is the R-1 unit-probe script. No production caller passes `None`. | Accept. If the auditor wants a hard guarantee, the R-1 probe script could be updated to pass a sentinel set instead — but that would edit an audited artifact for no behavioural gain. |
| F-7 | **The cache WRITE trusts `ask_gemma_schema_map`'s return value** rather than re-validating it through `parse_schema_map` before `store_schema_map`. | In the real path `ask_gemma_schema_map` **returns** `parse_schema_map(...)` output, so the stored map is canonical by construction. If the LLM wrapper is injected/monkeypatched with a non-canonical map, non-canonical bytes are stored — but the next read re-validates them through the choke point, so the row self-heals (verified: `ghost_column` → MISS → overwrite). | Optional: call the same choke point once before `store_schema_map` to enforce the invariant at the storage boundary (it is the *same* function, so it is not a "third layer"). |
| F-8 | **`parse_schema_map` does not bound the `reason` string.** A tampered row with a 200 KB `reason` is stored and persisted into `schema_json`. | Pre-existing property of the R-1 choke point (the LLM path has the same exposure); **not introduced by R-13**. The poisoned row is still a HIT (the reason is coerced to `str`), so the persisted payload can be inflated by a tampered cache row. | Track under R-15/R-16 hardening (bound `reason` in the choke point); out of R-13's scope. |

---

## 9. Artefacts produced by this verification (all under `qa_qc/reports/`)

| File | Purpose |
|---|---|
| `R-13_iter1_qa.md` | this report |
| `R-13_iter1_verify.py` | the 158-check adversarial matrix (§3, §5) |
| `R-13_iter1_verify_out.txt` | its raw output (158/158 pass) |
| `R-13_iter1_struct.py` | the 5-check structural matrix (single choke point, canonical map, no third layer) |
| `R-13_iter1_probe_out.txt` | raw probe capture (13/13 INFO) |
| `R-13_iter1_module.diff` | the module diff under review |
| `R-13_iter1_grep.py`, `R-13_iter1_diag.py`, `R-13_iter1_diag2.py` | small read-only locators/diagnostics |

No repo source, test, probe or plan file was modified by this verification.

---

**Summary.** The R-13 remediation implements a real, correctly-keyed schema-map cache whose
rehydration goes through the single pre-existing `parse_schema_map` choke point (verified with a
parse spy on 14 poison shapes), preserves the R-12 pipeline shape byte-for-byte
(`preview → close → verdict → fresh bulk open`), keeps the scan statistics cache-independent,
adds two bounded manifest counters without changing the manifest shape, and leaves the 11-status
taxonomy, the license gate ordering, the slicer, staging/compaction, the revision stage,
`categories.yaml`, `requirements.txt`, the probe file and `HARVESTER_VERSION` untouched.
Both readings of the acceptance clause were measured independently at the HTTP boundary: the
literal identical-second-run makes 0 LLM calls (skip-driven, counters 0/0) and the
version-bump-with-identical-columns run makes 0 LLM calls **cache-driven**
(`schema_cache_hits=2`, `schema_cache_misses=0`, both datasets genuinely re-harvested). The
falsification reproduces 22F/2P, both both-sides pins are legitimate fences, and the two
mandated adaptations (r8 floor-pin, r6 column-set) were verified in both directions and leave
the tested behaviour intact. 8 non-blocking flags are recorded for the auditor.

VERDICT: PASS
