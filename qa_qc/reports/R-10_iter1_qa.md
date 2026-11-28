# QA/QC Report — R-10, iteration 1 (MILESTONE: probe tally 0/13)

- Task: `R-10 | P2 | Slicer: include decorator lines, support ast.AsyncFunctionDef; document top-level-only policy | M-1`
- Acceptance criteria (verbatim): "Decorated + async fixtures harvested intact (decorator present in `full_code`); probes P2a/P2b fail-to-reproduce"
- Repo: HEAD `1fc57b5`, tree DIRTY: `gemma_dataset_harvester.py` (+61/−4, `slice_python_functions` + docstring only) + `tests/test_remediation_r10.py` (new, 24 tests). Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| Gate | Result |
|---|---|
| **Milestone: probe tally 0/13, all INFO** | **PASS — earned from code** |
| Probe file byte-identical to HEAD | **PASS** — `git hash-object` == `git rev-parse 1fc57b5:…`, `git diff --quiet` rc 0 |
| P2a / P2b INFO re-earned independently (+ end-to-end) | **PASS** |
| 5 retired probes re-run (P1a, P3, P5, P7, P8) | **PASS** — no regression from the slicer change |
| `pytest` 305 (281+24) / pyflakes 0 | **PASS** |
| Byte-identity wall (r1–r9, `test_harvester.py`, probes, `categories.yaml`, `requirements.txt`) | **PASS** — all empty diffs |
| Scope: exactly 2 files; no consumer lines touched | **PASS** |
| Adversarial decorator/async/header/window/hazard checks (27/27) | **PASS**, 1 pre-existing hazard flagged |
| Undecorated byte-parity against 1fc57b5 worktree | **PASS** |
| Falsification | **PASS** — 15 failed / 9 passed at base; fence pins pass both sides |

**Overall: PASS.** The 0/13 milestone is genuine (code, not probe edits), and P2a/P2b are earned at the slicer AND at the harvested-record level. Flags in §6 are documentation/pre-existing-edge items, none acceptance-level.

---

## 1. Milestone verification (`qa_qc/reports/R-10_iter1_verify.py`, 27/27 PASS)

```
> git hash-object qa_qc/probe_findings.py   ==  git rev-parse 1fc57b5:qa_qc/probe_findings.py
> git diff --quiet 1fc57b5 -- qa_qc/probe_findings.py   -> rc 0 (byte-identical)
> python qa_qc/probe_findings.py
[INFO] P1a … [INFO] P1b … [INFO] P1c … [INFO] P2a … [INFO] P2b … [INFO] P3 …
[INFO] P4 … [INFO] P5×3 … [INFO] P6 … [INFO] P7 … [INFO] P8 …
PROBES COMPLETE: 0/13 suspected defects confirmed.      (exit 1 — normal per the cycle)
```

Exactly 13 assertion lines, 0 `[BUG-CONFIRMED]`. The two R-10 lines are earned:

- **P2a**: probe detail now reads `sliced code starts: '@functools.lru_cache(maxsize=32)'`; independently, `slice_python_functions(decorated)` returns one slice whose `full_code` starts at the decorator, and the raw-code path (`normalize_row` + `is_raw_code_file=True`) yields a record containing the decorator.
- **P2b**: probe detail `slice_python_functions(async src) == []` is false (one slice now); independently, the async fixture slices and the raw-code path emits an `async def` record.

Retired probes re-earned by re-running their scenarios (not by trusting the probe): **P1a** (string `'false'` schema → 1 record), **P3** (docstring `np.bool` mention → `(True, [])`), **P5** (error status + unchanged sha → `needs_harvest=False`), **P7** (sha-bump re-harvest → 0 stale v1 rows, 1 current record), **P8** (500 header variants → a single split side). The slicer change is confined to the raw-code path and cannot affect those, confirmed.

## 2. Battery

```
> python -m pytest tests -q        305 passed in 11.45s   (281 prior + 24)
> python -m pyflakes … tests qa_qc 0
> git diff 1fc57b5 -- <r1..r9, test_harvester.py, probe file, categories.yaml, requirements.txt>
(empty)
> git status --porcelain            M gemma_dataset_harvester.py ; ?? tests/test_remediation_r10.py
```

Diff is confined to `slice_python_functions` and its docstring (one hunk region); no consumer or call-site line changed.

## 3. Adversarial slice semantics

- **Decorator forms:** single; stacked (source order preserved); parameterized multi-line `@functools.wraps(\n    fn\n)`; paren-broken `@(\n    staticmethod\n)` (correction path exercised, `'@'` never clipped); trailing comment preserved; two decorators with only the second multi-line; `'@'` inside decorator-argument strings does not confuse the start; a backslash-continuation spelling still yields a slice beginning at the `@` line.
- **Async forms:** plain, decorated, `await` + `async with`/`async for`, async generator — all slice with bodies intact.
- **Header:** decorated + docstring → `header == 'def f(x: int) -> int:\n    """Doc."""'` exactly, no decorator lines. Undecorated sync functions are **byte-identical** to `1fc57b5` (worktree parity run); the async entry now slices where it previously returned nothing.
- **Window boundaries:** 40-line decorated span in / 41 out; lower bound 4 counts decorators (4 in, 3 out); custom `max_lines` honoured.
- **Top-level policy:** class methods and nested defs are not separately sliced (only the enclosing top-level function is, which necessarily contains its nested defs).
- **Interaction fences:** `check_freshness` accepts decorated/async records; body `np.bool` in a decorated function still quarantines; the R-6 codemod leaves `@np.bool_validator` untouched, rewrites the body `.iteritems(`, and preserves the decorator.

## 4. Falsification

Scratch worktree at `1fc57b5` + the new r10 suite: **15 failed, 9 passed** (matches the coder). Sampled failing pre-fix: P2a, P2b, stacked decorators, decorated async, both multi-line decorator cases, 41-span window. The two fence pins (`signature unchanged`, `undecorated byte-identical`) **pass on both sides** by design.

## 5. Doc accuracy of the new block

Accurate: decorator anchoring/EXOTIC correction (verified), async handling, top-level-only policy, window counting decorators, degradation-to-uncorrected-start (unreachable for parseable source — the `@` always exists on/above its expression anchor by grammar).

## 6. Flags (non-blocking; for the auditor)

1. **Docstring wording violation of its own claim:** the block says "The header therefore remains a strict prefix of `full_code`". Verified: for decorated functions `full_code.startswith(header)` is **False** (header is the def-anchored block after the decorators); what actually holds — and what the test correctly pins — is `full_code.startswith(decorators + "\n" + header)`. Suggest rewording to "decorators + header remain a strict prefix; the header itself starts at the `def` line". No consumer splits `full_code` by header, so no functional risk.
2. **`str.splitlines()` hazard is NOT harmless** (coder routed it to R-16 as harmless-for-stripped-records): with a **form-feed page break** between two 4-line top-level functions (a real legacy-code convention that Python's tokenizer accepts), `splitlines` yields extra entries, so the post-form-feed function is **silently dropped** (AST sees `a=1-4, b=6-9`; only `a` is sliced). An `\f` inside a docstring likewise mangles the slice (the body line is lost). This is pre-existing, not introduced by R-10, and outside its acceptance — but it is silent record loss for `^L`-separated sources, so R-16 should treat it as more than cosmetic (R-6's `_apply_token_edits` already uses `split("\n")` for exactly this reason — reuse that pattern).
3. **Header-excludes-decorators decision** (flagged by the coder): coherent — the header is the contract/prompt side (signature + docstring), and the decorator is runtime plumbing the model should produce as part of the code answer; `full_code` retains it, so no semantic content is lost, and undecorated outputs are unchanged. Recommend the auditor record this as ratified, with the wording fix from flag 1.
4. **Probe-sentinel exit code:** at 0/13 the script now always exits 1 (its condition is "all confirmed"); the cycle note says exit 1 is normal, but R-16's planned sentinel conversion is now needed before anyone wires it into CI. Urgency note only.
5. **Docstring escape style:** the block embeds `'@functools.wraps(\\n    fn\\n)'` escapes in prose; accurate but easy to misread — cosmetic.

## QA artifacts

- `qa_qc/reports/R-10_iter1_verify.py` — 27 checks, all PASS (exit 0)
- `qa_qc/reports/R-10_iter1_ff_probe.py` — isolated form-feed page-break demonstration (flag 2)

VERDICT: PASS