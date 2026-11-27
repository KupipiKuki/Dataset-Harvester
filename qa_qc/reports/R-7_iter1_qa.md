# QA/QC Report — R-7, iteration 1

- Task: `R-7 | P1 | AST-based deprecation detection; reconcile fallback vs auditor symbol lists; remove "append" pending semantics verification | H-3`
- Acceptance criteria (verbatim): "Probe P3 fails-to-reproduce; `np.int64`/`list.append` never quarantined; symbol list identical in both paths"
- Binding brief: REMEDIATION_PLAN.md §3 R-7 (read; includes the R-4 `verifier` seam note and the "append = remove unless verified" default).
- Repo: HEAD `6b5a897`, tree DIRTY: `gemma_dataset_harvester.py` (+168/−22), `tests/test_remediation_r7.py` (new, 40 tests). Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| # | Gate | Result |
|---|------|--------|
| 1 | `pytest tests -v` | **PASS** — 146 passed (106 + 40) |
| 2 | byte-identity of r1–r5, `test_harvester.py`, probes vs 6b5a897 | **PASS** — all empty diffs |
| 3 | `pyflakes gemma_dataset_harvester.py tests qa_qc` | **PASS** — 0 |
| 4 | Probes | **PASS** — P3 `[INFO]` (`fresh=True, reasons=[]`), only P2a/P2b confirmed, tally **2/13**, no flips |
| 5 | Scope | **PASS (code)** — harvester + r7 test only; see note on `.opencode/agents/*.md` |
| 6 | Falsification (pre-fix worktree) | **PASS** — 22 failed / 18 passed at 6b5a897; the 5 sampled core tests fail, the 18 passers are genuine pre-fix holds |
| 7 | Adversarial detection (a)–(f) | **PASS** — 23/23 checks in `R-7_iter1_verify.py` |
| 8 | Symbol-identity criterion | **PASS** — identity (`is`) + derivation proof + import-probe evidence reproduced |
| 9 | R-11 seam | **PASS** — no config read; mapping/registry; re-route + extension verified |
| 10 | Row-loop regression (R-2/R-4/R-5 invariants) | **PASS** — quarantine never claims, idempotent, mixed → `HARVESTED_EMPTY`, split stability |
| 11 | Doc accuracy | **PASS with one precision flag** (#3) |

**Overall: PASS.** All three acceptance criteria hold; the detection is genuinely AST-based, the symbol list is a single source of truth, and the row-loop invariants that rest on `check_freshness` are intact. Non-blocking flags in §Flags (frozenset-mutation risk with concrete impact, observed blind spots, one docstring precision).

---

## 1. Battery

```
> python -m pytest tests -q
146 passed in 9.89s
per file: harvester 3, r1 17, r2 22, r3 13, r4 18, r5 33, r7 40 = 146

> git diff 6b5a897 -- tests/test_harvester.py tests/test_remediation_r1.py tests/test_remediation_r2.py \
      tests/test_remediation_r3.py tests/test_remediation_r4.py tests/test_remediation_r5.py qa_qc/probe_findings.py
(empty)

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc        -> 0

> python qa_qc/probe_findings.py
[INFO] P3 substring deprecation check ...: fresh=True, reasons=[]
[BUG-CONFIRMED] P2a, P2b
PROBES COMPLETE: 2/13 suspected defects confirmed.     (exit 1, expected)
```

All ten previously retired probes (P1a/b/c, P4, P5×3, P6, P7, P8) remain INFO; only P2a/P2b are confirmed.

**Scope note:** the only *code/test* changes are the two expected files. `.opencode/agents/{auditor,coder,qaqc}.md` are also modified, but their diffs are one-line `model:` frontmatter swaps (agent configuration, not repo code/tests) — an environment/orchestrator edit to flag for commit hygiene, not a coder scope violation.

## 2. Acceptance criteria

| Criterion | Verdict | Evidence |
|---|---|---|
| "Probe P3 fails-to-reproduce" | **PASS** | Probe line → `[INFO] … fresh=True, reasons=[]`. Firsthand: docstring, plain string, comment-with-code, f-string (literal mention), nested format spec, raw triple-quoted, multiline string spanning the symbol, and bytes literals all return `(True, [])` ((a), 8 shapes). |
| "`np.int64`/`list.append` never quarantined" | **PASS** | (c): `np.int64`, `np.int32`, `np.bool_`, `np.maximum`, `np.float64`, `my_np.bool`, `np.int64.bool`, `x.iteritems2()`, `iteritems` as a variable/string-method, `d.iteritems` (no call), `list.append`, `dict.items`, `np.items` — all `(True, [])`. Root cause: exact attribute-name equality against a derived pattern map (no prefix/substring matching) and `"append"` removed from the symbol set. |
| "symbol list identical in both paths" | **PASS** | `DEPRECATED_SYMBOLS = frozenset({"iteritems","np.bool","np.int"})`; the auditor path passes that very object (`captured["deprecated_symbols"] is gh.DEPRECATED_SYMBOLS` → True); the built-in path derives its patterns from the same constant at call time — proven by mutating the constant to `{"np.float"}` and observing the AST detector flag `np.float` and stop flagging `np.bool` ((h)). "append" absent; import-probe evidence reproduced (find_spec None, `ModuleNotFoundError`, `HAS_FRESHNESS_AUDITOR False`). |

Additional detection proof (b): genuine usage in **15 syntactic positions** (assignment, call, return, default arg, annotation, lambda body, comprehension, decorator argument, nested function, class body, `with`, `assert`, `numpy.` long form, `iteritems()` in a `return` and in a comprehension) all quarantine.

## 3. Falsification at 6b5a897 (pre-fix)

Scratch worktree at `6b5a897` + the new r7 suite: **22 failed, 18 passed** (matches the coder's claim). Sampled core tests all fail pre-fix: `test_probe_p3_docstring_mention_passes`, `test_genuine_deprecated_usage_quarantines[…iteritems()]`, `test_longer_numpy_names_never_quarantined[np.bool_]`, `test_reasons_carry_symbol_and_line_info`, `test_auditor_path_receives_the_identical_constant`, plus the R-11 seam and end-to-end tests. The 18 passers are legitimate pre-fix holds, not tautologies: pre-fix substring matching already caught `np.bool` assignments and `np.int(x)`, never matched `np.int64/np.int32/float64`, never listed `append/items`, and the java/passthrough/syntax-error/auditor-delegation paths behave identically pre- and post-fix. Worktree removed afterwards.

## 4. Row-loop invariants (the regression that matters here)

```
[PASS] (j) iteritems row quarantined end-to-end with reason "Deprecated API pattern: .iteritems() at line 2";
           only quarantine staging written; content_index + content_category untouched
[PASS] (j) quarantine stays one line across a sha change
[PASS] (j) mixed duplicate + quarantined rows stay HARVESTED_EMPTY (not HARVESTED_DUP_ONLY, R-5 semantics)
[PASS] (j) quarantine-only dataset contributes zero corpus rows
[PASS] (j) fresh rows stay on their content-owned split after a 1.0 -> 0.0 ratio flip
```

`harvest_category` itself is untouched by the diff (all 168/22 changed lines are in the module docstring and the `check_freshness` region), so the pre-staging ordering that the quarantine invariants depend on is unchanged.

## 5. R-11 seam

`FRESHNESS_STRATEGIES == {"python":"python_ast","power_systems":"python_ast","java":"java_external"}`; registry `{python_ast, java_external, passthrough}`. No non-comment read of `verifier` / `seq_len` anywhere in the module. Re-routing `python` to `passthrough` makes a deprecated record pass; extending the registry with `always_stale` and routing `power_systems` to it yields the custom reason; unknown categories pass through. (Seam works exactly as documented.)

## 6. Reason accuracy

Line numbers correct on CRLF input (`np.int` at line 3 exactly); multiple violations sorted by line with the offending symbol; same-line violations deterministic (sorted by symbol, matching the docstring's "(line, symbol)" claim).

## 7. Flags (non-blocking, for the auditor)

1. **Frozenset handed to the external auditor (the coder's flagged risk) — observed impact is not cosmetic.** `R-7_iter1_auditor_mutation.py`: with `HAS_FRESHNESS_AUDITOR` forced True and a stub that calls `deprecated_symbols.add(...)`, the harvest **raises `AttributeError` and aborts the entire category run**, leaving no dataset row (`check_freshness` has no try/except in the row loop). The package is not installed here, so whether the real API mutates is unknown; `dataset_freshness_auditor`'s documented signature takes a `deprecated_symbols` collection. Recommendation for R-15/R-16 (or now): verify the real package's read-only contract, and if it mutates, pass `set(DEPRECATED_SYMBOLS)` while keeping a test that asserts **contents** equality (identity is stronger than the criterion requires). Until then the auditor path is dormant by construction.
2. **Documented blind spots (recorded, per triage):** `import numpy as arr; arr.bool` → fresh (no alias tracking); `getattr(np, "bool")` → fresh; `from numpy import bool as npbool; npbool(True)` and `from numpy import int` → fresh (bare-`Name` exclusion, documented in the helper docstring). One addition not mentioned in the coder's notes: a **shadowed local `np`** (e.g. `np = object(); np.bool`) is flagged — a false positive inherent to qualifier matching; suggest a one-line doc note under the same limitation list.
3. **Module docstring precision:** "- Freshness checking is AST-based (R-7): … docstring/string/comment mentions … never quarantine" is unconditional, but when `dataset_freshness_auditor` is installed the AST walker is skipped and freshness is whatever that package does (the pre-existing delegation). Suggest qualifying it as "in the built-in path" so the guarantee is not read as universal; relevant to the R-15/R-16 green-with-auditor scenario.
4. **Scope hygiene:** `.opencode/agents/*.md` model frontmatter edits are present in the tree (not code/tests); confirm they belong to the orchestrator before the R-7 commit.
5. Minor, no action: `_deprecated_symbol_patterns()` rebuilds on every record (trivial cost); `v.iteritems` without a call is not flagged (the plan targets `.iteritems()` calls).

## 8. Doc accuracy (checked against behaviour)

Module R-7 note, bare-`Name` exclusion, parse-reuse rationale, "append" verification attempt, alias equivalence, "(line, symbol)" sort and the R-11 no-config-key note are all present and match observed behaviour (flag 3 only concerns the auditor-installed configuration).

## QA artifacts

- `qa_qc/reports/R-7_iter1_verify.py` — 23 checks, all PASS (exit 0)
- `qa_qc/reports/R-7_iter1_auditor_mutation.py` — end-to-end observation of the frozenset-mutation failure mode

VERDICT: PASS