# R-16 iteration 2 — orchestrator verification

> **Artifact class:** orchestrator re-run, not QAQC evidence. Produced under
> `handoffs/README.md` §8.3. The QAQC report (`R-16_iter2_qa.md`) is a separate
> artifact and is not modified by this file.
>
> Raw logs are the source of truth. QAQC governing run:
> `qa_qc/reports/logs/R-16_iter2_manifest_20261129T1649Z.json`.
> Orchestrator battery: `…_manifest_20261129T1731Z.json`.
> Orchestrator gates: `…_orch_manifest_20261129T1740Z.json`.

## 1. Provenance

| Field | Value |
|---|---|
| Date (UTC) | QAQC governing run 2026-11-29T16:49:54Z; orchestrator re-run 2026-11-29T17:31:39Z and 17:40Z |
| Machine | Windows-11-10.0.26300-SP0, AMD64 |
| Python | 3.14.6 (`C:\Users\jmc53\AppData\Local\Python\pythoncore-3.14-64\python.exe`) |
| Repo | `O:\Data\Programming\Github\Dataset Harvester` |
| Base commit (R-16 base) | `c652532` |
| HEAD | `e8fd64e` (workflow commits only; R-16 content uncommitted) |
| Working tree | DIRTY: exactly the 10 declared R-16 files; untracked task files + evidence |
| QAQC mode | C — chat-only verifier + human executor; recorded same-model substitution |
| Who ran the battery | human (owner), on the QAQC's instruction |
| Who re-ran | orchestrator |
| Drivers | `qa_qc/run_battery.py`, `qa_qc/tree_audit.py`, QAQC scripts `R-16_iter2_{firsthand_test,falsify,bothworld,evidence}.py`, orchestrator `R-16_iter2_orchestrator_falsify.py` |

## 2. Evidence integrity (checked before the re-run)

- **22/22 manifest sha256 values match the files on disk.** Recomputed independently
  for every log in `R-16_iter2_manifest_20261129T1649Z.json`.
- **Every quoted decisive line is present in the named log**: `609 passed, 1 skipped`
  (01, 09), `0/13` (03), `SENTINEL` (04), `per-call timeout` (05), `10 files changed,
  1165 insertions(+), 208 deletions(-)` (07), `TOTAL 1666 22 99%` (10), `TREE AUDIT:
  PASS` (88), `12 passed` (89), `FALSIFY: PASS` / `30 error` (90), `BOTHWORLD: PASS`
  / `610 passed` (91).
- The earlier-run disclosure is truthful: `…0611Z_89_gate_firsthand.log` ends
  `2 failed, 10 passed`, and the two failing ids are the ones the report names.

## 3. Battery — QAQC governing run (hashes verified)

| # | Command | Exit | Observed |
|---|---|---|---|
| 01 | pytest | 0 | 609 passed, 1 skipped in 72.08s |
| 02 | pyflakes | 0 | no output |
| 03 | probes default | 1 | 0/13 confirmed (expected post-fix state) |
| 04 | probes sentinel | 0 | SENTINEL: all probes fixed |
| 05 | `--help` | 0 | 11 flags; `per-call timeout` wording |
| 06 | scope | 0 | 10 tracked modified |
| 07 | `git diff --stat` | 0 | 10 files, 1165 insertions, 208 deletions |
| 08 | `git diff --stat c652532` | 0 | 29 files, 4315/214 (includes workflow commits) |
| 09 | coverage run | 0 | 609 passed, 1 skipped in 76.54s |
| 10 | coverage report | 0 | 1666 stmts / 22 missed / **99%** |
| 88 | tree audit | 0 | scope PASS, byte-identity PASS (270 tracked), EOL PASS (77 text) |
| 89 | firsthand | 0 | 12 passed |
| 90 | falsification | 0 | 0 passed / 0 failed / 30 error at `c652532` |
| 91 | both-world | 0 | 610 passed with the stub importable |

Speed leg (QAQC): R-16 `3.16, 3.16, 3.19` (parallel 5.99–6.07 s); `c652532`
`3.15, 3.22, 3.22` (parallel 5.90–6.05 s). 0/3 failures each.

## 4. Orchestrator re-run

Independent `run_battery.py` invocation (`20261129T1731Z`), same machine:

| Step | Observed |
|---|---|
| pytest | 609 passed, 1 skipped in 62.50s |
| pyflakes | exit 0, no output |
| probes default / sentinel | 0/13 exit 1 / SENTINEL exit 0 |
| scope / diff-head / diff-base | 10 modified / 10 files 1165 208 / 29 files 4315 214 |
| coverage | 1666 / 22 / **99%** |
| tree audit | **PASS** (scope, byte-identity, EOL) |
| speed, R-16 | 3.24, 3.14, 3.17 (0 fail) |
| speed, `c652532` | 3.14, 3.15, 3.17 (0 fail) |

Bespoke gates re-run by the orchestrator (`20261129T1740Z`):

| Gate | Observed |
|---|---|
| firsthand (pytest, QAQC script) | 12 passed |
| falsify (QAQC method) | 30 errors at `c652532` |
| both-world | 610 passed with the stub importable |
| **strict falsify (orchestrator)** | **27 failed / 3 passed at `c652532`** |

`20261129T1738Z` was a superseded harness run: its firsthand step invoked the test
file directly (a no-op, exit 0). It is retained on disk but is not evidence; the
`1740Z` run governs.

## 5. Findings

### 5.1 Falsification is weaker than reported (flag, not a FAIL)

The QAQC copied the R-16 `tests/conftest.py` into the base worktree, as the handoff
suggested. That conftest's autouse seam fixture reads
`gh.SCHEMA_CACHE_READS_ENABLED`, which does not exist at `c652532`, so **all 30
tests errored at setup for one shared reason**. It proves that attribute is absent;
it does not show each test detecting its own feature.

The orchestrator's stricter run copies **only** the test file and uses the base
conftest: import and collection succeed, and the result is **27 failed / 3 passed**.
The three that pass at base are regression guards, not feature detectors:

- `test_logging_surface_preserves_console_lines`
- `test_reintegration_re_record_records_saved_single_record`
- `test_purge_own_tmp_branch_still_covers_crash_leftovers`

The check still passes (27 ≥ 6), so this is not a verdict failure. But the report's
"30 granular failures/errors" overstates distinct falsification; it is one setup
error repeated. Routed to the auditor.

### 5.2 The speed ruling says more than the evidence does (flag, not a FAIL)

The QAQC rules "environmental (historical slow mode not reproduced)". The slow mode
did not reproduce in either the QAQC run or the orchestrator re-run, on either tree.
The evidence supports **"not reproduced; tree-specificity neither confirmed nor
refuted"**, not "environmental". Three warm-session samples per tree cannot exclude
the intermittent ~2.0 s mode seen earlier (R-16-only, 3/8 samples). The §6 rule only
forces a FAIL when the slow mode appears R-16-only; it did not, so this is not a
FAIL. The auditor should not read the ruling as "cleared".

### 5.3 Mode C deviation, disclosed

The verifier had filesystem-MCP **read** access and wrote its report under
`qa_qc/reports/`. Execution remained human, and the scope audit confirms **no source,
test, probe, or orchestrator file was modified** by the QAQC: `git diff --stat` is
still exactly 10 files / 1165 / 208, and every addition is under `qa_qc/reports/`.

### 5.4 Disposition citations spot-checked — all true

| Item | Check |
|---|---|
| D1 module 5,810 lines | `len(splitlines())` = 5,810 |
| D2 no `server_close()` | absent; `serve_forever` daemon at `:133`, `shutdown()` at `:218` |
| D3 probe diff additive | only docstring, argv refactor, sentinel exit; 13 checks untouched |
| D4 no sentinel unit pin | no `expect-fixed` match under `tests/` |
| D5 datasets record | `pyproject.toml:23-30`, datasets 5.2.0 / pyarrow 26.0.1 / 3.14.6 |
| D6 `--timeout` text | `urlopen(req, timeout=timeout)` `:1392`; retry `:1417`/`:1431`; default `:707` |
| D7 DB-order pin | `SELECT rowid, * FROM` `:1295`; divergence `:1309` |

## 6. Reconciliation against the QAQC report

| QAQC claim | Observed | Status |
|---|---|---|
| 22 hashed logs, all claims file-backed | recomputed 22/22 match | confirmed |
| pytest 609/1; pyflakes 0; probes 0/13; coverage 99% | reproduced exactly | confirmed |
| scope 10 / 1165 / 208; tree audit PASS | reproduced exactly | confirmed |
| speed 3.15–3.22 both trees, 0/3 fail | reproduced (3.14–3.24), 0/3 fail | confirmed |
| falsification 30 granular failures | 30 setup errors, one root cause; strict 27 failed / 3 passed | **overstated, check still passes** |
| speed ruling "environmental" | not reproduced; causation not established | **wording too strong** |
| dispositions D1–D7 | citations verified | confirmed |
| C1 MET (static + local-equivalent) | no CI run claimed; workflow parse-valid | honest |
| earlier 0611Z 2 failed/10 passed | confirmed | confirmed |
| Mode C deviation disclosed | read access only; no forbidden writes | confirmed |

## 7. Disposition

1. **The QAQC PASS is bookable.** Every battery item executed and reproduced; all
   hashes and quoted lines are real; no FAIL trigger in handoff §9 is present.
2. **R-16 is not yet approved.** The auditor gate is next and receives §5.1 and §5.2
   as flags.
3. **Not a licence to close the speed question.** The slow mode is unresolved, not
   disproven. The test, the 3.0 threshold, `_SIM_LLM_MS`, and the worker count remain
   untouchable.
4. **D2's drop needs a durable record.** The cycle log will carry the explicit
   `server_close()` drop so it survives this report.

## 8. Signature

Verified by the orchestrator on 2026-11-29 at HEAD `e8fd64e`. Every PASS above is
backed by a log with a sha256 in one of the three manifests named at the top. Rows
for `20261129T1738Z` are labelled superseded and are not evidence.
