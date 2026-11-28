# QA/QC Report — R-10, iteration 2 (scoped re-verification: RC1 + RC2)

- Task: `R-10 | P2 | Slicer: decorator lines + ast.AsyncFunctionDef + top-level policy | M-1`
- Iteration-1 verdict: PASS **conditional on RC2 landing** (auditor required RC1 wording + RC2 `splitlines` silent-loss).
- Repo: HEAD `1fc57b5`, tree DIRTY: `gemma_dataset_harvester.py` (+73/−5) + `tests/test_remediation_r10.py` (new, 27 tests). Verifier: DeepSeek V4.1 Flash 1017 (no source/test edits).

## Verdict summary

| Gate | Result |
|---|---|
| RC1 — docstring prefix wording truthful, no header-alone claim | **PASS** |
| RC2 (a) — form-feed page break yields both slices | **PASS** (my ff probe now 2 slices) |
| RC2 (b) — `\f` inside strings/docstrings preserved verbatim | **PASS** |
| RC2 (c) — CRLF byte-parity, no `\r` in fields, hash-stable | **PASS** |
| RC2 (d) — trailing-empty element safety | **PASS** |
| **RC2 (e) — no new silent-loss class introduced** | **FAIL — `\r`-only / mixed-CR sources regress** |
| Fenced `splitlines` readers untouched | **PASS** (lines 1454, 2126, 2171 unchanged; only comment lines added) |
| New tests weaker than claimed / falsification | **PASS** — 3 new tests fail at 1fc57b5; 18 failed / 9 passed; 2 fence pins pass both sides |
| Battery: `pytest` 308 / pyflakes 0 / probes 0-13 / byte-identity wall | **PASS** |
| Milestone (0/13) retained | **PASS** |

**Overall: FAIL** — one blocking defect in the RC2 implementation (a new silent-loss/data-mangling class for `\r`-only sources, plus a factually wrong coder note about it). RC1 and every other RC2 property are correct; the fix is small and mechanical.

---

## 1. Battery

```
> python -m pytest tests -q        308 passed in 11.72s   (305 + 3 new)
> python -m pyflakes … tests qa_qc 0
> python qa_qc/probe_findings.py   0/13, all INFO, no flips
> git diff 1fc57b5 -- <r1..r9, test_harvester.py, probes, categories.yaml, requirements.txt>
(empty)
> git status --porcelain            M gemma_dataset_harvester.py ; ?? tests/test_remediation_r10.py
```

Harvester diff is still confined to `slice_python_functions` (iter-1 decorator/async work + the iter-2 RC1 sentence and RC2 split line). No consumer lines changed.

## 2. RC1 — PASS

- The sentence now reads "The decorators + header therefore remain a strict prefix of full_code; the header itself anchors at the `def` line and excludes decorator lines by the documented decision…". The old "The header therefore remains a strict prefix" sentence is gone.
- Module-wide grep for "prefix" shows **no** header-alone-prefix claim (other hits are staging-stem/R-7 attribute-name prose).
- Reality matches: for `@deco(a=1)\ndef f(x: int) -> int:` … → `full_code.startswith("@deco(a=1)\n" + header)` is **True**; `full_code.startswith(header)` is **False**; header contains no decorator line.

## 3. RC2 — the form-feed defect is fixed, but a new loss class appears

**PASS (reported defect):** my iteration-1 evidence script `qa_qc/reports/R-10_iter1_ff_probe.py` now reports **2 slices** (`def a():` / `def b():`, both bodies intact, `\f` in neither). `\x0c` inside a body string literal survives byte-exactly; CRLF sources slice **byte-identically** to their LF twin (decorated + async, no `\r` in either field, identical content hash); newline-terminated sources ending on the last line slice fully with no index error; `\x0b`/`\x1c` cannot reach the slicer at all (the tokenizer rejects them as non-printable — they are only legal inside string literals, where they are preserved).

**FAIL (new regression):** CPython's tokenizer treats **bare `\r`** (and `\r\n`) as line breaks — verified directly: for `"@dec\rdef f():\r…"` the AST reports `f` at `lineno=2, end_lineno=5`. The new `source_code.split("\n")` does not split `\r`-only text, so rows desynchronize exactly the way they used to for `\f`. Measured against a `1fc57b5` worktree (`qa_qc/reports/R-10_iter2_barecr_probe.py`):

| bare-CR shape | pre-fix (1fc57b5) | now | consequence |
|---|---|---|---|
| decorated `\r`-only | 1 slice | **0 slices** | record silently lost (the RC2 failure mode, reintroduced) |
| undecorated `\r`-only | 1 slice | 1 slice but **header == full_code** = the whole `\r`-joined source | contract pair mangled; one "line" record |
| two functions `\r`-only | 2 slices | **1 slice** swallowing both functions into header and full_code | second function lost; header contains body text |
| mixed CRLF+CR | 1 slice | 1 slice, header contains body lines with `\r` | header/code contract mangled |

In the harvest pipeline this is silent: `normalize_row` (raw-code path) simply gets 0 records for a decorated `\r`-only code file, or a merged/mangled record otherwise.

**Coder note contradiction:** the report states "bare-CR sources were already broken pre-fix (now strict improvement)". Measured: pre-fix handled all four shapes correctly (modulo the decorator-dropping R-10 iter-1 fixed). Iteration 2 is a **regression** for this class, so the note is factually wrong and the class is untested (the 3 new tests cover `\f`, `\f`-in-docstring and CRLF only).

## 4. Fences, falsification, tests

- The three fenced `splitlines` readers (`:1454` `_read_jsonl`, `:2126` `_read_jsonl_strict`, `:2171` `.corrupt` merge) are untouched — no hunk touches them; only two comment lines in the new block mention `splitlines`. R-16 scope respected.
- At `1fc57b5`: the r10 suite is **18 failed / 9 passed** (15 iter-1 pins + the 3 new RC2 tests all fail there, e.g. the ff test fails with `IndexError`); the two fence pins (`signature unchanged`, `undecorated byte-identical`) pass on both sides by design.
- The new tests are substantive (exact bodies, `\f` absence, `"""` count, re-parse, CRLF equality + exact field values) — not weaker than the coder claimed.
- The untouched "# prefix coherence" comment in `test_decorated_header_excludes_decorators_but_stays_prefix` annotates a genuine check (`full_code.startswith("@deco(a=1)\n" + header)`) — ratifiable; the fence rationale (RC1 = docstring only) is sound.

---

## Failure detail and required change

### F1 (blocking) — RC2's line-splitting fix is tokenizer-incomplete for `\r`

**Required change** (one line + tests), inside `slice_python_functions` only:

```python
# universal-newline split, matching CPython's line model (\r\n | \r | \n);
# splitlines() additionally breaks on \f (tokenizer-legal whitespace) → old bug.
lines = re.split(r"\r\n|\r|\n", source_code)
```

- `re` is already imported in the module.
- This keeps every verified RC2 property: `\f` no longer splits (so no desync), CRLF yields clean lines with no `\r` (byte-identical to the LF twin, content hash stable), no trailing-`\r` stripping needed, and the trailing empty element from a final newline is harmless exactly as today.
- Add tests mirroring the four shapes above: decorated `\r`-only, undecorated `\r`-only, two functions `\r`-only, mixed CRLF+CR → slice counts and headers equal the LF twin's (modulo line endings), and header ≠ full_code.
- Correct the code comment's claim ("rstrip restores the previous splitlines output byte-for-byte for CRLF sources" is true, but the comment should state the universal-newline intent and that `\r` is a tokenizer line break), and correct the coder report's bare-CR note.

Everything else from iteration 1 and this iteration stands: RC1 is truthful, the form-feed/CRLF/string-literal handling is correct, the fenced readers are untouched, the 3 new tests are real, the milestone remains 0/13.

## QA artifacts

- `qa_qc/reports/R-10_iter2_verify.py` — 14 checks (13 PASS, 1 FAIL = F1)
- `qa_qc/reports/R-10_iter2_barecr_probe.py` — four-shape bare-CR vs 1fc57b5 comparison
- `qa_qc/reports/R-10_iter1_ff_probe.py` — re-run: 2 slices (RC2 fixed for `\f`)

VERDICT: FAIL