# QAQC Handoff — `EXEC-1A` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `3085f4b`
> **Working tree at issue:** DIRTY — expected change set: 8 modified (module +
> 7 forced-pin test files) + 2 new (`tests/test_exec1a_payload_census.py`,
> `qa_qc/reports/EXEC-1A_iter1_coder.md`)

---

## 1. Your role

You are **QAQC**: an independent verifier, a different model family from the
coder (coder: Qwen3.8 Flash; you: MiniMax M3.1 Flash). Skepticism, not repair.
Write only under `qa_qc/reports/`; no commits; never modify task files; never
WRITE to the checkout's `harvested_datasets/` or `harvester_state.db`
(READING the corpus for item 6 is allowed); CA repo read-only.

---

## 2. Objective

**Task:** EXEC-1 stage A — the test-payload classifier + per-dataset
informational census. ZERO execution of harvested content (the defining
fence). Binding contract: `handoffs/EXEC-1A_coder_handoff.md` (E1–E10 verbatim).

**Architect adjudications (apply; flag with evidence if you disagree):**
- The `tests/test_request_tombstone.py` fence-conflict deviation is ACCEPTED:
  E7's bump forces its version pins (:31/:176/:178); the §4 carve-out sentence
  covers "any test pinning HARVESTER_VERSION == 0.9.0-tomb1"; E7+E9 otherwise
  jointly unsatisfiable. Issuer defect recorded (the fence list should have
  excepted forced pins). Minimal literal/prose travel only.
- AsyncFunctionDef test_* is NOT a marker (E1's literal FunctionDef reading) —
  ACCEPTED as shipped; carried as a known heuristic limitation for stage B.
- Census absent on LOAD_ERROR(phase=scan) recordings — ACCEPTED
  (completed-scan-only signal, TRUNCATED/rows_scanned precedent).
- The per-element catch superset (ValueError/SyntaxError + RecursionError/
  MemoryError/TypeError) — ACCEPTED as mandatory for E1's totality, documented
  at module ~2808-2815.

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/EXEC-1A_iter1_coder.md`:

# EXEC-1A iteration 1 — CODER report

## 1. Header

- Task: EXEC-1A — test-payload classifier + informational census (EXEC-1 stage D)
- Role: CODER · Mode A (repo access) · Iteration 1
- Binding contract: `handoffs/EXEC-1A_coder_handoff.md` (issued at `d39612a`)
- Dispatch base: `3085f4b` (HEAD; differs from the recorded base `d39612a` only by
  the handoff file itself — corpus-neutral, 250 added lines, 0 removed)
- Date: 2026-12-12 (session) · Python 3.14.6 · Windows/pwsh
- Tree at return: 8 tracked modified, 2 untracked (new test, this report). Not
  committed. Baseline at issue: 1023 passed / 1 skipped.

## 2. Commands run + trimmed output

### 2.1 `python -m pytest tests -q` (full suite, after all edits)

```
1042 passed, 1 skipped in 152.81s (0:02:32)     exit 0
```

1042 = 1023 baseline + 19 new (`tests/test_exec1a_payload_census.py`); the single
skip is the pre-existing baseline skip. First full run BEFORE the forced pins were
applied failed exactly 7 tests (the version pins + the r9 exact key-list pin,
section 4.6) — no other existing test was affected.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`

```
(no output)                                      exit 0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed` (sentinel)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
                                               exit 0
```

### 2.4 `python qa_qc/probe_findings.py` (default; per-line judgement, not a gate)

```
PROBES COMPLETE: 0/13 suspected defects confirmed.   exit 1
```

All 13 lines report INFO (fixed); exit 1 is the tool's "nothing newly confirmed"
code — unchanged from the TOMB-1 gate state (no probe line's verdict moved).

### 2.5 `python gemma_dataset_harvester.py --help`

```
(exit 0; no CLI surface change — the census is automatic)
```

### 2.6 `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_defer_source.py,tests/test_duplicate_report.py,tests/test_exclusion_durability.py,tests/test_remediation_r6.py,tests/test_remediation_r9.py,tests/test_remediation_r16.py,tests/test_request_tombstone.py" --allow-untracked "tests/test_exec1a_payload_census.py,qa_qc/reports/EXEC-1A_iter1_coder.md"`

```
tracked modified : 8 (expected 8)  scope: PASS
untracked        : 2 (all allowed) untracked: PASS
byte-identity: PASS  (757 tracked checked; only the declared files changed vs HEAD)
eol: PASS            (CR=0 in every modified/untracked text file)
=== VERDICT === TREE AUDIT: PASS                     exit 0
```

(Rerun after this report was written — both untracked entries allowed.)

### 2.7 `git status --porcelain` / `git diff --stat d39612a` / `git rev-parse --short HEAD`

```
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_remediation_r6.py
 M tests/test_remediation_r9.py
 M tests/test_remediation_r16.py
 M tests/test_request_tombstone.py
?? tests/test_exec1a_payload_census.py
?? qa_qc/reports/EXEC-1A_iter1_coder.md   (written last; tree_audit rerun then shows untracked: 2)
```

`git diff --stat d39612a` (adds the handoff file, the dispatch commit's own
change): module +255/−2; handoff +250/0 (architect's, not mine); pins
2/2, 1/1, 2/2, 1/1, 1/1, 5/1, 3/3 as itemized in section 4.

## 3. Per-criterion table

| # | Verdict | Evidence |
|---|---------|----------|
| E1 | MET | `classify_test_payload` (module:2850) + `_test_payload_marker_in_tree` (module:2818) + `TEST_PAYLOAD_CLASSES` (module:2797): pure, stdlib-only (ast/List/Tuple/frozenset), total. Precedence absent→io_pairs→executable_code→spec→other verified by 8 unit tests; probe table (§4.1): 25/25 cases incl. precedence conflicts; per-element catches = `_PAYLOAD_PARSE_ERRORS` (module:2810) ValueError/SyntaxError (+RecursionError/MemoryError/TypeError totality belt, §4.2); docstring documents precedence + heuristic nature. Tests: `test_empty_and_none_are_absent`, `test_io_pairs_real_corpus_shape`, `test_executable_code_real_corpus_shapes`, `test_spec_real_corpus_shape`, `test_precedence_conflicts`, `test_hostile_payloads_never_raise`, `test_classifier_is_pure_and_deterministic`. |
| E2 | MET | Census init module:8343 (per dataset, per scan); classification pass module:8366-8367 immediately after `normalize_row`, BEFORE the dedup/freshness/claim loop. `test_census_counts_every_normalized_record`: 7 normalized records incl. a same-scan DUPLICATE (io_pairs, counted despite skip) and a QUARANTINED record (executable_code, counted despite admission failure) → exact five-key counts `{absent:1, io_pairs:2, executable_code:2, spec:1, other:1}` with records_saved=5. |
| E3 | MET | Sparse key on `final_payload`: pop-for-independence (module:8733, R-16 provenance idiom) + conditional write (module:8734/8755) `if sum(...) > 0`; value = all five keys, explicit zeros (`test_census_carries_all_five_keys_with_explicit_zeros` asserts `{absent:0, io_pairs:1, executable_code:0, spec:0, other:0}` and key order = `TEST_PAYLOAD_CLASSES`). Absence pin `test_census_key_absent_when_no_record_normalized` (zero normalized → no key, both payload and entry). SCHEMA_VERSION stays 11 (module:815 untouched; `git diff --numstat` module removals = 2 lines: the version literal + one manifest docstring line). TRUNCATED-precedent comment wording carried: "INFORMATIONAL ONLY — deliberately NOT a 12th status (the taxonomy is FROZEN at 11 post-R-9; binding auditor directive)", "never changes re-eligibility", "no ... schema-version bump — SCHEMA_VERSION stays 11" (module:8735-8754). |
| E4 | MET | Manifest surfacing module:9307-9318 (duplicate_of_provider idiom: present exactly when schema_json carries it; defensive coercion — bool/non-int/negative degrade to absent, never a manifest failure; explicit zeros SURVIVE, unlike the >0 tally filter). End-to-end `test_census_surfaces_on_manifest_entry` (run() → manifest entry equals DB schema_json census; EMPTY_DATASET entry lacks the key); key position pin `test_census_manifest_entry_key_position` (fixed end position after the 12 stable keys). |
| E5 | MET | Zero record changes: hunks (section 4.5) touch only version block / new classifier section / harvest additions / manifest — nothing inside `normalize_row`, `_record_surface_sha`, `_record_content_sha`, `check_freshness`, staging writers. `test_record_surface_sha_invariance_and_field_set`: every staged corpus record has exactly the 7 legacy fields, staging bytes contain no `test_payload_census`, `_record_surface_sha` matches the rebuilt canonical record, dedup key stays `sha256(full_code)`. `test_quarantine_staging_unchanged_and_counted`: quarantine record unchanged (legacy fields + pre-existing audit_failures only). |
| E6 | MET | Taxonomy freeze asserted at runtime: `len(gh._KNOWN_STATUS_CODES) == 11`, `SCHEMA_VERSION == 11` (`test_census_routes_nothing`). No-routing: structural — the module's 14 census-symbol references are all init/count/write/surface (grep list §4.4, none in a decision branch); behavioral — identical status/records_saved/quarantined/needs_harvest outcomes for io_pairs vs executable_code harvests with the same content, while the census differs (non-vacuity proven). |
| E7 | MET | module:920 `HARVESTER_VERSION = "0.9.0-exec1a"` with the EXEC-1A history comment (module:909-916, TOMB-1 block style). All forced pins applied and enumerated (FORCED_PINS below); `git grep -n "0.9.0-tomb1"` now returns only module:900 (genuine TOMB-1 history prose, kept per §4). |
| E8 | MET | New `tests/test_exec1a_payload_census.py`: 19 tests — five classes + the three named precedence conflicts (marker-text inside io values → io_pairs wins; mixed io+code → executable_code; mixed dict+unparseable → other), real corpus shapes (`CODEFORCES_PAIR`, `PHYSICS_SPEC`, def-test-assert string, pytest import string), hostile/never-raise battery (20k nesting, null bytes, 100k-digit int, non-str elements, bare str, int input), empty/None, end-to-end fake harvest (schema_json counts + manifest surfacing via run()), sparse idiom, explicit zeros, surface-sha invariance pin, no-routing pin, falsification at base (§6: 16 failed / 3 passed, right reasons). |
| E9 | MET | §2.1–2.6 verbatim: 1042 passed/1 skipped (1023 prior unweakened + 19 new; failures before pins were exactly the 7 §4-forced pins); pyflakes exit 0; sentinel 0/13 exit 0; default 0/13 exit 1 (not a gate, no probe verdict moved); --help exit 0; tree_audit PASS; CR=0 in all 9 touched files (§5). |
| E10 | MET | §4.3 grep: `compile(` hits remain 9× `re.compile` only; the sole new `eval(` hit is `ast.literal_eval` (module:2907); no `exec(`/`subprocess` hits (module:2786/910 prose matches were reviewed, not code). Tests: `test_classification_never_executes_payload` (open(...).write(...) payloads — classified executable_code/other — leave no file) and `test_module_has_no_execution_surface` (module AST: no exec/eval/compile builtin calls, `.compile` only on `re`, no subprocess import). |

## 4. Firsthand checks

### 4.1 Classifier probe table (temp script, 25 cases)

All 25 cases matched the E1 precedence exactly: absent for `[]`/`None`/`()`;
io_pairs for the Codeforces repr (incl. whitespace-padded and a real dict
element coerced per the List[str] contract); executable_code for
`def test_x(): assert`, `import pytest`, `from unittest import TestCase`,
`import unittest.mock`, bare `assert`; spec for the physics JSON tolerance
spec and list specs; other for `x = 1`, mixed dict+unparseable, `["   "]`,
blank/mixed-type payloads. No-mutation check passed.

### 4.2 Hostile-input exception probe (Python 3.14.6)

`ast.literal_eval`/`ast.parse` on 20k-paren nesting, null bytes and 100k-digit
literals all raise **SyntaxError** (the named E1 family); the catch tuple adds
RecursionError/MemoryError/TypeError purely as a totality belt (E1 "never
raises on any input") — every catch is per-element, never propagating.

### 4.3 E10 grep (verbatim)

`git grep -n "subprocess\|exec(\|eval(\|compile(" gemma_dataset_harvester.py` →
10 hits: 9 `re.compile` module constants + 1 comment line (module:2786, prose)
+ the single new `ast.literal_eval` call (module:2907). No `exec(`, no
`subprocess`, no builtin `eval(`/`compile(` anywhere; `ast.parse` does not match
the pattern and is the only parse call added.

### 4.4 Census-symbol census (module, 14 hits)

Lines 910/912/2782/2787/2793/9214 = comments/docstrings; 2850 def; 8343 init;
8367 count increment; 8733 pop; 8734 sparse condition; 8755 payload write;
9307 manifest read; 9317 manifest write. None inside a status/eligibility/
admission/dedup decision → E6 no-routing by construction.

### 4.5 Diff purity

`git diff d39612a -- gemma_dataset_harvester.py` = 7 hunks (+255/−2). Removals
are exactly: `HARVESTER_VERSION = "0.9.0-tomb1"` (moved) and one
`_category_manifest_entries` docstring line (extended, not retracted). No hunk
touches `normalize_row`, `_record_surface_sha`, `_record_content_sha`,
`check_freshness`, the staging writers, or any decision branch.

### 4.6 Forced-pin pre-state (why each edit was forced)

Pre-pin full run: 7 failed / 1016 passed / 1 skipped — the six `0.9.0-tomb1`
literal pins (defer_source:320, duplicate_report:185,
exclusion_durability:567, r16:1087, r6:434, request_tombstone:178) +
r9:505 exact manifest-entry key list ("Left contains one more item:
'test_payload_census'"). Every edit is a bare literal substitution, a
key-list extension, or the present-tense prose travelling with one (TOMB-1
F1 lesson): defer_source:30 ("tomb1 pins here"→"exec1a pins here"),
exclusion_durability:563 ("is the tomb1 marker"→"is the exec1a marker"),
request_tombstone:31 + :176 ("0.9.0-tomb1"→"0.9.0-exec1a"; "the tombstone
build"→"the EXEC-1A build"). Genuine history prose kept: the module version
block lines 900-908, r16's version map (1072-1086, never mentioned tomb1 —
carried TOMB-1 completeness suggestion untouched), defer_source:31 "the
schema moved 10 to 11 at TOMB-1", request_tombstone:13-15/165 pre-TOMB-1
prose, exclusion_durability:564 "TOMB-1 adds the request_tombstones table"
(still a true schema-v11 statement).

## 5. Scope / byte-identity / EOL / coverage

- Scope: exactly the §4 expected file set (module + 6 pin files + r9) — see
  §2.6/§2.7. Fenced files `qa_qc/probe_findings.py`, `categories.yaml`,
  `configs/`, `README.md`, `qa_qc/cycle_log.md`, `.github/`, `pyproject.toml`,
  `requirements.txt` untouched (tree_audit byte-identity vs HEAD PASS).
  CA repo never opened for write.
- **Fence conflict (declared deviation):** §4 lists
  `tests/test_request_tombstone.py` as fenced byte-identical, yet its
  :178/:31/:176 pins are the `0.9.0-tomb1` literals that E7's bump forces —
  E7+E9 are unsatisfiable while keeping that file unchanged. The §4 carve-out
  sentence ("any test pinning HARVESTER_VERSION == "0.9.0-tomb1"", broad per
  §3's exhaustive-grep instruction) overrides for those 3 lines only; each is
  a bare literal/prose substitution, the file's 33 tests are otherwise
  byte-identical and semantics unweakened. Flagged for the architect/QAQC.
- EOL: CR=0 in all 9 touched files + this report (byte scan, §5 of battery).
- Coverage: 19 new tests; every E-criterion has a named test or module pin.

## 6. Falsification

`git worktree add ..\exec1a-base d39612a`, copied the new test file, ran
`python -m pytest tests/test_exec1a_payload_census.py -q`:

```
16 failed, 3 passed in 3.73s        exit 1
```

Right-reason failures observed: `AttributeError: module
'gemma_dataset_harvester' has no attribute 'classify_test_payload'`
(classifier absent), `KeyError: 'test_payload_census'` (census never recorded),
`AssertionError: assert '0.9.0-tomb1' == '0.9.0-exec1a'` (version pins), and
manifest-key assertions fail the same way. The 3 base-passing tests are
deliberate invariant/negative guards (TOMB-1 precedent):
`test_module_has_no_execution_surface` (zero-execution predates the task),
`test_census_key_absent_when_no_record_normalized` (absence holds trivially),
`test_record_surface_sha_invariance_and_field_set` (E5 demands identical
record surface before/after). Worktree removed afterwards
(`git worktree list` shows no `exec1a-base`); no `git stash` used.

## 7. Failures

None open. (Pre-pin failures were the 7 forced pins, all resolved §4.6.)

## 8. Open flags for the next role (QAQC / auditor)

1. The test_request_tombstone.py fence-vs-carve-out contradiction (DEVIATIONS)
   is the one judgment call in this iteration: confirm the 3-line substitution
   is accepted as the §4 broad carve-out's "any test", or order a different
   resolution — everything else is mechanical.
2. `sum(payload_census.values()) > 0` is the sparse trigger; QAQC may want the
   LOAD_ERROR(phase=scan) recording to carry no census — that is intentional
   (TRUNCATED/probe_error precedent: the signal rides completed scans only; a
   scan error re-attempts and the next completed scan rewrites it).
3. `_test_payload_marker_in_tree` matches `ast.FunctionDef` only (no
   AsyncFunctionDef), per the verbatim E1 wording "a FunctionDef named
   test_*". Async def test_x markers fall to other/spec unless the same
   element has an Assert/import marker. Flag if the architect wants async
   included (would be a one-line change + docstring).
4. Default probes exit 1 with 0/13 confirmed — unchanged from TOMB-1 gate
   state; per-line judgement only, not a gate (handoff §5).
5. The census value rides `dict(payload_census)` in TEST_PAYLOAD_CLASSES
   precedence order into `json.dumps(payload)` (no sort_keys) — the JSON text
   order is stable per record; QAQC fixtures comparing raw schema_json bytes
   should expect the five-key block at the payload end only for this scan's
   completed recordings.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1A — test-payload classifier + informational census (stage D)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: d39612a
HEAD_AT_RETURN: 3085f4b
TREE_AT_RETURN: 8 modified, 2 untracked
REPORT_PATH: qa_qc/reports/EXEC-1A_iter1_coder.md
BATTERY:
  pytest:           PASS 1042 passed, 1 skipped (1023 prior unweakened + 19 new)
  pyflakes:         PASS exit 0 (module + tests/ + probe)
  probes-default:   0/13 confirmed, exit 1 (per-line judgement; not a gate)
  probes-sentinel:  PASS exit 0 (0/13, SENTINEL line)
  help:             PASS exit 0
  scope:            CLEAN (tree_audit 8 declared, untracked allowed)
  byte-identity:    CLEAN (757 tracked vs HEAD; fenced files untouched except DEVIATIONS item)
  eol:              CLEAN (CR=0, all touched files)
CRITERIA:
  E1  MET — classify_test_payload module:2850; 8 unit tests + 25-case probe (§4.1/4.2)
  E2  MET — census init module:8343, classification module:8366-8367 pre-dedup; test_census_counts_every_normalized_record (dup+quarantine counted)
  E3  MET — sparse key module:8733-8755 with TRUNCATED wording; explicit zeros + absence tests; SCHEMA_VERSION stays 11 (module:815 untouched)
  E4  MET — manifest surfacing module:9307-9318; test_census_surfaces_on_manifest_entry + key-position pin
  E5  MET — module diff +255/−2, records untouched; test_record_surface_sha_invariance_and_field_set (field set, surface sha, target-only dedup key, staging bytes clean)
  E6  MET — no census read outside write/surface paths (14-symbol grep §4.4); test_census_routes_nothing (identical decisions, differing census); taxonomy len==11 pin
  E7  MET — module:920 "0.9.0-exec1a"; git grep tomb1 leaves only module:900 history prose
  E8  MET — tests/test_exec1a_payload_census.py, 19 tests, all required areas (§3 E8)
  E9  MET — BATTERY lines above
  E10 MET — grep shows re.compile + one new ast.literal_eval only (§4.3); never-executes + module-AST tests
FILES_CHANGED:
  - gemma_dataset_harvester.py — classifier section (TEST_PAYLOAD_CLASSES, marker walker, classify_test_payload), per-dataset census init + normalization-time classification pass, sparse schema_json key (pop-for-independence + explicit-zero dict), manifest surfacing + docstring, HARVESTER_VERSION bump
  - tests/test_exec1a_payload_census.py — NEW, 19 tests
  - tests/test_remediation_r9.py — forced: manifest-entry exact key list += test_payload_census (+ comment)
  - tests/test_defer_source.py — forced: :320 literal + :30 travelling prose
  - tests/test_duplicate_report.py — forced: :185 literal
  - tests/test_exclusion_durability.py — forced: :567 literal + :563 travelling prose
  - tests/test_remediation_r16.py — forced: :1087 literal (version map kept as history)
  - tests/test_remediation_r6.py — forced: :434 literal
  - tests/test_request_tombstone.py — forced (DEVIATIONS: fenced-list conflict): :178 literal + :31/:176 travelling prose
  - qa_qc/reports/EXEC-1A_iter1_coder.md — NEW (this report)
FORCED_PINS:
  - tests/test_defer_source.py:30 — "HARVESTER_VERSION tomb1 pins here" -> "HARVESTER_VERSION exec1a pins here"
  - tests/test_defer_source.py:320 — "0.9.0-tomb1" -> "0.9.0-exec1a"
  - tests/test_duplicate_report.py:185 — "0.9.0-tomb1" -> "0.9.0-exec1a"
  - tests/test_exclusion_durability.py:563 — "HARVESTER_VERSION is the tomb1 marker" -> "...is the exec1a marker"
  - tests/test_exclusion_durability.py:567 — "0.9.0-tomb1" -> "0.9.0-exec1a"
  - tests/test_remediation_r16.py:1087 — "0.9.0-tomb1" -> "0.9.0-exec1a"
  - tests/test_remediation_r6.py:434 — "0.9.0-tomb1" -> "0.9.0-exec1a"
  - tests/test_remediation_r9.py:509 — manifest key list "rows_scanned", "license", "updated_at", -> ... "updated_at", "test_payload_census", (exact key-list pin, forced by E4)
  - tests/test_request_tombstone.py:31 — 'T7. HARVESTER_VERSION == "0.9.0-tomb1", SCHEMA_VERSION == 11.' -> '... == "0.9.0-exec1a", ...'
  - tests/test_request_tombstone.py:176 — "the code-state marker is the tombstone build" -> "the code-state marker is the EXEC-1A build"
  - tests/test_request_tombstone.py:178 — "0.9.0-tomb1" -> "0.9.0-exec1a"
TESTS_ADDED: 19  # tests/test_exec1a_payload_census.py: test_empty_and_none_are_absent, test_io_pairs_real_corpus_shape, test_executable_code_real_corpus_shapes, test_spec_real_corpus_shape, test_precedence_conflicts, test_hostile_payloads_never_raise, test_classifier_is_pure_and_deterministic, test_classification_never_executes_payload, test_module_has_no_execution_surface, test_census_counts_every_normalized_record, test_census_carries_all_five_keys_with_explicit_zeros, test_census_key_absent_when_no_record_normalized, test_census_surfaces_on_manifest_entry, test_census_manifest_entry_key_position, test_census_rewritten_each_scan_not_accumulated, test_record_surface_sha_invariance_and_field_set, test_quarantine_staging_unchanged_and_counted, test_census_routes_nothing, test_version_constants_follow_the_bump
APPROACH:
  The classifier is a single-pass total function over str-coerced, stripped payload
  elements: per element it runs ast.literal_eval (io-dict and dict/list container
  membership) and ast.parse + an ast.walk marker scan (test_-FunctionDef / Assert /
  unittest|pytest import), then resolves io_pairs > executable_code > spec > other
  under the empty-list absent rule — precedence order makes the all-io_pairs case win
  before any marker element, and structural AST markers make marker-text-inside-values
  safe. The census accumulates five explicit-zero counters per dataset across the
  row loop, classified at normalization time before any dedup decision, and rides the
  completed scan's schema_json only when >=1 record was normalized (with the R-16
  pop-for-independence belt); the manifest surfaces the dict verbatim when present,
  with corrupt payloads degrading to absent. Nothing touches record bytes, the dedup
  key, the status taxonomy, or SCHEMA_VERSION — the export surface is byte-identical
  for identical inputs by construction and by pin.
DEVIATIONS: tests/test_request_tombstone.py is in the §4 fenced byte-identical list yet pins the bump-forced 0.9.0-tomb1 literal (:31/:176/:178 changed, minimal literal/prose travel only) — why mandatory: E7 (bump) + E9 (green unweakened suite) are jointly unsatisfiable otherwise, and the §4 carve-out sentence covers "any test pinning HARVESTER_VERSION == 0.9.0-tomb1" per §3's exhaustive grep directive — blast radius: 3 lines, tombstone semantics untouched (33 tests pass).
RISKS_FOR_AUDITOR:
  - The fence-vs-carve-out ruling above is the judgment call to confirm (or reverse with an instruction).
  - AsyncFunctionDef test_* is not a marker (verbatim-E1 reading); confirm intended.
  - Census absent on LOAD_ERROR(phase=scan) recordings (completed-scan-only signal, TRUNCATED precedent); confirm intended.
  - RecursionError/MemoryError/TypeError joined E1's ValueError/SyntaxError catch for the totality requirement; confirm acceptable as documented superset.
UNVERIFIED:
  - Production-corpus census counts matching the architect's 2026-12-11 measured basis on a live run — ASSERTED (not executed; no network run in this cycle)
  - --revise reintegration persists test_payload_census via the payload spread like rows_scanned/truncated — ASSERTED (structural read of the R-15 spread; no direct revise e2e probe)
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
git status --porcelain
git diff --stat d39612a
```

Expected: **1042 passed, 1 skipped** (1023 prior unweakened + 19 new); pyflakes
0; sentinel 0/13 exit 0; default 0/13 exit 1; help exit 0; scope = the declared
set (the handoff diff is the architect's issue commit); CR = 0; tree_audit PASS.

**Architect-observed at dispatch (compare, do not trust):** 1042/1 (147.8 s);
pyflakes 0; sentinel 0/13 exit 0; scope matches (8 modified + 2 new); the
execution-surface grep shows only re.compile hits + the one new
ast.literal_eval + a comment; classifier read in full (precedence exact,
structural markers, totality coercion, honest heuristic docstring); the r9
manifest key-list pin and the tombstone 3-line pin diffs read and minimal;
census wiring at module 8733/8755 (pop-for-independence + explicit-zero write)
and 9307-9317 (manifest surfacing); CR = 0 in the three key files.

---

## 5. Firsthand requirements (do not trust the coder)

1. **E1 classifier:** read the function + marker walker in full; verify the
   precedence exactly (absent → io_pairs-all → executable_code-any →
   spec-all → other); run your own probe cases incl. the precedence conflicts
   (all-io payload whose VALUES contain code-shaped text → io_pairs; mixed
   io+code → executable_code; mixed dict+unparseable → other), hostile inputs
   (deep nesting, null bytes, non-str, None, bare string) — never raises.
2. **E10 zero execution:** the module-AST/grep proof yourself (no
   subprocess/exec(/eval(/compile( beyond re.compile; ast.literal_eval/
   ast.parse only); replay the never-executes test (payload that would write
   a file → no file).
3. **E2/E3/E4 census wiring:** classification at normalization time BEFORE
   dedup (read the row loop); an end-to-end fake harvest with duplicates AND
   quarantined records — census counts every normalized record; schema_json
   key sparse (absent when no record normalized), all five keys with explicit
   zeros; manifest entry surfaces it at the pinned position; rewritten each
   scan, not accumulated.
4. **E5/E6 invariance:** a record's `_record_surface_sha` and field set
   identical before/after (replay the pin); dedup key target-only; staging
   bytes unchanged for identical inputs; taxonomy len 11; census routes
   nothing (identical admission decisions with differing census).
5. **E7/forced pins:** every one of the 11 listed pins is a minimal
   literal/prose substitution (diff each); no other existing-test edit; the
   r16 version map stays history; `git grep "0.9.0-tomb1"` leaves only history
   prose.
6. **Real-corpus census comparison (architect referral):** READ-ONLY classify
   every record in `harvested_datasets/*/train.jsonl` with the shipped
   classifier; compare per-category counts to the architect's measured basis
   (python 12,385 absent / 371 io_pairs / 0 other; physics 3,978 absent /
   24 io_pairs / 78 spec; biology 3,455 / chemistry 3,903 / electrical 3,179
   all absent). Report exact matches or differences with examples. (The
   architect's census used a simpler heuristic — differences in the 'other'
   vs 'spec' split are informative, not failures; absent/io_pairs counts
   should match.)
7. **--revise persistence (architect referral):** the coder ASSERTED the
   census persists through revise reintegration via the R-15 payload spread
   (structural read only). Verify firsthand: read the spread code path AND
   run a tmp-fixture revise e2e (or a targeted probe) confirming the
   reintegrated dataset's schema_json carries the census like
   rows_scanned/truncated. If the claim is false, that is a FAILURE.
8. **Falsification:** worktree at `d39612a` (never git stash), copy the new
   test file, run: expect right-reason failures (coder reported 16F/3P —
   verify the passes are legitimate no-change guards, not vacuity); remove
   the worktree.
9. **Mutation proof (≥2):** on COPIES under qa_qc/reports/ — e.g. invert the
   io/code precedence, and drop the explicit-zero key fill — the suite must
   fail; honest suite green.
10. **Truthfulness sweep:** read the ENTIRE module diff + new test file.
    Every comment/docstring sentence matches behavior (the heuristic honesty,
    the totality claim, the TRUNCATED-precedent wording, the zero-execution
    claim); no probe special-casing; no swallowed exceptions beyond the
    documented per-element catch; no print().

---

## 6. Verdict rules

FAIL if any battery item fails, any E criterion unmet, any existing test
weakened beyond the adjudicated pins, scope drift, a false doc sentence, EOL
broken, the revise-persistence claim false, or overclaim. PASS only when all
clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/EXEC-1A_iter1_qa.md` (skeleton: `handoffs/README.md`
§7.6); end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: EXEC-1A — test-payload classifier + informational census (stage D)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: d39612a
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1A_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  E1 .. E10         MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..10>    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - tombstone fence-conflict deviation   ACCEPT | REQUIRE-CHANGE — <ruling>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason; FAIL requires numbered FAILURES
with evidence and an acceptance-testable required change.
