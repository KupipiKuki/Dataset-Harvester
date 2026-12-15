# EXEC-1B-BATCH — design record (owner-approved 2026-12-14)

**Status:** APPROVED (owner 2026-12-14: "Batched in-process driver"). This record is
architect-owned; the coder implements it, QAQC and the auditor verify it.

---

## 1. Why

The EXEC-1B pilot (`qa_qc/reports/EXEC-1B_PILOT_2026-12-12.md`, M11) measured
~75 ms per pair because the harness spawns **one Python child per pair**
(`[python, -I, -B, candidate.py]`): ~50,587 pair executions → ~63 min wall time.
The spawn cost dominates; the candidate execution itself is milliseconds.

## 2. Owner decision

**Batched in-process driver.** One child process per record runs every pair of that
record. Verdict semantics are unchanged (ALL pairs must match; any mismatch,
non-zero exit, crash, timeout, budget exhaustion or pre-gate rejection still fails
the record). The two semantic changes are accepted:
1. the 2 s per-pair timeout is replaced by the single 10 s record budget — a hang
   fails the record at the cap instead of timing out that pair and continuing;
2. the candidate shares the child process with the fixed driver — mitigated by
   gate-hardening frame escapes, keeping expected outputs in the parent, and
   per-pair fresh globals / builtins / stdio.

## 3. Architecture

Parent (`_io_exec_run_record`, unchanged seam):
1. pre-gate `_io_exec_gate_reason(full_code)` (now also rejects frame/introspection
   attribute names, §5);
2. `_io_exec_parse_pairs(unit_tests)`;
3. if `EXEC1B_RECORD_BUDGET_SECONDS <= 0`: fail immediately, **zero writes, zero
   spawns**, reason `io-exec: record budget (0.0s) exhausted after 0/N pairs`
   (preserves the existing zero-spawn budget contract);
4. fresh temp dir; write `candidate.py`, `driver.py` (a fixed harness string),
   `inputs.json` (pair inputs ONLY — **never** the expected outputs);
5. spawn **ONE** child:
   `[sys.executable, "-I", "-B", driver_path, candidate_path, inputs_path]`,
   `capture_output=True`, `timeout=EXEC1B_RECORD_BUDGET_SECONDS`,
   `cwd=work_dir`, `env=_io_exec_child_env()`, `stdin=DEVNULL`;
6. on `TimeoutExpired`: keep the partial `stdout`, `timed_out=True`,
   `stats["timeouts"] += 1`;
7. parse the child's real-stdout JSONL protocol (one object per completed pair:
   `{"index", "returncode", "stdout", "stderr"}`; malformed lines ignored);
8. evaluate in order: for each pair index, a missing result → first missing pair
   is the failure point (timed-out vs child-exit reason); else compare
   `_io_exec_normalize_output(result.stdout)` vs the expected output (kept in the
   parent); non-zero `returncode` → exited reason; mismatch → mismatch reason;
   match → `pairs_matched += 1`;
9. cleanup temp dir in `finally`; same stats keys/reason-cap as before.

Child driver (`driver.py`, fixed harness source, no candidate data):
- reads `candidate.py` source and `inputs.json`;
- for each input: fresh globals dict
  `{"__name__": "__main__", "__file__": candidate_path, "__builtins__": dict(builtins.__dict__)}`;
  `sys.argv = [candidate_path]`; `sys.stdin` = `StringIO(input + "\n" if needed)`,
  `sys.stdout`/`sys.stderr` = `StringIO()`; `exec(compile(source, candidate_path, "exec"), g)`;
  catches `SystemExit` (int code → that code, `None` → 0, other → 1) and any other
  `BaseException` (traceback into the captured stderr, code 1); restores
  stdin/stdout/stderr/argv in `finally`; writes one JSON line to the **real** stdout
  and flushes; drops `g`.
- After the last pair the driver exits 0.

## 4. Semantics

- **Verdict parity:** for any record, the parent's verdict is identical to the v1
  per-pair harness (a pair that would fail still fails the record). A timeout in
  pair k means pairs k..N-1 do not run; the record was already failing in v1, so the
  verdict is unchanged; `pairs_matched`/reasons reflect only the completed pairs.
- **Timeout/budget:** `EXEC1B_PAIR_TIMEOUT_SECONDS` is **removed**; the only bound is
  `EXEC1B_RECORD_BUDGET_SECONDS`. `stats["timeouts"]` counts record-level batch
  timeouts. A record that hangs is killed and reaped by `subprocess.run` (no
  orphan; the candidate runs in-process, so no grandchildren are spawned).
- **stdout:** candidate `print()` writes to a per-pair `StringIO`; the protocol is
  the driver's real stdout, restored after each pair. The parent decodes it as
  UTF-8 (`errors="replace"`). Expected outputs never cross into the child.
- **Isolation between pairs:** fresh globals + fresh `__builtins__` copy per pair
  (a pair that monkeypatches `print`/`len` cannot affect the next pair); stdio and
  argv restored; timed-out/crashed pair fails the record.

## 5. Security hardening (co-residence)

The v1 posture stands: the static pre-gate is a HEURISTIC, not a security boundary
(owner-accepted 2026-12-12). Batching adds co-residence between the candidate and
the driver within one record child, so the gate gains a **new forbidden-attribute
set** rejecting any `ast.Attribute` whose name is a frame/introspection name:
`_getframe`, `_current_frames`, `settrace`, `setprofile`, `f_globals`, `f_locals`,
`f_builtins`, `f_back`, `gi_frame`, `cr_frame`, `ag_frame`, `tb_frame`.
`sys` stays allowlisted; the new names close the frame-walk path that could reach
the driver's state. This remains a heuristic; preserved by the owner-accepted
blast-radius posture and the stage-C direction (EXEC-1C, WSL2 Ubuntu).

## 6. Version

`HARVESTER_VERSION` → `"0.9.0-exec1b2"` (forced test pins enumerated by grep).

## 7. Out of scope

- Stage C / EXEC-1C (separate design record, WSL2 Ubuntu backend).
- The pre-gate allowlist, verdict rules, stats keys, schema, taxonomy, seam
  wiring, census, `--revise` semantics, and the CA repo.
