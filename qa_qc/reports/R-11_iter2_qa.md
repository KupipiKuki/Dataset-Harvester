# R-11 — Iteration 2 — QAQC Verification Report (scoped re-verification)

**Task row (AUDIT_REPORT.md §6, verbatim):**
> `R-11 | P2 | Wire seq_len→max_chars derivation and verifier→freshness-strategy selection, or delete from config | M-2 | 0.5 dd | grep shows every config key read by code, or keys removed from categories.yaml`

**Repo:** `O:\Data\Programming\Github\Dataset Harvester` · **HEAD:** `053c96b` (R-13, audited) · **tree:** DIRTY
**Verifier:** QAQC subagent (independent model family) — no source/test/probe edits; all scripts under `qa_qc/reports/R-11_iter2_*`.
**Scope of this pass:** re-check exactly the two iteration-1 blocking findings (**F1**, **F2**) + the full battery + regression sweep.

---

## 1. Verdict summary

**VERDICT: PASS** — both iteration-1 blocking findings are fully closed; the whole battery is green; scope is confined to the four declared surfaces; no assertion was weakened; no truthfulness violation remains.

| # | Iteration-1 finding | Status | Evidence |
|---|---|---|---|
| **F1** | A non-string config key made `validate_config` raise a raw `TypeError` (3 of 4 levels) and escape `run()` uncaught | **CLOSED** | `_unknown_keys_message` now joins `repr`'d keys (`:3928`). 12 key shapes × 4 levels → `ConfigError`, never `TypeError` (§4). The `run()`-level escape now surfaces `ConfigError` with **no** traceback leak (§4.6). |
| **F2** | "a verifier-less run leaves the table exactly at its import-time contents" was **false** when a category was removed from the config | **CLOSED** | `_apply_verifier_strategies` now does `FRESHNESS_STRATEGIES.clear()` + `.update(_FRESHNESS_STRATEGY_DEFAULTS)` before applying the config (`:1655-1656`). The seam sentence, the snapshot comment and the `run()` call-site comment are now **true** (verified, §5). |

Iteration-1 flags G1–G9 are **unchanged** and remain correct (§9); none of them is an acceptance miss for this task. Two non-blocking observations are added for the auditor (§9.2).

---

## 2. Standing battery — exact commands and raw output

### 2.1 `python -m pytest tests -q`

```
........................................................................ [ 15%]
........................................................................ [ 31%]
........................................................................ [ 46%]
........................................................................ [ 62%]
........................................................................ [ 78%]
........................................................................ [ 93%]
............................                                             [100%]
460 passed in 41.05s
```

Collection counts (independently re-measured):

```
$ python -m pytest tests/test_remediation_r11.py --collect-only -q
100 tests collected in 1.36s

$ python -m pytest <the 13 pre-existing files> --collect-only -q
360 tests collected in 1.23s
```

`360 + 100 = 460` ✔ — the coder's count is exact; **zero adaptations** to the 360 existing tests.
Full capture: `qa_qc/reports/R-11_iter2_battery_final.txt`.

### 2.2 `python -m pyflakes gemma_dataset_harvester.py tests qa_qc`

```
PYFLAKES_EXIT=0
```

Zero findings ✔ (module + all 14 test files + `qa_qc/`, including this verifier's own scripts — 4 findings my first draft of the scripts introduced were removed before this run).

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

**13 INFO / 0 BUG-CONFIRMED — byte-for-byte the same per-probe lines as the iteration-1 baseline (`R-11_iter1_probe_out.txt`). No probe flipped INFO → BUG-CONFIRMED. No regression.**
(`probe_findings.py` exits 1 by design — the exit code is *not* the signal.)

### 2.4 Byte-identity wall vs `053c96b`

```
$ git diff --stat 053c96b -- categories.yaml requirements.txt qa_qc/probe_findings.py \
    tests/test_harvester.py tests/test_remediation_r1.py ... r2 r3 r4 r5 r6 r7 r8 r9 r10 r12 r13
(empty)                                   ✔
$ git diff --name-status 053c96b
M	gemma_dataset_harvester.py
```

`categories.yaml`, `requirements.txt`, `qa_qc/probe_findings.py` and **all 13 pre-existing test files** are byte-identical to HEAD. No existing test was edited, weakened or deleted.

### 2.5 `git status --porcelain --untracked-files=all`

`M gemma_dataset_harvester.py` + `?? tests/test_remediation_r11.py` + this verifier's own `qa_qc/reports/R-11_iter1_*` / `R-11_iter2_*` evidence. **Exactly the two expected product paths.** ✔
(HEAD still `053c96b`; the scratch worktree this verifier created was removed and `git worktree prune` run.)

---

## 3. Acceptance-criteria audit (per criterion)

| # | Criterion (from the AUDIT_REPORT §6 row + the plan brief) | Verdict | Evidence |
|---|---|---|---|
| C1 | "grep shows every config key read by code, or keys removed from `categories.yaml`" | **PASS** (unchanged) | The `CONFIG_*` registries and the read-coverage pin are untouched by iter-2 (the 4 registry tests are byte-identical iter-1 tests — §6.3). The independent comment/string-excluded scan from iteration 1 still holds; iter-2 changed no read site. `categories.yaml` still byte-identical (no key removed — the wiring option was kept). |
| C2 | "`seq_len` derives `max_chars` (documented formula)" | **PASS** (unchanged) | `derive_max_chars` untouched by iter-2 (outside the 4 surfaces, §6.2). Shipped `seq_len: 256` → 1024; missing key → 1200 (re-measured, §9.1 G1). |
| C3 | "R-9's config validation must enforce the full schema — hard `ConfigError` at 4 levels with bounded messages" | **PASS — now true at all 4 levels for EVERY key type** (this was C3-with-F1 at iteration 1) | §4.1–§4.5: 12 key shapes × 4 levels all raise `gh.ConfigError`; the message names the key; every message is bounded; the single-bounded-line contract holds for embedded `\n`/`\r`/`\t`. |
| C4 | "`verifier` selects the R-7 strategy" | **PASS** (unchanged) | `VERIFIER_STRATEGIES` / the registry seam untouched by iter-2. `--revise` re-verified against the reset+wire table (§5.5). |
| C5 | The wiring is genuinely LIVE | **PASS** (unchanged) | No call site outside the 4 surfaces changed; the `run()` call site still precedes both mode loops (`:4319`). |
| C6 | Carried R-7: "adopt-or-explicitly-reject the per-call `set(DEPRECATED_SYMBOLS)` copy" | **PASS** (unchanged) | The rejection comment is untouched; the r7 suite is green (40 passed) and byte-identical. |
| C7 | Carried R-8/R-9: license module-constants vs config | **PASS** (unchanged) | License surfaces untouched by iter-2. |
| C8 | Unknown-key behaviour explicit | **PASS** | Strict policy retained and now robust to *any* key type. **Operator-facing note (non-blocking):** the offending key is now shown in `repr` form (`'seq_lent'`) while the allowed set is still shown bare (`allowed: modality, search_query, …`). Cosmetic inconsistency only; the key is still named unambiguously and a string key is now distinguishable from a same-looking non-string key. |

---

## 4. F1 — the non-string-key crash class: FIRSTHAND re-verification

Script: `qa_qc/reports/R-11_iter2_verify.py` → `qa_qc/reports/R-11_iter2_verify_out.txt` (**22 passed / 0 failed**).

### 4.1 The fix itself

`gemma_dataset_harvester.py:3915-3931`

```python
def _unknown_keys_message(where: str, extra: Iterable[Any], allowed: Iterable[str]) -> str:
    """
    ... Every key is stringified with repr BEFORE the sort and the join (iter-2,
    F1): PyYAML (YAML 1.1) turns plain operator typos into non-string
    keys (`no:` -> False, `1:` -> 1, `~:` -> None), and joining RAW
    keys crashed this very error path with a bare TypeError instead
    of the promised ConfigError. ...
    """
    listed = ", ".join(sorted((repr(k) for k in extra), key=repr))
```

This is **character-for-character the line QAQC prescribed in iteration 1** (`qa_qc/reports/R-11_iter1_qa.md` §F1, required change 1). The signature was widened to `Iterable[Any]` (honest — `extra` really can hold any YAML key type) and the docstring was rewritten to state the stringify step instead of the iteration-1 totality claim the code did not honour.

### 4.2 Exhaustive key shapes × all four validator levels

Shapes: `42` (int), `True`, `False`, `None`, `3.14` (float), `b"\x01\x02"` (bytes), `(1,2)` (tuple), `"42"`, `"True"`, `""`, `"K"*300`, `"a\nb"`.
Levels: top-level, `harvester`, `harvester.local_llm`, `categories.<cat>`.

```
[PASS] F1: every key shape x 4 levels -> ConfigError naming the key (no TypeError)
```

48 combinations; **zero** `TypeError`, zero `AttributeError`, zero silent acceptance. Every `ConfigError` message contains `repr(key)` (the 300-char key is deliberately truncated by the pre-existing 100-char cap and is asserted as *bounded + truncated* instead).

### 4.3 The real YAML loader (PyYAML 1.1) — reachability

```
[PASS] F1: YAML-level key shapes -> ConfigError (never TypeError)
     loader: bool key `no:`            -> [False]
     loader: int key `1:`              -> [1]
     loader: null key `~:`             -> [None]
     loader: multiline key             -> ['a\nb']
     loader: bool-ish key `on:`        -> [True]
     loader-rejected (unreachable at the validator):
        complex key `? [1,2]`  -> loader rejects the document (ConstructorError: found unhashable key)
        binary key `!!binary`  -> loader rejects the document (ParserError)
```

**Answer to the task's explicit question — "does the loader even produce it?"** — **No.** PyYAML's `safe_load` refuses a *sequence* key outright ("found unhashable key"), so a tuple/list key **cannot** reach the validator through a YAML file. The tuple-key shape was nevertheless exercised directly through the Python API (§4.2) and yields a `ConfigError`. The `!!binary` key form is likewise rejected by the loader; the bytes key was exercised through the API and yields a `ConfigError`. **No gap.**

### 4.4 Colliding reprs are listed distinctly

```
[PASS] F1: colliding key reprs are listed DISTINCTLY (42 vs '42' vs True vs False)
       ::   - unknown top-level key(s): '42', 42, False, True (allowed: categories, harvester)
[PASS] F1: int key 42 and string key '42' are distinguishable in the message
```

The repr form is what makes `42` and `'42'` distinguishable — a genuine improvement over the iteration-1 unquoted form (which would have rendered both as `42`).

### 4.5 Bounded-message discipline

```
[PASS] F1: 5000-char VALUE bounded to a 100-char repr + marker        :: len=213
[PASS] F1: 300-char KEY bounded (key repr goes through the same cap)  :: len=212
[PASS] F1: 40 unknown keys at one level -> ONE bounded violation
      (key list truncated by the 100-char cap)                         :: len=212 bullets=1
[PASS] F1: 40 category-level violations -> 30-item cap + suppression count
      :: len=3163 bullets=31  suppression_line=['  - (+10 more violations suppressed; fix the listed ones and re-run)']
```

Both the **key** repr and the **value** repr are bounded; the 30-item cap and the suppression count still work; the message never balloons.

### 4.6 The `run()`-level escape (real YAML file, hermetic doubles)

```
[PASS] F1: run() with a YAML-1.1 bool key -> ConfigError (no raw TypeError)
       :: invalid categories.yaml structure:
          - unknown top-level key(s): False (allowed: categories, harvester)
[PASS] F1: run() with a pathological CATEGORY key -> ConfigError
       :: invalid categories.yaml structure:
          - unknown 'categories.python' key(s): 'a\nb' (allowed: modality, search_query, seq_len, verifier)
[PASS] F1: the config failure precedes any state-DB / manifest work :: db_exists=False
```

`run()` raises `gh.ConfigError` — **no bare traceback**, no `TypeError`, and the failure happens **before** any state-DB file, Hub client or manifest is created (the R-9 ordering contract is intact).

### 4.7 The "single bounded line" contract

```
[PASS] embedded-newline-str      -> "  - unknown top-level key(s): 'a\nb' (allowed: ...)"      (one physical line)
[PASS] embedded-newline+bullets  -> "  - unknown top-level key(s): 'x\n  - fake violation\n' (allowed: ...)"
[PASS] embedded-cr               -> "  - unknown top-level key(s): 'a\rb' (allowed: ...)"
[PASS] embedded-tab              -> "  - unknown top-level key(s): 'a\tb' (allowed: ...)"
```

`repr()` escapes the control characters, so **no newline/CR injection** into the bulleted error list is possible — the bullet stays one physical line in every case.

### 4.8 F1 — pre-R-11 comparison (the coder's claim, verified)

Running the 13 new F1 tests against the **base** module (`053c96b`):

```
FAILED ...test_non_string_top_level_key_is_a_config_error_not_a_crash[42]
FAILED ...test_non_string_top_level_key_is_a_config_error_not_a_crash[False]
FAILED ...test_non_string_top_level_key_is_a_config_error_not_a_crash[None]
   ... (12 parametrized cases)
FAILED tests/test_remediation_r11.py::test_run_with_a_non_string_key_raises_config_error_not_a_crash
13 failed, 74 deselected
E   Failed: DID NOT RAISE ConfigError
```

All 13 fail at the base with **"DID NOT RAISE"** — the base silently *tolerated* the key and the run completed (the captured stdout shows a completed harvest and a written manifest). The coder's "pre-R-11 silent tolerance" claim is **confirmed**. R-11 therefore converts an *ignored* key into a *loud, correctly-typed* error — it does not introduce a new crash class.

---

## 5. F2 — the strategy-table hygiene guarantee: FIRSTHAND re-verification

### 5.1 The fix (option (a))

`gemma_dataset_harvester.py:1652-1659`

```python
    # Reset BEFORE the config's overrides (iter-2, F2): the invariant
    # is about the whole table, so categories absent from this config
    # cannot keep entries a previous run's config wrote.
    FRESHNESS_STRATEGIES.clear()
    FRESHNESS_STRATEGIES.update(_FRESHNESS_STRATEGY_DEFAULTS)
    for cat, cat_cfg in categories.items():
        if "verifier" in cat_cfg:
            FRESHNESS_STRATEGIES[cat] = VERIFIER_STRATEGIES[cat_cfg["verifier"]]
```

The dead `elif`/`else` pop/restore branches are **removed** — they are provably redundant once the reset runs (an absent-verifier category is already at its import-time default, or has no entry at all).

### 5.2 Unit-level matrix (baseline = a **fresh-process** import-time snapshot)

```
     fresh-process import-time snapshot: {"python": "python_ast", "power_systems": "python_ast", "java": "java_external"}
[PASS] F2: reset-first table hygiene matrix (removed / restored / reordered / snapshot)
[PASS] F2: the import-time snapshot constant is never mutated by an apply
```

The matrix covers: a verifier-less apply; a **removed** category (non-default → no entry; default-table → back to its import-time value); a **re-added** category; an **overridden-then-restored** default-table category; **same keys, same values, same order** (`list(...) == list(...)`); and the immutability of `_FRESHNESS_STRATEGY_DEFAULTS` itself.

> **Why a fresh-process baseline?** My iteration-1 script captured `fresh_import` *mid-process*, after earlier sections had already wired the table — the baseline was polluted, which is why three of its checks still report FAIL today (§8.2). The baseline here is read from a separate interpreter, so it cannot be polluted. This is a **verifier-artifact correction**, not a product change.

### 5.3 The same matrix through the real `run()` path

```
[PASS] F2: run()-level sequence matrix (wired / verifier-less / removed / renamed / added)
```

Sequence exercised: config A wires `physics`+`java` → config B omits both → config C renames `physics`→`chem` → config D adds `chem` → config B again. After every step the table equals exactly `snapshot ± the config's own overrides`.

### 5.4 Interleaved configurations in one process

```
[PASS] F2: interleaved A/B configs never leak a strategy into each other
```

Config A overrides `power_systems` (a default-table category) to a **non-default** strategy; config B overrides `python`. Three alternating rounds: after A, `python` is back at its import-time default; after B, `power_systems` is back at its import-time default. **No cross-run leakage.**

### 5.5 The `check_freshness` lookup path after a reset

```
[PASS] F2: check_freshness(.get(cat,'passthrough')) is the documented default after a reset
     lookup path: passthrough
```

`gemma_dataset_harvester.py:1670` — `strategy = FRESHNESS_STRATEGIES.get(category, "passthrough")`. A category that is not in the table (either never wired, or wired and then unwired) resolves to **passthrough** — `(True, [])`, no `KeyError`, no exception. A default-table category's strategy is still live (`python` still quarantines an `np.bool` body).

### 5.6 `--revise` uses the same wired table

```
[PASS] F2: --revise uses the same reset+wire table as the harvest path
     revise exit code: 0  table: {'python': 'python_ast', 'power_systems': 'python_ast', 'java': 'java_external'}
```

### 5.7 The `run()`-level two-call repro of the iteration-1 shape

The coder's own new test `test_run_with_category_removed_from_config_drops_its_stale_strategy` reproduces **exactly** the iteration-1 QAQC shape (two calls, the second config omitting the wired category) and passes.

### 5.8 Truthfulness audit of every changed sentence

| Location | Claim | Verdict |
|---|---|---|
| seam comment `:1553-1555` | "the import-time contents are the defaults for categories whose config carries no verifier, and **a verifier-less run leaves the table exactly at those contents**" | **TRUE** — verified (§5.2/§5.3): a verifier-less run leaves the table byte-equal to the import-time snapshot, same keys/values/order. *This is the sentence that was FALSE at iteration 1.* |
| snapshot comment `:1578-1585` | describes the reset-first design and why iteration 1's pop/restore could not hold the invariant | **TRUE** — matches the code and the history. |
| `_apply_verifier_strategies` docstring `:1625-1644` | "After a verifier-less run the table is **byte-equal to the import-time snapshot — same keys, values and order**" | **TRUE** — verified byte-wise including order. |
| same docstring | "Single-process safe: `run()` is the only writer…" | **TRUE** — `run()` (`:4319`) is the only call site of `_apply_verifier_strategies` in the module. |
| `run()` call-site comment `:4309-4318` | "…can never inherit a stale strategy from the previous run's config, **not even for a category the new config removed**" | **TRUE** — verified (§5.3/§5.4). |
| `_unknown_keys_message` docstring `:3916-3927` | the stringify step, the YAML-1.1 reachability, the totality of the sort, the single-line property | **TRUE** — each clause independently re-verified (§4.2–§4.7). The iteration-1 docstring's totality claim (which the code did not honour) is gone. |
| signature `extra: Iterable[Any]` | honesty about the accepted key types | **TRUE** — `extra` really can hold any YAML key type; `allowed` really is `Iterable[str]` (the `CONFIG_*` registries). |

**No new truthfulness violation; the two iteration-1 truthfulness violations are repaired.**

---

## 6. Scope check — the iteration-1 → iteration-2 delta, hunk by hunk

The iteration-1 module was **reconstructed byte-exactly** from `053c96b` + `qa_qc/reports/R-11_iter1_module_u0.diff` (`qa_qc/reports/R-11_iter2_recon.py` → `R-11_iter2_iter1_module.py.txt`; the artifact had to be decoded from a PowerShell console-encoding round-trip first). The reconstruction is verified: the iteration-1 defect sites are present, the join line lands at **:3907** exactly as in the coder's own captured traceback, and the module compiles.

Delta computed with `qa_qc/reports/R-11_iter2_scope.py` (difflib with pure line-moves cancelled) → **9 semantic blocks, 71 changed lines, zero noise**:

| # | Surface | Change | Claimed? |
|---|---|---|---|
| 1 | `_FRESHNESS_STRATEGY_DEFAULTS` snapshot comment (`:1578`) | rewritten to describe the reset-first design | ✔ claimed |
| 2 | `_apply_verifier_strategies` docstring | "The table is first RESET to the import-time snapshot …" inserted | ✔ claimed |
| 3 | `_apply_verifier_strategies` docstring | the iteration-1 "absent → restore/pop" paragraph replaced by the reset semantics | ✔ claimed |
| 4 | `_apply_verifier_strategies` body | `FRESHNESS_STRATEGIES.clear()` + `.update(_FRESHNESS_STRATEGY_DEFAULTS)` inserted | ✔ claimed |
| 5 | `_apply_verifier_strategies` body | the dead `elif cat in _FRESHNESS_STRATEGY_DEFAULTS: …` / `else: … pop(cat, None)` branches **removed** | ✔ claimed |
| 6 | `_unknown_keys_message` signature | `extra: Iterable[str]` → `extra: Iterable[Any]` | ✔ claimed |
| 7 | `_unknown_keys_message` docstring | rewritten (the stringify step, the YAML-1.1 reachability, the single-line property) | ✔ claimed |
| 8 | `_unknown_keys_message` body | `listed = ", ".join(sorted(extra, key=repr))` → `listed = ", ".join(sorted((repr(k) for k in extra), key=repr))` | ✔ claimed |
| 9 | `run()` call-site comment (`:4309`) | rewritten to describe the reset and the removed-category case | ✔ claimed |

```
CLAIM SURFACE COVERAGE
  [OK] S1 signature Iterable[Any]
  [OK] S3 join fix (repr'd keys)
  [OK] S6 reset code
  [OK] S7 dead branches removed
  [OK] S4/S5/S8 comment+docstring rewrites
  [OK] S2 docstring states the stringify step
```

**Every one of the 9 blocks lies inside the four declared surfaces** (`_unknown_keys_message`; `_apply_verifier_strategies` + its two comments; the `run()` call-site comment). **No unclaimed change.** The diff against HEAD is still 28 `-U0` hunks (identical count to iteration 1) — the iteration-2 work is *inside* the iteration-1 hunks, not new ones.

---

## 7. The four own-file edits (`match=` pattern re-format) — RATIFICATION

### 7.1 What changed and why it was unavoidable

The F1 fix changes the offending-key rendering from `seq_lent` to `'seq_lent'`. The four iteration-1 tests pinned the **unquoted** form, so **their old patterns cannot match the new message** — the re-format was *forced*, not optional. The coder also added an inline format-note comment to each.

Current text (`tests/test_remediation_r11.py`):

```python
673:    with pytest.raises(gh.ConfigError, match=r"unknown 'categories\.python' key\(s\): 'seq_lent'"):
687:    with pytest.raises(gh.ConfigError, match="unknown 'harvester' key\\(s\\): 'topk'") as excinfo:
689:    assert "top_k" in str(excinfo.value)  # allowed set listed
694:    with pytest.raises(gh.ConfigError, match="unknown top-level key\\(s\\): 'notes'"):
704:    with pytest.raises(gh.ConfigError, match="unknown 'harvester.local_llm' key\\(s\\): 'modell'"):
```

### 7.2 The iteration-1 test text is unrecoverable — so the ratification is done by **mutation**

The r11 test file is untracked and its `.pyc` was regenerated by iteration 2, so the iteration-1 bytes are gone. Instead of guessing, I measured what each test **actually pins**, by mutating the module and observing which tests react (`qa_qc/reports/R-11_iter2_mutate.py` → `R-11_iter2_mutate_out.txt`):

| mutation | 4 format tests | 5 F1 groups | 3 F2 tests |
|---|---|---|---|
| **MU1** join the **raw** keys (the iteration-1 defect) | **4/4 REACT** | – | – |
| **MU2** omit the offending key from the message | **4/4 REACT** | **5/5 REACT** (17 cases) | – |
| **MU3** omit the **allowed set** from the message | **1/4 REACT** (`test_unknown_harvester_key_rejected`) | **2/5 REACT** (`…top_level_key…`, `…harvester_key…`) | – |
| **MU4** stringify with `str()` instead of `repr()` | **4/4 REACT** | 0/5 react (correct: `str()==repr()` for int/bool/None) | – |
| **MU5** raise a plain `Exception` instead of `ConfigError` | **4/4 REACT** | **5/5 REACT** (17 cases) | – |
| **MU6** drop the table reset | – | – | **3/3 REACT** |
| **MU7** reset without `clear()` (stale removed-category entries survive) | – | – | **3/3 REACT** |

**Conclusions, answering the three questions asked of the edits directly:**

* **(i) Does the offending key still appear?** **YES, and strictly tighter than before.** MU2 (key omitted) is caught by all four; MU1 (raw, unquoted rendering) is caught by all four; MU4 (`str()` instead of `repr()`) is caught by all four. The new patterns pin the key **in repr form**, which is strictly more information than the old unquoted pattern.
* **(ii) Does the allowed set still appear?** **Partially — 1 of the 4** (`test_unknown_harvester_key_rejected`, via its separate `assert "top_k" in str(excinfo.value)`). The other three never asserted it. **This asymmetry is pre-existing, not introduced by iteration 2**: the coder's edit was confined to the `match=` pattern, and the surviving `assert "top_k" in …` line is untouched. Independently of the test file, the allowed set **is** present in every message (my §4.2–§4.5 probes read it in all four levels). → *Observation for the auditor, not a blocker:* a cheap strengthening would be to add `assert "allowed:" in str(excinfo.value)` to the other three.
* **(iii) Is the `ConfigError` type still pinned?** **YES** — MU5 is caught by all four (and by all five F1 groups).

### 7.3 Independent confirmation that **exactly** four iteration-1 test bodies were edited

`qa_qc/reports/R-11_iter2_testids.py` reconstructs the expected iteration-2 test-ID set from my iteration-1 artifact `R-11_iter1_pre_r11_results.txt` (71 IDs) plus the 13 registry parametrisations that iteration 1 added (84 total), and compares it with the current collection:

```
census ids                 : 71
expected iteration-1 set   : 84
actual iteration-2 set     : 100

[PASS] every iteration-1 test ID still exists (none renamed / deleted)
[PASS] the ADDITIONS are exactly the 16 declared new tests
[PASS] the iteration-1 test bodies that were EDITED are exactly the 4 declared
       failed-on-iteration-1 but present now:
         test_unknown_category_key_rejected
         test_unknown_harvester_key_rejected
         test_unknown_local_llm_key_rejected
         test_unknown_top_level_key_rejected
F1 additions: 13 (expect 13) ; F2 additions: 3 (expect 3)
[PASS] 13 F1 + 3 F2 = 16 new tests
TOTAL: 100 = 84 (iteration-1) + 16 (new)
```

* **No iteration-1 test was renamed or deleted** (all 84 IDs still present).
* The additions are **exactly** the 13 F1 + 3 F2 tests the coder declared.
* Exactly **four** iteration-1 test bodies differ from iteration 1 — and they are **exactly the four the coder declared**. (Identification is independent of the coder's word: a test body that changed in the *strengthening* direction fails against the reconstructed iteration-1 module; a body changed only in the *weakening* direction would still pass — so this check bounds the set of *edited* bodies to those four, and §7.2's mutation matrix bounds what each of them pins.)

### 7.4 Verdict on the ratification request

**RATIFIED.** The four `match=` edits are **mandatory adaptations** (the old patterns provably cannot match the new, repr-formatted message), they are **strictly tighter** on the properties the task named (the offending key, its repr form, the scope, and the exception type), and **no assertion was deleted or loosened**. The one uneven spot — the allowed set asserted in only 1 of the 4 — is pre-existing and is recorded as an observation (§9.2).

---

## 8. Falsification, reconciliation and regression sweep

### 8.1 Falsification of the iteration-2 test file against the reconstructed **iteration-1** module

`qa_qc/reports/R-11_iter2_falsify.py` → `R-11_iter2_falsify_out.txt`. Scratch tree = reconstructed iteration-1 module + the **current** iteration-2 test file + a copy of `categories.yaml`:

```
20 failed, 80 passed in 2.12s
```

**The 20 reconciled exactly:**

| group | count | failure reason on the iteration-1 tree |
|---|---|---|
| F1 non-string keys (4 levels × {42, False, None}) | 12 | `TypeError: sequence item 0: expected str instance, … found` at `gemma_dataset_harvester.py:3907` (the raw join) |
| F1 `run()`-level escape | 1 | the same raw `TypeError` escaping `run()` |
| F2 removed-category / snapshot / run-level | 3 | `AssertionError` — the stale `physics` entry survives / the table is not the snapshot |
| the 4 re-formatted unknown-key tests | 4 | `AssertionError: Regex pattern did not match` — `Expected regex: "unknown top-level key\(s\): 'notes'"` vs `Actual message: "… unknown top-level key(s): notes (allowed: categories, harvester)"` |
| **total** | **20** | |

And the **80 that pass** are exactly the 84 iteration-1 tests **minus** the 4 re-formatted ones — i.e. the other 80 iteration-1 test bodies are **unchanged** (they still pass against the iteration-1 module).

The coder's own falsification artifact (`R-11_iter2_prefix_falsification.txt`) reports the **same 20 failures with the same reasons**, including the four `Regex pattern did not match` cases — **the coder's arithmetic and evidence reconcile with mine exactly.**

### 8.2 Re-running my iteration-1 adversarial suites against the new tree

| script | iteration-1 baseline | iteration-2 rerun |
|---|---|---|
| `R-11_iter1_verify.py` | **51 PASS / 6 FAIL** | **53 PASS / 4 FAIL** |
| `R-11_iter1_verify2.py` | 25 PASS / 0 FAIL | **25 PASS / 0 FAIL** |
| `R-11_iter1_verify3.py` | 5 PASS / 0 FAIL | **5 PASS / 0 FAIL** |

**Net: +2 PASS, −2 FAIL.** The two newly-passing checks are exactly the two F1 crash-class probes.

The 4 residual FAILs are **identical** to the iteration-1 baseline and are **verifier-artifact limitations, not product regressions**:

| residual check | why it still reports FAIL | verdict |
|---|---|---|
| `verifier-less run leaves the table byte-equal to the import-time default` | my iteration-1 script captured `fresh_import` **mid-process**, after an earlier section had already wired `python → passthrough`; the baseline is therefore polluted. The **actual** table is now the true import-time contents. | artifact — re-proved correctly with a fresh-process baseline in §5.2 |
| `no cross-run strategy leakage` | same polluted baseline | artifact — §5.4 |
| `fresh-import table equals the post-run table (byte-equal)` | same polluted baseline | artifact — §5.2 |
| `rows_scanned still counted under the tightened budget` | my iteration-1 probe read the signal from the **category summary**; the R-12 signal lives on the **state row's `schema_json`**. Documented and corrected in iteration 1; the corrected probe lives in `verify2.py` (25/25 PASS). | pre-existing artifact, unchanged from iteration 1 |

**Positive signal inside the residual FAIL lines** (the iteration-1 script's own output): the iteration-1 detail showed the stale entry — `{'python': 'python_ast', …, 'physics': 'passthrough'}` — while the iteration-2 detail shows **no `physics` entry at all**. The F2 fix is visible in the old script's own output.

### 8.3 No probe flip, no fence-suite adaptation

* Probes: 13 INFO / 0 BUG-CONFIRMED, per-probe lines byte-identical to the iteration-1 baseline (§2.3). **No regression.**
* All 13 pre-existing test files: **byte-identical** to `053c96b` (§2.4). **No adaptation, no weakening, no deletion.**
* The r7 suite (which pins the **import-time** strategy table) is green: **40 passed**. The r11 file additionally carries an `autouse` fixture (`tests/test_remediation_r11.py:119-128`) that restores `FRESHNESS_STRATEGIES` after **every** test in the file, so r11 can never leak its wiring into a later suite — verified by running `r11` **before** `r7` in one process: **140 passed**.

---

## 9. Flags for the auditor

### 9.1 G1–G9 carry-forward status (all **unchanged**, none is an acceptance miss)

| flag | status | re-measurement |
|---|---|---|
| **G1** — the 1200 → 1024 budget change is not surfaced to the operator | **STILL ACCURATE** | Shipped `seq_len: 256` → effective budget **1024** for all 7 categories (missing key → 1200). The module docstring `:95-96` still says *"a missing key keeps the pre-R-11 universal 1200 … so pre-R-11 configs harvest identically"* — **false for the shipped config**, which is a pre-R-11 config carrying `seq_len: 256`. Untouched by iteration 2. |
| **G2** — the verifier dispatch is behaviour-neutral for the shipped config | **STILL ACCURATE** | Shipped verifiers → `power_systems`/`python` → `python_ast` (the pre-existing default), `java` → `java_external` (the pre-existing default), the four science categories → passthrough (the pre-existing `.get(cat,"passthrough")` default). **No freshness-behaviour change ships; only the budget changed.** |
| **G3** — the "live read" pin is a **source-substring scan** and is methodologically weak | **STILL ACCURATE** | `tests/test_remediation_r11.py:869-880` still use `assert any(p in _MODULE_SOURCE for p in patterns)` — a comment or a validator-only read would satisfy it. The underlying claim is nonetheless true (proved independently by the comment/string-excluded scan). → **R-15/R-16 material** (recommend an AST scan that excludes comments and `validate_config`). |
| **G4** — operator-risk disclosure for `--revise` under passthrough | **STILL ACCURATE** | The passthrough gate is a no-op for harvest *and* revise; no operator-visible signal. Unchanged by iteration 2. |
| **G5** — module-global mutation under threading | **STILL ACCURATE, slightly reduced** | `run()` still mutates the process-global `FRESHNESS_STRATEGIES`. The reset makes each run *deterministic* (it always starts from the snapshot), but the `clear()`/`update()`/`write` sequence is still not thread-safe: two concurrent runs can interleave. → **R-14 material** (the pool design must own this). |
| **G6** — `normalize_row`'s default is now a call, not a literal | **STILL ACCURATE** | `max_chars: int = derive_max_chars(DEFAULT_SEQ_LEN)` — numerically identical to 1200. Informational only. |
| **G7** — the strict unknown-key policy is a compatibility break | **STILL ACCURATE** | Any pre-existing operator config with an extra key now aborts the run. Authorized by the binding acceptance set; the auditor may still want a warn-and-continue mode. |
| **G8** — `tests/test_remediation_r9.py:12-13` prose is stale ("dead keys seq_len/verifier tolerated (R-11 owns them)") | **STILL ACCURATE** | The file is byte-fenced by this task; the tidy belongs to R-15/R-16. Correctly not touched. |
| **G9** — the license "no duplication" half is a mirror, not a deletion | **STILL ACCURATE** | `categories.yaml` still repeats the 12 `DEFAULT_LICENSE_ALLOWLIST` patterns literally; de-duplication is "module constant is the default + yaml mirror pinned equal by a test". |

### 9.2 New observations from this pass (non-blocking)

* **A1 — the adjacent surface the coder recorded (`run()`'s `', '.join(categories)` on a non-string category NAME) is PRE-EXISTING, not an R-11 regression.** The validator does not type-check a category *name*; with `categories: {42: {...}}` the validator accepts it, and `run(["--category", "nope"])` raises `TypeError: sequence item 0: expected str instance, int found` at `gemma_dataset_harvester.py:4305`. I ran the **same config against the base module and the current module** (`qa_qc/reports/R-11_iter2_basecmp.py`):
  ```
  BASE 053c96b:  {"validate": "ACCEPTED", "run_unknown_cat": "TypeError: sequence item 0: expected str instance, int found"}
  CURRENT:        {"validate": "ACCEPTED", "run_unknown_cat": "TypeError: sequence item 0: expected str instance, int found"}
  IDENTICAL OUTCOME (base == current)? True
  ```
  The offending line (`f" (available: {', '.join(categories)})"`) is **byte-identical at `053c96b`** (base line 3973). **Judgement: NOT acceptance-relevant under the F1 class** — F1's class is "the *validator's own error path* must not crash"; this is `run()`'s `--category` resolution path, it predates R-11, and R-11 neither introduced nor widened it. → **backlog item** (a category-name type check in `validate_config` would close it for free).
* **A2 — the allowed-set assertion is uneven across the four re-formatted tests** (1 of 4). Pre-existing; the allowed set is present in every message. Cheap strengthening opportunity; not a weakening. (§7.2.)
* **A3 — cosmetic:** the offending key is now shown quoted (`'seq_lent'`) while the allowed set is shown bare (`allowed: modality, …`). Intentional and unambiguous, but the mixed convention is slightly noisy for an operator reading the message.
* **A4 — operator note:** with 40 unknown keys at one level the message lists only the first ~100 characters of the key list (the pre-existing bounded-message policy, unchanged by iteration 2) and the operator must fix-and-re-run to see the rest. The message does say `...[truncated]`.

---

## 10. Spot-check quality — root cause vs probe-shaped fix

* **Root cause addressed, not probe-shaped.** The F1 fix is a *general* type-safety rule ("stringify every key with `repr` before joining"), not a special case for `42`/`False`/`None`; it holds for every YAML key type, including ones the loader can never produce (tuple, bytes). The F2 fix is a *general* invariant ("the table is reset to its import-time snapshot before the config is applied"), not a special case for the QAQC repro shape. Neither fix special-cases a probe input.
* **No swallowed exceptions.** The only `except` clauses in the iteration-2 delta are **none** — the delta adds no `try`/`except` at all. The new code raises (`ConfigError`); nothing is silenced.
* **Public behaviour changes are deliberate, declared and documented:** the unknown-key message now renders the key in `repr` form; the strategy table is now reset at the start of every run. Both are recorded in the module (docstring + comments) and in the coder's report. The `run()` docstring, the seam comment, the snapshot comment and the `_apply_verifier_strategies` docstring were all updated to match — and I verified each sentence is now **true** (§5.8).
* **No weakened or deleted assertions** (§7.3): all 84 iteration-1 test IDs still exist; exactly 4 bodies changed, all strictly tighter; the 16 new tests are additive; the 13 pre-existing test files are byte-identical.
* **The one soft spot carried forward** is G3 (the grep-acceptance pin is a substring scan) — unchanged and already routed to R-15/R-16.
* **Global-state hygiene is good:** the r11 test file restores `FRESHNESS_STRATEGIES` after every test (`autouse` fixture), so the new wiring tests cannot leak into other suites.

---

## 11. Artefacts produced by this verification (all under `qa_qc/reports/`)

| file | content |
|---|---|
| `R-11_iter2_qa.md` | this report |
| `R-11_iter2_battery_final.txt` | the full battery (pytest / pyflakes / probes / byte-identity) |
| `R-11_iter2_verify.py` / `_out.txt` | the 22-check F1+F2 adversarial suite (key shapes × 4 levels, YAML reachability, colliding reprs, caps, single-line contract, `run()`-level escape, the F2 matrices, `check_freshness` lookup, `--revise`, the adjacent surface) |
| `R-11_iter2_recon.py` / `R-11_iter2_iter1_module.py.txt` | byte-exact reconstruction of the iteration-1 module (from the base blob + the iteration-1 `-U0` diff, repaired for the artifact's console-encoding round-trip) |
| `R-11_iter2_scope.py` / `_out.txt` | the iteration-1 → iteration-2 semantic delta (9 blocks) and the claim-surface coverage check |
| `R-11_iter2_falsify.py` / `_out.txt` | falsification of the iteration-2 test file against the reconstructed iteration-1 module (20 F / 80 P) |
| `R-11_iter2_four_format_out.txt` | the full tracebacks of the four re-formatted tests against the iteration-1 tree (`Regex pattern did not match`) |
| `R-11_iter2_mutate.py` / `_out.txt` | the 7-mutation matrix (MU1–MU7) proving what each test group actually pins |
| `R-11_iter2_testids.py` / `_out.txt` | the test-ID identity check (84 iteration-1 IDs intact, 16 additions exactly as declared, exactly 4 bodies edited) |
| `R-11_iter2_basecmp.py` / `_out.txt` | base-vs-current comparison of the adjacent non-string-category-name surface |
| `R-11_iter2_base_f1_out.txt` | the 13 F1 tests against the base module → 13 × "DID NOT RAISE" (pre-R-11 silent tolerance) |
| `R-11_iter2_regress_R-11_iter1_verify*.txt` | my iteration-1 adversarial suites re-run against the iteration-2 tree |
| `R-11_iter2_qaqc_probe_out.txt` | the probe run (13 INFO / 0 BUG-CONFIRMED) |

Scratch trees used (outside the repository, removed after use):
`C:\Users\jmc53\AppData\Local\Temp\opencode\R11_iter2_falsify` (iteration-1 module + iteration-2 tests),
`R11_iter2_mut\*` (the 7 mutation trees), `R11_iter2_basecmp\{base,current}`,
`R11_iter2_basef1` (base module + iteration-2 tests), `R11_iter2_wt` (a `git worktree` that was removed and pruned).
**No source, test, probe or `categories.yaml` file was modified by this verification.** HEAD is still `053c96b`; the only product-path changes in the tree are `M gemma_dataset_harvester.py` and `?? tests/test_remediation_r11.py`.

---

VERDICT: PASS
