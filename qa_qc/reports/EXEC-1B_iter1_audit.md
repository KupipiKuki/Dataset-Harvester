# EXEC-1B — AUDITOR report (iterations 1–3, FINAL gate)

> Role: AUDITOR (DeepSeek V4.1 Flash — third model family, independent of the
> coder Qwen3.8 Flash and the architect Qwen4 Max) · mode A (repo access) ·
> gate over the coder's iterations 1–3. **Read-only**: no task file touched; one
> report + auditor probe scripts under `qa_qc/reports/` written. No commit made.
> Security-sensitive task; the owner accepted the v1 residual-risk posture
> 2026-12-12 (cycle log `OWNER DECISION — EXEC-1B residual-risk acceptance`, l.652).

---

## 1. Verdict summary

**APPROVE.** The task is done to audit standard. My own re-run battery is green
(1103 passed / 1 skipped, pyflakes 0, sentinel 0/13 exit 0, tree_audit PASS); my
own crafted probes independently confirm the RC5 alias closure (zero spawns, zero
mkdtemp, victim never created on the real harness path), the B3 harness shape, the
B1 unconfigured byte-identity against a fresh `f2d697d` worktree, the surface-sha
invariance, and the surviving `sys.settrace` residual gate-passes (pre-existing,
enumerated, owner-accepted). No NEW undocumented escape; no invariant broken; no
load-bearing test gap; no weakened test (my independent sha proves the test file's
36818-byte iteration-2 prefix is byte-exact). The operator pilot may be scheduled
post-commit.

The iteration-2 FAILURES-1 (the bare-Name alias escape) is CLOSED, and the
iteration-3 fix (RC5) generalises rather than satisfies the fixture: two structural
arms over ANY `ast.Name` (Load or Store) and ANY `ast.Attribute` reference named
like a forbidden callable, backed by 16 new tests proven load-bearing in both
directions (QAQC's M-proof, which I spot-verified via the two arm sites).

---

## 2. Battery (observed, this session)

```
> python -m pytest tests -q
1103 passed, 1 skipped in 132.50s                              [exit 0]
> python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
(quiet)                                                        [exit 0]
> python qa_qc/probe_findings.py --expect-fixed
PROBES COMPLETE: 0/13 suspected defects confirmed.
SENTINEL: all probes fixed (0 confirmed) - exit 0              [exit 0]
> python qa_qc/probe_findings.py
PROBES COMPLETE: 0/13 suspected defects confirmed.             [exit 1 — not a gate]
> python gemma_dataset_harvester.py --help
[exit 0]
> python qa_qc/tree_audit.py --expect "<9 declared>" --allow-untracked "tests/test_exec1b_io_exec.py,qa_qc/reports/"
[1] SCOPE            tracked modified 9 (expected 9) PASS ; untracked 54 (all allowed) PASS
[2] BYTE-IDENTITY    813 tracked checked; only the 9 declared differ  PASS
[3] EOL              checked 55 text, 8 binary; CR=0 everywhere       PASS
TREE AUDIT: PASS                                                [exit 0]
```

**My independent evidence artifacts** (crafted payloads only; no real corpus code;
no orphan processes/temp dirs left; `harvested_datasets/` and `harvester_state.db`
untouched — the DB's last write is 12/02/2026 11:37:28):

* `exec1b_iter1_audit_probe.py` — 22 gate cases → **0 mismatches**. Alias routes
  (`h = __import__`, `e = eval`, `x = exec`, `f = open`, `h.eval`, dict-map,
  `open = 1` Store, `lambda: eval`, `a, b = eval, open`) all BLOCKED; `re.compile`
  called AND uncalled BLOCKED; `re.match` / dict-key `'open'` / method-def `eval`
  (uncalled) / parameter `open` (unref) ALLOWED; happy path ALLOWED.
* `exec1b_iter1_audit_probe2.py` — end-to-end harness with spawn + mkdtemp spies on
  the file-write alias vector `f = open; f(<victim>,'w')`: `ok=False`,
  reason `pre-gate: reference to forbidden callable 'open' (alias-safe)`,
  **spawns=0 dirs=0 victim exists=False**. On the SAME run the `sys.settrace`
  residual gate-passes (`gate reason = None`).
* `exec1b_iter1_audit_probe3.py` — surface sha of the SAME record identical under
  `python_ast` and `io_exec` (`29ec44f4…`); taxonomy 11; SCHEMA_VERSION 11;
  HARVESTER_VERSION `0.9.0-exec1b`; `io_exec` absent from defaults.
* `exec1b_iter1_audit_probe4.py` — real child call: argv
  `[python.exe, -I, -B, <tmp>\candidate.py]`; env `{'SYSTEMROOT': 'C:\\Windows'}`
  (SYSTEMROOT-only); cwd = isolated temp dir ≠ repo; timeout 2.0; stdin `b'x\n'`
  (newline appended); capture_output True; temp dir removed after; 0 orphans.
* **B1 byte-identity (independent)**: ran the QAQC harness on a fresh `f2d697d`
  worktree and the working tree over 4 crafted datasets; after stripping volatile
  stamps (updated_at/harvested_at) and normalizing the run dir name, the snapshots
  are **BYTE-IDENTICAL: True**; staging hashes equal; state rows equal; dataset
  order equal; `executed_test_stats` absent from manifest/staging/payload on BOTH
  trees. Worktree + run dir removed afterwards.
* **Test-file append-only (independent)**: the first 36818 bytes of the 44131-byte
  `tests/test_exec1b_io_exec.py` hash to
  `377f6314a8e6b730eb98385ba4a61027a499d4b4a3bfbaefbd98d3ad7aac5d41` — the QAQC's
  independently recorded iteration-2 prefix; byte 36818 is `\n` and byte 36819 is
  `\n` (blank separator) = nothing in the original 872-line file survived changed.

---

## 3. Review dimensions (in the handoff's order)

### 3.1 Security posture honesty — **PASS (with a stage-C wording carry)**

The residual-risk statement (`gemma_dataset_harvester.py:3114-3133`, the security
block; `:3359-3381`, the gate docstring) is TRUE and complete post-RC5. Every claim
I could execute matched behaviour:

* "BLAST-RADIUS LIMITATION, NOT A SECURITY BOUNDARY" — true: if the gate is evaded
  the child acts as the process user; the block states this plainly.
* "runtime-built names deferring the check to exec-time" / "the gate reviews SOURCE,
  not runtime behavior" — true; `__builtins__['eval']` (a string-key subscript)
  gate-passes (my probe), and the settrace route gate-passes (my probe2).
* The five enumerated residual classes (docstring `:3369-3377`) are each real and
  each pre-existing: object-graph walks without literal dunders (incl. the
  `__builtins__`-dict-subscript parenthetical), runtime string assembly, hostile
  pair stdin, the allowlist's own power (`sys`), unreaped grandchildren. The
  surviving `sys.settrace` + allowlisted-frame → `f_globals['__builtins__']['eval']`
  capability route falls inside TWO of them ("allowlist power (sys)" and the
  object-graph class's `__builtins__`-subscript parenthetical), and it is
  byte-identical at iteration 2 (QAQC's replay proves identical gate verdict and
  identical capability). It is therefore an **owner-accepted residual, not a
  finding**.
* **Wording nuance (stage-C carry, non-material):** the class NAME "object-graph
  walks *without literal dunders*" is narrower than the surviving mechanism (that
  route uses the literal dunder NAME `__builtins__`) — QAQC's flag. However the
  parenthetical gloss explicitly subsumes "names recovered from `__builtins__`-style
  dict subscripts", so the enumeration AS WRITTEN is truthful; only the class LABEL
  is loose. This is a SUGGESTION for stage C, **not** material: (a) there is no new
  capability relative to iteration 2, (b) the mechanism is inside two enumerated
  classes, (c) a wording change would not alter any executed behaviour and would
  force a needless coder iteration against a now-exhausted cap. Recorded as finding 4.

No sentence in the changed regions overclaims. The top security block is unchanged
since iteration 1 — its phrases remain true.

### 3.2 The referred judgment — `re.compile` — **ACCEPT the conservative arm; do not special-case**

I ruled on the referred position and **agree with QAQC's measured conclusion**, for
(non-taste) reasons of verified invariance:

1. The called form `re.compile('x')` was **already** quarantined at iteration 2 by
   RC4(b) — my probe reproduces `pre-gate: attribute-form call to .compile() is
   forbidden`. A receiver-sensitive exception for `re.compile` would **relax** an
   iteration-2 verified behaviour, which the coder is forbidden to do.
2. RC5(b)'s **incremental** cost over RC4(b) is limited to the *uncalled* attribute
   reference (`p = re.compile`) — my probe shows it now BLOCKED with
   `…attribute '.compile' (alias-safe)`; `re.match` still ALLOWED.
3. A receiver-sensitive exception (`re.compile` allowed, `x.compile` rejected) would
   not cover `import re as r; r.compile` and would introduce a bypass-shaped
   inconsistency in the exact arm that exists to close the alias class.
4. The false-positive cost is documented (`:3359-3366`, "a quarantine reason, never a
   compromise") and the pilot-first rail is the operator backstop that measures it.

**Ruling: accept the conservative arm; no v1 code exception.** The correct place to
revisit, IF the pilot shows a material `re.compile`-in-variable quarantine rate on
real `io_pairs` records, is stage C (allowlist + isolation), not a v1 gate
exception. Recorded as a SUGGESTION measurement point for the pilot (finding 3).

### 3.3 Gate / harness invariants — **PASS**

* **Zero-execution for non-io / gate-rejected payloads** — structural and pinned:
  the gate runs first (`_io_exec_run_record` `:3500`), and `mkdtemp` (`:3518`) is
  only reached after the gate returns None. My probe2 proves the alias payload
  reaches the gate and spawns nothing; suite tests
  `test_gate_rejects_with_zero_execution` / `test_gate_rejection_leaves_no_file_*`
  / the RC5 alias tests spy `subprocess.run` AND `tempfile.mkdtemp`. B2
  non-io passthrough is spy-pinned to 0 spawns across all four classes.
* **Sanctioned subprocess surface is exactly one site** — the amended exec1a pin
  (`tests/test_exec1a_payload_census.py:324-394`) pins exactly one top-level
  `import subprocess` and exactly one `subprocess.run` Attribute-call whose
  enclosing function is `_io_exec_run_record` (parent-chain walk). My read confirms
  the pin shape; the QAQC M-pin (injected second site → FAIL; from-import/aliased/
  nested each fail an arm) and my reading of the pin's arms agree. The Q's five
  hunk-address reading — I independently count **11 module hunks** total in
  `git diff f2d697d`, the same set as iterations 1–2; the +46 iteration-3 delta
  lies entirely inside the single EXEC-1B hunk `@@ -3072,6 +3090,537 @@` (485→531).
* **Budget/timeout/cleanup/orphans** — `EXEC1B_RECORD_BUDGET_SECONDS=10.0`,
  `EXEC1B_PAIR_TIMEOUT_SECONDS=2.0`, per-pair `min(2.0, remaining)` (`:3534`),
  budget exhaustion → bounded reason naming completed/total and 0 further spawns
  (`:3527-3533`), temp dir removed in `finally` (`:3581-3582`). My probe4 confirms
  cleanup and 0 orphans; `test_timeout_leaves_no_orphan_child` and
  `test_timeout_with_tiny_budget_fails` pin it.
* **Env scrub + `-I`/`-B` + cwd isolation** — my probe4: SYSTEMROOT-only env,
  `-I -B` flags, cwd = the per-record temp dir, child sees `no_user_site=1
  ignore_environment=1 safe_path=1 dont_write_bytecode=1`.
* **Stats informational-only** — sparse `executed_test_stats` key, 7 explicit-zero
  keys, opt-in + ≥1 attempt only, rewritten each scan, manifest fixed end position
  (`:9929-9939`), and no routing: taxonomy 11, no re-eligibility change, no schema
  bump (my probe3 and `test_stats_never_route_anything`, `test_key_absent_*`). The
  end-to-end quarantine routing test confirms a mismatch quarantines through the
  UNCHANGED seam (`audit_failures` naming the io-exec reason).
* **Surface-sha invariance / no new record fields** — my probe3: identical surface
  sha under both strategies; staged field set is the 7 legacy fields; staging bytes
  carry no stats key; dedup target-only.
* **Unconfigured byte-identity** — my independent B1 run (above) confirms.
* **Taxonomy/schema untouched** — 11 status codes; SCHEMA_VERSION 11;
  `PRAGMA user_version == 11`.

### 3.4 Test adequacy — **PASS; verification limit is an adequate process carry**

* 61 executor tests + the amended pin, both-direction mutation proofs (arm (a)
  excised → 4 fail; arm (b) excised → 2 fail; both → all 16 fail; honest tree
  16/16 green — QAQC executed; I confirmed the two arm sites exist and behave).
* The three load-bearing surfaces are each pinned: the gate arms (alias matrix +
  victim-non-creation + Store context + no-over-reject), the harness shape (spy +
  real-child flags + timeout/cleanup), and the B1/B6/B7 invariance surfaces.
* **The disclosed verification limit** (the byte-exact iteration-2 MODULE text is
  unrecoverable — never committed under the dirty-tree protocol; no 640899-byte blob
  in the object store) is honestly stated and **sufficient**, because the scope
  claim is independently reconstructible from four non-brittle legs: (a) the +46
  hunk/anchor arithmetic, (b) the **byte-exact iteration-2 TEST file** (which I
  independently proved by sha to be the exact prefix of the iteration-3 file, and
  which is 45/45 green against the iteration-3 module), (c) the 0-regression
  62-payload replay, and (d) the identical 35/35 B2–B8 evidence re-run. A byte diff
  of an uncommitted module is impossible; the surviving reconstruction is
  falsifiable (a template/gate change outside the two permitted regions would move
  an anchor or break a pinned test) and the QAQC's independent M-proofs and my two
  probes would surface a silent weakening. **Not a process carry that blocks.**
* No prior test weakened: the census arms (a)/(b) are character-identical to their
  base form apart from the two added collectors and the RC1 subprocess arm; the
  test file is append-only (sha-proved).

### 3.5 Coherence for the pilot and stage C — **PASS**

* **Pilot-first rail** intact in the module and the docs; the pilot is a post-commit
  operator step (out of coder/QAQC/auditor scope).
* **FP measurement points** correctly narrowed: only Name/Attribute *references* are
  rejected; method definitions, parameter names, keyword-arg names, and dict keys
  are NOT (my probe1: method-def `eval` uncalled, param `open` unref, dict-key
  `'open'` all ALLOWED). Realistic quarantine triggers — `open` as a local handle,
  `re.compile` held in a variable — are the measurement points the pilot should
  watch (my finding 3).
* **Stage-C target list** unchanged and coherent: the `sys.settrace` route, unreaped
  grandchildren, the non-Windows env `else` branch (`return {}`, one line,
  unexecuted on win32) — none is cornered or pre-empted by this change.
* **CA rule (c) semantics**: `io_exec` now EXISTS as a verifier, so `min_test_pass_rate`
  CAN be satisfied for `io_pairs` records; absent/spec/executable/other payloads
  remain unsatisfied via the census. The change does not pre-judge or corner the CA's
  criterion — it provides the execution arm the criterion needed, exactly what
  stage B was for. Nothing here re-engineers the seam or forecloses a later stage.

### 3.6 Craft — **PASS**

* Reason-string priority: the new Name/Attribute arms are placed AFTER the Call
  branch and after the dunder/`.modules` branches within the same `ast.walk`
  iteration, so the pre-existing reasons win where they fired before. My probe
  confirms called forms keep their RC4(b)/Call reasons and uncalled forms get the
  new alias-safe reason. The three iteration-2→3 shifts (D10/D11/D12) are still
  BLOCKED (only the winning arm changed); consumers pattern-match the `pre-gate: `
  prefix, which the suite pins.
* Docstring/comment truthfulness: my probes match the comment at
  `_IO_EXEC_FORBIDDEN_CALLS` (`:3178-3185`) and the docstring bullets
  (`:3330-3381`) clause-for-clause.
* Security block: present, dated, honest, owner-cited.

---

## 4. Per-criterion roll-up (all three iterations)

| # | Verdict | Evidence |
|---|---|---|
| **B1** | MET | spelling→registry→`_freshness_io_exec`; defaults unchanged; unconfigured byte-identity (my independent run, True); sparse keys absent when off |
| **B2** | MET | 4 non-io classes → `(True, [])`, spy 0 spawns |
| **B3** | MET | my probe4: argv/-I/-B/env/cwd/timeout/stdin/cleanup; real child flags; 0 orphans |
| **B4** | MET (intent closed by RC5) | every specified + alias arm BLOCKED, 0 spawns/dirs, no file; my 22-case probe 0 mismatches |
| **B5** | MET | match/mismatch/crash/timeout/budget verdicts; bounded reasons; symmetric normalization |
| **B6** | MET | 7 explicit-zero keys, sparse, fixed end position, rewritten each scan, informational only |
| **B7** | MET | 7 legacy fields, no staging stats, surface sha identical (my probe3), taxonomy 11, SCHEMA_VERSION 11 |
| **B8** | MET | `0.9.0-exec1b`; forced pins minimal; r9 pin untouched and unforced |
| **B9** | MET | 61 crafted tests; no corpus code; both-direction M-proofs |
| **B10** | MET | my re-run: 1103/1, pyflakes 0, sentinel 0/13, help 0, tree_audit PASS |
| **B11** | MET | budget/perf honesty block true; coordinator-only seam; `--revise` same seam |
| **B12** | MET | security block honest + dated + pilot rail + stage C |
| **RC1** | CLOSED | amended pin: 1 import + 1 run site in `_io_exec_run_record` |
| **RC2** | CLOSED | exec1a version pins stand |
| **RC3** | CLOSED | `import time` for the budget |
| **RC4** | CLOSED | `.modules` + attribute-form calls rejected; no over-rejection |
| **RC5** | CLOSED | bare-Name (Load/Store) + any-attribute reference rejected; my probes 0 spawns/dirs/victim |

---

## 5. Findings

1. **[observation] `gemma_dataset_harvester.py:3359-3381`** — the residual
   enumeration is truthful; the class NAME "object-graph walks without literal
   dunders" is looser than the surviving `__builtins__`-subscript mechanism, but the
   parenthetical gloss covers it. Wording carry for stage C only (see finding 4).
2. **[observation] `gemma_dataset_harvester.py:3178-3185`** — the comment correctly
   states ANY syntactic reference is rejected and names the conservative FP class;
   my probes match it.
3. **[observation] the `re.compile` FP class (`:3364`)** — `re.compile` called (RC4(b))
   and uncalled (RC5(b)) both quarantine; a real corpus record holding `re.compile`
   in a variable will quarantine. Pilot measurement point (owner/operator).
4. **[observation] residual-class label** — tighten the "without literal dunders"
   label to name the `__builtins__`-dict-subscript mechanism explicitly for stage C.
   No v1 code change implied.
5. **[observation] verification limit** — the byte-exact iteration-2 module text is
   unrecoverable; scope rests on anchor arithmetic + byte-exact test file (sha-proved)
   + 0-regression replay + 35/35 B2–B8 re-run. Adequate (falsifiable); process note
   for future dirty-tree iterations only.
6. **[observation] reason-string shifts (D10/D11/D12)** — still blocked; only the
   winning arm changed. Consumers match `pre-gate: ` only.
7. **[observation] unreaped grandchildren + non-Windows env branch** — unexecuted on
   win32; documented residual / one-line else-branch; stage C.

No `[material]` findings.

---

## 6. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (stage B)
ROLE: AUDITOR
ITERATION: 3 (gate over iterations 1-3)
MODE: A (repo access)
BASE_COMMIT: f2d697d
HEAD_AT_RETURN: 9722564
TREE_AT_RETURN: 9 modified, 54 untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter1_audit.md
BATTERY:
  pytest:           PASS 1103 passed, 1 skipped (132.50s, exit 0)
  pyflakes:         PASS exit 0
  probes-sentinel:  PASS exit 0 (0/13 confirmed)
  probes-default:   0/13 confirmed, exit 1 (not a gate)
  scope:            CLEAN (9 modified tracked = 9 declared; 54 untracked all allowed)
  byte-identity:    CLEAN (tree_audit: 813 tracked checked, only the 9 declared differ)
  eol:              CLEAN (tree_audit: 55 text files, CR=0)
CRITERIA:
  B1  MET — spelling→registry→_freshness_io_exec; defaults unchanged; unconfigured byte-identity True (my independent f2d697d run)
  B2  MET — 4 non-io classes → (True, []), 0 spawns
  B3  MET — my probe4: argv [py,-I,-B,candidate.py], SYSTEMROOT-only env, isolated cwd, timeout 2.0, newline stdin, temp dir removed, 0 orphans
  B4  MET — every specified + alias arm BLOCKED, 0 spawns/dirs, no file (my 22-case probe: 0 mismatches)
  B5  MET — match/mismatch/crash/timeout/budget verdicts; bounded reasons; symmetric normalization
  B6  MET — 7 explicit-zero keys, sparse, fixed end position, rewritten each scan, informational only
  B7  MET — 7 legacy fields, no staging stats, surface sha identical (my probe3), taxonomy 11, SCHEMA_VERSION 11
  B8  MET — 0.9.0-exec1b; forced pins minimal; r9 pin untouched and unforced
  B9  MET — 61 crafted tests; no corpus code; both-direction M-proofs (arm sites present)
  B10 MET — 1103 passed / 1 skipped; pyflakes 0; sentinel 0/13 exit 0; help 0; tree_audit PASS
  B11 MET — budget/perf honesty block true; coordinator-only seam; --revise same seam
  B12 MET — security block honest + dated 2026-12-12 + pilot rail + stage C
  RC1 CLOSED — amended pin: exactly 1 top-level subprocess import + 1 subprocess.run in _io_exec_run_record
  RC2 CLOSED — exec1a version pins stand (minimal literals/prose)
  RC3 CLOSED — import time for the budget
  RC4 CLOSED — .modules + attribute-form calls rejected; no over-rejection
  RC5 CLOSED — bare-Name (Load/Store) + any-attribute reference rejected; my probes 0 spawns/dirs/victim
FINDINGS:
  1. [observation] gemma_dataset_harvester.py:3359-3381 — residual enumeration truthful; class NAME "without literal dunders" looser than the __builtins__-subscript mechanism (parenthetical covers it); stage-C wording carry
  2. [observation] gemma_dataset_harvester.py:3178-3185 — comment states ANY syntactic reference rejected + names the conservative FP class; my probes match
  3. [observation] gemma_dataset_harvester.py:3364 — re.compile called (RC4(b)) and uncalled (RC5(b)) both quarantine; pilot measurement point
  4. [observation] residual-class label — tighten "without literal dunders" to name the __builtins__-subscript mechanism; stage C only
  5. [observation] verification limit — byte-exact iteration-2 module unrecoverable; scope rests on anchor arithmetic + sha-proved byte-exact TEST file + 0-regression replay + 35/35 B2-B8 re-run; adequate (falsifiable)
  6. [observation] reason-string shifts (D10/D11/D12) — still blocked; only the winning arm changed; consumers match "pre-gate: " only
  7. [observation] unreaped grandchildren + non-Windows env branch — unexecuted on win32; documented residual / one-line else-branch; stage C
SUGGESTIONS:
  - Accept the conservative gate arm; do NOT special-case re.compile in v1 (correct revisit is stage C if pilot shows material quarantine) — owner: stage C
  - Tighten the residual class name to name the __builtins__-dict-subscript mechanism for stage C — owner: stage C
  - Pilot watch list: open-as-local, re.compile-in-variable (the two realistic FP triggers) — owner: operator/owner
PILOT_READINESS: ready post-commit — operator pilot against a scratch output/state DB before any production opt-in; FP measurement points recorded
UNVERIFIED:
  - Real-corpus pilot behaviour (371 io_pairs records incl. FP cost) — ASSERTED (not executed): crafted fixtures only; post-commit operator step
  - Non-Windows env branch (return {}) — NOT RUN: this host is win32
  - Grandchild survival after timeout kill — ASSERTED (documented residual; stage C)
VERDICT: APPROVE
=== END RETURN ===
```
