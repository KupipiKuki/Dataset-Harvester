# R-11 — Iteration 3 — QAQC Verification Report (scoped re-verification of RC1/RC2/RC3)

**Task row (AUDIT_REPORT.md §6, verbatim):**
> `R-11 | P2 | Wire seq_len→max_chars derivation and verifier→freshness-strategy selection, or delete from config | M-2 | 0.5 dd | grep shows every config key read by code, or keys removed from categories.yaml`

**Repo:** `O:\Data\Programming\Github\Dataset Harvester` — **HEAD:** `053c96b` (R-13, audited) — **tree:** DIRTY (module modified + untracked r11 test + untracked QA artifacts)
**Verifier:** QAQC subagent (independent model family) — **no source/test/probe edits**; all scripts under `qa_qc/reports/R-11_iter3_*`. Scratch work only under `%TEMP%\opencode\R11_iter3`.
**Scope of this pass:** the auditor's three material findings on the iteration-2 PASS — **RC1** (doc falsity at three sites), **RC2** (no tests pinning the disclosed numbers), **RC3** (whole-file CRLF rewrite) — plus the full battery and the regression sweep.

**Prior verdicts:** iter-1 `R-11_iter1_qa.md` = FAIL (F1/F2) → closed at iter-2; iter-2 `R-11_iter2_qa.md` = PASS → **auditor REJECTED** on RC1 + RC3. This is the final cycle iteration (cap 3).

---

## 1. Verdict summary

**VERDICT: PASS** — all three auditor required-changes are closed with firsthand evidence; the whole battery is green; the iteration-3 delta is **prose-only** (AST-identical to iteration-2), so it cannot have regressed behaviour; scope is confined to the two declared product paths.

| RC | Auditor finding | Status | Evidence |
|---|---|---|---|
| **RC1** | Doc falsity at three sites claiming unchanged / pre-R-11 configs harvest identically despite shipped `seq_len: 256` → budget 1024 | **CLOSED** | All three regions rewritten with true operator text (§4). Every arithmetic clause re-verified firsthand against the code and the shipped yaml (§5). Banned-phrase sweep on the module: **0 / 6** (§6). |
| **RC2** | No test pins the disclosed numbers | **CLOSED** | 2 new tests, r11 file 100 → 102, suite 462 (§7). Both are **non-vacuous**: 5 independent mutations each break the right test (§8). |
| **RC3** | Whole-file CRLF rewrite | **CLOSED** | Module and r11 test file are **pure LF** (0 CR, 0 lone CR); `git hash-object` == python-computed LF blob hash; `numstat` 411/50 (semantic scale, not 4438); 28 `-U0` hunks; **no** `--ignore-cr-at-eol` needed (§9). |
| — | Declared adjacency (test-file docstring reword) | **VERIFIED docstring-only** | The reworded test's body is docstring + 1 assert; the docstring is now truthful (§10). |
| — | Unclaimed content change | **NONE** | Iter-2 module + **only** the three RC1 region texts == current module, byte-exact (§10.3); AST identical after docstring normalisation (§10.4). |

---

## 2. Standing battery — exact commands and raw output

### 2.1 `python -m pytest tests -q`

```
........................................................................ [ 15%]
........................................................................ [ 31%]
........................................................................ [ 46%]
........................................................................ [ 62%]
........................................................................ [ 77%]
........................................................................ [ 93%]
..............................                                           [100%]
462 passed in 15.65s
```

**462 passed** — the coder's claim (462) is exact. Independently re-measured collection: `tests/test_remediation_r11.py` = **102**, the 13 pre-existing files = **360** (`360 + 102 = 462`).
Full capture: `qa_qc/reports/R-11_iter3_battery_pytest.txt`.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`

```
(no output)
exit code: 0
```

**Zero findings** over the module + all 14 test files + `qa_qc/` (including this verifier's own six scripts — four findings my first drafts introduced were removed before this run). Capture: `qa_qc/reports/R-11_iter3_pyflakes.txt`.

### 2.3 `python qa_qc/probe_findings.py` — per-probe lines (exit code ignored per mandate)

```
[INFO] P1a is_raw_code_file='false' (string) is truthy -> AST-slice path -> silent record loss: ...
[INFO] P1b accept='false' (string) passes `if not schema_map.get('accept')` gate: ...
[INFO] P1c header_col='null' (string) -> row.get('null') -> empty-header record: ...
[INFO] P2a decorated function sliced WITHOUT its decorator ...
[INFO] P2b async def functions are never harvested ...
[INFO] P3 substring deprecation check quarantines VALID code that merely MENTIONS 'np.bool' ...
[INFO] P4 ask_gemma_schema_map has no ```json fence stripping ...
[INFO] P5 status 'GEMMA_ERROR' with unchanged sha -> re-attempted every run ...
[INFO] P5 status 'LOAD_ERROR' with unchanged sha -> re-attempted every run ...
[INFO] P5 status 'EMPTY_DATASET' with unchanged sha -> re-attempted every run ...
[INFO] P6 hallucinated column mapping -> HARVESTED with 0 records, then skipped forever: ...
[INFO] P7 after SHA-change re-harvest, STALE v1 rows persist in output files ...
[INFO] P8 identical full_code with different headers lands in BOTH splits ...

PROBES COMPLETE: 0/13 suspected defects confirmed.
```

**13 INFO / 0 BUG-CONFIRMED.** Compared **line-by-line** against the iteration-2 baseline (`R-11_iter2_probe_out.txt`) → **byte-identical**.

> **Artifact-encoding note (the coder's flag was correct).** The iteration-2 baseline is **UTF-16LE** *and* was double-encoded through the PowerShell console code page: the raw bytes decode as UTF-16 to text containing `ΓÇö`-style mojibake where the module has `—`. A naive decode produces a false "probe output differs" result. The correct pipeline is: UTF-16 → re-encode **cp437** → decode UTF-8 → strip the trailing `\r` (the artifact's own CRLF terminators). Only then do the 13 lines match exactly. I applied the same repair to `R-11_iter2_module_u0.diff` (below). *Recommendation for the auditor:* have future cycles write diff/probe artifacts as UTF-8/LF so the next verifier can rebuild a baseline without a repair step.

### 2.4 Byte-identity wall vs `053c96b`

```
$ git diff --numstat 053c96b -- categories.yaml requirements.txt qa_qc/probe_findings.py \
      README.md AUDIT_REPORT.md REMEDIATION_PLAN.md
(empty)

$ git diff --numstat 053c96b -- tests/
(empty)

$ git diff --name-status 053c96b
M	gemma_dataset_harvester.py
```

`categories.yaml`, `requirements.txt`, `qa_qc/probe_findings.py`, `README.md`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md` and **all 13 pre-existing test files** are byte-identical to HEAD. No existing test was edited, weakened or deleted.

### 2.5 `git status --porcelain --untracked-files=all`

` M gemma_dataset_harvester.py` + `?? tests/test_remediation_r11.py` + `?? qa_qc/reports/R-11_iter1_*` / `R-11_iter2_*` / `R-11_iter3_*` evidence. **Exactly the two expected product paths.** HEAD is still `053c96b`.

---

## 3. Acceptance-criteria audit (per criterion)

| # | Criterion (AUDIT_REPORT §6 row + plan brief) | Verdict | Evidence |
|---|---|---|---|
| C1 | "grep shows every config key read by code, or keys removed from `categories.yaml`" | **PASS** | Iteration-3 changed **zero executable code** (§10.4, AST identity), so the iteration-1/2 proof of the read-coverage pin carries over unchanged. `categories.yaml` byte-identical (no key removed — the wiring option was kept). Live call sites re-confirmed by AST walk: `derive_max_chars` (`:1372` default arg, `:3205` harvest), `_apply_verifier_strategies` (`:4336` run). |
| C2 | "`seq_len` derives `max_chars` (documented formula)" | **PASS** | `derive_max_chars` = `max(FLOOR, min(CAP, seq_len*CHARS_PER_SEQ_TOKEN))` (`:1359`); constants 4 / 200 / 8000 / 300 (`:1342-1345`); every documented example re-measured (§5). |
| C3 | "R-9's config validation must enforce the full schema — hard `ConfigError` at 4 levels with bounded messages" | **PASS** (unchanged) | No code change at iter-3; iter-1/2 verification stands. Spot-re-confirmed: `seq_len` positive-int check at `:4136`, `verifier` membership check at `:4142` (so the internal spelling `python_ast` is rejected, as the docstring claims). |
| C4 | "`verifier` selects the R-7 strategy" | **PASS** (unchanged) | `VERIFIER_STRATEGIES` (`:1620`) → `_apply_verifier_strategies` (`:1628`) → `check_freshness` (`:1676`); r7 suite green (40 passed) and byte-identical. |
| C5 | The wiring is genuinely LIVE | **PASS** | The `run()` call site still precedes both mode loops (`:4336`); `harvest_category` threads the derived budget into the row loop (`:3205` → `:3622` `normalize_row(..., max_chars=max_chars)`). |
| C6 | Carried R-7: "adopt-or-explicitly-reject the per-call `set(DEPRECATED_SYMBOLS)` copy" | **PASS** (unchanged) | Rejection comment untouched; r7 green. |
| C7 | Carried R-8/R-9: license module-constants vs config | **PASS** (unchanged) | License surfaces untouched. |
| C8 | Unknown-key behaviour explicit | **PASS** | Strict policy retained and robust to any key type (iter-1 F1 fix, unchanged). |
| **RC1** | The three parity claims must be replaced by **true** operator text | **PASS** | §4 + §5 below. |
| **RC2** | Tests must pin the disclosed numbers | **PASS** | §7 + §8 below. |
| **RC3** | No whole-file EOL rewrite | **PASS** | §9 below. |

---

## 4. RC1 — the three rewritten regions (read + truthfulness)

### 4.1 Region 1 — module docstring bullet (`:92-105`)

```
 92: - Per-category config wiring (R-11, M-2 closed): every categories.yaml
 93:   key is read by code. `seq_len` derives each category's record-size
 94:   budget — max_chars = seq_len * 4 clamped to [200, 8000]
 95:   (derive_max_chars). Operator impact, per case: (i) a config
 96:   OMITTING the key defaults to DEFAULT_SEQ_LEN = 300 -> budget 1200,
 97:   the pre-R-11 universal value — that parity holds for KEYLESS
 98:   configs only. (ii) The SHIPPED categories.yaml sets `seq_len: 256`
 99:   on all seven categories -> effective budget 1024, so targets of
100:   1025-1200 chars (and header+target above 1024 * 1.5 = 1536,
101:   normalize_row's secondary threshold) that the old 1200 budget kept
102:   are now DROPPED — a deliberate corpus-shape tightening to the
103:   256-token training length, not a compatibility no-op. (iii)
104:   Per-category values between the documented floor (seq_len 50 ->
105:   200 chars) and cap (seq_len 2000 -> 8000 chars) are taken verbatim.
```

### 4.2 Region 2 — `derive_max_chars` block comment (`:1298-1340`)

```
1328: # - DEFAULT_SEQ_LEN = 300: a config OMITTING the key derives
1329: #   300 * 4 = 1200 = the old hardcoded max_chars, so KEYLESS configs
1330: #   keep the pre-R-11 budget EXACTLY. That parity is keyless-ONLY:
1331: #   the SHIPPED categories.yaml sets seq_len: 256 on all seven
1332: #   categories, so every category's effective budget is 1024, and
1333: #   targets of 1025-1200 chars (or header+target above
1334: #   1024 * 1.5 = 1536, normalize_row's secondary threshold) that the
1335: #   old 1200 budget kept are now DROPPED — a deliberate corpus-shape
1336: #   tightening to the 256-token training length, not a compatibility
1337: #   no-op. (Keyless parity is also why seq_len/verifier are
1338: #   optional-with-defaults rather than required — see
1339: #   validate_config's recorded decisions.)
```

### 4.3 Region 3 — `validate_config` docstring (`:3969-3985`)

```
3969:     Decisions recorded by R-11 (M-2: every config key is now read by
3970:     code — the CONFIG_* registries above are the machine-readable
3971:     schema, and the shipped-categories.yaml read-coverage pin lives in
3972:     tests/test_remediation_r11.py):
3973:     - `seq_len` / `verifier` are OPTIONAL WITH DOCUMENTED DEFAULTS, not
3974:       required: an ABSENT seq_len defaults to DEFAULT_SEQ_LEN = 300 ->
3975:       budget 1200, the pre-R-11 record budget (see derive_max_chars) —
3976:       parity for KEYLESS configs only; the SHIPPED categories.yaml
3977:       carries `seq_len: 256` on all seven categories -> budget 1024,
3978:       which DROPS targets of 1025-1200 chars the old 1200 budget kept
3979:       (a deliberate corpus-shape tightening); an absent verifier keeps
3980:       the category's FRESHNESS_STRATEGIES default.
3981:       PRESENT values are strictly checked: seq_len a positive int;
3982:       verifier exactly one of the VERIFIER_STRATEGIES spellings — an
3983:       unknown value is a loud error listing the accepted set, never a
3984:       silent fallback (internal strategy names like "python_ast" are
3985:       deliberately NOT accepted spellings).
```

**Verdict: the three false parity claims of iteration 2 are gone, replaced by true, operator-actionable text.** The false claims they replaced were:

| iteration-2 text (false) | iteration-3 text (true) |
|---|---|
| `a missing key keeps the pre-R-11 universal 1200 (DEFAULT_SEQ_LEN = 300), so pre-R-11 configs harvest identically.` | keyless-only parity **explicitly scoped**, plus the shipped-yaml case stated as a *deliberate tightening* |
| `configs written before R-11 carry no seq_len; … so an unchanged config harvests byte-identically before and after this change.` | `That parity is keyless-ONLY` + the 1024/1025-1200/1536 consequence |
| `pre-R-11 configs carry neither key, and the defaults keep them byte-compatible` | `an ABSENT seq_len defaults to … 300 -> budget 1200 … parity for KEYLESS configs only; the SHIPPED categories.yaml carries seq_len: 256 … -> budget 1024, which DROPS targets of 1025-1200 chars` |

---

## 5. RC1 — truthfulness of every clause, re-measured firsthand

Script: `qa_qc/reports/R-11_iter3_verify.py` (§D, 21 checks, all PASS).

| # | Clause in the prose | Measured | Verdict |
|---|---|---|---|
| D1 | `CHARS_PER_SEQ_TOKEN = 4` | `4` | TRUE |
| D2 | `MAX_CHARS_FLOOR = 200` | `200` | TRUE |
| D3 | `MAX_CHARS_CAP = 8000` | `8000` | TRUE |
| D4 | `DEFAULT_SEQ_LEN = 300` | `300` | TRUE |
| D5 | keyless → `300 * 4 = 1200` | `derive_max_chars(300) == 1200` | TRUE |
| D6 | shipped `256 * 4 = 1024` | `derive_max_chars(256) == 1024` | TRUE |
| D7 | floor example `seq_len 50 -> 200 chars` | `derive_max_chars(50) == 200` | TRUE |
| D8 | cap example `seq_len 2000 -> 8000 chars` | `derive_max_chars(2000) == 8000` | TRUE |
| D9 | "a tiny-but-valid seq_len (e.g. 1) degrades to 'drop most rows' instead of 'drop ALL rows'" | `derive_max_chars(1) == 200` (floor, not 0) | TRUE |
| D10 | "the cap bounds corpus line size … for configs that set an enormous seq_len" | `derive_max_chars(10**9) == 8000` | TRUE |
| D11-13 | "the SHIPPED categories.yaml sets `seq_len: 256` on **all seven** categories" | 7 categories; `seq_len` map = `{physics:256, chemistry:256, biology:256, electrical:256, power_systems:256, python:256, java:256}`; every derived budget = **1024** | TRUE |
| D14 | target of exactly **1024** chars is kept at the shipped budget | `normalize_row(... max_chars=1024)` → 1 record | TRUE |
| D15 | target of **1025** chars is dropped at the shipped budget | → `[]` | TRUE |
| D16 | target of **1200** chars is dropped at the shipped budget | → `[]` | TRUE |
| D17 | "the old 1200 budget kept" a 1200-char target | `max_chars=1200` → 1 record | TRUE |
| D18 | …and a 1025-char target | `max_chars=1200` → 1 record | TRUE |
| D19 | secondary threshold `1024 * 1.5 = 1536` honoured | header+target = 1537 → dropped at 1024 | TRUE |
| D20 | header+target **== 1536** exactly is kept | → 1 record | TRUE |
| D21 | old budget kept it (≤ 1800) | `max_chars=1200`, 1600 → 1 record | TRUE |
| — | "`verifier` … unknown value is a loud error … internal strategy names like `python_ast` are deliberately NOT accepted spellings" | `:4142` `value not in VERIFIER_STRATEGIES` → `'python_ast'` rejected | TRUE |
| — | "The harvest row loop always passes the category's seq_len-derived value explicitly" | `:3622` `normalize_row(..., max_chars=max_chars)` | TRUE |
| — | "the default covers direct callers and keeps their behavior byte-identical" | default arg `derive_max_chars(DEFAULT_SEQ_LEN)` = 1200 = the pre-R-11 literal | TRUE |
| — | "seq_len a positive int" | `:4136` rejects bool / non-int / < 1 | TRUE |

**No new false claim.** One **sub-path nuance** is flagged for the auditor (non-blocking, §11 J1): in the `category == "python" and is_raw_code_file` branch the budget measures the **sliced** `full_code` (`:1391`), not the raw target, so the clause "targets of 1025-1200 chars … are now DROPPED" is literally true for the generic path (where `header_col` exists) but not for that one sub-path. The substance (a deliberate tightening, direction conservative) is correct.

---

## 6. Banned-phrase sweep (RC1)

Governed surface = the module. Exact list from the task:

| phrase | occurrences in `gemma_dataset_harvester.py` |
|---|---|
| `harvest identically` | **0** |
| `unchanged config` | **0** |
| `byte-identically before and after` | **0** |
| `byte-compatible` | **0** |
| `configs written before R-11` | **0** |
| `pre-R-11 configs carry` | **0** |

**Whole-repo sweep** (excluding `.git/`, `__pycache__`, `.pytest_cache`) — the only surviving occurrences are in **historical QA artifacts**, i.e. legitimate records of the rejected text, not product prose:

```
qa_qc/reports/R-11_iter1_module.diff      (iteration-1 diff capture)
qa_qc/reports/R-11_iter1_module_u0.diff    (iteration-1 diff capture)
qa_qc/reports/R-11_iter1_qa.md             (iteration-1 QA report)
qa_qc/reports/R-11_iter2_iter1_module.py.txt (iteration-1 reconstruction)
qa_qc/reports/R-11_iter2_qa.md             (iteration-2 QA report)
```

No product file (`README.md`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md`, `categories.yaml`, `requirements.txt`, `qa_qc/probe_findings.py`) contains any of the six phrases. **RC1 grep gate: 0 matches — MET.**

---

## 7. RC2 — the two new tests

`tests/test_remediation_r11.py` collects **102** tests (iteration-2: 100). The two additions:

**`test_shipped_seq_len_disclosure_budget_is_1024_for_every_category`** (numeric pin)

```python
for cat, entry in _shipped_cfg()["categories"].items():
    assert gh.derive_max_chars(entry["seq_len"]) == 1024, (
        f"category {cat!r}: shipped seq_len {entry['seq_len']!r} no "
        "longer derives the disclosed 1024-char budget — revisit the "
        "R-11 operator disclosure (module docstring, derive_max_chars "
        "block comment, validate_config docstring)")
assert gh.CHARS_PER_SEQ_TOKEN == 4
assert gh.MAX_CHARS_FLOOR == 200
assert gh.MAX_CHARS_CAP == 8000
assert gh.DEFAULT_SEQ_LEN == 300
assert gh.derive_max_chars(gh.DEFAULT_SEQ_LEN) == 1200
```

`_shipped_cfg()` → `gh.yaml.safe_load(REPO_YAML.read_text(...))` with `REPO_YAML = Path(__file__).resolve().parents[1] / "categories.yaml"` → **the real shipped file at the repo root**, not a fixture.

**`test_shipped_budget_boundary_through_normalize_row`** (semantic pin)

```python
schema = dict(QA_MAP)                     # header_col None -> header "" -> pure target boundary
kept = gh.normalize_row({"content": "x" * 1024}, "physics", "org/a", schema, max_chars=1024)
assert len(kept) == 1 and kept[0]["full_code"] == "x" * 1024
assert gh.normalize_row({"content": "x" * 1025}, "physics", "org/a", schema, max_chars=1024) == []
for n in (1100, 1200):
    kept = gh.normalize_row({"content": "x" * n}, "physics", "org/a", schema, max_chars=1200)
    assert len(kept) == 1 and kept[0]["full_code"] == "x" * n
header_schema = {**QA_MAP, "header_col": "prompt"}
row = {"prompt": "h" * 700, "content": "x" * 900}          # 1600 > 1536, < 1800
assert gh.normalize_row(row, "physics", "org/a", header_schema, max_chars=1024) == []
assert len(gh.normalize_row(row, "physics", "org/a", header_schema, max_chars=1200)) == 1
```

**Answers to the task's two explicit questions:**

* *Does the boundary test genuinely go through `normalize_row` (not a hand-computed re-implementation)?* — **YES.** Every assertion calls `gh.normalize_row(...)` with a real row, and the keep/drop verdict is read back from the returned list. There is no arithmetic in the test body. The budget numbers (1024 / 1200) are passed in as `max_chars` because the *derivation* is pinned by the companion disclosure test — the two tests split "which number" from "what the number means", exactly as the test's own docstring states.
* *Do the failure messages name the drift?* — **YES.** The disclosure test's message names the offending category, the offending `seq_len`, the expected budget and the three disclosure sites that must be revisited together.

---

## 8. RC2 — falsification re-run (my own, scratch copies, repo untouched)

Script: `qa_qc/reports/R-11_iter3_verify2.py` §G4. Every mutation was applied to a **copy** of the module / yaml under `%TEMP%\opencode\R11_iter3\*`.

| mutation | expected reactor | result | verdict |
|---|---|---|---|
| **MUT-A** `CHARS_PER_SEQ_TOKEN = 4` → `5` | disclosure test | **7 failed** — incl. `test_shipped_seq_len_disclosure_budget_is_1024_for_every_category` (the 1280≠1024 drift) and `test_derive_max_chars_matrix[256-1024]`, `[300-1200]`, `[64-256]`, `[50-200]`, `test_derivation_constants_and_backward_compat_identity`, `test_normalize_row_default_is_the_pre_r11_budget` | **LIVE** |
| **MUT-B** shipped yaml `seq_len: 256` → `512` | disclosure test | **1 failed** — `…disclosure_budget_is_1024_for_every_category`, msg: *"category 'physics': shipped seq_len 512 no longer derives the disclosed 1024-char budget — revisit the R-11 operator disclosure"* | **LIVE** |
| **MUT-C** shipped yaml `seq_len: 256` → `257` (tighter drift) | disclosure test | **1 failed** — same test, same message | **LIVE** |
| **MUT-D** secondary threshold `max_chars * 1.5` → `* 2.0` | boundary test | **1 failed** — `test_shipped_budget_boundary_through_normalize_row` | **LIVE** |
| **MUT-E** primary comparison `len(raw_target) > max_chars` → `>=` | boundary test | **1 failed** — `test_shipped_budget_boundary_through_normalize_row` | **LIVE** |
| **CONTROL** unmutated scratch copy | — | **102 passed** | GREEN |

**The coder's claimed falsification is confirmed:** `CHARS_PER_SEQ_TOKEN 4→5` produces the *1280 ≠ 1024* failure; `yaml 256→512` produces the same. The two tests are complementary and **neither is vacuous**.

### 8.1 No assertion was weakened (independent proof)

The iteration-2 7-mutation matrix (`R-11_iter2_mutate.py`) was **replayed** against the current tree and its reaction counts compared with the iteration-2 record (`R-11_iter2_mutate_out.txt`):

```
iteration-2 recorded: MU1 (4,4,4,0) MU2 (9,17,9,0) MU3 (9,7,3,6) MU4 (9,4,4,5) MU5 (9,17,9,0) MU6 (3,3,3,0) MU7 (3,3,3,0)
iteration-3 replay  : MU1 (4,4,4,0) MU2 (9,17,9,0) MU3 (9,7,3,6) MU4 (9,4,4,5) MU5 (9,17,9,0) MU6 (3,3,3,0) MU7 (3,3,3,0)
```

**Identical** — every property the iteration-2 matrix pinned is still pinned identically (the 4 re-formatted `match=` tests, the 5 F1 groups, the 3 F2 groups).

### 8.2 Test-ID census (nothing renamed, nothing deleted)

* current r11 collection: **102**;
* all **84** iteration-1 IDs (71 census + 13 registry parametrisations) still present — **0 missing**;
* all **16** iteration-2 additions still present;
* exactly **2** additions (`…disclosure_budget_is_1024…`, `…budget_boundary_through_normalize_row`).
* hygiene: `pytest.skip` 0, `pytest.xfail` 0, `assert True` 0, `TODO`/`FIXME` 0.

---

## 9. RC3 — EOL / blob-hash / scale audit

| check | measured | expected | verdict |
|---|---|---|---|
| module CR bytes | **0** | 0 | PASS |
| module lone CR | **0** | 0 | PASS |
| module LF | 4455 (215 910 bytes) | pure LF | PASS |
| `tests/test_remediation_r11.py` CR / lone CR | **0 / 0** | 0 | PASS |
| `git hash-object gemma_dataset_harvester.py` | `46e8567d51f7903f302a24856e0452a19126b60a` | — | — |
| python-computed blob hash of the working file | `46e8567d51f7903f302a24856e0452a19126b60a` | == git | **PASS** |
| python-computed LF-normalised blob hash | `46e8567d51f7903f302a24856e0452a19126b60a` | == git | **PASS** |
| base blob `053c96b` EOL | CR 0 / LF 4094 (**base is LF**) | — | no EOL noise at all |
| `git diff --numstat 053c96b -- module` | **411 / 50** | 411/50 (semantic scale, **not** 4438) | **PASS** |
| `git diff -U0` hunk count | **28** | 28 | **PASS** |
| `--ignore-cr-at-eol` needed? | **NO** — plain `git diff` already gives 411/50 | — | PASS |
| byte-fences (categories.yaml, requirements.txt, probe file, README, AUDIT_REPORT, REMEDIATION_PLAN, 13 pre-existing test files) | **EMPTY diffs** | empty | PASS |

The auditor's "whole-file CRLF rewrite" finding is **fully discharged**: the file that iteration 1/2 rewrote to CRLF is now byte-wise LF again and the diff against the LF base is a normal semantic diff.

---

## 10. Scope + unclaimed-content audit (the sharpest check)

### 10.1 Files changed

```
$ git diff --name-status 053c96b
M	gemma_dataset_harvester.py
$ git status --porcelain --untracked-files=normal
 M gemma_dataset_harvester.py
?? tests/test_remediation_r11.py
?? qa_qc/reports/…            (QA evidence only)
```

**Nothing else.** No source, test, probe, yaml, README, plan or report file was touched by the coder.

### 10.2 Iteration-2 → iteration-3 content delta

The iteration-2 module was **reconstructed byte-exactly** from the base blob + the iteration-2 `-U0` diff artifact (UTF-16 → cp437-mojibake repair → patch applied; context lines verified against the base). Reconstruction sanity checks passed: it contains the iteration-2 F2 reset code and the *rejected* iteration-2 doc claim `so pre-R-11 configs harvest identically`.

The semantic delta (EOL-normalised on both sides) is **exactly three regions** — the three RC1 sites:

```
@@ -92,8 +92,17 @@     module docstring bullet          (+11 / -2)
@@ -1316,12 +1325,17 @@ derive_max_chars block comment  (+11 / -6)
@@ -3957,10 +3971,13 @@ validate_config docstring        (+7  / -4)
```

Full delta: `qa_qc/reports/R-11_iter3_delta_iter2_iter3.txt`.

### 10.3 Strict reconstruction (authoritative)

> **"iteration-2 module + ONLY the three RC1 region texts == current module"** — verified **byte-exact** after splicing the three current region texts into the reconstructed iteration-2 text.

There is therefore **no unclaimed content change**: every byte that differs from iteration 2 is inside one of the three declared RC1 regions. Artifact: `qa_qc/reports/R-11_iter3_verify.py` §B6.

### 10.4 AST identity — iteration 3 is a **prose-only** change

```
AST (docstrings normalised) IDENTICAL iter2 vs iter3: True
AST (docstrings normalised) identical 053c96b vs current: False   (R-11's real wiring, 613 fragments)
R-11 live call sites: derive_max_chars @1372 (default arg), @3205 (harvest_category),
                      _apply_verifier_strategies @4336 (run)
```

**Iteration 3 changed zero executable statements** — the only AST difference is the text of two docstrings, and the third region is a `#` comment (invisible to the AST). Consequences: (i) iteration 3 **cannot** have introduced a behavioural regression; (ii) every behavioural verification performed at iteration 2 carries over unchanged; (iii) the risk surface of RC1/RC3 is documentation and line endings only.

### 10.5 Declared adjacency (coder note 1) — verified docstring-only

The reworded test is `test_seq_len_and_verifier_are_optional_with_defaults` (the coder's report writes `..._is_...`; the shipped function name uses the plural `are` — a reporting nit only). Its complete body:

```python
def test_seq_len_and_verifier_are_optional_with_defaults(tmp_path):
    """Recorded decision: OPTIONAL WITH DOCUMENTED DEFAULTS — a config
    carrying NEITHER key stays valid; the keyless defaults are the
    pre-R-11 budget (DEFAULT_SEQ_LEN -> 1200) and the default strategy
    table, so parity holds for KEYLESS configs only — the shipped
    yaml's seq_len: 256 -> 1024 budget is the disclosed tightening,
    pinned by the disclosure tests above."""
    cfg = {"harvester": _base_cfg(tmp_path), "categories": _cats()}
    assert gh.validate_config(cfg) is cfg
```

* **Docstring-only**: the body is the docstring + **one** assert; the assert is the same `validate_config(cfg) is cfg` identity check (no assertion touched).
* The new docstring is **truthful**: it scopes parity to KEYLESS configs and points at the shipped 1024 budget + the disclosure tests.
* The file-header phrase **`(pre-R-11 configs stay valid)`** was deliberately left — judged in §11 J2.

---

## 11. Flags for the auditor (judgement items — none blocking)

| # | Flag | Assessment | Recommendation |
|---|---|---|---|
| **J1** | The python **raw-code sub-path** (`category == "python" and is_raw_code_file`, `:1388-1401`) measures the **sliced `full_code`** (`:1391`), not the raw target. The disclosure clause *"targets of 1025-1200 chars … are now DROPPED"* is literally true for the generic path (where `header_col` exists) but not for that one sub-path, where a 1100-char raw target whose slices are all ≤ 1024 survives at both budgets. | **Non-blocking.** The substance (a deliberate tightening, conservative direction) is correct; the clause is stated in `normalize_row`'s terms and the audit's own checklist is about the generic path. Measured: generic path 1100-char target → kept@1200 = 1, kept@1024 = 0 (exactly as disclosed); raw-code path → kept@1024 = kept@1200. | Add a short scoping clause to the two disclosure sites, e.g. *"in the generic path; the python raw-code path measures the sliced `full_code` instead"*. Optional — the auditor may accept the current text as-is. |
| **J2** | The r11 test-file header still says *"seq_len/verifier optional with documented defaults (pre-R-11 configs stay valid)"*. | **Defensible but ambiguous.** "Valid" = schema-valid, which is true and is *not* a harvest-parity claim — so it does not re-open RC1. But "pre-R-11 configs" includes the shipped yaml (which carries `seq_len: 256`) and the strict unknown-key policy means some *other* pre-R-11 configs would now be rejected, so the phrase is true only in the "carries neither key" sense. | Tighten to *"(a config carrying neither key stays valid)"* — one word, zero ambiguity, no product impact. The auditor may also leave it. |
| **J3** | The **1536 secondary-threshold "fifth pin"** (coder note 2) was not explicitly requested by the auditor's RC2(b). | **In scope and recommended.** The disclosure *itself* names "header+target above 1024 * 1.5 = 1536", so pinning it is squarely inside "the disclosure must be true and pinned". MUT-D (`1.5 → 2.0`) proves the pin is **live and non-vacuous**. It adds no coupling beyond the disclosure it mirrors. | **Ratify.** |
| **J4** | The disclosure **prose** is not asserted by any test: the *numbers* are pinned through the code (`derive_max_chars` + the 4 constants + the shipped yaml), but a future edit of the module-docstring text could drift silently (e.g. "budget 1024" → "budget 2048" in the prose only). | Non-blocking; the same class as the iteration-2 flag G3 (substring-scan methodology). | Cheap R-15/R-16 hardening: assert the module docstring contains `"1024"` and `"1200"` and the shipped `seq_len` value, so prose drift goes red. Low priority. |
| **J5** | The coder's note 1 names the test `test_seq_len_and_verifier_is_optional_with_defaults`; the shipped function is `test_seq_len_and_verifier_are_optional_with_defaults`. | Reporting nit only — the artifact inspected and verified is unambiguous. | None. |
| **J6** | Verifier-artifact hygiene: the iteration-2 diff/probe artifacts are UTF-16 **and** double-encoded through the console code page (cp437). Reconstructing the iteration-2 baseline required a repair step that a naive verifier would get wrong (producing a false "probe output differs" / "context mismatch"). | Not a product defect; a tooling-hygiene item that will bite the next cycle that needs an iteration-2 baseline. | Future cycles: write diff/probe artifacts as **UTF-8 / LF**. |
| — | Carried flags from iteration 2 that remain **unchanged and still not acceptance misses**: G3 (grep pin is a substring scan → R-15/R-16), G4 (no operator signal for a passthrough verifier), G5 (`FRESHNESS_STRATEGIES` is process-global → R-14), G7 (strict unknown-key policy is a compatibility break), G8 (`test_remediation_r9.py:12-13` prose is stale → R-15/R-16, correctly untouched), G9 (license allowlist is a yaml mirror, not a de-duplication), and the iteration-2 A1 (`run()`'s `', '.join(categories)` on a non-string category **name** → pre-existing `TypeError`, identical at base and current, so not an R-11 regression). | Verified unchanged by the AST-identity proof (§10.4). | Carry forward as before. |

---

## 12. Spot-check quality — root cause vs probe-shaped fix

* **Root cause addressed, not probe-shaped.** RC1 replaced the three *false statements* with the *true operator model* (keyless-only parity, the shipped 1024 budget, the exact drop window, the secondary threshold, the floor/cap). It did not special-case a probe input, and it did not simply delete the sentences — the operator still learns what changed and why.
* **RC2 pins the numbers, not the probe.** The disclosure test derives the budget from the *shipped yaml* through the *production* `derive_max_chars`, and the boundary test exercises the *production* `normalize_row`. Five independent mutations each break the intended test (§8) — the tests are not vacuous.
* **RC3 fixed the cause, not the symptom.** The file was converted back to LF *before* the RC1 edits (the coder's stated order), and the end state is verified by blob hash, numstat and hunk count — not merely "the diff looks small".
* **No swallowed exceptions, no weakened/deleted assertions.** Iteration 3 added **no** `try`/`except`; the AST is identical to iteration 2; the assertion-reaction matrix is identical to iteration 2; 0 skips/xfails/tautologies.
* **Public behaviour: unchanged in iteration 3** (AST identity). The behaviour change of R-11 as a whole (the 1200 → 1024 shipped budget) is deliberate, disclosed in three places, and now pinned by tests.

---

## 13. Regression sweep

| suite | result |
|---|---|
| `tests/test_remediation_r7.py` (freshness-strategy pin) | **40 passed** |
| r7 strategy/registry-focused subset | **2 passed, 38 deselected** |
| `tests/test_remediation_r9.py` (validator predecessor / `run()`) | **22 passed** |
| `tests/test_remediation_r13.py` (schema-map cache) | **24 passed** |
| r11 **then** r7 in one process (no strategy-table leakage) | **142 passed** |
| full suite | **462 passed** |

---

## 14. Artefacts produced by this verification (all under `qa_qc/reports/`)

| file | content |
|---|---|
| `R-11_iter3_qa.md` | this report |
| `R-11_iter3_verify.py` / `_run.txt` / `_out.txt` | part 1: EOL/blob-hash audit, iteration-2 reconstruction, the three-region delta, the strict splice reconstruction, banned-phrase sweep, truthfulness arithmetic (D1-D21), RC2 test-body inspection, scope/byte-fence |
| `R-11_iter3_verify2.py` / `_run.txt` / `_out.txt` | part 2: probes vs the iteration-2 baseline, pyflakes, test-ID census, the 5 RC2 mutations + control, regression subsets, iteration-2 mutation-matrix replay, adjacency-docstring check, disclosure-prose-drift probe, raw-code-path measurement |
| `R-11_iter3_ast.py` / `_ast_out.txt` | iteration-2 reconstruction + AST/docstring delta |
| `R-11_iter3_ast2.py` / `_ast2_out.txt` | **AST identity with docstrings normalised** (prose-only proof) + live-call-site walk |
| `R-11_iter3_structure.py` / `_structure_out.txt` | RC1 region boundaries, prose-only proof by inspection, test-file hygiene scan, `_shipped_cfg` / `REPO_YAML` resolution, assertion census |
| `R-11_iter3_prose.py` / `_prose_out.txt` | full prose sweep of the module + r11 test file for parity/identity/compat wording |
| `R-11_iter3_delta_iter2_iter3.txt` | the exact iteration-2 → iteration-3 semantic delta (3 regions) |
| `R-11_iter3_delta_iter1_iter3.txt` | iteration-1 → iteration-3 delta (for cross-checking the iteration-1 artifact) |
| `R-11_iter3_mutate_replay_out.txt` | the iteration-2 7-mutation matrix re-run against the current tree |
| `R-11_iter3_battery_pytest.txt`, `R-11_iter3_pyflakes.txt`, `R-11_iter3_probe_out.txt` | the standing battery captures |

Scratch trees used (outside the repository): `%TEMP%\opencode\R11_iter3\{mut_chars, mut_yaml512, mut_yaml257, mut_thresh, mut_ge, control, base_tree}`.
**No source, test, probe, yaml or plan file was modified by this verification.** HEAD is still `053c96b`; the only product-path changes in the tree are `M gemma_dataset_harvester.py` and `?? tests/test_remediation_r11.py`.

---

## 15. Conclusion

The auditor's three material findings on the iteration-2 PASS are **all closed**: the three false parity claims are replaced by true, operator-actionable text whose every arithmetic clause I re-measured against the code and the shipped yaml; the disclosed numbers are now pinned by two non-vacuous tests that break under five independent mutations; and the whole-file CRLF rewrite is discharged with byte-level proof (pure LF, blob-hash equality, 411/50, 28 hunks, no `--ignore-cr-at-eol`). The iteration-3 delta is provably **prose-only** (AST-identical to iteration 2), so it carries no behavioural risk; scope is confined to the two declared product paths; no assertion was weakened. Four judgement items (J1 raw-code sub-path scoping, J2 header phrasing, J3 ratification of the 1536 pin, J4 prose-drift hardening) are recorded for the auditor's decision — none of them is an acceptance miss.

VERDICT: PASS
