# EXEC-1B iteration 3 - CODER report

> Role: CODER (Qwen3.8 Flash) · handoff: `handoffs/EXEC-1B_coder_handoff_iter3.md`
> (binding) · fix scope: RC5 ONLY (FAILURES-1 alias escape). Everything else
> from iterations 1-2 is FENCED and was not reworked.

---

## 1. Header

| field | value |
|---|---|
| Task | EXEC-1B — opt-in I/O-harness execution verifier (iteration 3: RC5 alias fix) |
| Role | CODER |
| Mode | A (repo access) |
| Base commit (contract) | `8fb5f9e` |
| Dispatch base (HEAD) | `c2d4141` (iter3 handoff-issue commit) — `git rev-parse --short HEAD` |
| Date | 2026-12-12 |
| Tree at dispatch | DIRTY — iterations 1-2 delivery + evidence (9 modified tracked, as declared in the iter-2 QA report) |
| Files changed (iter 3) | `gemma_dataset_harvester.py` (gate function + the two comment/docstring regions ONLY), `tests/test_exec1b_io_exec.py` (additions ONLY) |
| Python / OS | CPython 3.14.6, Windows (win32), PowerShell |

---

## 2. Commands run + trimmed output (verbatim key lines)

### 2.1 Full battery (after all edits; the report itself is prose-only)

```
> python -m pytest tests -q
1103 passed, 1 skipped in 133.84s (0:02:13)                            [exit 0]
```
(1087 prior green + **16 new RC5 tests**, 0 failed; the single skip is the
pre-existing environmental orphan-census guard.)

```
> python -m pytest tests/test_exec1b_io_exec.py -q
.............................................................          [100%]
61 passed in 4.61s                                                     [exit 0]
> python -m pytest tests/test_exec1b_io_exec.py -q --collect-only
61 tests collected in 0.08s
```
(45 collected at iter-2 + 16 = 61; `-k rc4` → `3 passed, 58 deselected`;
`-k rc5` → `16 passed, 45 deselected`.)

```
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(quiet)                                                                [exit 0]

> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0                      [exit 0]

> python gemma_dataset_harvester.py --help > $null                     [exit 0]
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
?? tests/test_exec1b_io_exec.py
?? qa_qc/reports/ (prior iter-1/2 + QAQC evidence artifacts, unchanged)
?? qa_qc/reports/exec1b_iter3_mgate.py          (mine, this iteration)
?? qa_qc/reports/logs/exec1b_iter3_mgate.txt    (mine, this iteration)
?? qa_qc/reports/EXEC-1B_iter3_coder.md         (this report, written last)

> git diff --stat HEAD | Select-Object -Last 1
 9 files changed, 695 insertions(+), 19 deletions(-)
(module hunk count vs HEAD: 11 — every iter-3 edit lies inside the single
 EXEC-1B hunk `@@ -3072,6 +3090,537 @@`; no new hunk appeared, so no module
 region outside EXEC-1B was touched. Cumulative module insertions moved
 582 -> 628, i.e. +46 lines, the RC5 documentation + arms.)
```

No commit was made; HEAD is still `c2d4141`.

---

## 3. Per-criterion table (RC5 + fences)

| # | Verdict | Evidence (observed) |
|---|---|---|
| RC5.1 gate arm (a) | **MET** | `_io_exec_gate_reason` now rejects ANY `ast.Name` whose id is in `_IO_EXEC_FORBIDDEN_CALLS` (Load or Store), reason `pre-gate: reference to forbidden callable '<id>' (alias-safe)` (module, Name branch of the walk loop). Probe output §4.1: `h = __import__` → rejected, `e = eval` → rejected, `x = exec` → rejected, `f = open` → rejected, `open = 1` (Store) → rejected. Direct-Call reasons are UNCHANGED (walk visits the Call node before its func): `f = open('v','w')` → `pre-gate: call to open() is forbidden`. |
| RC5.2 gate arm (b) | **MET** | ANY `ast.Attribute` reference whose attr is in the set is rejected, called or not: `e = h.eval` → `pre-gate: reference to forbidden callable attribute '.eval' (alias-safe)`; `m = {'eval': h.eval}` → rejected; non-call `re.compile` reference → rejected. RC4(b) called-form reason preserved (`attribute-form call to .eval() is forbidden`, §4.1) and RC4(a) `.modules` reason preserved. |
| RC5.3 regression tests | **MET** | 16 new collected tests / 9 new functions (additions ONLY): dedicated alias `__import__`/`eval`/`exec` tests (pre-gate reason + ZERO spawns via the `_spy_subprocess` spy + ZERO mkdtemp via `_spy_mkdtemp`), the `f = open` victim-file test (victim NOT created, `stats["gate_rejections"] == 1`, `pairs_total == 0` — same shape as the existing direct-open pin), an 8-case parametrized matrix over the remaining forbidden names, attribute-alias + dict-map tests, Store-context test, and the no-over-rejection control (`print(input().upper())`, `CODE_UPPER`, `CODE_LEGIT_PROGRAM` gate `None`; `re.compile` FP pinned as a documented quarantine). RC4 no-over-rejection control stays green (`-k rc4` → 3 passed, §2.1). |
| RC5.4 truthful documentation | **MET** | The "interpreter-level code-creation surface" comment (`_IO_EXEC_FORBIDDEN_CALLS`, was :3178-3179) now states ANY syntactic reference (call, bare Name Load/Store, attribute name) is rejected and names the conservative name-based match. The gate docstring re-states the enumeration: new bullets for RC5(a)/RC5(b); the expanded false-positive class (`open = sys.stdin` handle, user `eval` method, non-call `re.compile` — quarantine reason, never a compromise); the remaining OWNER-ACCEPTED classes stay enumerated honestly: object-graph walks without literal dunders (now noting __builtins__-style dict-subscript name recovery falls here since RC5 rejects only syntactic forms), runtime string assembly, hostile pair stdin, allowlist power (sys), and grandchildren outliving the bounded timeout kill. |
| RC5.5 nothing else | **MET** | Only the two permitted files changed (§2.2); the 8 other modified tracked files are byte-size-identical to the iter-2 record (table §5.2); `tests/test_exec1b_io_exec.py` is append-only: the first 872 lines re-hash to exactly the iter-2 recorded 36818 bytes and line 872 is the original final line (§5.2). No harness/budget/stats/seam change: diff shape shows no new module hunk outside the EXEC-1B section. |
| Fence: no commits | **MET** | HEAD `c2d4141` (unchanged). |
| Fence: CR = 0 | **MET** | TOTAL CR = 0 across module, test file, mgate script, mgate log (§5.3; this report written LF-only and re-scanned). |
| Fence: no library print() | **MET** | pyflakes clean; the gate additions return f-strings only; full suite green. |
| Fence: production data untouched | **MET** | `harvester_state.db` last write 2026-12-02 11:37:28, `harvested_datasets/` last write 2026-12-07 00:49:55 — unchanged since before dispatch (census §5.4). |
| B1-B12 / RC1-RC4 (fenced) | **UNCHANGED** | Not reworked; the full suite (which pins them) passes at 1103/1/0 (§2.1). |

---

## 4. Firsthand checks

### 4.1 Gate probe on the honest final tree (verbatim output)

`python C:\Users\jmc53\AppData\Local\Temp\opencode\exec1b_iter3_gate_probe.py`:

```
[architect alias __import__] 'h = __import__' -> "pre-gate: reference to forbidden callable '__import__' (alias-safe)"
[architect alias eval] 'e = eval' -> "pre-gate: reference to forbidden callable 'eval' (alias-safe)"
[architect alias open] 'f = open' -> "pre-gate: reference to forbidden callable 'open' (alias-safe)"
[alias exec] 'x = exec' -> "pre-gate: reference to forbidden callable 'exec' (alias-safe)"
[attribute alias (uncalled)] 'e = h.eval' -> "pre-gate: reference to forbidden callable attribute '.eval' (alias-safe)"
[dict-map attr alias] "m = {'eval': h.eval}" -> "pre-gate: reference to forbidden callable attribute '.eval' (alias-safe)"
[Store-context name 'open'] 'open = 1' -> "pre-gate: reference to forbidden callable 'open' (alias-safe)"
[re.compile non-call] 'import re' -> "pre-gate: reference to forbidden callable attribute '.compile' (alias-safe)"
[LEGIT architect control] 'print(input().upper())' -> None
[LEGIT upper] 's = input()' -> None
[LEGIT math/sys program] 'import sys' -> None
[direct open call (reason-order pin)] "f = open('v','w')" -> 'pre-gate: call to open() is forbidden'
[direct eval call (reason-order pin)] 's = input()' -> 'pre-gate: call to eval() is forbidden'
[RC4(b) attr-call (reason-order pin)] 'class Holder:' -> 'pre-gate: attribute-form call to .eval() is forbidden'
[RC4(a) .modules (reason pin)] 'import sys' -> "pre-gate: attribute access '.modules' is forbidden (module registry reach)"
```

All three architect payloads REJECTED; `print(input().upper())` still `None`.
Called-form reasons are byte-identical to iter-2 (ast.walk visits Call nodes
before their func), so every existing pin holds — proven by the unmodified
RC4/iter-1 tests passing (`-k rc4` → 3 passed; file 61/61).

### 4.2 QAQC SECURITY_PROBES table re-check (strategy level, spies)

Every blocked payload from the iter-2 table still yields a `pre-gate: `
reason with ZERO spawns (existing tests, green at §2.1). The four ESCAPE
rows (`h = __import__` os/subprocess, `e = eval`, `x = exec`,
`f = open` file write, `e = h.eval` / dict-map) are now covered by dedicated
RC5 tests; the file-write vector additionally pins victim-non-existence
(§3 RC5.3) — the child never starts, so the write is structurally impossible.

### 4.3 Documentation truthfulness sweep (final text)

- Comment at `_IO_EXEC_FORBIDDEN_CALLS`: "ANY syntactic reference to these
  names is rejected (EXEC-1B iter-3 RC5): a direct call, a bare Name binding
  or load ... and an attribute named like one (obj.eval / obj.open, called or
  not)" — matches behaviour observed §4.1.
- Gate docstring: two new bullets (RC5(a) Load-or-Store Name; RC5(b) any
  attribute reference), expanded FP paragraph (name-based match: `open =
  sys.stdin`, user `eval` method, variable-held `re.compile` — costs one
  quarantine reason, never a compromise), and the residual enumeration now
  names all five owner-accepted classes (object-graph walks without literal
  dunders incl. __builtins__-subscript name recovery, runtime string
  assembly, hostile pair stdin, allowlist power sys, unreaped grandchildren).
- The top EXEC-1B security block was NOT changed: its phrase "runtime-built
  names deferring the check to exec-time" remains true post-fix (string-built
  names, e.g. `f_globals['__builtins__']['eval']`, stay in the enumerated
  residual classes — the gate rejects only syntactic forms).

### 4.4 Reason-order non-regression (new)

The new Name/Attribute arms are placed AFTER the Call branch and after the
dunder/`.modules` checks within the same walk, so all pre-existing reason
strings win where they fired before (probes §4.1 lines 12-15).

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

Only the two permitted files were edited (edits were exact-match `edit`
operations confined to the gate region and the two comment/docstring blocks;
tests appended after the original final line). git status shows no other
task-file change (§2.2). New untracked files are MY evidence artifacts only:
`qa_qc/reports/exec1b_iter3_mgate.py`, `qa_qc/reports/logs/exec1b_iter3_mgate.txt`,
this report.

### 5.2 Byte-identity of fenced files (sizes vs the iter-2 QA record §2.3)

```
tests/test_defer_source.py: now 68066 vs iter2 68066 -> IDENTICAL
tests/test_duplicate_report.py: now 28679 vs iter2 28679 -> IDENTICAL
tests/test_exclusion_durability.py: now 25454 vs iter2 25454 -> IDENTICAL
tests/test_exec1a_payload_census.py: now 31194 vs iter2 31194 -> IDENTICAL
tests/test_remediation_r16.py: now 50048 vs iter2 50048 -> IDENTICAL
tests/test_remediation_r6.py: now 51591 vs iter2 51591 -> IDENTICAL
tests/test_remediation_r7.py: now 14152 vs iter2 14152 -> IDENTICAL
tests/test_request_tombstone.py: now 26192 vs iter2 26192 -> IDENTICAL
tests/test_exec1b_io_exec.py append-boundary: byte len of first 872 lines
  = 36818 vs iter-2 recorded file size 36818 (line 872 = the original last
  line; line 873 blank) -> ADDITIONS ONLY, no existing test altered.
```

### 5.3 CR byte-scan

```
gemma_dataset_harvester.py: CR=0 bytes=643717
tests/test_exec1b_io_exec.py: CR=0 bytes=44131
qa_qc/reports/exec1b_iter3_mgate.py: CR=0 bytes=3485
qa_qc/reports/logs/exec1b_iter3_mgate.txt: CR=0 bytes=1740
TOTAL CR = 0
```

### 5.4 Orphan / temp-dir census (after suite + after all probes)

```
gemma-exec1b-* in TEMP: []          gemma-exec1b-* in repo: []
candidate.py in repo: []            victim files in repo: []
mproof mutation working dir exists: False
orphan python procs with candidate.py: 0   (live CIM census)
harvester_state.db last write: 2026-12-02 11:37:28   (untouched)
harvested_datasets last write: 2026-12-07 00:49:55   (untouched)
```

---

## 6. Falsification results (mutation proof, on a COPY under qa_qc/reports/)

`python qa_qc/reports/exec1b_iter3_mgate.py` (driver kept as evidence; the
working copy dir was deleted afterwards). Arm RC5(a) excised by exact-text
match (count==1 asserted) from a module COPY; arm RC5(b) left intact; the
honest tree was never mutated. Verbatim:

```
=== (0) UNMUTATED COPY, alias tests ===
[exit 0]
................                                                         [100%]
16 passed, 45 deselected in 1.78s

=== (1) MUTATED COPY (arm (a) removed), alias-import test ===
[exit 1]
F                                                                        [100%]
================================== FAILURES ===================================
________________ test_rc5_gate_rejects_bare_name_alias_import _________________
...
>       assert reasons[0].startswith("pre-gate: ")
E       AssertionError: assert False
E        +  where False = <built-in method startswith of str object ...>('pre-gate: ')
E        +    where ... = 'io-exec: pair 0 output mismatch (expected: a | got: )'.startswith
1 failed, 60 deselected in 1.81s

=== (2) MUTATED COPY (arm (a) removed), attribute-alias tests (arm (b) intact) ===
[exit 0]
..                                                                       [100%]
2 passed, 59 deselected in 1.32s

=== cleanup ===
mproof dir removed: True
```

The aliased-`__import__` payload PASSES the mangled gate (the harness ran it
under the subprocess spy — zero real spawns — and produced an io-exec
mismatch reason, not a pre-gate reason): arm (a) is load-bearing. Arm (b)
tests stay green with arm (a) excised: the arms are independent. Honest tree
green (§2.1, full suite).

---

## 7. Failures

None. No existing test was altered or relaxed; no assertion was weakened.

---

## 8. Open flags for the next role (QAQC / auditor)

1. **Expanded false-positive class (by design, documented):** any Name or
   attribute merely NAMED like a forbidden builtin is quarantined —
   `open = <handle>`, a user `eval` method reference, non-call `re.compile`
   attribute reads. Real corpus io_pairs records using such idioms would
   quarantine rather than execute; the pilot-first rail is the operator
   backstop. The corpus census (371 io_pairs records) was NOT scanned for
   these idioms (crafted-fixtures-only rule) — pilot observation point.
2. **Remaining enumerated residuals (owner-accepted, unchanged):** object-
   graph walks without literal dunders (e.g. `sys._getframe().f_globals[
   '__builtins__']` subscript — the NAME is reached through a string key,
   invisible to the syntactic gate), runtime string assembly, hostile pair
   stdin, allowlist power (sys), unreaped grandchildren. Stage C successors.
3. **Reason-string growth:** the two new `pre-gate: ... (alias-safe)` reason
   families join the existing bounded set; consumers only pattern-match the
   `pre-gate: ` prefix (pinned by the suite).
4. My mutation driver kept at `qa_qc/reports/exec1b_iter3_mgate.py` + log at
   `qa_qc/reports/logs/exec1b_iter3_mgate.txt` (LF-normalized post-capture).

---

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (iteration 3: RC5 alias fix)
ROLE: CODER
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 8fb5f9e
HEAD_AT_RETURN: c2d4141
TREE_AT_RETURN: 9 modified, 25 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter3_coder.md
BATTERY:
  pytest:           PASS 1103 passed, 1 skipped (133.84s, exit 0) — 1087 prior + 16 RC5
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  help:             PASS exit 0
  scope:            CLEAN (only gemma_dataset_harvester.py + tests/test_exec1b_io_exec.py changed; 8 pinned files byte-size-identical; 1 module hunk, EXEC-1B section)
  eol:              CLEAN (TOTAL CR = 0)
PRIOR_ITEMS:
  - FAILURES-1 (RC5)   CLOSED — arm (a) bare-Name (Load/Store) rejection + arm (b) any-attribute rejection in _io_exec_gate_reason; 16 new tests (aliased __import__/eval/exec/open incl. victim-file-non-creation + zero spawns + zero mkdtemp, 8-name matrix, attribute-alias + dict-map, Store-context, no-over-reject controls); M-proof: arm (a) removed on copy -> test_rc5_gate_rejects_bare_name_alias_import FAILS ("io-exec: pair 0 output mismatch" instead of pre-gate), arm (b) tests stay green, honest tree green; architect probes now all rejected ("pre-gate: reference to forbidden callable '__import__'/'eval'/'open' (alias-safe)") while print(input().upper()) -> None; RC4 controls green (3 passed); residual enumeration restated truthfully (5 owner-accepted classes + expanded FP class)
FILES_CHANGED:
  - gemma_dataset_harvester.py — gate arms RC5(a)/(b) in _io_exec_gate_reason; _IO_EXEC_FORBIDDEN_CALLS comment + gate docstring restated (+46 lines, one hunk)
  - tests/test_exec1b_io_exec.py — RC5 section appended (9 functions / 16 collected); no existing test altered (first 36818 bytes unchanged)
  - qa_qc/reports/exec1b_iter3_mgate.py, qa_qc/reports/logs/exec1b_iter3_mgate.txt — M-proof evidence artifacts (working copy deleted)
TESTS_ADDED: 16 (9 test functions, 1 parametrized x8)
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Expanded false-positive class: any Name/attribute named like a forbidden builtin is quarantined (open = handle, user eval method, non-call re.compile); corpus io_pairs not scanned for these idioms — pilot observation point
  - Remaining owner-accepted residuals: object-graph walks w/o literal dunders (builtins via string-key subscripts), runtime string assembly, hostile pair stdin, allowlist power (sys), unreaped grandchildren
VERDICT: DONE
=== END RETURN ===
```
