# QAQC Handoff — `EXEC-1C` (iteration 2, final)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-15 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Dataset Harvester` (code baseline `1c45803`; iter1 checkpoint `50a0754`; iter2 handoff `91e31ca`)
> **Working tree at issue:** 1 modified (`tests/test_exec1a_payload_census.py`) + 1 untracked (coder report) over the committed iter1 code.
> **Task:** EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend.

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify EXEC-1C (C1–C8 from the
contract + X1–X4 from the iteration-2 handoff) independently. Skepticism, not
repair. Write only under `qa_qc/reports/`; no commits; no task-file edits; the CA
repo READ-ONLY; tests offline **except** the WSL integration tests (which run on
this host); mutations on COPIES.

**Dispatch fact (disclosed):** the coder hit its turn cap in both iterations; the
iteration-2 report exists (`qa_qc/reports/EXEC-1C_iter2_coder.md`) and covers the
whole task. Iteration 1 landed the backend + `tests/test_exec1c_wsl.py` (29
passed) but missed the EXEC-1A structural pin; iteration 2 adapted it to the exact
per-function census.

---

## 2. Binding inputs

- Design: `handoffs/EXEC-1C_design.md` (§2 environment probes, §4 architecture,
  §4.4 security posture).
- Contract: `handoffs/EXEC-1C_coder_handoff.md` (C1–C8).
- Iteration-2 contract: `handoffs/EXEC-1C_coder_handoff_iter2.md` (X1–X4).
- Coder report: `qa_qc/reports/EXEC-1C_iter2_coder.md`.

---

## 3. Changed set vs `1c45803` (verify EXACTLY this)

`gemma_dataset_harvester.py`; `tests/test_exec1c_wsl.py` (new);
`tests/test_exec1a_payload_census.py` (version literal + the pin adaptation);
`tests/test_exec1b_io_exec.py` (version literal ONLY — test functions identical);
the 6 other version-pin test files (`test_defer_source.py`,
`test_duplicate_report.py`, `test_exclusion_durability.py`,
`test_exec1a_payload_census.py` already listed, `test_remediation_r16.py`,
`test_remediation_r6.py`, `test_request_tombstone.py`); the coder reports/evidence
and the probe `qa_qc/reports/EXEC-1C_iter2_qa_evidence/probe_exec1c.py`.
Everything else byte-identical.

---

## 4. The instrument (run it, then audit it)

```powershell
cd "C:\Git\Dataset Harvester"
python qa_qc/reports/EXEC-1C_iter2_qa_evidence/probe_exec1c.py
```

35 checks: full pytest (**1295 passed / 1 skipped** = 1266 baseline + 29 new),
pyflakes, version `0.10.0-exec1c`, `--help` exit 0, fenced byte-identity vs
`1c45803`, CA repo clean, CR=0; test integrity (EXEC-1B test functions unchanged;
only `test_module_has_no_execution_surface` changed in the census file; exact
census `{"_io_exec_run_record": 1, "_exec1c_preflight": 2}`; old version literal
gone); helpers (`_exec1c_backend` process/wsl2/unknown; distro default/env;
`_exec1c_wsl_path`; exact bwrap/prlimit argv shape and ordering);
fail-closed preflight (failure raises bounded RuntimeError, success returns and
caches the python path); wsl2 rc=124 → timeout branch + partial stdout +
`timeouts == 1`; process-backend spawn unchanged; real WSL2 integration (record
passes, mismatch quarantines, sandbox boundary: `/mnt/c` and `/home` invisible and
network blocked, hang → timed out + no orphan bwrap/python3); and five mutants on
copies (a drop `--unshare-all`; b preflight no probe; c no 124/137 mapping; d drop
`prlimit --as`; e a 4th `subprocess.run` site) + pristine control `[0,0,0,0,0]`.

Architect's run at issue: **35 passed, 0 failed**.

---

## 5. Hand-checks (required)

1. **Fail-closed preflight.** Read `_exec1c_preflight` and confirm EVERY failure
   (OSError, timeout, bwrap rc≠0, python rc≠0, empty path) raises a bounded
   `RuntimeError` naming the distro and never returns a fallback path; the cache is
   per distro and only populated on success. Confirm an unknown
   `GEMMA_EXEC1C_BACKEND` raises.
2. **The argv.** Read `_exec1c_bwrap_argv` and confirm the exact order:
   `wsl.exe -d <distro> -e timeout --kill-after=1 "<budget:g>s" bwrap --unshare-all
   --die-with-parent --new-session --clearenv --setenv PATH /usr/bin:/bin`
   `--ro-bind /usr /usr` `--ro-bind /lib /lib` `--ro-bind /lib64 /lib64`
   `--ro-bind /bin /bin` `--ro-bind /etc/alternatives /etc/alternatives`
   `--ro-bind /etc/ld.so.cache /etc/ld.so.cache` `--proc /proc --dev /dev --tmpfs
   /tmp` `--bind <wsl work> /work --chdir /work` `prlimit --as=… --nproc=…`
   `python -I -B /work/driver.py /work/candidate.py /work/inputs.json`. Note there
   is NO `/mnt` bind other than the explicit `/work` bind.
3. **Timeout mapping + parity.** Confirm `{124, 137}` is mapped to the timeout
   branch only on the `wsl2` backend (a process-backend rc 124 stays a child-exit
   verdict); the partial stdout keeps completed pairs; the verdict/stats/reason
   rules are otherwise unchanged from EXEC-1B-BATCH.
4. **Process backend identity.** With the env var unset/`process`, the spawn argv,
   env scrubbing, and timeout are byte-identical to EXEC-1B-BATCH; the 1266
   baseline tests pass.
5. **The adapted pin.** Inspect `tests/test_exec1a_payload_census.py` vs `1c45803`:
   the pin now asserts the exact per-function census and keeps the single top-level
   `subprocess` import + all exec/eval/compile zero-execution assertions. Non-vacuous:
   mutant (e) (a 4th `subprocess.run` site) kills it.
6. **Real WSL boundary + orphans.** Re-run the integration/probe yourself if quick
   (each integration test is seconds); confirm `/mnt/c`/`/home` invisible, network
   blocked, timeout kills the sandbox, no surviving bwrap/python3.
7. **Security prose.** The module security block now documents the WSL2+bwrap
   boundary, the opt-in env vars, the fail-closed preflight, and the residual risk;
   it no longer says stage C is queued (for the backend path); the v1 default's
   heuristic-not-a-boundary note stays truthful.
8. **Re-run the battery** and report observed values.

---

## 6. Adversarial probes

1. **Path handling:** drive-lowercase/forward-slash/non-drive; a work dir whose
   path contains a space (wsl.exe argument quoting) — rule on whether the design
   covers or should note it.
2. **Env/caching:** changing `GEMMA_EXEC1C_DISTRO` after a cached preflight (per
   distro cache); a stale cache entry vs the distro env.
3. **Timeout budget:** the inner `timeout` string uses `EXEC1B_RECORD_BUDGET_SECONDS`
   (fractional budgets like `1.5s` — GNU timeout supports it); outer timeout =
   budget + 2.0.
4. **Sandbox leakage:** try `/mnt/c`, `/mnt/d`, `/home`, `/proc/1/root`,
   `/etc/passwd` from inside the sandbox (the allowed ro-binds only; /etc/passwd is
   NOT bound — confirm it is absent or rule).
5. **Non-Windows / missing WSL:** `wsl.exe` absent → OSError → bounded RuntimeError
   (never a fallback); the integration tests skip cleanly when WSL is absent.
6. **`--revise`/seam/stats/passthrough** untouched; the gate still runs before the
   sandbox; expected outputs still never enter the child (the batched driver is
   reused).

---

## 7. Verdict rules

PASS if the battery + probe reproduce, §5 hand-checks hold, C1–C8/X1–X4 are met,
and no material defect survives. FAIL for: a fail-open preflight/fallback, missing
`--unshare-all`/`--die-with-parent`/`--clearenv`, `/mnt/c` or network visible in
the sandbox, a changed process-backend spawn, a wrong timeout mapping, a weakened
pin/test, a fenced change, or an orphan on timeout — with a reproduction.

---

## 8. Return contract

Write `qa_qc/reports/EXEC-1C_iter2_qa.md` (shell-write UTF-8/no BOM/LF if the write
tool is denied, or return the body in chat). End with:

```
=== HANDOFF RETURN ===
TASK: EXEC-1C — WSL2 Ubuntu + bubblewrap strong-isolation backend (iteration 2)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 1c45803
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/EXEC-1C_iter2_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed, <n> skipped | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS 0.10.0-exec1c | FAIL
  help:             PASS exit 0 | FAIL
  ca-untouched:     PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PROBE:
  probe_exec1c.py:  PASS 35/35 | FAIL <n>
HAND_CHECKS:
  - fail-closed preflight — <confirmed?>
  - exact argv/order — <confirmed?>
  - 124/137 mapping wsl2-only + parity — <confirmed?>
  - process backend byte-identical — <confirmed?>
  - adapted pin exact census + non-vacuous — <confirmed?>
  - WSL boundary + no orphan — <observed?>
  - security prose — <updated?>
  - battery reproduced — <values>
CRITERIA:
  C1 .. C8          MET | UNMET — <one-line evidence each>
  X1 .. X4          MET | UNMET — <one-line evidence each>
MUTANTS:
  (a) drop --unshare-all — KILLED | SURVIVED
  (b) no preflight probe — KILLED | SURVIVED
  (c) no 124/137 mapping — KILLED | SURVIVED
  (d) no prlimit args — KILLED | SURVIVED
  (e) 4th subprocess.run site — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```
