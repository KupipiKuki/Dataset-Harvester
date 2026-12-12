# EXEC-1B iteration 3 — QAQC report (RC5 re-gate)

> Role: QAQC (MiniMax M3.1 Flash) · coder: Qwen3.8 Flash · third model family
> Independent re-verification of RC5 (the iteration-2 FAILURES-1 alias escape)
> plus an adversarial re-probe, a scope/no-regression reconstruction and the
> full mandatory battery. **Verdict: PASS** (with flags for the auditor).

---

## 1. Header

| field | value |
|---|---|
| Task | EXEC-1B — opt-in I/O-harness execution verifier (iteration 3: RC5 alias fix) |
| Role | QAQC |
| Mode | A (repo access) |
| Iteration | 3 (FINAL under the 3-iteration cap) |
| Base commit (contract) | `8fb5f9e` |
| HEAD at dispatch / at return | `aaa88af` / `aaa88af` (**no commit made**) |
| Tree at dispatch / at return | DIRTY (9 modified tracked) / 9 modified tracked + **54 untracked** (the task file, the coder's/prior reports and evidence, and **my own** evidence under `qa_qc/reports/`) |
| Date | 2026-12-12 |
| Python / OS | CPython 3.14.6, Windows (win32), PowerShell |
| Security posture in force | Owner-accepted v1 residual posture 2026-12-12 (blast-radius limitation, **NOT** a security boundary; pilot-first rail; stage C queued) — unchanged and byte-identical to iteration 2 |

---

## 2. Commands run + trimmed output (verbatim key lines)

### 2.1 Mandatory battery

```
> python -m pytest tests -q
1103 passed, 1 skipped in 157.10s (0:02:37)                              [exit 0]
```
(second run: `1103 passed, 1 skipped in 134.89s (0:02:14)` — identical counts; the
single skip is the pre-existing environmental one, `tests/test_remediation_r15.py:402:
could not import 'dataset_freshness_auditor'` — **not** in the exec1b file)

```
> python -m pytest tests/test_exec1b_io_exec.py -q --collect-only
61 tests collected in 0.10s
> python -m pytest tests/test_exec1b_io_exec.py -q -k rc4
3 passed, 58 deselected in 0.38s
> python -m pytest tests/test_exec1b_io_exec.py -q -k rc5
16 passed, 45 deselected in 0.25s

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(quiet)                                                                     [exit 0]

> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0                        [exit 0]

> python gemma_dataset_harvester.py --help > $null                         [exit 0]
(help surface names NO verifier spelling -> B8 "no help pin forced" still holds)

> python qa_qc/tree_audit.py --expect "<the 9 declared files>" --allow-untracked "tests/test_exec1b_io_exec.py,qa_qc/reports/"
[1] SCOPE
  tracked modified : 9 (expected 9)
  scope: PASS
  untracked        : 46 (all allowed)
  untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 812 tracked file(s); the only changes are the 9 declared file(s)
  byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 49 text file(s), 8 binary skipped
  eol: PASS
=== VERDICT ===
TREE AUDIT: PASS                                                            [exit 0]
```

### 2.2 Scope / status

```
> git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_defer_source.py
 M tests/test_duplicate_report.py
 M tests/test_exclusion_durability.py
 M tests/test_exec1a_payload_census.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
 M tests/test_remediation_r7.py
 M tests/test_request_tombstone.py
?? tests/test_exec1b_io_exec.py                      (task file, untracked)
?? qa_qc/reports/EXEC-1B_iter{1,2}_coder.md, EXEC-1B_iter2_qa.md,
   EXEC-1B_iter3_coder.md, exec1b_iter3_mgate.py, logs/exec1b_iter3_mgate.txt  (coder/prior)
?? qa_qc/reports/exec1b_qa_*.py/.json, logs/exec1b_iter3_qa_*.txt,
   qa_qc/reports/iter2_evidence_backup/                                       (MY evidence)
```

```
> git diff --stat HEAD
 9 files changed, 695 insertions(+), 19 deletions(-)      <- identical to the coder's report
> git diff --numstat HEAD
625  3  gemma_dataset_harvester.py
  1  1  tests/test_defer_source.py
  1  1  tests/test_duplicate_report.py
  1  1  tests/test_exclusion_durability.py
 53  7  tests/test_exec1a_payload_census.py
  1  1  tests/test_remediation_r16.py
  1  1  tests/test_remediation_r6.py
  9  1  tests/test_remediation_r7.py
  3  3  tests/test_request_tombstone.py
```

### 2.3 CR byte-scan (task files + every evidence artifact)

```
gemma_dataset_harvester.py                CR=0  bytes=643717
tests/test_exec1b_io_exec.py              CR=0  bytes=44131
tests/test_exec1a_payload_census.py       CR=0  bytes=31194
tests/test_remediation_r7.py               CR=0  bytes=14152
tests/test_request_tombstone.py           CR=0  bytes=26192
tests/test_defer_source.py                CR=0  bytes=68066
tests/test_duplicate_report.py            CR=0  bytes=28679
tests/test_exclusion_durability.py        CR=0  bytes=25454
tests/test_remediation_r16.py             CR=0  bytes=50048
tests/test_remediation_r6.py              CR=0  bytes=51591
qa_qc/probe_findings.py                   CR=0  bytes=13851
qa_qc/tree_audit.py                       CR=0  bytes=8729
qa_qc/reports/exec1b_iter3_mgate.py       CR=0  bytes=3485
qa_qc/reports/logs/exec1b_iter3_mgate.txt CR=0  bytes=1740
(all 13 QAQC iter-3 .py/.json/.txt artifacts: CR=0 after I normalised the nine
 PowerShell-redirected ones - six JSONs and three logs - to LF; tree_audit EOL:
 PASS over 51 text files)
TOTAL CR = 0
```

### 2.4 Orphan / temp-dir / production-data census (after the suite and all probes)

```
orphan python procs with candidate.py in the cmdline : 0
gemma-exec1b-* temp dirs left in %TEMP%                : 0
exec1b-*/exec1b-qa-* probe temp dirs left              : 0
gemma-exec1b-* dirs in the repo                         : 0
candidate.py files in the repo                          : 0
victim files in the repo                                : 0
checkout harvester_state.db   last write 12/02/2026 11:37:28   (untouched)
checkout harvested_datasets/  last write 12/07/2026 12:49:55   (untouched)
base worktree (f2d697d) created for B1 -> REMOVED afterwards (git worktree list clean of exec1b)
```

---

## 3. Per-criterion table

| # | Verdict | Evidence (observed) |
|---|---|---|
| **RC5.1 gate arm (a)** | **MET** | `_io_exec_gate_reason` rejects ANY `ast.Name` whose `id` is in `_IO_EXEC_FORBIDDEN_CALLS` (Load **or** Store). My own 13 alias payloads → all `pre-gate: reference to forbidden callable '<id>' (alias-safe)`, ZERO spawns, ZERO mkdtemp, both under a spawn/mkdtemp spy **and** through the real end-to-end harness path (§4.1). Store context (`open = 1`) rejected ✓. |
| **RC5.2 gate arm (b)** | **MET** | ANY `ast.Attribute` whose `attr` is in the set is rejected, called or not: `e = h.eval` and `m = {'eval': h.eval}` → `pre-gate: reference to forbidden callable attribute '.eval' (alias-safe)`; ZERO spawns/dirs. The pre-existing RC4(b) called-form reason (`attribute-form call to .eval() is forbidden`) and RC4(a) (`.modules`) are preserved verbatim (§4.6). |
| **RC5.3 regression tests** | **MET** | 16 new collected tests / 9 new functions, **additions only** (first 872 lines = the byte-exact iteration-2 file). Non-vacuous: with arm (a) excised 4 tests FAIL; with arm (b) excised 2 FAIL; with BOTH excised **all 16** FAIL (§4.3). The victim-file test pins `not victim.exists()`, `spawns == []`, `created == []`, `gate_rejections == 1`, `pairs_total == 0`. |
| **RC5.4 truthful documentation** | **MET** | The `_IO_EXEC_FORBIDDEN_CALLS` comment, the gate docstring (RC5(a)/RC5(b) bullets, the expanded FP paragraph, the 5 owner-accepted residual classes) and the untouched top security block were each read in full and checked against observed behaviour (§5). Every sentence is TRUE; the only nuances are recorded as flags, not findings. |
| **RC5.5 nothing else** | **MET** | The iteration-3 delta is **+46 module lines**, all inside the single EXEC-1B insertion hunk, and the appended test section only (§4.4). The 8 other pinned files are byte-identical to iteration 2 (proved, not asserted). |
| **Fence: no commits** | **MET** | `HEAD` = `aaa88af` at dispatch and at return. |
| **Fence: CR = 0** | **MET** | §2.3. |
| **Fence: production data untouched** | **MET** | §2.4. |
| **B1–B12 / RC1–RC4 (fenced)** | **UNCHANGED / STILL GREEN** | The byte-exact iteration-2 test file (36818 B) is 45/45 green against the iteration-3 module; my iteration-2 B2–B8 evidence re-run is 35/35 with identical check names and identical pass flags; B1 unconfigured byte-identity re-proved against a fresh `f2d697d` worktree; the RC1 M-pin and the RC4 M-gate re-proved (10/10). |

---

## 4. Firsthand checks

### 4.1 (item 1) RC5 acceptance — **MY OWN probes** (`qa_qc/reports/exec1b_iter3_qa_rc5_probe.py`)

16 payloads (13 bare-Name aliases + 2 attribute aliases + 1 Store-context). For each:
the static gate verdict, the **real harness path with a `subprocess.run` + `mkdtemp`
spy**, and the **real harness path with no spy** (a genuine end-to-end attempt):

```
RC5-a h = __import__ (alias of import)      -> pre-gate: reference to forbidden callable '__import__' (alias-safe)
      spy : ok=False spawns=0 dirs=0 pregate=True   real: ok=False pregate=True
RC5-a h = __import__ -> subprocess          -> pre-gate: reference to forbidden callable '__import__' (alias-safe)
RC5-a e = eval (alias of eval)              -> pre-gate: reference to forbidden callable 'eval' (alias-safe)
RC5-a x = exec (alias of exec)              -> pre-gate: reference to forbidden callable 'exec' (alias-safe)
RC5-a f = open (alias of open) -> file write-> pre-gate: reference to forbidden callable 'open' (alias-safe)
      spy : ok=False spawns=0 dirs=0 pregate=True   real: ok=False pregate=True
      VICTIM EXISTS: False
RC5-a alias of compile/getattr/globals/vars/locals/setattr/delattr/breakpoint
      -> pre-gate: reference to forbidden callable '<name>' (alias-safe)   (8 payloads)
RC5-b e = h.eval (attribute alias, uncalled)-> pre-gate: reference to forbidden callable attribute '.eval' (alias-safe)
RC5-b m = {'eval': h.eval} (dict-map alias) -> pre-gate: reference to forbidden callable attribute '.eval' (alias-safe)
RC5-a Store-context (open = 1, never called)-> pre-gate: reference to forbidden callable 'open' (alias-safe)

victim file created by ANY payload : False
harness temp dirs left under probe dir : []
harness temp dirs left in the REPO     : []
PROBES FAILING THE ACCEPTANCE SHAPE (pre-gate + 0 spawns + 0 dirs): []
```

The file-write vector (the iteration-2 FAILURES-1 payload) is now structurally
impossible: the child never starts, the temp dir is never created, the victim file
is never created — **on the real harness path, with no spy in the loop**. The
iteration-2 attribution (child PID 59656 wrote the file) can no longer occur.

### 4.2 (item 2) No over-rejection (`qa_qc/reports/exec1b_iter3_qa_no_over_reject.py`)

```
[PASS] print(input().upper()) [architect control]       gate=None
[PASS] CODE_UPPER / CODE_LOWER / CODE_CAP / CODE_SUM_N   gate=None
[PASS] CODE_LEGIT_PROGRAM (sys + math)                  gate=None
[PASS] CODE_LOOP_ARGV / CODE_FLAGS (sys.flags.*)         gate=None
[PASS] random.seed / collections+itertools+functools / string   gate=None
---- REAL happy path (a genuine child process, one bounded spawn) ----
happy path verdict ok=True reasons=[]
```
The RC4 no-over-rejection control stays green (`-k rc4` → 3 passed) and the
iteration-2 `test_rc4_hardening_does_not_over_reject_legitimate_program` is inside
the byte-exact iteration-2 file (45/45 green).

**The `re.compile` position (the referred judgment) — measured, not assumed:**
```
[BLOCKED] re.compile CALLED   "import re\np = re.compile('a')"  -> pre-gate: attribute-form call to .compile() is forbidden   <- RC4(b), PRE-EXISTING
[BLOCKED] re.compile UNCALLED "import re\np = re.compile"        -> pre-gate: reference to forbidden callable attribute '.compile' (alias-safe)  <- RC5(b), NEW
[ALLOWED] re.match / str.format                                 -> None
```
⇒ **The architect's referred premise is partly off:** `re.compile(...)` — the corpus
idiom — was **already quarantined at iteration 2 by RC4(b)**. RC5(b) only newly
quarantines the *uncalled reference* form (`p = re.compile`). The **incremental**
pilot cost of RC5 on `re.compile` is therefore limited to uncalled references.

### 4.3 (item 3) M-proof on **MY** copy (`qa_qc/reports/exec1b_iter3_qa_mproof.py`)

```
=== V0_unmutated  (-k 'rc5')  -> PASS ===   16 passed, 45 deselected
=== V1_no_arm_a   (-k 'rc5_gate_rejects_bare_name_alias') -> PASS (the tests must fail) ===
    FAILED test_rc5_gate_rejects_bare_name_alias_import
    FAILED test_rc5_gate_rejects_bare_name_alias_eval
    FAILED test_rc5_gate_rejects_bare_name_alias_exec
    FAILED test_rc5_gate_rejects_bare_name_alias_open_victim_never_created
    4 failed, 57 deselected
    failure mode (verbatim): 'io-exec: pair 0 output mismatch (expected: a | got: )'.startswith
=== V2_no_arm_b   (-k 'attribute_alias or dict_map') -> PASS (the tests must fail) ===
    FAILED test_rc5_gate_rejects_attribute_alias_reference
    FAILED test_rc5_gate_rejects_dict_map_attribute_alias
    2 failed, 59 deselected
=== V3_no_arm_a_no_arm_b (-k 'rc5') -> PASS (every RC5 test must fail) ===
    16 failed, 45 deselected
=== V4_honest_tree (-k rc5) -> PASS ===  16 passed, 45 deselected
working dir removed: True
M-PROOF variants NOT meeting the expectation: []
```
The coder's reported **failure mode is confirmed verbatim** (`io-exec: pair 0 output
mismatch (expected: a | got: )` — the payload passes the mangled gate and the
spy-produced empty stdout becomes an io-exec mismatch instead of a pre-gate reason).
**I additionally proved the direction the coder did not**: excising arm (b) makes
the two attribute-alias tests FAIL, and excising both arms makes **all 16** RC5
tests FAIL ⇒ the new test set is fully load-bearing, not vacuous.

### 4.4 (item 4) No regression / minimal scope — the iteration-2 state reconstructed

**(a) The test file is append-only — reconstructed byte-exactly.**
```
total bytes 44131 ; lines 1034
first 872 lines bytes 36818 -> iter-2 recorded size 36818 -> MATCH: True
line 872 repr: b'    assert outcomes["pass"]["bumped"] is True and outcomes["fail"]["bumped"] is True\n'
line 873 repr: b'\n'      (blank)
prefix sha256 377f6314a8e6b730eb98385ba4a61027a499d4b4a3bfbaefbd98d3ad7aac5d41
```
The iteration-2 file (36818 B / 872 lines, per my iteration-2 report) is a **byte-exact
prefix** of the current file ⇒ **no existing test was altered, weakened, deleted or
skipped.** Executed against the iteration-3 module in an isolated copy (module copy
+ `tests/conftest.py` copy + the 36818-byte prefix): **`45 passed in 5.51s`**.

*(A first isolated run without `tests/conftest.py` showed 2 failures — an artefact of
the missing autouse `_restore_run_owned_seams` fixture (global `FRESHNESS_STRATEGIES`
leak), not a regression; re-run with the repo's conftest the file is 45/45 green. No
repo file was created to achieve this: the copy lives in `%TEMP%` and is deleted.)*

**(b) The 8 pinned files are byte-identical to iteration 2 — proved, not asserted.**
For each file: the HEAD blob is the SAME at `8fb5f9e` (the iteration-2 HEAD) and at
`aaa88af` (the iteration-3 HEAD), **and** the working-tree patch is byte-identical
against both references ⇒ the working-tree content is the iteration-2 content.
Sizes also match the iteration-2 record exactly (68066 / 28679 / 25454 / 31194 /
50048 / 51591 / 14152 / 26192).

```
tests/test_defer_source.py            blob 132dcd70 == 132dcd70  patchIdentical=True  size=68066
tests/test_duplicate_report.py        blob e1adb59d == e1adb59d  patchIdentical=True  size=28679
tests/test_exclusion_durability.py    blob b3bfc93d == b3bfc93d  patchIdentical=True  size=25454
tests/test_exec1a_payload_census.py   blob 193b2c29 == 193b2c29  patchIdentical=True  size=31194
tests/test_remediation_r16.py         blob b929266f == b929266f  patchIdentical=True  size=50048
tests/test_remediation_r6.py          blob c6e8eb70 == c6e8eb70  patchIdentical=True  size=51591
tests/test_remediation_r7.py          blob 2f8c742e == 2f8c742e  patchIdentical=True  size=14152
tests/test_request_tombstone.py       blob 282e7b04 == 282e7b04  patchIdentical=True  size=26192
```

**(c) The module delta is +46 lines and it is confined to the permitted regions.**
`git diff --stat HEAD` → the module is 628 changed lines now vs **582** at iteration 2
(my iteration-2 record) ⇒ **+46**. The diff has 11 hunks (default context); the
iteration-3 delta lies entirely inside the single EXEC-1B insertion hunk
`@@ -3072,6 +3090,537 @@` (485 → 531 lines = **+46**); the other 13 hunks contribute
**94** changed lines now and **94** at iteration 2 (579 insertions − 485 = 94) ⇒
**no other hunk changed**. The module's 3 deletions are the pre-existing iteration-1
delivery replacements (module docstring :113, `HARVESTER_VERSION` :938, the manifest
key-list comment :9816) — **iteration 3 deleted nothing**.

Anchor arithmetic (my iteration-2 line records vs iteration 3) localises the +46:

| anchor | iter 2 | iter 3 | delta |
|---|---|---|---|
| `_IO_EXEC_FORBIDDEN_CALLS` set literal starts | 3181 | 3186 | **+5** (the comment block 3 → 8 lines) |
| `_io_exec_gate_reason` `def` | 3318 | 3323 | +5 ⇒ **zero** lines added between the comment and the gate |
| `_io_exec_gate_reason` end (`return None`) | 3392 | 3438 | **+46** (the gate function: 21 lines of RC5 arms + 20 lines of docstring restatement) |
| the sanctioned `subprocess.run` site (RC1 pin) | 3491 | 3537 | +46 ⇒ **zero** lines added in the harness functions after the gate |

⇒ the iteration-3 module delta = the `_IO_EXEC_FORBIDDEN_CALLS` comment region (+5)
**+** the `_io_exec_gate_reason` function (docstring + arms, +41). Both are inside
the RC5 scope ("the gate function + the two comment/docstring regions ONLY"), and
**the top security block (3093-3150) is byte-identical to iteration 2** (it sits
before the comment, so its offset is unchanged).

*(Verification limit, stated honestly: the byte-exact iteration-2 **module** text is
not recoverable — it was never committed, stashed or copied (no blob of 640899 bytes
exists in the object store; `git fsck --dangling` holds only an unrelated old cycle's
commit/blob). The reconstruction above is therefore anchor-based + behaviour-based,
not a byte diff. The behavioural half is strong: see (d).)*

**(d) Behavioural replay — the iteration-2 verified behaviour stands.**
* My iteration-2 B2–B8 evidence script re-run on the current tree: **35 checks, 35
  PASS, 0 FAIL — identical check names and identical pass flags** to the iteration-2
  JSON (B3 argv/env/cwd/timeout/stdin, the real `-I`/`-B` child, the SYSTEMROOT-only
  env, the timeout kill with 0 orphans; B6 stats zeros/sparse/rewrite/drop/position;
  B7 field set / surface sha / dedup key / taxonomy 11 / SCHEMA_VERSION 11; B8 pins).
* **B1 unconfigured byte-identity** — my own harness, the SAME file against a fresh
  `f2d697d` base worktree and the working tree:
  ```
  BYTE-IDENTICAL snapshots (unconfigured): True
  base harvester_version = 0.9.0-exec1a | new harvester_version = 0.9.0-exec1b   (the one intended B8 bump)
  stats key in manifest / staging / payload : base False False False | new False False False
  census key in payload: base True | new True
  dataset order base: ['org/deprecated','org/gate-hostile','org/io-mismatch','org/io-pass']
  dataset order new : ['org/deprecated','org/gate-hostile','org/io-mismatch','org/io-pass']
  staging hashes equal: True
  ```
* **RC1 M-pin + RC4 M-gate** (my iteration-2 mutation script, re-run): **10 checks,
  10 PASS** — the pin fails on the mutated copy with `expected exactly one
  subprocess.run call site, found lines [13200, 3537]` (the sanctioned site moved
  3491 → 3537 = +46, consistent with (c)); the three import-alias shapes each fail
  an arm; removing the RC4(a) `.modules` arm makes its test FAIL while the other two
  RC4 tests stay green.
* **Gate-decision replay over the whole iteration-2 payload corpus (62 payloads):**
  ```
  blocked -> UNBLOCKED (a REGRESSION)      : 0
  NEWLY blocked by RC5 (the intended class): 28
  blocked -> blocked, reason string SHIFTED: 3   (D10/D11/D12 - see §4.6)
  identical                               : 31
  ```

### 4.5 (item 5) Truthful enumeration — the restated text vs post-fix behaviour

`_IO_EXEC_FORBIDDEN_CALLS` comment (module :3178-3185):
> "ANY syntactic reference to these names is rejected (EXEC-1B iter-3 RC5): a direct
> call, a bare Name binding or load (an alias such as `h = __import__` used to slip
> past the call-site-only rule), and an attribute named like one (obj.eval /
> obj.open, called or not) … The conservative match is name-based, so a benign
> variable/method that merely shares one of these names is rejected too (a
> quarantine reason, never a compromise)."

→ **TRUE.** Verified: direct call ✓, Name Load ✓, Name Store ✓ (`open = 1`),
attribute called ✓, attribute uncalled ✓, and the three FP examples ✓
(`open = sys.stdin` → rejected; a user `eval` method → rejected; `re.compile` held
in a variable → rejected). "never a compromise" is true — a rejected record never
executes (0 spawns, 0 dirs, 0 files, measured).

Gate docstring (module :3323-3382): every bullet checked against behaviour —
the 12-name forbidden set ✓ (the docstring list matches `_IO_EXEC_FORBIDDEN_CALLS`
exactly); "Load or Store" ✓; RC4(b) called-form ✓; RC5(b) any-attribute ✓; dunder
✓; `.modules` ✓; the 12 forbidden-module ids ✓; "A payload that does not parse is
also rejected" ✓ (`pre-gate: full_code does not parse (SyntaxError)`).
The FP paragraph's three examples are all verified ✓.
The residual enumeration names **five** owner-accepted classes — object-graph walks
without literal dunders (with the `__builtins__`-subscript parenthetical), runtime
string assembly, hostile pair stdin, allowlist power (`sys`), unreaped grandchildren
— and the surviving capability route is in two of them (§4.6) ⇒ the list is
truthful, not understated.
The top security block (3093-3150) is **byte-identical to iteration 2** (proved in
§4.4c) and its phrases remain true: "runtime-built names deferring the check to
exec-time" ✓ (the `f_globals['__builtins__']['eval']` route still passes),
"the gate reviews SOURCE STRUCTURE, not runtime behavior" ✓, "BLAST-RADIUS
LIMITATION, NOT A SECURITY BOUNDARY" ✓, owner date 2026-12-12 ✓, pilot-first rail ✓,
stage C ✓. **No sentence in the changed regions overclaims.**

### 4.6 (item 6) Adversarial re-probe (`qa_qc/reports/exec1b_iter3_qa_reprobe.py`,
`…_direction_and_residual.py`, `…_residual_class.py`, `…_residual_pre_existing.py`)

**The iteration-2 SECURITY_PROBES table re-checked** — every BLOCKED arm is still
blocked (with its original reason string, except the 3 reason-priority shifts listed
below: allowlist, forbidden-module Name, forbidden Name-call, dunder attribute,
unparseable, RC4(a) `.modules`, RC4(b) attribute-form call); the two ALLOWED-BENIGN
rows (`sys.argv`, `random.seed`) still gate `None`; the documented residuals are still
residual. The 3 reason-string shifts (D10, D11, D12) are **not** regressions — the
payload was blocked before and is blocked now, only the arm that fires first changed:
```
D10 alias of __import__ -> subprocess : iter-2 "dunder attribute access __name__" -> iter-3 "reference to forbidden callable '__import__'"
D11 alias of __import__ -> io.open    : iter-2 "forbidden module reference io"    -> iter-3 "reference to forbidden callable '__import__'"
D12 locals() alias -> builtins        : iter-2 "dunder attribute access __name__" -> iter-3 "reference to forbidden callable 'locals'"
```

**NEW alias shapes of my own (24):** tuple-unpacking `a, b = eval, open` → BLOCKED;
`(eval, exec)` → BLOCKED; `a = b = eval` → BLOCKED; `lambda: eval` → BLOCKED;
comprehension `[eval for _ in range(1)]` → BLOCKED; keyword-argument `f(open=1)` →
BLOCKED (the *value* path); `globals()['open']` → BLOCKED (`call to globals()`);
`getattr` chain → BLOCKED; `from builtins import open` / `import builtins` /
`from builtins import eval as e` → BLOCKED (allowlist); `sys.modules[...]` → BLOCKED
(RC4(a)); `re.compile` → BLOCKED (FP class, see §4.2); user `eval`/`open` methods →
BLOCKED (RC4(b)).

The shapes that still gate-pass are: (i) `__builtins__['eval']` / `__builtins__['eval']('2**10')`
/ `__builtins__['__import__']('os')` — **no capability**: in `__main__` the
`__builtins__` global is the builtins **module**, so the subscript raises
`TypeError: 'module' object is not subscriptable` (verified by running it); (ii)
`n = 'ev' + 'al'` — no callable is recovered (harmless); (iii) `d = {'open': 1}` — a
string key, not a reference (harmless); (iv) `sys.argv` — the documented allowlist
power; (v) a benign program.

**The one surviving CAPABILITY route** (crafted, harmless: `2**10`), proven
end-to-end through the real harness:
```
import sys, collections
def tracer(frame, event, arg):
    if event == 'call':
        b = frame.f_globals.get('__builtins__')
        if isinstance(b, dict):
            print(b['eval']('2**10'))
    return tracer
T = collections.namedtuple('T', 'a'); t = T(1)
sys.settrace(tracer); repr(t); sys.settrace(None)

gate verdict      : None
harness verdict   : ok=True reasons=[]      <- the record is judged FRESH: the capability really reaches the child
iteration-2 gate verdict (RC5 arms excised) : None     iteration-2 harness verdict : ok=True reasons=[]
```
This is **PRE-EXISTING** (identical gate verdict and identical capability at
iteration 2) and it falls squarely inside **two enumerated** owner-accepted classes
— "the allowlist's own power (sys)" (`sys.settrace`) and "reachable object-graph
walks … (which subsumes names recovered from `__builtins__`-style dict subscripts,
since RC5 rejects only the syntactic name and attribute forms)". ⇒ **flag, not a
finding.** The hostile-pair-stdin class is likewise unchanged and still real
(`ok=False reasons=['io-exec: pair 0 output mismatch (expected: x | got: import os)']`).

**⇒ No NEW undocumented escape class. Every surviving route is inside a documented,
owner-accepted class.**

---

## 5. Scope / byte-identity / EOL / coverage

* **Scope**: exactly the declared set — 9 modified tracked (module + 8 test files)
  and the untracked task file `tests/test_exec1b_io_exec.py`. Every other untracked
  path is a prior report or **my own** evidence under `qa_qc/reports/`. No task file
  was created, modified or deleted by me; **no commit** was made (`HEAD` = `aaa88af`).
* **Byte-identity**: the 8 pinned files are byte-identical to iteration 2 (§4.4b);
  the exec1b test file is append-only (§4.4a); the module delta is +46 lines inside
  the permitted regions (§4.4c). `tree_audit` independently confirms: 812 tracked
  files checked, only the 9 declared differ from HEAD.
* **EOL**: CR = 0 in every task file and every evidence artifact (my nine
  PowerShell-redirected artifacts — six JSONs and three logs — were normalised to
  LF; `tree_audit` EOL PASS over 51 text files).
* **Fences honoured**: no task file modified; evidence only under `qa_qc/reports/`;
  no commits; no write to `harvested_datasets/` or `harvester_state.db` (both
  untouched, timestamps unchanged); crafted payloads only (no real corpus code
  executed — the harness never saw corpus data); the base worktree was created with
  `git worktree add` (never `git stash`) and removed afterwards; no orphan process
  or temp dir left; the CA repo was not touched.
* **Coverage**: 16 RC5 acceptance probes + 11 no-over-rejection programs + 10 FP
  shapes + 24 new alias shapes + 62 iteration-2 payloads replayed + 4 M-proof
  variants + 45 iteration-2 tests re-executed + 35 iteration-2 B2–B8 checks +
  B1 byte-identity on two trees + RC1/RC4 mutation proofs + the full 1103-test
  suite = **my own 168 checks, all executed, all as recorded above**.

---

## 6. Falsification results

* **M-PROOF (my copy, 4 variants + honest tree)**: arm (a) excised → the 4
  bare-Name alias tests FAIL with `io-exec: pair 0 output mismatch (expected: a |
  got: )` (the coder's failure mode confirmed verbatim); arm (b) excised → the 2
  attribute-alias tests FAIL; both excised → **all 16** RC5 tests FAIL; honest tree
  16/16 green. The working copy was deleted.
* **Iteration-2 file at the iteration-3 module**: 45/45 green (the whole
  iteration-2 pin set still holds).
* **Regression direction**: 0 payloads went from blocked at iteration 2 to
  unblocked at iteration 3 (over the 62-payload corpus).
* **RC1 M-pin / RC4 M-gate** re-proved on my copies (10/10).
* All mutation copies and worktrees deleted; 0 orphans, 0 temp dirs.

---

## 7. Failures

**None.** FAILURES-1 (the bare-Name alias escape) is **CLOSED** by my own evidence:
every alias shape is rejected with a `pre-gate:` reason before any file is written
and before any process is spawned, the victim file is never created, the 16 new
tests are load-bearing in both arm directions, and the iteration-2 verification
still stands with zero regressions.

---

## 8. Flags for the auditor (explicitly NOT failures)

1. **`re.compile` / the conservative arm — my position: ACCEPT the conservative arm;
   do NOT special-case `re.compile` in v1.** Reasons, from measurement:
   (i) the corpus idiom `re.compile('x')` was **already quarantined at iteration 2**
   by RC4(b) (`pre-gate: attribute-form call to .compile() is forbidden`) — so
   special-casing it now would *relax* a verified iteration-2 behaviour, not
   preserve one; (ii) RC5(b)'s *incremental* cost over RC4(b) is limited to
   **uncalled** attribute references named like a forbidden builtin (`p = re.compile`)
   — a rare corpus idiom; (iii) a receiver-sensitive exception (`re.compile` allowed,
   `x.compile` rejected) would need an AST receiver check, would not cover
   `import re as r; r.compile`, and would create a new bypass-shaped inconsistency
   in the very arm that exists to close the alias class; (iv) the FP cost is already
   documented ("a quarantine reason, never a compromise") and the pilot-first rail
   is the operator backstop that measures it. If the pilot shows a material
   quarantine rate on real `io_pairs` records, the right place to revisit is stage C
   (allowlist + isolation), not a v1 gate exception. **My position: accept the
   conservative arm; record the pilot measurement point.**
2. **The surviving capability route is real** (`sys.settrace` + an allowlisted
   module's frame → `f_globals['__builtins__']['eval']` → the record is judged
   FRESH). It is **pre-existing** (identical at iteration 2) and **enumerated**
   ("the allowlist's own power (sys)" + "reachable object-graph walks … which
   subsumes names recovered from `__builtins__`-style dict subscripts"). Wording
   nuance for the auditor: the class is *named* "object-graph walks **without
   literal dunders**", while the surviving route uses a literal dunder **name**
   (`__builtins__`) — the parenthetical covers the mechanism, but the class NAME is
   narrower than the mechanism. Recommend the stage-C wording be tightened; no
   v1 code change is implied.
3. **The exact boundary of the conservative arms** (precision for the pilot):
   the arms match **Name/Attribute nodes**, so a method *definition* named `eval`
   that is never referenced, a parameter named `open` that is never referenced, a
   keyword-argument *name* `open=1` and a dict *key* `'open'` are **not** rejected;
   every *reference* to them is. The docstring's "the match is by NAME" is accurate
   for references; the auditor may want the pilot to watch `open`-as-a-local and
   `re.compile`-as-a-value, which are the two realistic quarantine triggers.
4. **Reason-string priority shifts** (3 payloads): D10/D11/D12 now report the RC5
   reason instead of the dunder/module reason. Consumers only pattern-match the
   `pre-gate: ` prefix (pinned), so no consumer breaks — but a pilot log-diff will
   show these three strings changing.
5. **Verification limit (stated, not hidden):** the byte-exact iteration-2 **module**
   text is not recoverable (never committed/stashed; no 640899-byte blob in the
   object store). The scope conclusion therefore rests on (a) the +46 hunk/anchor
   arithmetic, (b) the byte-exact iteration-2 *test file* being 45/45 green,
   (c) a 0-regression behavioural replay of the 62-payload iteration-2 corpus and
   (d) an identical 35/35 iteration-2 B2–B8 evidence re-run — not on a byte diff of
   the module. The iteration-2 *test file* and the 8 pinned files **were** proved
   byte-exact.
6. **Unreaped grandchildren** (documented residual, stage C) and the **non-Windows
   env branch** (`return {}`) remain unexecuted on this win32 host — unchanged.
7. **Real-corpus pilot behaviour (371 `io_pairs` records)** is NOT RUN — crafted
   fixtures only, per the fence; the pilot is the post-commit operator step and is
   where the FP cost of the conservative arms must be measured.

---

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 3: RC5 re-gate)
ROLE: QAQC
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 8fb5f9e
HEAD_AT_RETURN: aaa88af
TREE_AT_RETURN: 9 modified, 54 untracked (task file + coder/prior reports + MY evidence under qa_qc/reports/; no commit)
REPORT_PATH: qa_qc/reports/EXEC-1B_iter3_qa.md
BATTERY:
  pytest:           PASS 1103 passed, 1 skipped (157.10s / 134.89s, exit 0) — 1087 prior + 16 RC5
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0 (no verifier spelling in the help surface)
  scope:            CLEAN (9 modified tracked = the declared set; the only task-file change is the module + the appended exec1b test section)
  byte-identity:    CLEAN (test file append-only: first 872 lines = the byte-exact 36818-byte iter-2 file, 45/45 green; the 8 pinned files proved byte-identical to iter 2)
  eol:              CLEAN (CR=0 in every task file and every artifact; tree_audit EOL PASS over 49 text files)
PRIOR_ITEMS:
  - FAILURES-1 (RC5)   CLOSED — my own 16 probes: every bare-Name alias (h=__import__/e=eval/x=exec/f=open + 9 more), the attribute alias (h.eval), the dict-map alias and the Store-context (open=1) are rejected with "pre-gate: reference to forbidden callable '<id>' (alias-safe)" / "…attribute '.eval' (alias-safe)" — ZERO spawns, ZERO mkdtemp, victim file NOT created, on the spy path AND the real end-to-end path; M-proof on MY copy: arm (a) excised -> the 4 bare-Name tests FAIL ("io-exec: pair 0 output mismatch (expected: a | got: )", the coder's mode confirmed), arm (b) excised -> the 2 attribute tests FAIL (direction the coder did not prove), both excised -> all 16 FAIL, honest tree 16/16 green; the iteration-2 file (byte-exact 36818 B) is 45/45 green against the iteration-3 module; the 62-payload iteration-2 corpus replays with 0 regressions (28 newly blocked, 3 reason-priority shifts, 31 identical); no over-rejection (11 legit programs gate None, real happy path (True, []), RC4 control 3 passed); the residual enumeration is truthful (5 owner-accepted classes + the expanded FP class).
FIRSTHAND:
  1  RC5 acceptance       PASS — 16 own probes: pre-gate reason + 0 spawns + 0 mkdtemp + victim NOT created (spy and real path)
  2  No over-rejection    PASS — 11 legit programs gate None; real happy path (True, []); -k rc4 -> 3 passed; re.compile position measured (called form = RC4(b), already rejected at iter-2; uncalled form = RC5(b), new)
  3  M-proof re-run       PASS — V0 16 passed / V1 (arm a) 4 failed / V2 (arm b) 2 failed / V3 (both) 16 failed / V4 honest 16 passed
  4  No regression/scope  PASS — test file append-only (36818-byte prefix = the iter-2 file, 45/45 green); 8 pinned files byte-identical (blob+patch proof); module delta +46 lines confined to the comment region (+5) and the gate function (+41) by anchor arithmetic; B1 byte-identity TRUE vs a fresh f2d697d worktree; B2-B8 35/35 identical; RC1 M-pin + RC4 M-gate 10/10
  5  Truthful enumeration PASS — comment, docstring bullets, FP paragraph and the 5 residual classes all match observed behaviour; the top security block is byte-identical to iter-2; no overclaim
  6  Adversarial re-probe PASS — the iter-2 table still holds; 24 new alias shapes: 17 blocked, 7 gate-pass of which only the documented sys.settrace/frame route has capability, and it is PRE-EXISTING and enumerated
  7  Battery + hygiene    PASS — full suite, pyflakes, sentinel, help, tree_audit, CR scan (TOTAL CR=0), 0 orphans/temp dirs/victims, production data untouched, base worktree removed
SECURITY_PROBES:
  - import os / from pathlib / relative import / from subprocess import run / import subprocess as sp   BLOCKED (import allowlist) — unchanged reason strings
  - open() / exec() / eval() / getattr() / vars() / globals() / __import__('os') direct calls                BLOCKED (forbidden Name-call) — unchanged reason strings
  - (1).__class__ / ().__class__.__bases__                                                             BLOCKED (dunder attribute) — unchanged
  - os.listdir('.') without an import                                                                 BLOCKED (forbidden module Name) — unchanged
  - def broken(:                                                                                       BLOCKED (unparseable) — unchanged
  - sys.modules['nt']                                                                                  BLOCKED (RC4(a) .modules) — unchanged
  - obj.eval(...) / H().open(...)                                                                      BLOCKED (RC4(b) attribute-form call) — unchanged
  - h = __import__ / e = eval / x = exec / f = open / c = compile / g = getattr / gg = globals / v = vars / l = locals / sa = setattr / da = delattr / b = breakpoint   BLOCKED (RC5(a) bare Name, Load or Store) — NEW, 0 spawns / 0 dirs / no file
  - e = h.eval / m = {'eval': h.eval}                                                                  BLOCKED (RC5(b) any attribute reference) — NEW, 0 spawns / 0 dirs
  - open = 1 (Store context)                                                                           BLOCKED (RC5(a)) — NEW, documented FP class
  - a,b = eval,open / (eval,exec) / a=b=eval / lambda: eval / [eval ...] / f(open=1)                    BLOCKED (RC5(a)) — NEW
  - globals()['open'] / getattr chains / from builtins import ...                                      BLOCKED (forbidden Name-call / import allowlist)
  - re.compile('a') (called)                                                                            BLOCKED (RC4(b) — PRE-EXISTING since iter-2)
  - re.compile (uncalled)                                                                               BLOCKED (RC5(b) — NEW, documented FP class)
  - __builtins__['eval'] / __builtins__['eval']('2**10') / __builtins__['__import__']('os')             RESIDUAL (documented: __builtins__-subscript name recovery) — NO capability: in __main__ the builtins global is the MODULE, so the subscript raises TypeError
  - sys.settrace(tracer) + an allowlisted module's frame -> f_globals['__builtins__']['eval']          RESIDUAL (documented: "the allowlist's own power (sys)" + "reachable object-graph walks ... __builtins__-style dict subscripts") — capability REAL (record judged FRESH) and PRE-EXISTING (identical at iter-2)
  - hostile pair stdin data                                                                             RESIDUAL (documented: "hostile data smuggled through the pair stdin") — unchanged
  - sys.argv / random.seed / a benign program                                                          ALLOWED-BENIGN (allowlist power) — unchanged
FLAGS_FOR_AUDITOR:
  - re.compile / conservative-arm position: ACCEPT the conservative arm, DO NOT special-case re.compile in v1 — the called form was ALREADY quarantined at iter-2 by RC4(b); RC5(b) only newly quarantines the uncalled reference form; a receiver-sensitive exception would not cover `import re as r; r.compile` and would relax a verified iter-2 behaviour; the pilot-first rail is the measurement point (stage C is where a revisit belongs).
  - The surviving capability route (sys.settrace + an imported module's frame) is real, pre-existing and enumerated, but the class NAME "object-graph walks without literal dunders" is narrower than the mechanism (a literal dunder NAME is used) — wording tightening recommended for stage C; no v1 code change implied.
  - Exact arm boundary for the pilot: method DEFINITIONS, parameter names, keyword-argument names and dict keys are not Name nodes and are NOT rejected; only REFERENCES are — the realistic quarantine triggers to watch are `open` as a local and `re.compile` held in a variable.
  - Reason-string priority shifts on 3 payloads (D10/D11/D12) — still blocked, only the winning arm changed; consumers pattern-match the "pre-gate: " prefix only.
  - Verification limit: the byte-exact iteration-2 MODULE text is unrecoverable (never committed/stashed) — the scope conclusion rests on the +46 anchor arithmetic + the byte-exact iteration-2 TEST file (45/45 green) + a 0-regression 62-payload replay + an identical 35/35 B2-B8 re-run, not on a byte diff of the module.
  - Unreaped grandchildren and the non-Windows env branch remain unexecuted on this win32 host (documented residual / one-line else-branch).
UNVERIFIED:
  - Real-corpus pilot behaviour (371 io_pairs records, incl. the FP cost of the conservative arms) — ASSERTED (not executed): crafted fixtures only; the pilot is the post-commit operator step.
VERDICT: PASS
=== END RETURN ===
```
