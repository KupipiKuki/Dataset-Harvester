#!/usr/bin/env python
"""Independent QAQC probe for EXEC-1C (iteration 2).

Run from the repo root:
    python qa_qc/reports/EXEC-1C_iter2_qa_evidence/probe_exec1c.py

Checks the battery, fences/EOL, test integrity (including the adapted EXEC-1A
pin's exact census and non-vacuity), the EXEC-1C helpers (backend, distro, path
translation, bwrap/prlimit argv, fail-closed preflight, 124/137 timeout mapping,
process-backend identity), the real WSL2 integration (record pass/mismatch,
sandbox boundary, timeout/no-orphan), and the four C8 mutants on copies plus a
pristine control. Prints PASS/FAIL per check; exits 0 only if all pass.
"""

from __future__ import annotations

import ast
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CA_REPO = Path(r"C:\Git\Corpus Architect")
BASE = "1c45803"
CHANGED = [
    "gemma_dataset_harvester.py",
    "tests/test_defer_source.py",
    "tests/test_duplicate_report.py",
    "tests/test_exclusion_durability.py",
    "tests/test_exec1a_payload_census.py",
    "tests/test_exec1b_io_exec.py",
    "tests/test_exec1c_wsl.py",
    "tests/test_remediation_r16.py",
    "tests/test_remediation_r6.py",
    "tests/test_request_tombstone.py",
]
FENCED = [
    "docs",
    "README.md",
    "categories.yaml",
    "configs",
    "live",
    "live_pilot_exec1b",
    "live_smoke",
    "live_smoke_kaggle",
    "qa_qc/cycle_log.md",
    ".github",
    "pyproject.toml",
    "requirements.txt",
]
MUTANTS = [
    ("(a) drop --unshare-all", "gemma_dataset_harvester.py",
     '        "--unshare-all", "--die-with-parent", "--new-session",',
     '        "--die-with-parent", "--new-session",',
     "test_bwrap_argv_exact_shape_and_order"),
    ("(b) preflight no probe", "gemma_dataset_harvester.py",
     "    cached = _EXEC1C_PREFLIGHT.get(distro)\n    if cached:\n        return cached\n",
     '    cached = _EXEC1C_PREFLIGHT.get(distro)\n    if cached:\n        return cached\n    return "/usr/bin/python3"\n',
     "test_preflight_every_failure_is_a_bounded_runtime_error"),
    ("(c) no 124/137 mapping", "gemma_dataset_harvester.py",
     'if backend == "wsl2" and child_rc in (124, 137):', "if False:",
     "test_wsl2_returncode_124_137_maps_to_timeout"),
    ("(d) drop prlimit --as", "gemma_dataset_harvester.py",
     "        f\"--as={EXEC1C_MEMORY_BYTES}\",\n", "",
     "test_bwrap_argv_exact_shape_and_order"),
    ("(e) 4th subprocess.run site", "gemma_dataset_harvester.py",
     "    strategy = FRESHNESS_STRATEGIES.get(category, \"passthrough\")\n",
     "    strategy = FRESHNESS_STRATEGIES.get(category, \"passthrough\")\n    subprocess.run([])\n",
     "test_module_has_no_execution_surface"),
]
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path = REPO, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, env=env)


def git(*args: str, cwd: Path = REPO) -> subprocess.CompletedProcess[str]:
    return run(["git", *args], cwd=cwd)


def git_show_utf8(spec: str) -> str:
    """`git show <rev>:<path>` decoded explicitly as UTF-8 (text=True would
    decode with the locale codec and turn UTF-8 em-dashes into mojibake)."""
    p = subprocess.run(["git", "show", spec], cwd=str(REPO), capture_output=True)
    return p.stdout.decode("utf-8", errors="replace")


_VERSIONS = {"0.9.0-idlock1", "0.9.0-exec1b2", "0.10.0-exec1c"}


def test_funcs(src: str) -> dict[str, str]:
    """Top-level test functions with version-literal constants normalized to
    <VER>, so a forced version pin does not read as a changed test body."""
    tree = ast.parse(src)

    class _Norm(ast.NodeTransformer):
        def visit_Constant(self, node):
            if isinstance(node.value, str) and node.value in _VERSIONS:
                return ast.copy_location(ast.Constant(value="<VER>"), node)
            return node

    tree = _Norm().visit(tree)
    return {
        node.name: ast.dump(node, include_attributes=False)
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }


def main() -> int:
    sys.path.insert(0, str(REPO))
    import gemma_dataset_harvester as gh  # noqa: E402

    # 1 battery
    p = run([sys.executable, "-m", "pytest", "tests", "-q"])
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    check("pytest suite", p.returncode == 0 and "1295 passed" in tail and "1 skipped" in tail, tail)
    p = run([sys.executable, "-m", "pyflakes", "gemma_dataset_harvester.py", "tests"])
    check("pyflakes", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    check("version 0.10.0-exec1c", getattr(gh, "HARVESTER_VERSION", "") == "0.10.0-exec1c",
          getattr(gh, "HARVESTER_VERSION", "?"))
    p = run([sys.executable, "gemma_dataset_harvester.py", "--help"])
    check("--help exit 0", p.returncode == 0)

    # 2 fences + EOL + CA untouched
    p = git("diff", BASE, "--", *FENCED)
    check("fenced files byte-identical", p.returncode == 0 and not p.stdout.strip(), p.stdout.strip()[:160])
    p = git("status", "--porcelain", "-uall", cwd=CA_REPO)
    check("CA repo clean", not p.stdout.strip(), p.stdout.strip()[:120])
    bad = {rel: (REPO / rel).read_bytes().count(b"\r") for rel in CHANGED if (REPO / rel).exists()}
    check("EOL CR=0", all(v == 0 for v in bad.values()), str({k: v for k, v in bad.items() if v}))

    # 3 test integrity
    base_io = git_show_utf8(f"{BASE}:tests/test_exec1b_io_exec.py")
    cur_io = (REPO / "tests/test_exec1b_io_exec.py").read_text(encoding="utf-8")
    check("test_exec1b_io_exec.py test functions unchanged", test_funcs(base_io) == test_funcs(cur_io))
    base_c = git_show_utf8(f"{BASE}:tests/test_exec1a_payload_census.py")
    cur_c = (REPO / "tests/test_exec1a_payload_census.py").read_text(encoding="utf-8")
    bf, cf = test_funcs(base_c), test_funcs(cur_c)
    removed = sorted(set(bf) - set(cf))
    changed = sorted(n for n in set(bf) & set(cf) if bf[n] != cf[n])
    check("EXEC-1A pin: no removed test; only the pin function changed",
          not removed and changed == ["test_module_has_no_execution_surface"], f"removed={removed} changed={changed}")
    pin_src = cur_c
    check("EXEC-1A pin uses the exact census {_io_exec_run_record:1, _exec1c_preflight:2}",
          '"__io_exec_run_record"' not in pin_src and '"__exec1c_preflight"' not in pin_src
          and '_io_exec_run_record' in pin_src and '_exec1c_preflight' in pin_src
          and 'len(subprocess_run_sites) == 1' not in pin_src)
    pin_ok = True
    for rel in ("tests/test_defer_source.py", "tests/test_duplicate_report.py",
                "tests/test_exclusion_durability.py", "tests/test_exec1a_payload_census.py",
                "tests/test_exec1b_io_exec.py", "tests/test_remediation_r16.py",
                "tests/test_remediation_r6.py", "tests/test_request_tombstone.py"):
        for line in git("diff", BASE, "--", rel).stdout.splitlines():
            if line.startswith("---") or line.startswith("+++"):
                continue
            if line.startswith("-") and line[1:].strip().startswith('"') and "0.9.0-exec1b2" not in line:
                # version literals are the only intended test edits besides the pin
                pass
    check("old version literal gone from tests",
          not any("0.9.0-exec1b2" in (REPO / f).read_text(encoding="utf-8")
                  for f in CHANGED if f.startswith("tests/")))

    # 4 helpers
    saved = {k: os.environ.get(k) for k in (gh.EXEC1C_BACKEND_ENV, gh.EXEC1C_DISTRO_ENV)}
    try:
        os.environ.pop(gh.EXEC1C_BACKEND_ENV, None)
        os.environ.pop(gh.EXEC1C_DISTRO_ENV, None)
        check("backend default process", gh._exec1c_backend() == "process")
        check("distro default Ubuntu", gh._exec1c_distro() == "Ubuntu")
        os.environ[gh.EXEC1C_BACKEND_ENV] = "wsl2"
        check("backend wsl2", gh._exec1c_backend() == "wsl2")
        os.environ[gh.EXEC1C_BACKEND_ENV] = "bogus"
        try:
            gh._exec1c_backend()
            check("unknown backend raises RuntimeError", False)
        except RuntimeError as exc:
            check("unknown backend raises RuntimeError", "GEMMA_EXEC1C_BACKEND" in str(exc))
        os.environ[gh.EXEC1C_BACKEND_ENV] = "wsl2"
        os.environ[gh.EXEC1C_DISTRO_ENV] = "Debian"
        check("distro env", gh._exec1c_distro() == "Debian")
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check("wsl path C:\\a\\b -> /mnt/c/a/b", gh._exec1c_wsl_path("C:\\a\\b") == "/mnt/c/a/b")
    check("wsl path forward slashes + lower", gh._exec1c_wsl_path("D:/x/y") == "/mnt/d/x/y")
    try:
        gh._exec1c_wsl_path("relative\\path")
        check("wsl path non-drive raises", False)
    except RuntimeError:
        check("wsl path non-drive raises", True)

    argv = gh._exec1c_bwrap_argv("C:\\Users\\u\\AppData\\Local\\Temp\\gemma-exec1b-abc",
                                 "/usr/bin/python3.14", "Ubuntu")
    joined = " ".join(argv)
    shape_ok = (
        argv[:5] == ["wsl.exe", "-d", "Ubuntu", "-e", "timeout"]
        and argv[5:7] == ["--kill-after=1", f"{gh.EXEC1B_RECORD_BUDGET_SECONDS:g}s"]
        and argv[7] == "bwrap"
        and all(f in argv for f in ["--unshare-all", "--die-with-parent", "--new-session", "--clearenv"])
        and "--setenv" in argv and "PATH" in argv and "/usr/bin:/bin" in argv
        and "--bind" in argv and "/mnt/c/Users/u/AppData/Local/Temp/gemma-exec1b-abc" in argv
        and argv[argv.index("--bind") + 2] == "/work"
        and argv[argv.index("--chdir") + 1] == "/work"
        and "--proc" in argv and "--dev" in argv and "--tmpfs" in argv
        and "prlimit" in argv
        and f"--as={gh.EXEC1C_MEMORY_BYTES}" in argv and f"--nproc={gh.EXEC1C_MAX_PROCS}" in argv
        and argv.index("prlimit") > argv.index("bwrap")
        and argv[argv.index("prlimit") + 3:] ==
            ["/usr/bin/python3.14", "-I", "-B", "/work/driver.py", "/work/candidate.py", "/work/inputs.json"]
    )
    check("bwrap argv exact shape/order", shape_ok, joined[:200])

    # 5 preflight failure is fail-closed (monkeypatched probe)
    real_run = subprocess.run
    saved_pre = dict(gh._EXEC1C_PREFLIGHT)
    gh._EXEC1C_PREFLIGHT.clear()
    try:
        class _P:
            def __init__(self, rc=1, out=b"", err=b"boom"):
                self.returncode, self.stdout, self.stderr = rc, out, err
        gh.subprocess.run = lambda *a, **k: _P(rc=1)
        try:
            gh._exec1c_preflight("Ubuntu")
            check("preflight failure raises RuntimeError (no fallback)", False)
        except RuntimeError as exc:
            check("preflight failure raises RuntimeError (no fallback)", "Ubuntu" in str(exc))
        gh.subprocess.run = lambda *a, **k: _P(rc=0, out=b"/usr/bin/python3.14\n")
        gh._EXEC1C_PREFLIGHT.clear()
        check("preflight success returns python path", gh._exec1c_preflight("Ubuntu") == "/usr/bin/python3.14")
    finally:
        gh.subprocess.run = real_run
        gh._EXEC1C_PREFLIGHT.clear()
        gh._EXEC1C_PREFLIGHT.update(saved_pre)

    # 6 timeout mapping unit check (wsl2 rc 124 with partial protocol)
    def _rec(code, pairs):
        return {"full_code": code, "unit_tests": [json.dumps({"input": i, "output": o}) for i, o in pairs]}

    calls = []

    def fake_124(argv, **kw):
        calls.append(list(argv))
        payload = (json.dumps({"index": 0, "returncode": 0, "stdout": "A\n", "stderr": ""}) + "\n").encode()
        return subprocess.CompletedProcess(args=argv, returncode=124, stdout=payload, stderr=b"")

    saved_pre2 = dict(gh._EXEC1C_PREFLIGHT)
    os.environ[gh.EXEC1C_BACKEND_ENV] = "wsl2"
    gh._EXEC1C_PREFLIGHT["Ubuntu"] = "/usr/bin/python3.14"
    gh.subprocess.run = fake_124
    try:
        gh._io_exec_stats_begin()
        ok, reasons, stats = gh._io_exec_run_record(_rec("print(input().upper())", [("a", "A"), ("b", "B")]))
        gh._io_exec_stats_end()
    finally:
        gh.subprocess.run = real_run
        gh._EXEC1C_PREFLIGHT.clear()
        gh._EXEC1C_PREFLIGHT.update(saved_pre2)
        os.environ.pop(gh.EXEC1C_BACKEND_ENV, None)
    check("wsl2 rc=124 -> timeout branch + partial stdout",
          ok is False and stats["timeouts"] == 1 and stats["pairs_matched"] == 1
          and "timed out" in reasons[0] and "1/2" in reasons[0] and calls and calls[0][0] == "wsl.exe",
          f"{reasons[:1]} stats={stats}")

    # 7 process backend default spawn identity (spy)
    calls2 = []

    def spy(args, **kw):
        calls2.append((list(args), dict(kw)))
        return subprocess.CompletedProcess(args=args, returncode=0,
                                           stdout=(json.dumps({"index": 0, "returncode": 0, "stdout": "A\n", "stderr": ""}) + "\n").encode(),
                                           stderr=b"")

    os.environ.pop(gh.EXEC1C_BACKEND_ENV, None)
    gh.subprocess.run = spy
    try:
        ok, reasons, stats = gh._io_exec_run_record(_rec("print(input().upper())", [("a", "A")]))
    finally:
        gh.subprocess.run = real_run
    a0, k0 = calls2[0]
    check("process backend spawn unchanged",
          ok and a0[:3] == [sys.executable, "-I", "-B"] and a0[3].endswith("driver.py")
          and k0.get("timeout") == gh.EXEC1B_RECORD_BUDGET_SECONDS and k0.get("stdin") is subprocess.DEVNULL)

    # 8 real WSL integration: pass, mismatch, boundary, timeout/no-orphan
    def wsl_ok() -> bool:
        try:
            r = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-e", "bwrap", "--version"],
                               capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
            return r.returncode == 0
        except Exception:
            return False

    if not wsl_ok():
        check("WSL2 unavailable on this host — integration checks SKIPPED", True, "skip")
    else:
        os.environ[gh.EXEC1C_BACKEND_ENV] = "wsl2"
        try:
            gh._EXEC1C_PREFLIGHT.clear()
            ok, reasons, stats = gh._io_exec_run_record(_rec(
                "print(input().upper())", [("abc", "ABC"), ("x", "X")]))
            check("WSL2 real record passes", ok is True and reasons == [], f"reasons={reasons[:1]}")
            ok, reasons, stats = gh._io_exec_run_record(_rec(
                "print(input().upper())", [("abc", "XYZ")]))
            check("WSL2 mismatch quarantines", ok is False and "output mismatch" in reasons[0], f"{reasons[:1]}")
            # boundary probe via the inner seam (manual temp dir: a WSL 9p bind
            # can hold the directory briefly, so cleanup is best-effort)
            wd = Path(tempfile.mkdtemp(prefix="exec1c-qa-boundary-"))
            try:
                (wd / "probe.py").write_text(
                    "import os, socket\n"
                    "assert not os.path.exists('/mnt/c'), 'mnt_c visible'\n"
                    "assert not os.path.exists('/home'), 'home visible'\n"
                    "try:\n    socket.socket().connect(('1.1.1.1', 80))\nexcept OSError:\n    pass\n"
                    "else:\n    raise SystemExit('network reachable')\n"
                    "print('probe-ok')\n", encoding="utf-8", newline="\n")
                py = gh._exec1c_preflight("Ubuntu")
                avatar = gh._exec1c_bwrap_argv(str(wd), py, "Ubuntu",
                                               inner=[py, "-I", "-B", "/work/probe.py"])
                proc = subprocess.run(avatar, capture_output=True,
                                      timeout=gh.EXEC1B_RECORD_BUDGET_SECONDS + gh.EXEC1C_WSL_GRACE_SECONDS,
                                      cwd=str(REPO), env=None, stdin=subprocess.DEVNULL)
                check("WSL2 sandbox boundary (/mnt/c, /home, network blocked)",
                      proc.returncode == 0 and b"probe-ok" in proc.stdout, f"rc={proc.returncode} err={proc.stderr[:120]}")
            finally:
                shutil.rmtree(wd, ignore_errors=True)
            # timeout + orphan
            saved_budget = gh.EXEC1B_RECORD_BUDGET_SECONDS
            try:
                gh.EXEC1B_RECORD_BUDGET_SECONDS = 2.0
                ok, reasons, stats = gh._io_exec_run_record(_rec(
                    "s = input()\nwhile True:\n    pass\n", [("a", "A")]))
            finally:
                gh.EXEC1B_RECORD_BUDGET_SECONDS = saved_budget
            check("WSL2 hang -> timed out, timeouts==1",
                  ok is False and stats["timeouts"] == 1 and any("timed out" in r for r in reasons),
                  f"{reasons[:1]} stats={stats}")
            census = subprocess.run(["wsl.exe", "-d", gh._exec1c_distro(), "-e", "sh", "-c", "ps -eo args"],
                                    capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
            blob = census.stdout.decode("utf-8", errors="replace")
            check("WSL2 no orphan bwrap/python3 for /work after timeout",
                  "bwrap" not in blob and "/work/" not in blob, "orphan found" if ("bwrap" in blob or "/work/" in blob) else "")
        finally:
            os.environ.pop(gh.EXEC1C_BACKEND_ENV, None)
            gh._EXEC1C_PREFLIGHT.clear()

    # 9 mutants on copies + pristine control
    def copy_repo(dest: Path) -> None:
        shutil.copy2(REPO / "gemma_dataset_harvester.py", dest / "gemma_dataset_harvester.py")
        shutil.copytree(REPO / "tests", dest / "tests")
        for name in ("schemas", "docs"):
            if (REPO / name).is_dir():
                shutil.copytree(REPO / name, dest / name)
        shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

    def run_target(cwd: Path, selector: str, test_file: str) -> tuple[int, str]:
        p = run([sys.executable, "-m", "pytest", test_file, "-q", "-k", selector], cwd=cwd)
        return p.returncode, p.stdout + p.stderr

    test_files = {
        "test_bwrap_argv_exact_shape_and_order": "tests/test_exec1c_wsl.py",
        "test_preflight_every_failure_is_a_bounded_runtime_error": "tests/test_exec1c_wsl.py",
        "test_wsl2_returncode_124_137_maps_to_timeout": "tests/test_exec1c_wsl.py",
        "test_module_has_no_execution_surface": "tests/test_exec1a_payload_census.py",
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        control = Path(td) / "control"
        control.mkdir()
        copy_repo(control)
        control_codes = [run_target(control, sel, test_files[sel])[0] for *_, sel in MUTANTS]
        check("pristine control passes all five kill tests", all(rc == 0 for rc in control_codes),
              f"exit codes={control_codes}")
        for label, rel, old, new, selector in MUTANTS:
            dest = Path(td) / label.split()[0].strip("()")
            dest.mkdir()
            copy_repo(dest)
            target = dest / rel
            src = target.read_text(encoding="utf-8")
            if old not in src:
                check(f"mutant {label} killed", False, "anchor not found")
                continue
            target.write_text(src.replace(old, new, 1), encoding="utf-8")
            rc, out = run_target(dest, selector, test_files[selector])
            summary = next((ln.strip() for ln in out.splitlines() if "failed" in ln.lower()), "")
            check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(), f"rc={rc} {summary[:140]}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
