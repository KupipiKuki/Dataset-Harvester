# Coder Handoff — `EXEC-1A` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `d39612a`
> **Working tree at issue:** CLEAN
> **Baseline at issue:** 1023 passed / 1 skipped (TOMB-1 gate, `46a9a53`; diff since = docs only)
> **Program:** owner decision 2026-12-12 — EXEC-1 runs D → B → C. This is stage A
> (classification/measurement, ZERO execution). Stage B (executor) issues only
> after A closes; do not build any execution surface here.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the test-payload
classifier and the per-dataset informational census. You do not verify your own
work — an independent QAQC pass follows.

Rules:

- Read this handoff in full before editing.
- Scope discipline: change only what the task requires. No drive-by refactors.
- **ZERO execution of harvested content**: no `subprocess`, no `exec`/`eval`,
  no `compile`, no import of harvested code. `ast.parse` and `ast.literal_eval`
  ONLY (both static/safe). This is the task's defining safety fence.
- Do not weaken, delete, or skip existing tests or probe assertions — EXCEPT
  the forced pins pre-approved in §4.
- No new dependencies. No config-surface changes. No new record fields.
- Do not commit. Leave the tree dirty. UTF-8/LF (CR = 0) everywhere.
- Never write to the checkout's `harvested_datasets/` or `harvester_state.db`;
  tests use tmp paths only.

---

## 2. Objective

**Measured basis (architect census, full train views, 2026-12-11):** 98.3% of
the corpus carries `unit_tests == []`; 395 records carry stringified I/O-pair
dicts; 78 carry JSON specs; ZERO carry executable pytest-style code. The CA's
`min_test_pass_rate` criterion needs honest evidence about what payloads exist
before any executor is built (stage B). EXEC-1A ships that measurement surface.

**Acceptance criteria (verbatim — every one needs named evidence):**

> **E1.** New pure function `classify_test_payload(unit_tests: List[str]) -> str`
> in the module, stdlib-only, deterministic, total (never raises on any input).
> Classification precedence, exactly:
> 1. `"absent"` — the list is empty (or None coerced to empty).
> 2. `"io_pairs"` — EVERY element, stripped, `ast.literal_eval`s to a dict
>    containing both `"input"` and `"output"` keys.
> 3. `"executable_code"` — ANY element `ast.parse`s as Python AND contains a
>    test marker: a FunctionDef whose name starts with `test_`, an Assert
>    node, or an Import/ImportFrom of `unittest` or `pytest`.
> 4. `"spec"` — EVERY element `ast.literal_eval`s to a dict or list (but not
>    all io_pairs).
> 5. `"other"` — everything else.
> `literal_eval`/`parse` failures on an element are caught per-element
> (ValueError/SyntaxError) and simply fail that element's test; the function
> never propagates an exception. Document the precedence and the heuristic
> nature of the markers in the docstring.
>
> **E2.** Per-dataset census in the harvest row loop: every record
> `normalize_row` produces for the dataset during the scan is classified once
> and counted, REGARDLESS of dedup/admission outcome (the census describes the
> scanned source payload, like `rows_scanned`). Counts accumulate per dataset
> across the scan.
>
> **E3.** The census rides the per-dataset `schema_json` payload as the sparse
> key `test_payload_census`: present ONLY when the dataset produced ≥1
> normalized record this scan; its value is a dict with ALL FIVE keys
> (`absent`, `io_pairs`, `executable_code`, `spec`, `other`) including explicit
> zeros (the `duplicate_of_provider` explicit-zero idiom). The TRUNCATED
> precedent governs: INFORMATIONAL ONLY — no 12th status, no re-eligibility
> change, no schema-version bump (SCHEMA_VERSION stays 11), with the explicit
> comment wording the precedent uses.
>
> **E4.** The manifest's per-dataset entry surfaces `test_payload_census`
> sparsely (present only when the schema_json key is present), the
> `duplicate_of_provider` surfacing precedent.
>
> **E5.** **No record changes:** no new record fields anywhere; the export
> surface identity (`_record_surface_sha`, every field) of any given record is
> byte-identical before/after this task; the dedup content key is untouched;
> staging/quarantine/compaction record bytes unchanged for identical inputs.
>
> **E6.** The frozen 11-status taxonomy gains nothing; `needs_harvest` /
> re-eligibility semantics unchanged; the census never routes a record
> (admission/quarantine decisions are byte-identical in behavior for identical
> inputs).
>
> **E7.** `HARVESTER_VERSION` bumps to `"0.9.0-exec1a"` (observable behavior:
> the new schema_json/manifest signal). Forced pins updated per §4 — minimal
> literal/set substitutions only, every one listed.
>
> **E8.** New regression suite `tests/test_exec1a_payload_census.py` covering
> at minimum: the classifier's five classes incl. precedence conflicts (a
> payload that is both all-io_pairs AND contains code markers → io_pairs wins;
> mixed io+code → executable_code; mixed dict+unparseable → other), real
> corpus shapes (the Codeforces-style `"{'input': 'ApPLe', 'output': 'ApPLe'}"`
> repr dicts; the physics JSON tolerance spec; a `def test_x(): assert ...`
> string; a pytest import string), malformed/hostile strings (never raises:
> huge nesting, null bytes, non-str elements coerced per the List[str]
> contract), empty/None; an end-to-end fake harvest asserting the schema_json
> key + counts and the manifest surfacing; the sparse idiom (no records → no
> key); the explicit-zero dict; E5's surface-sha invariance (a record's
> `_record_surface_sha` identical with the census present); E6's no-routing
> pin; falsification at the base (symbols absent → right-reason failures).
>
> **E9.** Battery: full suite green — **1023 prior tests unweakened** (only §4
> forced pins may differ) plus the new suite (exact counts reported); pyflakes
> exit 0 on module + tests + probe; sentinel 0/13 exit 0; default probes 0/13
> exit 1 (per-line judgement, not a gate); `--help` exit 0;
> `qa_qc/tree_audit.py` scope/byte-identity/EOL PASS; CR = 0 in every
> new/modified file.
>
> **E10.** ZERO execution proof: `git grep -n "subprocess\|exec(\|eval(\|compile("
> gemma_dataset_harvester.py` shows no new execution surface (the only compile
> hits remain `re.compile`; `ast.literal_eval`/`ast.parse` are the sole new
> parsing calls); a test pins that the classifier never executes (e.g. a
> payload string that would write a file if executed — assert the file does
> not exist after classification).

---

## 3. Binding context

- The TRUNCATED precedent (module ~8503-8528): sparse schema_json flag,
  "INFORMATIONAL ONLY — deliberately NOT a 12th status", no schema bump,
  schema_json is the established per-dataset extension surface. Follow its
  comment discipline verbatim in spirit.
- The `duplicate_of_provider` precedent (KAGGLE-3): per-dataset schema_json
  payload always present with explicit zeros, surfaced sparsely on the
  manifest entry. The census follows the same shape.
- `rows_scanned`/`truncated` semantics (R-12): describe the LAST scan. The
  census does the same — it is rewritten each scan, not accumulated across runs.
- The row loop: `normalize_row` output → dedup lookups → freshness → claim.
  Classify at normalization time (before dedup decisions) so the census
  describes the source payload, not the admitted subset.
- `_record_surface_sha` includes EVERY record field — this is why E5 forbids
  new record fields: a new field would change every record's export identity
  and disturb re-recording semantics. The census lives ONLY in
  schema_json/manifest.
- The CA contract (read-only context: `C:\Git\Corpus Architect\docs\HARVEST_HANDOFF.md`
  §4.1 rule (c)): until an executed-test verifier exists, `min_test_pass_rate`
  is reported unsatisfied with evidence. The census is the evidence detail the
  CA will cite; do NOT modify the CA repo.
- Version pins: grep exhaustively (`git grep -n "0.9.0-tomb1\|SCHEMA_VERSION" tests/`);
  the HANDOFF-1/TOMB-1 lesson applies — the carve-out below is broad and
  enumerated, not "all tests byte-identical".

---

## 4. Expected file set / forced-pin carve-out

- Modified: `gemma_dataset_harvester.py`.
- New: `tests/test_exec1a_payload_census.py`,
  `qa_qc/reports/EXEC-1A_iter1_coder.md` (your report).
- **Forced-pin carve-out (pre-approved, minimal substitutions ONLY):** any
  test pinning `HARVESTER_VERSION == "0.9.0-tomb1"` → `"0.9.0-exec1a"`, and any
  test pinning EXACT schema_json payload keys / manifest entry keys / version
  maps whose exactness the new sparse key or bump forces. Known version-pin
  files from TOMB-1: test_remediation_r6.py, test_remediation_r16.py,
  test_duplicate_report.py, test_defer_source.py, test_exclusion_durability.py
  (grep for the current literals). Present-tense prose that travels with a
  forced pin moves with it (the TOMB-1 F1 lesson); genuine history prose
  (r16 version map, introduction tags, migration-step prose) stays. List EVERY
  touched pin (file:line, old → new) in your report. No other existing-test
  edit is permitted. If a pin's exactness is NOT forced by this task, do not
  touch it — flag it instead.
- Fenced byte-identical: `qa_qc/probe_findings.py`, `categories.yaml`,
  `configs/`, `README.md` (no CLI surface change — the census is automatic),
  `qa_qc/cycle_log.md`, `.github/`, `pyproject.toml`, `requirements.txt`,
  `tests/test_request_tombstone.py`, the CA repo (read-only).

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
python qa_qc/tree_audit.py --expect "<declared modified>" --allow-untracked "<new test, report>"
git status --porcelain
git diff --stat d39612a
```

Plus: falsification — `git worktree add ..\exec1a-base d39612a`, copy the new
test file there, run, confirm right-reason failures (never `git stash`);
remove the worktree. EOL byte scan (CR = 0). The E10 execution-surface grep.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/EXEC-1A_iter1_coder.md`; end it and
your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: EXEC-1A — test-payload classifier + informational census (stage D)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: d39612a
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1A_iter1_coder.md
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
FILES_CHANGED:
  - <path> — <what changed>
FORCED_PINS:
  - <file:line> — <old> -> <new>   (every one)
TESTS_ADDED: <n>  # tests/test_exec1a_payload_census.py:<ids>
APPROACH:
  <3-6 sentences: design -> surface mapping>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only; `NOT RUN` needs a reason; BLOCKED/NEEDS-DECISION must say
what decision is required.

---

## 7. Definition of done

- Every criterion E1–E10 met with named evidence; the classifier is total and
  static; the census is informational-only with the export surface untouched.
- Battery green and unchanged apart from the new suite and forced pins.
- Falsification proven at the base; zero execution surface; CR = 0.
