# EXEC-1B-REFINE iteration 2 — AUDITOR report

## 1. Header

- **Task:** EXEC-1B-REFINE — pilot findings F2 (SyntaxWarning suppression) +
  F5 (allowlist expansion: time/operator/array); F4 out of scope. Iteration 2:
  P1–P5 present-tense version-prose truth.
- **Role:** AUDITOR · **Mode:** A (repo access) · **Date:** 2026-12-12
- **Handoff:** `handoffs/EXEC-1B-REFINE_auditor_handoff.md` (binding, read in
  full). **Roster:** coder Qwen3.8 Flash / QAQC MiniMax M3.1 Flash / auditor
  DeepSeek V4.1 Flash — three families; the architect (Qwen4 Max, coder's
  family) is not absorbed by this gate.
- **Base commit:** `85b85e3` · **HEAD at dispatch:** `7d96d19` · **HEAD at
  return:** `7d96d19` (diff vs base = handoff issue commits only).
- **Tree at return:** 9 modified, 3 untracked (2 coder reports + 1 QAQC report);
  this audit report is the 4th untracked after it is written.
- **Environment:** Python 3.14.6 (MSC v.1944 64 bit), Windows; pytest 8.x.
- **Fences honoured:** no task file modified; no commits; no write to
  `harvested_datasets/` or `harvester_state.db`; crafted payloads only; probe
  scripts in `%TEMP%\opencode\` (repo fence); base probe worktree removed; CA
  repo untouched.

**Precondition:** QAQC verdict PASS
(`qa_qc/reports/EXEC-1B-REFINE_iter1_qa.md`, 6 flags) — verified.

---

## 2. Commands run + trimmed output (my own re-runs)

### 2.1 `python -m pytest tests -q`
```
1111 passed, 1 skipped in 161.79s (0:02:41)
```
Matches the coder + QAQC counts. Baseline re-measured by QAQC at base:
1103/1 → 1111 = +8 new, no prior test lost.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py`
```
PYFLAKES_EXIT=0
```

### 2.3 `python qa_qc/probe_findings.py --expect-fixed`
```
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0
SENTINEL_EXIT=0
```

### 2.4 `git diff --stat 85b85e3 -- gemma_dataset_harvester.py tests/`
```
 gemma_dataset_harvester.py          |  42 +++++++++++--
 tests/test_defer_source.py          |   4 +-
 tests/test_duplicate_report.py      |   2 +-
 tests/test_exclusion_durability.py  |   4 +-
 tests/test_exec1a_payload_census.py |   6 +-
 tests/test_exec1b_io_exec.py        | 120 ++++++++++++++++++++++++++++++++++--
 tests/test_remediation_r16.py       |   2 +-
 tests/test_remediation_r6.py        |   2 +-
 tests/test_request_tombstone.py     |   6 +-
 9 files changed, 167 insertions(+), 21 deletions(-)
```

### 2.5 `python qa_qc/tree_audit.py --expect "<9 declared>" --allow-untracked "<2 coder reports + QAQC report>"`
```
[1] SCOPE  tracked modified : 9 (expected 9) ; scope: PASS ; untracked: 3 (all allowed) ; PASS
[2] BYTE-IDENTITY  checked 876 tracked file(s); the only changes are the 9 declared file(s) ; PASS
[3] EOL  checked 12 text file(s), 0 binary skipped ; PASS
=== VERDICT === TREE AUDIT: PASS
```

### 2.6 CR byte scan (every modified tracked file)
```
gemma_dataset_harvester.py CR=0 ; test_defer_source.py CR=0 ; test_duplicate_report.py CR=0
test_exclusion_durability.py CR=0 ; test_exec1a_payload_census.py CR=0 ; test_exec1b_io_exec.py CR=0
test_remediation_r16.py CR=0 ; test_remediation_r6.py CR=0 ; test_request_tombstone.py CR=0
```

### 2.7 Own AST probes (allowlist exactness, global-filter, FLAG-1 residual)
```
== allowlist (AST literal_eval) ==
  count 16 ; added: ['array','operator','time'] ; removed: [] ; tkinter in: False
== warning-filter scope ==
  warnings.filterwarnings occurrences: 0 ; simplefilter: 3 ; catch_warnings: 3
== FLAG-1 residual (_io_exec_parse_pairs, module:3501) ==
  gate reason on bad-escape full_code: None (reason unchanged)
  pairs re-parse on invalid-escape element: [('a\\*','b\\s')] (value unchanged)
  console SyntaxWarning lines leaked: 2   (<unknown>:1 on '\*', '\s')
== zero-leak test coverage boundary ==
  classify_test_payload([elem]) verdict io_pairs, 0 warnings  (wrapped site)
  _io_exec_run_record -> still 2 leaks, returned verdict/reason UNCHANGED (genuine mismatch)
```

### 2.8 Base-commit A/B (falsification fidelity, worktree at 85b85e3, removed)
```
BASE classify_test_payload(["{'input':'a\\*','output':'b\\s'}"]): verdict io_pairs, SyntaxWarnings=4
BASE _io_exec_gate_reason("...print('a\\*')..."): None   (reason unchanged pre/post)
=> at base the tests' verdict/reason assertions PASS and only the zero-warning
   assertion fails: the 8 new tests isolate leakage, not behaviour.
```

### 2.9 Hygiene
```
python children (candidate.py/pytest cmdline): 0
gemma-exec1b-* temp dirs under %TEMP% / repo root: 0 / 0
worktree list: only pre-existing earlier-cycle worktrees (none mine); my base probe removed (Test-Path False)
```

---

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| **R1** F5 allowlist +3, tkinter out, docs, tests | **MET** | AST: 13→16, added **exactly** `{time, operator, array}`, removed none, `tkinter` absent (§2.7). Docs: modular comment 3178-3186 names the three additions + tkinter decision + pilot provenance (M5/2026-12-12). Gate-pass ×3 + operator/array REAL-harness executions (no spy, `_freshness_io_exec`), `time` gate-pass only. RC4/RC5 arms byte-identical (function-diff + §2.4). 69/69 in the exec1b file. |
| **R2** F2 suppression, verdicts identical | **MET** | Exactly 3 local `catch_warnings()+simplefilter("ignore", SyntaxWarning)` sites: classifier literal_eval (2938), classifier parse (2957), gate parse (3418-3420). **0** `warnings.filterwarnings` anywhere (§2.7) — no global filter. QAQC 44-case matrix: 20/20 classifier verdicts identical; 24 gate reasons differ only on the 4 R1-allowlist reasons; leak 9→0. My base A/B (§2.8) confirms reasons unchanged by suppression. |
| **R3** no behaviour change beyond R1/R2 | **MET** | AST structural diff (QAQC §2.10, reproduced by diff): 189/189 funcs, 114/114 assigns, 24→25 imports; only 2 R2 funcs + 2 R1/R4 assigns + 1 import changed. `_io_exec_parse_pairs` byte-identical base↔delivered (my own segment compare). Harness call shape / EXEC1B budgets / stats / census / seam / verdict untouched; F4 not touched. Invariance pins green in-suite. |
| **R4** version "0.9.0-exec1b1" + minimal pins | **MET** | module:945 bump; 13 forced pins enumerated (12 version literal/prose + 1 allowlist-set 13→16); every pin a 1:1 minimal substitution, no assertion weakened/removed (§5.1); grep-quality: no untravelled `0.9.0-exec1b` pin. |
| **R5** battery | **MET** | §2.1-2.9 all green; tree_audit PASS; CR=0; 0 orphans / 0 temp dirs. |
| **R6** falsification at base | **MET** | QAQC worktree 9 failed / 60 deselected (8 ids + set pin) right reasons; my §2.8 base probe confirms verdict assertions pass at base, warning assertion fails → isolates leakage. |
| **R7** documentation | **MET** | Allowlist comment (additions + tkinter + provenance); 3 suppression comments; gate docstring residual-risk statement byte-unchanged (HEURISTIC, NOT A BOUNDARY + `sys` residual present base↔new, §4.5). |
| **P1** | **CLOSED** | test_exclusion_durability.py:563 "HARVESTER_VERSION is the exec1b1 marker" vs assertion :567 "0.9.0-exec1b1"; TOMB-1/HARDEN parenthetical kept. |
| **P2** | **CLOSED** | test_defer_source.py:30 "HARVESTER_VERSION exec1b1 pins here" vs assertion :320 "0.9.0-exec1b1"; migration prose kept. |
| **P3** | **CLOSED** | test_exec1a_payload_census.py:703 "the exec1b1 build" vs assertion :706. |
| **P4** | **CLOSED** | test_exec1b_io_exec.py:837 "the exec1b1 build" vs assertion :840. |
| **P5** | **CLOSED** | test_request_tombstone.py:176 "the exec1b1 build" vs assertion :178. |

---

## 4. Firsthand checks

### 4.1 R1 — allowlist, capability, gate-pass, executions, conservative arms
Allowlist measured from the delivered AST is exactly 16 members with
`{time, operator, array}` added and `tkinter` absent (§2.7). The two real-harness
tests call `gh._freshness_io_exec(...)` with no `monkeypatch`/spy; that function
calls `_io_exec_run_record` → real subprocess per pair. `time` is gate-pass only,
no sleep in the suite (read). The RC4/RC5 arms and `_IO_EXEC_FORBIDDEN_*` do not
appear in the changed-function diff — byte-identical.

**Capability-benign judgement (dimension 1 + 5):** the three additions are
capability-safe relative to the gate's existing `sys` allowance:
- `time` — timing/sleep; no I/O, subprocess, code-gen or object-graph reach.
- `operator` — pure function table (add/mul/index operators); no capability.
- `array` — a typed data container; no capability.
None widens the escape surface; the gate stays a NAME-based heuristic, and its
residual-risk statement (incl. the `sys` allowance) is unchanged (§4.5). The
tkinter exclusion is sound: a GUI capability is unneeded for scored
stdin/stdout programs and its import can touch a display server; keeping it out
leaves the risk surface at the base posture. **No security-posture regression.**

### 4.2 R2 — suppression locality + verdict identity
Confirmed 3 local `catch_warnings()` sites and **zero** `warnings.filterwarnings`
in the module (§2.7); a module-level global filter would appear as a
`simplefilter` at import scope, which is absent (all 3 `simplefilter` calls are
inside `with catch_warnings()` blocks at the named sites — read). My base A/B
(§2.8) shows the gate reason for a bad-escape payload is `None` on BOTH trees, so
suppression cannot have changed a reason; QAQC's 44-case matrix isolates the only
4 reason differences to the R1 allowlist expansion.

### 4.3 R3 — no behaviour change
The module diff (42 lines, 6 hunks) is exactly: `import warnings`; version history
block + bump; classifier `literal_eval` wrapper; classifier `parse` wrapper; the
allowlist comment + 3 members; gate `parse` wrapper. `_io_exec_parse_pairs` is
byte-identical to base (my own segment compare). No print added, no probe
special-casing. F4 (pair-batching) untouched — one child per pair, as base.

### 4.4 P1–P5 + re-sweep
All five reworded lines are single-token substitutions (`exec1a`/`EXEC-1B build`
→ `exec1b1 marker`/`exec1b1 build`) whose subject assertions are
`== "0.9.0-exec1b1"`; each is now TRUE against its assertion; surrounding history
(TOMB-1/HARDEN parenthetical, migration prose, r16 map) is byte-unchanged. The
QAQC's re-sweep (`marker|build|pins here` + `exec1a|exec1b` token) classified all
71 hits — none is a present-tense stale version claim. The P1/P2 misclassification
the architect REJECTED is fixed; the architect's history-classification adjudication
is neither re-litigated nor in dispute — the delivered lines match it.

### 4.5 R7 — residual statement / truthfulness
`HEURISTIC, NOT A BOUNDARY` + the `sys` residual present on base and delivered
(§2.7). Gate docstring body has zero diff lines (the gate hunk starts after the
docstring). Suppression comments and the allowlist comment are true (QAQC §4.10;
my read). **FLAG-3** (`module:2931-2936` "compile the text") is loose for
`ast.parse` on CPython 3.14 (warns while folding the constant during AST
construction) but its observable claims are TRUE — non-material.

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 No weakened test
Every removed `tests/` line is a version literal, present-tense travelling prose,
or the allowlist-set literal — each replaced 1:1 with its `exec1b1`/16-member form.
No assertion removed, no `skip`/`xfail` added, no expected value loosened. 8 new
ids: 3 gate-pass params, 2 real-harness executions, 1 gate zero-leak (pass+reject
arms), 2 classifier zero-leak params (io_pairs via literal_eval, executable_code
via parse). Baseline 1103/1 → 1111/1 confirmed.

### 5.2 Byte-identity / EOL
tree_audit: 876 tracked files, only the 9 declared differ; EOL 12 files CR=0.

### 5.3 FLAG-1 — the carried test gap (materiality assessed)
My reproduction (§2.7, §2.8): the delivered tree still leaks **2**
`<unknown>:1 SyntaxWarning` lines on an invalid-escape io_pairs element through
`_io_exec_parse_pairs` (module:3501), reached from `_io_exec_run_record`
(module:3539) inside the pilot's io_exec path. This is **not** covered by the new
zero-leak tests, which target `classify_test_payload` (the wrapped site). The leak
changes **no** returned `ok`/`reasons`/`stats` — I observed a genuine mismatch
reason unaffected by the warning. Its class is identical to F2 itself (harmless
analysis noise); no invariant, verdict, or security impact. The pilot's observed
`<unknown>:4/5` signature matches the wrapped multi-line gate site, not this
`<unknown>:1` element re-parse. → **console polish, not a load-bearing verdict
gap.**

---

## 6. Falsification results
The 8 new ids + the allowlist-set pin fail at base `85b85e3` for the right
reasons (allowlist rejections for F5; `SyntaxWarning` leakage for F2). My base
probe (§2.8) confirms the classifier verdict assertion passes at base
(`io_pairs`) and only the zero-warning assertion fails — the tests isolate
leakage, not behaviour. QAQC's 3 mutation proofs (drop `operator`; drop gate
wrapper; drop classifier wrapper) each fail the correct test; honest tree 8/8.
Worktree and mutation copies removed.

---

## 7. Findings

1. **[observation] FLAG-1 materiality is confirmed and correctly scoped**
   (`gemma_dataset_harvester.py:3501`, called at `:3539`) — the residual
   invalid-escape leak is inside the io_exec path but changes no
   verdict/reason/stat; the pinned zero-leak tests do not reach this site
   (`tests/test_exec1b_io_exec.py:1078-1146` covers `classify_test_payload`
   only). This is exactly the carried item; it is **not** a load-bearing test
   gap because no bug can hide behind a leak that cannot affect outcomes — it is
   console polish of the same class as F2. Carry disposition is sound (see
   FLAG1_DISPOSITION).
2. **[observation] FLAG-2 wording precision** (`tests/test_exec1b_io_exec.py:1082-1085`)
   — "every verdict, classification and gate reason is byte-identical
   before/after" is true of the *suppression* (its sentence subject) but could be
   misread against the R1 allowlist-driven reason changes; tighten to "the
   suppression changes no verdict/reason." Non-material; carried for precision
   alongside FLAG-1.
3. **[observation] FLAG-3 mechanism wording** (`gemma_dataset_harvester.py:2931-2936`)
   — "the ast primitives compile the text" is loose for `ast.parse` (the warning
   is emitted during constant folding in AST construction on 3.14); observable
   claims are true. Non-material.
4. **[observation] tkinter decision is sound** (`gemma_dataset_harvester.py:3182-3186`)
   — GUI is unneeded for scored stdin/stdout programs; exclusion leaves the risk
   surface at base posture. Recorded, not objected.
5. **[observation] Gate posture unchanged** (`gemma_dataset_harvester.py:3396-3410`)
   — HEURISTIC/NOT-A-BOUNDARY + `sys` residual byte-unchanged; the allowlist
   expansion is capability-benign (§4.1). No coherence cost to the queued tasks
   (LEVER-GUARD-1, trailing-newline lockstep, EXEC-1B-BATCH, EXEC-1C) — they
   inherit the same gate surface + one documented residual site.

---

## 8. Open flags for the next role

- **FLAG-1 (carry confirmed):** wrap `ast.literal_eval` at module:3501 in the same
  `catch_warnings()` + `simplefilter("ignore", SyntaxWarning)` block and extend
  the zero-leak test to the `_io_exec_run_record`/io_pairs path. Owner: the next
  harvester task (architect adjudication), with FLAG-2/3 wording precision.
- **FLAG-6 (still unverified):** production opt-in unblocked for the F5 class is
  ASSERTED (not executed); F6 (license review) open; F4 queued as EXEC-1B-BATCH.
- **Process:** the standing prose-sweep rule is effective (re-sweep clean); the
  literal-only-sweep process finding is recorded and superseded.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-REFINE — pilot findings F2+F5 (iterations 1-2)
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: 85b85e3
HEAD_AT_RETURN: 7d96d19
TREE_AT_RETURN: 9 modified, 4 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-REFINE_iter1_audit.md
BATTERY:
  pytest:           PASS 1111 passed, 1 skipped
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  R1  MET — allowlist 13->16 added exactly {time,operator,array}, tkinter absent+documented; 3 gate-pass + 2 real-harness green; RC4/RC5 arms byte-identical
  R2  MET — 3 local catch_warnings/simplefilter sites (2938/2957/3418), zero warnings.filterwarnings; 44-case matrix: 20/20 verdicts identical, only 4 R1-allowlist reasons differ; leaks 9->0
  R3  MET — diff = import + version + 3 suppression sites + allowlist; _io_exec_parse_pairs byte-identical; harness/budget/stats/census/seam/verdict untouched; F4 not touched
  R4  MET — "0.9.0-exec1b1" module:945; 13 forced pins minimal 1:1 (12 literals/prose + allowlist-set 13->16); no assertion weakened
  R5  MET — battery green; tree_audit PASS (scope 9/9, byte-identity 876 files, EOL 12 files); CR=0; 0 orphans/temp dirs
  R6  MET — base @85b85e3: 9 failed right reasons; verdict assertion passes at base, only warning assertion fails; worktree removed
  R7  MET — allowlist comment (additions+tkinter+provenance), 3 suppression comments, gate residual-risk statement byte-unchanged
  P1  CLOSED — test_exclusion_durability.py:563 "exec1b1 marker" vs assertion :567 "0.9.0-exec1b1"; TOMB-1/HARDEN parenthetical kept
  P2  CLOSED — test_defer_source.py:30 "exec1b1 pins here" vs assertion :320; migration prose kept
  P3  CLOSED — test_exec1a_payload_census.py:703 "the exec1b1 build" vs assertion :706
  P4  CLOSED — test_exec1b_io_exec.py:837 "the exec1b1 build" vs assertion :840
  P5  CLOSED — test_request_tombstone.py:176 "the exec1b1 build" vs assertion :178
FINDINGS:
  1. [observation] gemma_dataset_harvester.py:3501 (called :3539) — FLAG-1 residual: 2 <unknown>:1 SyntaxWarnings leak on invalid-escape io_pairs elements inside the io_exec path; no verdict/reason/stat change; zero-leak tests (test_exec1b_io_exec.py:1078-1146) do not reach this site — carried micro-fix
  2. [observation] tests/test_exec1b_io_exec.py:1082-1085 — FLAG-2: "every verdict...byte-identical" is true of the suppression but could be misread against R1's 4 allowlist-driven reason changes; tighten — next task
  3. [observation] gemma_dataset_harvester.py:2931-2936 — FLAG-3: "compile the text" loose for ast.parse (constant folding); observable claims true — next task
  4. [observation] gemma_dataset_harvester.py:3182-3186 — tkinter exclusion sound (GUI unneeded, risk surface at base)
  5. [observation] gemma_dataset_harvester.py:3396-3410 — gate remains heuristic-not-boundary; allowlist expansion capability-benign; residual statement unchanged
REQUIRED-CHANGES:
SUGGESTIONS:
  - Wrap module:3501 (_io_exec_parse_pairs) and extend the zero-leak test to the io_pairs/run_record path; tighten FLAG-2/FLAG-3 wording — owner: next harvester task (architect carry, as adjudicated)
FLAG1_DISPOSITION: accept carry — residual is console-only (no verdict/reason/stat change, same class as F2), not caught by the zero-leak tests but it is not load-bearing (a leak that cannot affect outcomes hides no bug); the next harvester task is already queued; do not spend iteration 3
UNVERIFIED:
  - "Production opt-in is now unblocked for the F5 class" — ASSERTED (not executed; no pilot-scale run)
  - "The pilot console noise was fully explained by the three wrapped sites" — PARTIALLY CONFIRMED (pilot's <unknown>:4/5 matches the wrapped multi-line gate site; the <unknown>:1 element re-parse was not observed in the pilot)
VERDICT: APPROVE
=== END RETURN ===
```
