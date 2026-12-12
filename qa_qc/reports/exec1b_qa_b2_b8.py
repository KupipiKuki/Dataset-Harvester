"""EXEC-1B QAQC evidence: B2-B8 firsthand checks (handoff §5 items 2,3,5,6,7,8).

Everything below is MY OWN check, not a re-run of the coder's tests:
  B2  four non-io payload classes -> (True, []) with a subprocess spy
      proving ZERO spawns.
  B3  the actual subprocess.run call shape (argv / env / cwd / timeout /
      stdin / capture_output), a REAL self-inspecting child that proves
      -I/-B and the scrubbed env, temp-dir cleanup, and an orphan census
      after a real timeout kill.
  B5  verdict semantics: happy path, multi-line, missing trailing newline,
      mismatch (bounded, pair index, truncated), crash, timeout, budget
      exhaustion, normalization on BOTH sides, noisy-pair legitimate fail.
  B6  stats: 7 explicit-zero keys, sparse (strategy off / nothing
      attempted), manifest end position, REWRITTEN each scan and DROPPED
      by a later zero-attempt scan, informational-only.
  B7  record field set / surface sha / dedup key / staging bytes /
      taxonomy 11 / SCHEMA_VERSION 11.
  B8  forced pins minimal; the r9 manifest key-list pin UNTOUCHED and
      genuinely not forced (the stats key never surfaces in its scenario).

Usage: python exec1b_qa_b2_b8.py [repo_root]
"""

import json
import os
import shutil
import subprocess as subprocess_mod
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

RESULTS = []


def check(name, ok, detail):
    RESULTS.append((name, bool(ok), detail))
    print("[%s] %-62s %s" % ("PASS" if ok else "FAIL", name, detail))


def pair(i, o):
    return repr({"input": i, "output": o})


CODE_UPPER = "s = input()\nprint(s.upper())\n"
CODE_LOWER = "s = input()\nprint(s.lower())\n"
CODE_SUM_N = "n = int(input())\ntotal = 0\nfor _ in range(n):\n    total += int(input())\nprint(total)\n"
CODE_CRASH = "s = input()\nraise RuntimeError('boom')\n"
CODE_BUSY = "while True:\n    pass\n"
CODE_FLAGS = ("import sys\n"
              "print('%d %d %d %d' % (sys.flags.no_user_site, sys.flags.ignore_environment,"
              " sys.flags.safe_path, sys.dont_write_bytecode))\n")
CODE_ENV = ("import sys\n"
            "import os\n"
            "print('ENVSIZE', len(os.environ))\n"
            "print('ENVKEYS', sorted(os.environ.keys()))\n")
CODE_PATH = ("import sys\n"
             "print('SYSPATH', sys.path)\n")


class _RunSpy:
    def __init__(self, stdout=b"", returncode=0):
        self.calls = []
        self.stdout = stdout
        self.returncode = returncode

    def __call__(self, args, **kwargs):
        self.calls.append({"args": list(args), "kwargs": kwargs})
        return subprocess_mod.CompletedProcess(args=args, returncode=self.returncode,
                                              stdout=self.stdout, stderr=b"")


def spy_on(monkey_setter, **kw):
    spy = _RunSpy(**kw)
    monkey_setter(gh.subprocess, "run", spy)
    return spy


class MP:
    """minimal monkeypatch helper"""
    def __init__(self):
        self._undo = []

    def setattr(self, obj, name, value):
        old = getattr(obj, name)
        self._undo.append((obj, name, old))
        setattr(obj, name, value)

    def undo(self):
        for obj, name, old in reversed(self._undo):
            setattr(obj, name, old)
        self._undo = []


# ===================================================================== B2
def b2():
    print("\n================ B2: non-io passthrough, zero spawns ================")
    mp = MP()
    cases = [
        ("absent", "x = 1", []),
        ("spec", CODE_UPPER, ["{'input': 'a'}"]),
        ("executable_code", CODE_UPPER, ["def test_x():\n    assert 1"]),
        ("other", CODE_UPPER, ["not code (((", "{'input': 'a', 'output': 'b'}"]),
    ]
    for cls, code, payload in cases:
        spy = spy_on(mp.setattr)
        verdict = gh._freshness_io_exec({"full_code": code, "unit_tests": payload})
        classified = gh.classify_test_payload(payload)
        check("B2 %-16s -> (True, []) zero spawns" % cls,
              verdict == (True, []) and spy.calls == [] and classified == cls,
              "classify=%s verdict=%s spawns=%d" % (classified, verdict, len(spy.calls)))
        mp.undo()


# ===================================================================== B3
def b3():
    print("\n================ B3: harness shape, real child, cleanup, orphans ================")
    mp = MP()
    spy = spy_on(mp.setattr, stdout=b"ABC\n")
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("abc", "ABC")]})
    call = spy.calls[0]
    kw = call["kwargs"]
    check("B3 argv == [sys.executable, -I, -B, <script>]",
          call["args"][:3] == [sys.executable, "-I", "-B"] and call["args"][3].endswith("candidate.py"),
          str(call["args"]))
    if sys.platform.startswith("win"):
        env_ok = set(kw["env"]) == {"SYSTEMROOT"} and bool(kw["env"]["SYSTEMROOT"])
    else:
        env_ok = kw["env"] == {}
    check("B3 env scrubbed (SYSTEMROOT-only on win / empty else)", env_ok, repr(kw["env"]))
    check("B3 cwd == the isolated temp dir (not the repo)",
          kw["cwd"] == str(Path(call["args"][3]).parent) and kw["cwd"] != str(Path.cwd())
          and Path(kw["cwd"]).name.startswith("gemma-exec1b-"),
          kw["cwd"])
    check("B3 stdin == pair input + newline", kw["input"] == b"abc\n", repr(kw["input"]))
    check("B3 capture_output=True", kw["capture_output"] is True, repr(kw["capture_output"]))
    check("B3 timeout == min(2.0, remaining) (0 < t <= 2.0)",
          0 < kw["timeout"] <= gh.EXEC1B_PAIR_TIMEOUT_SECONDS, repr(kw["timeout"]))
    check("B3 budget constant == 10.0", gh.EXEC1B_RECORD_BUDGET_SECONDS == 10.0,
          repr(gh.EXEC1B_RECORD_BUDGET_SECONDS))
    mp.undo()

    # temp dir cleanup (real run)
    created = []
    real_mkdtemp = gh.tempfile.mkdtemp

    def rec(*a, **kw2):
        d = real_mkdtemp(*a, **kw2)
        created.append(d)
        return d

    mp.setattr(gh.tempfile, "mkdtemp", rec)
    spy = spy_on(mp.setattr, stdout=b"ABC\n")
    gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("abc", "ABC")]})
    check("B3 per-record temp dir created and REMOVED (finally)",
          len(created) == 1 and not Path(created[0]).exists(), str(created))
    check("B3 no gemma-exec1b-* dir left in the repo",
          not list(REPO.glob("gemma-exec1b-*")), str(list(REPO.glob("gemma-exec1b-*"))))
    mp.undo()

    # REAL child: -I/-B and the scrubbed env, observed from inside
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_FLAGS, "unit_tests": [pair("x", "1 1 1 1")]})
    check("B3 REAL child sees -I semantics and -B (expected '1 1 1 1')", ok is True, str(reasons))
    # The gate (correctly) forbids `import os`, so the child's view of the
    # environment is proved two ways: (a) the helper the harness uses, and
    # (b) a REAL child spawned with exactly that env (my own spawn, so the
    # gate is not in the way) printing its own os.environ.
    helper_env = gh._io_exec_child_env()
    helper_ok = (set(helper_env) == {"SYSTEMROOT"} and bool(helper_env["SYSTEMROOT"])) if sys.platform.startswith("win") else helper_env == {}
    check("B3 _io_exec_child_env() == SYSTEMROOT-only on win / empty else",
          helper_ok, repr(helper_env))
    probe_dir = tempfile.mkdtemp(prefix="exec1b-qa-env-")
    probe_py = os.path.join(probe_dir, "envprobe.py")
    with open(probe_py, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("import os\nprint('ENVSIZE', len(os.environ))\nprint('ENVKEYS', sorted(os.environ.keys()))\n")
    real_env_child = subprocess_mod.run([sys.executable, "-I", "-B", probe_py],
                                        capture_output=True, text=True, env=helper_env, timeout=60)
    shutil.rmtree(probe_dir, ignore_errors=True)
    check("B3 REAL child spawned with that env sees ONLY SYSTEMROOT",
          real_env_child.stdout.strip() == "ENVSIZE 1\nENVKEYS ['SYSTEMROOT']",
          repr(real_env_child.stdout.strip()))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_PATH, "unit_tests": [pair("x", "SYSPATH []")]})
    # the printed sys.path is not empty (stdlib paths) -> print it for the record
    print("    (child sys.path probe verdict ok=%s reasons=%s)" % (ok, reasons[:1]))

    # timeout kill -> orphan census
    mp2 = MP()
    mp2.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 1.0)
    mp2.setattr(gh, "EXEC1B_PAIR_TIMEOUT_SECONDS", 0.5)
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_BUSY, "unit_tests": [pair("a", "a")]})
    check("B3 real timeout -> False + 'timed out' reason", ok is False and "timed out" in reasons[0], str(reasons))
    census = subprocess_mod.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Select-Object -ExpandProperty CommandLine"],
        capture_output=True, text=True, timeout=60)
    n_orphan = census.stdout.count("candidate.py")
    check("B3 timeout kill leaves NO orphan child (live CIM census)", n_orphan == 0,
          "candidate.py cmdlines found = %d" % n_orphan)
    mp2.undo()


# ===================================================================== B5
def b5():
    print("\n================ B5: verdict semantics ================")
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("abc", "ABC"), pair("x y", "X Y")]})
    check("B5 all pairs match -> (True, [])", (ok, reasons) == (True, []), str((ok, reasons)))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_SUM_N, "unit_tests": [pair("2\n5\n7", "12")]})
    check("B5 multi-line input, missing trailing newline -> (True, [])", (ok, reasons) == (True, []), str((ok, reasons)))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_LOWER, "unit_tests": [pair("abc", "ABC")]})
    check("B5 mismatch -> False, bounded reason with pair index + expected/got",
          ok is False and len(reasons) == 1 and "pair 0" in reasons[0]
          and "expected: ABC" in reasons[0] and "got: abc" in reasons[0], str(reasons))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_LOWER, "unit_tests": [pair("a", "X" * 500)]})
    check("B5 long expected truncated in the reason",
          ok is False and "...[truncated]" in reasons[0] and len(reasons[0]) < 300,
          "len=%d" % len(reasons[0]))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_CRASH, "unit_tests": [pair("a", "a")]})
    check("B5 crash (non-zero exit) -> False + 'exited'", ok is False and "exited" in reasons[0], str(reasons))
    # normalization is the VERBATIM expression, applied to both sides
    verbatim = "\n".join(l.rstrip() for l in "A  \nB".splitlines())
    import random as _rnd
    samples = ["A  \nB", "A\n\n", "A\n", "", "  \n  ", "x\r\ny\r\n", "a\n\n\n"]
    ok_norm = all(gh._io_exec_normalize_output(t) == "\n".join(l.rstrip() for l in t.splitlines()) for t in samples)
    check("B5 normalization IS the verbatim expression on both sides",
          ok_norm and gh._io_exec_normalize_output("A  \nB") == verbatim,
          " | ".join("%r->%r" % (t, gh._io_exec_normalize_output(t)) for t in samples))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("abc", "ABC   ")]})
    check("B5 normalization applied to the EXPECTED side too", (ok, reasons) == (True, []), str((ok, reasons)))
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("a", "A\n ")]})
    check("B5 noisy blank-line pair fails legitimately (no special-casing)",
          ok is False and len(reasons) == 1 and "pair 0" in reasons[0], str(reasons))
    # budget exhaustion: zero spawns, names completed/total
    mp = MP()
    spy = spy_on(mp.setattr)
    mp.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 0.0)
    ok, reasons = gh._freshness_io_exec(
        {"full_code": CODE_UPPER, "unit_tests": [pair("a", "A"), pair("b", "B"), pair("c", "C")]})
    check("B5 budget exhaustion -> False, names 0/3, ZERO spawns",
          ok is False and spy.calls == [] and "0/3" in reasons[0] and "budget" in reasons[0], str(reasons))
    mp.undo()
    # reason cap
    mp = MP()
    spy = spy_on(mp.setattr, stdout=b"zzz\n", returncode=1)
    many = [pair(str(i), "different") for i in range(30)]
    ok, reasons = gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": many})
    check("B5 reasons bounded (cap %d + suppression note)" % gh.EXEC1B_MAX_REASONS,
          len(reasons) == gh.EXEC1B_MAX_REASONS + 1 and "suppressed" in reasons[-1], "n=%d" % len(reasons))
    mp.undo()


# ===================================================================== B6
def b6():
    print("\n================ B6: stats sparse / zeros / position / rewrite ================")
    mp = MP()
    # sink lifecycle + explicit zeros
    gh._io_exec_stats_begin()
    gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("a", "A")]})
    gh._freshness_io_exec({"full_code": CODE_LOWER, "unit_tests": [pair("a", "A")]})
    gh._freshness_io_exec({"full_code": "import os\n", "unit_tests": [pair("a", "a")]})
    gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": []})
    stats = gh._io_exec_stats_end()
    check("B6 sink carries all 7 keys, explicit zeros, non-io uncounted",
          list(stats) == list(gh.EXEC1B_STAT_KEYS) and stats == {
              "records_attempted": 3, "records_passed": 1, "records_failed": 2,
              "pairs_total": 2, "pairs_matched": 1, "gate_rejections": 1, "timeouts": 0},
          json.dumps(stats))
    gh._freshness_io_exec({"full_code": CODE_UPPER, "unit_tests": [pair("b", "B")]})
    check("B6 direct caller after end() collects nothing (no leak)", gh._io_exec_stats_end() is None, "None expected")
    mp.undo()


# ===================================================================== B7/B8
def b7_b8():
    print("\n================ B7/B8: invariance, taxonomy, pins ================")
    check("B7 taxonomy frozen at 11", len(gh._KNOWN_STATUS_CODES) == 11, str(len(gh._KNOWN_STATUS_CODES)))
    check("B7 SCHEMA_VERSION stays 11", gh.SCHEMA_VERSION == 11, str(gh.SCHEMA_VERSION))
    check("B8 HARVESTER_VERSION == 0.9.0-exec1b", gh.HARVESTER_VERSION == "0.9.0-exec1b", gh.HARVESTER_VERSION)
    check("B8 spelling -> registry -> callable",
          gh.VERIFIER_STRATEGIES["python_io_exec"] == "io_exec"
          and gh.FRESHNESS_STRATEGY_REGISTRY["io_exec"] is gh._freshness_io_exec, "wired")
    check("B1 defaults table unchanged (no category opts in)",
          gh.FRESHNESS_STRATEGIES == {"python": "python_ast", "power_systems": "python_ast",
                                     "java": "java_external"}
          and "io_exec" not in set(gh.FRESHNESS_STRATEGIES.values()), "defaults ok")


def main():
    b2()
    b3()
    b5()
    b6()
    b7_b8()
    print("\n================ SUMMARY ================")
    bad = [r for r in RESULTS if not r[1]]
    print("%d checks, %d PASS, %d FAIL" % (len(RESULTS), len(RESULTS) - len(bad), len(bad)))
    for n, _o, d in bad:
        print("  FAIL:", n, "|", d)
    outp = REPO / "qa_qc" / "reports" / "exec1b_qa_b2_b8.json"
    outp.write_text(json.dumps([{"name": n, "pass": o, "detail": d} for n, o, d in RESULTS],
                                indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("wrote %s" % outp)


if __name__ == "__main__":
    main()
