# EXEC-1A iteration 1 — QAQC report

## 1. Header

- **Task:** EXEC-1A — test-payload classifier (`classify_test_payload`) + per-dataset informational census (EXEC-1 stage D, owner program D→B→C)
- **Role:** QAQC (independent verifier; coder: Qwen3.8 Flash, QAQC: MiniMax M3.1 Flash)
- **Mode:** A (repo access)
- **Iteration:** 1
- **Base commit (binding):** `d39612a`
- **HEAD at return:** `305d57f` (the dispatch commit — the two handoff files only; corpus-neutral)
- **Date:** 2026-12-12 · Python 3.14.6 · Windows/pwsh
- **Tree at return:** **8 tracked modified** (module + 7 forced-pin test files) + **26 untracked entries** (2 task artefacts + 24 QAQC evidence entries; `tree_audit` expands them to 43 files — 18 of them the mutation sandboxes)
- **Binding contracts read in full:** `handoffs/EXEC-1A_qaqc_handoff.md` (493 lines), `handoffs/EXEC-1A_coder_handoff.md` (250 lines), `qa_qc/reports/EXEC-1A_iter1_coder.md` (309 lines)
- **Fences honoured:** no task file modified; no commit; evidence only under `qa_qc/reports/`; the checkout's `harvested_datasets/` and `harvester_state.db` were **read only**; the CA repo was never opened for write; `git stash` never used.

---

## 2. Commands run + trimmed output

Raw logs: `qa_qc/reports/logs/EXEC-1A_iter1_20261212T0607Z_*.log` (battery §4.2 convention).

### 2.1 `python -m pytest tests -q` (full suite) — run TWICE

```
1042 passed, 1 skipped in 135.13s (0:02:15)      exit 0   (first run)
1042 passed, 1 skipped in 178.36s (0:02:58)      exit 0   (log capture re-run)
```

Matches the architect's dispatch observation (1042/1) and the coder's report (1042/1). `1042 + 1 = 1043` total collected; `1043 − 19` new = `1024` = the `1023 passed + 1 skipped` baseline ⇒ **no test was lost or made vacuous**.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)                                         exit 0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed` (sentinel)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0   exit 0
```

### 2.4 `python qa_qc/probe_findings.py` (default; per-line judgement, not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.  exit 1
```

All 13 lines report `[INFO]` (fixed). **Independently verified** that no verdict moved: the same probe output was captured in the `d39612a` worktree and diffed against the working tree — `PROBE VERDICTS IDENTICAL between base (d39612a) and the working tree (no verdict moved)`.

### 2.5 `python gemma_dataset_harvester.py --help`

```
exit 0 — no CLI surface change (the census is automatic)
```

### 2.6 `python qa_qc/tree_audit.py --expect "<8 declared>" --allow-untracked "<all untracked>"`

```
[1] SCOPE
  tracked modified : 8 (expected 8)
  scope: PASS
  untracked        : 33 (all allowed)
  untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 758 tracked file(s); the only changes are the 8 declared file(s)
  byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 41 text file(s), 0 binary skipped
  eol: PASS
=== VERDICT ===
TREE AUDIT: PASS                                      exit 0
```

### 2.7 `git status --porcelain` / `git diff --stat d39612a` / `git rev-parse --short HEAD`

```
 M gemma_dataset_harvester.py            M tests/test_remediation_r16.py
 M tests/test_defer_source.py            M tests/test_remediation_r6.py
 M tests/test_duplicate_report.py         M tests/test_remediation_r9.py
 M tests/test_exclusion_durability.py     M tests/test_request_tombstone.py
?? tests/test_exec1a_payload_census.py    ?? qa_qc/reports/EXEC-1A_iter1_coder.md
(+ 15 QAQC evidence paths under qa_qc/reports/)

gemma_dataset_harvester.py         | 257 ++++++++++++++++++-
handoffs/EXEC-1A_coder_handoff.md  | 250 +++++++++++++++++++   (architect's)
handoffs/EXEC-1A_qaqc_handoff.md   | 493 +++++++++++++++++++++   (architect's)
tests/test_defer_source.py         |   4 +-      tests/test_remediation_r16.py    |   2 +-
tests/test_duplicate_report.py      |   2 +-      tests/test_remediation_r6.py     |   2 +-
tests/test_exclusion_durability.py  |   4 +-      tests/test_remediation_r9.py     |   6 +-
tests/test_request_tombstone.py     |   6 +-
10 files changed, 1013 insertions(+), 13 deletions(-)      HEAD = 305d57f
```

`git diff --numstat d39612a -- gemma_dataset_harvester.py` → **255 / 2**. The 2 removals are exactly the `HARVESTER_VERSION` literal and one `_category_manifest_entries` docstring line (both re-written, not retracted) — confirming the coder's §4.5 claim.

### 2.8 EOL byte-scan (independent, `qa_qc/reports/EXEC-1A_iter1_qa_eol_crscan.py`)

```
CR BYTE-SCAN over 25 changed/new paths
  CR=0  CRLF=0  gemma_dataset_harvester.py
  CR=0  CRLF=0  tests/test_defer_source.py            CR=0 CRLF=0 tests/test_remediation_r16.py
  CR=0  CRLF=0  tests/test_duplicate_report.py         CR=0 CRLF=0 tests/test_remediation_r6.py
  CR=0  CRLF=0  tests/test_exclusion_durability.py     CR=0 CRLF=0 tests/test_remediation_r9.py
  CR=0  CRLF=0  tests/test_request_tombstone.py        CR=0 CRLF=0 tests/test_exec1a_payload_census.py
  CR=0  CRLF=0  (all 14 QAQC evidence files under qa_qc/reports/)
RESULT: CLEAN (CR=0 in every changed/new file)
```

### 2.9 E10 execution-surface grep (verbatim, §5 item 2)

```
$ git grep -n "subprocess\|exec(\|eval(\|compile(" -- gemma_dataset_harvester.py
2618: _FENCE_OPEN_RE = re.compile(...)
2620: _FENCE_CLOSE_RE = re.compile(...)
2624: _ROW_LINE_SPLIT_RE = re.compile(...)
2786: # executes). No compile/exec/eval/subprocess exists on this path; pinned by     <-- PROSE COMMENT
2907:             literal = ast.literal_eval(text)                                  <-- the ONE new parsing call
3275 / 5944 / 6679 / 6680 / 9518 / 11132: re.compile(...)                           <-- 9 re.compile total
```
⇒ 11 hits: **9 × `re.compile` + 1 × `ast.literal_eval` + 1 prose comment**. No `exec(`, no builtin `eval(`, no `compile(`, no `subprocess` anywhere.

---

## 3. Per-criterion table (E1–E10)

| # | Verdict | Evidence (firsthand) |
|---|---------|----------------------|
| **E1** | **MET** | `classify_test_payload` (module:2850) + `_test_payload_marker_in_tree` (2818) + `TEST_PAYLOAD_CLASSES` (2797). My own 45-case probe (`EXEC-1A_iter1_qa_item1_classifier.py`): **45/45**, incl. all three E8-named conflicts (all-io whose VALUES carry `import pytest`/`def test_x(): assert 1` → **io_pairs**; mixed io+code → **executable_code**; mixed dict+unparseable → **other**). 15 hostile inputs (20k-paren nesting, 5k-bracket, null byte, 100k-digit int, 500 quotes, `b"import pytest"`, `[None]`, `[42]`, `[object()]`, lone surrogate, BOM) → **never raises**, always a class. Cross-checked against an **independently written** reference implementation of E1 read from the handoff text: **0 mismatches** over 27 extra inputs. Purity: input list not mutated; 200 repetitions → 1 class. |
| **E2** | **MET** | Classification at **normalization time, before dedup**: module:8356 `normalize_row` → 8366-8367 census loop → 8368 the dedup/freshness/claim loop. My independent 7-row fake harvest (`item3`): census `= {absent:1, io_pairs:2, executable_code:2, spec:1, other:1}` with `rows_scanned=7`, `records_saved=5` — the **duplicate-skipped** record (io_pairs) and the **quarantined** record (executable_code) are BOTH counted; census total 7 == rows_scanned, ≠ records_saved 5. |
| **E3** | **MET** | Sparse key on `final_payload`: `pop("test_payload_census", None)` (8733, R-12 provenance idiom) then `if sum(payload_census.values()) > 0:` (8734) → `final_payload["test_payload_census"] = dict(payload_census)` (8755). **All five keys with explicit zeros** in `TEST_PAYLOAD_CLASSES` order, verified. **Absent** when a scan normalizes zero records (verified twice: my item3 probe and the shipped test). **SCHEMA_VERSION stays 11** (module:906, untouched by the diff). TRUNCATED-precedent wording carried verbatim in spirit ("INFORMATIONAL ONLY — deliberately NOT a 12th status (the taxonomy is FROZEN at 11 post-R-9…)", "never changes re-eligibility", "no … schema-version bump — SCHEMA_VERSION stays 11"). |
| **E4** | **MET** | Manifest surfacing module:9298-9317 — `duplicate_of_provider` idiom, present exactly when the schema_json carries the key. My end-to-end run(): the entry carries the census at the **fixed end position** after the 12 stable keys (13 keys exactly, the entry gains nothing else); a dataset that never reached a row loop carries no key. Defensive coercion verified: a non-dict payload → absent flag (no manifest failure); an invalid **member** (bool / negative / str / float) is dropped; explicit zeros survive. |
| **E5** | **MET** | **Proven by base-vs-working-tree comparison**, not only by the coder's pin: the identical fake harvest was run in the `d39612a` worktree and in the working tree and compared with volatile fields normalised — **20/20 checks PASS** (`item4b`): staged record field sets, every field value, quarantine records, DB row decisions, `schema_json` minus the census key, manifest entry minus the census key, taxonomy set, SCHEMA_VERSION. **Clock-free surface-sha proof** (`item4c`): the base tree's staged record BYTES re-hashed under the working tree's `_record_surface_sha` → **identical for all 5 records** (and the quarantine field set identical). Dedup key is **target-only**: `_record_content_sha(rec) == sha256(full_code)` for every record, identical across trees. Staging bytes carry no `test_payload_census`. |
| **E6** | **MET** | `len(gh._KNOWN_STATUS_CODES) == 11` and `gh.SCHEMA_VERSION == 11` asserted at runtime. **Structural**: `needs_harvest` (module:1432-1466) reads only `sha, last_modified, status, next_eligible_at` — **no `schema_json` reference at all**, so the census cannot touch re-eligibility. **Behavioural**: identical status / records_saved / quarantined / duplicates between the base tree and the working tree for identical inputs (`item4b` `db_row` check), and my item3 run shows identical decisions for io_pairs-only and executable_code-only payloads. The census symbol appears at 14 module sites, **all** init / count / write / surface — none inside a status, admission, dedup, freshness or eligibility branch. |
| **E7** | **MET** | `HARVESTER_VERSION = "0.9.0-exec1a"` (module:920) with an EXEC-1A history comment (909-916). **All 11 forced pins applied and diffed one by one** (§4.4): every one is a bare literal or travelling prose substitution, plus the r9 exact key-list extension. `git grep -n "0.9.0-tomb1" -- tests/ gemma_dataset_harvester.py` → **exactly one hit**: `gemma_dataset_harvester.py:900` (genuine TOMB-1 history prose, kept per §4). **No other existing-test edit**: `git diff --name-only d39612a -- tests/` → exactly the 7 declared files; the `-U0` diff shows **11 pin substitutions + 4 added comment lines in r9** and nothing else. The r16 version map (1072-1086) is **untouched** (it lists live8→live14 only — the carried TOMB-1 completeness suggestion, per §4 "genuine history prose stays"). |
| **E8** | **MET** | `tests/test_exec1a_payload_census.py` — **19 tests collected** (ids verified against the coder's `TESTS_ADDED` list, exact match). Coverage map verified area by area: five classes + the three named precedence conflicts; real corpus shapes (`CODEFORCES_PAIR`, `PHYSICS_SPEC`, `def test_x(): assert`, `import pytest`); hostile/never-raise battery; empty/None; end-to-end fake harvest (schema_json counts + manifest surfacing through `run()`); sparse idiom; explicit zeros; surface-sha invariance + field set; no-routing pin; version pin. **No `skip`/`xfail` markers anywhere in the file**; the suite's only skip is the pre-existing `test_remediation_r15.py:1481` `skipif`. Falsification at base re-run by me (§6). |
| **E9** | **MET** | Battery lines 2.1-2.8: 1042 passed / 1 skipped (twice); pyflakes exit 0; sentinel 0/13 exit 0; default 0/13 exit 1 (no verdict moved — base diff empty); `--help` exit 0; `tree_audit` **PASS** (scope PASS / byte-identity PASS over 758 tracked files / eol PASS over 41 text files); **CR=0 in every changed/new file** (independent byte scan). 1023 prior tests unweakened. |
| **E10** | **MET** | **Proven by my own strict AST scan** (`item2`): **9** execution-shaped call sites in the whole module, **all 9 are `re.compile`**; **0 blocking sites** (no builtin `exec`/`eval`/`compile`/`__import__`, no `.exec`/`.eval`/`.compile` outside `re`, no `subprocess`/`pty`/`commands` import, no `os.system`/`os.popen`/`importlib.import_module`). Per-function scan: `classify_test_payload` calls only `literal_eval`, `parse`, `str`, `list`, `strip`, `isinstance`; `_test_payload_marker_in_tree` calls only `ast.walk`, `isinstance`, `partition`, `startswith`. **Live replay**: 8 payloads that would create/delete a file or `exec`/`eval`/`compile`/`subprocess` if run were classified and **created no file**. |

---

## 4. Firsthand checks (handoff §5, items 1-10)

### 4.1 — E1 classifier: precedence + own probe cases + conflicts + hostile inputs — **PASS**

`qa_qc/reports/EXEC-1A_iter1_qa_item1_classifier.py` → `CASES: 45  FAILURES: 0`, exit 0.

* Precedence, verified case by case: `[]`/`None`/`()` → `absent`; Codeforces repr (single/repeated/whitespace-padded/extra keys/nested values/double-quoted) → `io_pairs`; `{'input':'x'}` and `{'output':'x'}` (missing one key) → `spec`; `def test_x(): assert`, `import pytest`, `from unittest import TestCase`, `import unittest.mock`, `from pytest import fixture`, bare `assert`, `class T: def test_m(self): assert` → `executable_code`; `def helper()` (no `test_` prefix) → `other`; `def broken(:` → `other`; physics tolerance spec / list specs → `spec`; bare scalar `1` → `other`.
* **CONFLICT A** (E8-named): `"{'input': 'import pytest', 'output': 'def test_x(): assert 1'}"` → **io_pairs** (markers are structural AST facts, not substrings). Also `assert 1` / `import unittest` / `def test_q(): pass` inside io values → io_pairs.
* **CONFLICT B** (E8-named): `[io_pair, "def test_x():\n assert 1"]` → **executable_code**; `[io_pair, "import pytest"]` → executable_code; reversed order → executable_code.
* **CONFLICT C** (E8-named): `["{'a': 1}", "not code ((("]` → **other**; with a list spec appended → other.
* Hostile battery: **no exception, always a valid class** for 20k-paren nesting, 5k-bracket nesting, null byte, null byte inside code, 100k-digit int, 500 quotes, `def test_x():` ×3, `b"import pytest"`, `[None]`, `[42]`, `[dict, 42, None]`, `[object()]`, lone surrogate, BOM. Non-container inputs: bare string → executable_code, `7` → other.
* **Independent cross-check**: a reference implementation of E1 written from the handoff text alone agrees with the shipped classifier on **0 mismatches** over 27 further inputs.
* Purity/determinism: input list unmutated; 200 repetitions → one class.

*Observation (out of contract, totality only):* a **dict** argument is treated as ONE element and str-coerced, so it reads as an io pair (`io_pairs`). The independent reference agrees; E1 only requires "never raises".

### 4.2 — E10 zero-execution proof + never-executes replay — **PASS**

`qa_qc/reports/EXEC-1A_iter1_qa_item2_zero_exec.py` → exit 0.

* [A] strict AST scan of the whole module: **9 execution-shaped call sites, all `re.compile`; 0 blocking**. Per-function attribute-call sets printed in §3/E10.
* [B] the E10 battery grep re-run verbatim: 11 hits (9 `re.compile`, 1 `ast.literal_eval`, 1 prose comment).
* [C] live replay — 8 would-execute payloads (`open(...).write`, `__import__`, `exec(`, `eval(`, `compile(..., 'exec')`, `import subprocess`, `shutil.rmtree`) classified, **no file created by any of them**; 200 repetitions → one class.

### 4.3 — E2/E3/E4 census wiring end-to-end (duplicates AND quarantined) — **PASS**

`qa_qc/reports/EXEC-1A_iter1_qa_item3_census_e2e.py` → **14/14 checks passed**, exit 0.

* 7 source rows: 1 same-scan **duplicate** (same `full_code`) and 1 **quarantined** (stale `iteritems`) among them.
  → `records_saved=5`, `quarantined=1`, `rows_scanned=7`, census `{absent:1, io_pairs:2, executable_code:2, spec:1, other:1}` — the duplicate and the quarantined record are both counted; census total (7) == `rows_scanned` (7) ≠ `records_saved` (5).
* Sparse: a raw-code-file scan that normalizes zero records → **no key** in `schema_json` and **no key** on the manifest entry.
* Explicit zeros: all five keys present, zeros present, order == `TEST_PAYLOAD_CLASSES`.
* Manifest: census at the **fixed end position** after the 12 stable keys; the entry has exactly 13 keys and gains nothing else.
* Rewritten-each-scan: a second scan with a different payload mix **replaces** the counts (`io_pairs 1 → 0`); a third scan that normalizes zero records **drops the key** (sparse, not stale).

### 4.4 — E5/E6 invariance (base-vs-working tree) — **PASS**

`qa_qc/reports/EXEC-1A_iter1_qa_item4_invariance.py` + `item4b_compare.py` + `item4c_surface_sha.py`.

* The same fake harvest was executed in the `d39612a` worktree and in the working tree; results dumped to JSON and compared.
* `item4b`: **20/20 checks PASS** with volatile fields (timestamps) normalised → `E5 (record/staging bytes unchanged): PROVEN`, `E6 (no routing; decisions identical): PROVEN`.
* `item4c` (clock-free surface identity): the base tree's staged record bytes re-hashed under the working tree's `_record_surface_sha` → **identical for all 5 records**; `_record_content_sha == sha256(full_code)` (target-only) identical across trees; the quarantine record's field set is the legacy set + the pre-existing `audit_failures` only.
* Taxonomy: identical 11-member set in both trees; `SCHEMA_VERSION` 11 in both.

### 4.5 — E7 / forced pins minimality — **PASS**

`git diff -U0 d39612a -- tests/` — **every** changed line, read:

| file | line | change |
|---|---|---|
| test_defer_source.py | 30 | prose: "tomb1 pins here" → "exec1a pins here" |
| test_defer_source.py | 320 | literal: `"0.9.0-tomb1"` → `"0.9.0-exec1a"` |
| test_duplicate_report.py | 185 | literal |
| test_exclusion_durability.py | 563 | prose: "is the tomb1 marker" → "is the exec1a marker" |
| test_exclusion_durability.py | 567 | literal |
| test_remediation_r16.py | 1087 | literal (the version **map** at 1072-1086 untouched) |
| test_remediation_r6.py | 434 | literal |
| test_remediation_r9.py | 505-508 | 4 added comment lines (the pin's travelling explanation) |
| test_remediation_r9.py | 512 | exact key-list pin: `…, "updated_at",` → `…, "updated_at", "test_payload_census",` |
| test_request_tombstone.py | 31 | literal (`T7. HARVESTER_VERSION == …`) |
| test_request_tombstone.py | 176 | prose: "the tombstone build" → "the EXEC-1A build" |
| test_request_tombstone.py | 178 | literal |

= **11 pin substitutions + 4 comment lines**; `git diff --name-only d39612a -- tests/` = exactly the 7 declared files; **no test deleted, no assertion weakened, no skip added** (`git diff -U0` shows only substitutions); `git grep "0.9.0-tomb1" -- tests/ gemma_dataset_harvester.py` → only `gemma_dataset_harvester.py:900` (history prose).

### 4.6 — REAL-CORPUS CENSUS (read-only) — **PASS (1 informative difference, explained)**

`qa_qc/reports/EXEC-1A_iter1_qa_item6_corpus.py`, `item6b_physics.py`, `item6c_physics_basis.py` — every record in `harvested_datasets/*/train.jsonl` classified with the **shipped** classifier (READ-ONLY; 27,373 records):

| category | records | absent | io_pairs | executable_code | spec | other | architect basis | result |
|---|---|---|---|---|---|---|---|---|
| biology | 3,455 | 3,455 | 0 | 0 | 0 | 0 | absent 3,455 | **MATCH** |
| chemistry | 3,903 | 3,903 | 0 | 0 | 0 | 0 | absent 3,903 | **MATCH** |
| electrical | 3,179 | 3,179 | 0 | 0 | 0 | 0 | absent 3,179 | **MATCH** |
| power_systems | 0 | 0 | 0 | 0 | 0 | 0 | (none published) | n/a |
| **python** | 12,756 | **12,385** | **371** | 0 | 0 | **0** | absent 12,385 / io_pairs 371 / other 0 | **ALL EXACT MATCH** |
| **physics** | 4,080 | **3,978** | **0** | 0 | 96 | 6 | absent 3,978 / io_pairs 24 / spec 78 | absent **MATCH**; io_pairs **24 → 0**; spec 78 → 96; other 0 → 6 |

* The python match is **exact on every published figure**, and the 371 python io_pairs records carry **13,001 elements, every one a dict with exactly the keys `('input','output')`** — the basis figure is reproduced from the data, not coincidentally.
* The **physics** difference is fully diagnosed (`item6b`/`item6c`): of the 102 non-absent physics records, **0** elements contain an `output` key and **0** contain both `input` and `output` — so E1 rule 2 correctly yields `io_pairs = 0`. The architect's `24` is reproduced **exactly** by one candidate heuristic: *"the raw payload text mentions the substring `input`"* (24/102) — i.e. the architect's simpler heuristic matched `{"read": {"kind": "input", …}}` on a substring. Non-absent totals agree (102 = 24 + 78 = 0 + 96 + 6).
* The 6 physics `other` records are JSON payloads containing `"unit": null` — `ast.literal_eval` cannot evaluate JSON `null` ⇒ literal-eval fails ⇒ `other`. That is exactly the "other-vs-spec split" the handoff calls informative, not a failure.
* Corpus-wide: **26,900 / 27,373 = 98.27 % absent** (the module comment says 98.3 % — true), **371 python io_pairs + 24 physics (architect basis) = 395** (the module comment's figure — true), **78 physics specs** (true), and **ZERO executable pytest-style code** across the whole corpus (the module comment's claim — true).

### 4.7 — `--revise` PERSISTENCE (the coder's ASSERTED claim) — **PASS — the claim is TRUE**

`qa_qc/reports/EXEC-1A_iter1_qa_item7_revise.py` → 6/6 checks PASS, exit 0.

* The spread code path was read firsthand (module:5202-5206): `payload = {**_load_row_payload(row.get("schema_json")), "revised_records": …, "quarantine_remaining": …}` — the previous `schema_json` is spread forward, and only `version_bump_purged_to_zero` is popped (module:5217).
* A **tmp-fixture revise end-to-end** (harvest → revise): the dataset saved one record (so `schema_json` carried the census) and quarantined one stale record (so the revise pass had a queue to drain). After `--revise`:

| | harvest | after revise |
|---|---|---|
| status | HARVESTED | HARVESTED |
| records_saved | 1 | 2 |
| quarantined | 1 | 0 |
| `test_payload_census` | `{absent:0, io_pairs:2, executable_code:0, spec:0, other:0}` | **identical** |
| `rows_scanned` | 2 | 2 (unchanged — the precedent) |
| `revised_records` | – | 1 |

  The manifest entry (mode `revise`) also carries the census. ⇒ **the census persists through a revise reintegration exactly like `rows_scanned`/`truncated`; the coder's "ASSERTED (not executed)" claim is confirmed by execution.** (The `io_pairs: 2` figure is itself an E2 confirmation: both normalized records are counted even though one was quarantined.)

### 4.8 — Falsification at the base (`d39612a`) — **PASS**

A `git worktree` was created at `d39612a` (never `git stash`), the new test file was copied in, and:

```
16 failed, 3 passed in 3.29s        exit 1
```

The 16 failures are **right-reason**: `AttributeError: module 'gemma_dataset_harvester' has no attribute 'classify_test_payload'` (classifier absent), `KeyError: 'test_payload_census'` (census never recorded), `AssertionError: assert '0.9.0-tomb1' == '0.9.0-exec1a'` (version pin), and the manifest-key assertions failing the same way. The **3 base-passing tests are legitimate no-change guards, not vacuity** — proven by mutation (§4.9, M3/M4/M5): each of them FAILS when the invariant it guards is broken.

The worktree was removed afterwards (`git worktree remove --force`; `git worktree list` shows no `exec1a-base`; the directory no longer exists).

### 4.9 — Mutation proofs on COPIES under `qa_qc/reports/` — **PASS**

`qa_qc/reports/EXEC-1A_iter1_qa_item9_mutations.py` (mutant sandboxes under `qa_qc/reports/EXEC-1A_iter1_qa_mutants/`; the repo's own module and tests were never touched). Every mutation asserts its anchor was found **exactly once**, so a silent no-op cannot masquerade as a proof.

| mutant | mutation | result |
|---|---|---|
| **C0 control** | unmutated copy | **19 passed** (honest green) |
| **M1** | invert the io_pairs / executable_code precedence | **19 passed — PROVED EQUIVALENT MUTANT** (see below) |
| **M2** | drop the explicit-zero fill (non-zero counts only) | **4 failed** — `test_census_carries_all_five_keys_with_explicit_zeros`, `test_census_surfaces_on_manifest_entry`, `test_census_rewritten_each_scan_not_accumulated`, `test_census_routes_nothing` |
| **M3** | add a builtin `exec()` call to the module | **1 failed** — `test_module_has_no_execution_surface` (proves the base-passing guard is LIVE) |
| **M4** | add a new record field to `normalize_row` | **1 failed** — `test_record_surface_sha_invariance_and_field_set` (proves the base-passing guard is LIVE) |
| **M5** | always write the census key (drop the sparse guard) | **1 failed** — `test_census_key_absent_when_no_record_normalized` (proves the base-passing guard is LIVE) |

**M1 is a proved EQUIVALENT MUTANT, not a coverage gap** (`qa_qc/reports/EXEC-1A_iter1_qa_item9b_m1_equivalence.py`, exit 0):

* [A] **Theorem**, checked over 8,151 literal-evaluable texts (including **all 8,148 distinct corpus payload elements**): *if `ast.literal_eval(text)` succeeds, `ast.parse(text)` contains no `Assert`, no `test_*` `FunctionDef` and no `unittest`/`pytest` import* — **0 violations**. (A literal-only tree has no statement nodes.)
* [B] **Conflict search**: 196 element pairs + 200,000 random 3-5-tuples → **0** inputs where "every element is an io dict" and "some element carries a test marker" hold simultaneously.
* [C] **Differential run**: the M1 mutant's classifier vs the shipped classifier over the **whole corpus (27,373 records)** plus 2,975 further inputs → **0 differences**.

⇒ E1 rule 2 (io_pairs) and rule 3 (executable_code) are **mutually exclusive by construction**, so the two orderings are observationally identical and the green suite on M1 is **correct**. The handoff's suggested mutation example ("invert the io/code precedence") therefore cannot serve as a mutation proof; the E8 "io_pairs wins" conflict is only reachable in its text-embedded form, which the suite does pin. **Flagged for the auditor (§8).**

### 4.10 — Truthfulness sweep of the ENTIRE module diff + new test file — **PASS (1 non-blocking wording flag)**

`qa_qc/reports/EXEC-1A_iter1_qa_item10_truthfulness.py` → **27/27 checks PASS**, exit 0.

* Module diff (all 7 hunks read): no `print()`, no bare `except:`, no `subprocess`/`os.system`/`eval(`/`exec(` in code, no reference to the probe tool, **no fixture special-casing** (the only `test_exec1a` mention is a documentation pointer in a comment), no `if False`/`if 0` dead branch. Exactly **3** `except` clauses added — the two documented per-element `_PAYLOAD_PARSE_ERRORS` catches and one `except Exception` around the `str()` coercion, which the code itself documents ("Uncoercible element: fails every membership test (totality)"). No swallowed exception beyond the documented per-element catch.
* Every hostile parse failure observed lands **inside** `_PAYLOAD_PARSE_ERRORS` (measured: 20k-paren nesting → `SyntaxError`; 5k-bracket → `SyntaxError`; null byte → `SyntaxError`; 100k-digit int → `SyntaxError`; unbalanced parens → `SyntaxError`; deep attribute/subscript chains → `ValueError`) — **no exception escapes**.
* The module's measured-corpus comment is **TRUE** (98.3 %, 395, 78, ZERO executable — see §4.6).
* The classifier docstring's every clause is **TRUE** (precedence, str-coercion of non-str elements, blank-element handling, per-element catch, totality, purity, determinism) — each clause re-derived in §4.1.
* The census comments are **TRUE** (normalization-time classification, dup/quarantine counted, "records past the saved-target break are still normalized output", the sparse `pop` idiom, informational-only, no status, no re-eligibility — the last proven structurally: `needs_harvest` contains no `schema_json` reference).
* The manifest comment's safety claim is **TRUE** (no manifest failure on corrupt payloads; verified for non-dict and invalid-member payloads). One wording looseness is recorded as a **flag** (§8), not a failure.
* The new test file's own docstring claims are **TRUE**: no `datasets` import, no network client, exactly one filesystem write (line 197, `path = tmp_path / "categories.yaml"`), no `print()` statement (the only `print(` occurrence is inside a corpus fixture string literal), no bare `except:`.

---

## 5. Scope / byte-identity / EOL / coverage

- **Scope: CLEAN.** `git status --porcelain` → 8 tracked modified (module + the 7 forced-pin test files) + the 2 task artefacts untracked + 15 QAQC evidence paths under `qa_qc/reports/`. `tree_audit` scope PASS, byte-identity PASS (758 tracked files checked — only the 8 declared changed vs HEAD), eol PASS.
- **Fenced files untouched (byte-identical vs HEAD):** `qa_qc/probe_findings.py`, `categories.yaml`, `configs/`, `README.md`, `qa_qc/cycle_log.md`, `.github/`, `pyproject.toml`, `requirements.txt` — confirmed by the tree_audit byte-identity pass. The CA repo was never opened for write.
- **EOL: CLEAN** — CR=0 in all 8 modified files, the new test file, the coder report and all 15 QAQC evidence files (independent byte scan + tree_audit).
- **No commits.** HEAD is still `305d57f` (the architect's dispatch commit).
- **Coverage:** 19 new tests; every E-criterion has a named test or module pin; my own probes add independent coverage of E1 (45 cases + a reference cross-check), E2/E3/E4 (14 checks), E5/E6 (20 cross-tree checks + a clock-free surface-sha proof), E7 (11 pins diffed), E10 (strict AST + live replay) and the revise-persistence path (6 checks).
- **The checkout's `harvested_datasets/` and `harvester_state.db` were READ ONLY** (item 6 reads `train.jsonl`; every probe wrote to a pytest/tmp dir). The CA repo was never opened for write.

---

## 6. Falsification results

| run | command | result |
|---|---|---|
| base worktree (`d39612a`) | `python -m pytest tests/test_exec1a_payload_census.py -q` | **16 failed, 3 passed in 3.29s**, exit 1 — right-reason failures (`AttributeError: … has no attribute 'classify_test_payload'`, `KeyError: 'test_payload_census'`, `assert '0.9.0-tomb1' == '0.9.0-exec1a'`) |
| base-passing guards | mutation M3 / M4 / M5 | each of the 3 base-passing tests **fails** when its invariant is broken → **non-vacuous** |
| control sandbox | unmutated copy | **19 passed** (honest green) |
| mutant sandboxes | M1/M2/M3/M4/M5 | M2/M3/M4/M5 detected; M1 proved equivalent (§4.9) |

The worktree was removed (`git worktree remove --force`); `git worktree list` no longer lists it and the directory is gone. **`git stash` was never used.**

---

## 7. Failures (QAQC)

**None.** Every mandatory battery item passes; every acceptance criterion E1–E10 is MET with named firsthand evidence; no existing test was weakened beyond the adjudicated pins; no scope drift; no false canonical doc sentence; EOL is clean; the revise-persistence claim is **true**; and the coder's report contains no material overclaim (three trivial reporting imprecisions are listed in §8 as flags, not failures).

---

## 8. Open flags for the next role (auditor) — none blocking

1. **The handoff §5 item-9 mutation example is unusable as specified (important for the auditor's own mutation plan).** "Invert the io/code precedence" is a **proved equivalent mutant** (§4.9 [A]/[B]/[C]): `ast.literal_eval` succeeds only for literal-only text, whose parse tree can hold no `Assert`/`FunctionDef`/`Import` node, so E1 rule 2 and rule 3 are mutually exclusive and the two orderings are observationally identical (0 differences over 30,348 inputs). A green suite on that mutant is **correct**, not a coverage gap. Use M2–M5 (or the "drop the explicit-zero fill" / "always write the census key" / "add a record field" / "add an `exec()` call" mutants) instead — all four are detected.
2. **Manifest-surfacing comment wording is looser than the behaviour** (module ~9303-9305): *"a corrupt or foreign payload degrades to an absent flag"*. Observed: a **non-dict** payload ⇒ absent flag (claim holds); an invalid **member** (bool/negative/str/float) ⇒ dropped, the remaining members survive (partial dict); a **foreign-key** dict ⇒ surfaced **verbatim** (`{"weird": 7}`), not degraded to absent. This is byte-for-byte the same behaviour as the pre-existing `duplicate_of_provider` idiom (module 9287-9297) whose own comment uses the identical wording, and the module pops the key before writing (8733) so a map-supplied/legacy key cannot reach a fresh recording — the path is practically unreachable and the signal is informational-only. Optional tightening (non-blocking): reword to "a corrupt payload never fails the manifest; invalid members are dropped and a non-dict payload degrades to an absent flag".
3. **Three trivial reporting imprecisions in the coder report** (no behavioural consequence): (a) §4.3 says the E10 grep yields "10 hits" — the actual count is **11** (9 `re.compile` + 1 `ast.literal_eval` + 1 prose comment); the substantive claim is true. (b) `FORCED_PINS` cites the r9 key-list pin at ":509" and §4.6 cites ":505"; the actual line is **512** (the added explanation spans 505-508) — the pin itself is correct, only the cited line number is off. (c) The E7 row says `git grep "0.9.0-tomb1"` "now returns only module:900"; the repo-wide grep also hits `handoffs/` and `qa_qc/reports/` historical documentation prose — restricted to the code surfaces (`tests/` + the module) it does return only `module:900`.
4. **r16's version map (1072-1086) is still two versions behind** (it ends at `live14`; TOMB-1 and EXEC-1A are not listed). This is the carried TOMB-1 QAQC FLAG-3 completeness suggestion, untouched per §4 ("genuine history prose stays"). Non-blocking; the auditor may want to close it at the next bump.
5. **Physics io_pairs basis difference (24 → 0) is a heuristic difference, not a defect** (§4.6): the architect's `24` is reproduced exactly by a raw-substring `"input"` match; **no** physics record carries both `input` and `output` keys, so E1 rule 2 correctly yields 0. The `spec`/`other` split (96/6) is the JSON-`null` literal-eval boundary the handoff calls informative. Carried to the auditor as the corpus-evidence note for the CA citation.

**Architect adjudications — all confirmed consistent with the shipped code:** (1) the `test_request_tombstone.py` fence conflict is genuinely forced (see §9 DISPOSITIONS); (2) `AsyncFunctionDef test_*` is not a marker — E1's literal "a FunctionDef named test_*" reading, carried to stage B; (3) the census is absent on `LOAD_ERROR(phase=scan)` — verified structurally: that path records `{**license_note, "phase": "scan", "rows_scanned": …, "error_detail": …}` (module 8515-8528) and never reaches the census write, matching the completed-scan-only / TRUNCATED precedent; (4) the per-element catch superset is mandatory for E1's totality and is documented at module 2808-2815 (and every hostile failure observed lands inside it).

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1A — test-payload classifier + informational census (stage D)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: d39612a
HEAD_AT_RETURN: 305d57f
TREE_AT_RETURN: 8 modified, 26 untracked (2 task artefacts + 24 QAQC evidence entries; 43 files expanded by tree_audit)
REPORT_PATH: qa_qc/reports/EXEC-1A_iter1_qa.md
BATTERY:
  pytest:           PASS 1042 passed, 1 skipped (run twice: 135.13s / 178.36s, exit 0)
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0
  scope:            CLEAN (8 modified declared; untracked = 2 task artefacts + 24 QAQC evidence entries, all allow-listed)
  byte-identity:    CLEAN (tree_audit: 758 tracked checked, only the 8 declared changed vs HEAD)
  eol:              CLEAN (tree_audit 41 text files + independent byte scan: CR=0 everywhere)
CRITERIA:
  E1  MET — 45/45 own probe cases + independent E1 reference cross-check (0 mismatches); 3 E8 conflicts exact; 15 hostile inputs never raise
  E2  MET — classification at normalization time (module 8356/8366-8367, before dedup); dup-skipped AND quarantined records counted (census 7 == rows_scanned != records_saved 5)
  E3  MET — sparse key (8733 pop + 8734 guard + 8755 write), all five keys with explicit zeros in TEST_PAYLOAD_CLASSES order, absent when 0 normalized, SCHEMA_VERSION stays 11
  E4  MET — manifest 9298-9317, census at the fixed end position after the 12 stable keys, present exactly when schema_json carries it, no manifest failure on corrupt payloads
  E5  MET — base-vs-working-tree comparison 20/20; clock-free surface-sha identical for all records; dedup key target-only; staging bytes carry no census key
  E6  MET — taxonomy 11 and SCHEMA_VERSION 11; needs_harvest reads no schema_json; identical DB decisions across trees; census referenced only at init/count/write/surface
  E7  MET — HARVESTER_VERSION 0.9.0-exec1a; 11 forced pins diffed one by one (all minimal literal/prose + the r9 key-list extension); git grep 0.9.0-tomb1 leaves only module:900 history prose
  E8  MET — 19 tests collected (ids match the coder list); no skip/xfail; every E8 area covered
  E9  MET — 1042/1 twice, pyflakes 0, sentinel 0/13 exit 0, default 0/13 exit 1 (verdicts identical to base), help exit 0, tree_audit PASS, CR=0
  E10 MET — strict AST scan: 9 execution-shaped call sites, all re.compile, 0 blocking; per-function call sets static-only; 8 would-execute payloads created no file
FIRSTHAND:
  - 1 E1 classifier          PASS — 45/45 own cases, 3 named conflicts exact, hostile never raises, reference cross-check 0 mismatches
  - 2 E10 zero-execution    PASS — strict AST (0 blocking sites) + live replay (no file created)
  - 3 E2/E3/E4 wiring       PASS — 14/14; dup + quarantine counted, sparse, explicit zeros, pinned manifest position, rewritten each scan
  - 4 E5/E6 invariance      PASS — 20/20 cross-tree checks; clock-free surface-sha identical; taxonomy 11
  - 5 E7 forced pins        PASS — 11 pins + 4 comment lines only; 7 files; no other existing-test edit; r16 map untouched
  - 6 real-corpus census    PASS — biology/chemistry/electrical/python EXACT on every published figure; physics absent exact, io_pairs 24->0 EXPLAINED (no record has input+output; architect used a substring heuristic), spec/other split informative
  - 7 --revise persistence  PASS — claim TRUE: census persists through the reintegration spread (6/6 checks, e2e in tmp)
  - 8 falsification         PASS — 16 failed / 3 passed at d39612a, right-reason; the 3 passes proven non-vacuous by M3/M4/M5; worktree removed, no git stash
  - 9 mutation proofs       PASS — M2/M3/M4/M5 detected; C0 control green; M1 PROVED an equivalent mutant (0 diffs over 30,348 inputs)
  - 10 truthfulness sweep   PASS — 27/27; no print, no bare except, no probe/fixture special-casing; every canonical sentence verified true
DISPOSITIONS:
  - tombstone fence-conflict deviation   ACCEPT — E7's bump forces the 3 literals (:31/:176/:178); E7+E9 are otherwise jointly unsatisfiable; the §4 carve-out covers "any test pinning HARVESTER_VERSION == 0.9.0-tomb1"; all 3 changes are bare literal/prose substitutions; the file's 33 tests pass and its semantics are untouched; the module's own history comment (module:900) still carries the TOMB-1 record
FLAGS_FOR_AUDITOR:
  - the handoff §5 item-9 mutation example "invert the io/code precedence" is a PROVED equivalent mutant and cannot serve as a mutation proof (use M2-M5)
  - the manifest comment "a corrupt or foreign payload degrades to an absent flag" is looser than the behaviour (a foreign-key dict surfaces verbatim; a partially-corrupt dict surfaces partially) — precedent-carried wording, optional tightening
  - three trivial coder-report imprecisions: E10 grep "10 hits" (actual 11); the r9 pin line number (actual 512, not 509/505); the repo-wide git grep also hits handoff/report prose
  - r16's version map (1072-1086) still ends at live14 (carried TOMB-1 completeness suggestion, untouched per §4)
  - the physics io_pairs basis difference (24 -> 0) is a heuristic difference, not a defect; the corpus-evidence note for the CA citation
UNVERIFIED:
  - a LIVE network harvest run producing the census in the operator's own corpus — NOT RUN (no network run in this cycle; the corpus census was read-only over the existing harvested_datasets/*/train.jsonl)
  - the CA repo's citation of the census — NOT RUN (CA repo read-only, never opened for write)
VERDICT: PASS
=== END RETURN ===
```
