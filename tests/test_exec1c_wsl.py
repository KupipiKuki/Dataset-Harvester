"""EXEC-1C test battery — the OPT-IN WSL2 Ubuntu + bubblewrap
strong-isolation execution backend (design record
handoffs/EXEC-1C_design.md, coder handoff C6).

Two classes:

  (a) PURE/OFFLINE (always run): the backend selector, the distro
      selector, the Windows->WSL path translation, the EXACT bwrap
      argv shape/order (including the prlimit position and the budget
      string), the fail-closed preflight (success + every failure
      mode, monkeypatched subprocess.run — never a fallback), the
      124/137 returncode -> timeout mapping (spy with a partial
      protocol line), the wsl2 spawn kwargs (env=None,
      budget+grace), and the pin that the DEFAULT process backend
      spawn is byte-identical to EXEC-1B-BATCH when the env var is
      unset.
  (b) INTEGRATION (skip cleanly when wsl.exe/distro/bwrap absent;
      they run on this host): a real record through _freshness_
      io_exec under GEMMA_EXEC1C_BACKEND=wsl2 (pass + mismatch), a
      hanging record (small monkeypatched budget) failing with the
      timeout verdict and NO surviving bwrap/python3, and a sandbox
      boundary probe through the `inner` test seam proving /mnt/c is
      invisible, /home is invisible, and a socket connect raises.

No existing test is weakened or deleted; the EXEC-1B suite keeps
pinning the unchanged process backend.
"""

import json
import shutil
import subprocess as subprocess_mod
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

import gemma_dataset_harvester as gh


CODE_UPPER = "s = input()\nprint(s.upper())\n"
CODE_HANG = "while True:\n    pass\n"
PY_PATH = "/usr/bin/python3.14"


def pair(in_text: str, out_text: str) -> str:
    """One stringified io_pair element, exactly the corpus shape."""
    return repr({"input": in_text, "output": out_text})


def _record(code: str, payload: List[str]) -> Dict[str, Any]:
    return {"full_code": code, "unit_tests": payload}


def _proto_line(index: int, stdout: str, rc: int = 0) -> bytes:
    return (
        json.dumps(
            {"index": index, "returncode": rc, "stdout": stdout, "stderr": ""}
        )
        + "\n"
    ).encode("utf-8")


@pytest.fixture(autouse=True)
def _exec1c_clean_env(monkeypatch: pytest.MonkeyPatch):
    """Every test starts from the DEFAULT backend (env unset) and a
    cold preflight cache, and leaves both that way — a leaked
    GEMMA_EXEC1C_BACKEND or a leaked cache entry would silently flip
    neighbouring tests onto the wrong backend."""
    monkeypatch.delenv(gh.EXEC1C_BACKEND_ENV, raising=False)
    monkeypatch.delenv(gh.EXEC1C_DISTRO_ENV, raising=False)
    gh._EXEC1C_PREFLIGHT.clear()
    yield
    gh._EXEC1C_PREFLIGHT.clear()


# ------------------------------------------------- C1: selectors + path


def test_backend_selector_process_default(monkeypatch):
    for value in (None, "", "process"):
        if value is None:
            monkeypatch.delenv(gh.EXEC1C_BACKEND_ENV, raising=False)
        else:
            monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, value)
        assert gh._exec1c_backend() == "process"


def test_backend_selector_wsl2(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    assert gh._exec1c_backend() == "wsl2"


def test_backend_selector_unknown_raises_bounded(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "docker")
    with pytest.raises(RuntimeError) as exc:
        gh._exec1c_backend()
    msg = str(exc.value)
    assert "exec1c" in msg and "docker" in msg
    assert len(msg) <= 400  # bounded reason, never an env dump


def test_distro_default_and_env(monkeypatch):
    monkeypatch.delenv(gh.EXEC1C_DISTRO_ENV, raising=False)
    assert gh._exec1c_distro() == "Ubuntu"
    monkeypatch.setenv(gh.EXEC1C_DISTRO_ENV, "")
    assert gh._exec1c_distro() == "Ubuntu"
    monkeypatch.setenv(gh.EXEC1C_DISTRO_ENV, "Debian")
    assert gh._exec1c_distro() == "Debian"


def test_wsl_path_translation():
    assert gh._exec1c_wsl_path("C:\\a\\b") == "/mnt/c/a/b"
    assert gh._exec1c_wsl_path("D:/x/y/z.txt") == "/mnt/d/x/y/z.txt"
    assert gh._exec1c_wsl_path("Q:\\Users\\t\\w d") == "/mnt/q/Users/t/w d"


def test_wsl_path_non_drive_raises_bounded():
    for bad in ("/tmp/work", "\\\\server\\share", "relative\\path", ""):
        with pytest.raises(RuntimeError) as exc:
            gh._exec1c_wsl_path(bad)
        assert len(str(exc.value)) <= 400
    with pytest.raises(RuntimeError):
        gh._exec1c_wsl_path(123)


# ------------------------------------------------------- C2: argv builder


def test_bwrap_argv_exact_shape_and_order():
    argv = gh._exec1c_bwrap_argv("C:\\w\\d", PY_PATH, "Ubuntu")
    assert argv == [
        "wsl.exe", "-d", "Ubuntu", "-e",
        "timeout", "--kill-after=1", "10s",
        "bwrap",
        "--unshare-all", "--die-with-parent", "--new-session",
        "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/lib64", "/lib64",
        "--ro-bind", "/bin", "/bin",
        "--ro-bind", "/etc/alternatives", "/etc/alternatives",
        "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--bind", "/mnt/c/w/d", "/work",
        "--chdir", "/work",
        "prlimit", "--as=536870912", "--nproc=64",
        PY_PATH, "-I", "-B",
        "/work/driver.py", "/work/candidate.py", "/work/inputs.json",
    ]


def test_bwrap_argv_ordering_pins():
    argv = gh._exec1c_bwrap_argv("C:\\w", PY_PATH, "Ubuntu")
    # prlimit comes AFTER every bwrap option and immediately BEFORE the
    # inner command (design 4.2 ordering).
    prlimit_at = argv.index("prlimit")
    assert argv[prlimit_at + 1] == f"--as={gh.EXEC1C_MEMORY_BYTES}"
    assert argv[prlimit_at + 2] == f"--nproc={gh.EXEC1C_MAX_PROCS}"
    assert argv[prlimit_at + 3] == PY_PATH  # inner command starts here
    assert prlimit_at == len(argv) - 9  # prlimit + as + nproc + 6 inner args
    # the sandbox flags are all present, before prlimit.
    for flag in ("--unshare-all", "--die-with-parent", "--new-session",
                 "--clearenv", "--proc", "/proc", "--dev", "/dev",
                 "--tmpfs", "/tmp", "--chdir", "/work"):
        assert argv.index(flag) < prlimit_at


def test_bwrap_argv_budget_string_follows_the_constant(monkeypatch):
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 2.5)
    assert gh._exec1c_bwrap_argv("C:\\w", PY_PATH, "Ubuntu")[6] == "2.5s"
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 10.0)
    assert gh._exec1c_bwrap_argv("C:\\w", PY_PATH, "Ubuntu")[6] == "10s"


def test_bwrap_argv_inner_test_seam_and_posix_passthrough():
    base = gh._exec1c_bwrap_argv("C:\\w", PY_PATH, "Ubuntu")
    override = gh._exec1c_bwrap_argv("C:\\w", PY_PATH, "Ubuntu", inner=["/bin/true"])
    assert override[: len(base) - 6] == base[: len(base) - 6]
    assert override[-1:] == ["/bin/true"]
    # a POSIX work dir passes through unchanged (non-Windows hosts).
    argv = gh._exec1c_bwrap_argv("/tmp/w", PY_PATH, "Ubuntu")
    assert argv[argv.index("--bind") + 1] == "/tmp/w"


# --------------------------------------- C1: fail-closed preflight (spy)


class _ProbeSpy:
    """Stands in for subprocess.run inside _exec1c_preflight: scripted
    responses (value or exception) per call, recording every argv."""

    def __init__(self, responses: List[Any]):
        self.responses = list(responses)
        self.calls: List[List[str]] = []

    def __call__(self, args, **kwargs):
        self.calls.append(list(args))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        rc, out = response
        return subprocess_mod.CompletedProcess(
            args=args, returncode=rc, stdout=out, stderr=b"boom"
        )


def _spy_preflight(monkeypatch: pytest.MonkeyPatch, responses: List[Any]):
    spy = _ProbeSpy(responses)
    monkeypatch.setattr(gh.subprocess, "run", spy)
    return spy


def test_preflight_success_probes_and_caches(monkeypatch):
    spy = _spy_preflight(
        monkeypatch,
        [(0, b"bubblewrap 0.11.1\n"), (0, PY_PATH.encode() + b"\n")],
    )
    assert gh._exec1c_preflight("Ubuntu") == PY_PATH
    assert gh._EXEC1C_PREFLIGHT == {"Ubuntu": PY_PATH}
    assert len(spy.calls) == 2
    assert spy.calls[0] == ["wsl.exe", "-d", "Ubuntu", "-e", "bwrap", "--version"]
    assert spy.calls[1][:5] == ["wsl.exe", "-d", "Ubuntu", "-e", "sh"]
    # cached: the second preflight spawns NOTHING new.
    assert gh._exec1c_preflight("Ubuntu") == PY_PATH
    assert len(spy.calls) == 2


def test_preflight_success_strips_stdout(monkeypatch):
    _spy_preflight(monkeypatch, [(0, b""), (0, b"  " + PY_PATH.encode() + b" \n")])
    assert gh._exec1c_preflight("Ubuntu") == PY_PATH


@pytest.mark.parametrize(
    "responses,label",
    [
        ([FileNotFoundError("wsl.exe"), None], "wsl-missing"),
        ([(1, b"no bwrap\n"), None], "bwrap-rc"),
        ([(0, b"ok\n"), FileNotFoundError("wsl.exe")], "wsl-missing-late"),
        ([(0, b"ok\n"), (1, b"no python\n")], "python-rc"),
        ([(0, b"ok\n"), (0, b"\n")], "python-empty"),
        ([subprocess_mod.TimeoutExpired("wsl.exe", 30), None], "probe-timeout"),
        ([(0, b"ok\n"), subprocess_mod.TimeoutExpired("wsl.exe", 30)], "probe-timeout-late"),
    ],
)
def test_preflight_every_failure_is_a_bounded_runtime_error(
    monkeypatch, responses, label
):
    spy = _spy_preflight(monkeypatch, [r for r in responses if r is not None])
    with pytest.raises(RuntimeError) as exc:
        gh._exec1c_preflight("Ubuntu")
    msg = str(exc.value)
    # names the backend AND the distro, bounded, cached nothing.
    assert "wsl2" in msg and "Ubuntu" in msg, (label, msg)
    assert len(msg) <= 400, (label, msg)
    assert gh._EXEC1C_PREFLIGHT == {}
    # NEVER a fallback: the probe DID run; the failure is loud.
    assert spy.calls


# --------------------------- C3/C4: spawn dispatch + 124/137 mapping


class _RecordSpy:
    """Stands in for subprocess.run for one record spawn: returns the
    scripted returncode/protocol stdout, records argv+kwargs."""

    def __init__(self, returncode: int, stdout: bytes):
        self.calls: List[Dict[str, Any]] = []
        self.returncode = returncode
        self.stdout = stdout

    def __call__(self, args, **kwargs):
        self.calls.append({"args": list(args), "kwargs": kwargs})
        return subprocess_mod.CompletedProcess(
            args=args, returncode=self.returncode,
            stdout=self.stdout, stderr=b"",
        )


@pytest.mark.parametrize("rc", [124, 137])
def test_wsl2_returncode_124_137_maps_to_timeout(monkeypatch, rc):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    gh._EXEC1C_PREFLIGHT["Ubuntu"] = PY_PATH  # cached: preflight spawns nothing
    partial = _proto_line(0, "ABC\n")  # pair 0 done; pair 1 missing
    spy = _RecordSpy(rc, partial)
    monkeypatch.setattr(gh.subprocess, "run", spy)
    ok, reasons, stats = gh._io_exec_run_record(
        _record(CODE_UPPER, [pair("abc", "ABC"), pair("xyz", "XYZ")])
    )
    assert ok is False
    assert stats["timeouts"] == 1
    assert stats["pairs_matched"] == 1  # the partial pair still evaluated
    assert reasons == [
        f"io-exec: record budget ({gh.EXEC1B_RECORD_BUDGET_SECONDS}s)"
        f" timed out after 1/2 pairs (pair 1 has no result)"
    ]
    # the spawn itself is the WSL2 shape: bwrap argv, env=None, budget+grace.
    assert len(spy.calls) == 1
    call = spy.calls[0]
    work_dir = call["kwargs"]["cwd"]
    assert call["args"] == gh._exec1c_bwrap_argv(work_dir, PY_PATH, "Ubuntu")
    assert call["kwargs"]["env"] is None
    assert (
        call["kwargs"]["timeout"]
        == gh.EXEC1B_RECORD_BUDGET_SECONDS + gh.EXEC1C_WSL_GRACE_SECONDS
    )
    assert call["kwargs"]["stdin"] is subprocess_mod.DEVNULL
    assert call["kwargs"]["capture_output"] is True


def test_wsl2_other_returncodes_stay_exit_verdicts(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    gh._EXEC1C_PREFLIGHT["Ubuntu"] = PY_PATH
    spy = _RecordSpy(1, _proto_line(0, "ABC\n"))
    monkeypatch.setattr(gh.subprocess, "run", spy)
    ok, reasons, stats = gh._io_exec_run_record(
        _record(CODE_UPPER, [pair("abc", "ABC"), pair("xyz", "XYZ")])
    )
    assert ok is False
    assert stats["timeouts"] == 0  # only 124/137 map; rc 1 is an exit
    assert "child exited 1 after 1/2 pairs" in reasons[0]


def test_process_backend_rc124_is_not_a_timeout(monkeypatch):
    # unset backend -> v1 process spawn; rc 124 there is just an exit.
    spy = _RecordSpy(124, _proto_line(0, "ABC\n"))
    monkeypatch.setattr(gh.subprocess, "run", spy)
    ok, reasons, stats = gh._io_exec_run_record(
        _record(CODE_UPPER, [pair("abc", "ABC"), pair("xyz", "XYZ")])
    )
    assert ok is False
    assert stats["timeouts"] == 0
    assert "child exited 124 after 1/2 pairs" in reasons[0]


def test_wsl2_preflight_failure_raises_never_falls_back(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    monkeypatch.setenv(gh.EXEC1C_DISTRO_ENV, "NoSuchDistro")
    calls: List[List[str]] = []

    def _fail_wsl(args, **kwargs):
        calls.append(list(args))
        return subprocess_mod.CompletedProcess(
            args=args, returncode=1, stdout=b"", stderr=b"no distro"
        )

    monkeypatch.setattr(gh.subprocess, "run", _fail_wsl)
    with pytest.raises(RuntimeError) as exc:
        gh._io_exec_run_record(_record(CODE_UPPER, [pair("abc", "ABC")]))
    msg = str(exc.value)
    assert "wsl2" in msg and "NoSuchDistro" in msg
    assert len(msg) <= 400
    # no record spawn happened (only the bwrap preflight probe).
    assert len(calls) == 1
    assert all(a[0] == "wsl.exe" for a in calls)


def test_default_process_spawn_is_byte_identical(monkeypatch):
    """C3 pin: with the env var unset the spawn is EXACTLY the
    EXEC-1B-BATCH call — argv, scrubbed env, record-budget timeout."""
    spy = _RecordSpy(0, _proto_line(0, "ABC\n"))
    monkeypatch.setattr(gh.subprocess, "run", spy)
    ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [pair("abc", "ABC")]))
    assert (ok, reasons) == (True, [])
    assert len(spy.calls) == 1
    call = spy.calls[0]
    work_dir = call["kwargs"]["cwd"]
    assert call["args"] == [
        sys.executable, "-I", "-B",
        str(Path(work_dir) / "driver.py"),
        str(Path(work_dir) / "candidate.py"),
        str(Path(work_dir) / "inputs.json"),
    ]
    assert call["kwargs"]["env"] == gh._io_exec_child_env()
    assert call["kwargs"]["timeout"] == gh.EXEC1B_RECORD_BUDGET_SECONDS
    assert call["kwargs"]["stdin"] is subprocess_mod.DEVNULL
    assert call["kwargs"]["capture_output"] is True


# ==================================================== integration (b)
#
# These run ONLY when wsl.exe + the distro + bwrap are genuinely
# available (they run on the dev host); otherwise they skip cleanly.
# A real sandbox boundary probe is part of the battery — the pure unit
# tests above cannot prove the namespace actually closes.


def _wsl_ok() -> bool:
    if shutil.which("wsl.exe") is None:
        return False
    try:
        proc = subprocess_mod.run(
            ["wsl.exe", "-d", gh._exec1c_distro(), "-e", "bwrap", "--version"],
            capture_output=True, timeout=30, stdin=subprocess_mod.DEVNULL,
        )
    except (OSError, subprocess_mod.TimeoutExpired):
        return False
    return proc.returncode == 0


wsl_required = pytest.mark.skipif(not _wsl_ok(), reason="wsl2/bwrap unavailable")


@wsl_required
def test_integration_wsl2_record_passes(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("abc", "ABC"), pair("x", "X")])
    )
    assert (ok, reasons) == (True, [])


@wsl_required
def test_integration_wsl2_record_mismatch_quarantines(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [pair("abc", "XYZ")]))
    assert ok is False
    assert "output mismatch" in reasons[0]


@wsl_required
def test_integration_wsl2_hanging_record_times_out_no_orphans(monkeypatch):
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 2.0)
    ok, reasons, stats = gh._io_exec_run_record(_record(CODE_HANG, [pair("a", "A")]))
    assert ok is False
    assert stats["timeouts"] == 1
    assert any("timed out" in r for r in reasons)
    # ORPHAN CENSUS: nothing bwrap/python3 survives for the work dir.
    proc = subprocess_mod.run(
        ["wsl.exe", "-d", gh._exec1c_distro(), "-e", "sh", "-c", "ps -eo args"],
        capture_output=True, timeout=30, stdin=subprocess_mod.DEVNULL,
    )
    args_blob = proc.stdout.decode("utf-8", errors="replace")
    assert "bwrap" not in args_blob, args_blob
    assert "/work/" not in args_blob, args_blob


@wsl_required
def test_integration_sandbox_boundary_probe(monkeypatch, tmp_path):
    """The `inner` test seam drives a probe INSIDE the sandbox that
    fails loudly if the boundary leaks: /mnt/c must be invisible, /home
    must be invisible, and a socket connect must raise."""
    monkeypatch.setenv(gh.EXEC1C_BACKEND_ENV, "wsl2")
    distro = gh._exec1c_distro()
    python_path = gh._exec1c_preflight(distro)  # real probe; rc-pinned by skipif
    (tmp_path / "probe.py").write_text(
        "import os\n"
        "import socket\n"
        "assert not os.path.exists('/mnt/c'), '/mnt/c is visible'\n"
        "assert not os.path.exists('/home'), '/home is visible'\n"
        "try:\n"
        "    socket.socket().connect(('127.0.0.1', 9))\n"
        "except OSError:\n"
        "    pass\n"
        "else:\n"
        "    raise SystemExit('network is reachable')\n"
        "print('probe-ok')\n",
        encoding="utf-8", newline="\n",
    )
    work = str(tmp_path)
    argv = gh._exec1c_bwrap_argv(
        work, python_path, distro,
        inner=[python_path, "-I", "-B", "/work/probe.py"],
    )
    proc = subprocess_mod.run(
        argv,
        capture_output=True,
        timeout=gh.EXEC1B_RECORD_BUDGET_SECONDS + gh.EXEC1C_WSL_GRACE_SECONDS,
        cwd=work, env=None, stdin=subprocess_mod.DEVNULL,
    )
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert b"probe-ok" in proc.stdout
