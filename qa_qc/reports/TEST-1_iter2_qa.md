# TEST-1 — iteration 2 — QA/QC verification report

Repo: `O:\Data\Programming\Github\Dataset Harvester` (branch `main`, HEAD `6da1d14`)
Task: **TEST-1** (post-closure, TEST-ONLY) — pin `qa_qc/probe_findings.py`'s inverted exit semantics.
Iteration 1: QAQC **PASS**, auditor **REJECT** (one material gap + one docstring over-claim).
Iteration 2 coder changes: (1) new pin `test_sentinel_exits_one_when_a_defect_reconfirms`;
(2) docstring failure-mode → owning-test map.
Verifier: QA/QC subagent (independent model family). Date: 2026-11-30.
**No source or test file was modified by this verification.** All scratch harnesses live outside the
repo (`%TEMP%\opencode\…`).

---

## 0. Verdict on the two required changes (summary)

| Required change | Verdict | Evidence |
|---|---|---|
| RC1 — add `test_sentinel_exits_one_when_a_defect_reconfirms` that catches the sentinel-ignores-evidence class | **MET** | Independently replayed: against the neutered probe (sentinel branch → unconditional `sys.exit(0)`, printed strings kept) the new test **FAILS on `assert 0 == 1`** while the probe still prints `[BUG-CONFIRMED] P2b`, 12 `[INFO]`, `PROBES COMPLETE: 1/13 suspected defects confirmed.`, `SENTINEL: regression - 1 probe(s) re-confirmed - exit 1`. Against the REAL probe + P2b-reverted module it **PASSES**. The four iteration-1 pins still **PASS** against the neutered probe → the new pin is the only thing that catches it (§3). |
| RC2 — docstring names which test owns which failure mode | **MET** | The enumerated map is empirically correct: six mutants were run against the current test file and each class fires exactly the owning pin(s) (§4). The C3 docstring no longer claims the neuter class; the module non-vacuity paragraph now records the executed falsification. Only nit: the lead sentence "exactly one owning test" is loose for the INVERSION pair and the WORDING pair (the enumerated map itself is explicit and accurate). |

---

## 1. Mandatory battery — commands, exit codes, trimmed output

| # | Command (cwd = repo root) | Exit | Observed (trimmed) | Verdict |
|---|---|---|---|---|
| 1 | `python -m pytest tests -q` | 0 | `642 passed, 1 skipped in 68.58s` | PASS (matches the mandated 642/1) |
| 1b | `python -m pytest tests -q --ignore=tests/test_remediation_test1.py` (baseline) | 0 | `637 passed, 1 skipped in 63.46s` | PASS — 637 + 5 = 642, exactly the new file's 5 tests; **no existing test weakened/removed** |
| 2 | `python -m pytest tests/test_remediation_test1.py -v` | 0 | `5 passed in 8.80s` — `test_default_mode_exits_one_after_all_fixes PASSED`, `test_sentinel_exits_zero PASSED`, `test_sentinel_inverts_the_default_exit PASSED`, `test_sentinel_output_states_the_inverted_contract PASSED`, `test_sentinel_exits_one_when_a_defect_reconfirms PASSED` | PASS |
| 3 | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | 0 | (no output) | PASS — zero findings |
| 4 | `python qa_qc/probe_findings.py` | **1** | `PROBES COMPLETE: 0/13 suspected defects confirmed.` (13 × `[INFO]`) | PASS (expected inverted default exit) |
| 5 | `python qa_qc/probe_findings.py --expect-fixed` | **0** | `SENTINEL: all probes fixed (0 confirmed) - exit 0` | PASS |
| 6 | tree audit (mandated `--expect ""`, see §1.1) | 1 | residual names **only** `COMPLETION_SUBPLAN.md`; `untracked: PASS`; `eol: PASS` | PASS — no genuine coder-scope issue |

### 1.1 Tree audit

```
> python qa_qc/tree_audit.py --expect= --allow-untracked "tests/test_remediation_test1.py,.github/,pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"

=== TREE AUDIT ===
[1] SCOPE
  tracked modified : 1 (expected 0)
    UNEXPECTED COMPLETION_SUBPLAN.md
  untracked        : 4 (all allowed)
  untracked: PASS
[2] BYTE-IDENTITY (content identity vs HEAD)
    MISMATCH COMPLETION_SUBPLAN.md: content differs from HEAD
[3] EOL (CR = 0 in every modified/untracked text file)
  checked 5 text file(s), 0 binary skipped
  eol: PASS
=== VERDICT ===
  FAIL scope: modified file(s) outside --expect: COMPLETION_SUBPLAN.md
  FAIL byte-identity: change outside --expect: COMPLETION_SUBPLAN.md
TREE AUDIT: FAIL        (exit 1)
```

*Environmental note:* PowerShell drops an empty-string argument, so the literal `--expect ""` reached
argparse as a missing value (`error: argument --expect: expected one argument`, exit 2). The equivalent
`--expect=` (empty list) was used; `split_list("") == []`, so the audit logic is identical.

**Residual attribution (only genuine coder-scope issues are reported):**
* `COMPLETION_SUBPLAN.md` — the parent orchestrator's own journal (per the task statement, intentionally
  dirty; D2 already upheld in iteration 1). **Not a coder violation.**
* `qa_qc/reports/TEST-1_iter1_audit.md` — the auditor's artifact. It carried CR when the task was
  dispatched; it has since been normalized by the orchestrator — re-measured here: **CR = 0** in all five
  tracked/untracked text files, and the audit's own EOL leg reports `eol: PASS`. **Not a coder violation.**
* The coder's two new files (`tests/test_remediation_test1.py`, `qa_qc/reports/TEST-1_iter1_coder.md`) and
  the QA/auditor reports are all inside the allowed prefixes → `untracked: PASS`, `eol: PASS`.
→ **Zero genuine coder-scope issues.**

---

## 2. Reading of the new test (whole file re-read, 239 lines)

`tests/test_remediation_test1.py::test_sentinel_exits_one_when_a_defect_reconfirms(tmp_path)` (lines 184-239):

* **Real subprocess, real exit codes.** It calls the module's `_run_probe` →
  `subprocess.run([sys.executable, str(PROBE_SCRIPT), *args], capture_output=True, encoding="utf-8",
  errors="replace", timeout=180, check=False)`; the asserted value is `completed.returncode` of the child
  interpreter. No monkeypatched return codes, no in-process import of the probe.
* **Absolute script path.** `PROBE_SCRIPT = Path(__file__).resolve().parents[1] / "qa_qc" /
  "probe_findings.py"` (line 73) — resolved from `__file__`, never from cwd. The module source is read from
  `PROBE_SCRIPT.parents[1] / "gemma_dataset_harvester.py"` (line 200) — likewise absolute.
* **The REAL probe script is used**; only the *module* is mutated, and the mutated module is written into
  pytest's `tmp_path` (never into the repo). The probe is pointed at that temp "repo dir" via its
  documented positional argument (probe_findings.py:32), so `REPO = tmp_path` and `sys.path[0]` is the
  mutated module — empirically proven by the observed `[BUG-CONFIRMED] P2b` line (the unmutated module
  prints INFO for P2b).
* **The mutation is hard-asserted.** `assert module_text.count(old) == 1` (line 206) with a drift message
  naming the re-anchor requirement — the test cannot pass on a no-op mutation. Verified independently:
  with a module copy lacking the target the test **fails loudly** with
  `P2b mutation target not found exactly once in gemma_dataset_harvester.py — source drifted; re-anchor
  this pin` (not a vacuous pass, not an error swallow).
* **It does NOT use the module-scoped `sentinel_run` fixture.** Signature is `(tmp_path: Path)` only; it
  invokes `_run_probe(str(tmp_path), "--expect-fixed")` itself — a distinct, defect-reconfirming run.
* **Assertions match the auditor's required set exactly:** `returncode == 1`; exactly one line starting
  `[BUG-CONFIRMED]` containing `P2b`; exactly `PROBE_COUNT - 1` (12) `[INFO]` lines; stdout contains
  `PROBES COMPLETE: 1/13`; contains `regression` and `1 probe(s) re-confirmed`.
* **Test-only fence honored:** writes are confined to `tmp_path` (and the probe's own OS temp dirs); no
  production file, no probe-script edit, nothing committed/staged.

---

## 3. Independent mutant replay (my own sandbox — not the coder's)

Harness: `%TEMP%\opencode\test1_iter2_mutant.py` (outside the repo). It imports the **real** test module,
builds a neutered probe copy in a temp "fake repo" (so `PROBE_SCRIPT.parents[1]` still resolves to a
directory holding a copy of `gemma_dataset_harvester.py` — the real test function runs **unmodified**), and
executes the real test functions.

Mutation applied (exactly as the auditor specified): `sys.exit(0 if confirmed == 0 else 1)`
(occurrence count in the probe: **1**) → `sys.exit(0)`, printed strings untouched.

```
probe: occurrences of sentinel exit line = 1
neuter applied: True

(a) NEW TEST vs REAL probe              -> PASS
(b) NEW TEST vs NEUTERED probe           -> FAIL | "--expect-fixed exited 0 despite a re-confirmed
                                            defect - the sentinel ignores evidence (stdout:)"
    (b) what the neutered probe actually printed:
        returncode : 0
        bug lines  : ['[BUG-CONFIRMED] P2b async def functions are never harvested
                       (only ast.FunctionDef checked): slice_python_functions(async src) == []']
        info count : 12
        summary    : ['PROBES COMPLETE: 1/13 suspected defects confirmed.']
        sentinel   : ['SENTINEL: regression - 1 probe(s) re-confirmed - exit 1']
(c) FOUR iteration-1 pins vs NEUTERED probe (observed codes: default rc=1, sentinel rc=0):
      PASS  test_default_mode_exits_one_after_all_fixes
      PASS  test_sentinel_exits_zero
      PASS  test_sentinel_inverts_the_default_exit
      PASS  test_sentinel_output_states_the_inverted_contract
(d) NEW TEST vs drifted module (P2b target absent) -> FAIL |
      "P2b mutation target not found exactly once in gemma_dataset_harvester.py - source drifted;
       re-anchor this pin"
```

**Pytest-level replay** (the current repo test file, copied unmodified into a temp fake repo whose
`qa_qc/probe_findings.py` is the neutered copy):

```
=== pytest-level replay: neutered probe + UNMODIFIED copy of the repo test file ===
>       assert reconfirm_run.returncode == 1, (
E       AssertionError: --expect-fixed exited 0 despite a re-confirmed defect - the sentinel ignores evidence (stdout:)
E         [BUG-CONFIRMED] P2b async def functions are never harvested (only ast.FunctionDef checked): slice_python_functions(async src) == []
E         ... (12 x [INFO]) ...
E         PROBES COMPLETE: 1/13 suspected defects confirmed.
E         SENTINEL: regression - 1 probe(s) re-confirmed - exit 1
E         assert 0 == 1
========================= 1 failed, 4 passed in 9.21s =========================
```

Conclusions (each independently reproduced, not taken from the coder's report):
1. The new pin **passes** against the real probe + a genuinely re-confirmed defect → it is not a tautology.
2. The new pin **fails on the return-code assertion** against the neutered probe while the probe still
   prints the full regression evidence (1 BUG-CONFIRMED, 12 INFO, 1/13, regression wording) → the pin
   targets the *exit code*, which is exactly the property the wording asserts cannot prove.
3. The four iteration-1 pins **still pass** against the same neutered probe → the blind spot the auditor
   found is confirmed and is now covered by the new pin alone (1 failed / 4 passed).
4. The drift guard is loud, not silent → the pin cannot pass vacuously if the module source moves.

---

## 4. Docstring accuracy — the failure-mode map, validated empirically

Harness: `%TEMP%\opencode\test1_iter2_ownermap.py` — six probe mutants, each run against the **current**
repo test file (copied unmodified into a temp fake repo) under pytest; the failing test names are the
owner map:

| Mutant | Failing tests | Docstring claim | Verdict |
|---|---|---|---|
| M1 sentinel INVERTED (exits 1 in the fixed state) | `test_sentinel_exits_zero` (C2), `test_sentinel_inverts_the_default_exit`, `test_sentinel_exits_one_when_a_defect_reconfirms` | INVERSION → C1/C2 pair | ✔ C2 fires |
| M2 default INVERTED (exits 0 in the fixed state) | `test_default_mode_exits_one_after_all_fixes` (C1), `test_sentinel_inverts_the_default_exit` | INVERSION → C1/C2 pair | ✔ C1 fires |
| M3 BOTH modes exit 0 (codes agree) | C1, C3, new test | BOTH-CODES-AGREE → C3 relation assert | ✔ C3 fires |
| M4 BOTH modes exit 1 (codes agree) | C2, C3 | BOTH-CODES-AGREE → C3 | ✔ C3 fires |
| M5 sentinel SUCCESS wording reworded | C2 (exact line), `test_sentinel_output_states_the_inverted_contract` (C4) | WORDING → C4 | ✔ C4 fires |
| M6 sentinel FAILURE wording reworded | **only** `test_sentinel_exits_one_when_a_defect_reconfirms` | WORDING → C4 + the re-confirm test's failure-wording asserts | ✔ exactly as claimed |
| M7 sentinel IGNORES EVIDENCE (constant 0) (§3) | **only** `test_sentinel_exits_one_when_a_defect_reconfirms` | SENTINEL-IGNORES-EVIDENCE → new test | ✔ exactly as claimed |

Every enumerated class has a firing owner, and every owner fires for its class. The C3 docstring now says
it pins **only** the codes-agree class and points the constant-0 class at the new test — that is exactly
what the data above shows (C3 PASSES against M7). The iteration-1 over-claim ("the relation assert catches
both modes exit 0 (sentinel neutered)") is gone.

**Residual nit (non-blocking):** the module header's lead sentence "Every hazard D-10 guards against has
exactly one owning test" is loose — INVERSION is owned by the C1/C2 *pair* and WORDING by C4 *plus* the
re-confirm test's wording asserts. The enumerated map immediately below is explicit and accurate, so this
is a one-phrase imprecision, not a material over-claim. Optional tightening: "exactly one owning pin (or
pin set)".

---

## 5. Scope

```
> git status --porcelain=v1
 M COMPLETION_SUBPLAN.md                      (orchestrator's journal — environmental)
?? qa_qc/reports/TEST-1_iter1_audit.md        (auditor artifact)
?? qa_qc/reports/TEST-1_iter1_coder.md        (coder report)
?? qa_qc/reports/TEST-1_iter1_qa.md           (iteration-1 QAQC report)
?? tests/test_remediation_test1.py            (the change under test)

> git diff --name-only
COMPLETION_SUBPLAN.md

> git hash-object gemma_dataset_harvester.py  = 6bc1b455e9c1e4fd97d687ba117d748be52a33f9
> git rev-parse HEAD:gemma_dataset_harvester.py = 6bc1b455e9c1e4fd97d687ba117d748be52a33f9   (identical)
> git hash-object qa_qc/probe_findings.py      = f64d650a5142ed5e7071abd69cd251aad2562b0c
> git rev-parse HEAD:qa_qc/probe_findings.py  = f64d650a5142ed5e7071abd69cd251aad2562b0c   (identical)
```

* **Production code and the probe are byte-identical to HEAD** (hash match; `qa_qc/probe_findings.py`'s
  mtime is still 2026-11-28) — no production change, as the task requires.
* **Only the test file changed** since iteration 1 (6938 → 11352 bytes; the four iteration-1 pins and
  their assertions are byte-identical — verified by re-running the iteration-1 mutation matrix against the
  current file in §4: C1/C2/C3/C4 still fire for their own classes).
* **No existing test weakened**: no tracked test file modified; suite 637 → 642 = +5 = exactly the new
  file's 5 tests.
* Nothing staged, nothing committed; no stray artifacts (git status identical after every run above).

---

## 6. Spot-check quality of the iteration-2 change

* **Root cause of the auditor's gap addressed, not masked.** The gap was a missing *discriminator*
  (the "only when" half of the sentinel contract). The new pin manufactures a genuine re-confirmed defect
  and demands the exit code, rather than special-casing the probe or weakening any assertion.
* **No swallowed exceptions / no weakened asserts / no changed public behavior.** The four iteration-1
  pins keep their names, bodies and assertions.
* **Cost:** one extra subprocess run (~2.4 s) per suite execution; module runtime 8.8 s for 5 tests.
  Acceptable and consistent with the task's intent.
* **Fragility, accepted and loud:** the pin is anchored to two source-text facts
  (`isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))` in the module, and the probe's
  `<repo_dir>` positional argument). Both are hard-asserted / fail loudly rather than silently passing;
  they join the "must-update-in-the-same-change" family the coder already flagged (0/13 literal, 13 probe
  count, exact sentinel strings). Note for SPLIT-1/A-1.
* **Encoding nit (cosmetic only):** the new assertion message contains an em dash that renders as `?` on a
  legacy Windows console codepage (observed in the replay output). It does not affect the assertion
  (data, not message, is asserted) and CI runs `ubuntu-latest` (UTF-8). Not a failure.
* **Cross-reference accuracy:** the module docstring claims the executed non-vacuity output is recorded in
  `qa_qc/reports/TEST-1_iter1_coder.md` (iteration-2 section) — verified: that section exists
  (coder report lines 9-117) and its recorded control/neutered outcomes match my independent replay
  exactly.

---

## 7. Verdict

Battery: 6/6 executed, all green for non-environmental reasons (tree-audit residual = the orchestrator's
journal only; the auditor's artifact has already been EOL-normalized → `eol: PASS`). RC1 and RC2 are both
**met**: the new pin is real, hard-asserted, out-of-process, and independently proven to be the only test
that catches the sentinel-ignores-evidence mutant (1 failed / 4 passed against the neutered probe), while
the failure-mode map in the docstring was validated class-by-class against six further mutants. Scope is
clean (production code and probe hash-identical to HEAD; 637 → 642 = +5; no existing test weakened).

**VERDICT: PASS**
