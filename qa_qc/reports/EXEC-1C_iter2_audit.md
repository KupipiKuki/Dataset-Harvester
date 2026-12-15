> Persisted 2026-12-15 by the Architect from the read-only `vibe_audit.ps1` dispatch
> (Mistral Large 4, `mistral-large-4-0`; evidence `%TEMP%\opencode\vibe\EXEC-1C-audit-1\evidence`;
> `tree_unchanged: true`, `outcome: finished`, exit 0, 144 s).

All evidence gathered. Composing the final audit report.

---

# EXEC-1C iteration 2 ΓÇö AUDITOR report

**Role/mode:** AUDITOR, MODE_A repo access, READ-ONLY (no tracked file modified; `git status --porcelain -uall` at return shows only the pre-existing uncommitted pin adaptation, 1 modified / 0 untracked). **Base:** `1c45803`. **HEAD at return:** `e6f36a9`.

**Method:** read the binding contract, design, QAQC report, coder report, and probe source in full; then verified the source directly (module security block, `_exec1c_backend`/`_exec1c_distro`/`_exec1c_preflight`/`_exec1c_wsl_path`/`_exec1c_bwrap_argv` at lines 3510ΓÇô3700, `_io_exec_run_record` dispatch/mapping at 4058ΓÇô4130, full `git diff 1c45803` hunk-by-hunk), the test files, fences, EOL, CA repo. Per the execution rules I did **not** re-run the full suite or the probe; I re-ran only targeted short checks: pyflakes exit 0, `--help` exit 0, version import `0.10.0-exec1c`, `pytest tests/test_exec1c_wsl.py -k "not integration"` ΓåÆ 25 passed / 4 deselected, `pytest tests/test_exec1a_payload_census.py` ΓåÆ 19 passed. The full battery (1295 passed / 1 skipped) and probe (35/35) values are QAQC's observed runs, cited as such.

## Dimension rulings

**C1 ΓÇö fail-closed preflight/backend/path: MET.** `_exec1c_backend` (l.3540): unset/empty/`process` ΓåÆ `process`; `wsl2` ΓåÆ `wsl2`; anything else ΓåÆ bounded `RuntimeError` naming the env var (Γëñ400 chars pinned). `_exec1c_distro` default `Ubuntu`. `_exec1c_preflight` (l.3565) runs both probes (`wsl.exe -d <distro> -e bwrap --version`; `sh -c 'readlink -f "$(command -v python3)"'`), catches `OSError`/`TimeoutExpired`, rejects non-zero rc and empty path, every failure a bounded `RuntimeError` naming `wsl2` + distro; `_EXEC1C_PREFLIGHT[distro]` assigned only after both succeed (l.3619). No fallback branch exists anywhere. `_exec1c_wsl_path` lowercases the drive, converts `\`ΓåÆ`/`, and raises bounded `RuntimeError` on non-drive/non-string input. Verified live by tests (7 failure-mode params, all asserting cache stays empty and probe ran) and by the probe.

**C2 ΓÇö exact argv/order: MET.** `_exec1c_bwrap_argv` (l.3645) emits exactly: `wsl.exe -d <distro> -e timeout --kill-after=1 "<budget:g>s" bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv PATH /usr/bin:/bin` + six `--ro-bind`s (`/usr /lib /lib64 /bin /etc/alternatives /etc/ld.so.cache`) + `--proc /proc --dev /dev --tmpfs /tmp` + `--bind <wsl-work> /work --chdir /work` + `prlimit --as=536870912 --nproc=64` + inner `[python, -I, -B, /work/driver.py, /work/candidate.py, /work/inputs.json]`. `prlimit`+options sit after every bwrap option and immediately before the inner command (pinned by `test_bwrap_argv_ordering_pins`: `prlimit_at == len(argv)-9`). The only host-path bind is `/work`; no `/mnt` bind. `test_bwrap_argv_exact_shape_and_order` pins the full literal list.

**C3 ΓÇö spawn dispatch + process identity: MET.** Diff hunk `@@ -3817,12 +4058,31 @@` shows the `else` (process) branch evaluates to the byte-identical EXEC-1B-BATCH call: same `[sys.executable, "-I", "-B", driver, candidate, inputs]` argv, `_io_exec_child_env()`, `EXEC1B_RECORD_BUDGET_SECONDS`, and the shared `subprocess.run(..., capture_output=True, cwd=work_dir, env=..., stdin=DEVNULL)`. wsl2 swaps in bwrap argv, `env=None` (launcher inherits; `--clearenv` clears inside), `timeout = budget + EXEC1C_WSL_GRACE_SECONDS (2.0)`. `test_default_process_spawn_is_byte_identical` pins the process spawn kwargs by spy.

**C4 ΓÇö 124/137 mapping, wsl2-only, parity, no orphan: MET.** Mapping guarded by `backend == "wsl2" and child_rc in (124, 137)` (l.4111): sets `timed_out`, `timeouts += 1`, keeps `proc.stdout` as partial protocol text; first missing pair becomes the failure point with the "timed out after k/N pairs" reason. Process-backend rc 124 stays a child-exit verdict (`test_process_backend_rc124_is_not_a_timeout`); wsl2 rc 1 stays an exit (`test_wsl2_other_returncodes_stay_exit_verdicts`). Comparison/stats/reason cap/gate unchanged (diff confirms only prose + dispatch + mapping hunks). Orphan-freedom: inner `timeout --kill-after=1` reaps inside the VM, `--die-with-parent`, and `subprocess.run` kills+reaps on the outer `TimeoutExpired`; QAQC probe observed `ps -eo args` with no `bwrap`/`/work/` after the hang test.

**C5 ΓÇö security posture prose: MET.** Module block (l.3203ΓÇô3260) documents the VM boundary, the per-record bwrap sandbox (namespaces, ro-binds, private /proc /dev /tmp, /work only, no /mnt/c, no /home, no network, `--clearenv`+PATH, `-I -B`), resource bounds, fail-closed preflight, residual risk (kernel/user-ns surface, distro trust, ~200 ms latency, gate first), and keeps the v1 heuristic-not-a-boundary statement truthful for the default process backend. Version-block comment (l.984ΓÇô998) matches.

**C6/C7 ΓÇö tests/version/fences: MET.** New `tests/test_exec1c_wsl.py` = 29 tests (12 pure + 7 parametrized preflight failures + 2 parametrized 124/137 + 4 misc + 4 integration; my targeted re-run: 25 passed, 4 integration deselected). EXEC-1A pin adapted to the exact per-function census `{"_io_exec_run_record": 1, "_exec1c_preflight": 2}` with the single top-level `import subprocess` pin and all exec/eval/compile zero-execution assertions intact (read in full, l.324ΓÇô408). Non-vacuous: the module has exactly 3 `subprocess.run` sites (l.3580, 3596 in `_exec1c_preflight`; l.4082 in `_io_exec_run_record`), matching the census; a 4th site breaks the dict equality (mutant (e) killed). The 7 other pin files changed version literal only (diff verified line-by-line); `test_exec1b_io_exec.py` test functions unchanged. `HARVESTER_VERSION = "0.10.0-exec1c"` (l.999, re-imported by me). Fenced paths: `git diff 1c45803 -- <12 fenced paths>` = 0 lines. CA repo `git status --porcelain` = empty. CR=0 on all 10 changed files (re-counted byte-wise). pyflakes exit 0, `--help` exit 0 (both re-run). QAQC full battery: 1295 passed / 1 skipped.

**C8/X1 ΓÇö five mutants: all KILLED** per the QAQC probe (35/35, pristine control exit codes `[0,0,0,0,0]`): (a) drop `--unshare-all` ΓåÆ exact-argv test; (b) preflight no probe ΓåÆ failure-mode tests; (c) no 124/137 mapping ΓåÆ `[124]`/`[137]` tests; (d) drop `prlimit --as` ΓåÆ exact-argv test; (e) 4th `subprocess.run` site ΓåÆ census pin. I verified each mutant anchor string exists verbatim in the current source, so the kills apply to this tree. QAQC additionally ran the adapted pin against pristine `1c45803` in a disposable worktree and it failed as intended (census `{'_io_exec_run_record': 1}`) ΓÇö non-vacuity proven both directions.

**C8-residual / design coherence:**
- *Path with spaces:* work dir travels as one argv element (no shell); test pins `Q:\Users\t\w d` ΓåÆ `/mnt/q/Users/t/w d`; QAQC's real run bound a temp dir containing a space successfully. HOLDS.
- *Preflight cache vs distro env:* cache keyed by distro, so a changed `GEMMA_EXEC1C_DISTRO` probes fresh; only a same-distro mid-process distro mutation could hit a warm cache ΓÇö per-process, test-cleared, bounded observation, not a defect.
- *Inner/outer timeout:* inner TERM at budget (124), KILL at budget+1 (137), outer backstop at budget+2.0 ΓÇö coherent ordering, both mapped to the same timeout verdict; no orphan.
- *Launcher env vs sandbox:* `env=None` at spawn is deliberate; `--clearenv --setenv PATH /usr/bin:/bin` is what the candidate sees. Documented in code and design.
- */etc/passwd not bound:* only the six ro-binds exist; QAQC observed `/etc/passwd` absent, `/mnt/c`, `/mnt/d`, `/home` absent, network connect raising; `/proc/1/root` resolves to the namespace's own root (expected with private `/proc`).
- *Non-Windows/missing WSL:* preflight `OSError` ΓåÆ bounded `RuntimeError` (fail-closed, unit-verified with `FileNotFoundError`); integration tests skip via `_wsl_ok()`. The POSIX passthrough in `_exec1c_bwrap_argv` is unreachable in production because preflight raises first.
- *--revise/seam/passthrough:* untouched ΓÇö every remaining diff hunk is comment prose; `_freshness_io_exec`/`_freshness_passthrough` bodies unchanged.
- *Turn-cap report gap:* coder hit its turn cap both iterations; the report covers the whole task and QAQC independently reproduced the battery and mutants (X4), so the gap is closed by firsthand probe evidence, not by coder assertion.
- *Residual risk vs owner decision:* matches the 2026-12-14 owner decision verbatim (VM kernel/user-ns surface, distro/Python trust, ~200 ms wsl launch in budget, gate first).

No material defect survives. No fail-open fallback, no missing isolation flag, no host path/network in the sandbox, no changed process spawn, no wrong timeout mapping, no weakened pin/test, no fenced change, no orphan.

```
=== HANDOFF RETURN ===
TASK: EXEC-1C ΓÇö WSL2 Ubuntu + bubblewrap strong-isolation backend (iteration 2)
ROLE: AUDITOR
ITERATION: 2
MODE: A (repo access, read-only)
BASE_COMMIT: 1c45803
HEAD_AT_RETURN: e6f36a9
TREE_AT_RETURN: 1 modified, 0 untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS 1295 passed, 1 skipped (QAQC iter2 full run; not re-run per execution rules; auditor targeted re-runs: test_exec1c_wsl.py -k "not integration" 25 passed/4 deselected, test_exec1a_payload_census.py 19 passed)
  pyflakes:         PASS exit 0 (auditor re-run)
  version:          PASS 0.10.0-exec1c (auditor re-run via import)
  help:             PASS exit 0 (auditor re-run)
  ca-untouched:     PASS clean (auditor re-run: git status --porcelain empty)
  scope:            CLEAN (git diff 1c45803: module + 10 test files + handoff/qa artifacts only; fenced paths 0 diff lines)
  eol:              CLEAN (CR=0 byte-counted on all 10 changed files)
CRITERIA:
  C1  MET ΓÇö _exec1c_backend process/wsl2/bounded-RuntimeError; _exec1c_distro default Ubuntu; _exec1c_preflight two probes, OSError/timeout/rc/empty all raise distro-naming RuntimeError, cache only on success, no fallback (gemma_dataset_harvester.py:3540-3621); _exec1c_wsl_path drive-only else raise (:3623-3642)
  C2  MET ΓÇö _exec1c_bwrap_argv (:3645-3700) exact literal argv pinned by test; prlimit+opts after all bwrap opts, immediately before inner; only host bind is /work; six ro-binds; no /mnt bind
  C3  MET ΓÇö diff hunk @@ -3817,12 +4058,31 @@: process else-branch byte-identical values (argv, _io_exec_child_env, budget timeout, capture/stdin/cwd); wsl2 swaps argv/env=None/budget+2.0; spy test pins both
  C4  MET ΓÇö `backend == "wsl2" and child_rc in (124,137)` (:4111) maps to timeout verdict with partial stdout; process rc124 stays exit verdict; outer backstop kills+reaps; QAQC probe observed no orphan bwrap//work
  C5  MET ΓÇö module security block (:3203-3260) + version comment (:984-998): VM boundary, sandbox binds, fail-closed preflight, residual risk; v1 heuristic note truthful
  C6  MET ΓÇö 29 new tests; pin census exact; 7 pin files version-literal-only (line-verified); test_exec1b_io_exec.py functions unchanged
  C7  MET ΓÇö 1295/1 (QAQC), pyflakes 0, help 0, version 0.10.0-exec1c, fenced 0 diff, CA clean, CR=0 (all re-verified by auditor where short)
  C8  MET ΓÇö five mutants KILLED by intended tests, pristine control [0,0,0,0,0] (QAQC probe 35/35; anchors verified verbatim in source)
  X1  MET ΓÇö census {"_io_exec_run_record":1, "_exec1c_preflight":2} matches the 3 real sites (l.3580,3596,4082); import + exec/eval/compile pins intact; pre-1c45803 worktree run fails as intended
  X2  MET ΓÇö QAQC full battery 1295 passed/1 skipped reproduced and reported
  X3  MET ΓÇö QAQC probe ran all five mutants + control, rc=1 each kill
  X4  MET ΓÇö coder report read; central claims independently reproduced by QAQC probe
INVARIANTS:
  fail-closed-preflight      HOLDS ΓÇö every failure mode raises bounded RuntimeError naming wsl2+distro; cache write only after both probes succeed; no fallback branch exists
  exact-minimal-argv         HOLDS ΓÇö literal-list test pins full argv/order; prlimit position pinned; single /work host bind
  process-backend-identity   HOLDS ΓÇö else-branch evaluates to identical argv/env/timeout; 1266 baseline tests green in QAQC battery; spy pin test
  timeout-mapping-no-orphan  HOLDS ΓÇö wsl2-only 124/137 mapping with parity (partial pairs evaluated, timeouts+=1, k/N reason); inner timeout + die-with-parent + run() reap; probe census found no orphan
  sandbox-boundary           HOLDS ΓÇö QAQC real probe: /mnt/c, /mnt/d, /home, /etc/passwd absent; network connect raises; only six ro-binds + private /proc /dev /tmp + /work
MUTATIONS:
  (a) drop --unshare-all ΓÇö KILLED (test_bwrap_argv_exact_shape_and_order, rc=1)
  (b) no preflight probe ΓÇö KILLED (test_preflight_every_failure_is_a_bounded_runtime_error, rc=1)
  (c) no 124/137 mapping ΓÇö KILLED (test_wsl2_returncode_124_137_maps_to_timeout[124]/[137], rc=1)
  (d) no prlimit args ΓÇö KILLED (test_bwrap_argv_exact_shape_and_order, rc=1)
  (e) 4th subprocess.run site ΓÇö KILLED (test_module_has_no_execution_surface, rc=1)
FINDINGS:
  1. [observation] gemma_dataset_harvester.py:3663 ΓÇö POSIX work-dir passthrough in _exec1c_bwrap_argv is unreachable in production (preflight fails closed on non-Windows); test seam only
  2. [observation] _EXEC1C_PREFLIGHT is per-process per-distro; a same-distro distro mutation mid-process reuses the warm cache ΓÇö bounded, test-cleared, not a defect
  3. [observation] coder turn-cap gap (both iterations) is closed by QAQC's independent probe reproduction, not by coder assertion alone
  4. [observation] QAQC observed /proc/1/root resolves to the namespace's own root ΓÇö expected with private /proc, not a host leak
REQUIRED-CHANGES:
  (none)
SUGGESTIONS:
  - commit the pending pin adaptation (tests/test_exec1a_payload_census.py, the sole 1-modified file) at the next checkpoint ΓÇö architect
UNVERIFIED:
  - full pytest 1295 passed/1 skipped and probe 35/35 ΓÇö ASSERTED from QAQC iter2 report (not re-run by auditor per execution rules; targeted subsets re-run and green)
  - WSL2 real integration (record pass/mismatch/boundary/hang-no-orphan) ΓÇö ASSERTED from QAQC probe output on this host
VERDICT: APPROVE
=== END RETURN ===
```