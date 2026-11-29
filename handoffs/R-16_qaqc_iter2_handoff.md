# QAQC Handoff — R-16 (iteration 2)

> **Execution mode:** **Mode C** (chat-only verifier + human executor) or Mode A if
> you have repo access. Mode B (nothing executes) cannot satisfy this iteration.
> **Issued:** 2026-11-29
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (R-16 base):** `c652532`
> **HEAD at issue:** the commit that contains this handoff — record it with
> `git rev-parse --short HEAD`. Its ancestors are workflow-only commits and none
> contains R-16 content (the workflow tooling landed at `f4e2a05`).
> **Working tree:** DIRTY — the R-16 change set is present and **still ungated**.
> **Precondition:** iteration 1 returned `VERDICT: PASS`; the orchestrator did not
> accept it (see §4).

---

## 1. Your role

You are **QAQC** for remediation task **R-16**, iteration 2. You are an independent
verifier and you do not repair code.

- Do **not** modify source, tests, probes, or the orchestrator's artifacts.
- In **Mode A** you may write only under `qa_qc/reports/` (your own scripts + your
  report). In **Mode C** you write nothing: you return the report text and the exact
  commands, the human runs them, and the orchestrator saves your text verbatim to the
  report path.
- Judge evidence, not confidence — including your predecessor's.
- **You may not cite the iteration-1 artifacts as your own evidence.**
  `qa_qc/reports/R-16_iter1_orchestrator_verify.md`, `logs/R-16_iter1_*` and
  `R-16_qaqc_return.md` are in the tree so you can see what was already measured and
  where iteration 1 went wrong. Your evidence is your own run (§5) — a fresh
  `run_battery.py` invocation, which writes `R-16_iter2_<stamp>_*` logs.

### 1.1 Independence substitution (recorded)

The owner has recorded that the coder of R-16 and the QAQC of this iteration are the
**same model**, as a permitted exception to `handoffs/README.md` §2. The four
compensations apply and you must honour them:

1. **The machine runs the gate** (`qa_qc/run_battery.py`, `qa_qc/tree_audit.py`), not
   your recollection. You report only lines you were given.
2. **Evidence is hashed.** The logs + manifest are the record; a claim without a log
   line is a claim, not evidence.
3. **The orchestrator re-runs** the battery and its run governs.
4. **Adversarial duty is yours.** Because the usual cross-family scepticism is
   absent, you must attack your own implementation with the negative cases named in
   §5-§8 (held-lock, stale lock, staging preservation, purged-to-zero, `x.np.bool`,
   wrong exit codes, U+2028 round-trip, etc.). A review that only confirms is a FAIL
   of this duty.

State `INDEPENDENCE: SUBSTITUTION` in your return block.

---

## 2. Objective (unchanged)

**Task row (verbatim from `AUDIT_REPORT.md` §6):**

> R-16 | **P3** | Repo baseline: `git init`, `.gitignore`, `pyproject.toml` with
> tested dependency ranges, GitHub Actions CI (pytest + pyflakes, py 3.11/3.13),
> `logging` migration, `ensure_ascii=False`, run lockfile, quarantine rotation |
> L-1–L-5, L-8, Opt-9/10 | 1.5 dd

**Acceptance criteria (verbatim):**

> CI green on push; no `print()` in library code; concurrent-run second instance
> exits with clear message

**Binding brief:** `REMEDIATION_PLAN.md` §3 R-16, plus the carried lists in
`qa_qc/cycle_log.md` for R-6, R-8, R-10, R-11, R-12, R-13, R-14, R-15.

---

## 3. Current state

The R-16 change set, unchanged since iteration 1:

| File | Δ vs HEAD | Content |
|---|---|---|
| `gemma_dataset_harvester.py` | +918/−154 | logging migration; run lockfile; recovery CLI; `ensure_ascii=False` + newline-exact readers; `.tmp` sweep; purge-flag gating; codemod parity guard; per-category budget/freshness in manifest; license warning; `0.9.0-r16` |
| `README.md` | +95/−3 | operator contract |
| `requirements.txt` | +11/−2 | runtime-only, `huggingface_hub>=0.23.0,<2.0.0` |
| `qa_qc/probe_findings.py` | +27/−1 | `--expect-fixed` sentinel (13 assertions untouched) |
| `tests/conftest.py` | +48/−2 | suite-wide seam snapshot/restore |
| `tests/test_remediation_r14.py` | +26/−27 | measured-truth reword; shim cleanup |
| `tests/test_remediation_r15.py` | +26/−17 | `records_saved` pin update |
| `tests/test_remediation_r6.py` | +1/−1 | version literal |
| `tests/test_remediation_r9.py` | +7/−1 | stale-prose pass |
| `.gitignore` | +6 | coverage artifacts |
| `pyproject.toml` | new | packaging + tested ranges + dev extras |
| `.github/workflows/ci.yml` | new | lint, matrix, both worlds, sentinel, coverage, speed |
| `tests/test_remediation_r16.py` | new | 30 test functions |

`git diff --stat` vs HEAD must read **10 files, 1165 insertions, 208 deletions**.
`git diff --stat c652532` reads more files because it also spans the workflow
commits — do not treat those as R-16 scope drift. The authoritative scope is
`git diff --stat` vs HEAD.

---

## 4. Why iteration 1 was not accepted

Iteration 1 (`qa_qc/reports/R-16_qaqc_return.md`) returned PASS. The orchestrator's
re-run (`qa_qc/reports/R-16_iter1_orchestrator_verify.md`) found:

1. **`REPORT_PATH: NONE`** — no evidence file was produced, contrary to §8.1.
2. **Three required checks were `ASSERTED (not executed)`**: byte-identity, EOL,
   and the ≥6-test falsification.
3. **Firsthand items 1–8 and 10 were answered by code reading** ("code review
   confirms"), not by execution. §5 of the handoff requires reproduction.
4. **`DISPOSITION 2: REQUIRE-CHANGE` coexisted with `VERDICT: PASS`.** One of the
   two must be wrong; a PASS cannot carry an unmet required change.
5. **`DISPOSITION 6` is a false statement about shipped text.** It says the
   `--timeout` help "accurately describes per-socket-operation"; the shipped text
   reads "per-call timeout in seconds for every Gemma chat-completion HTTP call".
6. **`C1 "CI green on push"` was marked MET.** CI has never executed — there is no
   remote. The honest claim is that the workflow is statically valid.
7. **`pytest: PASS — 609 passed`** is contradicted by the same report's own flag:
   the owner's plain run was **608 passed + 1 failed** at **2.37x**.
8. **The flag proposes raising `_SIM_LLM_MS` from 0.55 to 1.2.** That is a test
   modification and is **rejected**: a timing test may not be made green by
   changing its simulation parameters. See §6.

**None of this is a judgement on the R-16 code.** The code may well be correct;
iteration 1 did not establish it.

---

## 5. Mandatory battery (execute, do not read)

**If you are in Mode C** (no repo access): the human runs one command and pastes
the digest. That is your battery.

```powershell
python qa_qc/run_battery.py --task R-16 --iter 2 --base c652532 --speed 3 --speed-base 3
```

`--speed 3` samples this tree; `--speed-base 3` samples `c652532` in a temporary
worktree. Together they give the alternating comparison §6 requires, in one run.

It runs every gate below, writes hashed logs + a manifest under
`qa_qc/reports/logs/`, and prints a bounded digest (one line per command: exit,
gated flag, elapsed, key line). Ask for a named log if you need more than the
digest. For a bespoke check, supply the script and have the human run it via
`--gate "label=command"` (counts toward the exit code) or `--extra` (logged only).

**If you are in Mode A**, run the same command yourself, or the individual steps:

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python gemma_dataset_harvester.py --help
git status --porcelain
git diff --stat
python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q
python -m coverage report -m
```

Expected, and the tolerance on each:

| Command | Expected | Tolerance |
|---|---|---|
| pytest | 609 passed, 1 skipped | see §6 — the speed leg may fail |
| pyflakes | exit 0, no output | none |
| probes default | 0/13, exit 1 | exit 1 is the correct post-fix state |
| probes sentinel | exit 0 | none |
| scope | tracked modified = exactly the 10 files in §3 | none |
| coverage | ≥ 85% | report the exact number and missing lines |

Allowed untracked entries, and nothing else: `.github/`, `pyproject.toml`,
`tests/test_remediation_r16.py` (the task's new files), everything under
`qa_qc/reports/` (evidence), and `qwen-filesystem-mcp-reference.md` (a pre-existing
owner file, **not** part of R-16). §5.1 checks this mechanically — do not eyeball it.

### 5.1 Tree audit — byte-identity, EOL, scope (one command)

Iteration 1 left byte-identity and EOL `ASSERTED (not executed)`. They are now
mechanical:

```powershell
python qa_qc/tree_audit.py --expect ".gitignore,README.md,gemma_dataset_harvester.py,qa_qc/probe_findings.py,requirements.txt,tests/conftest.py,tests/test_remediation_r14.py,tests/test_remediation_r15.py,tests/test_remediation_r6.py,tests/test_remediation_r9.py" --allow-untracked ".github/,pyproject.toml,tests/test_remediation_r16.py,qa_qc/reports/" --ignore-untracked "qwen-filesystem-mcp-reference.md"
```

Exit 0 = PASS. It checks: **scope** (the tracked-modified set is exactly those 10;
every untracked entry is covered), **byte-identity** (every other tracked file is
content-identical to HEAD, and every declared file really is modified), **EOL**
(CR = 0 in every modified/untracked text file). Pre-existing CRLF checkout drift is
printed as `INFO` and does not fail.

To join it to the battery log, pass it to the runner as a **gated** check instead:

```powershell
python qa_qc/run_battery.py --task R-16 --iter 2 --base c652532 --speed 3 --speed-base 3 --gate "tree-audit=python qa_qc/tree_audit.py --expect .gitignore,README.md,gemma_dataset_harvester.py,qa_qc/probe_findings.py,requirements.txt,tests/conftest.py,tests/test_remediation_r14.py,tests/test_remediation_r15.py,tests/test_remediation_r6.py,tests/test_remediation_r9.py --allow-untracked .github/,pyproject.toml,tests/test_remediation_r16.py,qa_qc/reports/ --ignore-untracked qwen-filesystem-mcp-reference.md"
```

### 5.2 Falsification — ≥6 R-16 tests must fail on the old code

The R-16 test file is untracked, so a base worktree does not contain it. Copy the
test file (and the R-16 `conftest.py`, so fixtures resolve) into a worktree at the
base commit and run it against the **unmodified** module:

```powershell
$wt = Join-Path $env:TEMP "r16-falsify"
git worktree add $wt c652532
Copy-Item tests/test_remediation_r16.py (Join-Path $wt "tests\test_remediation_r16.py")
Copy-Item tests/conftest.py (Join-Path $wt "tests\conftest.py")
Push-Location $wt
python -m pytest tests/test_remediation_r16.py -q
$rc = $LASTEXITCODE
Pop-Location
git worktree remove $wt --force
if ($LASTEXITCODE -ne 0) { Remove-Item -Recurse -Force $wt -ErrorAction SilentlyContinue; git worktree prune }
```

Expect a **non-zero** exit and failures/errors traceable to missing R-16 behaviour
(e.g. an unknown CLI flag, a missing status, `AttributeError`/`KeyError`). Record the
pass/fail/error counts and quote **≥6** failure lines with their test ids. If the
module fails to import or the whole file errors at collection, that is **not**
falsification — say so explicitly and mark this check FAIL.

---

## 6. The R-14 speed leg — how to judge it

`tests/test_remediation_r14.py::test_full_seven_category_run_parallel_speedup`
asserts `serial/parallel >= 3.0`.

Measured so far (all on this machine):

| Tree | Ratios | Fails |
|---|---|---|
| `c652532` | 3.10, 3.10, 3.07 | 0 / 3 |
| R-16 | 2.28, 2.37, 2.99, 3.14, 3.15, 3.15, 3.16, 3.16 | 3 / 8 |

Two failure modes are present, and you must not conflate them:

- **Slow mode** — parallel leg 8.05–8.40 s (2.28x, 2.37x). Costs ~2.0 s, never seen at
  `c652532`.
- **Thin margin** — parallel leg ~6.4 s (2.99x). A normal-mode sample that missed the
  threshold by ~0.01x. Distinct from the slow mode.

The serial leg is stable across both trees (19.08–19.41 s). The base commit's
parallel leg is tight (6.25–6.27 s).

Your job on this item:

1. Take **≥3 samples on the R-16 tree and ≥3 on `c652532`**, alternating between
   trees, under the same machine conditions. Use `-q -s` so the ratio prints on a
   pass too, and keep every log.
2. Report **every** sample in order, with serial, parallel, ratio and result.
3. Rule on it:
   - if the slow mode reproduces on `c652532` too → environmental, record it and
     do not fail R-16 for it;
   - if it appears only on the R-16 tree → **FAIL** with the measurement table as
     evidence and a required change, without prescribing the fix.
4. **Do not** propose or make changes to the test, the 3.0 threshold, `_SIM_LLM_MS`,
   or the worker count. Those are ratified acceptance parameters. If you believe
   the test is wrong, say so as a flag for the auditor; do not edit it.

---

## 7. Firsthand requirements — all ten, executed

Reproduce each yourself. In **Mode A** that means writing a script under
`qa_qc/reports/`; in **Mode C** it means supplying the exact command and having the
human run it through `--gate`/`--extra`, then reading the result from the digest or
the named log. "Code review confirms" is not an acceptable answer for any of them.

1. **Lockfile matrix** — second instance against a held lock exits **2** with one
   clear line naming holder + lock path and does no work; lock released on every
   exit path; stale lock auto-replaced past the documented age; `--unlock` force
   removes; `--revise` shares the lock.
2. **Recovery CLI** — `--recover` re-qualifies the four dead-letter statuses;
   idempotent; never deletes staging; `--category` / `--dataset` scoping; refuses
   under a held lock. `--list-deadletters` inventories. `--clear-schema-cache` /
   `--no-schema-cache` behave as documented.
3. **`.tmp` sweep** — crash-torn temp files in staging, the manifest temp, and
   `.corrupt.tmp` are removed; live files are not.
4. **Purge-flag matrix** — `version_bump_purged_to_zero` never set on a zero-to-zero
   transition; cleared by a reintegration re-record with `records_saved > 0`;
   `rows_scanned` / `truncated` persist. The `scan_semantics` note matches behavior.
5. **`ensure_ascii=False` round-trip** — a record containing raw U+2028 (and U+0085 /
   U+2029 if cheap) survives staging → compaction → re-read as **one** record with
   byte-identical text.
6. **Codemod parity guard** — `x.np.bool` is **not** rewritten; `np.bool` is.
7. **Seam witness** — after a real `run(--workers 4)` with a verifier-carrying
   config, a later direct `harvest_category` / `fetch_top_datasets` call in a
   *different test file* sees the serial baseline (`workers == 1`) and starts no
   pool.
8. **`records_saved` re-record fix** — both +1 edges (crash-retry and
   reintegration). `records_saved` must equal 1 for a single present record.
9. **Falsification** — §5 item 3.
10. **Both-world battery** — run the suite with the contract-plausible stub
    `dataset_freshness_auditor` package on `PYTHONPATH` (CI does this by reusing
    `tests/test_remediation_r15.py::_write_stub_package`). Report the result. If it
    genuinely cannot be assembled, say so with the reason — do not infer it from
    the CI YAML.

---

## 8. Dispositions — rule again, truthfully

For each, give the ruling **and** the evidence that supports it. A ruling whose
stated rationale is false is a FAIL.

1. **Module split plan** — module is 5,810 lines; no plan in the repo.
2. **L-7 `server_close()`** in `tests/test_harvester.py` — add it, or record an
   explicit drop. Iteration 1 said REQUIRE-CHANGE and then passed; resolve that.
3. **Probe EOL / assertion stability** — confirm by bytes that the 13 assertions
   are unchanged and that the `--expect-fixed` diff is additive only.
4. **Sentinel test coverage** — CI runs `--expect-fixed`; no test pins the inverted
   exit semantics. Required now, or acceptable with a recorded decision?
5. **`datasets` evidence** — `pyproject.toml` documents a live install on CPython
   3.14.6. Accept the documentary record, or require a captured artifact.
6. **`--help` wording** — quote the actual `--timeout` line, then rule. If the
   wording is accurate, say why in terms of the real text; if not, require the
   change.
7. **Order-insensitive DB comparison grep pin** — confirm whether it landed or is
   still open.

---

## 9. Verdict rules

**FAIL** if any of:

- a battery item fails for a reason attributable to this tree;
- an acceptance criterion is unmet;
- a previously-INFO probe flips to `BUG-CONFIRMED`;
- existing tests were weakened, deleted, or skipped;
- scope drift: a tracked file outside §3 modified, or an untracked entry not listed
  in §5, or `tree_audit.py` non-zero;
- EOL discipline is broken;
- `ensure_ascii=False` is not paired with the newline-exact readers;
- a canonical doc/comment sentence is false;
- a lockfile/recovery path can delete staging or corrupt state;
- **any required check is returned `ASSERTED (not executed)`** — that is an
  incomplete gate, not a pass;
- **a disposition's stated rationale is contradicted by the shipped text**;
- **the adversarial duty in §1.1 was not performed** — a review that only confirms
  is not a QAQC pass for this iteration.

**PASS** only when every battery item, every firsthand item, and every disposition
is executed, clean, and internally consistent.

**Mode C (chat-only + human executor) can produce a PASS**, because the checks do
execute — by the human, through `qa_qc/run_battery.py`, with hashed output. In that
case: quote the digest lines your verdict rests on, set `MODE: C` and
`EXECUTED_BY: human`, and never describe a result you did not read.

**Mode B (nothing executes) cannot produce a PASS** for this iteration: the three
unexecuted checks are the reason iteration 1 failed. If nothing can be run at all,
return `VERDICT: FAIL` with `UNVERIFIED` listing what was not done.

---

## 10. Return contract

Write `qa_qc/reports/R-16_iter2_qa.md` using the skeleton in
`handoffs/README.md` §7.6, plus your own raw logs under
`qa_qc/reports/logs/` using the §8.2 header. Append the block below to the report
**and** paste it in your chat reply.

In **Mode C** you cannot write the file: return the full report text in chat and the
orchestrator saves it to that path verbatim. The raw logs are written by
`qa_qc/run_battery.py` when the human runs it — cite them by path and sha256.

```
=== HANDOFF RETURN ===
TASK: R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access) | C (chat-only + human executor)
EXECUTED_BY: model | human
INDEPENDENCE: SUBSTITUTION (coder and QAQC same model; compensations 1-4 applied)
BASE_COMMIT: c652532
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/R-16_iter2_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  tree-audit:       PASS exit 0 | FAIL <which check>
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
  coverage:         <n>% (<stmts> stmts / <missed> missed)
  falsification:    <n> passed / <n> failed / <n> error at c652532 — <verdict>
CRITERIA:
  C1 "CI green on push"                     MET | UNMET — <evidence>
  C2 "no print() in library code"           MET | UNMET — <evidence>
  C3 "concurrent second instance exits with
      a clear message"                      MET | UNMET — <evidence>
PRIOR_ITEMS:
  - F1 no evidence file (REPORT_PATH NONE)        CLOSED | OPEN — <evidence>
  - F2 byte-identity ASSERTED                     CLOSED | OPEN — <evidence>
  - F3 EOL ASSERTED                               CLOSED | OPEN — <evidence>
  - F4 falsification ASSERTED                     CLOSED | OPEN — <evidence>
  - F5 firsthand answered by code review          CLOSED | OPEN — <evidence>
  - F6 REQUIRE-CHANGE + PASS inconsistency        CLOSED | OPEN — <evidence>
  - F7 false --timeout rationale                  CLOSED | OPEN — <evidence>
  - F8 C1 marked MET while CI never ran           CLOSED | OPEN — <evidence>
SPEED_LEG:
  - R-16 samples:   <ratio, ratio, ratio> -> <n> fail
  - c652532 samples: <ratio, ratio, ratio> -> <n> fail
  - ruling: <environmental | R-16-specific | inconclusive> — <why>
FIRSTHAND:
  - 1 lockfile matrix        PASS | FAIL | NOT RUN — <one-line result>
  - 2 recovery CLI           PASS | FAIL | NOT RUN — <result>
  - 3 .tmp sweep             PASS | FAIL | NOT RUN — <result>
  - 4 purge-flag matrix      PASS | FAIL | NOT RUN — <result>
  - 5 ensure_ascii round-trip PASS | FAIL | NOT RUN — <result>
  - 6 codemod parity guard   PASS | FAIL | NOT RUN — <result>
  - 7 seam witness           PASS | FAIL | NOT RUN — <result>
  - 8 records_saved re-record PASS | FAIL | NOT RUN — <result>
  - 9 falsification (>=6)    PASS | FAIL | NOT RUN — <result>
  - 10 both-world battery    PASS | FAIL | NOT RUN — <result>
DISPOSITIONS:
  - 1 module split plan      ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
  - 2 L-7 server_close()     ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
  - 3 probe EOL/assertions   ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
  - 4 sentinel test coverage ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
  - 5 datasets evidence      ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
  - 6 --help wording         ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
  - 7 DB-order grep pin      ACCEPT | REQUIRE-CHANGE | DEFER — <ruling + evidence>
FAILURES:            # only when VERDICT is FAIL
  1. <failure> — evidence: <path:line / log> — required change: <acceptance-testable>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

---

## 11. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/**`, `categories.yaml`,
  `pyproject.toml`, `.github/**`, or `qa_qc/probe_findings.py`.
- Do not edit the 13 probe assertions.
- Do not edit `qa_qc/reports/R-16_qaqc_return.md` or
  `qa_qc/reports/R-16_iter1_orchestrator_verify.md`; both are historical.
- Do not commit.
- Leave the tree as you found it. In Mode A your only additions are under
  `qa_qc/reports/`; in Mode C you add nothing.
