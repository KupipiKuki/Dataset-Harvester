# R-14 — QAQC verification (iteration 1)

**Task (AUDIT_REPORT.md §6, verbatim):**
> R-14 | **P2** | Parallel discovery/schema-mapping with `ThreadPoolExecutor` (configurable workers, per-call timeout) | Opt-5 | 1 dd | Full 7-category run wall-clock reduced ≥ 3× against serial baseline with identical outputs (byte-diff modulo ordering)

**Verifier:** QAQC (minimax-m3.1-flash) — independent of the coder (glm-5.3).
**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**State at verification start:** HEAD `2ce1cf4` (R-15), tree DIRTY — `M gemma_dataset_harvester.py`, `?? tests/test_remediation_r14.py`.
**Verdict:** **FAIL** (2 failures: one non-load-bearing pin, one truthfulness defect in the timeout-boundedness claim). Every acceptance criterion and the whole battery are otherwise met and independently reproduced.

---

## 0. Summary of findings

| # | Class | Finding | Severity |
|---|-------|---------|----------|
| F1 | vacuous pin | `test_check_freshness_runs_on_coordinator_and_table_frozen` cannot fail: the spy's `assert thread is main_thread()` is raised **inside a pool job**, where `_llm_fetch`'s broad `except Exception` converts it into a `GEMMA_ERROR` verdict. Proven by mutation M3 (off-thread `check_freshness` → **test still PASSES**) | **FAIL** |
| F2 | truthfulness | "one verdict costs at most 2 × timeout wall-clock" / "every future completes by construction" are not true: `urlopen(timeout=T)` is a **per-socket-operation** timeout, so a trickling server keeps a call alive past T (measured **3×T**); the "no wedge" guarantee therefore does not hold | **FAIL** (comment/docstring correction, no behaviour change) |
| FL-1…FL-11 | flags | workers=1 default (no speed-up unless opted in) · sim methodology + thin margin · ~25 s CI cost · sticky process-global seam (docstring inaccurate after any `run()`) · timeout knob covers Gemma HTTP only · preview rows in memory · shared `HfApi` across 3 concurrent discovery jobs · pool churn (3 pools/category) · R-11 clause vacuous (declared) · repo's DB comparison is order-insensitive · probe file CRLF state is pre-existing | flag |

---

## 1. Mandatory battery

### 1.1 Full suite — default world
```
$ python -m pytest tests -v
579 passed, 1 skipped in 47.22s          (exit 0)
```
artifact: `qa_qc/reports/R-14_iter1_pytest_default.txt` — matches the coder's claim (579+1 skip).

### 1.2 Full suite — external-auditor importable (stub world)
```
$ $env:PYTHONPATH="C:\Users\jmc53\AppData\Local\Temp\opencode\r15_stub_site"; python -m pytest tests -v
580 passed in 47.03s                    (exit 0)
```
artifact: `qa_qc/reports/R-14_iter1_pytest_stub.txt` — matches the claim (580).

### 1.3 pyflakes
```
$ python -m pyflakes gemma_dataset_harvester.py tests
(no output, exit 0)      # module-only run also 0 findings
```

### 1.4 Probes — both worlds, per-line
```
$ python qa_qc/probe_findings.py                       # default
$ $env:PYTHONPATH=<stub>; python qa_qc/probe_findings.py   # stub
... 13 x [INFO] ...
PROBES COMPLETE: 0/13 suspected defects confirmed.     (exit 1 — normal, judge per-line)
```
artifacts: `R-14_iter1_probe_default.txt`, `R-14_iter1_probe_stub.txt`.
**No probe is mapped to R-14** (mapping: P1a/P1b/P1c/P4/P6→R-1/R-3/R-2, P2a/P2b→R-10, P3→R-7, P5→R-5, P8→R-4). All 13 print INFO in both worlds; the two outputs are byte-identical → **no regression, no probe flipped**.

### 1.5 Coverage
```
$ python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q   # exit 0
$ python -m coverage report -m
Name                         Stmts   Miss  Cover   Missing
gemma_dataset_harvester.py    1508     12    99%   177-178, 187-188, 199-200, 205-206, 2419, 2457, 4979, 4983
TOTAL                         1508     12    99%
```
artifact: `R-14_iter1_coverage_report.txt`. Exactly the claimed 1508/12/99 %. `.coverage` **deleted** after the run (verified `Test-Path .coverage → False`).

### 1.6 EOL / blob-hash / byte-identity wall
artifact: `R-14_iter1_eol_bytes_out.txt`

| file | worktree bytes | CR | LF | `git hash-object` == sha1(LF bytes) | HEAD blob |
|---|---|---|---|---|---|
| `gemma_dataset_harvester.py` | 242 177 | **0** | 4 983 | **True** (`edbe1836…`) | pure LF (CR 0) |
| `tests/test_remediation_r14.py` | 52 046 | **0** | 1 158 | **True** (`626d513d…`) | new file |

`git diff --numstat` = `675 155 gemma_dataset_harvester.py` — semantic scale, not a whole-file rewrite.
`git diff --name-only` = `gemma_dataset_harvester.py` only; `git status` shows exactly one non-artifact new file (`tests/test_remediation_r14.py`). **All frozen paths (15 test files, `tests/conftest.py`, `categories.yaml`, `requirements.txt`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md`, `README.md`) are byte-identical to HEAD.** No existing test was modified, so **no assertion was weakened**.

`qa_qc/probe_findings.py`: worktree is CRLF (235 CR) while the HEAD blob is LF (12 634 B) — **pre-existing**, mtime `2026-11-27 11:28` vs the module's `2026-11-28 02:03`; git reports it unmodified and its content is identical after CR-strip. Not attributable to R-14; recorded, not flagged as new.

### 1.7 Falsification (new tests must fail against pre-fix HEAD)
```
$ git worktree add --detach <scratch> 2ce1cf4 ; cp tests/test_remediation_r14.py <wt>/tests/ ; pytest tests/test_remediation_r14.py -q
20 failed, 2 passed in 1.67s        (exit 1)
   PASSED: test_fence_compaction_enumeration_is_sorted      (declared fence)
   PASSED: test_fence_serial_run_summary_shape_unchanged    (declared fence)
```
artifact: `R-14_iter1_falsify_out.txt` — reproduces the coder's declared 20F/2P exactly.

---

## 2. Acceptance-criteria audit

Task row criteria + every binding carry of REMEDIATION_PLAN.md §3 R-14.

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| AC1 | "Full 7-category run wall-clock reduced **≥ 3×** against serial baseline" | **PASS** | Independent harness (`R-14_iter1_verify.py` §B, 7 cats × 4 ds, LLM 550 ms / discovery 80 ms / preview 20 ms, real `run()`): serial **18.321 s** vs parallel(w4) **5.702 s** = **3.215×**; repeats **3.227× / 3.182×**; w2 = 1.807× (Amdahl-consistent). Concurrency is real: serial leg saw exactly **1** thread (`MainThread`), parallel leg **28 distinct `ThreadPoolExecutor-*` threads** for 28 LLM calls. Repo test `test_full_seven_category_run_parallel_speedup` measures the same ≈3.2×. |
| AC2 | "identical outputs (byte-diff modulo ordering)" | **PASS** (stronger) | `R-14_iter1_verify.py` §D — **0 diffs** across three adversarial serial-vs-parallel comparisons: (D1) scrambled latencies (first-submitted = slowest → completion order ≠ submission order), (D2) parallel run twice, (D3) sha-bumped re-harvest + interleaved verdicts (accept/reject/GEMMA_ERROR) + cross-category duplicate content. Compared: `train/eval/quarantine/revised.jsonl` per category (ordered), every staging file, the manifest, and **all 5 DB tables** (ORDER BY dataset_id). Per-category counter multisets equal. Even the **raw DB rowid order** matches (`R-14_iter1_db_order_probe_out.txt`: serial `[x2 GEMMA_ERROR, x0 HARVESTED, x1 REJECTED]` == parallel, same). |
| AC3 | [R-13] workers must **NOT** touch the state DB (coordinator does fingerprint/lookup/store/record) | **PASS** | AST audit (§A): the worker bodies `_preview_fetch` / `_llm_fetch` / `_fetch_rank_source` touch only `_close_stream_best_effort`, `ask_gemma_schema_map`, `_list_datasets_enriched`, `_HarvestPlanItem` + builtins — no `state_db`, no `summary`, no `FRESHNESS_STRATEGIES`, no `print`. Dynamic: asserting DB double under **workers=8** with 3 poisoned cache rows and every phase-3 branch forced concurrently → **64 DB calls, 0 off-thread** (`R-14_iter1_verify_out.txt` §E). Mutation **M1** (DB read moved into the pool job) → the repo's pin **fires**. |
| AC4 | [R-11] strategy wiring single-threaded at `run()`-entry **before any pool**; workers get an immutable mapping, never mutate-while-read | **PASS** (with the coder's declared vacuity) | `_apply_verifier_strategies(categories)` is called at `run()`-entry (module :4845) and the R-14 seam is written immediately after (:4858-4860), both before any pool exists (pools are created only inside `harvest_category`). Mutation **M4** (wiring relocated after the harvest loop) → `test_verifier_wiring_precedes_any_pool_work` **fails** (`assert 'loader' == 'apply-verifier'`). The "workers never consult freshness" half is satisfied **vacuously** (no worker body references `check_freshness` — AST-verified) and is declared as such by the coder. **See F1** for the pin-strength caveat. |
| AC5 | [R-6 intra] acceptance verifies **NO interleaving of staging writers** + lockfile-not-newly-load-bearing ruling for the auditor | **PASS** | All `_atomic_write_jsonl` / `_atomic_write_json` / `_purge_superseded_staging` call sites are coordinator-only (module :2089/2141/2253-2256/2779/2901/2947/4197/4199/4204/4894/4965 — compaction, the phase-4 row loop, `revise_category`, manifest writes). Mutation **M2** (a durable staging write moved into the pool job) → the repo's staging pin **fails**. **No lockfile is implemented** (no `msvcrt`/`fcntl`/`flock`/`O_EXCL` lock creation; the only `lockfile` token is prose in the module docstring :141-146 and in the test docstring) and nothing in the diff weakens anything *assuming* one; the ruling argument (multi-process guard remains R-16's item; threads are intra-process) is stated in the module docstring. |
| AC6 | [R-15] pin hygiene (no import-time snapshot; pools must not outlive the test) | **PASS** | The new test file never snapshots `HAS_FRESHNESS_AUDITOR` (it relies on the conftest per-test pin); all global patches use the function-scoped `monkeypatch`. Pool lifetime: `threading.enumerate()` after the harvest call shows **no** leaked worker threads (§F) and mutation **M5** (pool kept alive, never joined) → `test_pool_threads_do_not_outlive_the_harvest_call` **fails** with the leaked thread names. |
| AC7 | [R-12/R-2] record compaction cost as acceptance notes | **PASS** | Module docstring :144-146 — "compaction already costs O(corpus)x2 per category per run, carried R-2/R-12"; `_compact_category` is indeed called twice per category (:3709, :4300). |
| AC8 | `revise_category` untouched / `--revise` path unchanged | **PASS** | `revise_category` is **byte-identical** to HEAD (`R-14_iter1_verify.py` §I). The revise-mode manifest (:4865-4879) records **neither** `workers` nor `llm_timeout`; the harvest-mode header (:4906-4928) records both — matching the coder's claim. |
| AC9 | configurable workers + per-call timeout (task-row mechanics) | **PASS** with F2 caveat | `--workers`/`--timeout` are CLI-only (categories.yaml untouched, R-11 read-coverage contract preserved); loud pre-work validation; single `urlopen` site (:1232) now `timeout=timeout`; the default is the old literal (60 → `GEMMA_TIMEOUT_SECONDS = 60.0`). The timeout reaches the Gemma HTTP calls only (documented). See F2 for the boundedness claim. |
| AC10 | "workers=1 ⇒ exactly the serial baseline (zero pools)" | **PASS** | Executor-construction counter (`R-14_iter1_verify.py` §C): **0** pools at the default, **3** at workers=4 (max_workers 3/4/4). The serial leg observed exactly one thread. |

---

## 3. Scope check

```
$ git status --porcelain=v1
 M gemma_dataset_harvester.py
?? tests/test_remediation_r14.py        (+ qa_qc/reports/R-14_iter1_* QAQC artifacts)
$ git diff --numstat
675	155	gemma_dataset_harvester.py
```
* Exactly the two expected surfaces. **No** other file touched.
* Diff hunks are confined to the claimed surfaces: module docstring, `GEMMA_TIMEOUT_SECONDS`/`DEFAULT_HARVEST_WORKERS`/`RUN_PARALLEL_SETTINGS` constants, `_gemma_chat_completion`/`ask_gemma_schema_map` timeout plumbing, `_run_jobs` + `_fetch_rank_source` + `_HarvestPlanItem` + `_preview_fetch` + `_llm_fetch`, `fetch_top_datasets`, `harvest_category` (phased restructure), `run()` argparse + seam write + harvest-mode manifest header, docstrings. No unrelated refactor, no dependency change, no `requirements.txt` change.
* `harvest_category`'s signature stays backward compatible: the two new parameters are keyword-with-default **after** the five positional ones, so r9's five-argument double still works (proved by `test_run_settings_seam_written_per_run_no_inheritance`).
* No lockfile implemented (R-16's item) — verified.
* No source or test file was modified by this QAQC pass (artifacts only, under `qa_qc/reports/R-14_iter1_*`).

---

## 4. Regression notes

* Probes: no probe is mapped to R-14; all 13 print `INFO` in both worlds → **no regression**.
* Frozen suites: byte-identical → the pre-existing 557 run-level tests are untouched and green in both worlds.
* The phase-grouped `record_result` order (an EMPTY/ERROR record for a later dataset now precedes an earlier dataset's HARVESTED) is a **change vs pre-R-14 HEAD**, but it is *identical* between the serial and the parallel legs (same phase structure at workers=1) and provably unobservable: state rows are keyed `(dataset_id, category)`, `needs_harvest`/`record_result`/`lookup_schema_map`/`store_schema_map`/`dataset_row` are all per-dataset keyed (§H of the verify output), attempt streaks are per-dataset sequences, the manifest reads `category_rows` **ORDER BY dataset_id**, and summary counters are order-insensitive multisets. No test observes cross-dataset record order.

---

## 5. FAILURES (required changes)

### F1 — the freshness thread-pin is not load-bearing (vacuous pin)

**Evidence.**
Mutation M3 (`qa_qc/reports/R-14_iter1_mutate.py`): one line inserted into the pool worker body —
`_llm_fetch`: `try:` → `try:` + `check_freshness({}, category)` — i.e. a `check_freshness` call moved **off the coordinator** into a pool job:

```
M3-freshness-off-thread: target=test_check_freshness_runs_on_coordinator_and_table_frozen
    rc=0 -> NOT DETECTED (VACUOUS PIN)
    1 passed in 0.27s
```

Root cause (measured, `R-14_iter1_freshness_pin_probe_out.txt`):

```
check_freshness call threads : ['ThreadPoolExecutor-2_0', 'ThreadPoolExecutor-2_0']
summary harvested            : 0
statuses                     : {'org/x0': 'GEMMA_ERROR', 'org/x1': 'GEMMA_ERROR'}
assert calls (non-empty)                   : True
assert FRESHNESS_STRATEGIES table unchanged : True
=> the pinning test's own assertions ALL HOLD -> the test PASSES
```

The spy's `assert thread is threading.main_thread()` (tests/test_remediation_r14.py:624) raises **inside the pool job**; `_llm_fetch`'s broad `except Exception` (`gemma_dataset_harvester.py` `_llm_fetch`) converts it into a `("GEMMA_ERROR", …)` result, so the datasets are silently mis-recorded and the assertion never reaches the test. The pinning test asserts only (a) that `check_freshness` was called at least once and (b) that `FRESHNESS_STRATEGIES` is unchanged — **neither of which changes** — so the test stays green while the very property it advertises ("check_freshness is only ever called from the coordinator thread", test docstring :611-616) is violated.

Contrast: the other four thread-safety pins are genuinely load-bearing (M1 DB, M2 staging, M4 wiring, M5 pool-lifetime all **detected**).

**REQUIRED CHANGE (tests/test_remediation_r14.py, this task's own new file):**
1. In `test_check_freshness_runs_on_coordinator_and_table_frozen`, **record** the offending thread instead of asserting inside the spy, e.g.
   `off_thread = []` … `if thread is not threading.main_thread(): off_thread.append(thread.name)` … and after the harvest `assert off_thread == []`; and
2. add an outcome assertion so a swallowed worker exception cannot hide the violation, e.g. `assert res["datasets_harvested"] == 1` and the dataset row's status is `"HARVESTED"` (today the mutated run yields `GEMMA_ERROR` / `datasets_harvested == 0`).
3. Re-run the M3 mutation against the strengthened test and paste the result into the iteration-2 report (the pin must now FAIL on M3 and still PASS on the unmutated module).

*Recommended (same pattern, robustness only — not required):* `test_staging_writers_stay_on_the_coordinator_thread` currently detects an off-thread staging write only indirectly, via `res["datasets_harvested"] == 6` (the thread assertion is swallowed the same way). Recording the violating thread name there too would make the detection direct rather than incidental.

### F2 — the timeout-boundedness claim is inaccurate (truthfulness)

**Evidence** (`R-14_iter1_timeout_bound_probe_out.txt`, real sockets, real `_gemma_chat_completion`):

```
(a) delayed-body : raised TimeoutError after 0.31s     (timeout 0.3 s)   -> bounded, as claimed
(b) trickled-body: raised TimeoutError after 0.90s     (timeout 0.3 s)   -> 3x the configured timeout
```

`urllib.request.urlopen(req, timeout=T)` installs T as the **socket** timeout (`http.client` → `sock.settimeout(T)`), which bounds each individual socket operation, not the total duration of the call. A server that keeps trickling bytes (each chunk within T) keeps the call alive indefinitely. Consequently these two shipped claims are not true as written:

* module :634-637 — "The repair retry … gets its own EQUAL budget, **so one verdict costs at most 2 x timeout wall-clock**." — a single call can already exceed 2 × T (measured 3 × T) and is unbounded in principle.
* module `_run_jobs` :3196-3204 — "…**cannot hang past its own transport bound** … **every future completes by construction**, so the join at context-manager exit always returns." — a trickling endpoint can hold a future open past the timeout, so the `shutdown(wait=True)` join is not guaranteed to return promptly and the "no wedge" property does not hold as stated.

This is **not a regression** (the pre-R-14 code had the same `timeout=60` literal and the same per-operation semantics) and no behaviour change is required — but the acceptance/claim text must not overstate the bound.

**REQUIRED CHANGE (`gemma_dataset_harvester.py`, comments/docstrings only):**
* Correct the `GEMMA_TIMEOUT_SECONDS` comment and the `_run_jobs` docstring to state that the value is urlopen's **per-socket-operation** timeout (connect + each recv), that it bounds a *stalled* endpoint (which is the pre-R-14 behaviour and the intended use), and that a server which trickles its response can keep a call alive beyond the timeout — so "≤ 2 × timeout wall-clock" / "every future completes by construction" must not be asserted.
* Keep the honest DNS caveat already present (:1202-1213) and, if desired, keep the empirical evidence in the test docstring.

---

## 6. FLAGS for the auditor (non-blocking, no change required for this iteration)

* **FL-1 — `workers=1` is the shipped default**, so a default run is exactly serial (1.0×). The ≥3× acceptance is demonstrated only with `--workers 4`. Documented deviation (module :641-652), rationale = library callers inject single-threaded doubles. Owner's call.
* **FL-2 — simulation methodology.** The live endpoint is unavailable here (no `datasets` package, no Gemma endpoint), so the acceptance is proven by a latency-injected simulation through the real `run()` machinery. Margin is thin: ratio = (S+F)/(S/4+F) ≥ 3 requires **F ≤ S/8 ≈ 2.1 s**; measured F ≈ 1.49 s (40 % headroom). A slower CI box (slower fsync/compaction) could push the repo's own `assert ratio >= 3.0` under 3.0 → flaky CI. The coder disclosed the Amdahl band.
* **FL-3 — CI cost.** `tests/test_remediation_r14.py` alone = 30.5 s, of which the speed test = **25.0 s** (durations artifact). Whole suite 47 s.
* **FL-4 — the `RUN_PARALLEL_SETTINGS` seam is process-global and sticky.** Measured (`R-14_iter1_seam_probe_out.txt`): a direct `harvest_category(...)` with `workers` omitted creates **0 pools** before any `run()` in the process, but **3 pools** after a `run(--workers 4)` — i.e. the module's `fetch_top_datasets` docstring clause "direct callers default to the exactly-serial baseline" is inaccurate after any `run()` in the same process. Two concurrent `run()` calls in one process race on the seam (observed: both legs saw `workers=8`, last-writer-wins). Recommend one docstring clause ("direct callers inherit the last `run()`'s setting once `run()` has run in this process").
* **FL-5 — the timeout knob governs the Gemma HTTP calls only**; discovery (Hub) and preview streams keep their own transport semantics with no timeout. Disclosed in the module docstring; the task row's "per-call timeout" is arguably broader.
* **FL-6 — preview rows stay in memory** (≤3 rows × top_k candidates per category) from the preview phase to the row loop. Bounded and documented.
* **FL-7 — the same `HfApi` object is used by the 3 concurrent discovery jobs** (`_fetch_rank_source(api, …)`). Thread-safety of the hub client is the hub's contract; the module neither serialises nor documents it.
* **FL-8 — pool churn**: 3 pools per category (~21 per 7-category run); 28 distinct worker threads observed for 28 LLM calls (no thread reuse across phases/categories).
* **FL-9 — the R-11 "workers receive an immutable per-category strategy mapping" clause is satisfied VACUOUSLY** (no worker consults freshness at all). Declared by the coder; the substitute behavioural pins are weaker than advertised — see F1.
* **FL-10 — the repo's determinism test compares the state DB with `sorted(repr(row) …)`**, i.e. order-insensitively, so it cannot detect a DB row-order divergence (my own independent comparison also used ORDER BY; the raw-rowid probe showed the orders match in the mixed-verdict scenario). The coder's report phrase "fully byte-identical incl. ordering" therefore holds for corpus/staging/manifest, and for the DB only modulo row order.
* **FL-11 — `qa_qc/probe_findings.py`**: worktree CRLF vs HEAD blob LF (pre-existing, mtime 2026-11-27 11:28, git reports it unmodified, content identical after CR-strip). R-16 already carries "normalize the probe file to LF at baseline"; not attributed to R-14.

---

## 7. Commands run (all from the repo root)

```
python -m pytest tests -v                                     # 579 passed, 1 skipped
$env:PYTHONPATH=<r15_stub_site>; python -m pytest tests -v     # 580 passed
python -m pyflakes gemma_dataset_harvester.py tests             # 0 findings
python qa_qc/probe_findings.py                                  # 13 INFO / 0 confirmed
$env:PYTHONPATH=<stub>; python qa_qc/probe_findings.py          # byte-identical
python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q ; coverage report -m
python qa_qc/reports/R-14_iter1_verify.py                       # sections A-I: OVERALL PASS
python qa_qc/reports/R-14_iter1_mutate.py                       # M1..M5 + CTRL: M3 NOT detected
python qa_qc/reports/R-14_iter1_falsify.py                      # 20 failed, 2 passed @ 2ce1cf4
python qa_qc/reports/R-14_iter1_eol_bytes.py                    # EOL / blob-hash / byte wall
python qa_qc/reports/R-14_iter1_seam_probe.py                   # seam stickiness / reentrancy
python qa_qc/reports/R-14_iter1_timeout_bound_probe.py          # socket-timeout semantics
python qa_qc/reports/R-14_iter1_freshness_pin_probe.py          # F1 root-cause diagnosis
python qa_qc/reports/R-14_iter1_db_order_probe.py               # raw DB row order serial vs parallel
```

## 8. Artifact index (all under `qa_qc/reports/`)

`R-14_iter1_qa.md` (this report) · `R-14_iter1_module.diff` · `R-14_iter1_pytest_default.txt` · `R-14_iter1_pytest_stub.txt` · `R-14_iter1_probe_default.txt` · `R-14_iter1_probe_stub.txt` · `R-14_iter1_coverage_run.txt` · `R-14_iter1_coverage_report.txt` · `R-14_iter1_eol_bytes.py` / `_out.txt` · `R-14_iter1_verify.py` / `_out.txt` · `R-14_iter1_mutate.py` / `_out.txt` · `R-14_iter1_falsify.py` / `_out.txt` · `R-14_iter1_seam_probe.py` / `_out.txt` · `R-14_iter1_timeout_bound_probe.py` / `_out.txt` · `R-14_iter1_freshness_pin_probe.py` / `_out.txt` · `R-14_iter1_db_order_probe.py` / `_out.txt` · `R-14_iter1_schema_dump.py` · `R-14_iter1_inspect_speed_db.py`

**No source or test file was modified by this verification pass.**
