# Coder Handoff — `EXEC-1B-BATCH` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `17b2d27`
> **Working tree at issue:** CLEAN
> **Baseline at issue:** **1243 passed / 1 skipped** (1244 collected)
> **Authority:** owner decision 2026-12-14 ("Batched in-process driver") +
> `handoffs/EXEC-1B-BATCH_design.md` (binding design record). Implement the F4
> pair-batching speedup.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: replace the per-pair child
spawn with a **batched in-process driver** — one child per record runs all pairs of
that record. You do not verify your own work — an independent QAQC pass follows.

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip existing
tests except the enumerated forced pins (adapt them to the batched shape, keeping
their invariants); no new dependencies (stdlib only); no commits; UTF-8/LF (CR=0);
never write to the checkout's `harvested_datasets/`, `harvester_state.db`, or
`live_*`; crafted fixtures only; no orphan processes/temp dirs; the CA repo
(`C:\Git\Corpus Architect`) is READ-ONLY.

---

## 2. Acceptance criteria (verbatim — each needs named evidence)

> **B1 — one child per record (batched driver).** Replace the per-pair
> `subprocess.run` loop in `_io_exec_run_record` with ONE child per record:
> `[sys.executable, "-I", "-B", driver_path, candidate_path, inputs_path]`,
> `capture_output=True`, `timeout=EXEC1B_RECORD_BUDGET_SECONDS`, `cwd=work_dir`,
> `env=_io_exec_child_env()`, `stdin=subprocess.DEVNULL`. The temp dir holds
> `candidate.py`, `driver.py` (a **fixed harness source string** written by the
> harness — not candidate data), and `inputs.json` (the list of pair inputs ONLY).
> **Expected outputs never enter the child** (they stay in the parent and are read
> from the record's `unit_tests`).
>
> **B2 — driver protocol + per-pair isolation.** The driver executes each pair
> in-process: a fresh globals dict
> `{"__name__": "__main__", "__file__": candidate_path, "__builtins__": dict(builtins.__dict__)}`,
> `sys.argv = [candidate_path]`, `sys.stdin` = `StringIO(input + "\n" if needed)`,
> `sys.stdout`/`sys.stderr` = fresh `StringIO()`; `exec(compile(source,
> candidate_path, "exec"), g)`; catch `SystemExit` (int → that code, `None` → 0,
> other → 1) and any other `BaseException` (bounded traceback into the captured
> stderr, code 1); restore stdin/stdout/stderr/argv in `finally`; emit one JSON
> line to the child's **real** stdout
> `{"index", "returncode", "stdout", "stderr"}` and flush; drop `g`. Cross-pair
> isolation must hold: a pair that rebinds `print`/`len`/other builtins or mutates
> `sys.stdout` does not affect the next pair.
>
> **B3 — timeout/budget semantics.** `EXEC1B_PAIR_TIMEOUT_SECONDS` is **removed**
> (constant + module prose) and `EXEC1B_RECORD_BUDGET_SECONDS` (10.0) is the sole
> wall-clock bound. On `TimeoutExpired`: keep the partial stdout, mark the record
> timed out, `stats["timeouts"] += 1`, and evaluate the completed pairs' protocol
> lines; the first pair without a result is the failure point (bounded reason naming
> the timeout/budget and completed/total). Keep the pre-spawn zero-budget guard:
> `EXEC1B_RECORD_BUDGET_SECONDS <= 0` → fail with **zero writes and zero spawns**
> and a reason naming `0/N` + `budget`. `subprocess.run` kills/reaps the child on
> timeout — no orphan.
>
> **B4 — parent evaluation parity.** Parse the child's real stdout as JSONL
> (malformed lines ignored; index in range; one result per pair). For each pair in
> order: missing result → bounded failure reason (timed out vs child-exit); non-zero
> `returncode` → "exited" reason with bounded stderr/expected/got; normalized
> stdout mismatch → "output mismatch" reason; match → `pairs_matched += 1`. The
> **verdict is identical to the v1 per-pair harness** for every fixture: all pairs
> match → `(True, [])`; any mismatch/exit/timeout/budget/pre-gate → `(False,
> reasons)`. Same stats keys (`EXEC1B_STAT_KEYS`) and `EXEC1B_MAX_REASONS` cap.
>
> **B5 — gate hardening (co-residence).** Add
> `_IO_EXEC_FORBIDDEN_ATTRS = frozenset({"_getframe", "_current_frames",
> "settrace", "setprofile", "f_globals", "f_locals", "f_builtins", "f_back",
> "gi_frame", "cr_frame", "ag_frame", "tb_frame"})` (pin it in the constants test).
> Any `ast.Attribute` whose `attr` is in the set is rejected by the pre-gate with a
> bounded `pre-gate: ...` reason (e.g. `sys._getframe`, `obj.f_globals`,
> `sys.settrace`). The existing allowlist / forbidden calls / forbidden modules /
> dunder / `.modules` arms stay verbatim. Update the security-posture prose to name
> the co-residence residual risk and the hardening (still a heuristic, not a
> boundary; owner-accepted; EXEC-1C is the strong-isolation stage).
>
> **B6 — tests.** Adapt the enumerated forced pins in
> `tests/test_exec1b_io_exec.py` (the `_RunSpy` helper now returns JSONL protocol
> stdout; the `EXEC1B_PAIR_TIMEOUT_SECONDS` pin; the timeout/no-orphan/budget
> tests; the `-I -B`/timeout spy assertions; any test asserting one spawn per
> pair) — each keeping its invariant in the batched shape. Add tests: (1) one child
> per record for a 3-pair record (spawn count == 1) and the driver argv;
> (2) per-pair fresh globals / builtins / stdio isolation (pair 1 rebinds `print` or
> another builtin; pair 2 still sees the real one); (3) `sys.exit(0)` passes and
> `sys.exit(1)` fails; (4) `sys.argv == [candidate_path]` and stdin `input()`
> works per pair; (5) expected outputs never appear in `inputs.json` or the child
> argv; (6) frame-attr gate rejections (`sys._getframe`, `obj.f_globals`,
> `sys.settrace`...) with zero execution; (7) a batch timeout records
> `timeouts == 1` and names the first missing pair; (8) budget <= 0 → zero spawns.
>
> **B7 — battery + fences + version.** `HARVESTER_VERSION` →
> `"0.9.0-exec1b2"`; update the forced version pins (grep the old literal across
> `tests/`: `test_defer_source.py`, `test_duplicate_report.py`,
> `test_exclusion_durability.py`, `test_exec1a_payload_census.py`,
> `test_exec1b_io_exec.py`, `test_remediation_r16.py`, `test_remediation_r6.py`,
> `test_request_tombstone.py`; enumerate file:line). Full suite: **1243 prior tests
> green** (except the enumerated forced pins) + the new tests; pyflakes 0; `--help`
> exit 0; both schemas/constants unchanged except the version; CR=0; no orphan
> processes/temp dirs; fences byte-identical: `docs/`, README, `categories.yaml`,
> `configs/`, `live*/`, `qa_qc/cycle_log.md`, `.github/`, `pyproject.toml`,
> `requirements.txt`, the CA repo.
>
> **B8 — falsification (on copies outside the repo).** Prove each mutant kills its
> intended test: (a) drop the fresh `__builtins__` copy (share the process builtins)
> → the cross-pair builtins-isolation test goes red; (b) remove the frame-attr
> pre-gate check → the `sys._getframe` gate test goes red; (c) remove the
> zero-budget pre-spawn guard → the zero-spawn budget test goes red; (d) write the
> expected outputs into `inputs.json` → the expected-never-in-child test goes red.
> Pristine-copy control passes all four.

---

## 3. Binding context

- Design record: `handoffs/EXEC-1B-BATCH_design.md` (§3 architecture, §4 semantics,
  §5 security). The harness block is `gemma_dataset_harvester.py:3155-3706`;
  `_io_exec_run_record` at ~:3562, `_freshness_io_exec` at ~:3680, the gate at
  ~:3395, `_IO_EXEC_FORBIDDEN_CALLS`/`_MODULES` at ~:3258-3292, stats keys ~:3303,
  constants ~:3215.
- `_RunSpy` (`tests/test_exec1b_io_exec.py:180-191`) returns a canned
  `CompletedProcess`; in the batched shape the harness reads `proc.stdout` as
  JSONL. The spy can build the protocol from a per-pair spec the test passes — do
  not change production code to accommodate the spy.
- Gate-rejection tests assert `spy.calls == []` and no file written; they stay.
- `test_real_child_observes_isolated_interpreter_flags` (~:575) pins `-I -B` and
  the child env/cwd — keep that invariant against the driver child.
- The CA repo is READ-ONLY; `live_*` and the checkout's state/output dirs must not
  be written by the battery.

---

## 4. Expected file set

- Modified: `gemma_dataset_harvester.py`; `tests/test_exec1b_io_exec.py`; the
  forced version-pin test files (§B7) — literal substitutions only.
- New: `qa_qc/reports/EXEC-1B-BATCH_iter1_coder.md` (+ optional evidence under
  `qa_qc/reports/EXEC-1B-BATCH_iter1_coder_evidence/`).
- Fenced byte-identical: everything else.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests
python gemma_dataset_harvester.py --help   # exit 0
git status --porcelain -uall
git -C "C:\Git\Corpus Architect" status --porcelain   # must remain CLEAN
```

Plus the four B8 mutants on copies, a CR byte scan, and an orphan census after the
timeout test.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/EXEC-1B-BATCH_iter1_coder.md` and end it
and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B-BATCH — one-child batched in-process io_exec driver
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 17b2d27
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B-BATCH_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.9.0-exec1b2 | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  B1 .. B8          MET | UNMET — <one-line evidence each>
FORCED_PINS:
  - <test id> — <old invariant> -> <batched invariant> (or NONE)
VERSION_PINS:
  - <file:line> old -> new
NEW_TESTS:
  - <test id> — <what it pins>
MUTANTS:
  - (a) shared builtins — KILLED by <test> | SURVIVED
  - (b) no frame-attr gate check — KILLED by <test> | SURVIVED
  - (c) no zero-budget guard — KILLED by <test> | SURVIVED
  - (d) expected outputs in inputs.json — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
