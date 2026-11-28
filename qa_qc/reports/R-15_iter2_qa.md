# R-15 — QAQC verification report (iteration 2, scoped re-verification of auditor RC1 + RC2)

**Task:** R-15 — Test expansion & harness hardening (P2) · **iteration 2**
**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**HEAD at verification:** `0c3b654` (R-11, audited) · tree DIRTY (coder's iteration-2 changes present)
**Verifier:** QAQC subagent (independent of the coder's model family) — **no source or test file was modified**; every artifact of this iteration lives under `qa_qc/reports/R-15_iter2_*`.
**Scope of this iteration:** the two auditor rejects of iteration 1 — **RC1** (the conftest pin was releasable through the shared `monkeypatch` fixture's `undo()`) and **RC2** (module line 2795 was misclassified as "defensive by construction"; the reachable crash-window branch was untested).

---

## 0. Verdict summary

| # | Gate | Verdict | Evidence |
|---|---|---|---|
| G1 | Full battery (pytest default + stub, coverage, pyflakes, probes ×2, EOL) | **PASS** | §1 |
| G2 | Iteration-2 delta limited to `tests/conftest.py` + `tests/test_remediation_r15.py`; the other four files byte-identical to iteration 1 | **PASS** | §2 |
| G3 | RC1: the pin is un-releasable; the new regression is non-vacuous; fixture shape sound | **PASS** | §3 |
| G4 | RC2: the new test really exercises `:2794-2795`; the four criteria hold; the classification correction is true | **PASS** | §4 |
| G5 | Note 3 arithmetic (`records_saved == 2` vs 1 staged record) reproduced and routed | **FLAG (not an RC2 item)** | §5 |
| G6 | Iteration-1 adversarial suite still green against the new tree | **PASS** | §6 |
| G7 | Scope / fences / no repo artifacts | **PASS** | §7 |

**Overall: PASS.** No FAIL condition from the gate list was met. Six judgment flags (F1–F6) are routed to the auditor in §8.

---

## 1. G1 — Mandatory battery

### 1.1 Full suite, default environment

```
$ python -m pytest tests -v
tests\test_remediation_r9.py::test_category_rows_ordered_scoped_and_shaped PASSED [100%]
======================= 557 passed, 1 skipped in 20.49s =======================
$ python -m pytest tests -q -rs
SKIPPED [1] tests\test_remediation_r15.py:402: could not import 'dataset_freshness_auditor': No module named 'dataset_freshness_auditor'
557 passed, 1 skipped in 19.43s
```

**557 passed + 1 skipped — reconciles with the coder's claim.** The single skip is the
`pytest.importorskip("dataset_freshness_auditor")`-gated test; it is the *only* skip and it is
environmental, not a defect. Iteration 1 was 555 + 1 skip → **+2** (the two new tests), **0 removed**.

### 1.2 Full suite with the auditor package importable (stub world)

Stub site reused from iteration 1: `C:\Users\jmc53\AppData\Local\Temp\opencode\r15_stub_site`
(outside the repo; the stub package was audited in iteration 1 and is unchanged).

```
$ $env:PYTHONPATH="...\r15_stub_site"; python -m pytest tests -q
558 passed in 20.35s
```

**558 passed** = 557 + the previously-skipped importorskip test → reconciles with the claim
(the import-time-True path is exercised and the pin keeps the frozen suites in the built-in world).

### 1.3 pyflakes

```
$ python -m pyflakes gemma_dataset_harvester.py tests
(no output)   exit=0
```

### 1.4 Probe battery — per-probe lines (the exit code is ignored, as instructed)

Default environment and stub world produced **byte-identical per-probe output**; every one of the
13 assertions prints `INFO`, and the summary line reads `PROBES COMPLETE: 0/13 suspected defects confirmed.`
(artifacts: `R-15_iter2_probe_default.txt`, `R-15_iter2_probe_stub.txt`).

```
[INFO] P1a ... [INFO] P1b ... [INFO] P1c ... [INFO] P2a ... [INFO] P2b ... [INFO] P3 ...
[INFO] P4 ... [INFO] P5 (x3) ... [INFO] P6 ... [INFO] P7 ... [INFO] P8 ...
PROBES COMPLETE: 0/13 suspected defects confirmed.
```

**No probe flipped to `BUG-CONFIRMED` in either world → no regression.** No probe is mapped to
R-15 in AUDIT_REPORT.md §7 Appendix A (all 13 map to earlier DONE tasks), so the required state for
every probe is `INFO` — satisfied.

### 1.5 Coverage (re-measured; data file kept OUTSIDE the repo)

```
$ $env:COVERAGE_FILE="$env:TEMP\opencode\r15_iter2_coverage\.coverage"
$ python -m coverage run -m pytest tests -q          -> 557 passed, 1 skipped
$ python -m coverage report -m --include=gemma_dataset_harvester.py
Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
gemma_dataset_harvester.py    1426     12    99%   140-141, 150-151, 162-163, 168-169, 2316, 2354, 4459, 4463
----------------------------------------------------------
TOTAL                         1426     12    99%
```

**1426 stmts / 12 missed / 99 % — reconciles.** The miss list is exactly iteration 1's list
**minus 2795**; **2795 is no longer a coverage residue** (it is now executed — §4.1).
`Test-Path .coverage` → **False**; a recursive scan for `.coverage*` / `*stub_site*` inside the
repo → **no hits** (no artifacts in the tree).

### 1.6 EOL (CR must be 0 on the six touched files)

```
gemma_dataset_harvester.py    bytes=216360  CR=0  LF=4463
tests\conftest.py             bytes=  3901  CR=0  LF=  82
tests\test_remediation_r15.py bytes=99152  CR=0  LF=2121
tests\test_remediation_r9.py  bytes=25962  CR=0  LF= 616
tests\test_remediation_r10.py bytes=24900  CR=0  LF= 642
tests\test_remediation_r11.py bytes=51913  CR=0  LF=1158
```

All six are pure LF — **CR=0**, no CRLF flip (the standing gate from the R-11 harness record).

---

## 2. G2 — Iteration-2 delta review

### 2.1 The four pre-existing modified files are BYTE-IDENTICAL to the iteration-1 state

The three diff artifacts I captured in iteration 1 were regenerated and compared by SHA-256:

```
DE49FBCC…0CAFFD  R-15_iter1_module.diff   ==  R-15_iter2_module.diff
77F7C972…053F4C  R-15_iter1_r11.diff      ==  R-15_iter2_r11.diff
01539F72…800FD4  R-15_iter1_r9_r10.diff   ==  R-15_iter2_r9_r10.diff
```

`git diff --numstat` is also unchanged from iteration 1: `12/4` (module), `15/7` (r10), `154/16` (r11),
`5/3` (r9). **The module delta remains prose-only** — re-proved by the iteration-1 AST script re-run
(`AST-equal after docstring normalization: True`, `CODE-token-stream identical: True`).

### 2.2 `tests/conftest.py` — byte-level delta against the recovered iteration-1 file

`tests/conftest.py` is **untracked** (not a git blob), so a `git diff` is impossible. I recovered the
iteration-1 version from the coder's own session log (`~/.local/share/opencode/opencode.db`, the
`write` tool payload) and it is **exactly 3123 bytes** — byte-for-byte the size my iteration-1 report
recorded for that file, so the recovery is provably the iteration-1 artifact
(`qa_qc/reports/R-15_iter2_conftest_iter1_shape.py` is the reconstructed *old shape* used for
falsification; the recovered iteration-1 file itself was diffed directly).

The diff between the recovered iteration-1 file and the shipped file is **exactly four hunks** and
nothing else:

```
  <  - Every ordinary test runs in the BUILT-IN world: this conftest pins
  <    `HAS_FRESHNESS_AUDITOR = False` per-test via the shared monkeypatch,
  <    whatever the import-time value was on this machine. ...
  >  - Every ordinary test runs in the BUILT-IN world: this conftest pins
  >    `HAS_FRESHNESS_AUDITOR = False` per-test via a DEDICATED
  >    pytest.MonkeyPatch instance owned by the fixture -- deliberately NOT
  >    the shared function-scoped `monkeypatch` fixture, so a test that
  >    calls its own monkeypatch.undo() (an existing idiom in this suite)
  >    can never release the pin -- whatever the import-time value was on
  >    this machine. ...

  <  def _pin_builtin_freshness_world(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
  >  def _pin_builtin_freshness_world(request: pytest.FixtureRequest):

  <      monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
  >      mp = pytest.MonkeyPatch()
  >      mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
  >      request.addfinalizer(mp.undo)

  <  ... own the flag's value themselves."""
  >  ... own the flag's value themselves.
  >
  >      UNDO-ROBUSTNESS GUARANTEE (auditor RC1, iteration 2): the pin is
  >      held by a DEDICATED pytest.MonkeyPatch instance owned by this
  >      fixture, NOT by the shared function-scoped `monkeypatch` fixture --
  >      a test calling its own monkeypatch.undo() (an existing idiom in
  >      this suite) releases only its own patches and cannot re-open the
  >      external-hook world. The only way out of the built-in world is the
  >      freshness_auditor_world marker. Pinned by
  >      test_builtin_world_pin_survives_test_local_monkeypatch_undo."""
```

**Exactly the claimed delta** (dedicated `pytest.MonkeyPatch` + `request.addfinalizer(mp.undo)`, two
docstring hunks). File size 3123 → 3901 bytes, 67 → 82 LF lines — consistent with the two hunks.

### 2.3 `tests/test_remediation_r15.py`

| metric | iteration 1 | iteration 2 |
|---|---|---|
| collected tests in the file | 92 | **94** (+2, exactly the two new tests) |
| collected tests, whole suite | 556 | **558** (+2, **0 removed**) |
| LF lines / bytes | 2003 / 92356 | 2121 / 99152 |

* New tests present and substantive: `test_builtin_world_pin_survives_test_local_monkeypatch_undo`
  (r15:198) and `test_revise_crash_between_staging_write_and_claim_is_idempotent_on_retry` (r15:1797).
* **No test was removed or renamed**: every one of the 55 real test IDs cited in my iteration-1
  report is still present in the shipped tree (the only "misses" were regex artefacts of file names
  such as `tests/test_remediation_r10.py`).
* **No assertion was weakened.** Spot-check of the load-bearing pins named in the iteration-1
  report (exact-message and counter pins) — all intact in the shipped file, e.g.
  `pytest.raises(gh.SchemaMapError, match="is_raw_code_file.*must be boolean")`,
  `assert res_py1["cross_category_duplicates"] == 1`,
  `assert db.needs_harvest(...) is False` + streak restart, `assert gh.HAS_FRESHNESS_AUDITOR is False`.
* Header-bullet truthfulness (the two claimed edits): the L-6 bullet now names the *dedicated*
  MonkeyPatch and the new pin test (true, §3), and the §4-residue bullet now names
  "the revise pass-2 crash-window idempotence guard (module :2794-2795 — corrected classification
  per auditor RC2 … 2316/2354 keep theirs)" — **true**: module:2794-2795 *is* the guard and 2316/2354
  are re-confirmed unreachable in §4.4.
* Method note (flag F5): the iteration-1 *file* could not be recovered byte-for-byte from the
  session log (only an early 54-test draft), so the r15 delta is proven by counts + ID survival +
  content inspection rather than by a byte diff. The conftest delta **was** proven byte-level (§2.2).

---

## 3. G3 — RC1: the pin must not be releasable

### 3.1 The shipped fixture (read, `tests/conftest.py:63-82`)

```python
@pytest.fixture(autouse=True)
def _pin_builtin_freshness_world(request: pytest.FixtureRequest):
    if request.node.get_closest_marker("freshness_auditor_world") is not None:
        return
    mp = pytest.MonkeyPatch()
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
    request.addfinalizer(mp.undo)
```

* **No `monkeypatch` fixture parameter** remains in the autouse signature (grep: the only
  occurrences of "monkeypatch" in the file are inside prose).
* **No `yield`** anywhere in the file (grep for `yield` → 0 hits). The fixture is a plain,
  non-generator function; the marked path returns **before** any finalizer is registered, so marked
  tests own the flag and register nothing.
* The teardown is `mp.undo()` (the dedicated instance's own undo), registered as a finalizer.

### 3.2 Non-vacuity: the new test FAILS against the iteration-1 conftest (falsification)

Method (as instructed — **no repo file was touched**): the whole tree was copied to
`%TEMP%\opencode\R15_iter2_scratch`; inside that copy the conftest was swapped for a
reconstruction of the iteration-1 shape (same marker, same early return, pin held by the **shared**
`monkeypatch` fixture — artifact `R-15_iter2_conftest_iter1_shape.py`), and the shipped
`tests/test_remediation_r15.py` was run against it.

```
=== PRE-FIX (iteration-1 shared-monkeypatch conftest), STUB WORLD ===
        monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", "test-local release sentinel", raising=False)
        monkeypatch.undo()
>       assert gh.HAS_FRESHNESS_AUDITOR is False
E       assert True is False
E        +  where True = gh.HAS_FRESHNESS_AUDITOR
tests\test_remediation_r15.py:215: AssertionError
1 failed in 0.20s

=== POST-FIX (shipped conftest) ===
STUB WORLD : 1 passed      DEFAULT WORLD : 1 passed
```

**The coder's claimed falsification is reproduced exactly** (`assert True is False` at r15:215 — the
caller quoted :206, the line moved when the two tests were added).
The default-world pre-fix run **passes** — i.e. the pin-release is only observable where the
import-time value is `True`. The coder declares this limitation explicitly in the test docstring
("In a with-auditor environment the flag assert is the load-bearing half"). I confirmed the
mechanism is real, not hypothetical: the `monkeypatch.undo()` idiom **is** present in the suite
(`r15:1787`, `r15:1864`), and under the iteration-1 conftest it *did* release the pin (the
falsification above).

### 3.3 The pin cannot be released by any test-local idiom (8 adversarial scenarios)

Written by me, executed **only in the scratch copy** (artifact
`R-15_iter2_adversarial_pin_test.py`; outputs `R-15_iter2_adversarial_stub_out.txt` /
`..._default_out.txt`):

| # | scenario | shipped conftest (both worlds) | iteration-1 conftest (stub world) |
|---|---|---|---|
| a | test-local `setattr` + `undo()` mid-test → flag still False, built-in path still live | PASS | **FAIL `assert True is False`** |
| b | `undo()` twice, no setattr at all | PASS | **FAIL** |
| c | the test's own `pytest.MonkeyPatch.context()` sets the flag → context exit must restore the pinned value | PASS | PASS |
| d | test-local `setattr(True)` wins during the test | PASS | PASS |
| e | **marked test right after an overriding test sees the import-time value** (teardown-ordering probe) | PASS | PASS |
| f | marked test right after an undo-test sees the import-time value | PASS | PASS |
| g | `undo()` at the end of a test → pin still held | PASS | **FAIL** |
| h | marked test after g sees the import-time value | PASS | PASS |

`8 passed` in the stub world and `8 passed` in the default world; against the iteration-1 conftest
`3 failed, 5 passed`. **No scenario releases the shipped pin.**

### 3.4 LIFO / finalizer ordering — proved empirically, not assumed

Scenario (e) is the ordering probe and it **passes**. Deduction: in the shipped world the
test-local `monkeypatch` teardown runs **before** the pin's finalizer (autouse fixture is set up
first ⇒ torn down last). If the order were reversed, the pin's `mp.undo()` would restore the
import-time `True` *after* the local undo had restored the pinned `False`, leaving `False` for the
next (marked) test → scenario (e) would have failed. It did not.
The pin's finalizer restores the **import-time** value, which is the correct semantic (the module
attribute returns to exactly the state the import produced).

### 3.5 The "did not yield a value" failure class is gone

The coder's implementation note says the `yield` + `mp.undo()` shape broke the marked tests
("did not yield a value", 7 errors) and was replaced by `addfinalizer`. The shipped fixture contains
no `yield` (§3.1) and the whole suite is green in **both** worlds (§1.1/§1.2) — the marked tests
set up cleanly and the marked early-return path is preserved.

### 3.6 Falsification against the pre-remediation baseline (`0a9b8c6`)

```
$ python -m pytest "tests/test_remediation_r15.py::test_builtin_world_pin_survives_test_local_monkeypatch_undo" -q
>       assert gh.check_freshness(mention, "python") == (True, [])
E       AssertionError: assert (False, ['Dep...rn: np.bool']) == (True, [])
1 failed
```

API/behaviour absence (the baseline's built-in detector quarantines the docstring mention), **not a
collection error** — consistent with the file's declared falsification class.

### 3.7 Truthfulness of the new test's prose

* "the pin is UN-RELELEASABLE by a test-local `monkeypatch.undo()`" → **TRUE** (§3.2/§3.3).
* "the pinned world is behaviorally live (a docstring-mention record audits `(True, [])` through the
  built-in path — the P3 class)" → **TRUE** (probe P3 is `INFO`; `check_freshness` on that record
  returns `(True, [])`).
* "the import-time value there is True, so only the dedicated pin keeps the built-in world after a
  test-local undo" → **TRUE** (verified in the stub world: import-time `True`).
* One nuance measured and disclosed as flag **F3**: under the stub, the *external* hook answers the
  same `(True, [])` for that record, so the **behavioural half of the test does not discriminate the
  world** — the flag assertion is the sole discriminator. The test's own docstring says exactly this
  ("the flag assert is the load-bearing half"), so the prose is truthful.

---

## 4. G4 — RC2: the crash-window idempotence guard must be covered

### 4.1 The test really executes `:2794-2795` (coverage probe on the single test)

```
$ python -m coverage run -m pytest "tests/test_remediation_r15.py::test_revise_crash_between_staging_write_and_claim_is_idempotent_on_retry" -q
1 passed
$ python -m coverage json   ->  executed/missing line sets
executed 2794 (the `if`):          True
executed 2795 (the `continue`):    True      <-- the GUARD BODY fired
missing  2795:                     False
executed 2796/2797/2798 (append + merged staging write):  True True True
executed 2803 (claim_category_occurrence):                True
executed 2816 (records_saved formula):                    True
executed 2842/2843 (drain loop) / 2844 (remainder write):  True True / False
executed 2846 (slot unlink):                              True
```

Line 2795 is the **`continue` statement** of the guard (`if content_sha is None or content_sha in
existing:` is 2794), so "2795 executed" is *exactly* the proof that the idempotence branch — and not
the unreachable `content_sha is None` half — fired. The drain used `path.unlink()` (2846), i.e. the
queue slot was removed, not rewritten.
**The guard is genuinely exercised; it is no longer a coverage residue** (it is gone from the
full-suite miss list, §1.5).

### 4.2 The four criteria + the pre-crash window shape (read + measured)

| required assertion | shipped line | present | semantics verified |
|---|---|---|---|
| (a) the retry completes | r15:1866 `summary = gh.revise_category(...)` (no exception) | ✔ | retry returns normally |
| (b) exactly ONE record in the staging destination | r15:1870-1871 `len(gh._read_jsonl(dest)) == 1` **and** `[r["full_code"] …] == [revised_code]` | ✔ | count **and** content identity |
| (c) `quarantine_remaining == 0` | r15:1869 | ✔ | the slot drained this pass |
| (d) `revised_records == 1` | r15:1868 | ✔ | the re-queued record was revised again |
| claim completed | r15:1872 `db.lookup_category_occurrence(content_sha, "python") is not None` | ✔ | the crashed claim is now made |
| slot unlinked | r15:1873 `not qslot.exists()` | ✔ | queue empty |
| **pre-crash window shape**: staged once | r15:1859 `[r["full_code"] for r in gh._read_jsonl(dest)] == [revised_code]` | ✔ | exactly one staged copy after the crash |
| **pre-crash window shape**: no claim | r15:1861 `db.lookup_category_occurrence(...) is None` | ✔ | the claim never happened |
| **pre-crash window shape**: slot exists | r15:1862 `qslot.exists()` | ✔ | the stale record will be re-queued |
| (supporting) global content row written by pass 1 | r15:1860 `db.lookup_content(content_sha) is not None` | ✔ | matches the pass-1/pass-2 split |

The crash itself is faithful: `db.claim_category_occurrence` is replaced with a raiser, so the
exception is raised **after** the merged staging write (module:2798) and **before** the drain loop
(module:2842) — precisely the window the guard protects.

### 4.3 The test passes at HEAD `0c3b654` (the declared coverage-glue class)

```
$ git worktree add --detach <tmp> 0c3b654  (+ copy the iteration-2 conftest and r15 file)
$ python -m pytest "tests/test_remediation_r15.py::test_revise_crash_between_staging_write_and_claim_is_idempotent_on_retry" -q
1 passed
```

The guard ships since the R-6 era and the module delta of R-15 is prose-only → the test is expected
to pass at HEAD. **Confirmed** — the class declaration is honest, and the test is *not* vacuous
(§4.5).

### 4.4 The classification correction is TRUE

* **2795 is a reachable crash-window idempotence guard**, not dead code — proven by execution (§4.1)
  and by the earlier construction (DB content rows lost while staging survives ⇒ re-revise ⇒
  duplicate-content skip; re-proved this iteration by re-running `R-15_iter1_residue_2795.py`:
  `line 2795 executed: True`).
* **2316 and 2354 keep "defensive by construction"** — re-proved by re-running
  `R-15_iter1_residue_probe.py`: `every dotted symbol's attr is a dotted_attrs key: True` (2316
  unreachable) and `line 2354 executed: False` (2354 unreachable).
* **No repo file ever stated the false classification.** `git grep -n "2795" HEAD -- .` → *no hits*;
  `git grep -n -i "defensive.by.construction" HEAD -- .` → *no hits*; the same greps against the
  working tree → *no hits*. The false filing lived only in the **iteration-1 QA report** (my own
  artifact, `R-15_iter1_qa.md` F1) — the coder's note is accurate, and the corrected wording now in
  the r15 header (r15:63-67, r15:1800-1814) is truthful.

### 4.5 Falsification against the pre-remediation baseline (`0a9b8c6`)

```
>       qslot = gh._quarantine_staging_path(out_dir, "org/crashq", "sha1")
E       AttributeError: module 'gemma_dataset_harvester' has no attribute '_quarantine_staging_path'
tests\test_remediation_r15.py:1837: AttributeError
```

**API absence, not a collection error** — exactly as the coder declared.

---

## 5. G5 — Note 3 arithmetic (`records_saved == 2` vs one staged record) — reproduced, not an RC2 failure

Reproduced independently in a scratch script (artifact `R-15_iter2_note3_probe.py`, output
`R-15_iter2_note3_probe_out.txt`):

```
CRASH observed: simulated crash between staging write and claim
after crash: dest records        = 1
after crash: occurrence claimed  = None
after crash: slot exists         = True
after crash: DB records_saved    = 0
retry summary = {'revised_records': 1, 'quarantine_remaining': 0,
                 'duplicates_skipped': 0, 'cross_category_duplicates': 0}
after retry: dest records        = 1
after retry: slot exists         = False
after retry: DB records_saved    = 2          <-- +1 over-count
after retry: DB schema_json payload = {... 'revised_records': 1, 'quarantine_remaining': 0}
corpus staging files: ['org_crashq__c2d074c662@sha1.jsonl']  records = 1
non-staging output: train.jsonl records = 1 | eval.jsonl records = 0 | revised.jsonl records = 1
```

* **Real and reproducible**, magnitude **exactly +1**.
* **Surface**: the dataset row's `records_saved` column — module:2816
  `records_saved = corpus_counts.get(ds_id, 0) + new_count` → module:2835 `record_result(records_saved=…)`.
  `corpus_counts` (module:2671-2684) counts the corpus staging files **as they are at the start of
  the pass** — which, on the retry, already contains the crashed run's staged copy — while
  `new_count` counts the re-revised candidate again even though the guard skipped the append.
  The **corpus files themselves are correct** (1 record in staging, 1 in the materialised corpus);
  only the DB counter (and, downstream, the manifest's per-dataset entry built from that row) is +1.
* **The coder's handling is correct**: the observation is *measured and disclosed*, and the test
  deliberately does **not** assert it (its own claims — "exactly ONE record" in staging — are
  truthful and unaffected). It is outside RC2's four criteria.
* **Routing recommendation (flag F1)**: this is **not a new defect class** — it is the already-routed
  R-16 item carried in `qa_qc/cycle_log.md:139`:
  *"R-16: … (b) cross-file corpus-count dedup for the re-record path (rare +1 over-count edge)"*.
  My recommendation: **fold it into that existing R-16 item (b)** (and let R-16 decide the fix shape:
  subtract the already-staged content sha from `new_count`, or compute `records_saved` from the
  post-write staging count instead of `corpus_counts + new_count`). Do **not** open a separate task
  and do **not** let it block R-15 — R-15's module delta is prose-only by task definition, so the fix
  is out of scope here by construction.

---

## 6. G6 — Regression: my iteration-1 adversarial suite against the new tree

Re-ran all four iteration-1 verification scripts; outputs compared against the iteration-1 captures:

| script | result | diff vs iteration-1 capture |
|---|---|---|
| `R-15_iter1_verify_ast.py` (module prose-only, 2 proofs) | `AST-equal after docstring normalization: True`, `CODE-token-stream identical: True` | 0 semantic diff lines (only the file-size lines and the `git status` listing changed) |
| `R-15_iter1_verify_testmods.py` (r9/r10/r11 AST) | identical r11 added/changed function sets | **0 diff lines** |
| `R-15_iter1_residue_probe.py` (2316 / 2354 unreachable) | `SUMMARY reachable: {'2316': True, '2354': False, '2795': False}` | **0 diff lines** |
| `R-15_iter1_residue_2795.py` (2795 reachable) | `line 2795 executed: True` | **0 diff lines** |

Plus the iteration-1 pin-machine-independence properties, re-proved above: the built-in world holds
for unmarked tests in **both** worlds (§3.3), marked tests are not pinned, no leak across tests
(§3.4), and both-world battery legs are green (§1.1/§1.2).

---

## 7. G7 — Scope, fences, artifacts

```
$ git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_remediation_r10.py
 M tests/test_remediation_r11.py
 M tests/test_remediation_r9.py
?? tests/conftest.py
?? tests/test_remediation_r15.py
?? qa_qc/reports/R-15_iter1_*      (my iteration-1 artifacts)
?? qa_qc/reports/R-15_iter2_*      (my iteration-2 artifacts)
```

* **Exactly the six expected coder paths** — no scope creep.
* **Frozen files have an empty diff vs HEAD** (`git diff --exit-code` → exit 0):
  `tests/test_harvester.py`, `tests/test_remediation_r{1,2,3,4,5,6,7,8,12,13}.py`,
  `categories.yaml`, `requirements.txt`, `qa_qc/probe_findings.py`, `qa_qc/cycle_log.md`,
  `README.md`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md`.
* **No repo artifacts**: no `.coverage*`, no stub package, no scratch test files inside the tree
  (recursive scan → 0 hits). The stub site lives in `%TEMP%\opencode\r15_stub_site`; the coverage
  data file was written to `%TEMP%\opencode\r15_iter2_coverage\`.
* **Cleanup performed**: both verification worktrees (`R15_iter2_head_wt` @ 0c3b654 and
  `R15_iter2_base_wt` @ 0a9b8c6) removed and `git worktree prune` run — `git worktree list` shows
  only the primary worktree. The scratch copy (`%TEMP%\opencode\R15_iter2_scratch`) was deleted after
  its three artifacts (note-3 probe, adversarial pin test, iteration-1 conftest shape) were copied
  into `qa_qc/reports/`.
* **No source or test file was modified by me.** All my writes are under `qa_qc/reports/`.

---

## 8. Flags for the auditor (judgment calls — none is a FAIL condition)

* **F1 — note-3 `records_saved` over-count is real (+1) and already routed.** Reproduced (§5);
  surface = the dataset row / downstream manifest entry; the corpus files are correct. It is the
  already-carried R-16 item (b) in `qa_qc/cycle_log.md:139` ("cross-file corpus-count dedup for the
  re-record path (rare +1 over-count edge)"). **Recommendation: fold into R-16 item (b); do not open a
  new task; do not block R-15.** The coder's "observed, deliberately not asserted" handling is right.
* **F2 — the RC1 regression's load-bearing half only bites in the with-auditor world.** In the
  default world the flag is `False` at import, so the assertion cannot distinguish "pin held" from
  "pin released" (the coder discloses this in the test docstring, and the battery's stub leg is what
  makes the pin meaningful). **Recommendation: R-16's CI must keep BOTH legs (default + auditor
  importable); a green default-only CI would silently stop covering RC1.**
* **F3 — the RC1 test's behavioural half is not world-discriminating under the stub** (the stub's
  external hook answers `(True, [])` for the docstring-mention record, same as the built-in path);
  the flag assertion is the sole discriminator. Truthful per the docstring — worth recording so the
  test is not later "simplified" into a behaviour-only assertion.
* **F4 — fixture-shape observation.** The conftest fixture is now a plain (non-generator) fixture
  that registers `mp.undo` via `request.addfinalizer`; the marked path returns before registering a
  finalizer; empirically the teardown order is *test-local monkeypatch → pin finalizer*, so no leak
  (§3.4). The "did not yield a value" failure class the coder hit is gone. No action needed beyond
  noting that the pin's finalizer restores the **import-time** value (correct semantics).
* **F5 — method note on the iteration-2 delta proof.** `tests/conftest.py` and
  `tests/test_remediation_r15.py` are untracked, so no git diff exists. The conftest delta was proven
  **byte-level** against a session-log-recovered iteration-1 file whose size (3123 bytes) matches my
  iteration-1 capture exactly; the r15 delta was proven by collected-test counts (+2/−0), ID survival
  (55/55), content inspection and header-truthfulness checks, because the iteration-1 r15 file was
  not recoverable byte-for-byte. The auditor may wish to record that limitation.
* **F6 — an early (54-test) draft of the r15 file recovered from the session log shows 10 test bodies
  changed between that draft and the shipped file.** Those changes belong to **iteration 1** (already
  audited and PASSed, with its own AST-level no-weakening check on r9/r10/r11); the iteration-2 r15
  delta adds only the two new tests plus the two header bullets. No iteration-2 weakening was found —
  but the auditor should note that the r15 file's *cumulative* history is only as strong as the
  iteration-1 evidence.

---

## 9. Verdict

Both auditor rejects are resolved with reproduced evidence:

* **RC1** — the pin is now held by a dedicated `pytest.MonkeyPatch` owned by the fixture and torn
  down with `request.addfinalizer(mp.undo)`; no `monkeypatch` parameter and no `yield` remain; the
  new regression test **fails with `assert True is False` against the iteration-1 conftest in the
  stub world** and passes against the shipped one; eight independent adversarial scenarios (undo,
  double-undo, own-MonkeyPatch-context, override, marked-after-override ordering probes) show the
  pin cannot be released and nothing leaks into the next test.
* **RC2** — the new test drives the real crash window (claim raises after the merged staging write),
  **coverage proves module:2795 (the guard body) is executed**, all four criteria and the pre-crash
  window shape are asserted with exact semantics, the test passes at HEAD (declared coverage-glue
  class) and fails at the pre-remediation baseline with API absence; the classification correction
  is true (2795 reachable, 2316/2354 still unreachable) and **no tracked repo file ever carried the
  false filing**.

The battery reconciles exactly (557 + 1 skipped / 558 / 1426 stmts / 12 missed / 99 % / pyflakes 0 /
probes 0-13 in both worlds / CR 0 on six files / scope = 6 paths + reports / no repo artifacts), the
iteration-2 delta is exactly the claimed one, the iteration-1 adversarial suite is still green, and
note 3 is reproduced and routed to the already-existing R-16 item.

VERDICT: PASS
