# QAQC Handoff — R-16 (iteration 1)

> **Execution mode:** Mode A preferred (repo access + shell). If chat-only, see §10.
> **Issued:** 2026-11-28
> **Repo:** `O:\Data\Programming\Github\Dataset Harvester`
> **Base commit (HEAD):** `c652532` (R-14, P2 band closed)
> **Working tree:** **DIRTY** — the R-16 implementation is present and **ungated**.
> No R-16 QAQC report exists yet.

---

## 1. Your role

You are **QAQC** for remediation task **R-16**. You are an independent verifier,
deliberately a different model family from the coder. You do not repair code.

- Do **not** modify source or test files.
- You may write only under `qa_qc/reports/` (evidence scripts + the report).
- Judge evidence, not the coder's confidence.
- When in doubt, FAIL with specifics.

---

## 2. Objective

**Task row (verbatim from `AUDIT_REPORT.md` §6):**

> R-16 | **P3** | Repo baseline: `git init`, `.gitignore`, `pyproject.toml` with
> tested dependency ranges, GitHub Actions CI (pytest + pyflakes, py 3.11/3.13),
> `logging` migration, `ensure_ascii=False`, run lockfile, quarantine rotation |
> L-1–L-5, L-8, Opt-9/10 | 1.5 dd

**Acceptance criteria (verbatim):**

> CI green on push; no `print()` in library code; concurrent-run second instance
> exits with clear message

**Binding brief:** `REMEDIATION_PLAN.md` §3 **R-16** (all bullets). Also read the
carried lists in `qa_qc/cycle_log.md` for R-6, R-8, R-10, R-11, R-12, R-13, R-14
and R-15 — R-16 is the designated owner of many of them.

---

## 3. Current state — what is in the tree

Tracked changes vs `c652532` (1,165 insertions / 208 deletions):

| File | Δ | Content |
|---|---|---|
| `gemma_dataset_harvester.py` | +918/−154 | logging migration; run lockfile; recovery CLI (`--recover`, `--clear-schema-cache`, `--no-schema-cache`, `--list-deadletters`, `--unlock`); `ensure_ascii=False` **paired with** newline-exact readers; `.tmp` sweep (staging + manifest + `.corrupt.tmp`); purge-flag gating/clearance; codemod attribute-position parity guard; `scan_semantics` manifest note; per-category `max_chars`/`freshness_strategy`; license-default warning; `parse_schema_map` reason cap; `HARVESTER_VERSION = "0.9.0-r16"` |
| `README.md` | +95/−3 | operator contract: run notes, record budget (1024), lockfile/exit codes, recovery, license defaulting, `ensure_ascii` migration note |
| `requirements.txt` | +11/−2 | runtime-only; `huggingface_hub>=0.23.0,<2.0.0`; dev tools removed |
| `qa_qc/probe_findings.py` | +27/−1 | `--expect-fixed` sentinel mode; default mode semantics preserved; 13 assertions unchanged |
| `tests/conftest.py` | +48/−2 | suite-wide seam snapshot/restore (`RUN_PARALLEL_SETTINGS`, `FRESHNESS_STRATEGIES`, `SCHEMA_CACHE_READS_ENABLED`); `parallel_speed` marker; wording fix |
| `tests/test_remediation_r14.py` | +26/−27 | measured-truth reword; shim cleanup |
| `tests/test_remediation_r15.py` | +26/−17 | `records_saved` pin update for the re-record fix |
| `tests/test_remediation_r6.py` | +1/−1 | version literal pin → `0.9.0-r16` |
| `tests/test_remediation_r9.py` | +7/−1 | stale-prose first-touch pass |
| `.gitignore` | +6 | `.coverage`, `coverage/`, `stub-site/`, `*.egg-info/` |

Untracked (must be part of the R-16 change set):

- `pyproject.toml` — packaging + tested ranges + dev extras + decision block
- `.github/workflows/ci.yml` — lint, matrix 3.11/3.13/3.14, both freshness worlds,
  probe sentinel, coverage gate, best-of-3 speed leg
- `tests/test_remediation_r16.py` — 30 test functions

**No `qa_qc/reports/R-16_*.md` exists.** You are the first gate.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
# expect: 609 passed, 1 skipped
#
# KNOWN MARGINAL (not an R-16 defect): tests/test_remediation_r14.py::
# test_full_seven_category_run_parallel_speedup asserts wall-clock ratio >= 3.0
# and sits on the boundary on this machine. Measured 2026-11-28 at c652532:
# 3.15x / 3.08x; on the R-16 tree: 3.15x / 3.14x. One full-suite run sampled
# 2.99x and failed. Judge it by re-running the single test (best-of-N), and if
# it still fails, compare against c652532 in a worktree before attributing it
# to R-16. Do not silently relax the threshold.

python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
# expect: exit 0
# NOTE: do NOT run pyflakes over all of qa_qc/ — historical artifact scripts
# carry unused imports by design and are not gated.

python qa_qc/probe_findings.py
# expect: 0/13 confirmed, exit 1 (this is the EXPECTED state post-remediation)

python qa_qc/probe_findings.py --expect-fixed
# expect: "SENTINEL: all probes fixed (0 confirmed) - exit 0", exit 0

python gemma_dataset_harvester.py --help
# inspect the CLI surface; check --timeout wording (open item 6 below)
```

Then:

```powershell
git status --porcelain
git diff --stat c652532
```

**Byte-identity wall** — every file not in the expected change set must be identical
to `c652532`. At minimum confirm the 13 probe assertions are untouched (the diff
should touch only argv handling and the final exit block).

**EOL audit** — for every modified text file: CR = 0, and `git hash-object` equals
the LF-normalized blob hash. (Coder agents have twice silently flipped LF→CRLF on
Windows.)

**Coverage** — R-16 grew the module by ~764 net lines, so the R-14 figure (99%,
1508 statements) is stale. Re-measure:

```powershell
python -m coverage run --source=gemma_dataset_harvester -m pytest tests -q
python -m coverage report -m
```

Report the number and the missing lines.

---

## 5. Firsthand requirements (do not trust the coder)

Reproduce each of these yourself; write scripts under `qa_qc/reports/` if useful.

1. **Lockfile matrix** — second instance against a held lock exits **2** with one
   clear line naming holder + lock path and does no work; lock released on every
   exit path; stale lock auto-replaced past the documented age; `--unlock` force
   removes; `--revise` shares the same lock.
2. **Recovery CLI** — `--recover` re-qualifies `YIELD_EXHAUSTED` / `ERROR_EXHAUSTED`
   / `EMPTY_DATASET` / `LICENSE_BLOCKED` rows; idempotent; **never deletes
   staging**; `--category` / `--dataset` scoping works; refuses under a held lock.
   `--list-deadletters` inventories; `--clear-schema-cache` / `--no-schema-cache`
   behave as documented.
3. **`.tmp` sweep** — crash-torn temp files in staging classes, the manifest temp,
   and `.corrupt.tmp` are removed; live files are not.
4. **Purge-flag matrix** — `version_bump_purged_to_zero` never set on a zero-to-zero
   transition; cleared by a reintegration re-record with `records_saved > 0`;
   `rows_scanned` / `truncated` deliberately persist. Verify the `scan_semantics`
   note matches the behavior.
5. **`ensure_ascii=False` round-trip** — a record containing raw U+2028 (and U+0085
   / U+2029 if cheap) survives staging → compaction → re-read as **one** record with
   byte-identical text. This is the R-10 landmine: `ensure_ascii=False` without the
   newline-exact readers corrupts records.
6. **Codemod parity guard** — `x.np.bool` is **not** rewritten; `np.bool` is.
7. **Seam witness** — after a real `run(--workers 4)` with a verifier-carrying
   config, a later direct `harvest_category` / `fetch_top_datasets` call in a
   *different test file* sees the serial baseline (`workers == 1`) and starts no
   pool. Confirm `conftest.py` restores all three seams.
8. **`records_saved` re-record fix** — both +1 edges named by the R-15 audit:
   crash-retry re-record and reintegration re-record. `records_saved` must equal 1
   for a single present record; the ratified present-in-corpus meaning is preserved.
9. **Falsification** — sample ≥6 of the 30 new R-16 tests against `c652532` in a
   `git worktree` (never `git stash` on the dirty tree). Confirm they fail for the
   right reason. Remove the worktree afterwards.
10. **Both-world battery (R-15 carry)** — if feasible, run the suite with the
    contract-plausible stub `dataset_freshness_auditor` package on `PYTHONPATH`
    (the CI leg does this by reusing `tests/test_remediation_r15.py::_write_stub_package`).
    If not feasible, say so explicitly.

---

## 6. Open disposition items — rule on each

These R-16-brief items do not appear to have landed, or their status is ambiguous.
For each: **verify, then PASS-with-recorded-decision or FAIL-with-required-change.**

1. **Module split plan** (R-6 audit (d)). Module is now **5,810 lines**. No split
   plan exists in the repo. Accept a recorded plan/deferral, or require one.
2. **L-7 second half** — `server_close()` in `tests/test_harvester.py`. R-15 routed
   "add it or explicitly drop the finding". The file is untouched and no drop is
   recorded.
3. **Probe EOL / assertion stability** — file is LF now; confirm the 13 assertions
   are byte-identical in substance and the `--expect-fixed` diff is additive only.
4. **Probe sentinel test coverage** — CI runs `--expect-fixed`, but no test pins its
   inverted exit semantics. Decide whether a subprocess test is required now.
5. **`datasets` verification evidence** — `pyproject.toml` documents a live install
   on CPython 3.14.6 (`datasets 5.2.0`). There is no test or evidence artifact.
   Accept the documentary record or require a captured artifact.
6. **`--help` wording pass** (R-14 carry) — `--timeout` still says "per-call
   timeout"; R-14 asked for a pass over that phrasing. Decide whether it is accurate
   (per-socket-op) and record.
7. **Order-insensitive DB comparison grep pin** (R-14 carry (e)) — not found in the
   R-16 test list. Confirm whether it landed elsewhere or is still open.

---

## 7. Verdict rules

**FAIL** if any of:

- a battery item fails;
- an acceptance criterion is unmet;
- a previously-INFO probe flips to `BUG-CONFIRMED`;
- existing tests were weakened/deleted/skipped;
- scope drift beyond the expected change set;
- EOL discipline is broken;
- `ensure_ascii=False` is not paired with the newline-exact readers;
- a canonical doc/comment sentence is false;
- a lockfile/recovery path can delete staging or corrupt state.

**PASS** only when the battery, the firsthand checks, and the disposition rulings are
all clean or explicitly recorded.

---

## 8. Return contract

Write the evidence file `qa_qc/reports/R-16_iter1_qa.md` using the skeleton in
`handoffs/README.md` §7.6 (header · commands+output · per-criterion table ·
firsthand · scope/byte-identity/EOL/coverage · falsification · failures · open
flags · this block). Then append this block to the report **and** paste the same
block in your chat reply:

```
=== HANDOFF RETURN ===
TASK: R-16 — repo/CI/ops baseline (logging, lockfile, recovery CLI, sentinel, packaging, CI)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access) | B (chat-only)
BASE_COMMIT: c652532
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/R-16_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings (<files>)
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL <n> confirmed
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
  coverage:         <n>% (<stmts> stmts / <missed> missed) | N/A
CRITERIA:
  C1 "CI green on push"                     MET | UNMET — <evidence>
  C2 "no print() in library code"           MET | UNMET — <evidence>
  C3 "concurrent second instance exits with
      a clear message"                      MET | UNMET — <evidence>
FIRSTHAND:
  - 1 lockfile matrix        PASS | FAIL | NOT RUN — <one-line result>
  - 2 recovery CLI           PASS | FAIL | NOT RUN — <one-line result>
  - 3 .tmp sweep             PASS | FAIL | NOT RUN — <one-line result>
  - 4 purge-flag matrix      PASS | FAIL | NOT RUN — <one-line result>
  - 5 ensure_ascii round-trip PASS | FAIL | NOT RUN — <one-line result>
  - 6 codemod parity guard   PASS | FAIL | NOT RUN — <one-line result>
  - 7 seam witness           PASS | FAIL | NOT RUN — <one-line result>
  - 8 records_saved re-record PASS | FAIL | NOT RUN — <one-line result>
  - 9 falsification (>=6)    PASS | FAIL | NOT RUN — <one-line result>
  - 10 both-world battery    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - 1 module split plan      ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - 2 L-7 server_close()     ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - 3 probe EOL/assertions   ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - 4 sentinel test coverage ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - 5 datasets evidence      ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - 6 --help wording         ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
  - 7 DB-order grep pin      ACCEPT | REQUIRE-CHANGE | DEFER — <ruling>
FAILURES:            # only when VERDICT is FAIL
  1. <failure> — evidence: <path:line / output> — required change: <acceptance-testable>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Rules: report **observed** values, not the expected ones. The known-marginal R-14
speed test (§4) must be reported with every sample you took, not just the last.
`NOT RUN` is acceptable only with a one-line reason (e.g. item 10 if the stub
package cannot be assembled). `FAIL` requires at least one `FAILURES` entry, and
each required change must be testable.

---

## 9. Fences

- Do not modify `gemma_dataset_harvester.py`, `tests/**`, `categories.yaml`,
  `pyproject.toml`, or `.github/**`.
- Do not edit the 13 probe assertions.
- Do not rewrite historical `qa_qc/reports/` files.
- Do not commit.
- Leave the tree in the state you found it (aside from your own new report files).

---

## 10. Mode B (chat-only) note

If you cannot run commands, set `MODE: B`, `REPORT_PATH: NONE`, and return:

- the exact battery commands and what each should print;
- a static review of the diff for the acceptance criteria;
- `ASSERTED (not executed)` markers on every claim, listed under `UNVERIFIED`;
- the disposition rulings you can make from the code alone.

Use the same `=== HANDOFF RETURN ===` block — do not invent a different shape. The
orchestrator will run the battery locally and reconcile. Its run is authoritative.
