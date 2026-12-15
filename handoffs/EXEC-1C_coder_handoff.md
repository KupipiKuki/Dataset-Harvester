# Coder Handoff — `EXEC-1C` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester`
> **Base commit (HEAD):** `1c45803`
> **Working tree at issue:** CLEAN
> **Baseline at issue:** **1266 passed / 1 skipped**
> **Authority:** owner decision 2026-12-14 ("WSL2 Ubuntu backend") +
> `handoffs/EXEC-1C_design.md` (binding design record). Build the WSL2 strong-
> isolation backend on top of the EXEC-1B-BATCH driver.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the WSL2 Ubuntu + bubblewrap
execution backend, opt-in via `GEMMA_EXEC1C_BACKEND=wsl2`, fail-closed, leaving the
default process backend byte-identical. You do not verify your own work — an
independent QAQC pass follows.

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip existing
tests except the enumerated forced version pins; no new dependencies (stdlib only);
no commits; UTF-8/LF (CR=0); tests offline **except** the WSL integration tests,
which MUST skip cleanly when `wsl.exe`/distro/`bwrap` is absent (they run on this
host); never write to the checkout's `harvested_datasets/`, `harvester_state.db`,
or `live_*`; the CA repo (`C:\Git\Corpus Architect`) is READ-ONLY; no orphan
processes/temp dirs.

**Turn-budget advice (two prior coders hit their cap):** edit in small steps, run
`pytest tests/test_exec1c_wsl.py -q` + targeted `-k` subsets while iterating, and
run the full suite ONCE at the end. Write the coder report and return block before
you run out of turns.

---

## 2. Acceptance criteria (verbatim — each needs named evidence)

> **C1 — backend selection + fail-closed preflight (pure helpers).** Add
> `EXEC1C_BACKEND_ENV = "GEMMA_EXEC1C_BACKEND"`,
> `EXEC1C_DISTRO_ENV = "GEMMA_EXEC1C_DISTRO"` (default `Ubuntu`),
> `EXEC1C_WSL_GRACE_SECONDS = 2.0`, `EXEC1C_MEMORY_BYTES = 536870912`,
> `EXEC1C_MAX_PROCS = 64`, and `_EXEC1C_PREFLIGHT: Dict[str, str]`.
> `_exec1c_backend() -> str`: unset/empty/`process` → `"process"`; `wsl2` →
> `"wsl2"`; anything else → bounded `RuntimeError`. `_exec1c_distro()`: env or
> `"Ubuntu"` (empty → default). `_exec1c_preflight(distro) -> str`: checks
> `wsl.exe -d <distro> -e bwrap --version` (rc 0) and
> `wsl.exe -d <distro> -e sh -c 'readlink -f "$(command -v python3)"'`
> (rc 0 + non-empty path); caches distro→python path in `_EXEC1C_PREFLIGHT`; any
> failure (OSError, timeout, non-zero rc, empty path) raises a bounded
> `RuntimeError` naming the backend/distro — NEVER a fallback to `process`.
> `_exec1c_wsl_path(windows_path) -> str`: `C:\a\b` → `/mnt/c/a/b` (drive
> lowercased, `\` → `/`; non-drive → bounded `RuntimeError`).
>
> **C2 — argv builder (pure).**
> `_exec1c_bwrap_argv(work_dir, python_path, distro, inner=None) -> list[str]`
> returns exactly the shape in design §4.2: `[wsl.exe, -d, distro, -e, timeout,
> --kill-after=1, "<budget:g>s", bwrap, --unshare-all, --die-with-parent,
> --new-session, --clearenv, --setenv, PATH, /usr/bin:/bin, --ro-bind /usr /usr,
> --ro-bind /lib /lib, --ro-bind /lib64 /lib64, --ro-bind /bin /bin,
> --ro-bind /etc/alternatives /etc/alternatives, --ro-bind /etc/ld.so.cache
> /etc/ld.so.cache, --proc /proc, --dev /dev, --tmpfs /tmp,
> --bind <wsl work dir> /work, --chdir /work, prlimit,
> --as=<EXEC1C_MEMORY_BYTES>, --nproc=<EXEC1C_MAX_PROCS>, *(inner or
> [python_path, -I, -B, /work/driver.py, /work/candidate.py,
> /work/inputs.json])]`. `prlimit` + its options come AFTER every bwrap option and
> immediately before the inner command. `<budget:g>s` uses
> `EXEC1B_RECORD_BUDGET_SECONDS`.
>
> **C3 — spawn dispatch in `_io_exec_run_record`.** When `_exec1c_backend()` is
> `"process"` the child spawn is BYTE-IDENTICAL to EXEC-1B-BATCH
> (`[sys.executable, -I, -B, driver_path, candidate_path, inputs_path]`,
> `env=_io_exec_child_env()`, `timeout=EXEC1B_RECORD_BUDGET_SECONDS`). When
> `"wsl2"`: `python_path = _exec1c_preflight(distro)`; argv =
> `_exec1c_bwrap_argv(work_dir, python_path, distro)`; `env=None` (launcher
> inherits; the sandbox env is cleared inside bwrap);
> `timeout=EXEC1B_RECORD_BUDGET_SECONDS + EXEC1C_WSL_GRACE_SECONDS`. Both keep
> `capture_output=True`, `stdin=subprocess.DEVNULL`, `cwd=work_dir`. The temp dir
> files (`candidate.py`, `driver.py`, `inputs.json` inputs-only) are unchanged.
>
> **C4 — timeout mapping (WSL2 only) + parity.** On the `wsl2` backend, a child
> returncode in `{124, 137}` (inner `timeout` TERM / KILL) is treated exactly like
> `TimeoutExpired`: keep `proc.stdout` as the partial protocol text, set
> `timed_out = True`, `stats["timeouts"] += 1`, evaluate the completed pairs, and
> make the first missing pair the failure point with the existing
> "record budget ... timed out after k/N pairs (pair k has no result)" reason. The
> outer `TimeoutExpired` branch remains (grace backstop) with the same handling.
> Comparison, stats keys, reason cap, gate, and verdicts are unchanged; the
> process backend's behaviour is untouched.
>
> **C5 — security posture prose.** Update the module security block so it no longer
> says stage C is "queued": document the WSL2 VM boundary + bubblewrap sandbox
> (`--unshare-all`, no `/mnt/c` / `/home` / network, ro system binds, private
> `/proc` `/dev` `/tmp`, `/work` rw only, `--clearenv`, `-I -B`, `prlimit`,
> `timeout --kill-after`, `--die-with-parent`), the opt-in env vars, the
> fail-closed preflight, and the residual risk (VM kernel/user-namespace attack
> surface; distro/Python trust; ~200 ms wsl launch counted in the budget; the gate
> still runs first). Keep the v1 process backend's heuristic-not-a-boundary note
> truthful for the default.
>
> **C6 — tests.** New `tests/test_exec1c_wsl.py`:
> (a) **pure/offline** (always run): `_exec1c_backend` for unset/empty/`process`/
> `wsl2`/unknown; `_exec1c_distro`; `_exec1c_wsl_path` (drive case, separators,
> non-drive error); `_exec1c_bwrap_argv` exact shape/order (`--unshare-all`,
> `--die-with-parent`, `--new-session`, `--clearenv`, the ro-binds, `/proc`,
> `/dev`, `/tmp`, `--bind ... /work`, `--chdir /work`, `prlimit --as`/`--nproc`,
> the budget string, the default inner driver argv and an `inner` override);
> preflight success (monkeypatched `subprocess.run` → rc 0 + python path, cached)
> and EVERY failure mode (wsl missing/OSError, bwrap rc≠0, python rc≠0/empty) →
> bounded `RuntimeError` naming the distro, no fallback; the 124/137 timeout-
> mapping unit test with a monkeypatched `subprocess.run` returning rc 124 and a
> partial protocol line (assert `timeouts == 1`, partial pair evaluated, "timed
> out", first missing pair); backend unset leaves the process spawn argv/timeout
> unchanged.
> (b) **integration** (`skipif` when `wsl.exe` + distro + `bwrap` unavailable; the
> probe MUST run on this host): a real record through `_freshness_io_exec` with
> `GEMMA_EXEC1C_BACKEND=wsl2` passes (`print(input().upper())`); a mismatch fails
> with "output mismatch"; a hanging record (small monkeypatched record budget,
> e.g. 2.0) fails with "timed out", `stats["timeouts"] == 1`, and no surviving
> `bwrap`/`python3` for the work dir; a **sandbox boundary probe** using
> `_exec1c_bwrap_argv(..., inner=[python, "-I", "-B", "/work/probe.py"])` where
> `probe.py` asserts `/mnt/c` absent, `/home` absent, and a socket connect raises;
> the `--help`/version tests unchanged. Do NOT weaken or delete any existing test.
>
> **C7 — battery + fences + version.** `HARVESTER_VERSION` → `"0.10.0-exec1c"`;
> update the forced version pins (grep the old `0.9.0-exec1b2` literal across
> `tests/`: the 7 pin files + `test_exec1b_io_exec.py`; enumerate file:line). Full
> suite: **1266 prior tests green** + the new tests (exact counts); pyflakes 0;
> `--help` exit 0; CR=0; no orphan processes/temp dirs; fences byte-identical:
> `docs/`, README, `categories.yaml`, `configs/`, `live*`, `qa_qc/cycle_log.md`,
> `.github/`, `pyproject.toml`, `requirements.txt`, the CA repo.
>
> **C8 — falsification (on copies outside the repo).** Prove each mutant kills its
> intended test: (a) drop `--unshare-all` from `_exec1c_bwrap_argv` → the argv unit
> test (and/or the sandbox integration probe) goes red; (b) make `_exec1c_preflight`
> return a hard-coded python path without probing → the preflight-failure test goes
> red; (c) remove the `{124, 137}` timeout mapping → the timeout-mapping unit test
> goes red; (d) drop the `prlimit`/`--as`/`--nproc` args from the argv → the argv
> unit test goes red. Pristine-copy control passes all four.

---

## 3. Binding context

- Design record: `handoffs/EXEC-1C_design.md` (all constants/flags/ordering/
  residual risk). EXEC-1B-BATCH code: `_IO_EXEC_DRIVER_SOURCE`,
  `_io_exec_run_record` (spawn at ~:3821), `_IO_EXEC_FORBIDDEN_ATTRS`, stats seam.
- On this host: `wsl.exe -d Ubuntu -e ...` works (Ubuntu v2, Python 3.14.4 at
  `/usr/bin/python3.14`, bwrap 0.11.1); the probe commands in design §2 are
  observed. `wsl.exe` warm latency ≈ 200 ms.
- `_io_exec_child_env()` is ONLY for the process backend; the WSL launcher
  inherits the Windows env (`env=None`) and bwrap clears the sandbox env.
- The inner `timeout` returns 124 (TERM) / 137 (KILL after 1 s) before the outer
  `budget + 2 s` hard stop — hence the C4 mapping.
- Existing EXEC-1B-BATCH tests spy on `gh.subprocess.run`; with the env var unset
  they must see exactly the old argv/timeout/env. Clear `_EXEC1C_PREFLIGHT`
  between tests that monkeypatch env/probes.
- The CA repo is READ-ONLY; never write the checkout's state/output dirs.

---

## 4. Expected file set

- Modified: `gemma_dataset_harvester.py`; the forced version-pin test files (grep
  set) — literal substitutions only.
- New: `tests/test_exec1c_wsl.py`; `qa_qc/reports/EXEC-1C_iter1_coder.md` (+
  optional evidence under `qa_qc/reports/EXEC-1C_iter1_coder_evidence/`).
- Fenced byte-identical: everything else (including `tests/test_exec1b_io_exec.py`
  beyond its version literal).

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes gemma_dataset_harvester.py tests
python gemma_dataset_harvester.py --help   # exit 0
git status --porcelain -uall
git -C "C:\Git\Corpus Architect" status --porcelain   # CLEAN
```

Plus the four C8 mutants on copies, the CR byte scan, and an orphan census after
the WSL timeout integration test.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/EXEC-1C_iter1_coder.md` and end it and
your chat reply with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 1c45803
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1C_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.10.0-exec1c | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 .. C8          MET | UNMET — <one-line evidence each>
VERSION_PINS:
  - <file:line> old -> new
NEW_TESTS:
  - <test id> — <what it pins>
INTEGRATION_TESTS:
  - <test id> — ran | skipped (<reason>)
MUTANTS:
  - (a) drop --unshare-all — KILLED by <test> | SURVIVED
  - (b) no preflight probe — KILLED by <test> | SURVIVED
  - (c) no 124/137 mapping — KILLED by <test> | SURVIVED
  - (d) no prlimit args — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
