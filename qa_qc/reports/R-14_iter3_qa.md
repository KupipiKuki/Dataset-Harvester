# R-14 — QAQC verification (iteration 3, final; scoped re-verification of auditor RC1/RC2/RC3)

**Task (AUDIT_REPORT.md §6, verbatim):**
> R-14 | **P2** | Parallel discovery/schema-mapping with `ThreadPoolExecutor` (configurable workers, per-call timeout) | Opt-5 | 1 dd | Full 7-category run wall-clock reduced ≥ 3× against serial baseline with identical outputs (byte-diff modulo ordering)

**Verifier:** QAQC (minimax-m3.1-flash) — independent of the coder (glm-5.3).
**Repo:** `O:\Data\Programming\Github\Dataset Harvester`
**State at verification start:** HEAD `2ce1cf44f5c784bcec4e290776d8ef4d61d65ec0` (R-15).
**Tree:** `M gemma_dataset_harvester.py` (738+/155−), `?? tests/test_remediation_r14.py` (63 582 B, CR=0, 22 tests, 95 assert statements), `?? qa_qc/reports/R-14_iter3_*` artifacts.
**Scope of this iteration:** re-verify auditor **RC1** (RUN_PARALLEL_SETTINGS/FRESHNESS_STRATEGIES hermeticity), **RC2** (sticky-inheritance prose truthfulness), **RC3** (state-DB physical-order determinism pin) + the standing battery / scope / regression gates.

**Verdict: PASS** — all three auditor RCs are genuinely closed (independently mutation-proved, not merely green), the module delta is provably prose-only, the full battery is green in both worlds, and scope is clean. **Six flags** (non-blocking) are carried to the auditor, including my formal ratification of the `hasattr` guard and one *placement* inaccuracy in the coder's report (the shipped artefacts are truthful).

---

## 0. Summary

| # | Class | Item | Verdict |
|---|-------|------|---------|
| **RC1** | auditor | hermeticity of the two `run()`-owned process-global seams | **CLOSED — load-bearing, proven by 4-variant mutation + a cross-file witness** |
| **RC2** | auditor | "direct callers default to the exactly-serial baseline" was untrue | **CLOSED — 4 regions rewritten; all 13+6 declaration-table sites re-read and empirically verified true** |
| **RC3** | auditor | state-DB comparison was a sorted multiset while the prose claimed "INCLUDING ORDERING" | **CLOSED — physical `rowid` order, 6-status guard in both legs, non-vacuity proven by a module mutation** |
| BEH | gate 4 | behaviour change beyond prose | **NONE** — 0 code-token deltas, AST-identical (both neutralisation methods), 4 changed regions = prose only |
| BAT | gate 5 | full battery | **GREEN** — 579+1 / 580 / pyflakes 0 / probes 13×INFO 0/13 both worlds (byte-identical to my iter-2 baselines) / coverage 1508-12-99 % / EOL clean / falsify 20F-2P |
| SCP | gate 6 | scope | **CLEAN** — exactly 2 task surfaces + report artifacts; worktrees pruned; stash empty; no scratch in repo |
| REG | gate 7 | regression on the leak class | **NONE** — no probe flipped; frozen wall 21/23 (2 pre-existing CRLF, FL-11); cross-file leak now closed *and* proven closed |
| FL-1…FL-11 | flags | carried forward | FL-4 (sub-claim) and FL-10 **CLOSED**; FL-2 ratio **3.26×**; the rest unchanged |
| NEW-F1…NEW-F6 | flags | new this iteration | 6 items for the auditor (below) |

---

## 1. Mandatory battery — all independently re-run

### 1.1 Full suite — default world
```
$ python -m pytest tests -v
579 passed, 1 skipped in 46.51s          (exit 0)
```
artifact `qa_qc/reports/R-14_iter3_pytest_default.txt` — matches the coder's 579+1.

### 1.2 Full suite — external-auditor importable (stub world)
```
$ $env:PYTHONPATH="C:\Users\jmc53\AppData\Local\Temp\opencode\r15_stub_site"; python -m pytest tests -v
580 passed in 47.48s                     (exit 0)
```
artifact `R-14_iter3_pytest_stub.txt` — matches the coder's 580.

### 1.3 pyflakes
```
$ python -m pyflakes gemma_dataset_harvester.py     -> (no output)   rc=0
$ python -m pyflakes tests                          -> (no output)   rc=0
```
Zero findings.

### 1.4 Probes — both worlds, per-line
```
$ python qa_qc/probe_findings.py                      # default
$ $env:PYTHONPATH=<stub>; python qa_qc/probe_findings.py # stub
... 13 x [INFO] ...
PROBES COMPLETE: 0/13 suspected defects confirmed.
```
artifacts `R-14_iter3_probe_default.txt`, `R-14_iter3_probe_stub.txt`.
sha256 of **all four** files (iter-3 default, iter-3 stub, **my iter-2 default, my iter-2 stub**) =
`62164682B1DD0E40B22B98DE07F7BC52B995492A8E2526A9300D09CB5218F15A` → **byte-identical to my iter-2 baselines; no probe flipped, no regression.**
No probe is mapped to R-14 (mapping unchanged: P1a/P1b/P1c/P4/P6→R-1/R-3/R-2, P2a/P2b→R-10, P3→R-7, P5→R-5, P8→R-4).

### 1.5 Coverage
```
$ python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q   # 579 passed, 1 skipped
$ python -m coverage report -m
gemma_dataset_harvester.py    1508     12    99%   183-184, 193-194, 205-206, 211-212, 2452, 2490, 5042, 5046
TOTAL                         1508     12    99%
```
artifact `R-14_iter3_coverage_report.txt`. Stmt count **1508** (unchanged — prose adds no statements), Miss **12**, Cover **99 %** — exactly as claimed. The miss-line numbers shift vs my iter-2 record (`2444, 2482, 5020, 5024`) by **+8, +8, +22, +22** — i.e. purely by the comment/docstring insertions of the 4 rewritten regions, no new executable lines. `.coverage` **deleted** afterwards (`Test-Path .coverage → False`).

### 1.6 EOL / blob-hash / byte-identity wall
artifact `qa_qc/reports/R-14_iter3_byte_wall_out.txt` (my iter-2 wall script, re-run unmodified)

| file | worktree bytes | CR | LF | `git hash-object` == sha1(LF blob) |
|---|---|---|---|---|
| `gemma_dataset_harvester.py` | 246 264 | **0** | 5 046 | **True** (`d5ef00108753e26c77119421618c1a3c126491c6`) |
| `tests/test_remediation_r14.py` | 63 582 | **0** | 1 354 | **True** (`dc1a5383b240be69b5e0583675971380ad04cc72`) |

Frozen paths — **21 of 23 byte-identical to HEAD** (all 16 test files incl. `tests/conftest.py`, `categories.yaml`, `requirements.txt`, `README.md`, `AUDIT_REPORT.md`, `REMEDIATION_PLAN.md`).
The 2 exceptions are the **pre-existing CRLF worktree copies** (FL-11, unchanged, not attributable to R-14):
* `qa_qc/probe_findings.py` — CR=235 / 12 869 B, content identical after CR-strip, git-unmodified, mtime **2026-11-27 11:28** (identical to my iter-1 and iter-2 records).
* `Dataset_Harvester_planning reference.md` — CR=71 / 7 158 B, content identical after CR-strip, git-unmodified, mtime **2026-11-27 16:12**.

### 1.7 Falsification (new tests must fail against pre-fix HEAD)
artifact `qa_qc/reports/R-14_iter3_falsify_guard_out.txt`

```
F0 BASELINE (shipped test file at HEAD 2ce1cf4) : passed=2 failed=20 errors=0   rc=1
F1 GUARDLESS (hasattr guard removed)             : passed=0 failed=0  errors=22 rc=1
S0 SHIPPED module + shipped file                 : 22 passed
S1 SHIPPED module + guardless file               : 22 passed      <- the guard is DEAD CODE there
```
The 2 passers at HEAD are exactly the declared fences (`test_fence_compaction_enumeration_is_sorted`, `test_fence_serial_run_summary_shape_unchanged`) → the **20F/2P profile is preserved exactly**.

### 1.8 Speed / determinism spot
artifact `qa_qc/reports/R-14_iter3_r14_file_out.txt`
```
$ python -m pytest tests/test_remediation_r14.py -v -s --durations=5
R-14 sim: serial 19.01s vs parallel 5.83s -> ratio 3.26x (28 LLM calls @ 550ms, workers=4)
22 passed in 28.89s
  24.85s call  test_full_seven_category_run_parallel_speedup
   1.53s call  test_serial_vs_parallel_outputs_byte_identical
```
**Measured ratio 3.26× ≥ 3.0** (iter-1: 3.18–3.23×; iter-2: 3.25×) — FL-2's ≈40 % headroom is unchanged. The r14 file's wall-clock matches the coder's "22 green ~29 s".

---

## 2. RC1 — hermeticity of the two `run()`-owned seams (**CLOSED**)

### 2.1 What the coder shipped (read, `tests/test_remediation_r14.py:167-211`)
```
:167  @pytest.fixture(autouse=True)
:168  def _hermetic_run_owned_seams():
...
:204      parallel_snapshot = dict(getattr(gh, "RUN_PARALLEL_SETTINGS", {}))
:205      freshness_snapshot = dict(gh.FRESHNESS_STRATEGIES)
:206      yield
:207      if hasattr(gh, "RUN_PARALLEL_SETTINGS"):
:208          gh.RUN_PARALLEL_SETTINGS.clear()
:209          gh.RUN_PARALLEL_SETTINGS.update(parallel_snapshot)
:210      gh.FRESHNESS_STRATEGIES.clear()
:211      gh.FRESHNESS_STRATEGIES.update(freshness_snapshot)
```
The ad-hoc `_restore_freshness_table` helper is **gone** (grep: no such symbol remains in the file); the fixture now covers **both** seams and **every** test in the module. The RC1 self-diagnosing precondition assert is the **first statement** of `test_default_path_constructs_no_pool` (`:421 assert gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}`).

### 2.2 Gate (i) — the auditor's EXACT repro pair → green
```
$ python -m pytest tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup \
                     tests/test_remediation_r14.py::test_default_path_constructs_no_pool -v
2 passed in 24.90s
```
artifact `R-14_iter3_repro_pair_out.txt`. (Was: `assert [3, 4, 4] == []`.)

### 2.3 Gate (ii) — mutation-proof: the fixture is the cause of green, not luck
artifact `qa_qc/reports/R-14_iter3_rc1_mutation_out.txt` (my own harness, 4 variants of a scratch copy of the test file; each runs the auditor's repro pair in that order):

| variant | result |
|---|---|
| **V0 CONTROL** (verbatim copy) | rc=0 — **2 passed** |
| **V1 NOFIX** (autouse fixture disabled) | rc=1 — **FAILED**: `assert gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}` → `AssertionError: assert {'workers': 4...imeout': 60.0} == {'workers': 1...imeout': 60.0}` (the seam really is 4 — the leak is real) |
| **V2 NOFIX+NOPRE** (fixture disabled **and** the precondition assert removed) | rc=1 — **FAILED**: `assert constructed == []  # serial inline: zero pools` → **`AssertionError: assert [3, 4, 4] == []`** ← the auditor's original signature, reproduced exactly |
| **V3 FIX-NOASSERT** (fixture on, precondition assert removed) | rc=0 — **2 passed** → the *fixture*, not the precondition assert, is what makes the pair green |

⇒ **The fixture is load-bearing.** The green is not luck, not an assertion artefact, and not order-dependent.

### 2.4 Gate (iii) — restore semantics, and the cross-file (not just intra-file) effect
The auditor's RC1 concern was a *seam leak across tests*. I proved it with an **injected witness** (scratch tree only — no repo file touched):
`qa_qc/reports/R-14_iter3_leak_class_out.txt`
```
L0 fixture ON  (shipped)          -> 4 passed        (r15's witness sees {workers: 1, llm_timeout: 60.0})
L1 fixture OFF (pre-fix behaviour) -> 1 failed, 3 passed
    E   AssertionError: seam leaked across files: {'workers': 4, 'llm_timeout': 60.0}
```
i.e. **without** the fixture the leak crosses the file boundary into r15; **with** it, it does not.

Quantified census of every *direct* `harvest_category` / `fetch_top_datasets` call in the whole suite (module instrumented in a scratch tree; `run()`-internal calls excluded by caller file) —
`qa_qc/reports/R-14_iter3_directcall_census_out.txt`:
```
S0 shipped (fixture ON)  : direct calls with workers==4 : 1   (r14's own explicit workers=4 call)
                            direct calls with workers==1 : 223
S1 fixture OFF (pre-fix) : direct calls with workers==4 : 33  (8 in r14, 25 in r15)
                            direct calls with workers==1 : 185
```
⇒ pre-fix, **25 of r15's direct calls silently took the parallel path**; post-fix, **zero**. The defect class the fixture docstring describes is real and is closed.

**Double-restore conflict:** none. `r11` and `r15` each own a *module-local* autouse `_restore_freshness_strategies` fixture (`r11:121-130`, `r15:108-122`); r14's new fixture is likewise module-local, so the three never nest and never restore each other's snapshot. Both orders are green:
```
$ pytest tests/test_remediation_r14.py tests/test_remediation_r15.py -q   -> 115 passed, 1 skipped
$ pytest tests/test_remediation_r15.py tests/test_remediation_r14.py -q   -> 115 passed, 1 skipped
$ pytest tests/test_remediation_r14.py tests/test_remediation_r9.py  -q   -> 44 passed   (both orders)
```
Also: `r14`'s own `test_check_freshness_runs_on_coordinator_and_table_frozen` snapshots the table itself (`:722`) and asserts it unchanged (`:755`) — consistent with the fixture (which restores at teardown, after the test's own assertions).

### 2.5 Gate (iv) — the `hasattr` guard: **RATIFIED (accept)**
Evidence (`R-14_iter3_falsify_guard_out.txt`):
* Without the guard, the fixture's `dict(gh.RUN_PARALLEL_SETTINGS)` raises `AttributeError` at HEAD 2ce1cf4 → **all 22 tests ERROR** (`22 errors / 0 passed`, rc=1) — precisely the coder's declared consequence (their phrase "22F/0P, fences flip to errors"; the exact count is **22 ERRORS**, not 22 failures — a terminology slip in their report only).
  Without the guard the two *declared fence* tests (`FENCE (passes on pre- and post-fix sources)`) would no longer pass on the pre-fix source → the fence property the file itself declares would be destroyed, and the mandated falsification profile 20F/2P would become 22E/0P.
* On the shipped module the guard is **dead code**: shipped module + shipped file → 22 passed; shipped module + **guardless** file → 22 passed (identical). The guard therefore cannot mask any defect in the shipped configuration.
* The seam value is **independently hard-pinned** twice in the file (`:350` in `test_shipped_defaults_are_the_serial_baseline`, `:421` in `test_default_path_constructs_no_pool`), so a seam-shape change is diagnosed loudly rather than silently absorbed by the guard.
* `FRESHNESS_STRATEGIES` needs no guard (it predates R-14) — verified: the guardless run at HEAD produces *errors*, not failures, i.e. the `AttributeError` comes only from the R-14 seam.

**My ratification call for the auditor: ACCEPT the guard.** It is a test-harness compatibility shim, it is provably inert on the shipped module, and it preserves the file's own declared falsification contract (20F/2P + two fences that pass pre-fix). Alternative (dropping the guard) would be a *worse* state: the fences would error at HEAD and the falsification profile would change.

---

## 3. RC2 — the sticky-inheritance prose (**CLOSED**)

### 3.1 The four rewritten regions (my own line-diff, not the coder's)
`qa_qc/reports/R-14_iter3_behavior_proof_out.txt` §2 — exactly **4** changed regions between the iter-2 bytes and now:

| region | content |
|---|---|
| module :663-672 | `DEFAULT_HARVEST_WORKERS` comment — "STICKY INHERITANCE, stated honestly (auditor R-14 iter-3 RC2) … a DIRECT caller … inherits whatever the most recent run() in this process wrote there" |
| module :3260-3267 | `_run_jobs` docstring — "the resolved-to-1 path … is the exactly-serial baseline … (A caller is on this path because it RESOLVED to 1 — explicit argument or an untouched seam; a direct caller that sticky-inherited a larger run() value is on the pool path above, not here.)" |
| module :3350-3357 | `fetch_top_datasets` docstring — "STICKY INHERITANCE … a direct caller that omits `workers` inherits the most recent run()'s setting in this process … A fresh process, or one where run() has not been entered, resolves to the serial baseline." |
| module :3561-3569 | `harvest_category` resolution comment — "… and then STICKY (auditor R-14 iter-3 RC2): run() rewrites it once per entry, so a direct call made AFTER a run() inherits that run's values" |

Matches the coder's declaration (`fetch_top_datasets` docstring, `DEFAULT_HARVEST_WORKERS` comment, `harvest_category` comment, `_run_jobs` sweep hit) **exactly** — no fifth region, no missing region.

### 3.2 The declaration table — independently recounted
* `'serial baseline'` sites in the module: **13** — module `:672, 1244, 3242, 3251, 3261, 3337, 3351, 3357, 3527, 3561, 4003, 4831, 4855` → **matches the coder's "13"**.
* `'direct caller'` sites: **6** — module `:666, 1498, 3266, 3353, 3567, 3601` → **matches the coder's "6"**.

### 3.3 Every surviving claim re-read and judged — all TRUE now

| # | site | claim | truthful? | how verified |
|---|---|---|---|---|
| 1 | :672 | "A fresh process, or one where run() has never been entered, resolves to this serial baseline." | ✅ | the seam is initialised to `{workers: DEFAULT_HARVEST_WORKERS=1, llm_timeout: GEMMA_TIMEOUT_SECONDS=60.0}` at `:686-689` |
| 2 | :1244 | "Discovery and preview streams keep their own transport semantics … exactly as in the serial baseline — this knob governs the Gemma HTTP calls only." | ✅ | `--timeout` reaches only `urlopen` in `_gemma_chat_completion` (`:1224/:1278`); the preview/discovery paths are untouched |
| 3 | :3242 / :3251 | "the loader's transport semantics exactly as the serial baseline did" / "the same exposure the serial baseline had on this same urlopen site" | ✅ | unchanged code (AST-identical to iter-1) |
| 4 | :3261-3267 | "workers <= 1 … executes inline with NO pool at all … (a direct caller that sticky-inherited a larger run() value is on the pool path above, not here)" | ✅ | `_run_jobs` `:3269-3275`: `workers <= 1 → [job() for job in jobs]`, no executor |
| 5 | :3337 | "byte-identical to the serial baseline" (merge) | ✅ | merge walks `RANK_SOURCES` in fixed order (`:3371-3385`) |
| 6 | :3350-3357 | the sticky-inheritance statement | ✅ | **empirically true** — my census (§2.4): post-fix 0 direct calls with workers=4; pre-fix 33 |
| 7 | :3527 | "is applied by record_result exactly as in the serial baseline" | ✅ | unchanged code |
| 8 | :3561-3569 | "a direct call made AFTER a run() inherits that run's values" | ✅ | `run()` writes the seam at `:4920-4921`; measured `{'workers': 4, …}` leaking to r15 (L1) |
| 9 | :4003 | "Candidate order is preserved, so content-claim attribution is byte-identical to the serial baseline" | ✅ | phase-4 loop walks `plans` in candidate order (`:4004`) |
| 10 | :4831 | "--workers 1 (the default) executes the same phased pipeline INLINE on the coordinator thread — the exactly-serial baseline." | ✅ | argparse default `DEFAULT_HARVEST_WORKERS = 1` (`:4852`); `run()` rewrites the seam from the CLI flags at entry |
| 11 | :4855 | argparse help "1 = exactly the serial baseline (default: 1)" | ✅ | user-facing statement about the CLI default — true |
| 12 | :1498 / :3601 | "direct callers get the same loud failure instead of a silent default" (`derive_max_chars`) | ✅ | `ValueError` raised at `:1502` |

**Independent sweep for a surviving unconditional-serial claim:** `grep -i "defaults to|default to|by default"` over the module returns only the **unrelated** `seq_len` sites (`:96`, `:4506`); `grep "direct callers default|direct caller.*serial baseline"` returns **no** site. ⇒ **No site still claims an unconditional serial baseline for direct callers.** (This was the auditor's RC2 charge; it is closed.)

---

## 4. RC3 — the state-DB determinism pin (**CLOSED**)

### 4.1 The new `dump_db` — genuinely unsorted, rowid included, times stripped
`tests/test_remediation_r14.py:1291-1312`
```
:1291  def dump_db(db_path: str) -> Dict[str, List[str]]:
:1296          rows = conn.execute(f"SELECT rowid, * FROM {table}").fetchall()
:1297          result[table] = [repr(row) for row in rows]
:1304  def strip_times(text: str) -> str:
:1305      return re.sub(r"'\d{4}-\d{2}-\d{2}T[^']*'", "'<TS>'", text)
:1308  assert [strip_times(r) for r in db_s[table]] == [strip_times(r) for r in db_p[table]]
```
* **unsorted** — no `ORDER BY`, no `sorted()`; **rowid** is the first selected column and therefore part of every compared element; **strip_times** applied element-wise to *both* sides (consistent).
* **table coverage is complete**: the 5 compared tables (`harvested_datasets, schema_map_cache, content_index, content_category, harvest_meta`) are **exactly** the 5 tables the schema creates (`grep "CREATE TABLE" → :723, :746, :762, :776, :813`).
* **`sorted()` sweep**: 0 occurrences inside the DB-comparison region (`:1291-1314`); the file's 6 `sorted(` uses are 2 staging-file-name enumerations (a set comparison, legitimate), 1 inside the guard's *error message*, and 3 in the unrelated compaction fence test. **No sorting lurks in the comparison.**
* The manifest comparison is a **parsed-dict** comparison (`manifest_s == manifest_p` at `:1271`) — matching the header's wording "the manifest as parsed dicts" ✓.

### 4.2 The mixed catalog and the six-status guard — non-vacuous in BOTH legs
`_MIX_KINDS = ("ok", "blocked", "ok", "empty", "loaderr", "boom", "reject", "ok")` (`:1058`), 8 candidates/category, `top_k=4` (each rank source sees `top_k*2 = 8`).
* **Both legs produce exactly the six statuses** (measured on the real DBs):
  `state-sim-serial.yaml.db → ['EMPTY_DATASET','GEMMA_ERROR','HARVESTED','LICENSE_BLOCKED','LOAD_ERROR','REJECTED_BY_GEMMA']` and **identically for** `state-sim-par.yaml.db` ✓.
* **The guard is load-bearing** — three independent mutations of `_MIX_KINDS`, each of which makes the shipped test FAIL at the guard (`:1281`):
  drop `boom` → `did not exercise the full status matrix: ['EMPTY_DATASET','HARVESTED','LICENSE_BLOCKED','LOAD_ERROR','REJECTED_BY_GEMMA']`;
  drop `blocked` → `… ['EMPTY_DATASET','GEMMA_ERROR','HARVESTED','LOAD_ERROR','REJECTED_BY_GEMMA']`;
  drop `reject` → `… ['EMPTY_DATASET','GEMMA_ERROR','HARVESTED','LICENSE_BLOCKED','LOAD_ERROR']`.
  artifact `R-14_iter3_rc3_sixstatus_out.txt`.
* The guard's loop covers both legs literally: `for leg in ("state-sim-serial.yaml.db", "state-sim-par.yaml.db")` (`:1277`).

### 4.3 NON-VACUITY of the ordering pin — **the pin IS cheaply mutable, and it bites**
The auditor asked whether a phase-order divergence can be forced. **It can.** My mutation (scratch copy of the module only): in the parallel leg (`resolved_workers > 1`) the **phase-1** pre-row-loop records (`LOAD_ERROR` / `EMPTY_DATASET`) are deferred to just before phase 4; the serial leg is untouched. Effect: the parallel leg's `rowid` sequence differs from the serial leg's, the **multiset is identical**, the corpus/staging files are **identical** (phase-1 outcomes write no corpus rows) and the manifest is **identical** (it reads rows `ORDER BY dataset_id`) — so the *only* observable difference is the state-DB physical order.

```
shipped test vs MUTATED module: rc=1
E   AssertionError: state table harvested_datasets differs between serial and parallel
    (physical rowid order; first divergence: 0)
```
artifact `R-14_iter3_rc3_nonvacuity_out.txt`. And the decisive comparison, on the **same** two DBs:

| comparison | result on the mutated data |
|---|---|
| **shipped** physical comparison (`SELECT rowid, *`, no sort) | **FAIL** (caught) |
| **old iter-1/iter-2** shipped comparison (`SELECT *` + `sorted(repr(row))`, my iter-1 FL-10 record) | **PASS** — blind to the order leak |

⇒ the RC3(a) upgrade is a **strict strengthening**, not a rename: it detects a class of divergence the previous multiset comparison could not see.

**The compared order is non-trivial** (the "not vacuous by construction" test). The serial leg's `harvested_datasets` rowid sequence, dumped from the real run:
```
rowid=  1 org/biology/m1    LICENSE_BLOCKED     <- phase 0 (candidate loop)
rowid=  2 org/biology/m3    EMPTY_DATASET       <- phase 1
rowid=  3 org/biology/m4    LOAD_ERROR          <- phase 1
rowid=  4 org/biology/m5    GEMMA_ERROR         <- phase 3
rowid=  5 org/biology/m0    HARVESTED           <- phase 4, candidate order
rowid=  6 org/biology/m2    HARVESTED
rowid=  7 org/biology/m6    REJECTED_BY_GEMMA
rowid=  8 org/biology/m7    HARVESTED
   (… then chemistry m1..m7 in the same phase-grouped pattern)
```
This is **phase-grouped and NOT candidate order** (candidate order would be m0,m1,…,m7) — exactly what the test's docstring (`:1211-1215`) and the module docstring (`:138-141`) disclose. So the physical comparison is over a genuinely non-trivial ordering, and the module's own disclosure is **true**.

### 4.4 Prose now matches the code
* Test header `:23-47`: "every state-DB table in **PHYSICAL row order** (`SELECT rowid, *`, **NO sorting** …); the old comparison sorted each table's rows, an order-insensitive multiset, while this header claimed INCLUDING ORDERING" — **accurate** (the iter-2 header did claim "INCLUDING ORDERING"; the iter-2 code did sort).
* Test docstring `:1199-1218`: "…and state-DB tables equal in PHYSICAL row order — `SELECT rowid, *` per table, NO sorting, times stripped", "the old comparison sorted each table, i.e. an order-insensitive multiset", "the rowid sequence is phase-grouped … NOT candidate order, so the comparison is non-vacuous", "Feasibility was measured before the pin was strengthened (qa_qc/reports/R-14_iter3_db_physical_order_probe.py …)" — **all accurate**; I independently confirmed the feasibility claim with my own mutation.
* The coder's feasibility probe (`R-14_iter3_db_physical_order_probe_out.txt`) reports `physical_equal=True` for all five tables in **both** scenarios (A: all-success, B: mixed) — consistent with my independent measurement.
* The **speed test catalog is untouched** (all-success `_sim_catalog_and_streams`) ✓; the mixed catalog is used only by the determinism test ✓.

---

## 5. Behaviour-change proof — replicated independently (gate 4)

**The iter-2 baseline was authenticated first** (the coder's snapshot at `%TEMP%\opencode\r14_iter3\iter2_final_module.py`):
```
blob  = 7330fa410d4bae034d839699a46d0ef944738ad2   == MY iter-2 recorded blob  ✔
bytes = 244771                                     == MY iter-2 recorded size  ✔
CR=0  LF=5024                                                (my iter-2 record)  ✔
```
artifact `R-14_iter3_behavior_proof_out.txt` — my own implementation, not the coder's script:

| layer | result |
|---|---|
| line-level diff iter-2 → iter-3 | **4 regions**, all prose (2 comments, 2 docstrings) |
| token-stream diff (COMMENT/format excluded) | filtered 15 916 = 15 916; **4 differing STRING tokens, all at docstring positions** (`_run_jobs` ×2, `fetch_top_datasets` ×2); **0 CODE-token deltas** |
| `ast.dump` with docstrings blanked (coder's method) | iter-2 `96ed488d…` == iter-3 `96ed488d…` → IDENTICAL |
| `ast.dump` with docstrings **removed** (**my own iter-2 method**, so the digest is comparable to my iter-2 record) | iter-2 `d88e6c04…` == iter-3 `d88e6c04…` == **my iter-2 recorded `d88e6c0497d7db8951279357a1ab2c8638a6defd`** → the **R-14 behaviour set is unchanged since iter-1** (which I audited end-to-end) |
| `git diff --numstat` vs HEAD | 738/155 now; my iter-2 record was 716/155 → **+22 / −0** — exactly the coder's claim |

⇒ **The module delta is comments/docstrings only.** No behaviour change beyond prose.

---

## 6. Scope check (gate 6)

```
$ git diff --name-only        -> gemma_dataset_harvester.py
$ git diff --numstat          -> 738  155  gemma_dataset_harvester.py
$ git status --porcelain (excluding qa_qc/reports artifacts)
 M gemma_dataset_harvester.py
?? tests/test_remediation_r14.py
```
* Exactly the **two expected surfaces**. No new behaviour file, no dependency change (`requirements.txt` byte-identical), no yaml change (`categories.yaml` byte-identical), no config/registry churn.
* The r14 test file is **net strengthening**: **95** line-start `assert` statements now (my iter-2 inventory recorded 93) — the two additions are the RC1 precondition assert (`:421`) and the RC3 six-status guard (`:1281-1284`); **every** assertion from my iter-1/iter-2 inventory is still present (spot-verified 10 of the load-bearing ones: `off_thread == []`, `datasets_harvested == 1`, `dataset_row(...)["status"] == "HARVESTED"`, `check_freshness was never consulted`, `constructed == []`, `max(constructed) == 4`, `ratio >= 3.0`, `manifest_s == manifest_p`, the `read_norm(out_serial…)` corpus comparison, the compaction-sorted fence). **No assertion was removed, relaxed or deleted.**
* **No scratch in the repo**: no `mutant_*` / `*.orig` / `*.rej` / `*.bak` / `*.tmp`; `.coverage` deleted; `.pytest_cache/` pre-existing and gitignored.
* **Worktrees pruned** (`git worktree list` → main worktree only), **stash empty**, `git worktree prune` a no-op.
* The only untracked additions are QAQC report artifacts (`R-14_iter3_*`) — **no source or test file was modified by this verification pass.**

---

## 7. Regression notes

* **Probes:** none mapped to R-14; 13/13 INFO in both worlds; the four probe outputs (iter-3 default/stub and my iter-2 default/stub) are **byte-identical** → no probe flipped, no regression.
* **Frozen suites:** 21/23 byte-identical to HEAD (the 2 exceptions are pre-existing CRLF copies, content-identical after CR-strip, git-unmodified, mtimes predating the R-14 session) → the 557 pre-existing run-level tests are untouched and green in both worlds.
* **Falsification:** 20F/2P at HEAD `2ce1cf4` → the new test file remains a genuine regression gate.
* **Ordering:** default alphabetical 579+1; r14→r15 115+1; r15→r14 115+1; r14→r9 44; r9→r14 44 — all green.
* **Leak class beyond r14:** r15 (and r2…r9) call `run()` and thus dirty `RUN_PARALLEL_SETTINGS`/`FRESHNESS_STRATEGIES`; **r14's fixture is module-local**, so it protects only the r14 module. Post-fix, r14's own `run(--workers 4)` no longer leaks at all (§2.4), and no other file ever writes a non-default `workers` value. The residual `FRESHNESS_STRATEGIES` dirtying by *other* files' `run()` calls is the **pre-existing R-11 class** (r11 and r15 restore it themselves; r12/r13 do not) — out of R-14's scope, flagged below.
* **Scratch-run artefact (not a regression):** in my scratch-tree experiments 7 tests fail — `r11::test_shipped_*` (5), `r8::test_categories_yaml_carries_documented_license_config`, `r9::test_validate_config_canary_on_shipped_categories_yaml`. All 7 read the **repo-root `categories.yaml`**, which does not exist in a copied scratch tree (they resolve it as `Path(__file__).parents[2]/categories.yaml`). They are artifacts of the copy, not defects of the shipped tree (the shipped tree's suite is 579+1 green).

---

## 8. FLAGS for the auditor (non-blocking — no change required for R-14)

Carried forward, re-verified where cheap:
* **FL-1 — `workers=1` is the shipped default**, so a default run is exactly serial; the ≥3× acceptance is demonstrated only with `--workers 4`. Owner's call. (Unchanged.)
* **FL-2 — simulation methodology / thin margin.** Measured ratio **3.26×** this iteration (iter-1: 3.18–3.23×; iter-2: 3.25×) — `assert ratio >= 3.0` holds with ≈40 % headroom on this box. (Unchanged.)
* **FL-3 — CI cost.** r14 file ≈29 s (speed test 24.9 s); whole suite ≈47 s. (Unchanged.)
* **FL-4 — `RUN_PARALLEL_SETTINGS` is a process-global sticky seam.** The *code* is unchanged (AST-identical to iter-1) and the seam is still sticky by design (owner's call) — **but the "direct callers default to the exactly-serial baseline" clause is now CLOSED**: every surviving statement is truthful and empirically verified (§3.3). **Sub-claim closed; the sticky-seam design itself remains.**
* **FL-5 … FL-9, FL-11** — unchanged (timeout scope, preview-row memory, `HfApi` thread-safety contract, pool churn, R-11 "immutable per-category strategy mapping" clause satisfied vacuously, CRLF probe file). FL-2/FL-3 numbers refreshed above.
* **FL-10 — "the repo's determinism test compares the state DB order-insensitively (`sorted(repr(row) …)`)"** → **CLOSED for R-14**: the r14 determinism test now compares physical `rowid` order and is proven to catch an order divergence the old comparison could not (§4.3). *Observation for the backlog:* r15's DB **migration** snapshot (`r15:1353-1364`) still compares with `ORDER BY 1, 2` — that test's purpose is schema migration, not determinism, so it is **not** the same defect class; a repo-wide "no order-insensitive DB comparison" grep-acceptance pin would be a reasonable future item.

New in this iteration:
* **NEW-F1 — `hasattr` guard ratification (my call: ACCEPT).** §2.5. Rationale: (a) it preserves the file's own declared falsification contract (20F/2P) and its two *fence* tests' "passes on pre- and post-fix sources" property — without it, HEAD gives **22 ERRORS / 0 passed**; (b) it is provably **dead code on the shipped module** (guardless == guarded == 22 passed), so it cannot mask a defect; (c) the seam value is independently hard-pinned twice (`:350`, `:421`), so a seam-shape change is diagnosed loudly. *Note for the record:* the coder's phrase "22F/0P" is precisely **22 ERRORS / 0 passed** — a terminology slip in the report, not in the code.
* **NEW-F2 — the "witness test pair" is not positioned *after* a run()-driven test in the default order (accuracy nit in the coder's report).** The two hard seam-value assertions live at `:350` (position **1**) and `:421` (position **5**), while the `run()`-driven tests are at positions **19-20** (`test_full_seven_category_run_parallel_speedup`, `test_serial_vs_parallel_outputs_byte_identical`) — so in the **default** file order those two assertions run *before* any `run()` in the file and do **not** themselves witness a restoration across a `run()`-driven test; they witness it only under the auditor's explicit repro order (speedup → default_path), where `:421` fires without the fixture (`{'workers': 4…} == {'workers': 1…}`, §2.3 V1). The **substance** (restoration proven, cross-file) holds and is proven twice: by the repro-order mutation (V1/V2/V3) and by my injected cross-file witness (L0/L1, §2.4). Only the coder's *positional* wording is off.
* **NEW-F3 — "every post-r14 direct call in the other files silently took the parallel path" is loose (accuracy nit in the fixture docstring).** Measured: pre-fix, **25 of r15's** direct calls took `workers == 4`; **0** in r2…r9 — because the next default-flag `run()` (r15's first real `gh.run`, `:1620`) rewrites the seam back to 1. Accurate wording would be "the post-r14 direct calls that precede the next default-flag `run()`". The claim's substance (the leak is real, cross-file, and silently switches other files' direct calls to the parallel path) is **demonstrated** (25 calls).
* **NEW-F4 — the ordering pin's mutability: RESOLVED.** It *is* cheaply mutable (my parallel-only phase-1 deferral), and the shipped test catches it (`state table harvested_datasets differs … physical rowid order`) whereas the old sorted comparison does not. No residual vacuity risk on this axis — the auditor's RC3(iii) question is closed with a positive answer, not a flag.
* **NEW-F5 — no in-repo cross-file witness for the `RUN_PARALLEL_SETTINGS` leak (backlog item).** `grep` over `tests/test_remediation_r15.py` for `ThreadPoolExecutor|RUN_PARALLEL|workers|thread` → **zero hits**; no other repo file asserts serial-thread behaviour. The leak class is therefore closed *only* by r14's own module-local fixture plus my injected witness. A durable fix would be a **suite-wide** autouse seam snapshot in `tests/conftest.py` (covering `RUN_PARALLEL_SETTINGS` **and** `FRESHNESS_STRATEGIES`) — recommended for R-16 / a follow-up task, not for R-14 (which must not touch the frozen `conftest.py`).
* **NEW-F6 — the `FRESHNESS_STRATEGIES` half of the leak class remains open repo-wide (pre-existing, out of scope).** Every `run()` call rewires the table; `r11` and `r15` restore it themselves, **`r12` and `r13` do not** — so their `run()` calls leave it dirty for later files. R-14's fixture does not (and cannot, being module-local) fix that. Same recommended remedy as NEW-F5.

---

## 9. Acceptance-criteria table

| # | Criterion (source) | Verdict | Evidence |
|---|---|---|---|
| AC-1 | "Full 7-category run wall-clock reduced **≥ 3×** against serial baseline" (AUDIT_REPORT §6 row R-14) | **MET** | `R-14 sim: serial 19.01s vs parallel 5.83s -> ratio 3.26x` (≥3.0), through the real `run()` machinery, 7 categories, shipped-yaml verifier semantics (`R-14_iter3_r14_file_out.txt`); speed test 24.85 s of the file's 28.89 s |
| AC-2 | "identical outputs (**byte-diff modulo ordering**)" — and the prose must not overclaim "INCLUDING ORDERING" (auditor RC3) | **MET (and strengthened)** | corpus/staging compared in byte order; manifest compared as **parsed dicts** (`:1271`); **all 5** state-DB tables compared in **physical `rowid` order, unsorted** (`:1291-1312`), times stripped; a module mutation proves the comparison catches a pure order divergence that the old sorted comparison missed (§4.3); the serial leg's rowid order is phase-grouped, not candidate order (§4.3) |
| AC-3 | "configurable workers, per-call timeout" (CLI knobs, `ThreadPoolExecutor`) | **MET** | `--workers`/`--timeout` parsed and loud-validated before any work (`:4869-4875`); `--workers 4` proven to build pools of 4 (`:451`), `--workers 1` builds **none** (`:443`); `--timeout` reaches `urlopen` only (`:1224/:1278`) |
| RC1 | hermeticity of the run()-owned seams (auditor) | **CLOSED** | repro pair 2 passed (§2.2); fixture mutation-proof V0/V1/V2/V3 (§2.3); cross-file witness L0/L1 + direct-call census (§2.4); restore semantics, no double-restore conflict, both orders green (§2.4); `hasattr` guard ratified with evidence (§2.5) |
| RC2 | truthful prose about the sticky-inheritance seam (auditor) | **CLOSED** | 4 regions, independently diffed (§3.1); 13+6 declaration-table counts independently reproduced (§3.2); all 12 distinct claims re-read and empirically verified true (§3.3); no surviving unconditional-serial claim (grep) |
| RC3 | non-vacuous, order-sensitive state-DB determinism pin (auditor) | **CLOSED** | physical `rowid` comparison, complete table coverage, zero `sorted()` in the region (§4.1); six statuses in **both** legs and three mutations proving the guard load-bearing (§4.2); ordering pin proven to catch a forced phase-order divergence that the old comparison misses (§4.3); prose matches code (§4.4) |
| G-3 | no behaviour change beyond prose | **MET** | iter-2 baseline authenticated against my own iter-2 record; 4 prose regions; 0 code-token deltas; AST identical under both neutralisation methods; my iter-2 digest `d88e6c04…` reproduced ⇒ behaviour set unchanged since iter-1 (§5) |
| G-4 | full battery | **MET** | §1.1-§1.8 (579+1 / 580 / pyflakes 0 / probes 13×INFO 0/13 both worlds byte-identical to iter-2 / coverage 1508-12-99 % / EOL CR=0 + hash==LF blob / 20F-2P) |
| G-5 | scope / frozen wall | **MET** | §6 (2 task surfaces only; 21/23 frozen paths byte-identical, 2 pre-existing CRLF = FL-11; no scratch; worktrees pruned; stash empty; no source/test file modified by this pass) |
| G-6 | regression sweep on the leak class | **MET, with flags** | no probe flipped; order permutations green; the leak class is closed and *proven* closed cross-file (§2.4); NEW-F2/F3/F5/F6 recorded as accuracy/backlog items |

---

## 10. Commands run (all from the repo root)

```
python -m pytest tests -v                                                  # 579 passed, 1 skipped
$env:PYTHONPATH=<r15_stub_site>; python -m pytest tests -v                 # 580 passed
python -m pyflakes gemma_dataset_harvester.py ; python -m pyflakes tests    # 0 findings
python qa_qc/probe_findings.py                                              # 13 INFO / 0 confirmed
$env:PYTHONPATH=<stub>; python qa_qc/probe_findings.py                      # byte-identical (both worlds, both iterations)
python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q ; coverage report -m ; del .coverage
python qa_qc/reports/R-14_iter2_byte_wall.py                                 # frozen wall / EOL / scope / worktrees
python qa_qc/reports/R-14_iter3_rc1_mutation.py                             # V0/V1/V2/V3 fixture mutation-proof
python qa_qc/reports/R-14_iter3_falsify_guard.py                            # 20F/2P + guardless 22E/0P + guardless-on-shipped
python qa_qc/reports/R-14_iter3_leak_class.py                               # cross-file witness L0/L1
python qa_qc/reports/R-14_iter3_global_leak_sweep.py                       # whole-suite seam witnesses (r9)
python qa_qc/reports/R-14_iter3_directcall_census.py                        # 224 direct calls census
python qa_qc/reports/R-14_iter3_rc3_nonvacuity.py                          # phase-order mutation + sorted() sweep
python qa_qc/reports/R-14_iter3_rc3_sixstatus.py                           # six-status guard x 3 mutations
python qa_qc/reports/R-14_iter3_behavior_proof.py                          # iter-2 authentication + token/AST proof
python -m pytest tests/test_remediation_r14.py -v -s --durations=5          # 22 passed, ratio 3.26x
python -m pytest tests/test_remediation_r14.py tests/test_remediation_r15.py -q   # 115 passed, 1 skipped
python -m pytest tests/test_remediation_r15.py tests/test_remediation_r14.py -q   # 115 passed, 1 skipped
python -m pytest tests/test_remediation_r14.py tests/test_remediation_r9.py  -q   # 44 passed (both orders)
```

## 11. Artifact index (all under `qa_qc/reports/`)

`R-14_iter3_qa.md` (this report) · `R-14_iter3_rc1_mutation.py` / `_out.txt` · `R-14_iter3_falsify_guard.py` / `_out.txt` · `R-14_iter3_leak_class.py` / `_out.txt` · `R-14_iter3_global_leak_sweep.py` / `_out.txt` · `R-14_iter3_directcall_census.py` / `_out.txt` · `R-14_iter3_rc3_nonvacuity.py` / `_out.txt` · `R-14_iter3_rc3_sixstatus.py` / `_out.txt` · `R-14_iter3_behavior_proof.py` / `_out.txt` · `R-14_iter3_byte_wall_out.txt` · `R-14_iter3_pytest_default.txt` · `R-14_iter3_pytest_stub.txt` · `R-14_iter3_probe_default.txt` · `R-14_iter3_probe_stub.txt` · `R-14_iter3_coverage_report.txt` · `R-14_iter3_r14_file_out.txt` · `R-14_iter3_repro_pair_out.txt`
(coder-side, unchanged by me: `R-14_iter3_db_physical_order_probe.py` / `_out.txt` · `R-14_iter3_module_token_proof.py` / `_out.txt`)

**No source or test file was modified by this verification pass.**
