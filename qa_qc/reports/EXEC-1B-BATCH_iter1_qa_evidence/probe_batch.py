#!/usr/bin/env python
"""Independent QAQC probe for EXEC-1B-BATCH (iteration 1).

Run from the repo root:
    python qa_qc/reports/EXEC-1B-BATCH_iter1_qa_evidence/probe_batch.py

Checks the battery, fences/EOL, test integrity, the batched-driver behavior
(one child per record, per-pair isolation, exit semantics, argv/stdin,
expected-outputs-never-in-child, frame-attr gate, timeout/partial stdout,
zero-budget guard, malformed protocol), and the four B8 mutants on COPIES with
a pristine control. Prints PASS/FAIL per check; exits 0 only if all pass.
"""

from __future__ import annotations

import ast
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CA_REPO = Path(r"C:\Git\Corpus Architect")
BASE = "aa3fc19"
CHANGED = [
    "gemma_dataset_harvester.py",
    "tests/test_defer_source.py",
    "tests/test_duplicate_report.py",
    "tests/test_exclusion_durability.py",
    "tests/test_exec1a_payload_census.py",
    "tests/test_exec1b_io_exec.py",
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
VERSION_PIN_FILES = [
    "tests/test_defer_source.py",
    "tests/test_duplicate_report.py",
    "tests/test_exclusion_durability.py",
    "tests/test_exec1a_payload_census.py",
    "tests/test_exec1b_io_exec.py",
    "tests/test_remediation_r16.py",
    "tests/test_remediation_r6.py",
    "tests/test_request_tombstone.py",
]
MUTANTS = [
    ("(a) shared builtins", "gemma_dataset_harvester.py",
     '"__builtins__": dict(builtins.__dict__),', '"__builtins__": builtins.__dict__,',
     "test_batch_per_pair_builtins_isolation"),
    ("(b) no frame-attr gate check", "gemma_dataset_harvester.py",
     "if node.attr in _IO_EXEC_FORBIDDEN_ATTRS:", "if False:",
     "test_batch_gate_rejects_frame_introspection_attributes"),
    ("(c) no zero-budget guard", "gemma_dataset_harvester.py",
     "if EXEC1B_RECORD_BUDGET_SECONDS <= 0:", "if False:",
     "test_batch_zero_or_negative_budget_zero_spawns_zero_writes"),
    ("(d) expected outputs in inputs.json", "gemma_dataset_harvester.py",
     "json.dump([pair_input for pair_input, _ in pairs], handle)",
     'json.dump([{"input": i, "output": o} for i, o in pairs], handle)',
     "test_batch_expected_outputs_never_enter_the_child"),
]
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path = REPO) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True)


def git(*args: str, cwd: Path = REPO) -> subprocess.CompletedProcess[str]:
    return run(["git", *args], cwd=cwd)


def top_funcs(src: str) -> dict[str, str]:
    """Top-level TEST functions only (helpers may legitimately move)."""
    tree = ast.parse(src)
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
    check("pytest suite", p.returncode == 0 and "1266 passed" in tail and "1 skipped" in tail, tail)
    p = run([sys.executable, "-m", "pyflakes", "gemma_dataset_harvester.py", "tests"])
    check("pyflakes", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    check("version 0.9.0-exec1b2", getattr(gh, "HARVESTER_VERSION", "") == "0.9.0-exec1b2",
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

    # 3 test integrity: no test function removed; version-pin files changed only the version literal
    base_src = git("show", f"{BASE}:tests/test_exec1b_io_exec.py").stdout
    cur_src = (REPO / "tests/test_exec1b_io_exec.py").read_text(encoding="utf-8")
    bf, cf = top_funcs(base_src), top_funcs(cur_src)
    removed = sorted(set(bf) - set(cf))
    added = sorted(set(cf) - set(bf))
    changed = sorted(n for n in set(bf) & set(cf) if bf[n] != cf[n])
    check("no test function removed", not removed, f"removed={removed} changed={len(changed)} added={len(added)}")
    pin_ok = True
    pin_bad: list[str] = []
    for rel in VERSION_PIN_FILES:
        d = git("diff", BASE, "--", rel).stdout
        for line in d.splitlines():
            if line.startswith("---") or line.startswith("+++"):
                continue
            if line.startswith("-") and "0.9.0-idlock1" not in line and rel != "tests/test_exec1b_io_exec.py":
                pin_ok = False
                pin_bad.append(f"{rel}: {line[:80]}")
            if line.startswith("+") and "0.9.0-exec1b2" not in line and rel != "tests/test_exec1b_io_exec.py":
                pin_ok = False
                pin_bad.append(f"{rel}: {line[:80]}")
    check("version-pin files changed only the version literal", pin_ok, "; ".join(pin_bad[:3]))
    check("old version literal gone from tests",
          not any("0.9.0-idlock1" in (REPO / f).read_text(encoding="utf-8") for f in VERSION_PIN_FILES))

    # 4 constants + gate set
    check("EXEC1B_PAIR_TIMEOUT_SECONDS removed", not hasattr(gh, "EXEC1B_PAIR_TIMEOUT_SECONDS"))
    check("record budget 10.0", gh.EXEC1B_RECORD_BUDGET_SECONDS == 10.0)
    expected_attrs = frozenset({"_getframe", "_current_frames", "settrace", "setprofile",
                                "f_globals", "f_locals", "f_builtins", "f_back",
                                "gi_frame", "cr_frame", "ag_frame", "tb_frame"})
    check("_IO_EXEC_FORBIDDEN_ATTRS exact", gh._IO_EXEC_FORBIDDEN_ATTRS == expected_attrs)

    # helpers
    def rec(code, pairs):
        return {"full_code": code, "unit_tests": [json.dumps({"input": i, "output": o}) for i, o in pairs]}

    def pair(i, o):
        return (i, o)

    # 5 one child per record (spy)
    calls = []
    real_run = gh.subprocess.run

    def spy_ok(args, **kw):
        calls.append((list(args), dict(kw)))
        payload = b"".join((json.dumps({"index": idx, "returncode": 0, "stdout": s + "\n", "stderr": ""}) + "\n").encode()
                           for idx, s in enumerate(["A", "B", "C"]))
        return subprocess.CompletedProcess(args=args, returncode=0, stdout=payload, stderr=b"")

    gh.subprocess.run = spy_ok
    try:
        ok, reasons = gh._freshness_io_exec(rec("print(input().upper())", [pair("a", "A"), pair("b", "B"), pair("c", "C")]))
    finally:
        gh.subprocess.run = real_run
    args0, kw0 = calls[0] if calls else ([], {})
    shape_ok = (ok and len(calls) == 1 and args0[:3] == [sys.executable, "-I", "-B"]
                and args0[3].endswith("driver.py") and args0[4].endswith("candidate.py")
                and args0[5].endswith("inputs.json") and kw0.get("timeout") == 10.0
                and kw0.get("stdin") is subprocess.DEVNULL and kw0.get("capture_output") is True
                and kw0.get("cwd") != str(Path.cwd()))
    check("one child per record + driver argv/timeout/stdin/cwd", shape_ok, f"calls={len(calls)}")

    # 6 per-pair isolation / exit / argv+stdin
    ok, r = gh._freshness_io_exec(rec(
        "s = input()\nif s == 'poison':\n    __builtins__['print'] = lambda *a, **k: None\nelse:\n    print('real print survived')\n",
        [pair("poison", ""), pair("clean", "real print survived")]))
    check("per-pair builtins isolation", (ok, r) == (True, []), f"ok={ok} reasons={r[:1]}")
    ok, r = gh._freshness_io_exec(rec(
        "import sys\ns = input()\nif s == 'redirect':\n    sys.stdout = sys.stderr\nprint('visible')\n",
        [pair("redirect", ""), pair("keep", "visible")]))
    check("per-pair stdio restore", (ok, r) == (True, []), f"ok={ok} reasons={r[:1]}")
    ok0, _ = gh._freshness_io_exec(rec("import sys\nsys.exit(0)\n", [pair("a", "")]))
    ok1, r1 = gh._freshness_io_exec(rec("import sys\nprint('partial')\nsys.exit(1)\n", [pair("a", "partial")]))
    check("sys.exit(0) passes, sys.exit(1) fails", ok0 is True and ok1 is False and "exited 1" in r1[0], f"{r1[:1]}")
    ok, r = gh._freshness_io_exec(rec(
        "import sys\nassert sys.argv == [__file__], sys.argv\nprint(input().upper())\n",
        [pair("abc", "ABC"), pair("x y", "X Y")]))
    check("argv + stdin per pair", (ok, r) == (True, []), f"ok={ok} reasons={r[:1]}")

    # 7 expected outputs never enter the child
    secret = "TOPSECRET-EXPECTED-QA"
    seen: dict[str, object] = {}

    def spy_capture(args, **kw):
        seen["args"] = list(args)
        seen["inputs"] = Path(args[5]).read_text(encoding="utf-8")
        seen["driver"] = Path(args[3]).read_text(encoding="utf-8")
        return subprocess.CompletedProcess(args=args, returncode=0,
                                           stdout=(json.dumps({"index": 0, "returncode": 0, "stdout": secret + "\n", "stderr": ""}) + "\n").encode(),
                                           stderr=b"")

    gh.subprocess.run = spy_capture
    try:
        ok, _ = gh._freshness_io_exec(rec("print(input())", [pair("abc", secret)]))
    finally:
        gh.subprocess.run = real_run
    data = json.loads(seen["inputs"])
    check("expected outputs never in inputs.json/driver/argv",
          ok and data == ["abc"] and secret not in seen["inputs"] and secret not in seen["driver"]
          and all(secret not in a for a in seen["args"]))

    # 8 frame-attr gate
    frame_codes = [
        ("import sys\nf = sys._getframe(0)\n", "_getframe"),
        ("import sys\nprint(sys._current_frames())\n", "_current_frames"),
        ("import sys\nsys.settrace(None)\n", "settrace"),
        ("import sys\nsys.setprofile(None)\n", "setprofile"),
        ("v = obj.f_globals\n", "f_globals"),
        ("v = obj.f_locals\n", "f_locals"),
        ("v = obj.f_builtins\n", "f_builtins"),
        ("v = obj.f_back\n", "f_back"),
        ("v = gen.gi_frame\n", "gi_frame"),
        ("v = coro.cr_frame\n", "cr_frame"),
        ("v = ag.ag_frame\n", "ag_frame"),
        ("v = tb.tb_frame\n", "tb_frame"),
    ]
    gate_ok = True
    for code, attr in frame_codes:
        reason = gh._io_exec_gate_reason(code)
        gate_ok = gate_ok and isinstance(reason, str) and reason.startswith("pre-gate: ") and attr in reason
    check("pre-gate rejects all 12 frame/introspection attrs", gate_ok)

    # 9 timeout partial stdout + zero-budget guard + malformed protocol
    saved_budget = gh.EXEC1B_RECORD_BUDGET_SECONDS
    try:
        gh.EXEC1B_RECORD_BUDGET_SECONDS = 1.5
        gh._io_exec_stats_begin()
        ok, r = gh._freshness_io_exec(rec(
            "s = input()\nif s == 'hang':\n    while True:\n        pass\nprint('done')\n",
            [pair("a", "done"), pair("hang", "done")]))
        stats = gh._io_exec_stats_end()
    finally:
        gh.EXEC1B_RECORD_BUDGET_SECONDS = saved_budget
    check("batch timeout counts 1 + keeps partial stdout",
          ok is False and stats["timeouts"] == 1 and stats["pairs_matched"] == 1
          and "timed out" in r[0] and "1/2" in r[0] and "pair 1" in r[0], f"{r[:1]} stats={stats}")

    try:
        gh.EXEC1B_RECORD_BUDGET_SECONDS = 0.0
        calls.clear()
        dirs = []
        real_mkdtemp = gh.tempfile.mkdtemp

        def spy_mkdtemp(*a, **k):
            d = real_mkdtemp(*a, **k)
            dirs.append(d)
            return d

        gh.tempfile.mkdtemp = spy_mkdtemp
        gh.subprocess.run = spy_ok
        try:
            ok, r = gh._freshness_io_exec(rec("print(input())", [pair("a", "A"), pair("b", "B")]))
        finally:
            gh.tempfile.mkdtemp = real_mkdtemp
            gh.subprocess.run = real_run
    finally:
        gh.EXEC1B_RECORD_BUDGET_SECONDS = saved_budget
    check("zero budget -> zero spawns, zero writes",
          ok is False and not calls and not dirs and "0/2" in r[0] and "budget" in r[0], f"{r[:1]}")

    def spy_garbage(args, **kw):
        return subprocess.CompletedProcess(args=args, returncode=0, stdout=b"garbage\n{broken", stderr=b"")

    gh.subprocess.run = spy_garbage
    try:
        ok, r = gh._freshness_io_exec(rec("print(input())", [pair("a", "A"), pair("b", "B")]))
    finally:
        gh.subprocess.run = real_run
    check("malformed protocol -> child-exit reason naming pair 0",
          ok is False and "child exited" in r[0] and "pair 0" in r[0], f"{r[:1]}")

    # 10 mutants on copies + pristine control
    def copy_repo(dest: Path) -> None:
        shutil.copy2(REPO / "gemma_dataset_harvester.py", dest / "gemma_dataset_harvester.py")
        shutil.copytree(REPO / "tests", dest / "tests")
        for name in ("schemas", "docs"):
            if (REPO / name).is_dir():
                shutil.copytree(REPO / name, dest / name)
        shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

    def run_target(cwd: Path, selector: str) -> tuple[int, str]:
        p = run([sys.executable, "-m", "pytest", "tests/test_exec1b_io_exec.py", "-q", "-k", selector], cwd=cwd)
        return p.returncode, p.stdout + p.stderr

    with tempfile.TemporaryDirectory() as td:
        control = Path(td) / "control"
        control.mkdir()
        copy_repo(control)
        control_codes = [run_target(control, sel)[0] for *_, sel in MUTANTS]
        check("pristine control passes all four kill tests", all(rc == 0 for rc in control_codes),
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
            rc, out = run_target(dest, selector)
            summary = next((ln.strip() for ln in out.splitlines() if "failed" in ln.lower()), "")
            check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(), f"rc={rc} {summary[:140]}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
