# EXEC-1C — strong isolation design record (owner-approved 2026-12-14)

**Status:** APPROVED (owner 2026-12-14: "WSL2 Ubuntu backend"). Architect-owned;
the coder implements it, QAQC and the auditor verify it.

---

## 1. Why

EXEC-1B's subprocess + static AST pre-gate is a **blast-radius limitation, not a
security boundary** (owner-accepted 2026-12-12). Stage C replaces the same-user
process posture with strong isolation: the candidate must not see the Windows
filesystem, the user's home, the network, or the harness process.

## 2. Environment survey (verified 2026-12-14 on this host)

- Windows 11 Home 10.0.26300; **no** Docker/Podman, **no** Windows Sandbox.
- **WSL2** default distro **Ubuntu** (version 2), systemd PID 1, Python
  **3.14.4** (`/usr/bin/python3.14`), **bubblewrap 0.11.1** (`bwrap`),
  `unshare -rm` works, `timeout` (fractional durations, e.g. `1.5s`), `prlimit`,
  `systemd-run --user` works, `wsl.exe` warm call ≈ 200–240 ms.
- `/mnt/c` is mounted rw 9p by default and writable by uid 1000 — **the design
  must hide it**.

### Feasibility probes (observed)

`wsl.exe -d Ubuntu -e timeout --kill-after=1 5 bwrap --unshare-all
--die-with-parent --new-session --clearenv --setenv PATH /usr/bin:/bin
--ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib64
--ro-bind /bin /bin --ro-bind /etc/alternatives /etc/alternatives
--ro-bind /etc/ld.so.cache /etc/ld.so.cache --proc /proc --dev /dev --tmpfs /tmp
--bind <win-work-dir> /work --chdir /work
prlimit --as=536870912 --nproc=64 /usr/bin/python3.14 -I -B /work/candidate.py`

Inside: `/mnt/c` invisible, `/home` invisible, network blocked (`OSError`),
stdin/stdout work, `/work` rw, exit 0; a hanging candidate returns **124** from
the inner `timeout` with no leftover bwrap/python process.

## 3. Owner decision

**WSL2 Ubuntu backend**, built on **bubblewrap inside the VM**. One child per record
(the EXEC-1B-BATCH driver protocol is reused unchanged): JSONL results on stdout,
expected outputs stay in the Windows parent.

## 4. Architecture

### 4.1 Backend selection (opt-in, fail closed)

- Env var **`GEMMA_EXEC1C_BACKEND`**: unset/empty/**`process`** → the existing v1
  same-OS process backend (unchanged); **`wsl2`** → the WSL2 backend; any other
  value → a bounded `RuntimeError` (unknown backend), never a fallback.
- Env var **`GEMMA_EXEC1C_DISTRO`** (default `Ubuntu`; empty → default).
- Rationale: the backend is an operator/deployment fact, not a request field; an env
  var adds **no** config key, no verifier spelling, no schema change, and no CA
  lockstep (the CA subprocess inherits the environment).
- **Fail closed:** `_exec1c_preflight(distro)` resolves the sandbox Python and
  verifies `bwrap`:
  1. `wsl.exe -d <distro> -e bwrap --version` (rc 0);
  2. `wsl.exe -d <distro> -e sh -c 'readlink -f "$(command -v python3)"'`
     (rc 0, non-empty path).
  Any failure (missing `wsl.exe`, distro, `bwrap`, Python, timeout, non-zero rc)
  raises a **bounded `RuntimeError`** naming the backend and distro — never a silent
  fall back to the process backend. Result is cached per distro for the process
  (`_EXEC1C_PREFLIGHT: Dict[str, str]`, distro → python path); tests clear it when
  monkeypatching env/probes.

### 4.2 Pure helpers (unit-testable)

- `_exec1c_backend() -> str`: `"process"` or `"wsl2"` (validates the env value).
- `_exec1c_distro() -> str`: env or `"Ubuntu"`.
- `_exec1c_wsl_path(windows_path: str) -> str`: `C:\a\b` → `/mnt/c/a/b`
  (drive lowercased, backslashes → `/`; a non-drive path raises a bounded
  `RuntimeError`).
- `_exec1c_bwrap_argv(work_dir, python_path, distro, inner: Sequence[str] | None = None) -> list[str]`:
  the full spawn argv, with constants:
  `EXEC1C_WSL_GRACE_SECONDS = 2.0`, `EXEC1C_MEMORY_BYTES = 536870912`,
  `EXEC1C_MAX_PROCS = 64`. Shape:
  `[wsl.exe, -d, distro, -e, timeout, --kill-after=1, "<budget:g>s",
    bwrap, --unshare-all, --die-with-parent, --new-session,
    --clearenv, --setenv, PATH, /usr/bin:/bin,
    --ro-bind, /usr, /usr, --ro-bind, /lib, /lib, --ro-bind, /lib64, /lib64,
    --ro-bind, /bin, /bin, --ro-bind, /etc/alternatives, /etc/alternatives,
    --ro-bind, /etc/ld.so.cache, /etc/ld.so.cache,
    --proc, /proc, --dev, /dev, --tmpfs, /tmp,
    --bind, <wsl work dir>, /work, --chdir, /work,
    prlimit, --as=<EXEC1C_MEMORY_BYTES>, --nproc=<EXEC1C_MAX_PROCS>,
    *(inner or [python_path, "-I", "-B", "/work/driver.py", "/work/candidate.py", "/work/inputs.json"])]`
  Note the ordering: `prlimit` and its options come AFTER every bwrap option and
  immediately before the inner command. `inner` is a test seam for the sandbox
  boundary probe (the production call passes `None`).

### 4.3 Spawn (per record, only the child argv/env/timeout change)

1. Parent writes `candidate.py`, `driver.py`, `inputs.json` (inputs only) to the
   per-record Windows temp dir (EXEC-1B-BATCH, unchanged).
2. `_exec1c_backend()`:
   - `process` → `[sys.executable, "-I", "-B", driver_path, candidate_path,
     inputs_path]`, `env=_io_exec_child_env()`, `timeout=EXEC1B_RECORD_BUDGET_SECONDS`
     (byte-identical to EXEC-1B-BATCH; all existing tests stay green).
   - `wsl2` → `python_path = _exec1c_preflight(distro)`;
     argv = `_exec1c_bwrap_argv(work_dir, python_path, distro)`;
     `env=None` (the **Windows launcher** inherits the env; the sandbox env is
     cleared inside bwrap);
     `timeout=EXEC1B_RECORD_BUDGET_SECONDS + EXEC1C_WSL_GRACE_SECONDS`.
   Both: `capture_output=True`, `stdin=DEVNULL`, `cwd=work_dir`.
3. **Timeout mapping (WSL2 only):** the inner `timeout` returns **124** (TERM) or
   **137** (KILL after grace) before the outer timeout fires. When the backend is
   `wsl2` and `proc.returncode in {124, 137}`, treat it exactly like
   `TimeoutExpired`: keep `proc.stdout` as the partial protocol text,
   `timed_out = True`, `stats["timeouts"] += 1`, and evaluate the completed pairs;
   the first missing pair is the failure point with the "record budget ... timed
   out after k/N pairs (pair k has no result)" reason. The outer
   `TimeoutExpired` branch remains as the hard stop and uses the same handling.
4. Comparison, stats keys, reason cap, verdict: **unchanged** from EXEC-1B-BATCH
   (same gate first, same inputs-only child, same JSONL protocol).

### 4.4 Security posture (replace the stage-C-queued wording)

- **VM boundary:** WSL2 runs a Linux kernel in a Hyper-V VM, separate from Windows.
- **Per-record sandbox inside the VM:** bubblewrap user/mount/net/pid/ipc/uts
  namespaces (`--unshare-all`) + `--die-with-parent` + `--new-session`; only
  read-only system binds (`/usr`, `/lib`, `/lib64`, `/bin`, `/etc/alternatives`,
  `/etc/ld.so.cache`), a private `/proc`/`/dev`/`/tmp`, and the per-record `/work`
  (rw); **no `/mnt/c`, no `/home`, no network**, cleared environment
  (`--clearenv` + `PATH`), `-I -B`.
- **Resource bounds:** `prlimit` address space/process count + the 10 s record
  budget + inner `timeout --kill-after=1` + outer `budget + 2 s` hard stop.
- **Residual risk:** the Linux kernel/user-namespace attack surface inside the VM
  (an escape lands in the Ubuntu VM, not on the Windows host); the distro and its
  Python must be trusted; `wsl.exe` launch latency (~200 ms) counts against the
  record budget; the static pre-gate still runs first as defense in depth.
- **What is NOT changed:** the gate, pairs parse, normalize, verdict rules, stats
  keys, schema/taxonomy, seam wiring, the v1 process backend (still the default).

## 5. Version

`HARVESTER_VERSION` → `"0.10.0-exec1c"` (forced version pins enumerated by grep).

## 6. Out of scope

- Non-Windows hosts, dedicated WSL distro provisioning, cgroup policy tuning,
  network namespace inside the Windows host, the CA repo.
