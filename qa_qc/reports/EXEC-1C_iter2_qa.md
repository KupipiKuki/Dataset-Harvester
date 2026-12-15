# EXEC-1C iteration 2 — QAQC report

## 1. Header

- Task: EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend, iteration 2
- Role/mode: QAQC / A (repo access); independent reviewer (coder: GLM 5.3)
- Base: `1c45803`; HEAD: `3e46659`; date: 2026-12-15
- Tree at start: one modified tracked file (`tests/test_exec1a_payload_census.py`); at return: one modified tracked file plus this untracked QA report.

## 2. Commands run + output

### Required probe (exact invocation, executed once)

Command: `python qa_qc/reports/EXEC-1C_iter2_qa_evidence/probe_exec1c.py`

```text
PASS  pytest suite  -- 1295 passed, 1 skipped in 139.85s (0:02:19)
PASS  pyflakes  -- exit=0
PASS  version 0.10.0-exec1c  -- 0.10.0-exec1c
PASS  --help exit 0
PASS  fenced files byte-identical
PASS  CA repo clean
PASS  EOL CR=0  -- {}
PASS  test_exec1b_io_exec.py test functions unchanged
PASS  EXEC-1A pin: no removed test; only the pin function changed  -- removed=[] changed=['test_module_has_no_execution_surface']
PASS  EXEC-1A pin uses the exact census {_io_exec_run_record:1, _exec1c_preflight:2}
PASS  old version literal gone from tests
PASS  backend default process
PASS  distro default Ubuntu
PASS  backend wsl2
PASS  unknown backend raises RuntimeError
PASS  distro env
PASS  wsl path C:\a\b -> /mnt/c/a/b
PASS  wsl path forward slashes + lower
PASS  wsl path non-drive raises
PASS  bwrap argv exact shape/order  -- wsl.exe -d Ubuntu -e timeout --kill-after=1 10s bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv PATH /usr/bin:/bin --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib
PASS  preflight failure raises RuntimeError (no fallback)
PASS  preflight success returns python path
PASS  wsl2 rc=124 -> timeout branch + partial stdout  -- ['io-exec: record budget (10.0s) timed out after 1/2 pairs (pair 1 has no result)'] stats={'records_attempted': 1, 'records_passed': 0, 'records_failed': 1, 'pairs_total': 2, 'pairs_matched': 1, 'gate_rejections': 0, 'timeouts': 1}
PASS  process backend spawn unchanged
PASS  WSL2 real record passes  -- reasons=[]
PASS  WSL2 mismatch quarantines  -- ['io-exec: pair 0 output mismatch (expected: XYZ | got: ABC)']
PASS  WSL2 sandbox boundary (/mnt/c, /home, network blocked)  -- rc=0 err=b''
PASS  WSL2 hang -> timed out, timeouts==1  -- ['io-exec: record budget (2.0s) timed out after 0/1 pairs (pair 0 has no result)'] stats={'records_attempted': 1, 'records_passed': 0, 'records_failed': 1, 'pairs_total': 1, 'pairs_matched': 0, 'gate_rejections': 0, 'timeouts': 1}
PASS  WSL2 no orphan bwrap/python3 for /work after timeout
PASS  pristine control passes all five kill tests  -- exit codes=[0, 0, 0, 0, 0]
PASS  mutant (a) drop --unshare-all killed  -- rc=1 FAILED tests/test_exec1c_wsl.py::test_bwrap_argv_exact_shape_and_order - Asse...
PASS  mutant (b) preflight no probe killed  -- rc=1 E       Failed: DID NOT RAISE RuntimeError
PASS  mutant (c) no 124/137 mapping killed  -- rc=1 FAILED tests/test_exec1c_wsl.py::test_wsl2_returncode_124_137_maps_to_timeout[124]
PASS  mutant (d) drop prlimit --as killed  -- rc=1 FAILED tests/test_exec1c_wsl.py::test_bwrap_argv_exact_shape_and_order - Asse...
PASS  mutant (e) 4th subprocess.run site killed  -- rc=1 FAILED tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface

SUMMARY: 35 passed, 0 failed
```

### Full independent battery

`python -m pytest tests/ -q`

```text
1295 passed, 1 skipped in 137.58s (0:02:17)
```

`python -m pyflakes gemma_dataset_harvester.py`

```text
[no output; exit code 0]
```

`python gemma_dataset_harvester.py --help` exited 0. `python -c "import gemma_dataset_harvester as g; print(g.HARVESTER_VERSION)"` emitted `0.10.0-exec1c`. The script does not accept `--version` (it printed argparse usage/error); version was therefore checked by import, the probe, and the full tests, not claimed as a supported CLI option.

`git status --porcelain -uall; git diff --check 1c45803`:

```text
 M tests/test_exec1a_payload_census.py
```

No diff-check findings. After writing this report, the report itself is the sole expected untracked file.

### Pre-EXEC-1C regression falsification worktree

Created a detached disposable worktree at `1c45803`, copied the adapted census test into that worktree (no checkout changes), and ran:
`python -m pytest tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface -q`

```text
F                                                                        [100%]
FAILED tests/test_exec1a_payload_census.py::test_module_has_no_execution_surface
AssertionError: unexpected subprocess.run census {'_io_exec_run_record': 1}
1 failed in 0.66s
pre_exec1c_pin_rc=1
```

The failure is the intended census mismatch: pre-EXEC-1C has only the child-spawn site, not the two sanctioned preflight sites. Worktree was removed after the run.

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| C1 backend selection/preflight | MET | Source at `_exec1c_preflight` performs both checks, bounds errors with distro context, caches only a successful nonempty path per distro. Probe validates failure/success; WSL real runs. |
| C2 exact sandbox argv | MET | `_exec1c_bwrap_argv` ordering matches contract; probe and tests assert exact list/order; no additional `/mnt` bind. |
| C3 dispatch/process identity | MET | Source dispatches unchanged process argv/env/timeout and WSL2 argv/env/timeout. Unit spy confirms process identity and WSL spawn kwargs. |
| C4 timeout mapping/parity | MET | `{124,137}` mapping guarded by `backend == "wsl2"`; partial protocol pair retained. Tests include process rc 124 as normal child exit. |
| C5 security prose | MET | Module security block describes shipped opt-in backend, sandbox/VM boundaries, fail-closed preflight and residual risk; default process backend is still described as heuristic, not a boundary. |
| C6 tests/integration | MET | `tests/test_exec1c_wsl.py`: 29 passed, 0 skipped in the probe/full suite; real pass, mismatch, timeout/orphan and boundary exercised. |
| C7 battery/version/fences | MET | Full pytest 1295/1; pyflakes 0; help 0; version 0.10.0-exec1c; CR=0; probe reports fence identity and CA clean. |
| C8 falsification | MET | Probe ran five mutants and pristine control; each mutant rc=1 and intended test named in output; pristine exit codes all 0. |
| X1 adapted pin | MET | Exact census `{"_io_exec_run_record": 1, "_exec1c_preflight": 2}`; import and exec/eval/compile assertions retained. Pre-EXEC-1C worktree test fails for missing preflight sites. |
| X2 full battery | MET | Independently rerun exact requested pytest command: 1295 passed, 1 skipped; pyflakes exit 0; help/version above. |
| X3 mutants | MET | Probe validates five mutants, rc=1, intended kill evidence, and pristine control. |
| X4 coder report | MET | Coder report exists and was read; its central battery/mutant claims reproduced by this run. |

## 4. Firsthand checks

### Fail-closed preflight, environment, cache

Read `_exec1c_preflight` (module lines 3565–3620). Each invocation catches OSError/timeout for each probe, rejects nonzero status and empty resolved path, and emits a bounded error naming `wsl2` and the distro. The cache key is the distro and assignment occurs only after both probes succeed. Unknown backend raises `RuntimeError`; no fallback branch exists. Probe reproduces failure/success; integration uses real Ubuntu preflight.

### Exact argv, path, spaces, resource and timeout bounds

Read `_exec1c_bwrap_argv` (lines 3645–3697): order is WSL launcher, inner timeout, bwrap isolation/ro-binds/private mounts/work bind/chdir, then `prlimit` and its two bounds immediately before Python. The only bind from a host mount is the single `/work` bind; system binds are read-only and no `/mnt/c` bind exists. Probe prints the canonical argv and unit tests check its exact full list, budget formatting (`1.5`/`10`), and seam.

An independent temporary work directory with a space in its actual Windows path was passed as an argv element; WSL binding succeeded. The real sandbox probe returned:

```text
space_bind=/mnt/c/Users/jmc53/AppData/Local/Temp/qa space <random>
leak_rc=0 stdout={'/mnt/c': False, '/mnt/d': False, '/home': False, '/proc/1/root': True, '/etc/passwd': False} stderr=
cache={'Ubuntu': '/usr/bin/python3.14'}
```

`/proc/1/root` resolves to the namespace's own root and is expected for the private `/proc`, not host `/proc/1/root`; `/etc/passwd` is not mounted and is absent. `/mnt/c`, `/mnt/d`, and `/home` are absent. The probe and WSL integration separately tested blocked network access.

### Timeout mapping and process backend

Read `_io_exec_run_record` (lines 4061–4122). Process backend rc 124 is not classified as timeout; WSL2 rc 124/137 takes the timeout branch and preserves stdout. Probe output shows one completed pair retained and `timeouts: 1`; unit test verifies both codes, while process-backend unit test verifies rc 124 remains exit verdict. Process mode has same argv, child env, timeout, stdin/capture/cwd as EXEC-1B-BATCH.

### Pin, integrity, security, and behavior boundaries

Diff of the census test shows only the function docstring/assertion plus the expected version literal. Exact per-function census is enforced by executable assertion. Top-level import and forbidden builtin call assertions remain in the function. Probe confirms EXEC-1B test functions unchanged and only this census test function changed; mutant (e) inserts a fourth site and the adapted test kills it. `--revise`, seam/stats/passthrough and gate-before-spawn remain outside the modified production path; code reuses existing driver and gate, and probe/tests confirm real record/quarantine semantics.

Non-Windows/missing-WSL behavior is fail-closed through subprocess OSError handling; integration tests skip via availability guard. This host has working WSL, so missing-WSL behavior was verified via unit-mocked FileNotFoundError rather than by removing WSL.

## 5. Scope / byte-identity / EOL / coverage

Against `1c45803`, the tracked change set is the expected implementation, tests, version pins, and handoff/report/evidence artifacts listed in handoff §3; `git diff --stat 1c45803` showed 16 files, with no unexpected source/config/docs edits. Against the iteration-2 starting checkpoint (`50a0754`), the only pre-report working modification was `tests/test_exec1a_payload_census.py`; no production source changed in iteration 2. `git status` confirms no temp mutant or adversarial scripts remain. `git diff --check` clean.

Probe independently reports all fenced files byte-identical, CA repo clean, and CR=0 across the expected changed source/test files. Probe measured the tracked census test CR count as zero. No untouched expected file was modified in the current working tree.

## 6. Falsification results

All five probe mutants were killed by the intended checks, each with pytest rc=1:

| Mutant | Result |
|---|---|
| (a) remove `--unshare-all` | KILLED — exact argv test |
| (b) skip preflight probe / hard-coded path | KILLED — preflight failure test |
| (c) remove 124/137 mapping | KILLED — returncode timeout test |
| (d) drop prlimit address-space bound | KILLED — exact argv test |
| (e) add 4th `subprocess.run` site | KILLED — exact census pin |

Pristine control: five targeted kill selections returned `[0, 0, 0, 0, 0]`. The adapted pin also failed against the actual pre-EXEC-1C `1c45803` code in a disposable git worktree, specifically because the two preflight call sites were absent.

## 7. Failures (QAQC)

None. No material defect or acceptance-testable required change found.

## 8. Open flags for next role

None. `/proc/1/root` is visible only as the private namespace's own root; host mounts and network remain unavailable in the observed boundary checks.

## 9. Return

=== HANDOFF RETURN ===
TASK: EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend (iteration 2)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 1c45803
HEAD_AT_RETURN: 3e46659
TREE_AT_RETURN: 1 modified, 1 untracked
REPORT_PATH: qa_qc/reports/EXEC-1C_iter2_qa.md
BATTERY:
  pytest:           PASS 1295 passed, 1 skipped
  pyflakes:         PASS exit 0
  version:          PASS 0.10.0-exec1c
  help:             PASS exit 0
  ca-untouched:     PASS clean
  scope:            CLEAN
  eol:              CLEAN
PROBE:
  probe_exec1c.py:  PASS 35/35
HAND_CHECKS:
  - fail-closed preflight — confirmed; per-distro successful-only cache, bounded distro-naming errors, no fallback
  - exact argv/order — confirmed; exact argv tested; only host bind is /work
  - 124/137 mapping wsl2-only + parity — confirmed; process rc 124 remains child exit
  - process backend byte-identical — confirmed by spawn spy and existing EXEC-1B tests
  - adapted pin exact census + non-vacuous — confirmed; exact map; pre-EXEC-1C worktree regression fails as intended; mutant (e) killed
  - WSL boundary + no orphan — observed: /mnt/c, /mnt/d, /home, /etc/passwd absent; network blocked; no orphan after timeout
  - security prose — updated; VM/bwrap boundary, opt-in, fail-closed and residual risks present
  - battery reproduced — 1295 passed, 1 skipped; pyflakes 0; help 0; version 0.10.0-exec1c
CRITERIA:
  C1 .. C8          MET — full criteria table above; all probe and independent battery checks pass
  X1 .. X4          MET — census, battery, mutants/control and coder report verified
MUTANTS:
  (a) drop --unshare-all — KILLED
  (b) no preflight probe — KILLED
  (c) no 124/137 mapping — KILLED
  (d) no prlimit args — KILLED
  (e) 4th subprocess.run site — KILLED
FINDINGS:
  1. None.
VERDICT: PASS
=== END RETURN ===
