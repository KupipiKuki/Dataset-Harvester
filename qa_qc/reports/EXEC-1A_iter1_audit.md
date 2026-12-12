# EXEC-1A iteration 1 — AUDITOR report

## 1. Header

- **Task:** EXEC-1A — test-payload classifier (`classify_test_payload`) + per-dataset informational census (EXEC-1 stage D of the owner D→B→C program)
- **Role:** AUDITOR (final judgment gate, read-only) — DeepSeek V4.1 Flash
- **Mode:** A (repo access) · Iteration 1
- **Base commit:** `d39612a` · **HEAD at return:** `ab6510c` (dispatch commit; `git diff d39612a -- gemma_dataset_harvester.py tests/` is the full task diff — handoff commits are corpus-neutral)
- **Precondition:** QAQC verdict **PASS** (`qa_qc/reports/EXEC-1A_iter1_qa.md`)
- **Roster:** coder Qwen3.8 Flash / QAQC MiniMax M3.1 Flash / auditor DeepSeek V4.1 Flash / architect Qwen4 Max — three families; the auditor is not in the coder/architect family, so this gate is not absorbed.
- **Fences honoured:** no task file modified, no commit, evidence scripts only under `qa_qc/reports/`; the checkout's `harvested_datasets/` and `harvester_state.db` were **read only**; the CA repo was never opened. Independent evidence: `EXEC-1A_iter1_audit_probe.py` (classifier vs an independent E1 reference), `..._probe2_staleness.py` (stale-drop), `..._probe3_coercion.py` (manifest coercion), `..._probe4_corpus.py` (independent real-corpus census).

---

## 2. Battery (observed this audit, on the working tree)

| item | result |
|---|---|
| `python -m pytest tests -q` | **PASS — 1042 passed, 1 skipped** (run twice: 184.34 s / 190.61 s, exit 0). 1042 = 1023 baseline + 19 new; the 1 skip is the pre-existing `test_remediation_r15.py` skipif. |
| `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | **PASS — exit 0** (no output). |
| `python qa_qc/probe_findings.py --expect-fixed` | **PASS — 0/13 confirmed, SENTINEL exit 0.** |
| `python qa_qc/tree_audit.py --expect <8> --allow-untracked <task+QAQC+audit evidence>` | **PASS** — scope PASS (8 tracked modified), byte-identity PASS (759 tracked, only the 8 declared changed), EOL PASS (CR=0 in 55 text files). |
| Independent EOL byte-scan (9 changed/new files) | **CR=0 everywhere.** |
| `git grep "0.9.0-tomb1" -- gemma_dataset_harvester.py tests/` | **only `gemma_dataset_harvester.py:900`** (genuine TOMB-1 history prose). Repo-wide hits are handoff/report/cycle-log prose only. |

---

## 3. Per-criterion adjudication (E1–E10)

| # | Verdict | Auditor's firsthand evidence |
|---|---|---|
| **E1** | **MET** | `classify_test_payload` (l.2850) + `_test_payload_marker_in_tree` (l.2818) + `TEST_PAYLOAD_CLASSES` (l.2797). My **40-case independent probe** (`audit_probe.py`) cross-checks the shipped classifier against a reference implementation written from the handoff text alone: **0 mismatches**, all three E8-named conflicts exact, hostile inputs (20k nesting, 100k-digit, null bytes, bytes, non-str/dict elements) never raise, purity/determinism confirmed (input unmutated; 50 reps → one class). Docstring precedence matches behaviour. Per-element catch = `_PAYLOAD_PARSE_ERRORS` (ValueError/SyntaxError + documented totality belt). |
| **E2** | **MET** | Census init l.8343; classification pass l.8366-8367 **immediately after `normalize_row` and before the dedup/freshness/claim loop** (l.8368). `test_census_counts_every_normalized_record`: 7 records incl. a same-scan duplicate (io_pairs, counted) and a quarantined record (executable_code, counted) → `{absent:1, io_pairs:2, executable_code:2, spec:1, other:1}`, `records_saved=5`, `rows_scanned=7` (census total == rows_scanned ≠ records_saved). |
| **E3** | **MET** | Sparse key: `pop` (l.8733, R-16 provenance idiom) + `if sum(payload_census.values()) > 0` (l.8734) → `final_payload["test_payload_census"] = dict(payload_census)` (l.8755). All five keys with explicit zeros in `TEST_PAYLOAD_CLASSES` order (pinned). Absent when a scan normalizes zero records (shipped test + my `probe2`: a second zero-normalize scan **drops** the key from schema_json AND manifest — no stale carry). `SCHEMA_VERSION` stays **11** (module l.906; my runtime probe: `PRAGMA user_version == 11` on a fresh DB). TRUNCATED wording carried ("INFORMATIONAL ONLY — deliberately NOT a 12th status", "never changes re-eligibility", "no schema-version bump — SCHEMA_VERSION stays 11"). |
| **E4** | **MET** | Manifest surfacing l.9307-9317 (duplicate_of_provider idiom, present exactly when schema_json carries it); end-to-end `run()` test and fixed end-position pin (13 keys, after 12 stable). My `probe3` confirms coercion robustness: bool/negative/str/float members dropped, non-dict → absent, foreign-key dict surfaces verbatim, non-str key coerced — **no exception path**. |
| **E5** | **MET** | Diff `+255/−2` touches only the version block, the classifier section, the harvest census pass, and the manifest. **No hunk in `normalize_row`, `_record_surface_sha`, `_record_content_sha`, `check_freshness`, or staging writers.** `test_record_surface_sha_invariance_and_field_set` pins the exact 7-field record set, staging bytes carry no `test_payload_census`, dedup key `== sha256(full_code)` (target-only). QAQC independently proved 20/20 cross-tree identity + clock-free surface-sha. |
| **E6** | **MET** | **Structural:** `needs_harvest` (l.1432-1466) selects `sha, last_modified, status, next_eligible_at` — **no `schema_json` reference**; the provenance path at l.9808 reads schema_json only for `split`/`config`, never the census. 14 census-symbol sites are all init/count/write/surface — none a decision branch. **Behavioural:** `test_census_routes_nothing` (identical decisions across io_pairs vs executable_code payloads; taxonomy len==11). |
| **E7** | **MET** | `HARVESTER_VERSION = "0.9.0-exec1a"` (l.920) with the EXEC-1A history comment (909-916). 11 forced pins diffed one-by-one: all bare literal/prose substitutions plus the r9 key-list extension; **no test deleted, weakened, or skipped**. `git grep` leaves only module:900. |
| **E8** | **MET** | `tests/test_exec1a_payload_census.py`, **19 tests**, ids match the coder's list; every E8 area covered; no skip/xfail. Precedence pinned by the conflict cases (see §5). |
| **E9** | **MET** | Full battery green (§2); 1023 prior tests unweakened; CR=0 everywhere; `--help` exit 0 (no CLI surface change); tree_audit PASS. |
| **E10** | **MET** | `git grep "subprocess\|exec(\|eval(\|compile("` → 9× `re.compile` + 1× `ast.literal_eval` + 1 prose comment. `test_module_has_no_execution_surface` (AST: no builtin exec/eval/compile, only re.compile, no subprocess import) and `test_classification_never_executes_payload` (would-write payload leaves no file). QAQC's strict AST scan: 0 blocking sites. |

---

## 4. Review dimensions (handoff §3, in order)

### 4.1 Zero-execution invariant — **SOUND**
The fence is structural: the only payload primitives are `ast.literal_eval` (l.2907) and `ast.parse` (l.2924), both static. My `probe2`/`probe3` and probe-1 hostile battery never raise or execute; `test_classification_never_executes_payload` leaves no file. **No path where payload content influences control flow beyond classification**: the census counts are local to `harvest_category`, feed only `final_payload` (schema_json) and the manifest entry, and were shown not to reach any status/dedup/freshness/eligibility branch (§E6). The one broad `except Exception` (l.2900, `str()` coercion) is totality-only and dead in practice for str/list payloads; documented.

### 4.2 Informational-only discipline — **HOLDS BY CONSTRUCTION, not just by probe**
No record field added (field set + surface-sha pinned); the dedup key is target-only; the census is stranded in schema_json/manifest and its only consumer (`_category_manifest_entries`) surfaces it sparsely; `needs_harvest` never parses schema_json; `SCHEMA_VERSION` stays 11; and the key is rewritten each scan (a later zero-normalize scan drops it — my `probe2`, no stale carry). Nothing behavioral rides the "informational" signal.

### 4.3 Classifier honesty — **HONEST**
The docstring's heuristic claims match behaviour clause-for-clause: markers are structural AST facts (io values carrying code text stay io_pairs); `io_pairs` "says nothing about executability"; `executable_code` means "LOOKS like runnable Python carrying a test marker — whether it imports/runs/passes is UNKNOWN until stage B"; non-str coercion and the blank-element-vs-`normalize_row` distinction are stated. Totality and determinism confirmed independently. **Could it mislead the CA's `min_test_pass_rate` evidence?** No: `executable_code` is the only class that could be mistaken for "tests exist", and the corpus carries **0** of them; `io_pairs` (371 python) is honestly not an executable test. The docstring pre-empts the only misleading reading.

### 4.4 Precedent coherence — **COHERENT**
TRUNCATED wording carried in spirit; `duplicate_of_provider` explicit-zero idiom reproduced (census keeps explicit zeros where the tally filters `> 0` — a deliberate, documented divergence); `rows_scanned`/truncated last-scan semantics reproduced (sibling `pop`+sparse write); r9 manifest key-list pin extended at its fixed end position with a travelling precedent comment (l.505-508). The census sits cleanly in the established schema_json/manifest extension surfaces.

### 4.5 Test adequacy — **ADEQUATE; precedence is pinned despite M1's equivalence**
The io/code precedence *inversion* is not a detectable mutant (I independently reproduce the equivalence: over the real corpus **0 elements are both an io-dict and marker-bearing**, and the same holds over the shipped suite's fixtures). This is a *correct* green, not a coverage hole: the load-bearing behaviour — "marker text embedded in io values does NOT demote a payload from `io_pairs`" — is pinned by `test_precedence_conflicts` (`embedded` case), and the other two E8-named conflicts (mixed io+code → executable_code; mixed dict+unparseable → other) are pinned. The base-passing guards (`test_module_has_no_execution_surface`, `test_census_key_absent_when_no_record_normalized`, `test_record_surface_sha_invariance_and_field_set`) are non-vacuous — QAQC's M3/M4/M5 mutations fail each one.

### 4.6 Coherence for stage B — **CLEAN; nothing pre-judges the executor**
The census is a pure measurement (payload-class tally) that the CA cannot yet read as a pass-rate; it does not build, invoke, sandbox, or time anything. The `executable_code` class is defined structurally (FunctionDef/Assert/import) precisely so stage B can own the *execution* semantics. The `async-marker` gap and the trailing-newline id liability remain B's design inputs (both recorded, neither cornered by A). Rule (c) is not pre-decided: the census doesn't assert `min_test_pass_rate` in any direction.

---

## 5. Findings

### [material]
None. No execution path reachable from harvested content; no behavioral change smuggled through the informational signal; no false canonical sentence; no weakened test; no load-bearing test gap.

### [observation]

1. **Stale-drop transition is correct but not pinned in the shipped suite.** `test_census_rewritten_each_scan_not_accumulated` (l.509-537) pins "counts replaced when the next scan normalizes ≥1 absent record", but not "the key DROPS when a later scan normalizes ZERO records". I executed that transition (`audit_probe2_staleness.py`): a zero-normalize second scan (HARVESTED_EMPTY, `rows_scanned=2`) removes the key from schema_json and manifest — behaviour is correct, but QAQC's "third scan drops the key" claim (qa report §4.1/item3) is verified out-of-band, not by the shipped suite. Non-blocking (the sparse-absence behaviour *is* pinned for a fresh scan); a one-line addition would close it. — *owner: future task (carry to the next census touch) or QAQC-adjudicated as acceptable.*

2. **Manifest comment wording looser than behaviour.** `gemma_dataset_harvester.py:9301-9303` says "a corrupt or foreign payload degrades to an absent flag." Actual (my `probe3`): a non-dict payload → absent; an invalid member (bool/negative/str/float) → dropped, remaining members survive (partial dict); a foreign-key dict → surfaced **verbatim** (`{"weird": 7}`). Byte-for-byte the same as the pre-existing `duplicate_of_provider` idiom whose comment (l.9287-9288) uses the identical wording, and the key is popped on write (l.8733) so a map-supplied/legacy key cannot reach a fresh recording — practically unreachable and informational-only. Optional tightening to "no manifest failure; invalid members dropped; a non-dict payload degrades to absent." — *owner: architect (wording) / future task.*

3. **Coder-report imprecisions (no behavioural consequence).** (a) §4.3 says the E10 grep yields "10 hits" — actual **11** (9 `re.compile` + 1 `ast.literal_eval` + 1 prose comment); substantive claim true. (b) `FORCED_PINS` cites the r9 key-list pin at ":509" — the actual line is **512** (comment at 505-508); I confirmed `tests/test_remediation_r9.py:512`. (c) `FORCED_PINS` line numbers for `test_defer_source.py:30`, `exclusion_durability.py:563`, `request_tombstone.py:31/:176` are correct. — *owner: coder (report hygiene; no code change).*

4. **r16 version map still ends at `live14`** (l.1072-1086) — TOMB-1 and EXEC-1A absent. Carried TOMB-1 completeness suggestion, untouched per §4 ("genuine history prose stays"). Non-blocking; a natural close at the next bump. — *owner: architect / future task.*

5. **Checkout `harvester_state.db` is at `user_version = 8`** (read-only observation). The schema-bump claim is verified against a *fresh* DB (11). This old on-disk DB is the operator's real state at an older schema, irrelevant to the ex1a no-bump pin (that pin is about `SCHEMA_VERSION` staying 11, which it does). Noted so a future reader does not mistake the 8 for a regression of this task. — *owner: n/a (operator state).*

### Carried flags ruled (handoff §3 item 5)

- **Manifest "degrades to an absent flag" wording** → **observation #2** above; precedent-carried, non-blocking.
- **Coder-report imprecisions (grep 10 vs 11; r9 line 509 vs 512)** → **observation #3**; the substantive claims are true.
- **r16 version-map completeness (TOMB-1 carry)** → **observation #4**; non-blocking, §4-fenced as history.
- **`AsyncFunctionDef` not a marker** → confirms the E1 literal reading; my `audit_probe` shows `async def test_z()` alone → `other` (correct per E1), while `async def test_z(): assert …` → `executable_code` (Assert child). Adjudication stands; carried to stage B.
- **Census absent on `LOAD_ERROR(phase=scan)`** → confirmed structurally: the scan-error path writes `phase/error_detail` and never reaches the census block (completed-scan-only, TRUNCATED/probe_error precedent). Adjudication stands.
- **Catch superset (ValueError/SyntaxError + RecursionError/MemoryError/TypeError)** → mandatory for totality; documented; every observed hostile failure lands inside it.

### Architect adjudications — concur, with independent evidence

- **Tombstone fence-conflict ACCEPTED** — E7's bump forces the three `0.9.0-tomb1` literals (l.31/:176/:178); E7+E9 are otherwise jointly unsatisfiable; all three are bare literal/prose substitutions; the file's 33 tests pass and its tombstone semantics are untouched. Concur.
- **Architect-basis correction** — my independent real-corpus census (`audit_probe4`, 27,373 records) reproduces QAQC exactly: python `absent 12385 / io_pairs 371 / 0 / 0 / 0`; physics `absent 3978 / io_pairs 0 / 0 / spec 96 / other 6`; biology/chemistry/electrical all absent; **0 elements both io-dict and marker-bearing**. The architect's "24 physics io_pairs" was a substring heuristic; the shipped classifier's 0 is correct.
- **Issuer mutation nit** — I independently reproduce the M1 equivalence (0 io&marker-both over the corpus); the "invert io/code precedence" mutant is genuinely equivalent. QAQC's use of M2-M5 is appropriate.

---

## 6. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1A — test-payload classifier + informational census (stage D)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: d39612a
HEAD_AT_RETURN: ab6510c
TREE_AT_RETURN: 8 modified, 47 untracked (2 task artefacts + 24 QAQC evidence + 17 audit evidence)
REPORT_PATH: qa_qc/reports/EXEC-1A_iter1_audit.md
BATTERY:
  pytest:           PASS 1042 passed, 1 skipped (run twice: 184.34s / 190.61s)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  scope:            CLEAN (tree_audit 8 declared, untracked all allowed)
  byte-identity:    CLEAN (759 tracked checked, only 8 declared changed vs HEAD)
  eol:              CLEAN (CR=0, all changed/new files + tree_audit 55 text files)
CRITERIA:
  E1  MET — classify_test_payload pure/total/deterministic; 40-case independent reference probe 0 mismatches; 3 E8 conflicts exact; hostile never raises
  E2  MET — classification at normalization time (l.8366-8367, before dedup l.8368); dup + quarantined counted (census 7 == rows_scanned != records_saved 5)
  E3  MET — sparse key (l.8733 pop + 8734 guard + 8755 write), all five keys with explicit zeros, absent when 0 normalized, SCHEMA_VERSION stays 11 (fresh DB user_version 11)
  E4  MET — manifest l.9307-9317, fixed end position after 12 stable keys, present exactly when schema_json carries it; coercion robust (probe3)
  E5  MET — diff +255/-2 touches no record writer; field set + surface-sha + target-only dedup key pinned; staging bytes clean
  E6  MET — taxonomy 11 / SCHEMA_VERSION 11; needs_harvest reads no schema_json; 14 census symbols all init/count/write/surface; identical decisions across payload classes
  E7  MET — HARVESTER_VERSION 0.9.0-exec1a (l.920); 11 forced pins minimal (literal/prose + r9 key-list at l.512); git grep leaves only module:900 history
  E8  MET — 19 tests, ids match, no skip/xfail; every E8 area covered; precedence pinned by the embedded-marker conflict
  E9  MET — 1042/1 twice, pyflakes 0, sentinel 0/13 exit 0, tree_audit PASS, CR=0
  E10 MET — no exec/eval/compile/subprocess; ast.literal_eval/ast.parse only; AST + would-write tests; strict scan 0 blocking sites
FINDINGS:
  1. [observation] qa_qc/reports/EXEC-1A_iter1_qa.md / tests/test_exec1a_payload_census.py:509 — the "later zero-normalize scan drops the key" transition is correct (audit_probe2) but not pinned in the shipped suite; QAQC verified it out-of-band
  2. [observation] gemma_dataset_harvester.py:9301-9303 — manifest comment "degrades to an absent flag" is looser than behaviour (foreign-key dict surfaces verbatim; invalid members dropped); precedent-carried, unreachable in practice
  3. [observation] qa_qc/reports/EXEC-1A_iter1_coder.md:123,279 — E10 grep count 10 vs actual 11; r9 pin cited :509 vs actual :512; substantive claims true
  4. [observation] tests/test_remediation_r16.py:1072-1086 — version map still ends at live14; carried TOMB-1 completeness, untouched per §4
  5. [observation] harvester_state.db — checkout DB at user_version 8 (operator state, read-only); irrelevant to the ex1a no-bump pin on a fresh DB
REQUIRED-CHANGES:   # none — VERDICT is APPROVE
SUGGESTIONS:
  - Add one assertion that a second scan normalizing ZERO records drops test_payload_census from schema_json and manifest (close observation #1) — owner: future task (next census touch)
  - Tighten the manifest comment at l.9301-9303 to match observed coercion (observation #2) — owner: architect (wording)
  - Close the r16 version map (live14 -> current) at the next bump (observation #4) — owner: architect / future task
  - Carry the async-marker gap and the trailing-newline id liability to the stage-B design (already recorded) — owner: architect
UNVERIFIED:
  - A LIVE network harvest producing the census in the operator's own corpus — ASSERTED (no network run; corpus census is read-only over existing train.jsonl, which I independently reproduced)
  - The CA repo's citation of the census as rule-(c) evidence — ASSERTED (CA repo read-only, never opened)
VERDICT: APPROVE
=== END RETURN ===
```
