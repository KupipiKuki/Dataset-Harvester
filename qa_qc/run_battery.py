#!/usr/bin/env python3
"""Generic remediation battery runner.

One command runs the whole gate, writes the raw logs and the sha256 manifest,
and prints a compact digest that can be pasted into a chat-only model.

Designed for the Mode C workflow (chat-only verifier + human executor): the
human runs this, pastes the digest, and the model reasons over real, hashed
output instead of the human's recollection of it.

Usage
-----
    python qa_qc/run_battery.py --task R-16 --iter 2 --base c652532
    python qa_qc/run_battery.py --task R-16 --iter 2 --fast          # skip coverage
    python qa_qc/run_battery.py --task R-16 --iter 2 --speed 3       # this tree, 3 samples
    python qa_qc/run_battery.py --task R-16 --iter 2 --base c652532 \
        --speed 3 --speed-base 3                                     # both trees, 3 each
    python qa_qc/run_battery.py --task R-16 --iter 2 \
        --gate "tree-audit=python qa_qc/tree_audit.py --expect ..."  # gated check
    python qa_qc/run_battery.py --task R-16 --iter 2 \
        --extra "lockfile=python qa_qc/reports/R-16_lock_probe.py"  # informational

`--gate` commands count toward the exit code; `--extra` commands are logged and
shown in the digest but never fail the run.

Output
------
    qa_qc/reports/logs/<TASK>_iter<N>_<stamp>_<nn>_<slug>.log
    qa_qc/reports/logs/<TASK>_iter<N>_manifest_<stamp>.json
    <digest> on stdout, between === BATTERY DIGEST === markers

Exit code: 0 when every gated command passed, 1 otherwise. `probes-default` is
not gated (its exit 1 is the correct post-fix state).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOGDIR = os.path.join(HERE, "reports", "logs")

PY = sys.executable

# slug, argv, gated, key-line regex (first match is quoted in the digest), note
STEPS = [
    ("pytest", [PY, "-m", "pytest", "tests", "-q"], True,
     r"^[0-9]+ (passed|failed).*$", "full suite"),
    ("pyflakes", [PY, "-m", "pyflakes", "gemma_dataset_harvester.py", "tests",
                  "qa_qc/probe_findings.py"], True,
     r"^.*$", "CI lint scope only"),
    ("probes-default", [PY, "qa_qc/probe_findings.py"], False,
     r"PROBES COMPLETE:.*$", "exit 1 is the EXPECTED post-fix state"),
    ("probes-sentinel", [PY, "qa_qc/probe_findings.py", "--expect-fixed"], True,
     r"SENTINEL:.*$", "the only CI-safe probe mode"),
    ("help", [PY, "gemma_dataset_harvester.py", "--help"], True,
     r"^usage:.*$", "CLI surface"),
    ("scope", ["git", "status", "--porcelain"], True,
     r"^.*$", "working-tree scope vs HEAD"),
    ("diff-head", ["git", "diff", "--stat"], True,
     r"files? changed.*$", "task change set only"),
    ("diff-base", ["git", "diff", "--stat"], True,
     r"files? changed.*$", "cumulative stat vs base (may include config commits)"),
    ("coverage-run", [PY, "-m", "coverage", "run",
                      "--source=gemma_dataset_harvester", "-m", "pytest", "tests", "-q"], True,
     r"^[0-9]+ (passed|failed).*$", "second suite run under the tracer"),
    ("coverage-report", [PY, "-m", "coverage", "report", "-m"], True,
     r"^TOTAL.*$", "missing lines"),
]

FAILURE_MARKERS = ("FAILED ", "AssertionError", "Traceback (most recent call last)",
                   "ERROR ", "error:", "E   ")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize(text: str) -> str:
    """Windows children emit CRLF; the repo EOL gate wants CR = 0."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def run_step(slug: str, argv: list[str], gated: bool, key_re: str, note: str,
             task: str, it: int, order: int, utc: str, stamp: str,
             cwd: str | None = None) -> dict:
    run_cwd = cwd or ROOT
    started = time.perf_counter()
    # Child Python processes on Windows default to the locale codepage; force
    # UTF-8 so the decode below is faithful and non-ASCII output is not turned
    # into U+FFFD (which then cannot be printed to a cp1252 console).
    child_env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    proc = subprocess.run(argv, cwd=run_cwd, capture_output=True, env=child_env)
    elapsed = time.perf_counter() - started
    body = normalize(proc.stdout.decode("utf-8", "replace"))
    err = normalize(proc.stderr.decode("utf-8", "replace"))
    body = body + (("\n--- stderr ---\n" + err) if err.strip() else "")

    header = (
        f"# command: {' '.join(argv)}\n"
        f"# exit: {proc.returncode}\n"
        f"# cwd: {run_cwd}\n"
        f"# utc: {utc}\n"
        f"# elapsed_s: {elapsed:.2f}\n"
        f"# gated: {gated}\n"
        f"# eol: normalized to LF (captured output may emit CRLF)\n"
        f"# note: {note}\n"
        "# --- raw output below, unedited ---\n"
    )
    path = os.path.join(LOGDIR, f"{task}_iter{it}_{stamp}_{order:02d}_{slug}.log")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header + body)

    key = ""
    for line in body.splitlines():
        if re.search(key_re, line):
            key = line.strip()
            break
    if not key:
        key = "(no output)" if proc.returncode == 0 else "(no matching line)"

    return {
        "slug": slug,
        "log": os.path.relpath(path, ROOT).replace("\\", "/"),
        "command": " ".join(shlex.quote(a) for a in argv),
        "exit": proc.returncode,
        "gated": gated,
        "elapsed_s": round(elapsed, 2),
        "sha256": sha256(path),
        "note": note,
        "key": key,
        "body": body,
    }


def failure_excerpt(body: str, limit: int = 30) -> list[str]:
    lines = body.splitlines()
    start = None
    for i, line in enumerate(lines):
        if any(m in line for m in FAILURE_MARKERS):
            start = max(0, i - 2)
            break
    if start is None:
        # No recognised marker (e.g. a tool that prints its own FAIL lines):
        # show the tail rather than nothing.
        return lines[-limit:]
    return lines[start:start + limit]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True, help="e.g. R-16")
    ap.add_argument("--iter", type=int, required=True, dest="it")
    ap.add_argument("--base", default="", help="task base commit (for diff-base)")
    ap.add_argument("--fast", action="store_true", help="skip the two coverage steps")
    ap.add_argument("--speed", type=int, default=0, metavar="N",
                    help="also take N samples of the R-14 speed leg on this tree")
    ap.add_argument("--speed-base", type=int, default=0, metavar="N", dest="speed_base",
                    help="also take N samples of the R-14 speed leg in a worktree at --base")
    ap.add_argument("--extra", action="append", default=[], metavar="LABEL=COMMAND",
                    help="informational command to run and log (repeatable; never fails the run)")
    ap.add_argument("--gate", action="append", default=[], metavar="LABEL=COMMAND",
                    help="gated command to run and log (repeatable; non-zero exit fails the run)")
    args = ap.parse_args()

    os.makedirs(LOGDIR, exist_ok=True)
    utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    stamp = time.strftime("%Y%m%dT%H%MZ", time.gmtime())
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip()

    steps = [s for s in STEPS if not (args.fast and s[0].startswith("coverage"))]
    # diff-base needs the base commit; drop it when none was supplied.
    if not args.base:
        steps = [s for s in steps if s[0] != "diff-base"]

    results = []
    for i, (slug, argv, gated, key_re, note) in enumerate(steps, start=1):
        argv = list(argv)
        if slug == "diff-base":
            argv = ["git", "diff", "--stat", args.base]
        results.append(run_step(slug, argv, gated, key_re, note,
                                args.task, args.it, i, utc, stamp))

    speed_rows = []
    if args.speed:
        test = ("tests/test_remediation_r14.py::"
                "test_full_seven_category_run_parallel_speedup")
        for n in range(1, args.speed + 1):
            r = run_step(f"speed{n}", [PY, "-m", "pytest", test, "-q", "-s"],
                         False, r"R-14 sim:.*$", f"speed-leg sample {n}/{args.speed}",
                         args.task, args.it, 50 + n, utc, stamp)
            m = re.search(r"ratio ([0-9.]+)x", r["body"])
            speed_rows.append({"n": n, "exit": r["exit"],
                               "ratio": float(m.group(1)) if m else None,
                               "log": r["log"]})
            results.append(r)

    base_speed_rows = []
    worktree = None
    if args.speed_base:
        if not args.base:
            print("--speed-base needs --base; skipped", file=sys.stderr)
        else:
            test = ("tests/test_remediation_r14.py::"
                    "test_full_seven_category_run_parallel_speedup")
            worktree = os.path.join(tempfile.gettempdir(),
                                    f"{args.task}-base-{stamp}")
            add = subprocess.run(["git", "worktree", "add", "--detach",
                                  worktree, args.base],
                                 cwd=ROOT, capture_output=True, text=True)
            if add.returncode != 0:
                print(f"worktree add failed: {add.stderr.strip()}", file=sys.stderr)
                worktree = None
            else:
                for n in range(1, args.speed_base + 1):
                    r = run_step(f"base_speed{n}",
                                 [PY, "-m", "pytest", test, "-q", "-s"], False,
                                 r"R-14 sim:.*$",
                                 f"speed-leg sample {n}/{args.speed_base} at "
                                 f"{args.base} (worktree)",
                                 args.task, args.it, 60 + n, utc, stamp,
                                 cwd=worktree)
                    m = re.search(r"ratio ([0-9.]+)x", r["body"])
                    base_speed_rows.append({"n": n, "exit": r["exit"],
                                            "ratio": float(m.group(1)) if m else None,
                                            "log": r["log"]})
                    results.append(r)
                remove = subprocess.run(["git", "worktree", "remove", "--force",
                                         worktree], cwd=ROOT, capture_output=True)
                if remove.returncode != 0:
                    shutil.rmtree(worktree, ignore_errors=True)
                    subprocess.run(["git", "worktree", "prune"], cwd=ROOT,
                                   capture_output=True)
                    # On Windows a transient handle can leave the admin dir
                    # (.git/worktrees/<name>) behind, which poisons later
                    # `git worktree add` calls. Retry the delete.
                    admin = os.path.join(ROOT, ".git", "worktrees",
                                         os.path.basename(worktree))
                    for _ in range(6):
                        if not os.path.exists(admin):
                            break
                        shutil.rmtree(admin, ignore_errors=True)
                        time.sleep(0.4)

    for group, gated, note_prefix in ((args.extra, False, "extra check"),
                                      (args.gate, True, "gate check")):
        for raw in group:
            if "=" not in raw:
                print(f"{note_prefix} ignored (expected LABEL=COMMAND): {raw}",
                      file=sys.stderr)
                continue
            label, command = raw.split("=", 1)
            slug = f"{'gate' if gated else 'extra'}_{label}"
            r = run_step(slug, shlex.split(command, posix=False), gated,
                         r"^.*$", f"{note_prefix}: {label}", args.task, args.it,
                         70 + len(results), utc, stamp)
            results.append(r)

    env = {
        "task": args.task,
        "iteration": args.it,
        "utc": utc,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "repo": ROOT,
        "head": head,
        "base_commit": args.base or None,
        "coverage_run": not args.fast,
    }
    manifest = {
        "environment": env,
        "logs": [{k: v for k, v in r.items() if k != "body"} for r in results],
        "speed_leg": speed_rows,
        "base_speed_leg": base_speed_rows,
    }
    mpath = os.path.join(LOGDIR, f"{args.task}_iter{args.it}_manifest_{stamp}.json")
    with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")

    # ---------------- digest ----------------
    out = []
    out.append("=== BATTERY DIGEST ===")
    out.append(f"task: {env['task']}   iteration: {env['iteration']}   utc: {utc}")
    out.append(f"python: {env['python']}   platform: {env['platform']}")
    out.append(f"head: {head}   base: {env['base_commit'] or '(not supplied)'}")
    out.append(f"manifest: {os.path.relpath(mpath, ROOT).replace(chr(92), '/')}")
    out.append(f"run stamp: {stamp}")
    if not env["coverage_run"]:
        out.append("coverage: NOT RUN (--fast) — do not report a coverage number from this run")
    out.append("")
    out.append(f"{'command':<20} {'exit':>4}  {'gated':<5} {'secs':>6}  key line")
    out.append("-" * 100)
    for r in results:
        out.append(f"{r['slug']:<20} {r['exit']:>4}  {str(r['gated']):<5} "
                   f"{r['elapsed_s']:>6.1f}  {r['key'][:70]}")

    failed = [r for r in results if r["gated"] and r["exit"] != 0]
    if speed_rows:
        out.append("")
        out.append("speed leg (this tree): " + ", ".join(
            f"{s['ratio']}x" if s["ratio"] is not None else "n/a" for s in speed_rows)
            + f"  -> {sum(1 for s in speed_rows if s['exit'] != 0)} fail of {len(speed_rows)}")
    if base_speed_rows:
        out.append("speed leg (" + (env["base_commit"] or "base") + "): " + ", ".join(
            f"{s['ratio']}x" if s["ratio"] is not None else "n/a"
            for s in base_speed_rows)
            + f"  -> {sum(1 for s in base_speed_rows if s['exit'] != 0)} fail of "
            + str(len(base_speed_rows)))

    if failed:
        out.append("")
        out.append(f"FAILING GATED COMMANDS: {len(failed)}")
        for r in failed:
            out.append("")
            out.append(f"--- {r['slug']} (exit {r['exit']}) — {r['log']}")
            for line in failure_excerpt(r["body"]):
                out.append("    " + line[:160])
    else:
        out.append("")
        out.append("FAILING GATED COMMANDS: none")

    out.append("")
    out.append("logs (sha256 in the manifest):")
    for r in results:
        out.append(f"  {r['log']}  {r['sha256'][:16]}  exit={r['exit']}")
    out.append("=== END DIGEST ===")
    print("\n".join(out))

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
