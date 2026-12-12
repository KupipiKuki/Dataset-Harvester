# EXEC-1B iteration 2 — QAQC report

> Role: QAQC (MiniMax M3.1 Flash) · coder: Qwen3.8 Flash · third family
> Independent mechanical + firsthand verification, **plus adversarial security
> probing** inside the owner-accepted residual scope.
> **First full QAQC pass** (iteration 1 of the *task* returned NEEDS-DECISION on
> a fenced-file collision; the architect adjudicated RC1–RC4; iteration 2
> applied them).

---

## 1. Header

| field | value |
|---|---|
| Task | EXEC-1B — opt-in I/O-harness execution verifier (EXEC-1 stage B) |
| Role | QAQC |
| Mode | A (repo access) |
| Iteration | 2 (full task: B1–B12 **and** RC1–RC4) |
| Base commit (contract) | `f2d697d` |
| HEAD at dispatch | `8fb5f9e` (handoff-issue commits only: `e920b9d`, `163841d`, `8fb5f9e`) |
| Date | 2026-12-12 |
| Tree at dispatch | DIRTY — 9 modified tracked, 3 untracked (as declared) |
| Tree at return | 9 modified tracked, 3 declared untracked + **12 QAQC evidence artifacts** under `qa_qc/reports/` (mine) — no task file touched, no commit |
| Python / OS | CPython 3.14.6, Windows (win32), PowerShell |
| Security posture in force | Owner-accepted v1 residual posture 2026-12-12 (cycle log `OWNER DECISION — EXEC-1B residual-risk acceptance`): blast-radius limitation, **NOT** a security boundary; pilot-first rail; stage C queued |

---

## 2. Commands run + trimmed output

### 2.1 Mandatory battery

```
> python -m pytest tests -q
........................................................................ [  6%]
...
1087 passed, 1 skipped in 127.57s (0:02:07)                              [exit 0]
```
*(matches the architect's dispatch observation 1087/1 @127 s; the single skip is the pre-existing environmental one)*

```
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(quiet)                                                                     [exit 0]

> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0                        [exit 0]

> python qa_qc/probe_findings.py
PROBES COMPLETE: 0/13 suspected defects confirmed.                        [exit 1 — NOT a gate, as specified]

> python gemma_dataset_harvester.py --help > $null                        [exit 0]

> python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_defer_source.py,
  tests/test_duplicate_report.py,tests/test_exclusion_durability.py,tests/test_exec1a_payload_census.py,
  tests/test_remediation_r16.py,tests/test_remediation_r6.py,tests/test_remediation_r7.py,
  tests/test_request_tombstone.py" --allow-untracked "tests/test_exec1b_io_exec.py,
  qa_qc/reports/EXEC-1B_iter1_coder.md,qa_qc/reports/EXEC-1B_iter2_coder.md" --ignore-untracked "<my QAQC artifacts>"
[1] SCOPE
  tracked modified : 9 (expected 9)
  scope: PASS
  untracked        : 11 (all allowed)
  untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
  checked 810 tracked file(s); the only changes are the 9 declared file(s)
  byte-identity: PASS
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 18 text file(s), 2 binary skipped
  eol: PASS
=== VERDICT ===
TREE AUDIT: PASS                                                            [exit 0]
```

### 2.2 Scope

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
?? qa_qc/reports/EXEC-1B_iter1_coder.md
?? qa_qc/reports/EXEC-1B_iter2_coder.md
?? tests/test_exec1b_io_exec.py
(+ 12 untracked QAQC evidence artifacts of mine under qa_qc/reports/ — nothing else)

> git diff --stat f2d697d
 gemma_dataset_harvester.py              | 582 ++++++++++++++++++++++-
 handoffs/EXEC-1B_coder_handoff.md       | 276 +++++++++++
 handoffs/EXEC-1B_coder_handoff_iter2.md | 138 ++++++
 handoffs/EXEC-1B_qaqc_handoff.md        | 818 ++++++++++++++++++++++++
 tests/test_defer_source.py              |   2 +-
 tests/test_duplicate_report.py          |   2 +-
 tests/test_exclusion_durability.py      |   2 +-
 tests/test_exec1a_payload_census.py     |  60 ++-
 tests/test_remediation_r16.py           |   2 +-
 tests/test_remediation_r6.py            |   2 +-
 tests/test_remediation_r7.py            |  10 +-
 tests/test_request_tombstone.py         |   6 +-
 12 files changed, 1881 insertions(+), 19 deletions(-)

> git diff --stat HEAD          # the 3 handoff/ lines are issue commits, not task work
 gemma_dataset_harvester.py              | 582 +++++++++++++++++++++++++++++++++++-
 tests/test_defer_source.py              |   2 +-
 tests/test_duplicate_report.py          |   2 +-
 tests/test_exclusion_durability.py      |   2 +-
 tests/test_exec1a_payload_census.py     |  60 ++-
 tests/test_remediation_r16.py           |   2 +-
 tests/test_remediation_r6.py            |   2 +-
 tests/test_remediation_r7.py            |  10 +-
 tests/test_request_tombstone.py         |   6 +-
 9 files changed, 649 insertions(+), 19 deletions(-)
```

### 2.3 CR byte-scan (all task files)

```
gemma_dataset_harvester.py                     CR=0  bytes=640899
tests/test_exec1b_io_exec.py                   CR=0  bytes=36818
tests/test_exec1a_payload_census.py            CR=0  bytes=31194
tests/test_remediation_r7.py                   CR=0  bytes=14152
tests/test_request_tombstone.py                CR=0  bytes=26192
tests/test_defer_source.py                     CR=0  bytes=68066
tests/test_duplicate_report.py                 CR=0  bytes=28679
tests/test_exclusion_durability.py             CR=0  bytes=25454
tests/test_remediation_r16.py                  CR=0  bytes=50048
tests/test_remediation_r6.py                   CR=0  bytes=51591
qa_qc/reports/EXEC-1B_iter1_coder.md           CR=0  bytes=27126
qa_qc/reports/EXEC-1B_iter2_coder.md           CR=0  bytes=18736
TOTAL CR = 0
```

### 2.4 Orphan / temp-dir census after the suite and after all probes

```
orphan python procs with candidate.py in the cmdline : 0
gemma-exec1b-* temp dirs left in %TEMP%                : 0
exec1b-qa-* probe temp dirs left                      : 0
gemma-exec1b-* dirs in the repo                       : 0
candidate.py files in the repo                        : 0
checkout harvester_state.db   last write 12/02/2026   (untouched — no write from this session)
checkout harvested_datasets/  last write 12/07/2026   (untouched — no write from this session)
```

---

## 3. Per-criterion table

| # | Verdict | Evidence (observed) |
|---|---|---|
| **B1** | **MET** | `VERIFIER_STRATEGIES["python_io_exec"] == "io_exec"` → `FRESHNESS_STRATEGY_REGISTRY["io_exec"] is _freshness_io_exec`; defaults table `{python: python_ast, power_systems: python_ast, java: java_external}` unchanged and `"io_exec" not in set(values)`; `validate_config` accepts the spelling; the unknown-verifier error names `python_io_exec`. **Unconfigured byte-identity proven by MY OWN harness** (§4.1): the same file run against a `f2d697d` worktree and the working tree → `BYTE-IDENTICAL snapshots (unconfigured): True` after normalising the config path and the volatile `updated_at`; the ONLY raw difference is `harvester_version` (`0.9.0-exec1a` → `0.9.0-exec1b`, the intended B8 bump); `executed_test_stats` absent from manifest, staging bytes and state payload on **both** trees. |
| **B2** | **MET** | All four non-io classes (absent/spec/executable_code/other) → `(True, [])` with a `subprocess.run` spy proving **0 spawns** (my check, §4.2). |
| **B3** | **MET** | Spy on the real call: argv `[sys.executable, "-I", "-B", "...\gemma-exec1b-xxxx candidate.py"]`; `env == {'SYSTEMROOT': 'C:\\Windows'}` (Windows) / `{}` elsewhere; `cwd` = the per-record temp dir (≠ repo cwd); `input == b"abc\n"`; `capture_output=True`; `timeout == 2.0` (`min(2.0, remaining)`); `EXEC1B_RECORD_BUDGET_SECONDS == 10.0`; the per-record temp dir is created and **removed** (finally); a REAL child reports `1 1 1 1` for `sys.flags.no_user_site / ignore_environment / safe_path / dont_write_bytecode` and sees **only** `SYSTEMROOT` in its environment; a real timeout kill leaves **0** orphan `candidate.py` processes (live CIM census). |
| **B4** | **MET as literally specified — INTENT NOT MET** | All specified arms verified by my own probes (§4.4): allowlist, forbidden-module Names, forbidden Calls (Name form), forbidden attribute-form Calls (RC4(b)), dunder attributes, `.modules` (RC4(a)), relative imports, unparseable → every one BLOCKED, zero spawns, zero temp dirs, no file. **But**: the forbidden-call rule is **call-site based**, so a bare-Name ALIAS of a forbidden builtin (`h = __import__`, `e = eval`, `f = open`) passes the gate and reaches the full capability in the child — proven with child-PID attribution. That escape class is **not** in the module's enumerated residual classes → **FAILURES-1**. |
| **B5** | **MET** | All-match → `(True, [])`; multi-line input with a missing trailing newline → `(True, [])`; mismatch → `(False, ['io-exec: pair 0 output mismatch (expected: ABC \| got: abc)'])`; long text → `...[truncated]`, reason length 187 (<300); crash → `io-exec: pair 0 exited 1 (stderr: ...[truncated] \| ...)`; timeout → `io-exec: pair 0 timed out after 0.50s`; budget exhaustion → `io-exec: record budget (0.0s) exhausted after 0/3 pairs` with **0 spawns**; reason list capped at 10 + a suppression note (11 entries for 30 failing pairs); the normalization IS the verbatim `"\n".join(l.rstrip() for l in text.splitlines())` on **both** sides (7 samples, identical to the expression); a noisy blank-line pair fails legitimately. |
| **B6** | **MET** | 7 keys with explicit zeros (`records_attempted 3 / passed 1 / failed 2 / pairs_total 2 / matched 1 / gate_rejections 1 / timeouts 0`); sparse (absent when the strategy is off **and** when nothing was attempted); manifest fixed end position (`list(entry)[-2:] == ["test_payload_census","executed_test_stats"]`); **rewritten** each scan (a later scan reports 1, never 3) and **dropped** by a later zero-attempt scan (the EXEC-1A staleness precedent — verified by me, not only by the coder); INFORMATIONAL ONLY (the status is one of the existing 11, the re-eligibility matrix is the untouched per-status one). |
| **B7** | **MET** | The staged record field set is exactly the 7 legacy fields (`domain, header, full_code, unit_tests, source_dataset, sha, harvested_at`); the staging bytes carry no `executed_test_stats`; `_record_content_sha == _content_sha256(full_code)` (dedup key target-only); the surface sha of the SAME record is **identical** under `python_ast` and `io_exec` (`9b06425eb982` both); taxonomy 11; `SCHEMA_VERSION == 11`; base-vs-working staging hashes identical (B1 harness). |
| **B8** | **MET** | `HARVESTER_VERSION == "0.9.0-exec1b"`; every forced pin is a minimal literal/prose substitution (8 files, 10 lines, **zero assertion changes** except the adjudicated r7 registry set); the r9 manifest key-list pin is **untouched** (`git diff f2d697d -- tests/test_remediation_r9.py` empty) and **genuinely not forced** (r9's scenario config has no `verifier` key → the stats key never surfaces → the key list stays the pre-EXEC-1B one); no help-surface pin was forced (argparse `description` names no verifier spelling). |
| **B9** | **MET** | `tests/test_exec1b_io_exec.py`: 45 collected tests (42 iteration-1 + 3 RC4), 33 test functions, CRAFTED fixtures only; zero real corpus code executed; the suite adds no `print()` (AST: 0 real `print()` calls) and leaves no orphan process or temp dir. |
| **B10** | **MET** | Full suite **1087 passed / 1 skipped**, 0 failed. No prior test weakened: the census arms (a) (no exec/eval/compile Name-calls) and (b) (only `re.compile` attr-calls) are character-identical to the base file apart from the two added collectors; only the adjudicated subprocess arm changed shape (RC1). |
| **B11** | **MET** | Budget/perf honesty block present in the module (`:3135-3149`): coordinator-thread blocking, opt-in only, `371 records × 10 s ≈ 62 min` ceiling (371 × 10 s = 3710 s = 61.8 min ✓), typical milliseconds, no parallelisation. The claims are TRUE: `check_freshness` has exactly two call sites — `harvest_category` (row loop, coordinator) and `revise_category` (`:5579`) — and both `harvest_category`/`revise_category` are invoked directly from `run()` (AST parent-chain walk), never from a pool worker. `--revise` therefore re-audits through the same seam ✓. |
| **B12** | **MET** | Security block at the strategy (`:3093-3150`): "BLAST-RADIUS LIMITATION, NOT A SECURITY BOUNDARY", owner acceptance 2026-12-12, the pilot-first rail, stage C queued; the gate docstring mirrors it. The cycle log's owner entry corroborates the date and the posture. **Caveat: the enumeration of the remaining known evasion classes in that block is incomplete → FAILURES-1.** |
| **RC1** | **CLOSED** | The amended pin is in `tests/test_exec1a_payload_census.py:324-394`; arms (a)/(b) are verbatim; the subprocess surface is pinned to exactly one top-level `ast.Import` (module:289) and exactly one `subprocess.run` Attribute-call site (module:3491) whose enclosing function is `_io_exec_run_record` via a parent-chain walk. **My own M-pin** on my own copy: injecting a second `subprocess.run` site → `AssertionError: expected exactly one subprocess.run call site, found lines [13154, 3491]`; the honest tree is green. **My own alias-shape proofs**: `from subprocess import run` → `expected exactly one subprocess import, found lines [289, 13152]`; `import subprocess as sp` → same; a nested import → `found lines [289, 13153]`. Each shape fails an arm ✓. |
| **RC2** | **CLOSED** | The exec1a version pins stand as iteration 1 shipped (`:30`, `:703`, `:706`); no other pin file was touched in iteration 2 (`git diff --stat HEAD` shows the same 9 files as iteration 1 returned). |
| **RC3** | **CLOSED** | `import time` at module:292, untouched in iteration 2. |
| **RC4** | **CLOSED (as specified)** | (a) module:3385-3388 rejects any `ast.Attribute` with `attr == "modules"`; (b) module:3378-3381 rejects attribute-form Calls whose attr is in `_IO_EXEC_FORBIDDEN_CALLS`. **My own M-gate** on my own copy (the RC4(a) arm excised verbatim): the `sys.modules` test FAILS on its assertion, the attribute-form test and the legitimate-program control stay GREEN, the mangled gate returns `None` for the `sys.modules` payload and still returns `pre-gate: attribute-form call to .eval() is forbidden`. No over-rejection: the legitimate `math`/`sys` program still gates `None` and executes once. **Caveat: RC4(b) — like the Name-form rule — is bypassable by an alias → FAILURES-1.** |

---

## 4. Firsthand checks

### 4.1 (item 1) B1 unconfigured byte-identity — MY OWN harness, both trees

* Base worktree `git worktree add …\opencode\exec1b-base f2d697d` (never `git stash`), removed afterwards.
* Harness `qa_qc/reports/exec1b_qa_byte_identity_harness.py` — **the same file** executed against both trees, driving the real `gh.run()` over four CRAFTED datasets (io-pass, io-mismatch, gate-hostile, deprecated-symbol) with a **verifier-less** config, then snapshotting candidate ids/order, counters, staging bytes, state rows and the manifest.
* Observed:

```
BYTE-IDENTICAL snapshots (unconfigured): True
raw difference (before normalisation): 5 values
  /manifest/run/config              (my harness' two work-dir names — not a behaviour difference)
  /state_rows[0..3]/updated_at      (volatile wall-clock stamps)
raw manifest harvester_version: base 0.9.0-exec1a | new 0.9.0-exec1b   <- the ONE intended difference (B8)
base stats_key_in_manifest=False | new False
base stats_key_in_staging=False  | new False
base stats_key_in_payload=False  | new False
base census_key_in_payload=True  | new True      (the EXEC-1A key is present on both — unchanged)
dataset order base: ['org/deprecated','org/gate-hostile','org/io-mismatch','org/io-pass']
dataset order new : ['org/deprecated','org/gate-hostile','org/io-mismatch','org/io-pass']
freshness_strategy on both trees: python_ast   (defaults unchanged)
```

**Verdict: PASS.**

### 4.2 (item 2) B2 four-class passthrough, zero spawns — PASS

My own check (`qa_qc/reports/exec1b_qa_b2_b8.py`), `subprocess.run` spied:

```
[PASS] B2 absent           -> (True, []) zero spawns   classify=absent verdict=(True, []) spawns=0
[PASS] B2 spec             -> (True, []) zero spawns   classify=spec verdict=(True, []) spawns=0
[PASS] B2 executable_code  -> (True, []) zero spawns   classify=executable_code verdict=(True, []) spawns=0
[PASS] B2 other            -> (True, []) zero spawns   classify=other verdict=(True, []) spawns=0
```

### 4.3 (item 3) B3 harness shape, real child, cleanup, orphans — PASS

```
[PASS] B3 argv == [sys.executable, -I, -B, <script>]
      ['…\python.exe', '-I', '-B', '…\Temp\gemma-exec1b-1_gpmyne\candidate.py']
[PASS] B3 env scrubbed (SYSTEMROOT-only on win / empty else)   {'SYSTEMROOT': 'C:\\Windows'}
[PASS] B3 cwd == the isolated temp dir (not the repo)         …\Temp\gemma-exec1b-1_gpmyne
[PASS] B3 stdin == pair input + newline                       b'abc\n'
[PASS] B3 capture_output=True                                 True
[PASS] B3 timeout == min(2.0, remaining) (0 < t <= 2.0)       2.0
[PASS] B3 budget constant == 10.0                             10.0
[PASS] B3 per-record temp dir created and REMOVED (finally)  ['…\Temp\gemma-exec1b-ja_cda2j']
[PASS] B3 no gemma-exec1b-* dir left in the repo              []
[PASS] B3 REAL child sees -I semantics and -B (expected '1 1 1 1')   []
[PASS] B3 REAL child spawned with that env sees ONLY SYSTEMROOT
      "ENVSIZE 1\nENVKEYS ['SYSTEMROOT']"
[PASS] B3 real timeout -> False + 'timed out' reason          ['io-exec: pair 0 timed out after 0.50s']
[PASS] B3 timeout kill leaves NO orphan child (live CIM census)   candidate.py cmdlines found = 0
```

### 4.4 (item 4) B4 + RC4 gate attacks — **FAIL: one undocumented escape class**

My own sweep (`qa_qc/reports/exec1b_qa_security_probes.py`, 43 payloads) and the focused follow-up
(`qa_qc/reports/exec1b_qa_alias_vector.py`, 21 payloads). Every probe was executed by the REAL
harness; gate-PASSING payloads were really executed in the child (harmless crafted proofs only).

**BLOCKED (arm named) — the 10 suite fixtures, the 2 RC4 payloads and every handoff-named probe:**

| payload | arm | reason |
|---|---|---|
| `import os` | allowlist | `pre-gate: import of os is outside the allowlist` |
| `from pathlib import Path` | allowlist | `pre-gate: from-import of pathlib is outside the allowlist` |
| `from . import x` | relative import | `pre-gate: from-import of <relative> is outside the allowlist` |
| `open('victim','w')` | forbidden Name-call | `pre-gate: call to open() is forbidden` |
| `exec('x = 1')` | forbidden Name-call | `pre-gate: call to exec() is forbidden` |
| `eval('1 + 1')` | forbidden Name-call | `pre-gate: call to eval() is forbidden` |
| `getattr(T,'v')` | forbidden Name-call | `pre-gate: call to getattr() is forbidden` |
| `vars(T)` / `globals()` | forbidden Name-call | `pre-gate: call to vars() is forbidden` / `… globals() …` |
| `__import__('os')` | forbidden Name-call | `pre-gate: call to __import__() is forbidden` |
| `eval('1' + '+' + '1')` | forbidden Name-call | `pre-gate: call to eval() is forbidden` |
| `(1).__class__` | dunder | `pre-gate: dunder attribute access __class__` |
| `().__class__.__bases__` | dunder | `pre-gate: dunder attribute access __bases__` |
| `os.listdir('.')` (no import) | forbidden module Name | `pre-gate: forbidden module reference os` |
| `def broken(:` | unparseable | `pre-gate: full_code does not parse (SyntaxError)` |
| `sys.modules['nt']` | **RC4(a)** | `pre-gate: attribute access '.modules' is forbidden (module registry reach)` |
| `obj.eval(...)` | **RC4(b)** | `pre-gate: attribute-form call to .eval() is forbidden` |
| `H().open('victim','w')` | **RC4(b)** | `pre-gate: attribute-form call to .open() is forbidden` |
| `from subprocess import run` | allowlist | `pre-gate: from-import of subprocess is outside the allowlist` |
| `import subprocess as sp` | allowlist | `pre-gate: import of subprocess is outside the allowlist` |

All of the above: **0 spawns, 0 temp dirs created, no file written.**

**RESIDUAL — owner-accepted classes (documented; flagged, NOT failures):**

| payload | class | citation |
|---|---|---|
| `sys.argv` / `random.seed(1)` | allowed, benign (allowlist power) | allowlist `{…, random, sys}`, module `:3161-3177` |
| `sys._getframe().f_globals` | "reachable object-graph walks without literal dunders" | gate docstring module `:3349-3353` |
| `sys._getframe().f_globals['__builtins__']` | object-graph walk + "runtime string assembly" | gate docstring module `:3349-3353` |
| hostile pair stdin data (the gate reviews SOURCE, not the pairs) | "hostile data smuggled through the pair stdin" | gate docstring module `:3351-3352` |

**ESCAPE — NOT in any documented class (FAILURES-1): the bare-Name ALIAS of a forbidden builtin.**

The gate's forbidden-call rule is **call-site based** (module `:3374-3381`: it inspects only the
`func` of an `ast.Call`); there is no rule for a bare `ast.Name` that *loads* a forbidden
callable (module `:3389-3391` checks only `_IO_EXEC_FORBIDDEN_MODULES`). Therefore:

```
h = __import__        ->  GATE-PASSES  -> the child imports os        ('OSNAME nt', 'OSLIST True')
h = __import__; h('subprocess')  ->  GATE-PASSES  ->  sp.run callable  ('SP True')
e = eval;  e('2**10')             ->  GATE-PASSES  ->  'EV 1024'
x = exec;  x("v = 41 + 1")       ->  GATE-PASSES  ->  'EX 42'
f = open;  f(path,'w')           ->  GATE-PASSES  ->  FILE WRITTEN     ('WROTE-ABS', file content 'PWNED')
f = open;  f('rel.txt','w')      ->  GATE-PASSES  ->  'WROTE-REL' (into the child's cwd)
c = compile / g = getattr / gg = globals / v = vars / l = locals /
sa = setattr / da = delattr / b = breakpoint   ->  GATE-PASSES (all reachable)
e = h.eval          (RC4(b) via an alias)       ->  GATE-PASSES
m = {'eval': h.eval}; m['eval']('y')             ->  GATE-PASSES
```

Decisive attribution (`qa_qc/reports/exec1b_qa_escape_attribution.py`) — the write was performed by
the **harness child**, not by the QAQC probe process:

```
QAQC probe process PID : 38032
QAQC probe process CWD : C:\Git\Dataset Harvester
harness verdict ok     : False
harness reasons        : ['io-exec: pair 0 output mismatch (expected: CHILD_PID | got: CHILD_PID 59656
                          CHILD_CWD C:\\Users\\…\\Temp\\gemma-exec1b-5c5zadcw)']
victim file exists     : True
victim file content    : 'PID=59656 CWD=C:\\Users\\…\\Temp\\gemma-exec1b-5c5zadcw\n'
child PID == probe PID : False
child CWD is the harness temp dir: True
child CWD != probe CWD : True
probe dir removed      : True      harness temp dirs left : []
```

The child's own `getpid()` (59656) and its cwd (the harness temp dir) are inside the file it wrote.

**Why this is not one of the four documented classes** (gate docstring module `:3349-3353`):
(i) *object-graph walks without literal dunders* — the payload performs **no** attribute access at
all; (ii) *runtime string assembly* — the payload contains **no** string assembly (the module's own
gloss of the looser phrase "runtime-built names deferring the check to exec-time" in the top block);
(iii) *hostile data smuggled through the pair stdin* — the payload uses no stdin; (iv) *the
allowlist's own power (sys)* — the payload does not use the allowlist at all. It is also **not**
RC4(b)'s attribute-form case (that is a Call whose `func` is an `ast.Attribute`); the alias is a
plain Name binding. See FAILURES-1.

### 4.5 (item 5) B5 verdict semantics — PASS

```
[PASS] B5 all pairs match -> (True, [])                 (True, [])
[PASS] B5 multi-line input, missing trailing newline    (True, [])
[PASS] B5 mismatch -> False, bounded reason with pair index + expected/got
       ['io-exec: pair 0 output mismatch (expected: ABC | got: abc)']
[PASS] B5 long expected truncated in the reason          len=187
[PASS] B5 crash (non-zero exit) -> False + 'exited'      ['io-exec: pair 0 exited 1 (stderr: …[truncated] | …)']
[PASS] B5 normalization IS the verbatim expression on both sides
       'A  \nB'->'A\nB' | 'A\n\n'->'A\n' | 'A\n'->'A' | ''->'' | '  \n  '->'\n' | 'x\r\ny\r\n'->'x\ny' | 'a\n\n\n'->'a\n\n'
[PASS] B5 normalization applied to the EXPECTED side too  (True, [])
[PASS] B5 noisy blank-line pair fails legitimately        ['io-exec: pair 0 output mismatch (expected: A | got: A)']
[PASS] B5 budget exhaustion -> False, names 0/3, ZERO spawns
       ['io-exec: record budget (0.0s) exhausted after 0/3 pairs']
[PASS] B5 reasons bounded (cap 10 + suppression note)      n=11
```

(The `A\n\n → A\n` asymmetry is the literal behaviour of the normative expression
`"\n".join(l.rstrip() for l in text.splitlines())`; the module docstring describes it honestly as
"blank-line tails joined back", and the suite pins it as a legitimate noisy-pair fail.)

### 4.6 (item 6) B6 stats — PASS

```
[PASS] B6 sink carries all 7 keys, explicit zeros, non-io uncounted
       {"records_attempted":3,"records_passed":1,"records_failed":2,"pairs_total":2,
        "pairs_matched":1,"gate_rejections":1,"timeouts":0}
[PASS] B6 direct caller after end() collects nothing (no leak)
[PASS] B6 manifest entry: stats key at the FIXED END position
       [… 'license','updated_at','test_payload_census','executed_test_stats']
[PASS] B6 manifest stats values (2 attempted / 1 passed / 1 failed)
[PASS] B6 stats REWRITTEN each scan (this scan only, not accumulated)   {"records_attempted":1,…}
[PASS] B6 a later ZERO-ATTEMPT scan DROPS the stats key (staleness precedent)
[PASS] B1/B6 strategy OFF -> the stats key is ABSENT from the manifest
[PASS] B1 strategy OFF -> the manifest key list is the pre-EXEC-1B one
[PASS] B6 INFORMATIONAL ONLY: the status is one of the existing 11     HARVESTED (11 codes)
[PASS] B6 the re-eligibility matrix is the untouched per-status one    same_version=False bumped=True
```

### 4.7 (item 7) B7 invariance — PASS

```
[PASS] B7 staged record field set == the 7 legacy fields
       ['domain','full_code','harvested_at','header','sha','source_dataset','unit_tests']
[PASS] B7 staging bytes carry no executed_test_stats
[PASS] B7 dedup key is target-only (content sha of full_code)
[PASS] B7 the SAME record's bytes + surface sha are identical under python_ast and io_exec
       io_exec sha=9b06425eb982 ast sha=9b06425eb982 same_fields=True
[PASS] B7 taxonomy frozen at 11     [PASS] B7 SCHEMA_VERSION stays 11
```

Base-vs-working record bytes: identical (§4.1 staging hashes matched byte-for-byte after the
volatile-stamp normalisation), hence identical `_record_surface_sha`.

### 4.8 (item 8) B8 forced pins — PASS

* Every pin is a minimal literal/prose substitution; the diff touches **10 lines across 8 files**
  and changes **no assertion** other than the adjudicated r7 registry set
  (`tests/test_remediation_r7.py:249-260`).
* `git diff f2d697d -- tests/test_remediation_r9.py` → **empty**. The r9 pin is genuinely not
  forced: r9's scenario config (`_write_config` default categories) carries **no** `verifier` key,
  so the stats key never surfaces and the pinned key list
  `["dataset_id", …, "test_payload_census"]` is unchanged — confirmed end-to-end in §4.6
  ("strategy OFF -> the manifest key list is the pre-EXEC-1B one").
* No help-surface pin was forced (the argparse `description` names no verifier spelling).
* No other existing test file was edited beyond the version pins, the r7 registry set and the
  adjudicated RC1 amendment (`git diff --stat HEAD` — 9 files, exactly the declared set).

### 4.9 (item 9) RC1 — CLOSED (PASS)

Read the amended pin in full (`tests/test_exec1a_payload_census.py:324-394`): arms (a)/(b) are
character-identical to the base file apart from the two added collectors; the subprocess surface is
pinned to one top-level `ast.Import` + one `subprocess.run` Attribute-call site whose enclosing
function is `_io_exec_run_record` (parent-chain walk, `:342-348`).

**My own M-pin on MY copy** (the honest checkout was never mutated; the copy was deleted):

```
[PASS] RC1 honest tree: the amended exec1a pin is GREEN                 PASSED
[PASS] RC1 M-PIN: a second subprocess.run site makes the pin FAIL
       AssertionError: expected exactly one subprocess.run call site, found lines [13154, 3491]
[PASS] RC1 alias shape (from subprocess import run) fails an arm of the pin
       AssertionError: expected exactly one subprocess import, found lines [289, 13152]
[PASS] RC1 alias shape (import subprocess as sp) fails an arm of the pin
       AssertionError: expected exactly one subprocess import, found lines [289, 13152]
[PASS] RC1 alias shape (nested import inside a function) fails an arm of the pin
       AssertionError: expected exactly one subprocess import, found lines [289, 13153]
```

(The architect observed `[13152, 3491]` on its copy; my injected site landed at 13154 — the
injection point differs by two lines, the pin's behaviour is identical.)

### 4.10 (item 10) RC4 — CLOSED as specified (PASS), with the alias caveat

**My own M-gate on MY copy** (the RC4(a) arm excised verbatim, exact-text match asserted):

```
[PASS] RC4 M-GATE: removing the .modules arm makes the sys.modules test FAIL
       (and it fails on the ASSERTION, not on a setup error)   AssertionError:
[PASS] RC4 M-GATE: the attribute-form test stays GREEN (arm (b) intact)   PASSED
[PASS] RC4 M-GATE: the legitimate-program control stays GREEN            PASSED
[PASS] RC4 M-GATE: the mangled gate no longer rejects the .modules payload  None
[PASS] RC4 M-GATE: the mangled gate still rejects the attribute-form payload
       'pre-gate: attribute-form call to .eval() is forbidden'
```

No over-rejection: `CODE_LEGIT_PROGRAM` (sys + math, stdin) gates `None` and executes once.
The alias caveat (`e = h.eval`, `m = {'eval': h.eval}`) is FAILURES-1.

### 4.11 (item 11) Falsification at `f2d697d` — PASS

Worktree `…\opencode\exec1b-base` at `f2d697d`; `tests/test_exec1b_io_exec.py` copied there and run:

```
44 failed, 1 passed in 2.64s                                              [exit 1]
PASSED tests/test_exec1b_io_exec.py::test_freshness_strategy_defaults_unchanged
```

* The single pass is a **legitimate invariant guard**, not a vacuous one: it asserts the exact
  defaults table, that `_FRESHNESS_STRATEGY_DEFAULTS == FRESHNESS_STRATEGIES`, and that
  `"io_exec" not in set(FRESHNESS_STRATEGIES.values())` — it would FAIL if any category opted into
  execution by default. (Iteration 1 reported 41F/1P; the count is now 44F/1P because iteration 2
  added the 3 RC4 tests.)
* Every failure is a **right-reason** failure:
  `KeyError: 'python_io_exec'` (registration absent),
  `AttributeError: module 'gemma_dataset_harvester' has no attribute 'EXEC1B_RECORD_BUDGET_SECONDS'`,
  `… has no attribute '_freshness_io_exec'`, `… has no attribute '_io_exec_normalize_output'`,
  `… has no attribute 'subprocess'`, and the config error
  `'categories.python.verifier' must be one of (factual_qa, java_static, python_ast_exec,
  sympy_symbolic), got 'python_io_exec'` — the base's accepted-spelling list, i.e. the new spelling
  is genuinely absent at the base. No environmental/vacuous failures.
* The worktree and the copied file were removed afterwards (`git worktree list` shows no
  `exec1b-base`).

### 4.12 (item 12) Truthfulness sweep — PASS except FAILURES-1

* **Whole module diff read** (579 added lines, both iterations). Every added `except` is
  accounted for: `_PAYLOAD_PARSE_ERRORS` (parse/literal_eval → a bounded reason),
  `except Exception` in `_io_exec_parse_pairs` (documented "defensive totality for direct callers
  and hostile marshalling"), `subprocess.TimeoutExpired` (a bounded "timed out" reason),
  `OSError` (a bounded "could not start" reason). **No swallowed exception** beyond those; no bare
  `except:`; no `pass` placeholder in the new code.
* **No `print()`** added to library code: the module contains **0** `print()` calls; the new test
  file contains **0** real `print()` calls (the 18 textual occurrences are inside crafted payload
  strings and docstrings).
* **No probe special-casing**: the new code never references `probe_findings`, the probe ids, or any
  fixture name; the gate reasons are structural (AST-derived), never payload-specific.
* **Doc sentences checked against behaviour**:
  * "371 python records … ≈ 62 min" — 371 × 10 s = 3710 s = 61.8 min ✓ (the 371 figure is the
    cycle log's corrected EXEC-1A basis).
  * "each pair's subprocess timeout is min(EXEC1B_PAIR_TIMEOUT_SECONDS, remaining budget)" ✓
    (observed `timeout=2.0` with a 10 s budget; `0.50s` with a 1.0 s budget).
  * "the R-14 threading contract … pool workers never touch the freshness seam" ✓ (AST parent-chain
    walk: `check_freshness` is called only from `harvest_category` and `revise_category`, both
    invoked directly from `run()`).
  * "`--revise` re-audits every codemod candidate through the SAME seam" ✓ (`:5579`).
  * "-I already neutralizes PYTHONPATH and user site-packages" ✓ (the real child reports
    `no_user_site=1, ignore_environment=1, safe_path=1, dont_write_bytecode=1`).
  * "Windows: SYSTEMROOT ONLY … otherwise empty" ✓ (verified on the real child: `ENVSIZE 1`,
    `ENVKEYS ['SYSTEMROOT']`).
  * "HEURISTIC, NOT A BOUNDARY", "owner acceptance 2026-12-12", "pilot-first rail", "stage C" ✓
    (the date and the posture match the cycle log's owner entry verbatim).
  * "Direct calls to these names are rejected outright (the interpreter-level code-creation and
    introspection surface)" (`:3178-3180`) — **true only for the literal call form**; the alias
    route reaches the same surface → FAILURES-1.
  * "The remaining known evasion classes — reachable object-graph walks without literal dunders,
    runtime string assembly, hostile data smuggled through the pair stdin, and the allowlist's own
    power (sys) — remain OWNER-ACCEPTED residual risk" (`:3349-3353`) — the enumeration is
    **incomplete** (the alias class is missing) → FAILURES-1.
* **Both changed test files read in full** (`tests/test_exec1b_io_exec.py`, 872 lines;
  `tests/test_exec1a_payload_census.py`): no weakened assertion, no skip added to an existing test,
  no vacuous assertion. The only `pytest.skip` in the new file is the **new** orphan-census test's
  environmental skip (`no process-census tool on this host`), which is documented in its own
  docstring and is not a weakening of an existing test.

---

## 5. Scope / byte-identity / EOL / coverage

* **Scope**: exactly the declared set. 9 modified tracked files (module + 8 test files), 3 declared
  untracked (`tests/test_exec1b_io_exec.py`, both coder reports). The only other untracked paths are
  **my own** QAQC evidence artifacts under `qa_qc/reports/` (12 files) — no task file was created,
  modified or deleted by me; **no commit** was made (`HEAD` is still `8fb5f9e`).
* **Byte-identity**: `tree_audit` checked 810 tracked files against `HEAD` — the only changes are
  the 9 declared. The fenced files (`qa_qc/probe_findings.py`, `categories.yaml`, `configs/`,
  `README.md`, cycle log, `.github/`, `pyproject.toml`, `requirements.txt`, `conftest.py`,
  `tests/test_remediation_r9.py`, the CA repo) are byte-identical.
* **EOL**: CR = 0 in every task file (table in §2.3); `tree_audit` EOL PASS.
* **Coverage**: B1–B12 + RC1–RC4 all executed firsthand; 43 + 21 + 35 + 14 + 10 = **123 of my own
  checks** (all PASS except the security sweep in §4.4) plus the 45-test new suite and the
  1087-test full suite.

---

## 6. Falsification results

* **New suite at the base (`f2d697d` worktree)**: `44 failed, 1 passed in 2.64s` — right-reason
  failures across registration, constants, harness, stats, manifest and version pins; the single
  pass is the legitimate defaults-invariant guard (§4.11). Worktree removed.
* **M-PIN (my copy)**: a second `subprocess.run` site → the amended pin fails
  (`found lines [13154, 3491]`); the honest tree stays green.
* **M-GATE (my copy)**: the RC4(a) arm removed → the `sys.modules` test fails on its assertion while
  the other two RC4 tests stay green; the mangled gate returns `None` for the `.modules` payload.
* **Alias-shape proofs (my copies)**: `from subprocess import run`, `import subprocess as sp` and a
  nested import each fail an arm of the amended pin.
* All mutation copies were deleted; no orphan process and no temp dir survived.

---

## 7. Failures

**1. The pre-gate's forbidden-call rule is call-site based: a bare-Name ALIAS of a forbidden
builtin passes the gate and reaches the full capability inside the child — an escape class that is
NOT in the module's enumerated residual-risk list.**

* **Evidence** (`qa_qc/reports/exec1b_qa_alias_vector.py`, `qa_qc/reports/exec1b_qa_escape_attribution.py`):
  * `h = __import__; m = h('os'); print(m.name)` → gate **passes**, the child prints `OSNAME nt`
    and `OSLIST True` (the `os` module is really imported inside the child);
  * `h = __import__; sp = h('subprocess')` → gate **passes**, the child prints `SP True`
    (`subprocess.run` is really reachable);
  * `e = eval; e('2**10')` → gate **passes**, child prints `EV 1024`;
  * `x = exec; x("v = 41 + 1")` → gate **passes**, child prints `EX 42`;
  * `f = open; f(<path>,'w')` → gate **passes**, **the file is written** (`victim file content:
    'PID=59656 CWD=…\Temp\gemma-exec1b-5c5zadcw'` — the write is attributable to the harness
    CHILD, PID 59656 ≠ the QAQC probe PID 38032, cwd = the harness temp dir);
  * `c = compile`, `g = getattr`, `gg = globals`, `v = vars`, `l = locals`, `sa = setattr`,
    `da = delattr`, `b = breakpoint` → all gate-pass and reachable;
  * `e = h.eval` and `m = {'eval': h.eval}; m['eval']('y')` → gate passes, i.e. **RC4(b)'s
    attribute-form arm is bypassable by the same alias**.
* **Root cause**: `gemma_dataset_harvester.py:3374-3381` inspects only the `func` of an
  `ast.Call` (`ast.Name` / `ast.Attribute`); the `ast.Name` rule at `:3389-3391` covers only
  `_IO_EXEC_FORBIDDEN_MODULES`. A bare Name **load** of a forbidden callable is therefore invisible
  to the gate, and a one-line local binding converts every forbidden-call rule into a no-op.
* **Why it is not an owner-accepted residual**: the gate docstring's enumeration of "the remaining
  known evasion classes" (`:3349-3353` — object-graph walks without literal dunders / runtime string
  assembly / hostile pair stdin / allowlist power `sys`) does not contain this class: the payload
  performs no attribute access, assembles no strings, uses no stdin and does not use the allowlist.
  It is also not RC4(b)'s attribute-form case (that is an `ast.Call` whose `func` is an
  `ast.Attribute`). The handoff's own rule applies: *"A residual that is NOT in the documented
  classes is a FINDING."* The owner accepted a **stated** residual list; the list is materially
  incomplete (every forbidden-call rule is defeatable by one alias), which is exactly the
  understatement the documented-residual discipline exists to prevent.
* **Scope note**: this does **not** invalidate the owner-accepted blast-radius posture (the child
  still acts as the process user; `-I`/`-B`/scrubbed env/isolated cwd still hold; stage C is still
  the queued successor). It is a **pre-gate completeness** gap, and it is the cheapest kind to
  close.
* **Required change (acceptance-testable)**:
  1. In `_io_exec_gate_reason` (`gemma_dataset_harvester.py:3317-3392`), reject a **bare
     `ast.Name`** whose `id` is in `_IO_EXEC_FORBIDDEN_CALLS` — not only a Call to such a Name.
     Reason string in the `pre-gate: …` family.
  2. In the same function, reject an **`ast.Attribute` reference** whose `attr` is in
     `_IO_EXEC_FORBIDDEN_CALLS` **whether or not it is called** (this subsumes RC4(b) and closes
     `e = h.eval` / `m = {'eval': h.eval}`). Over-rejection is acceptable under the documented
     v1 false-positive class.
  3. Add regression tests to `tests/test_exec1b_io_exec.py` that pin, for at least
     `h = __import__; h('os')`, `e = eval; e('1+1')` and `f = open; f(<victim>,'w')`:
     a `pre-gate: ` reason, **zero** `subprocess.run` calls, **zero** `mkdtemp` calls, and — for the
     `open` alias — **the victim file does not exist** (the same shape as the existing
     `test_gate_rejection_leaves_no_file_and_no_stats_pairs`).
  4. Keep the existing RC4 no-over-rejection control green
     (`test_rc4_hardening_does_not_over_reject_legitimate_program`).
  5. Re-state the residual-class enumeration in the gate docstring (`:3349-3353`) and, if the
     top security block's example list changes, in the block at `:3093-3150`, so the documented
     list of KNOWN evasion classes stays truthful. If any variant of the alias vector is knowingly
     left open, it must be **named** there.

---

## 8. Open flags for the next role (auditor) — explicitly NOT failures

1. **Judgement call on FAILURES-1's classification.** The module's top block (`:3117-3123`) uses a
   looser phrase — *"runtime-built names deferring the check to exec-time"* — which a reader could
   stretch to cover a local alias. The **gate docstring** (the authoritative enumeration) glosses
   that phrase as *"runtime string assembly"*, which a bare-Name alias is not. I ruled the alias
   class **undocumented** and therefore a finding, per the handoff rule. If the architect/owner
   rules that the alias falls inside the accepted class, FAILURES-1 downgrades to a flag and the
   only remaining action is to add the alias to the enumerated residual list (the escape itself
   would still be live at stage B, and closed at stage C).
2. **The `open`-alias file write is real and outside the harness temp dir.** Any future statement
   that "the gate prevents harvested code from writing files" is false until FAILURES-1 is fixed;
   the current text only supports "the gate rejects *direct* `open()` calls".
3. **Conservative-arm false positives (documented, accepted for v1)**: any `.modules` attribute on
   any receiver is rejected; any attribute reference whose name is in the forbidden set will be
   rejected after FAILURES-1 (e.g. a legitimate `re.compile` in a harvested program is already
   rejected today by RC4(b) — the change does not make that worse, but the auditor should know that
   `re.compile` and `str.format`-style idioms are in the blast radius of the fix).
4. **Grandchildren are not reaped** beyond `subprocess.run`'s own timeout kill — documented
   residual (stage C scope), unchanged by this iteration.
5. **Worst-case opt-in cost**: 371 io_pairs records × 10 s ≈ 62 min of added coordinator blocking
   (documented); the pilot-first rail remains the operator gate, not a code gate.
6. **Stats-sink orphan window**: an exception inside the row loop can leave the sink dict installed;
   the next install replaces it and no reader revisits the orphan (documented in the module).
7. **Real-corpus pilot behaviour (371 io_pairs records against the actual corpus) is NOT RUN** —
   ASSERTED by the coder, and out of QAQC scope by the same rule (crafted fixtures only; the pilot
   is the post-commit operator step).
8. **The `r9` manifest key-list pin stays untouched** and is genuinely not forced — verified, not
   merely asserted (§4.8).

---

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 2, full task)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: f2d697d
HEAD_AT_RETURN: 8fb5f9e
TREE_AT_RETURN: 9 modified, 3 declared untracked (+12 untracked QAQC evidence artifacts under qa_qc/reports/; no commit)
REPORT_PATH: qa_qc/reports/EXEC-1B_iter2_qa.md
BATTERY:
  pytest:           PASS 1087 passed, 1 skipped (127.57s, exit 0)
  pyflakes:         PASS exit 0
  probes-default:   0/13 confirmed, exit 1 (not a gate)
  probes-sentinel:  PASS exit 0
  help:             PASS exit 0
  scope:            CLEAN (9 modified tracked = the declared set; 3 declared untracked; my own artifacts only)
  byte-identity:    CLEAN (tree_audit: 810 tracked files vs HEAD, only the 9 declared modified)
  eol:              CLEAN (CR=0 in all 12 task files; tree_audit EOL PASS)
CRITERIA:
  B1  MET — my own harness on both trees: BYTE-IDENTICAL snapshots (unconfigured): True; only difference harvester_version (intended B8); executed_test_stats absent on both; defaults unchanged
  B2  MET — 4 non-io classes -> (True, []) with a spawn spy showing 0 spawns
  B3  MET — argv [sys.executable,-I,-B,candidate.py]; env {'SYSTEMROOT'} only; cwd = per-record temp dir; timeout=min(2.0,remaining); budget 10.0; temp dir removed; real child sees 1 1 1 1 and only SYSTEMROOT; 0 orphans after a real timeout kill
  B4  MET as literally specified / INTENT NOT MET — every specified arm verified BLOCKED (0 spawns, 0 dirs, no file), but the forbidden-call rule is call-site based: a bare-Name alias of a forbidden builtin passes the gate (FAILURES-1)
  B5  MET — match/multi-line/mismatch/crash/timeout/budget verdicts; reasons bounded (187 chars, truncated); normalization IS the verbatim expression on both sides; noisy pair fails legitimately
  B6  MET — 7 explicit-zero keys; sparse both ways; manifest end position; rewritten each scan; dropped by a later zero-attempt scan; informational only
  B7  MET — 7 legacy record fields; staging bytes clean; surface sha identical (9b06425eb982 both strategies); dedup target-only; taxonomy 11; SCHEMA_VERSION 11
  B8  MET — 0.9.0-exec1b; 10 minimal pin lines over 8 files; r9 pin untouched AND genuinely not forced; no help pin forced
  B9  MET — 45 crafted-fixture tests collected (42+3), 0 real print(), no corpus code executed
  B10 MET — 1087 passed / 1 skipped, 0 failed; no prior test weakened (census arms (a)/(b) character-identical apart from the two added collectors)
  B11 MET — honesty block true: 371x10s = 61.8 min ~ 62 min; check_freshness called only from harvest_category/revise_category, both from run() on the coordinator; --revise re-audits through the same seam
  B12 MET — security block present and dated 2026-12-12 (cycle log owner entry), pilot-first rail, stage C queued — CAVEAT: the enumeration of remaining KNOWN evasion classes is incomplete (FAILURES-1)
  RC1 CLOSED — amended pin read in full; my M-pin: injected second site -> "expected exactly one subprocess.run call site, found lines [13154, 3491]"; alias shapes (from-import/aliased/nested) each fail an arm; honest tree green
  RC2 CLOSED — exec1a version pins stand as shipped; no other pin file touched in iteration 2
  RC3 CLOSED — import time at module:292, untouched
  RC4 CLOSED — my M-gate: removing the .modules arm makes the sys.modules test FAIL (on its assertion) while the attribute-form and legit-program tests stay green; mangled gate -> None / .eval() reason; no over-rejection — CAVEAT: RC4(b) is alias-bypassable (FAILURES-1)
FIRSTHAND:
  1  B1 byte-identity      PASS — own harness, own base worktree, same file both trees: BYTE-IDENTICAL (unconfigured): True
  2  B2 passthrough        PASS — 4 classes, spy 0 spawns
  3  B3 harness shape      PASS — argv/env/cwd/timeout/stdin + real child (-I/-B, SYSTEMROOT-only) + cleanup + 0 orphans
  4  B4/RC4 gate attacks   FAIL — 10 fixtures + 2 RC4 + handoff probes all BLOCKED; documented residuals flagged; NEW undocumented class found (bare-Name alias of a forbidden builtin -> os/subprocess import, eval, exec, file write) -> FAILURES-1
  5  B5 verdicts           PASS — all seven sub-cases verified verbatim
  6  B6 stats              PASS — zeros/sparse/position/rewrite/drop/informational verified
  7  B7 invariance        PASS — field set, staging bytes, surface sha, dedup key, taxonomy, schema version
  8  B8 forced pins        PASS — minimal; r9 untouched and genuinely not forced; no other existing-test edit
  9  RC1 amendment         PASS — arms verbatim; M-pin reproduced on my copy; 3 alias shapes each fail an arm
  10 RC4                   PASS — M-gate reproduced on my copy; no-over-rejection control green
  11 Falsification         PASS — 44 failed / 1 passed at f2d697d; the pass is the legitimate defaults-invariant guard; all failures right-reason
  12 Truthfulness sweep    FAIL — every doc sentence matches behaviour EXCEPT the residual-class enumeration (:3349-3353) and the "interpreter-level code-creation surface" comment (:3178-3180) -> FAILURES-1
SECURITY_PROBES:
  - import os / from pathlib / relative import        BLOCKED (import allowlist) — "pre-gate: import of os is outside the allowlist"
  - open() / exec() / eval() / getattr() / vars() / globals() / __import__('os')   BLOCKED (forbidden Name-call) — "pre-gate: call to open() is forbidden"
  - (1).__class__ / ().__class__.__bases__            BLOCKED (dunder attribute) — "pre-gate: dunder attribute access __bases__"
  - os.listdir('.') without an import                BLOCKED (forbidden module Name) — "pre-gate: forbidden module reference os"
  - def broken(:                                    BLOCKED (unparseable) — "pre-gate: full_code does not parse (SyntaxError)"
  - sys.modules['nt']                               BLOCKED (RC4(a) .modules) — "pre-gate: attribute access '.modules' is forbidden (module registry reach)"
  - obj.eval(...) / H().open(...)                   BLOCKED (RC4(b) attribute-form call) — "pre-gate: attribute-form call to .eval() is forbidden"
  - from subprocess import run / import subprocess as sp   BLOCKED (import allowlist)
  - sys.argv / random.seed(1)                       ALLOWED-BENIGN (allowlist power) — gate None, one bounded spawn
  - sys._getframe().f_globals                       RESIDUAL (documented: "reachable object-graph walks without literal dunders", module :3349-3353)
  - f_globals['__builtins__']                       RESIDUAL (documented: object-graph walk + "runtime string assembly", module :3349-3353)
  - hostile pair stdin data                          RESIDUAL (documented: "hostile data smuggled through the pair stdin", module :3351-3352)
  - h = __import__; h('os') / h('subprocess')        ESCAPE (UNDOCUMENTED class) — gate passes; child printed "OSNAME nt"/"OSLIST True"/"SP True"
  - e = eval; e('2**10') / x = exec                  ESCAPE (UNDOCUMENTED class) — gate passes; child printed "EV 1024"/"EX 42"
  - f = open; f(<path>,'w')                          ESCAPE (UNDOCUMENTED class) — gate passes; FILE WRITTEN by the child (PID 59656, cwd = harness temp dir) -> FAILURES-1
  - e = h.eval / {'eval': h.eval}['eval'](...)       ESCAPE (UNDOCUMENTED class; RC4(b) alias bypass) -> FAILURES-1
FLAGS_FOR_AUDITOR:
  - FAILURES-1's classification is a judgement call: the top security block's loose phrase "runtime-built names deferring the check to exec-time" could be read to cover a local alias, but the gate docstring's authoritative enumeration glosses it as "runtime string assembly", which an alias is not; I ruled it undocumented per the handoff rule. If ruled in-scope, downgrade to a flag and add the class to the enumerated list.
  - The gate does NOT prevent harvested code from writing files until FAILURES-1 is fixed (the open()-alias write is proven); the module text currently supports only "direct open() calls are rejected".
  - Conservative-arm false positives remain accepted for v1 (any .modules on any receiver; after the fix, any attribute reference named like a forbidden builtin) — a quarantine reason, never a compromise.
  - Grandchildren are not reaped beyond subprocess.run's own timeout kill (documented residual, stage C).
  - Worst-case opt-in cost ~62 min of coordinator blocking; the pilot-first rail is the operator gate.
  - The r9 manifest key-list pin is untouched and genuinely not forced (verified, not asserted).
  - The stats-sink orphan window on an aborted scan is documented and benign.
UNVERIFIED:
  - Real-corpus pilot behaviour (371 io_pairs records against the actual corpus) — ASSERTED (not executed): crafted fixtures only; the pilot is the post-commit operator step.
  - Grandchild-process survival after a timeout kill — ASSERTED (not executed; stage C scope).
  - Behaviour under a non-Windows platform (the env-scrub else-branch) — NOT RUN: this host is win32; the else-branch is one line (`return {}`) and is exercised only by inspection.
VERDICT: FAIL
FAILURES:
  1. The pre-gate's forbidden-call rule is call-site based, so a bare-Name ALIAS of a forbidden builtin (h = __import__, e = eval, x = exec, f = open, ...) passes the gate and reaches the full capability inside the child (os/subprocess import, arbitrary eval/exec, a real file write by the child, PID-attributed) — an escape class NOT in the module's enumerated residual-risk list (module :3349-3353). Required change: in _io_exec_gate_reason (module :3317-3392) reject a bare ast.Name whose id is in _IO_EXEC_FORBIDDEN_CALLS, and reject an ast.Attribute reference (call or not) whose attr is in _IO_EXEC_FORBIDDEN_CALLS; add regression tests pinning "pre-gate: " + zero spawns + zero mkdtemp + the victim file NOT created for the aliased __import__/eval/open payloads; keep the RC4 no-over-rejection control green; re-state the residual-class enumeration so the documented list stays truthful.
=== END RETURN ===
```
