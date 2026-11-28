# QA/QC Report — R-10, iteration 3 (scoped re-verification of QAQC finding F1)

- Task row (AUDIT_REPORT.md §6, verbatim): `R-10 | P2 | Slicer: include decorator lines, support ast.AsyncFunctionDef; document top-level-only policy | M-1 | 0.5 dd | Decorated + async fixtures harvested intact (decorator present in full_code); probes P2a/P2b fail-to-reproduce`
- Appendix A probe→finding map: `P2a → M-1`, `P2b → M-1`; `M-1 → R-10`. **R-10 owns exactly two probes (P2a, P2b)** — both must print `INFO`.
- Repo: HEAD `1fc57b5` (R-6, P1 band closed). Tree DIRTY — expected only:
  `M gemma_dataset_harvester.py`, `?? tests/test_remediation_r10.py`, `?? qa_qc/reports/R-10_*` artifacts.
- Verifier: MiniMax M3.1 Flash (independent of the coder's model family). **No source/test/probe edits** — verification only; the only files I authored are `qa_qc/reports/R-10_iter3_adversarial.py` and `qa_qc/reports/R-10_iter3_fuzz.py`.
- Cycle history: iter-1 PASS (RC2 conditional) → iter-2 **FAIL**, single blocking finding **F1** (RC2's `split("\n") + rstrip("\r")` under-splits bare-`\r` sources) → iter-3 is the final gate (cap 3).

## Verdict summary

| Gate | Result |
|---|---|
| **F1 fix present and correct** — `lines = re.split(r"\r\n|\r|\n", source_code)` | **PASS** — matches the CPython tokenizer line model on 10 hand-built shapes, 300 random terminator mixes and 3 exotic terminator sequences |
| **F1 shape (a) decorated CR-only** | **PASS** — 1 slice, decorator in `full_code`, header clean |
| **F1 shape (b) undecorated CR-only** | **PASS** — 1 clean slice, `header != full_code`, no `\r` |
| **F1 shape (c) two CR-only functions** | **PASS** — 2 slices, no swallowing |
| **F1 shape (d) mixed CRLF+CR** | **PASS** — header has no body lines, no stray `\r` in either field |
| **F1 required tests** (5 new) | **PASS** — all 5 **fail under the iter-2 implementation** (exact F1 shapes) → genuine regression pins, not vacuous |
| **F1 required comment correction** | **PASS** — comment states universal-newline intent + bare `\r` is a tokenizer line break; the iter-2 wrong "bare-CR was already broken pre-fix" claim is **gone** |
| RC1 (docstring prefix wording) | **PASS** — unchanged since iter-2: "The decorators + header therefore remain a strict prefix of full_code; the header itself anchors at the `def` line…" |
| RC2 carry-forward (`\f` no split, CRLF parity, trailing-empty safety) | **PASS** — all still hold |
| Fenced `splitlines` readers untouched / no changes outside the slicer | **PASS** — AST diff: the rest of the module is **byte-identical** to `1fc57b5` |
| No weakened/deleted prior assertions | **PASS** — at base the 27 pre-existing r10 items reproduce iter-2's exact **18 failed / 9 passed** |
| Battery: `pytest` / `pyflakes` / probes / byte-identity wall | **PASS** — 313 passed, pyflakes 0, probes 0/13 (all INFO), wall empty |
| Milestone (0/13) retained, P2a/P2b genuinely earned | **PASS** |

**Overall: PASS.** Iteration 2's single blocking finding F1 is fixed exactly as required, verified from the code, and pinned by 5 new tests that provably fail against the iter-2 implementation. No regressions; no scope creep. Two non-blocking documentation-precision flags are routed to the auditor (§6).

---

## 1. Standing battery (exact output)

```
> python -m pytest tests -q
313 passed in 11.45s          # = 281 pre-existing + 32 r10 items (31 test functions; one is
                              #   parametrized x2). The task brief's "282 prior + 31 r10" is a
                              #   bookkeeping approximation; the TOTAL 313 matches exactly.

> python -m pyflakes gemma_dataset_harvester.py tests qa_qc
(no output)  exit 0

> python qa_qc/probe_findings.py
[INFO] P1a … [INFO] P1b … [INFO] P1c …
[INFO] P2a decorated function sliced WITHOUT its decorator (semantics change):
          sliced code starts: '@functools.lru_cache(maxsize=32)'      <-- decorator PRESENT
[INFO] P2b async def functions are never harvested (only ast.FunctionDef checked)
[INFO] P3 … [INFO] P4 … [INFO] P5 x3 … [INFO] P6 … [INFO] P7 … [INFO] P8 …
PROBES COMPLETE: 0/13 suspected defects confirmed.      (exit 1 — normal at 0/13)
```

- **0 `[BUG-CONFIRMED]` lines**; 13 `[INFO]` lines. No probe flipped INFO→BUG-CONFIRMED (no regression) and none flipped the other way either (the 0/13 milestone is retained, not re-broken).
- **P2a is genuinely earned**: the probe's confirm-condition is `dec_lost = sliced and "@functools" not in sliced[0][1]` (`qa_qc/probe_findings.py:99`); the detail text now shows the sliced code **starts with** the decorator, i.e. the condition is False because the defect is fixed, not because the probe was weakened.
- **P2b is genuinely earned**: the condition `gh.slice_python_functions(src_async) == []` is False — the async fixture yields 1 slice (independent confirmation in §3).
- Probe file integrity: `git diff 1fc57b5 -- qa_qc/probe_findings.py` → **empty** (byte-identical to HEAD).

### Byte-identity wall

```
> git diff --stat 1fc57b5 -- tests/test_remediation_r1.py … r9.py tests/test_harvester.py \
      qa_qc/probe_findings.py categories.yaml requirements.txt
(empty)            # WALL_RC=0
> git diff --stat 1fc57b5
 gemma_dataset_harvester.py | 85 +++++++++++++++++++++++++++++++++++++++++++---
 1 file changed, 80 insertions(+), 5 deletions(-)
```

---

## 2. Scope check

- `git status --porcelain` → `M gemma_dataset_harvester.py`; `?? tests/test_remediation_r10.py`; `?? qa_qc/reports/R-10_*` (QA artifacts). **No unexpected files.**
- `git diff -U0 1fc57b5 -- gemma_dataset_harvester.py` → **4 hunks, every one inside `slice_python_functions`** (`@@ -996 +996,42 @@`, `@@ -1002 +1043,18 @@`, `@@ -1005,2 +1063,17 @@`, `@@ -1015 +1088,3 @@`; all carry the `def slice_python_functions` context header).
- **Stronger scope proof (AST-based)**: stripping `slice_python_functions` from both the `1fc57b5` blob and the working copy yields **byte-identical** text (`REST_OF_MODULE_IDENTICAL: True`, base 160 495 B vs cur 160 204 B → equal after the strip). No consumer, no call site, no other function moved.
- `import re` / `import ast` are **pre-existing** module imports (`gemma_dataset_harvester.py:61,67`, present at `1fc57b5`); no new import was added (the diff contains no import hunk).
- The three fenced `splitlines` readers are **untouched** — `_read_jsonl` (now `:1461`), `_read_jsonl_strict` (`:2133`), `.corrupt` merge (`:2178`) still read `path.read_text(...).splitlines()`; no diff hunk touches them (R-16 scope respected).

---

## 3. Adversarial matrix (verifier-authored)

### 3.1 F1 — the four bare-CR shapes (post-fix)

| shape | iter-2 (regressed) | **now (iter-3)** | verdict |
|---|---|---|---|
| (a) decorated CR-only | 0 slices | **1 slice**, `full_code = "@deco(x)\ndef f(y):\n    z = y\n    w = z\n    return w"`, `header = "def f(y):"` | PASS |
| (b) undecorated CR-only | 1 degenerate record, `header == full_code` == whole source | **1 clean slice**, `header = "def g(v):"`, `header != full_code`, no `\r` | PASS |
| (c) two CR-only functions | 1 slice swallowing both | **2 slices**, headers `["def a():", "def b():"]`, bodies intact | PASS |
| (d) mixed CRLF+CR | header contains body lines + raw `\r` | **1 slice**, `header = 'def s(t):\n    """Doc."""'`, no body lines, no `\r` in either field | PASS |

### 3.2 Tokenizer line-model fidelity (the actual root cause)

`re.split(r"\r\n|\r|\n", …)` must agree with `ast` linenos. Verified on 10 shapes — for every shape the row index of each `def`/`async def` aligns with `node.lineno`, and every top-level function is sliced with its last body line intact:

| shape | rows | ast span | result |
|---|---|---|---|
| LF / CRLF / CR / mixed CRLF+CR+LF | 5 | (1,4) | 1 slice, aligned |
| form-feed page break | 10 | (1,4),(6,9) | **2 slices** (matches `R-10_iter1_ff_probe.py`: `slices: 2`) |
| `\f` inside docstring | 6 | (1,5) | 1 slice, `\f` preserved byte-exactly in the header |
| `\x0b` / `\x85` / U+2028 inside a string literal | 5 | (1,4) | 1 slice, separator preserved byte-exactly |
| bare `\r` inside a triple-quoted string | 6 | (1,5) | 1 slice, aligned (CPython's `translate_newlines` makes the tokenizer count that `\r` as a line break — the slicer agrees) |

### 3.3 CR / CRLF / LF twins and hash stability

```
LF   : [('def f(x: int) -> int:\n    """Doc."""', '@deco(a=1)\ndef f(x: int) -> int:\n    """Doc."""\n    return x')]
CR   : identical      CRLF : identical
sha256(full_code): LF = CRLF = CR = aa221dfad6267eea…
```

End-to-end through `normalize_row` (raw-code path) the coder's `R-10_iter3_verify.py` reports **1 record / identical hash** for all three terminator styles (`597ffded8e0a8689…`), and the record fields are byte-identical (`@cached\ndef f(x):\n…`).

### 3.4 RC2 carry-forward — LF/CRLF output byte-identical to the ORIGINAL `splitlines` slicer

I exec'd the real `1fc57b5` `slice_python_functions` (splitlines-based) in isolation and compared outputs for LF and CRLF variants of three undecorated sync programs:

```
[PASS] RC2 carry-forward: LF and CRLF output byte-identical to the 1fc57b5 splitlines slicer
```

→ no hash shift / split-ownership shift for existing corpus semantics. **Carried forward correctly.**

### 3.5 Edge safety (no `IndexError`, safe `[]`)

`""` → `[]`; whitespace-only → `[]`; no trailing newline → 1 clean slice; trailing newline → 1 clean slice; syntax error → `[]`; decorator-without-def → `[]`; single line → `[]`. No exception raised in any case.

### 3.6 Fuzz — terminator-mix invariance (`R-10_iter3_fuzz.py`)

300 randomly generated programs (1–3 top-level functions, optional decorator, optional `async`, optional docstring, 1–3 body lines) rendered with an **independent random per-newline mix** of `\n` / `\r\n` / `\r`:

- slice output **identical to the LF twin** in every case (header and `full_code`),
- `ast` lineno spans identical between the LF and mixed renderings.

Exotic terminator sequences (`\r\r\n`, `\n\r`, `\r\n\r`) were checked with a tokenizer-alignment invariant (slice lines ↔ the tokenizer's own view of the node's lines, 1:1) — all PASS, including the genuinely empty line that the tokenizer sees between two consecutive terminators.

### 3.7 Contract / policy coherence

- `full_code.startswith(decorators + "\n" + header)` → True; `full_code.startswith(header)` → False for decorated functions (RC1 wording is truthful).
- Exotic `@(\n    staticmethod\n)` spelling still yields a coherent pair (`full_code.startswith("@(\n    staticmethod\n)\n" + header)`).
- Top-level-only policy holds: class methods and nested `async def` are not separately sliced.
- Window bound counts decorator lines: span 40 (2 decorator + 38 def lines) → included; span 41 → excluded.

---

## 4. Falsification

**Scratch worktree at `1fc57b5`** (`git worktree add --detach … 1fc57b5`) + the new r10 suite:

```
> python -m pytest tests/test_remediation_r10.py -q
20 failed, 12 passed          (32 items)
> python -m pytest tests/test_remediation_r10.py -q -k "not cr_only and not mixed_crlf_cr"
18 failed, 9 passed           (27 items)
```

The second line **reproduces iteration 2's measurement exactly (18 failed / 9 passed)** → the 27 pre-existing r10 items behave identically to iteration 2 → **no prior assertion was weakened or deleted**.

The 5 new CR tests at base:

| new test | at base `1fc57b5` | failure reason at base | verdict as a pin |
|---|---|---|---|
| `test_cr_only_decorated_function_harvested_with_decorator` | **FAIL** | `full_code` lacks the decorator (`'def f(y):\n…' != '@deco(x)\ndef f(y):\n…'`) — the R-10 decorator/span defect | genuine R-10 pin (fails for the right reason) |
| `test_cr_only_undecorated_function_clean_header` | PASS | base `splitlines()` already handled bare `\r` | fence pin (guards the CR-only class against the iter-2 under-split) |
| `test_cr_only_two_functions_both_sliced_no_swallowing` | PASS | same | fence pin |
| `test_mixed_crlf_cr_source_headers_contain_no_body_lines` | PASS | same | fence pin |
| `test_cr_only_output_byte_identical_to_lf_and_crlf_twins` | **FAIL** | CR-only source yields `[]` at base (span/decorator accounting), LF twin yields 1 record | genuine R-10 pin |

**All 5 also fail against the iter-2 implementation** (I rebuilt iter-2's `split("\n") + rstrip("\r")` in a throwaway copy of the module):

```
> python -m pytest tests/test_remediation_r10.py -q -k "cr_only or mixed_crlf"     # iter-2 sim
5 failed, 27 deselected
  (a) 0 slices            (b) header == whole source with stray \r
  (c) 1 slice, both fns swallowed, header == full_code
  (d) header contains body lines and raw \r        (e) [] instead of the twin pair
```

→ the 5 new tests are **not** vacuous: they reproduce the exact F1 failure signature and are green only under the required fix. (The three that also pass at base are legitimate fences — they pin the pre-existing CR-only behaviour that iter-2 broke.)

---

## 5. Comment / docstring truthfulness (R-5 standard)

Current comment block (`gemma_dataset_harvester.py:1043–1060`), verbatim content check:

- "source lines break on `\r\n`, bare `\r`, and `\n` (ast linenos increment on all three) but NOT on `\f` / `\v` / `\x1c…`" — **TRUE**, verified against `ast` (§3.2).
- "`str.splitlines()` OVER-splits: it also breaks on `\f` etc., desynchronizing rows from ast linenos — a form-feed page break between two functions silently dropped one record" — **TRUE** (base worktree: ff page break → 1 slice).
- "The iter-2 attempt (`split("\n") + rstrip("\r")`) UNDER-split: bare `\r` IS a line break to the tokenizer but not to `split("\n")`, so CR-only sources regressed to the same silent-loss class — decorated CR-only sources lost their record entirely" — **TRUE** (iter-2 simulation: 0 slices).
- "re.split below matches the tokenizer exactly: `\f` never splits…, bare `\r` splits again…, and `\r\n` is consumed as ONE terminator — byte-identical output to the original splitlines for LF and CRLF sources, so record content hashes (split ownership, dedup, presence) do not shift." — **TRUE in its operative sense**, verified against the real `1fc57b5` slicer (§3.4). Two measured nuances, both non-blocking and documented in §6.1.
- The iter-2 coder-note contradiction is **resolved**: no statement anywhere in the module or the test file claims bare-`\r` was already broken pre-fix (grep for `already broken|was broken|pre-fix|previously broken` → only the unrelated, accurate form-feed sentence in the RC2 test docstring). The file's non-ASCII characters are proper U+2014 / U+2026 (UTF-8 decodes cleanly; the console `�` in my dumps is a code-page artifact, not file corruption).

---

## 6. Flags (non-blocking — for the auditor)

**6.1 Comment scope precision (wording, not behaviour).** "byte-identical output to the original splitlines for LF and CRLF sources" is accurate for the **slicer's output** (verified against the real `1fc57b5` slicer, §3.4) but not literally for the intermediate **row list**, which differs from `splitlines()` in two measurable ways: (a) `re.split` yields a trailing empty element for a newline-terminated source (`['def f():','    return 1','']` vs `['def f():','    return 1']`) — harmless, the extra element can never enter `lines[start:end]`; (b) an LF source containing `\f` **does** change the output — by design, that is the bug being fixed and the same comment states "`\f` never splits". Suggested tightening (optional, one clause): "…byte-identical output to the original splitlines for LF and CRLF sources **that contain no other `splitlines` separators (`\f`, `\v`, `\x85`, U+2028)**…".

**6.2 Test-file prose residue (already adjudicated in iter-2, kept for the record).** `tests/test_remediation_r10.py:11` and the docstring of `test_decorated_header_excludes_decorators_but_stays_prefix` still say "header stays a strict prefix of full_code". For a decorated function the *header alone* is **not** a prefix of `full_code` (measured: `full_code.startswith(header)` is False); what holds is `decorators + header`. The **authoritative module docstring is correct** (`:1020–1025`: "The decorators + header therefore remain a strict prefix of full_code; the header itself anchors at the `def` line…"), and the test's *assertion* is the correct one (`full_code.startswith("@deco(a=1)\n" + header)`). Iteration 2 already reviewed this exact text and ruled it a fence annotation ("RC1 = docstring only"). Recommendation: same one-line wording fix in the test file at the next opportunity; **not blocking**.

**6.3 Pre-existing (not introduced by R-10):** a bare `\r` inside a triple-quoted string literal is normalised to `\n` by CPython's `translate_newlines`, so the harvested docstring text differs from the source bytes. The slicer's row model *matches* the tokenizer here (no desync — §3.2), but the corpus content is CPython-normalised. Observation only; belongs to R-16's content-fidelity sweep.

**6.4 Carried over from iter-1 flag 4 (out of R-10 scope, unchanged):** `qa_qc/probe_findings.py` still exits 1 at 0/13; R-16's sentinel conversion is still needed before CI wiring.

**6.5 Environment note:** a scratch worktree is left at `C:\Users\jmc53\AppData\Local\Temp\opencode\r10_base_wt` (detached at `1fc57b5`) for reproducibility of §4; it is outside the repo tree and does not affect `git status`.

---

## 7. Acceptance-criteria audit (AUDIT_REPORT.md §6, R-10 row)

| Criterion | Verdict | Evidence |
|---|---|---|
| "Decorated fixtures harvested intact (decorator present in `full_code`)" | **PASS** | `test_probe_p2a_decorator_present_in_full_code` + `test_single_decorator_in_full_code` + `test_stacked_decorators…` + exotic `@(` case: `full_code.splitlines()[0] == "@functools.lru_cache(maxsize=32)"`; probe P2a detail `sliced code starts: '@functools.lru_cache(maxsize=32)'` |
| "async fixtures harvested intact" | **PASS** | `test_probe_p2b_async_harvested`: `slice_python_functions(P2B_SRC)` non-empty, `full_code.startswith("async def fetch(session, url):")`, `await resp.text()` and `async with` present; probe P2b INFO |
| "document top-level-only policy" | **PASS** | Module docstring `:1030–1037` states TOP-LEVEL ONLY with the rationale; `test_class_methods_and_nested_functions_excluded` pins it |
| "probes P2a/P2b fail-to-reproduce" | **PASS** | `probe_findings.py` → both `[INFO]`; confirm-conditions (`dec_lost`, `slice_python_functions(async src) == []`) evaluated against the fixed code; probe file byte-identical to HEAD |
| (auditor RC1) truthful docstring prefix wording | **PASS** | `:1020–1025` — "The decorators + header therefore remain a strict prefix of full_code; the header itself anchors at the `def` line…"; no header-alone prefix claim anywhere |
| (auditor RC2) no new silent-loss class | **PASS** | §3.1–§3.6: the split now mirrors the tokenizer on 10 shapes + 300 random mixes + exotic sequences; `\f` no longer splits; CRLF byte-parity and hash stability retained |
| (auditor F1) `re.split(r"\r\n|\r|\n", source_code)` + 4-shape tests + corrected comment | **PASS** | `:1060` exact line; 5 new tests (4 shapes + twin/hash pin), all failing under the iter-2 implementation; comment states universal-newline intent and that bare `\r` is a tokenizer line break; the wrong bare-CR claim is gone |

---

## 8. QA artifacts (this iteration)

- `qa_qc/reports/R-10_iter3_adversarial.py` — 41 checks (F1 shapes, tokenizer line-model fidelity on 10 shapes, CR/CRLF/LF twins + hashes, RC2 carry-forward vs the real `1fc57b5` slicer, edge safety, contract/policy/window coherence) — **41 PASS / 0 FAIL, exit 0**.
- `qa_qc/reports/R-10_iter3_fuzz.py` — 300 random terminator mixes + 3 exotic terminator sequences — **0 FAILURES, exit 0**.
- `qa_qc/reports/R-10_iter3_verify.py` (pre-existing, coder-side) — re-run: **0 FAILURES, exit 0**; NOTE lines confirm U+2028 / U+0085 / U+000B are rejected by the tokenizer outside string literals (safe `[]`) and that `\f` yields 2 slices.
- `qa_qc/reports/R-10_iter1_ff_probe.py` — re-run: **2 slices** (RC2 still fixed).

VERDICT: PASS
