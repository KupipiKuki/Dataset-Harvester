# Coder Handoff — `LEVER-GUARD-1` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `84ded81`
> **Working tree at issue:** DIRTY — iteration-1 delivery + evidence
> **Budget:** iteration 2 of 3. The guard (L1–L6, L8–L10) is ACCEPTED and
> fenced; this iteration fixes ONLY the L7 finding (F1).

---

## 1. Prior-iteration FAIL item (verbatim from `qa_qc/reports/LEVER-GUARD-1_iter1_qa.md`)

> **FAILURES 1 (L7):** the binding clause "the module header claim … becomes
> TRUE for every static site" is not met — grep finds SIX static ast sites, and
> module:2499 (`slice_python_functions`) and module:3071
> (`_python_deprecation_reasons`) still leak 1 SyntaxWarning each
> (TOTAL_WARNINGS=2); the change added two false sentences asserting the
> opposite (module:950-951, tests/test_exec1b_io_exec.py:1155-1159); the coder
> report overclaims "now true for every static site". Mutation M3 → 193/193
> green with no test pinning the claim. **Required change:** either wrap both
> residual sites in the same local catch_warnings/simplefilter idiom (keeping
> their except SyntaxError handling byte-identical) and add a zero-leak
> assertion reaching both, OR scope module:939-941 to the payload-analysis
> sites and delete/reword the two "every static site" assertions; in both
> cases correct the coder report's L7 overclaim and keep pytest green.

**Architect verification (firsthand):** the six sites are module 2499, 2955,
2974, 3071, 3435, 3523; 2499 and 3071 each emit 1 SyntaxWarning on an
invalid-escape input (probe reproduced). Both are PRODUCTION paths (raw-code
slicing; python freshness).

**Architect adjudication (binding): option (a) — wrap both residual sites.**
Rationale: both are production paths, so wrapping fully closes the pilot's F2
console-noise class; the "every static site" claim then becomes TRUE (the two
added sentences become correct, no deletion needed). Issuer spec gap recorded:
the iter-1 L7 said "every static site" without enumerating all six — the
architect assumed four. The claim must also be PINNED (M3 showed no test guards
it).

---

## 2. Required change (exact scope)

1. Wrap `ast.parse` at module:2499 (`slice_python_functions`) and module:3071
   (`_python_deprecation_reasons`) in the SAME local
   `warnings.catch_warnings()` + `simplefilter("ignore", SyntaxWarning)` idiom
   as the four existing sites. **Keep their `except SyntaxError` handling
   byte-identical** — suppression only, zero behavior change (slicing output
   and deprecation reasons unchanged for every input).
2. Add zero-leak assertions reaching BOTH sites: an invalid-escape source
   through `slice_python_functions` and `_python_deprecation_reasons` records
   ZERO SyntaxWarnings (catch_warnings(record=True)) with behavior unchanged
   (non-vacuity: the raw primitive warns).
3. **Pin the claim:** add a test that guards "every static ast site is
   suppressed" — e.g. a module-AST scan asserting every `ast.parse` /
   `ast.literal_eval` call site is enclosed in a `warnings.catch_warnings`
   context (so a future unsuppressed site fails), OR a test exercising all six
   sites with invalid-escape input asserting zero total SyntaxWarnings. The
   M3-class mutation (unwrapping any site) must FAIL the suite.
4. The two "every static site" sentences (module:950-951,
   tests/test_exec1b_io_exec.py:1155-1159) become TRUE once wrapped — verify
   each clause; reword only if still loose. The header claim module:939-941
   stays (now true).
5. Correct the iter-1 report's L7 overclaim via a correction note in YOUR iter-2
   report (append, do NOT rewrite the iter-1 report — historical evidence).
6. Nothing else. The guard, consumption map, L5 update, FLAG-2/3, forced pins,
   README — all ACCEPTED and fenced byte-identical.

**Fenced byte-identical:** everything except the two suppression sites + their
comments, the new/extended tests in `tests/test_exec1b_io_exec.py` (or a new
test file if cleaner — declare it), and the two claim sentences if reworded.
Version stays `0.9.0-guard1` (no bump — same task). No new forced pins.

---

## 3. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
git status --porcelain
```

Expected: 1235 prior green + the new zero-leak/claim-pin tests (exact count);
pyflakes 0; sentinel 0/13 exit 0; CR = 0; no orphans. Plus: the six-site probe
now TOTAL_WARNINGS=0; a mutation proof on a COPY (unwrap module:2499 or 3071 →
its zero-leak test AND the claim-pin fail; honest tree green); falsification of
the new tests at the iter-1 state (they fail before the wrap).

---

## 4. Return contract

Write `qa_qc/reports/LEVER-GUARD-1_iter2_coder.md`; end it and your chat reply
with the identical block (ROLE: CODER; ITERATION: 2; BASE_COMMIT: 84ded81):

```
=== HANDOFF RETURN ===
TASK: LEVER-GUARD-1 — one-action lever guard (iteration 2: L7 six-site fix)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 84ded81
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/LEVER-GUARD-1_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  probes-sentinel:  PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - FAILURES 1 (L7)   CLOSED | OPEN | PARTIAL — <both sites wrapped + zero-leak + claim-pin + six-site probe 0 + M-proof>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
DEVIATIONS: NONE | <one line each>
CORRECTION: <the iter-1 L7 overclaim correction note>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.
