# Coder Handoff — `EXEC-1B` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `f2d697d`
> **Working tree at issue:** CLEAN
> **Baseline at issue:** 1042 passed / 1 skipped (EXEC-1A gate)
> **Program:** EXEC-1 stage B of D → B → C. **Owner accepted the v1 residual-risk
> posture 2026-12-12** (cycle log OWNER DECISION entry): blast-radius limitation,
> NOT a security boundary; pilot-first rail; stage C follows.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the opt-in I/O-harness
execution verifier for `io_pairs` records. You do not verify your own work — an
independent QAQC pass follows, then the auditor gate with a security dimension.

Rules:

- Read this handoff in full before editing.
- Scope discipline. No drive-by refactors. **Default behavior byte-identical** —
  the verifier is OPT-IN via the category `verifier` spelling only.
- Do not weaken/delete/skip existing tests or probe assertions — EXCEPT the
  forced pins pre-approved in §4.
- No new dependencies (stdlib `subprocess`/`tempfile` are the execution
  surface). No config-key additions beyond the verifier spelling extension.
- Do not commit. Leave the tree dirty. UTF-8/LF (CR = 0).
- Never write to the checkout's `harvested_datasets/` or `harvester_state.db`;
  tests use tmp paths and CRAFTED fixtures only — never execute real corpus
  code in the test suite.
- Tests must not leave orphan processes or temp dirs (cleanup pinned).

---

## 2. Objective

Execute the I/O pairs of `io_pairs`-classified records against their
`full_code` (script-style programs: stdin via `input()`, stdout via `print()` —
verified by the architect on the real corpus), in a bounded subprocess, and
report honest verdicts + informational stats. 371 python records carry this
payload today; the census (EXEC-1A) is the evidence surface for everything else.

**Acceptance criteria (verbatim — every one needs named evidence):**

> **B1.** New operator spelling `python_io_exec` in `VERIFIER_STRATEGIES` →
> registry key `io_exec` → `_freshness_io_exec` in
> `FRESHNESS_STRATEGY_REGISTRY`. `FRESHNESS_STRATEGIES` defaults UNCHANGED (no
> category opts in by default). `validate_config` accepts the new spelling
> (the accepted set grows via the map). An unconfigured run is byte-identical
> in behavior to the base (candidate ids/order, counters, staging, state rows,
> manifest — the HANDOFF-1 E3 proof pattern; the new schema_json key and
> manifest key are ABSENT when the strategy is not io_exec).
>
> **B2.** Non-`io_pairs` payloads (absent/spec/executable_code/other, per
> `classify_test_payload`) pass through: `(True, [])`, documented — the
> verifier judges only what it can execute; the census + CA rule (c) keep the
> `min_test_pass_rate` criterion honest for everything else. No execution
> attempt for non-io payloads.
>
> **B3.** The harness: for an io_pairs record, re-parse the pairs
> (`ast.literal_eval`), write `full_code` to a script file in a fresh isolated
> temp dir (per record), run `[sys.executable, "-I", "-B", <script>]` via
> `subprocess.run` with `input=<pair input + "\n" if missing>`,
> `capture_output=True`, `cwd=<the isolated dir>`, a MINIMAL scrubbed env
> (Windows: `SYSTEMROOT` only; otherwise empty — document why), and a per-pair
> timeout. A per-record wall-clock budget constant
> `EXEC1B_RECORD_BUDGET_SECONDS = 10.0` bounds the whole record: each pair's
> subprocess timeout is `min(2.0, remaining_budget)`; budget exhaustion →
> `(False, [<bounded reason naming pairs completed/total>])`. Temp dir removed
> after the record (finally). Constants named, documented, pinned by tests
> (tests monkeypatch them small).
>
> **B4.** Static AST pre-gate on `full_code` BEFORE any execution: parse once;
> REJECT (→ `(False, ["pre-gate: <bounded reason>"])`, zero execution) on any
> of: Import/ImportFrom whose root is outside the allowlist
> `{math, re, string, collections, itertools, functools, heapq, bisect,
> decimal, fractions, typing, random, sys}`; a Call to any of
> `exec/eval/compile/__import__/open/getattr/setattr/delattr/vars/globals/
> locals/breakpoint`; any attribute access whose name starts and ends with
> `__` (dunder); any Name/attribute referencing forbidden modules
> (`os, subprocess, socket, shutil, pathlib, ctypes, importlib, io, builtins,
> signal, multiprocessing, threading`). The gate is a HEURISTIC, not a
> boundary — the docstring/comment block must say so plainly and cite the
> owner acceptance (2026-12-12) and the pilot-first rail. A would-write
> payload that the gate rejects leaves NO file (test-pinned).
>
> **B5.** Verdict semantics: ALL pairs match → `(True, [])`; any mismatch,
> non-zero exit, crash, or timeout → `(False, [<bounded reasons>])`.
> Comparison normalization (documented, applied to BOTH stdout and expected):
> per-line trailing-whitespace strip + trailing blank lines removed
> (`"\n".join(l.rstrip() for l in text.splitlines())`). Reason strings bounded
> (the module's reason-cap discipline), naming the pair index and a truncated
> expected/got. Noisy dataset pairs fail legitimately — no special-casing.
>
> **B6.** Per-dataset informational stats: sparse `schema_json` key
> `executed_test_stats`, present ONLY when the category's strategy is io_exec
> AND ≥1 io_pairs record was attempted this scan; value = dict with ALL keys
> `records_attempted, records_passed, records_failed, pairs_total,
> pairs_matched, gate_rejections, timeouts` (explicit zeros, the census
> idiom); rewritten each scan (last-scan semantics); surfaced sparsely on the
> manifest per-dataset entry (the census surfacing precedent, fixed end
> position). INFORMATIONAL ONLY: no 12th status, no re-eligibility change, no
> schema bump (SCHEMA_VERSION stays 11); the ONLY behavioral routing is the
> strategy's own `(bool, reasons)` verdict through the existing quarantine
> seam.
>
> **B7.** No new record fields: `_record_surface_sha` and the record field set
> byte-identical for identical inputs; dedup key target-only; staging record
> bytes unchanged; taxonomy frozen at 11.
>
> **B8.** `HARVESTER_VERSION` → `"0.9.0-exec1b"`. Forced pins per §4 — minimal
> literal/prose substitutions, every one listed (version literals + travelling
> present-tense prose; any verifier-name/help-surface pin the new spelling
> forces; the r9 manifest key-list pin IF the stats key surfaces there).
>
> **B9.** New suite `tests/test_exec1b_io_exec.py`, CRAFTED fixtures only:
> registration + config acceptance + defaults unchanged; the unconfigured
> byte-identity proof (B1); non-io passthrough (all four other classes, no
> subprocess spawned — spy-pinned); happy path (`s=input(); print(s.upper())`
> style with matching pairs); mismatch → False + bounded reason; crash
> (SyntaxError/runtime exception/non-zero exit) → False; timeout → False
> (monkeypatched tiny budget; no orphan process — pinned); gate rejections
> (import os / open / exec / dunder / getattr) → False + zero execution (the
> would-write file test); env scrub + `-I -B` + cwd isolation + temp cleanup
> (probe the actual subprocess call args/env via spy or a self-inspecting
> crafted program within the allowlist); stats sparse/explicit-zeros/manifest
> position/rewritten-each-scan; surface-sha invariance; taxonomy 11; falsification
> at the base (right-reason failures).
>
> **B10.** Battery: **1042 prior tests unweakened** + the new suite (exact
> counts); pyflakes 0 on module+tests+probe; sentinel 0/13 exit 0; default
> probes 0/13 exit 1 (not a gate); `--help` exit 0; tree_audit
> scope/byte-identity/EOL PASS; CR = 0 everywhere.
>
> **B11.** Budget/performance honesty: a comment block documents the
> coordinator-thread blocking (opt-in only), the worst-case bound (371 records
> × 10 s ≈ 62 min ceiling; typical milliseconds), and that `--revise` re-audit
> executes through the same seam. No parallelization of execution (the R-14
> threading contract: workers never touch the seam).
>
> **B12.** The security comment block (module, at the strategy): residual risk
> stated plainly (subprocess + gate = blast-radius limitation, NOT a security
> boundary; evasive code could still act as the process user), the owner
> acceptance date, the pilot-first rail (operator runs a scratch output/state
> DB before any production opt-in — the pilot is a POST-COMMIT operator step,
> NOT coder scope), and stage C (strong isolation) as the queued successor.

---

## 3. Binding context

- EXEC-1A (committed `616e361`): `classify_test_payload` +
  `TEST_PAYLOAD_CLASSES` + the census idiom (sparse key, explicit zeros,
  manifest end position, rewritten-each-scan, pop-for-independence). Reuse
  the classifier; follow the census wiring pattern for stats.
- The strategy seam: `VERIFIER_STRATEGIES` (operator spellings) →
  `FRESHNESS_STRATEGIES` (per-category, run()-owned) →
  `FRESHNESS_STRATEGY_REGISTRY` (callables). `_apply_verifier_strategies`
  wires config; conftest snapshots/restores the seam suite-wide. The r7
  registry-extension test pins the plug-in shape.
- The row loop calls `check_freshness(rec, category)` on the coordinator
  thread; `(False, reasons)` → `audit_failures` + quarantine. `--revise`
  re-audits through the same call. Do not change the seam shape.
- The real corpus shape (architect-verified): Codeforces-style scripts,
  `input()`/`print()`, pairs like `{'input': 'ApPLe', 'output': 'ApPLe'}`
  (stringified dicts, literal_eval-able). Pairs can be NOISY — a mismatch is a
  legitimate fail, never special-cased.
- Reason-string cap discipline: the module caps schema-map reasons; keep
  execution reasons bounded the same way (truncate expected/got).
- The HANDOFF-1 E3 byte-identity proof pattern (worktree at base + identical
  harness on both trees) is the model for B1's unconfigured proof.
- Version pins: grep exhaustively for `0.9.0-exec1a` and verifier-name pins
  (`git grep -n "exec1a\|python_ast_exec\|_verifier_names" tests/`). The
  TOMB-1/EXEC-1A lessons apply: present-tense prose travels with its forced
  pin; history prose stays; enumerate everything.

---

## 4. Expected file set / forced-pin carve-out

- Modified: `gemma_dataset_harvester.py`.
- New: `tests/test_exec1b_io_exec.py`,
  `qa_qc/reports/EXEC-1B_iter1_coder.md`.
- **Forced-pin carve-out (pre-approved, minimal substitutions ONLY):** any
  test pinning `HARVESTER_VERSION == "0.9.0-exec1a"` → `"0.9.0-exec1b"` with
  travelling present-tense prose; any exact verifier-name set / help-surface
  pin the new spelling forces; the r9 manifest key-list pin IF stats surface
  on the entry (fixed end position, precedent comment). List EVERY touched
  pin (file:line, old → new). If a pin's exactness is NOT forced, flag it
  instead of touching it.
- Fenced byte-identical: `qa_qc/probe_findings.py`, `categories.yaml`,
  `configs/`, `README.md` (the opt-in spelling is documented in the module
  help/docstrings; a README line is NOT in scope this iteration), cycle log,
  `.github/`, `pyproject.toml`, `requirements.txt`,
  `tests/test_exec1a_payload_census.py`, `tests/test_request_tombstone.py`
  EXCEPT its forced version pins (the EXEC-1A adjudication governs), the CA
  repo (read-only).

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests qa_qc/probe_findings.py
python qa_qc/probe_findings.py --expect-fixed
python qa_qc/probe_findings.py            # per-line judgement only; exit code is not a gate
python gemma_dataset_harvester.py --help
python qa_qc/tree_audit.py --expect "<declared modified>" --allow-untracked "<new test, report>"
git status --porcelain
git diff --stat f2d697d
```

Plus: falsification worktree at `f2d697d` (never git stash; remove after);
the B1 unconfigured byte-identity proof (base worktree vs working tree, same
crafted-input harness); CR byte scan; an orphan-process/temp-dir check after
the suite (no leftover python children, no tmp harness dirs).

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/EXEC-1B_iter1_coder.md`; end it and
your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: EXEC-1B — opt-in I/O-harness execution verifier (stage B)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: f2d697d
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1B_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  probes-default:   <n>/13 confirmed, exit <n>
  probes-sentinel:  PASS exit 0 | FAIL
  help:             PASS exit 0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  B1 .. B12         MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
FORCED_PINS:
  - <file:line> — <old> -> <new>   (every one)
TESTS_ADDED: <n>  # tests/test_exec1b_io_exec.py:<ids>
APPROACH:
  <3-6 sentences: design -> surface mapping>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <security surfaces to scrutinise; gate evasion classes; budget edges>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason; BLOCKED/NEEDS-DECISION must say
what decision is required.

---

## 7. Definition of done

- Every criterion B1–B12 met with named evidence; default runs byte-identical;
  execution bounded, gated, isolated, and honest about its residual risk.
- Battery green and unchanged apart from the new suite and forced pins.
- Falsification + byte-identity proven; no orphans; CR = 0.
