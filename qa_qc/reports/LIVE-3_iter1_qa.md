# LIVE-3 — iter 1 — QAQC report

Task: **LIVE-3** — extend `normalize_row`'s fence normalization so that, when the
pure wrapping-pair rule (LIVE-1) does not apply, the body of the **first** fenced
markdown block anywhere in the text is extracted (live basis: 499 of 2,712 python
quarantine events carry a prose-preceded fenced block; 2,213 have no fence and must
stay quarantined).

Base commit: `18b301d` (LIVE-1 closure). Working HEAD: `2bf7f9f` + uncommitted
changes (tree left dirty by the coder; nothing committed, no stash).
Role: independent QAQC gate. **No source/test file was modified by this review**
(the only file written is this report).

---

## 1 - Mandatory battery (all commands executed, exit codes captured)

| # | Command | Observed | Exit |
|---|---|---|---|
| 1a | `python -m pytest tests -q` | `631 passed, 1 skipped in 57.70s` | **0** |
| 1b | `python -m pytest tests/test_remediation_live3.py -v` | 12 collected, **12 passed** in 0.20s (each of the 12 criterion tests `PASSED`) | **0** |
| 1a' | `python -m pytest tests -q` (re-run at end of review, tree unchanged) | `631 passed, 1 skipped in 57.59s` | **0** |
| 2 | `python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py` | (no output — zero findings) | **0** |
| 3 | `python qa_qc/probe_findings.py` | 13 lines, **all `[INFO]`**; `PROBES COMPLETE: 0/13 suspected defects confirmed.` | **1** (expected post-fix) |
| 4 | `python qa_qc/probe_findings.py --expect-fixed` | `PROBES COMPLETE: 0/13 suspected defects confirmed.` + `SENTINEL: all probes fixed (0 confirmed) - exit 0` | **0** |
| 5 | `python qa_qc/tree_audit.py --expect "gemma_dataset_harvester.py,tests/test_remediation_r6.py,tests/test_remediation_r16.py" --allow-untracked "tests/test_remediation_live3.py,.github/,pyproject.toml,handoffs/,LIVE_WORK_PLAN.md,configs/,docs/,live/,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"` | `[1] SCOPE tracked modified : 3 (expected 3) -> scope: PASS; untracked : 2 (all allowed) -> PASS` / `[2] BYTE-IDENTITY checked 407 tracked file(s); the only changes are the 3 declared file(s) -> PASS` / `[3] EOL CR = 0 -> PASS` / `TREE AUDIT: PASS` | **0** |
| 6 | `python gemma_dataset_harvester.py --help` | usage block, 49 lines, no traceback | **0** |

Probe interpretation (per-probe lines, not the exit code): **13/13 print `[INFO]`,
0/13 confirmed — no probe regressed.** LIVE-3 owns no probe of its own (the probe
file is byte-identical to HEAD, see §5), so the requirement is "no previously-fixed
probe re-confirmed" — satisfied.

---

## 2 - Per-criterion table

Evidence is from my **own** matrix script (`$env:TEMP\opencode\live3_qa_matrix.py`,
run against the working tree) and the base module loaded read-only from
`git show 18b301d:gemma_dataset_harvester.py`; it does not rely on the coder's test
file.

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| 1 | Prose line + ```` ```python ```` block -> one record, `full_code == "print(1)"`, passes `check_freshness(rec, "python")` | **MET** | `normalize_row({"content": "To solve this, define a function:\n```python\nprint(1)\n```"}, "python", ...)` -> `len(out)==1`, `full_code == 'print(1)'`, `check_freshness -> (True, [])`. Helper -> `'print(1)'`; base(18b301d) -> unchanged prose+fence (i.e. the fix is what changes it). |
| 2 | Prose + bare ``` fence -> same | **MET** | `"...\n```\nprint(1)\n```"` -> `full_code == 'print(1)'`, identical record dict to the tagged form; helper -> `'print(1)'`. |
| 3 | Extracted CRLF block -> LF | **MET** | `"Prose.\r\n```python\r\nprint(1)\r\n```"` -> `full_code == 'print(1)'`, `"\r" not in full_code`; helper: CRLF variant == LF variant == `'print(1)'`; bare-`\r` form `"prose\r```python\r\nx = 1\ry = 2\r\n```"` -> `'x = 1\ny = 2'`. |
| 4 | Two fenced blocks -> the **first** body only | **MET** (see OBS-A) | `"Intro prose.\n```python\nprint(1)\n```\nMiddle prose.\n```python\nx = 2\n```\nTail prose."` -> `full_code == 'print(1)'` (first body only; second block + prose tail dropped). Helper -> `'print(1)'` (base: unchanged). |
| 5 | Prose-only text -> byte-identical (record shape unchanged vs pre-change) | **MET** | Helper on `"This problem cannot be expressed as code.\nSecond prose line."` -> identical string; padded `"  prose  \n\n"` -> identical. `normalize_row` -> exactly `{"domain","header","full_code","unit_tests","source_dataset"}` with `header=""`, `unit_tests=[]` — byte-equal to the independently constructed pre-change record. 20,000-input differential (see §4) shows base==input for every no-pair input. |
| 6 | Unbalanced fence (opener, no closer) -> byte-identical | **MET** | 4 shapes (`"prose\n```python\nx = 1"`, `"prose\n```python"`, `"```\nx = 1"`, `"x = 1\n```"`) -> helper returns the input **byte-identical** and **identical to base**; `normalize_row` record keeps the raw text. |
| 7 | A fence sequence inside a string literal is never an opener (`print("```")`, `s = "```"`) | **MET** | `print("```")` / `s = "```"` / `"```"` lines never match `_FENCE_OPEN_RE`/`_FENCE_CLOSE_RE` (anything before the backticks disqualifies the line). Stray line + later real block: `'s = "```"\nstill prose\n```python\nprint(1)\n```'` -> `'print(1)'` (the string line is not an opener, the real block is extracted). |
| 8 | Empty extracted block -> no record | **MET** | `"prose\n```python\n\n```"` -> helper `''`; `normalize_row` -> `[]` (0 records). Also `"prose\n```python\n```"` -> `''`/`[]`. |
| 9 | `is_raw_code_file=True` with prose + fenced full file -> the inner function is sliced | **MET** | Fenced file record **byte-equal** (`==`) to the record produced from the unfenced clean file; `full_code.startswith("def add(")`, `header in full_code`, no ``` / no prose in the slice, `unit_tests == []`, `check_freshness -> (True, [])`. Choke-point ordering verified independently (§4). |
| 10 | Content hash = sha256 of the extracted code (differs from the full-text hash) | **MET** | `_content_sha256('print(1)') == hashlib.sha256(b'print(1)').hexdigest()` (`d287bb7f...e99`) and `!= _content_sha256("To solve this:\n```python\nprint(1)\n```")`. Prose-only hash stays `sha256(prose)` (byte-identity class). |
| 11 | The pure wrapping pair (LIVE-1) still behaves exactly as before | **MET** | 12 LIVE-1 sample shapes (tagged/bare/CRLF/padded/empty/degenerate `"```"`/opener-only/internal-fence/no-opener/trailing-fence/whitespace) are **byte-equal to the base module**; plus the 20,000-input differential (§4) proves: whenever base changed the text, new == base (LIVE-1 can never be altered by this change). |
| 12 | Helper pure and idempotent | **MET** (see OBS-D) | Pure: `co_names == ('_ROW_LINE_SPLIT_RE','split','next','enumerate','_FENCE_OPEN_RE','match','range','len','_FENCE_CLOSE_RE','join','strip')` — module-level regex constants only, no writes, deterministic (same input -> same output over the fuzz corpus). Idempotent for every shape the LIVE-3 rule introduces; the only counterexamples are the **pre-existing LIVE-1 "nested fence" class** (a body that itself contains a fence pair), already documented and adjudicated by the LIVE-1 auditor (`LIVE-1_iter1_audit.md` D3: "strip one pair per call by design"). Census: over 30,000 fuzz inputs base has 348 non-idempotent, new has 471; all 123 new-only inputs are in the nested-fence class (123/123), 0 outside it, and 0 inputs were fixed. Production impact: none — `normalize_row` calls the helper exactly once per row. |
| + | `HARVESTER_VERSION == "0.9.0-live3"` | **MET** | `gemma_dataset_harvester.py:697  HARVESTER_VERSION = "0.9.0-live3"` (runtime read confirms `'0.9.0-live3'`). Module docstring (:187) and the version comment block (:679-681) updated in place, truthfully. |
| + | Both sanctioned pins updated | **MET** | `tests/test_remediation_r6.py:434` -> `... == gh.HARVESTER_VERSION == "0.9.0-live3"`; `tests/test_remediation_r16.py:1076` -> `assert gh.HARVESTER_VERSION == "0.9.0-live3"`. These are the **only** two test edits (see §5). |
| + | Nothing else touched | **MET** | Tree audit: 407 tracked files checked, only the 3 declared files differ; untracked = `tests/test_remediation_live3.py` (+ the coder report), both allow-listed. `qa_qc/probe_findings.py` byte-identical to HEAD. No config/doc/category/plan edits. |

---

## 3 - Adversarial checks I executed (not merely read)

Script: `C:\Users\jmc53\AppData\Local\Temp\opencode\live3_qa_matrix.py` (read-only
against the repo; the base module was materialised read-only via
`git show 18b301d:gemma_dataset_harvester.py` into TEMP).

| (letter) | Case | Observed | Judgment |
|---|---|---|---|
| a | prose + fenced block | `'print(1)'` (base: unchanged prose+fence) | PASS |
| b | prose + **two** blocks with prose between | `'print(1)'` — first only; second block and prose tail dropped | PASS |
| c | **back-to-back** blocks (```` ```python\nprint(1)\n```\n```python\nprint(2)\n``` ````) | `'print(1)\n```\n```python\nprint(2)'` -> **NO-PARSE (invalid syntax)**; **identical to base(18b301d)** | **Acceptable, not a defect for this task.** The brief conditions LIVE-3 on "when the pure wrapping pair rule (LIVE-1) **does not apply**", and C11 mandates LIVE-1 unchanged; in the back-to-back shape the wrapping pair *does* apply, so rule 1 wins by construction and the result is bit-for-bit the LIVE-1 behaviour (no regression). The consequence is that such a row still quarantines (it does not parse) — a *yield opportunity*, not a correctness bug. Flagged as **OBS-A** for the owner/auditor (a `code_fence_policy`-style follow-up; the LIVE-1 auditor already sketched that knob). The coder disclosed it (Boundary decisions). |
| d | opener with no closer | byte-identical **and** identical to base (3 shapes) | PASS |
| e | prose with a stray `s = "```"` line + a later real block | `'print(1)'` — the string line is not an opener, the real block is extracted | PASS |
| f | fenced block **inside** a triple-quoted string (closer exists) | body extracted = `'x = """'` -> `check_freshness -> (False, ['SyntaxError: unterminated triple-quoted string literal ...'])` -> **QUARANTINED**, no garbage record enters the corpus | Limitation **reported**, inherent to any line-based fence detection (LIVE-1 has the same property); outcome is a quarantine, not a wrong record. See OBS-C. |
| g | unfenced CRLF text | byte-identical (`'Prose line one.\r\nProse line two.\r\n'`), **no** newline normalisation, same as base | PASS |
| h | empty / whitespace-only block | empty -> `''` -> `[]` (0 records); whitespace-only (`'   '`, `'\t'`) -> truthy -> **1 record** (`full_code == '   '`), `check_freshness -> (True, [])` | **OBS-B**: same class the LIVE-1 auditor adjudicated ("whitespace-only body -> '   ' (truthy) ... impact-bounded: sha256('   ') is constant, so at most ONE whitespace record per category can ever land ... Not a LIVE-1 defect"). Verified the sha is constant (`0aad7da7...eb4`), so the blast radius is one record per category. Disclosed by the coder. |

---

## 4 - Choke point, purity, and root-cause proof

**Choke point (independent AST census of the module, not a read-through):**
```
call at line 1798 inside normalize_row
call count inside normalize_row: 1
raw_target = _strip_code_fence(str(row[target_col] or "").strip())   # :1798
if category == "python" and is_raw_code_file:                        # :1802  (slicing branch)
    for hdr, full_code in slice_python_functions(raw_target):        # :1804
...
return [{... "full_code": raw_target ...}]                           # :1829-1837 (record construction)
total textual occurrences of the name: 2   (the `def` + the single call)
```
-> Exactly **one** call site, inside `normalize_row`, **before** both the raw-code
slicing branch and the record construction; **no second copy** of the logic (the
plural `_strip_code_fences` is a different, untouched function used only on the
schema-reply JSON path at :413).

**Root-cause / no-side-effect proof (differential vs the base module, 20,000
random inputs over 11 fence/prose/code tokens):**
```
fuzz: 20000 inputs, 3132 differ from base; every difference obeys the invariant
  -> base(text) == text  (byte-identical no-op)  AND
     new(text)  == first-block extraction of text
```
i.e. **the change alters the output ONLY where LIVE-1 was a no-op and a
opener+closer pair exists** — exactly the LIVE-3 mandate. In particular, whenever
base *did* change the text (the pure wrapping pair), new == base — C11 proven
beyond the coder's own tests, and "fence-free text and the pure-wrapping case stay
byte-identical" (LIVE_WORK_PLAN §LIVE-3 acceptance) holds.

**No special-casing of probe inputs:** the diff contains no literal fixture text
(`print(1)`, `To solve this`, …) in the production module; the rule is a generic
line scan over `_FENCE_OPEN_RE`/`_FENCE_CLOSE_RE`.
**No swallowed exceptions:** the diff adds no `try/except`; the helper raises
nothing on `str` input (no new exception paths).
**No weakened existing assertions:** the only test edits are the two version
literals; `tests/test_remediation_live1.py` is untouched and still passes
(10/10 inside the 631).

---

## 5 - Scope check

```
$ git diff --stat
 gemma_dataset_harvester.py    | 108 ++++++++++++++++++++++++++++++------------
 tests/test_remediation_r16.py |   2 +-
 tests/test_remediation_r6.py  |   2 +-
 3 files changed, 80 insertions(+), 32 deletions(-)

$ git status --porcelain
 M gemma_dataset_harvester.py
 M tests/test_remediation_r16.py
 M tests/test_remediation_r6.py
?? qa_qc/reports/LIVE-3_iter1_coder.md
?? tests/test_remediation_live3.py
```
* Module diff = helper extension (LIVE-3 rule) + comments/docstring + the version
  bump. `normalize_row`'s call line is **unchanged** (only the comment above it).
* The two test diffs are **single-line version literals** (r6:434, r16:1076).
  No existing assertion was weakened, deleted or relaxed; no other test file was
  touched.
* `qa_qc/probe_findings.py` byte-identical to HEAD:
  `git hash-object qa_qc/probe_findings.py` = `git rev-parse HEAD:qa_qc/probe_findings.py`
  = `f64d650a5142ed5e7071abd69cd251aad2562b0c`.
* No config / docs / `categories.yaml` / `live/` / plan-file edits (tree audit
  byte-identity over 407 tracked files). Nothing outside the task was modified.

---

## 6 - Falsification (executed independently, base commit `18b301d`)

```
$ git worktree add --detach C:\Users\jmc53\AppData\Local\Temp\opencode\live3_qa_falsify 18b301d
$ copy ONLY tests/test_remediation_live3.py into the worktree
$ git -C <wt> status --porcelain   ->  ?? tests/test_remediation_live3.py
$ grep HARVESTER_VERSION <wt>/gemma_dataset_harvester.py -> 694: HARVESTER_VERSION = "0.9.0-live1"
$ python -m pytest tests/test_remediation_live3.py -v     (base conftest, unmodified module)
FAILED ...test_prose_then_fenced_python_is_extracted
FAILED ...test_prose_then_bare_fence_is_extracted
FAILED ...test_extracted_crlf_block_normalizes_to_lf
FAILED ...test_first_block_wins_when_two_blocks
FAILED ...test_no_fence_prose_is_byte_identical
FAILED ...test_unbalanced_fence_is_byte_identical
FAILED ...test_fence_inside_string_literal_is_not_an_opener
FAILED ...test_empty_extracted_block_yields_no_record
FAILED ...test_fenced_raw_code_file_with_prose_slices_inner_function
FAILED ...test_content_hash_uses_extracted_code
FAILED ...test_pure_wrapping_pair_still_behaves
FAILED ...test_helper_is_pure_and_idempotent
12 failed in 0.41s
```
**Exact counts: 12 failed, 0 passed** — every new test is non-vacuous against the
pre-change module, and the failure modes are the expected ones (the record still
carries the prose+fence text, e.g. `AssertionError: assert 'To solve thi...
print(1)\n```' == 'print(1)'`).

Cleanup verified: `git worktree list` -> only the main tree; `git stash list` ->
empty (**no `git stash` was used at any point**); the stale `.git/worktrees`
admin dir was removed with `Remove-Item -Recurse -Force` + `git worktree prune`;
the TEMP worktree directory no longer exists. Working tree afterwards is
byte-identical to the state the coder left (same 3 modified + 2 untracked files).

---

## 7 - Regression notes / observations for the auditor (none blocking)

* **OBS-A — back-to-back fenced blocks keep LIVE-1 wrapping semantics** (case (c)):
  the wrapping-pair rule wins by the brief's own wording ("when the pure wrapping
  pair rule does not apply"), so such a row still yields a non-parsing body and
  quarantines — bit-identical to the base commit, therefore no regression, but a
  possible residual yield gap. The owner should sample the live quarantine set for
  this shape; a `code_fence_policy` knob (already sketched in LIVE_RUN_NOTES /
  LIVE-1 audit) would close it.
* **OBS-B — whitespace-only extracted body harvests one whitespace record**
  (case (h)): identical to the LIVE-1 D3(c) class the LIVE-1 auditor adjudicated
  as bounded (constant sha -> at most one record per category). Disclosed.
* **OBS-C — a fence-like line inside a triple-quoted string is indistinguishable
  from a real fence** (case (f)): the extracted body fails `check_freshness`, so
  the row is quarantined; no corrupt record can enter the corpus. Inherent to
  line-based fence detection; same property as LIVE-1.
* **OBS-D — strict idempotence does not hold for the nested-fence class**:
  `'```bash\n```python\n```\n```'` -> `'```python\n```'` -> `''`; the same input is
  non-idempotent at base (LIVE-1), and all 123 new-only non-idempotent fuzz
  inputs are in that documented class (0 outside it). The LIVE-3 docstring
  parenthetical "the extracted body re-enters rule 3 as a byte-identical no-op"
  is therefore imprecise for nested bodies (LIVE-1's docstring had the same
  wording). Cosmetic; production impact none (the helper is called once per row).
* **OBS-E — stale version references in docs** (`PROJECT_STATE_HANDOFF.md:12`,
  `COMPLETION_SUBPLAN.md:118`, `LIVE_WORK_PLAN.md:61` still say
  `0.9.0-live1`): explicitly out of scope ("nothing else touched"), and the
  LIVE-1 auditor already logged the doc-refresh item ("PROJECT_STATE_HANDOFF.md
  version line + module docstring LIVE-1 bullet at next first-touch pass"). The
  module docstring was refreshed in this change.
* **OBS-F — live re-run yield improvement is not verified here**: the Hub re-run is
  an owner step after APPROVE (LIVE_WORK_PLAN §LIVE-3 acceptance "live re-run shows
  the drop"), same split as LIVE-1.
* **No probe regression**: 13/13 `[INFO]`, 0/13 confirmed; the sentinel exits 0.

---

## 8 - Verdict

All six mandatory battery items pass (pytest 631 passed / 1 skipped, pyflakes 0,
probes 13/13 INFO with the expected exit 1, sentinel exit 0, tree audit PASS,
`--help` exit 0); all 12 acceptance criteria plus the version/scope pins are met
with independently produced evidence; falsification was executed here (12 failed /
0 passed at `18b301d`); the single-`normalize_row` choke point, the LIVE-1
byte-identity guarantee (proven by a 20,000-input differential against the base
module) and the scope constraints all hold. The remaining findings are
pre-existing-class residuals that were disclosed by the coder and already
adjudicated for LIVE-1 (nested-fence idempotence, whitespace-only body, fence-like
lines inside triple-quoted strings) plus a doc-refresh item — none of them is a
LIVE-3 defect or a regression.

**VERDICT: PASS**

Report path: `qa_qc/reports/LIVE-3_iter1_qa.md`
