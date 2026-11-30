# TEST-1 — iteration 1 — QA/QC verification report

Repo: `O:\Data\Programming\Github\Dataset Harvester` (branch `main`, HEAD `6da1d14`)
Task: **TEST-1** (post-closure, TEST-ONLY) — pin `qa_qc/probe_findings.py`'s inverted exit
semantics in pytest (durable ruling D4 optional → owner decision D-10 adopted).
Verifier: QA/QC subagent (independent model family). Date: 2026-11-30.
Change-set claimed: `tests/test_remediation_test1.py` (new) + `qa_qc/reports/TEST-1_iter1_coder.md` (new).
**No source or test file was modified by this verification.** All scratch harnesses were written
outside the repo (`%TEMP%\opencode\…`).

---

## 1. Mandatory battery — commands, exit codes, trimmed output

| # | Command (cwd = repo root unless noted) | Exit | Observed (trimmed) | Verdict |
|---|---|---|---|---|
| 1 | `python -m pytest tests -q` | 0 | `641 passed, 1 skipped in 69.66s` | PASS |
| 1b | `python -m pytest tests -q --ignore=tests/test_remediation_test1.py` (baseline) | 0 | `637 passed, 1 skipped in 67.71s` | PASS — exactly +4 vs baseline; no existing test removed/weakened |
| 2 | `python -m pytest tests/test_remediation_test1.py -v` | 0 | `4 passed in 4.98s` — `test_default_mode_exits_one_after_all_fixes PASSED`, `test_sentinel_exits_zero PASSED`, `test_sentinel_inverts_the_default_exit PASSED`, `test_sentinel_output_states_the_inverted_contract PASSED` | PASS |
| 3 | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | 0 | (no output) | PASS — zero findings |
| 4 | `python qa_qc/probe_findings.py` | **1** | 13 × `[INFO] …` lines, `PROBES COMPLETE: 0/13 suspected defects confirmed.`, `DEFAULT_EXIT=1` | PASS (expected inverted default exit) |
| 5 | `python qa_qc/probe_findings.py --expect-fixed` | **0** | `PROBES COMPLETE: 0/13 suspected defects confirmed.`, `SENTINEL: all probes fixed (0 confirmed) - exit 0`, `SENTINEL_EXIT=0` | PASS |
| 6 | tree audit (see §1.1) | 1 | residual names **only** `COMPLETION_SUBPLAN.md` | PASS w/ environmental residual (see §5) |

Battery-4 stdout (13 INFO lines, abridged — one line per probe; P5 emits 3 statuses):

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

### 1.1 Tree audit (mandated invocation)

```
> python qa_qc/tree_audit.py --expect "" --allow-untracked "tests/test_remediation_test1.py,.github/,pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
```

*Environmental note:* PowerShell drops the empty-string argument, so `--expect ""` reached argparse as a
missing value (`error: argument --expect: expected one argument`, exit 2). The equivalent `--expect=`
(empty list) was used; the audit logic is identical (`split_list("") == []`).

```
=== TREE AUDIT ===
repo: O:\Data\Programming\Github\Dataset Harvester

[1] SCOPE
  tracked modified : 1 (expected 0)
    UNEXPECTED COMPLETION_SUBPLAN.md
  untracked        : 2 (all allowed)
  untracked: PASS

[2] BYTE-IDENTITY (content identity vs HEAD)
    MISMATCH COMPLETION_SUBPLAN.md: content differs from HEAD

[3] EOL (CR = 0 in every modified/untracked text file)
  checked 3 text file(s), 0 binary skipped
  eol: PASS

=== VERDICT ===
  FAIL scope: modified file(s) outside --expect: COMPLETION_SUBPLAN.md
  FAIL byte-identity: change outside --expect: COMPLETION_SUBPLAN.md
TREE AUDIT: FAIL          (exit 1)
```

**Exact residual lines: `UNEXPECTED COMPLETION_SUBPLAN.md` and
`MISMATCH COMPLETION_SUBPLAN.md: content differs from HEAD` — and nothing else.**
Per the task instruction this file is the parent orchestrator's intentional dirty state, not a coder
violation (adjudicated in §5). The two untracked files are exactly
`tests/test_remediation_test1.py` and `qa_qc/reports/TEST-1_iter1_coder.md`, both inside the allowed
prefixes (`untracked: PASS`); `eol: PASS` (CR = 0 in all three text files).

---

## 2. Acceptance-criteria audit (each criterion verified directly)

| Criterion | Verdict | Evidence |
|---|---|---|
| **C1** default mode returns 1; stdout contains `PROBES COMPLETE: 0/13 suspected defects confirmed.`; 13 `[INFO]` lines | **MET** | Battery 4: exit `1`, summary line present, exactly 13 `[INFO]` lines. Test `test_default_mode_exits_one_after_all_fixes` (tests/test_remediation_test1.py:112-123) asserts `default_run.returncode == 1`, `DEFAULT_SUMMARY_LINE in default_run.stdout` (literal `PROBES COMPLETE: 0/13 suspected defects confirmed.`), `len(info_lines()) == 13`, plus the stricter `"[BUG-CONFIRMED]" not in stdout`. |
| **C2** `--expect-fixed` returns 0; stdout contains `SENTINEL: all probes fixed (0 confirmed) - exit 0` | **MET** | Battery 5: exit `0` + exact sentinel line. Test `test_sentinel_exits_zero` (:126-134) asserts `sentinel_run.returncode == 0` and `SENTINEL_OK_LINE in sentinel_run.stdout` (literal `SENTINEL: all probes fixed (0 confirmed) - exit 0`). |
| **C3** the two codes differ (`default == 1`, `sentinel == 0`); a refactor making both 0 or both 1 fails | **MET** | Test `test_sentinel_inverts_the_default_exit` (:137-145) asserts `default_run.returncode == 1`, `sentinel_run.returncode == 0` **and** `default_run.returncode != sentinel_run.returncode`. Falsified empirically for both-0 and both-1 (mutation cases A/B/C in §3): the test FAILS in every equal-code scenario. |
| **C4** sentinel output names the inverted contract ("all probes fixed", "0 confirmed") | **MET** | Test `test_sentinel_output_states_the_inverted_contract` (:148-155) asserts `"SENTINEL:" in out`, `"all probes fixed" in out`, `"0 confirmed" in out` — semantic components, not one brittle literal. Falsified by mutation case D (wording mutated → test FAILS). |
| **Hermeticity** — no network; cwd-independent; no timing assertions | **MET** | (a) *Network*: probe re-run with `socket.socket.connect/connect_ex`, `socket.create_connection`, `socket.getaddrinfo` hard-blocked → both modes completed normally (`MODE ['<default>'] -> exit 1`, `MODE ['--expect-fixed'] -> exit 0`, `NO NETWORK USED`). The test file imports only `subprocess`, `sys`, `pathlib`, `typing`, `pytest` — no network libs. (b) *cwd*: `cd $env:TEMP; python -m pytest "O:\…\tests\test_remediation_test1.py" -v` → `4 passed` (script path resolved from `Path(__file__).resolve().parents[1]`, and the probe self-anchors its repo the same way, probe_findings.py:32). (c) *Timing*: grep of the test file finds only `timeout=PROBE_TIMEOUT_SECONDS` (a hang ceiling, 180 s) — no elapsed-time / duration / sleep / perf_counter assertion. |

**Extra robustness check (CI "auditor-importable" leg, not required but load-bearing):** CI runs a second
leg with `PYTHONPATH=stub-site` (R-15 stub package). Reproduced locally: with the stub on `PYTHONPATH`,
`HAS_FRESHNESS_AUDITOR = True`, the probe still prints `PROBES COMPLETE: 0/13 suspected defects confirmed.`
(default exit 1, sentinel exit 0) and the new test still reports `4 passed`. The pin does not depend on
the built-in freshness world.

---

## 3. Adversarial / non-vacuity evidence

Harness: `%TEMP%\opencode\test1_falsify.py` (outside the repo). It imports the **real** test module
`tests/test_remediation_test1.py`, repoints its module-global `PROBE_SCRIPT` at **mutated copies** of
`qa_qc/probe_findings.py` in a temp dir (repo probe untouched), and executes the **same four test
functions** the pytest suite runs. A case with the unmutated probe proves the harness is faithful.

| Case | Mutation applied to the temp copy | Observed codes | `default_mode` | `sentinel_zero` | `inverts` | `states_contract` |
|---|---|---|---|---|---|---|
| 0 | none (real repo probe) | default 1 / sentinel 0 | PASS | PASS | PASS | PASS |
| **A** | default mode always `sys.exit(0)` (inverted exit) | 0 / 0 | **FAIL** | PASS | **FAIL** | PASS |
| **B** | sentinel always `sys.exit(1)` | 1 / 1 | PASS | **FAIL** | **FAIL** | PASS |
| **C** | **both** modes `sys.exit(0)` (codes equal) | 0 / 0 | **FAIL** | PASS | **FAIL** | PASS |
| **D** | sentinel wording → `"probe status ok - exit 0"` (codes intact) | 1 / 0 | PASS | **FAIL** | PASS | **FAIL** |
| **E** | `PROBE_SCRIPT` → missing file | 2 / 2 | **FAIL** | **FAIL** | **FAIL** | **FAIL** |

Raw excerpt (case A):

```
=== CASE: A: default mode mutated to exit 0 ===
    observed: default rc=0, sentinel rc=0
      test_default_mode_exits_one_after_all_fixes: FAIL -> default-mode probe exit 0 (stdout:)
      test_sentinel_exits_zero: PASS
      test_sentinel_inverts_the_default_exit: FAIL -> <bare assert: no message>
      test_sentinel_output_states_the_inverted_contract: PASS
```

Conclusions:
* **C1 non-vacuous** — inverting the default exit to 0 fails `test_default_mode_exits_one_after_all_fixes` (case A).
* **C2 non-vacuous** — neutering the sentinel to exit 1 fails `test_sentinel_exits_zero` (case B).
* **C3 non-vacuous** — every "codes agree" scenario (both 0 → case C, both 1 → case B) fails
  `test_sentinel_inverts_the_default_exit`; the relation assert is not satisfied by a coincidental pass.
* **C4 non-vacuous** — re-wording the sentinel line while keeping the exit codes correct fails
  `test_sentinel_output_states_the_inverted_contract` (case D).
* **No vacuous pass if the probe were missing** — case E: a missing script makes the child interpreter
  exit 2, so *all four* tests fail (stderr `can't open file`). The path resolution points at the real
  file (`Path(__file__).resolve().parents[1] / "qa_qc" / "probe_findings.py"`), and a wrong/absent path
  is a loud failure, never a skip or a pass.
* **Real subprocess, not a monkeypatched exit code** — `_run_probe` uses
  `subprocess.run([sys.executable, str(PROBE_SCRIPT), *args], capture_output=True, encoding="utf-8",
  errors="replace", timeout=180, check=False)`; the asserted value is the child process's real
  `sys.exit` status. `check=False` is required here (a nonzero default-mode exit is the expected state),
  and the exit code is the assertion target — not swallowed.

---

## 4. Scope check

```
> git status --porcelain=v1
 M COMPLETION_SUBPLAN.md
?? qa_qc/reports/TEST-1_iter1_coder.md
?? tests/test_remediation_test1.py

> git diff --name-only
COMPLETION_SUBPLAN.md

> git diff --exit-code -- gemma_dataset_harvester.py qa_qc/probe_findings.py      -> exit 0 (no diff)
> git hash-object gemma_dataset_harvester.py  = 6bc1b455e9c1e4fd97d687ba117d748be52a33f9
> git rev-parse HEAD:gemma_dataset_harvester.py = 6bc1b455e9c1e4fd97d687ba117d748be52a33f9   (identical)
> git hash-object qa_qc/probe_findings.py      = f64d650a5142ed5e7071abd69cd251aad2562b0c
> git rev-parse HEAD:qa_qc/probe_findings.py  = f64d650a5142ed5e7071abd69cd251aad2562b0c   (identical)
```

* **Production code byte-identical to HEAD** — `gemma_dataset_harvester.py` and `qa_qc/probe_findings.py`
  hash-match their HEAD blobs (and `qa_qc/probe_findings.py`'s mtime is still 2026-11-28, untouched).
  (`gemma_dataset_harvester.py`'s mtime moved to 2026-11-30 04:12Z — the orchestrator's HYG-1
  CRLF→LF renormalization — but its content is bit-for-bit HEAD, i.e. no coder change.)
* **No existing test weakened**: no tracked test file is modified (`git diff --name-only` → only
  `COMPLETION_SUBPLAN.md`); the suite count moved 637 → 641 = +4 = exactly the new file's 4 tests.
* **Change-set = claimed change-set**: exactly two untracked files, both inside the audit's allowed
  prefixes. Nothing staged, nothing committed.
* No stray artifacts were produced by the runs (git status unchanged after the full battery, the
  mutation harness and the net-guard harness).

---

## 5. D1 / D2 adjudication (coder's declared deviations)

**D1 — mandated tree-audit `--expect` list is stale boilerplate.** Upheld (and moot in this iteration).
The list named `gemma_dataset_harvester.py`, `tests/test_remediation_r6.py`, `tests/test_remediation_r16.py`,
`tests/test_remediation_r9.py` as expected-modified; all four are committed at HEAD and are
content-identical to HEAD (`git diff --exit-code --stat HEAD -- <those four>` → exit 0). A TEST-ONLY task
legitimately modifies **no** tracked file, so the honest `--expect` set is empty. QA ran the mandated
command with the empty `--expect` (PowerShell empty-arg caveat in §1.1) and the only residual is the
orchestrator's file. D1 is therefore **not a coder violation** — it is the task template lagging the
change-set, exactly as the coder reported.

**D2 — `COMPLETION_SUBPLAN.md` is dirty from the parent orchestrator.** Upheld; environmental, per the
task instruction. Evidence: the diff is a single orchestrator journal entry ("2026-11-30 — HYG-1 done;
LIVE-4 evidence artifacts committed; **TEST-1** in progress: pin `qa_qc/probe_findings.py`'s default exit 1
and `--expect-fixed` exit 0 in a subprocess test"), and the file's mtime (04:16:14Z) **precedes** the new
test file's creation (04:18:01Z) and the coder report (04:23:16Z) — consistent with the parent session's
pre-existing live-plan state, not with a coder edit. The coder's fences forbade touching it. **Not
charged against the coder.**

---

## 6. Spot-check quality of the new code

Read in full (`tests/test_remediation_test1.py`, 155 lines):

* **Root cause addressed, not symptom-masked.** There is no product-code defect here; the hazard was an
  *unpinned process contract* (the sentinel's inverted exit semantics lived only in a docstring and in
  CI's invocation). The fix converts that contract into four executable pins. Nothing is special-cased
  for a probe input, no exception is swallowed, no public behavior changed (no production file touched).
* **Real out-of-process observation.** `subprocess.run([sys.executable, …], check=False)`; the exit code
  is the child's real `sys.exit` value; `check=False` is deliberate and documented in the docstring
  (a nonzero default-mode exit is the *expected* state). `timeout=180` fails loudly on a hang instead of
  hanging the suite.
* **No weakened/deleted assertions.** New file only; no existing test touched. The new asserts are
  strictly *stronger* than the criteria where it costs nothing (e.g. `"[BUG-CONFIRMED]" not in stdout`
  on both modes).
* **Two module-scoped fixtures** run the probe exactly once per mode (2 subprocess launches, ~4.4 s) and
  share the result across the 4 tests — no duplicated ~2.4 s runs, no flakiness from repetition.
* **Independence of the two modes.** `default_run` and `sentinel_run` are separate fixtures, so C3's
  relation is computed from two independent observations, not one reused result.
* **Fragility, accepted by design (documented in the coder's NOTES/RISKS).** The pins hardcode
  `0/13`, `PROBE_COUNT = 13` and the exact sentinel literal; a legitimate future change to the probe
  count or wording must update the pin in the same change. That friction is the stated intent of D-10
  (silent drift was the hazard) — it is a conscious trade-off, not a defect.
* **Docstring accuracy.** The module docstring's description of both exit contracts matches the probe's
  own docstring and the observed behavior (default 1 / sentinel 0 post-remediation) — verified against
  probe_findings.py:10-21 and :249-261 and against batteries 4/5.
* **Ruling provenance verified.** Durable ruling D4 is recorded in `qa_qc/cycle_log.md:253` ("no unit
  test pins the sentinel's inverted exit semantics; accepted for R-16 because CI and this battery execute
  `--expect-fixed`. Optional future pin.") and the owner decision D-10 is the `COMPLETION_SUBPLAN.md`
  Wave-4 row "**TEST-1** — subprocess test pinning `--expect-fixed` exit 0 vs default exit 1." The new
  file closes exactly that gap; the CI gate it protects exists (`.github/workflows/ci.yml:73` runs
  `python qa_qc/probe_findings.py --expect-fixed` in every matrix cell, and `:19-20` documents that the
  default mode's exit code must never be the gate).

**Residual risks (non-blocking, for the auditor):** (i) the hardcoded probe count/summary/sentinel
literals require a conscious same-change update if the probe contract ever changes; (ii) the test adds
~4.4 s of subprocess time to every CI matrix cell (3 Python versions × 2 legs); (iii) the pin asserts on
stdout text, so a future change to the probe's *wording* (not semantics) turns the suite red until the
pin is updated — intended friction per D-10.

---

## 7. Verdict

Battery: 6/6 executed, all green for non-environmental reasons (the single tree-audit FAIL residual is
the orchestrator's own dirty journal, explicitly excluded by the task). Criteria C1–C4 + hermeticity:
all met, each verified by direct execution. Non-vacuity: proven by six mutation cases (A–E), each
failing exactly the pin that owns it, including the "probe missing" case → no vacuous pass possible.
Scope: two new files only; production code and the probe are hash-identical to HEAD; no existing test
weakened (637 → 641 = +4). D1/D2 adjudicated as non-coder / environmental.

**VERDICT: PASS**

---

# Iteration 2 (appended 2026-11-30)

The auditor **REJECTED** iteration 1 with one material gap (the "sentinel ignores evidence" class: a
neutered sentinel branch — unconditional `sys.exit(0)`, strings intact, codes still distinct — passed all
four iteration-1 pins while the CI gate went blind) plus one docstring over-claim. The coder applied two
required changes; QA/QC re-verified them **independently**.

Full iteration-2 evidence (battery, mutant replay, owner-map validation, scope): **`qa_qc/reports/TEST-1_iter2_qa.md`**.

* RC1 — new pin `test_sentinel_exits_one_when_a_defect_reconfirms(tmp_path)`: **MET**. Independent replay
  (my own sandbox, the real test function run unmodified): against a neutered probe copy it **fails on
  `assert 0 == 1`** while the probe still prints `[BUG-CONFIRMED] P2b`, 12 × `[INFO]`,
  `PROBES COMPLETE: 1/13 suspected defects confirmed.` and
  `SENTINEL: regression - 1 probe(s) re-confirmed - exit 1`; pytest-level replay → `1 failed, 4 passed`
  (the four iteration-1 pins still pass = the blind spot, now covered by the new pin alone). Against the
  real probe + P2b-reverted module it passes; a module without the P2b target makes it fail **loudly**
  (no vacuous pass). The mutation is hard-asserted (`count(old) == 1`); the probe is the real script, run
  out of process with an absolute path; the module-scoped `sentinel_run` fixture is deliberately unused.
* RC2 — docstring failure-mode map: **MET**. Six further mutants were run against the current test file;
  each class fires exactly the owning pin(s) (M1→C2, M2→C1, M3/M4→C3, M5→C4, M6→new test only,
  M7 constant-0 neuter→new test only). The C3 docstring now claims only the codes-agree class.
  Nit: the lead phrase "exactly one owning test" is loose for the two multi-owner classes (the enumerated
  map itself is accurate).
* Battery: `pytest tests -q` → **642 passed, 1 skipped** (637 baseline + 5; no existing test weakened);
  `pytest tests/test_remediation_test1.py -v` → **5 passed**; pyflakes → 0; probe default exit **1**,
  sentinel exit **0**; tree audit residual = the orchestrator's `COMPLETION_SUBPLAN.md` only
  (`untracked: PASS`, `eol: PASS`) → **no genuine coder-scope issue**.
* Scope: `gemma_dataset_harvester.py` and `qa_qc/probe_findings.py` hash-identical to HEAD; only
  `tests/test_remediation_test1.py` (+ the coder report) changed.

**VERDICT: PASS**
