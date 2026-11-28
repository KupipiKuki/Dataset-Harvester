# R-14 — QAQC verification (iteration 2, scoped re-verification of F1/F2)

**Task (AUDIT_REPORT.md §6, verbatim):**
> R-14 | **P2** | Parallel discovery/schema-mapping with `ThreadPoolExecutor` (configurable workers, per-call timeout) | Opt-5 | 1 dd | Full 7-category run wall-clock reduced ≥ 3× against serial baseline with identical outputs (byte-diff modulo ordering)

**Verifier:** QAQC (minimax-m3.1-flash) — independent of the coder (glm-5.3).
**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**State at verification start:** HEAD `2ce1cf44f5c784bcec4e290776d8ef4d61d65ec0` (R-15), tree DIRTY — `M gemma_dataset_harvester.py`, `?? tests/test_remediation_r14.py`.
**Scope of this iteration:** re-verify only the two iter-1 FAILURES (F1 vacuous freshness pin, F2 timeout-boundedness overclaim) plus the standing battery / scope / regression gates.
**Verdict:** **PASS** — both iter-1 failures are genuinely closed, the module is provably behaviour-identical to iter-1 (AST-identical with docstrings stripped), the whole battery is green in both worlds, and no scope creep occurred. Five items are carried to the auditor as non-blocking flags.

---

## 0. Summary

| # | Class | Item | Verdict |
|---|-------|------|---------|
| **F1** | iter-1 FAIL | vacuous freshness thread-pin (M3 undetected) | **RESOLVED** — pin is now load-bearing; M3/M3b/M3c all DETECTED by my own harness; the coder's "note 1" honesty claim is **accurate** |
| **F2** | iter-1 FAIL | timeout-boundedness overclaim ("2 × timeout", "completes by construction") | **RESOLVED** — all 8 inventoried sites read; every surviving claim is true; no overclaim phrase survives outside the explicit historical-correction note |
| BEH | gate 3 | behaviour change beyond prose | **NONE** — `ast.dump(docstrings stripped)` byte-identical (sha1 `d88e6c04…` both); exactly 2 docstrings changed; 0 CODE-token deltas |
| BAT | gate 4 | full battery | **GREEN** — 579+1 / 580 / pyflakes 0 / probes 13×INFO 0/13 both worlds / coverage 1508-12-99 % / EOL clean / falsify 20F-2P |
| SCP | gate 6 | scope | **CLEAN** — only the 2 expected surfaces; 21/23 frozen paths byte-identical, 2 are pre-existing CRLF copies (FL-11, unchanged) |
| FL-1…FL-11 | flags | carried forward | unchanged — re-verified FL-1, FL-2, FL-3, FL-5, FL-11 below |
| NEW-F1 | flag | staging-pin deferral (accepted per my own iter-1 wording) | for auditor |
| NEW-F2 | flag | argparse `--timeout` help text wording | for auditor |
| NEW-F3 | flag | note-1 redundancy finding (outcome pins are a guard, not a second M3 detector) | for auditor |
| NEW-F4 | flag | residual hole: a worker that bypasses `check_freshness` via `FRESHNESS_STRATEGY_REGISTRY` directly is not detected | for auditor |
| NEW-F5 | flag | `run()` docstring timeout sentence is terser than the other corrected sites | for auditor |

---

## 1. Mandatory battery — all independently re-run

### 1.1 Full suite — default world
```
$ python -m pytest tests -v
579 passed, 1 skipped in 47.28s          (exit 0)
```
artifact `qa_qc/reports/R-14_iter2_pytest_default.txt` — matches the coder's 579+1 claim.

### 1.2 Full suite — external-auditor importable (stub world)
```
$ $env:PYTHONPATH="C:\Users\jmc53\AppData\Local\Temp\opencode\r15_stub_site"; python -m pytest tests -v
580 passed in 46.27s                    (exit 0)
```
artifact `R-14_iter2_pytest_stub.txt` — matches the 580 claim.

### 1.3 pyflakes
```
$ python -m pyflakes gemma_dataset_harvester.py tests      -> (no output)
$ python -m pyflakes gemma_dataset_harvester.py             -> (no output)
```
Zero findings in both.

### 1.4 Probes — both worlds, per-line
```
$ python qa_qc/probe_findings.py                  # default
$ $env:PYTHONPATH=<stub>; python qa_qc/probe_findings.py   # stub
... 13 x [INFO] ...
PROBES COMPLETE: 0/13 suspected defects confirmed.
```
artifacts `R-14_iter2_probe_default.txt`, `R-14_iter2_probe_stub.txt`. **No probe is mapped to R-14** (mapping unchanged: P1a/P1b/P1c/P4/P6→R-1/R-3/R-2, P2a/P2b→R-10, P3→R-7, P5→R-5, P8→R-4). All 13 print INFO in both worlds; the two outputs are byte-identical → **no probe flipped, no regression**.

### 1.5 Coverage
```
$ python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q   # 579 passed, 1 skipped
$ python -m coverage report -m
gemma_dataset_harvester.py    1508     12    99%   183-184, 193-194, 205-206, 211-212, 2444, 2482, 5020, 5024
TOTAL                         1508     12    99%
```
artifact `R-14_iter2_coverage_report.txt`. Stmt count **unchanged at 1508** (prose adds no statements), Miss still 12, Cover still 99 % — exactly as claimed. The *missing-line numbers* shift (177→183, …) purely because prose lines were added above them. `.coverage` **deleted** afterwards (verified `Test-Path .coverage → False`).

### 1.6 EOL / blob-hash / byte-identity wall
artifact `qa_qc/reports/R-14_iter2_byte_wall_out.txt`

| file | worktree bytes | CR | LF | `git hash-object` == sha1(LF blob) |
|---|---|---|---|---|
| `gemma_dataset_harvester.py` | 244 771 | **0** | 5 024 | **True** (`7330fa41…`) |
| `tests/test_remediation_r14.py` | 54 720 | **0** | 1 201 | **True** (`44f7d912…`) |

Frozen paths — **21 of 23 byte-identical to HEAD** (`identical_to_HEAD=True`, `git says modified=False`): the 15 tracked test files, `tests/conftest.py`, `categories.yaml`, `requirements.txt`, `README.md`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md`.

The 2 exceptions are **pre-existing CRLF worktree copies**, not task artefacts:
* `qa_qc/probe_findings.py` — worktree CR=235 / 12 869 B vs HEAD blob CR=0 / 12 634 B; **content identical after CR-strip**; `git status` reports it unmodified; mtime **2026-11-27 11:28** (predates the R-14 session; the iter-1 artifact `R-14_iter1_eol_bytes_out.txt` records the identical CR=235 / 12 869 B / mtime) → **FL-11, unchanged, not attributable to R-14.**
* `Dataset_Harvester_planning reference.md` — worktree CR=71 / 7 158 B vs HEAD blob CR=0 / 7 087 B; content identical after CR-strip; git reports it unmodified; mtime 2026-11-27 16:12 (pre-R-14). Same class as FL-11.

### 1.7 Falsification (new tests must fail against pre-fix HEAD)
```
$ git worktree add --detach <scratch> 2ce1cf4 ; cp tests/test_remediation_r14.py <wt>/tests/ ; pytest tests/test_remediation_r14.py -q
20 failed, 2 passed in 2.27s        (exit 1)
```
artifact `R-14_iter2_falsify_out.txt` — reproduces the coder's declared 20F/2P exactly; the 2 passers are the declared fence tests (`test_fence_compaction_enumeration_is_sorted`, `test_fence_serial_run_summary_shape_unchanged`).

### 1.8 Determinism / speed spot re-check (gate 5)
```
$ pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup \
         tests/test_remediation_r14.py::test_serial_vs_parallel_outputs_byte_identical -v --durations=5
2 passed in 26.61s
  24.86s call  test_full_seven_category_run_parallel_speedup
   1.64s call  test_serial_vs_parallel_outputs_byte_identical

$ pytest ...::test_full_seven_category_run_parallel_speedup -s
R-14 sim: serial 18.94s vs parallel 5.82s -> ratio 3.25x (28 LLM calls @ 550ms, workers=4)
PASSED
```
artifacts `R-14_iter2_speed_determinism.txt`, `R-14_iter2_speed_ratio.txt`. **Measured ratio 3.25× ≥ 3.0** (the expected ≈3.2). The serial-vs-parallel byte-identity test passes. FL-2 margin is unchanged from iter-1 (F ≈ 1.5 s fixed cost ⇒ ratio ≈ 3.2, headroom ≈ 40 %).

---

## 2. F1 — the freshness thread-pin is now load-bearing (iter-1 FAIL #1)

### 2.1 What the coder changed (read, `tests/test_remediation_r14.py`)
```
:648   off_thread: List[str] = []
:651   def spy(record, category):
:652       thread = threading.current_thread()
:653       calls.append(thread.name)
:654       if thread is not threading.main_thread():
:655           off_thread.append(thread.name)
:656       return real_check(record, category)
...
:673   assert off_thread == [], f"check_freshness ran off the coordinator thread: {off_thread}"
:677   assert res["datasets_harvested"] == 1
:678   assert db.dataset_row("org/fresh", "python")["status"] == "HARVESTED"
```
This is **my iter-1 prescription implemented verbatim** (record instead of assert; assert the recorded list empty after the harvest; add the two outcome assertions).

### 2.2 Gate (i) — strengthened test green un-mutated
`CTRL rc=0 → 1 passed` (both in my harness and in the coder's). ✓

### 2.3 Gate (ii) — **my own** iter-1 M3 harness re-run against the final bytes
`python qa_qc/reports/R-14_iter1_mutate.py` (my artifact, unmodified) → artifact `R-14_iter2_mutate_out.txt`:
```
CTRL unmutated r14 file: rc=0 -> PASS (all pins green)
M1-db-off-thread        : rc=1 -> DETECTED (pin fires)
M2-staging-off-thread   : rc=1 -> DETECTED (pin fires)
M3-freshness-off-thread : rc=1 -> DETECTED (pin fires)
      >       assert off_thread == [], f"check_freshness ran off the coordinator thread: {off_thread}"
M4-wiring-after-pool    : rc=1 -> DETECTED (pin fires)
M5-pool-not-joined      : rc=1 -> DETECTED (pin fires)
MUTATION RESULT: PASS (every pin detects its own violation)
```
**M3 now DETECTED.** The iter-1 failure ("M3 → NOT DETECTED (VACUOUS PIN)") is gone.

### 2.4 Gate (iii) — does the recording survive the swallow?
Yes, by construction and by measurement:
* the spy performs `calls.append(...)` and `off_thread.append(...)` **before** delegating to `real_check`; `list.append` is atomic under the GIL and cannot raise, so the record survives any later exception inside the worker;
* the *old* mechanism failed precisely because it **raised** inside the spy (`assert thread is threading.main_thread()`), where `_llm_fetch`'s `except Exception` (module :3525) converted the AssertionError into a `("GEMMA_ERROR", …)` verdict. The new mechanism converts the violation into **data** (a list entry) that the coordinator inspects after the pool has been joined — no exception crosses the worker boundary at all.

### 2.5 Gate (iv) — do the outcome pins assert what is claimed?
`:677 assert res["datasets_harvested"] == 1` and `:678 assert db.dataset_row("org/fresh","python")["status"] == "HARVESTED"` — read, present, and semantically what the coder claims (the dataset was actually harvested, not silently mis-recorded). Under the iter-1 mutation the run yielded `GEMMA_ERROR` / `datasets_harvested == 0`, so both pins would fire; under the unmutated module both hold (CTRL green).

### 2.6 Gate (v) — the coder's "note 1" honesty check — **CONFIRMED**
The coder states that under M3-as-written the off-thread freshness call *succeeds harmlessly* and that detection comes from the thread record, while the outcome pins fire only under the swallow mechanism. I verified this three ways:

1. **Direct evaluation of the mutated call:** `gh.check_freshness({}, "python")` → `(True, [])` — the `python` strategy is `python_ast`, whose checker tolerates an empty record. The off-thread consult therefore **succeeds**; `_llm_fetch` does not raise; the dataset is harvested normally.
2. **M3-NEUT variant** (my harness: M3 applied to the module, the test's `assert off_thread == []` line replaced by a no-op, outcome pins left intact) → `rc=0 → NOT DETECTED`. **The outcome pins alone do not catch M3.**
3. **Consequence:** detection of the off-thread consult rests *solely* on the thread record — which is precisely the property my iter-1 F1 prescribed, and it is load-bearing (M3 fails it).

The coder's note is therefore **accurate and non-self-flattering**: they disclosed that their own outcome pins are not a second M3 detector. Their framing — the outcome pins are the *swallowed-exception guard* (they catch a different failure mode: a worker exception silently mis-recording the dataset as `GEMMA_ERROR` while the run still "passes") — is the correct reading, and it is a genuine strengthening of the pin (the green run now proves the run actually harvested).

**Extra scenarios I added (beyond the coder's harness):**
| scenario | what it mutates | result |
|---|---|---|
| M3b | `check_freshness` consulted inside the **preview** worker body (a different pool job) | **DETECTED** |
| M3c | M3 **plus** the coordinator's own row-loop consult removed (so `calls` is non-empty only from the worker) | **DETECTED** (the `assert calls` setup guard still holds, and `off_thread` is non-empty) |
| M3d | worker consults `FRESHNESS_STRATEGY_REGISTRY["python_ast"]` **directly**, bypassing `check_freshness` | **NOT DETECTED** → residual hole, see NEW-F4 |

artifact `qa_qc/reports/R-14_iter2_f1_verify_out.txt` (harness `R-14_iter2_f1_verify.py`).

### 2.7 Gate (vi) — sibling re-check (staging pin deferred)
My iter-1 report classified the staging pin's in-spy-assert shape as **"Recommended (same pattern, robustness only — not required)"**. The coder therefore **deferred** it with a rationale (detection still occurs via the outcome pin `res["datasets_harvested"] == 6`, which my M2 mutation exercises: `assert 0 == 6` fires). **I accept this reading** — it matches my own wording and the task's own required change was limited to F1. Carried to the auditor as **NEW-F1**.

### 2.8 Exact test-file delta (iter-1 → iter-2) — no weakening
The iter-1 test file was recovered byte-exactly from my own iter-1 mutation scratch (`%TEMP%\r14mut_wlmqq4w3\CTRL\tests\test_remediation_r14.py`, 52 046 B, CR=0 — matching the size my iter-1 EOL artifact records for that file). Diffed against the current file (artifact `R-14_iter2_testfile_diff_out.txt`):

* **test inventory:** 22 → 22, **none removed, none added**; only **2 bodies differ**: `test_check_freshness_runs_on_coordinator_and_table_frozen` (the F1 fix) and `test_per_call_timeout_records_gemma_error_no_wedge` (**docstring only**).
* **assertion inventory:** 91 → 93. Exactly **one** assertion was removed — `assert thread is threading.main_thread(), "check_freshness ran off the coordinator"` — which is **the provably vacuous in-spy assert that my F1 mandated replacing** (it demonstrably did not fail M3). Three assertions were added: `assert off_thread == []`, `assert res["datasets_harvested"] == 1`, `assert db.dataset_row(...)["status"] == "HARVESTED"`.
* ⇒ **Net strengthening, not weakening.** No other assertion in the file was touched, removed, or relaxed.

---

## 3. F2 — the timeout-boundedness claim is now truthful (iter-1 FAIL #2)

### 3.1 The 8 inventoried sites — read in the final bytes

| # | site | iter-2 wording (quoted) | truthful? |
|---|---|---|---|
| 1 | module docstring :149-162 | "--timeout sets the per-call HTTP timeout … applied as urlopen's **PER-SOCKET-OPERATION** bound (the connect and each individual read), **NOT a call-level wall-clock deadline** … an endpoint that keeps trickling bytes within each bound can hold a single call open past it, so **no fixed multiple of the timeout covers one verdict**" | ✅ |
| 2 | `GEMMA_TIMEOUT_SECONDS` comment :638-654 | "bounds EACH individual socket operation … NOT the call's total wall-clock … the worst-case wall-clock is budget × (number of socket operations the endpoint takes), so **NO fixed multiple of the timeout bounds a verdict**" | ✅ |
| 3 | `_gemma_chat_completion` comment :1218-1237 | "a **PER-OPERATION** bound (the connect and each individual read), not a call-level wall-clock deadline … the wall-clock cost is then budget × (number of socket operations the endpoint takes)" | ✅ |
| 4 | `_run_jobs` docstring :3224-3249 | "urlopen's **PER-SOCKET-OPERATION** timeout … That is NOT a wall-clock deadline on the whole call … `shutdown(wait=True)` is **NOT** guaranteed to return within any fixed multiple of the timeout, but it **cannot DEADLOCK** … only an adversarial never-ending trickle (an unbounded wait on progressing I/O, **not a deadlock** — the same exposure the serial baseline had on this same urlopen site) can stall it indefinitely" | ✅ |
| 5 | test header :94-111 | "**NO fixed wall-clock multiple** of the timeout covers the request + repair-retry path … not guaranteed to return within any fixed multiple of the timeout, but it cannot deadlock … The earlier '2 x timeout worst case / cannot wedge' wording here was **corrected per QAQC iter-1 F2**" | ✅ (explicit historical-correction note) |
| 6 | timeout-test docstring :853-866 | "this scenario is the **STALLED endpoint** — the one case the per-operation socket bound guarantees; an endpoint that keeps trickling bytes is **NOT** wall-clock-bounded by the timeout … so 'no wedge' means this run drained, not a general wall-clock claim" | ✅ |
| 7 | manifest header :4360-4363 | **declared no-change** — records `workers` / `llm_timeout` only; contains no boundedness claim | ✅ (nothing to correct) |
| 8 | argparse `--timeout` help :4838-4844 | **declared no-change** — "per-call timeout in seconds for every Gemma chat-completion HTTP call; the repair retry gets its own equal budget". Carries the task row's own phrase "per-call timeout"; it asserts *no* wall-clock bound. Accepted as not-a-boundedness-claim, but flagged → **NEW-F2** | ✅ / flag |

### 3.2 Each new wording is itself TRUE — empirical re-verification
Re-ran my iter-1 socket probe against the final bytes (`R-14_iter2_timeout_bound_probe_out.txt`):
```
(a) delayed/stalled body : raised TimeoutError after 0.32s   (timeout 0.3 s)  -> bounded at the bound, as claimed
(b) trickled body        : RETURNED NORMALLY after 1.50 s    (timeout 0.3 s)  -> 5x the configured timeout, call NOT bounded
```
This is exactly what the new prose asserts: a **stalled** endpoint errors at the bound (site 2/3/4/6 "the pre-R-14 behaviour"), a **trickling** endpoint keeps the call open past the bound and **no fixed multiple of the timeout bounds a verdict** (site 1/2/3/4/5). The old, false statements are gone:
* "one verdict costs at most **2 x timeout** wall-clock" — **deleted** (old :637 → new :650 "NO fixed multiple of the timeout bounds a verdict").
* "**cannot hang past** its own transport bound" — **deleted**.
* "**every future completes by construction**" — **deleted**.
* "**safe from wedging**" — **deleted**.
Grep over the module + test file for `2 x timeout|2 × timeout|completes by construction|cannot hang past|safe from wedging|always returns|worst case|never hangs|guaranteed` returns **only** the *negated/corrected* forms (module :3236 "NOT guaranteed to return within any fixed multiple of the timeout"; test :102, :105) and the two scoped "no wedge" uses in the timeout test's honest scope note. **No surviving overclaim.**

### 3.3 The no-deadlock argument — is *it* fully true?
The docstring asserts: *"no worker ever waits on a lock or on another worker, each is always inside a socket operation …"*.
* **"no worker ever waits on a lock"** — **TRUE**: the module contains **no** lock at all. Grep for `threading.Lock|multiprocessing|.acquire(|subprocess|time.sleep` over the whole module returns **no matches**.
* **"or on another worker"** — **TRUE**: AST call inventory of the three worker bodies — `_llm_fetch → {ask_gemma_schema_map, str}`, `_preview_fetch → {loader, iter, next, range, _close_stream_best_effort, …}`, `_fetch_rank_source → {_list_datasets_enriched, list}` — no worker awaits another future and no shared mutable state is touched.
* **"each is always inside a socket operation"** — **loose**: a worker also spends time *outside* socket operations (the response `json.loads`, the pure `parse_schema_map` AST/JSON work, the loader's own non-socket work). The operative conclusion ("cannot DEADLOCK") does **not** depend on that phrase — it follows from the *absence of any lock or inter-worker dependency*, which is verified above. A trickle server can therefore only cause an **unbounded wait on progressing I/O**, which is what the sentence itself says in the next clause ("an unbounded wait on progressing I/O, not a deadlock"). **Judged: truthful, not a material overclaim**; the phrasing looseness is noted as NEW-F5-style nit material only (see flags).

### 3.4 What F2 did **not** change
No behaviour change was required and none was made: `urlopen(req, timeout=timeout)` (module :1257) and the `GEMMA_TIMEOUT_SECONDS = 60.0` default are untouched — proven by the AST-equivalence proof in §4.

---

## 4. Behaviour-change proof — replicated independently (gate 3)

**Method (mine, from my own iter-1 artefacts — no reliance on the coder):** reconstruct the iter-1 module from `HEAD:gemma_dataset_harvester.py` + my iter-1 diff artifact `qa_qc/reports/R-14_iter1_module.diff`, then compare with the current module.

`R-14_iter2_recon_tokens_out.txt`:
```
reconstructed iter-1 module (LF-normalised): 242177 bytes sha1=fb4b6029...
  matches iter-1 EOL artifact size (242177): True
  git hash-object of reconstruction = edbe18365a6a197b36637295508c2345c3b3803d
  matches iter-1 recorded blob edbe1836...: True      <-- byte-exact reconstruction
current (iter-2) module: 244771 bytes   (byte delta +2594)
```
(The reconstruction needed LF normalisation because my iter-1 diff artefact was written by a PowerShell redirect and therefore carries CRLF terminators; after normalisation the bytes and the git blob hash match my iter-1 record exactly.)

`R-14_iter2_ast_equiv_out.txt` — the decisive test:
```
== 1. AST equivalence (docstrings stripped) ==
   iter-1 ast.dump sha1=d88e6c0497d7db8951279357a1ab2c8638a6defd
   iter-2 ast.dump sha1=d88e6c0497d7db8951279357a1ab2c8638a6defd
   IDENTICAL: True
== 2. docstrings that DIFFER ==
   CHANGED docstring: Module <module>
   CHANGED docstring: FunctionDef _run_jobs
   docstrings total: iter-1=87 iter-2=87  changed=2
== 3. changed LINE REGIONS (iter-1 -> iter-2) ==
   replace  iter-1 151-153  -> iter-2 151-159     (module docstring --timeout paragraph)
   replace  iter-1 633-637  -> iter-2 639-654     (GEMMA_TIMEOUT_SECONDS comment)
   replace  iter-1 1202-1212 -> iter-2 1219-1237  (_gemma_chat_completion comment)
   replace  iter-1 3198-3208 -> iter-2 3223-3249  (_run_jobs docstring)
RESULT: BEHAVIOUR-IDENTICAL (AST equal with docstrings stripped)
```
And the token-level cross-check (`R-14_iter2_recon_tokens_out.txt`): **0 CODE-token differences**; all differing tokens are COMMENT / STRING.

⇒ **The iter-2 module is behaviourally identical to iter-1.** The delta is exactly 4 prose regions, all F2 sites. The coder's claim ("exactly 2 changed STRING tokens … rest comment tokens; numstat deletions unchanged") is corroborated: `git diff --numstat` 675/155 (iter-1) → **716/155** (iter-2), i.e. +41 insertions, **0 additional deletions**.

---

## 5. Scope check (gate 6)

```
$ git status --porcelain=v1 --untracked-files=all   (excluding qa_qc/reports artifacts)
 M gemma_dataset_harvester.py
?? tests/test_remediation_r14.py
$ git diff --numstat
716	155	gemma_dataset_harvester.py
```
* Exactly the **two expected surfaces**. **No new behaviour file.** No dependency change (`requirements.txt` byte-identical), no yaml change (`categories.yaml` byte-identical), no config/registry churn.
* The module diff vs HEAD has 41 hunks, all inside the R-14 surfaces already audited in iter-1 (module docstring, the three constants, `_gemma_chat_completion`/`ask_gemma_schema_map` timeout plumbing, `_run_jobs`, `_fetch_rank_source`, `_HarvestPlanItem`, `_preview_fetch`, `_llm_fetch`, `fetch_top_datasets`, `harvest_category`'s phased restructure, `run()`'s argparse + seam write + manifest header). The iter-2 delta adds **only** the 4 prose regions of §4.
* The test file delta is **one strengthened test + docstrings** (§2.8) — no other test touched, no assertion weakened.
* **No scratch in the repo**: no `mutant_*` / `*.orig` / `*.rej` / `*.bak`; `.coverage` deleted; `.pytest_cache/` is gitignored and pre-existing (created 2026-11-27 07:55, before the R-14 session).
* **Worktrees pruned**: `git worktree list` → only the main worktree; `git stash list` → empty; `git worktree prune` is a no-op.
* The only untracked additions are my own QAQC artifacts `qa_qc/reports/R-14_iter2_*` (22 files) plus the pre-existing iter-1 artifacts. **No source or test file was modified by this verification pass.**

---

## 6. Regression notes

* **Probes:** none mapped to R-14; all 13 `INFO` in both worlds; the two outputs are byte-identical → **no regression, no probe flipped**.
* **Frozen suites:** 21/23 byte-identical to HEAD (the 2 exceptions are pre-existing CRLF copies, content identical after CR-strip, git-unmodified, mtimes predating the R-14 session) → the 557 pre-existing run-level tests are untouched and green in both worlds.
* **Falsification:** still 20F/2P at HEAD `2ce1cf4` → the new test file remains a genuine regression gate.
* **Thread-safety pins:** M1 (DB), M2 (staging), M4 (wiring), M5 (pool lifetime) still DETECTED with the *same* assertion text and the same semantics; only their **line numbers** shifted (+14 before M1, +23 more between M2 and M4 — exactly the header prose growth and the freshness-test growth), which independently corroborates "one test strengthened + docstrings" and "no other test touched".

---

## 7. FLAGS for the auditor (non-blocking — no change required for this iteration)

Carried forward unchanged from iter-1, re-verified where cheap:

* **FL-1 — `workers=1` is the shipped default** (`DEFAULT_HARVEST_WORKERS = 1`, module :667), so a default run is exactly serial; the ≥3× acceptance is demonstrated only with `--workers 4`. Owner's call.
* **FL-2 — simulation methodology / thin margin.** Live endpoint absent; acceptance proven by a latency-injected simulation through the real `run()`. Measured ratio **3.25×** this iteration (iter-1: 3.215/3.227/3.182×) — the `assert ratio >= 3.0` band still holds with ≈40 % headroom on this box; a materially slower CI box could still push it under 3.0.
* **FL-3 — CI cost.** `tests/test_remediation_r14.py` ≈30 s, of which the speed test = **24.9 s**; whole suite ≈47 s.
* **FL-4 — `RUN_PARALLEL_SETTINGS` is a process-global sticky seam.** Unchanged code (AST-identical to iter-1); the "direct callers default to the exactly-serial baseline" clause in `fetch_top_datasets`' docstring remains inaccurate after any `run()` in the same process.
* **FL-5 — the timeout knob governs the Gemma HTTP calls only** (discovery + preview keep their own transport semantics). Correctly disclosed in the module docstring and now consistently worded.
* **FL-6 — preview rows stay in memory** (≤3 rows × candidates per category). Bounded, documented.
* **FL-7 — the same `HfApi` object is used by the 3 concurrent discovery jobs.** Thread-safety is the hub client's contract; neither serialised nor documented.
* **FL-8 — pool churn**: 3 pools per category (~21 per 7-category run).
* **FL-9 — the R-11 "workers receive an immutable per-category strategy mapping" clause is satisfied VACUOUSLY** (no worker consults freshness at all). Declared by the coder. **With F1 now closed, the substitute behavioural pin is genuinely load-bearing** (M3/M3b/M3c all detected) — the vacuity is of the *clause*, not of the pin.
* **FL-10 — the repo's determinism test compares the state DB order-insensitively** (`sorted(repr(row) …)`).
* **FL-11 — `qa_qc/probe_findings.py` worktree is CRLF vs the HEAD blob's LF** — pre-existing (CR=235, mtime 2026-11-27 11:28, identical to the iter-1 record), git-unmodified, content identical after CR-strip. Carried by R-16 ("normalize the probe file to LF at baseline"). **Same class now also observed for `Dataset_Harvester_planning reference.md`** (CR=71, mtime 2026-11-27 16:12).

New in this iteration:

* **NEW-F1 — staging-pin deferral (accepted).** `test_staging_writers_stay_on_the_coordinator_thread` still uses the in-spy-assert shape; its detection of an off-thread staging write is indirect (via the outcome pin `res["datasets_harvested"] == 6`, which my M2 mutation exercises: `assert 0 == 6`). My iter-1 report classified this as *"Recommended — robustness only — not required"*, so the deferral is within scope. **Recommended now (still optional):** record the violating thread name and assert it empty after the harvest, as F1 did.
* **NEW-F2 — argparse `--timeout` help wording.** `help="R-14: per-call timeout in seconds for every Gemma chat-completion HTTP call; the repair retry gets its own equal budget"` — this is the task row's own phrase and asserts **no** boundedness, so I judge it **not false**; but it is the only user-facing surface that does not say "per-socket-operation". Optional improvement: "…per-call (per-socket-operation) timeout…".
* **NEW-F3 — note-1 redundancy finding.** The coder disclosed, and I confirmed, that under M3 the off-thread consult **succeeds harmlessly** (`check_freshness({}, "python") → (True, [])`), so the **outcome pins do not detect M3** (M3-NEUT variant passes). The outcome pins are a **guard against a different failure mode** (a swallowed worker exception silently mis-recording the dataset as `GEMMA_ERROR`), not a second M3 detector — the thread record is the sole detector. This is an honest, non-overclaiming disclosure and is **correct**; the auditor should not read the outcome pins as M3-redundant.
* **NEW-F4 — residual hole (low materiality).** A worker that consults freshness **without going through `check_freshness`** (e.g. `FRESHNESS_STRATEGY_REGISTRY[...]` directly) is not detected by the pin (my M3d scenario: NOT DETECTED). The pin's advertised property ("check_freshness is only ever called from the coordinator thread") is still exactly true and enforced; the module contains no such direct-registry call anywhere. Optional hardening for a future task: pin `FRESHNESS_STRATEGY_REGISTRY` access from workers the same way.
* **NEW-F5 — minor wording nits.** (a) `_run_jobs`' "each is always inside a socket operation" is loose — workers also spend time in `json.loads` / `parse_schema_map`; the no-deadlock conclusion rests on the verified **absence of any lock or inter-worker dependency**, not on that phrase. (b) The `run()` docstring's "--timeout bounds every Gemma HTTP call (urlopen socket timeout)" is terser than the other corrected sites; it reads as "the bound applies to every call", not as a wall-clock bound, but the per-operation qualifier would improve consistency. (c) The test *name* `test_per_call_timeout_records_gemma_error_no_wedge` still contains "no_wedge" although the docstring scopes it honestly — a name is not a shipped claim.

---

## 8. Commands run (all from the repo root)

```
python -m pytest tests -v                                             # 579 passed, 1 skipped
$env:PYTHONPATH=<r15_stub_site>; python -m pytest tests -v             # 580 passed
python -m pyflakes gemma_dataset_harvester.py tests                      # 0 findings
python qa_qc/probe_findings.py                                          # 13 INFO / 0 confirmed
$env:PYTHONPATH=<stub>; python qa_qc/probe_findings.py                  # byte-identical
python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q ; coverage report -m
python qa_qc/reports/R-14_iter1_mutate.py                               # M1..M5 + CTRL : M3 NOW DETECTED
python qa_qc/reports/R-14_iter2_f1_verify.py                            # CTRL/M3/M3-NEUT/M3b/M3c/M3d
python qa_qc/reports/R-14_iter2_ast_equiv.py                            # AST equality + changed regions
python qa_qc/reports/R-14_iter2_recon_tokens.py                         # byte-exact iter-1 reconstruction + token diff
python qa_qc/reports/R-14_iter2_testfile_diff.py                        # exact iter-1 -> iter-2 test-file diff
python qa_qc/reports/R-14_iter2_byte_wall.py                            # frozen-path wall / EOL / scope
python qa_qc/reports/R-14_iter1_falsify.py                              # 20 failed, 2 passed @ 2ce1cf4
python qa_qc/reports/R-14_iter1_timeout_bound_probe.py                   # socket-timeout semantics re-measured
pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup -s   # ratio 3.25x
```

## 9. Artifact index (all under `qa_qc/reports/`)

`R-14_iter2_qa.md` (this report) · `R-14_iter2_f1_verify.py` / `_out.txt` · `R-14_iter2_ast_equiv.py` / `_out.txt` · `R-14_iter2_recon_tokens.py` / `_out.txt` · `R-14_iter2_testfile_diff.py` / `_out.txt` · `R-14_iter2_byte_wall.py` / `_out.txt` · `R-14_iter2_mutate_out.txt` · `R-14_iter2_pytest_default.txt` · `R-14_iter2_pytest_stub.txt` · `R-14_iter2_probe_default.txt` · `R-14_iter2_probe_stub.txt` · `R-14_iter2_coverage_report.txt` · `R-14_iter2_falsify_out.txt` · `R-14_iter2_timeout_bound_probe_out.txt` · `R-14_iter2_speed_determinism.txt` · `R-14_iter2_speed_ratio.txt` · `R-14_iter2_testids.txt`

**No source or test file was modified by this verification pass.**
