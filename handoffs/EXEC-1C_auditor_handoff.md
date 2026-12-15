# Auditor Handoff — `EXEC-1C` (iteration 2, final)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-15 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester` (code baseline `1c45803`, version 0.10.0-exec1c)
> **Reference (READ-ONLY):** `C:\Git\Corpus Architect` — must stay UNTOUCHED.
> **Precondition:** QAQC iteration 2 is **PASS** (`qa_qc/reports/EXEC-1C_iter2_qa.md`).
> **Dispatch:** `qa_qc/vibe_audit.ps1 -Model mistral-large-4-0` (read-only; read_file +
> grep + bash for targeted read-only checks).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna — distinct
families). Read-only final gate for the WSL2 Ubuntu + bubblewrap strong-isolation
backend. Do not repair; return APPROVE or REJECT with numbered findings.

**Write fallback:** read-only dispatch. Return the full report body in chat; the
architect persists it as `qa_qc/reports/EXEC-1C_iter2_audit.md`.

---

## 2. Inputs + decisions

- Design: `handoffs/EXEC-1C_design.md` (§2 environment probes, §4 architecture,
  §4.4 security posture).
- Contract: `handoffs/EXEC-1C_coder_handoff.md` (C1–C8); iteration-2 contract
  `handoffs/EXEC-1C_coder_handoff_iter2.md` (X1–X4).
- QAQC: `qa_qc/reports/EXEC-1C_iter2_qa.md` (PASS) + the probe
  `qa_qc/reports/EXEC-1C_iter2_qa_evidence/probe_exec1c.py`.
- Coder report: `qa_qc/reports/EXEC-1C_iter2_coder.md` (the coder hit its turn cap
  in both iterations; the report covers the whole task).
- Owner decision 2026-12-14: **WSL2 Ubuntu backend** (bubblewrap inside the VM);
  opt-in env backend, fail-closed preflight, accepted residual risk (VM kernel /
  user-namespace attack surface; distro/Python trust; ~200 ms wsl launch counted in
  the budget; gate still runs first).

**Changed files vs `1c45803`:** `gemma_dataset_harvester.py`;
`tests/test_exec1c_wsl.py` (new); `tests/test_exec1a_payload_census.py` (version
literal + the EXEC-1A pin adapted to the exact per-function census);
`tests/test_exec1b_io_exec.py` (version literal ONLY); the 6 other version-pin test
files. Everything else byte-identical.

---

## 3. Review dimensions

1. **C1 — backend selection + fail-closed preflight.** `_exec1c_backend` returns
   `process` for unset/empty/`process`, `wsl2` for `wsl2`, bounded `RuntimeError` for
   anything else. `_exec1c_distro` default `Ubuntu`. `_exec1c_preflight` probes
   `wsl.exe -d <distro> -e bwrap --version` and resolves python via
   `sh -c 'readlink -f "$(command -v python3)"'`; every failure (OSError, timeout,
   non-zero rc, empty path) raises a bounded `RuntimeError` naming the distro — NO
   fallback; cache `_EXEC1C_PREFLIGHT[distro]` only on success.
   `_exec1c_wsl_path` maps drive paths to `/mnt/<drive>/...` and rejects non-drive
   paths.
2. **C2 — exact argv/order.** `_exec1c_bwrap_argv`: `wsl.exe -d <distro> -e timeout
   --kill-after=1 "<budget:g>s" bwrap --unshare-all --die-with-parent --new-session
   --clearenv --setenv PATH /usr/bin:/bin`, the six ro-binds (`/usr`, `/lib`,
   `/lib64`, `/bin`, `/etc/alternatives`, `/etc/ld.so.cache`), `--proc /proc --dev
   /dev --tmpfs /tmp`, `--bind <wsl work> /work --chdir /work`, `prlimit
   --as=<EXEC1C_MEMORY_BYTES> --nproc=<EXEC1C_MAX_PROCS>`, then the inner
   `[python, -I, -B, /work/driver.py, /work/candidate.py, /work/inputs.json]` (or
   the `inner` test override). `prlimit` + options AFTER every bwrap option and
   immediately before the inner command. No `/mnt` bind except the explicit `/work`.
3. **C3 — spawn dispatch + process identity.** Env unset/`process` → spawn argv,
   scrubbed env, timeout byte-identical to EXEC-1B-BATCH (the 1266 baseline tests
   green). `wsl2` → preflight + bwrap argv, `env=None` (launcher inherits; bwrap
   clears the sandbox env), `timeout = budget + EXEC1C_WSL_GRACE_SECONDS`.
   Both `capture_output`, `stdin=DEVNULL`, `cwd=work_dir`.
4. **C4 — timeout mapping + parity.** `{124, 137}` on the `wsl2` backend is treated
   like `TimeoutExpired` (partial stdout kept, `timed_out=True`, `timeouts += 1`,
   completed pairs evaluated, first missing pair the failure point); a process-
   backend rc 124 stays a child-exit verdict; the outer grace timeout is a backstop;
   comparison/stats/reason cap/gate unchanged; no orphan.
5. **C5 — security posture prose.** The module block documents the WSL2 VM boundary
   + bubblewrap sandbox, the opt-in env vars, the fail-closed preflight, and the
   residual risk; the v1 default's heuristic-not-a-boundary note stays truthful.
6. **C6/C7 — tests/version/fences.** 1295 passed / 1 skipped (1266 + 29 new); the
   EXEC-1A pin adapted to the exact census `{"_io_exec_run_record": 1,
   "_exec1c_preflight": 2}` with the single top-level `subprocess` import + all
   exec/eval/compile assertions intact (non-vacuous: a 4th `subprocess.run` site
   kills it); `test_exec1b_io_exec.py` test functions unchanged (version literal
   only); `0.10.0-exec1c` in the module + forced pins; fenced paths byte-identical;
   CA repo clean; CR=0; `--help` exit 0; pyflakes 0.
7. **C8/X1 — falsification.** Five mutants are valid programs and killed by their
   intended tests (drop `--unshare-all`; preflight no probe; no 124/137 mapping;
   drop `prlimit --as`; a 4th `subprocess.run` site) + pristine control.
8. **Design coherence + residual risks.** Rule on: a work-dir path containing a
   space (wsl.exe argument quoting); the preflight cache keyed by distro vs a
   changed `GEMMA_EXEC1C_DISTRO`; the inner `timeout` 124/137 semantics vs the outer
   grace; `wsl.exe` launcher inheriting the Windows env while the sandbox is
   cleared; `/etc/passwd` not bound (only the six ro-binds); network blocked via
   `--unshare-all`; non-Windows/missing-WSL behaviour (fail closed, integration
   tests skip); `--revise`/seam/passthrough untouched; the coder turn-cap report
   gap; the admitted residual risk vs the owner decision.

---

## 4. Verdict rules

**APPROVE** only if the backend selection is fail-closed, the argv is exact and
minimal, the process backend is byte-identical, the timeout mapping preserves
parity and leaves no orphan, the sandbox boundary holds (`/mnt/c`, `/home`,
network), the pin adaptation is exact and non-vacuous, no test is weakened, fences
are clean, and no material defect survives. **REJECT** for: a fail-open fallback,
missing `--unshare-all`/`--die-with-parent`/`--clearenv`, a host path/network
visible in the sandbox, a changed process-backend spawn, a wrong timeout mapping,
a weakened pin/test, a fenced change, or an orphan — with a reproduction.

---

## 5. Return contract

Return the full report body in chat (the architect persists it). End with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend (iteration 2)
ROLE: AUDITOR
ITERATION: 2
MODE: A (repo access, read-only)
BASE_COMMIT: 1c45803
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.10.0-exec1c | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 .. C8 / X1 .. X4  MET | UNMET — <one-line evidence each>
INVARIANTS:
  fail-closed-preflight      HOLDS | FAILS — <evidence>
  exact-minimal-argv         HOLDS | FAILS — <evidence>
  process-backend-identity   HOLDS | FAILS — <evidence>
  timeout-mapping-no-orphan  HOLDS | FAILS — <evidence>
  sandbox-boundary           HOLDS | FAILS — <evidence>
MUTATIONS:
  (a) drop --unshare-all — KILLED | SURVIVED
  (b) no preflight probe — KILLED | SURVIVED
  (c) no 124/137 mapping — KILLED | SURVIVED
  (d) no prlimit args — KILLED | SURVIVED
  (e) 4th subprocess.run site — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```
