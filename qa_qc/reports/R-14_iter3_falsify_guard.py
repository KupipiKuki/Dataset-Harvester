"""R-14 iter-3 QAQC: falsification profile + hasattr-guard judgment.

Run in a scratch git worktree at HEAD (2ce1cf4, the PRE-R-14 source):

  F0  BASELINE    : the shipped test file verbatim        -> expect 20F/2P
  F1  GUARDLESS   : the shipped test file with the hasattr
                    guard removed (hard gh.RUN_PARALLEL_SETTINGS
                    access in the autouse fixture)         -> expect the
                    fences to flip to ERRORs (22F/0P), i.e. the guard is
                    what preserves the mandated falsification profile
                    and the two fence pins' pre-fix-pass property.

Then the same two variants are also run against the SHIPPED module
(the worktree's module replaced by the current one) to show the guard
is DEAD CODE there (both variants green).
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
SRC = REPO / "tests" / "test_remediation_r14.py"


def worktree_at_head(dest: Path) -> None:
    subprocess.run(
        ["git", "worktree", "add", "--detach", str(dest), "2ce1cf4"],
        cwd=str(REPO), check=True, capture_output=True, text=True,
    )


def install(dest: Path, text: str) -> None:
    (dest / "tests").mkdir(exist_ok=True)
    (dest / "tests" / "test_remediation_r14.py").write_text(text, encoding="utf-8")


def run(dest: Path) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(dest)
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r14.py",
         "-v", "--no-header", "-p", "no:cacheprovider", "--tb=no"],
        cwd=str(dest), env=env, capture_output=True, text=True,
    )
    return p.returncode, p.stdout + p.stderr


def strip_guard(text: str) -> str:
    """Remove the hasattr guard: hard access to RUN_PARALLEL_SETTINGS."""
    out = text.replace(
        '    parallel_snapshot = dict(getattr(gh, "RUN_PARALLEL_SETTINGS", {}))\n',
        '    parallel_snapshot = dict(gh.RUN_PARALLEL_SETTINGS)\n',
        1,
    )
    out = out.replace(
        "    if hasattr(gh, \"RUN_PARALLEL_SETTINGS\"):\n"
        "        gh.RUN_PARALLEL_SETTINGS.clear()\n"
        "        gh.RUN_PARALLEL_SETTINGS.update(parallel_snapshot)\n",
        "    gh.RUN_PARALLEL_SETTINGS.clear()\n"
        "    gh.RUN_PARALLEL_SETTINGS.update(parallel_snapshot)\n",
        1,
    )
    assert "getattr(gh, \"RUN_PARALLEL_SETTINGS\"" not in out
    assert "if hasattr(gh, \"RUN_PARALLEL_SETTINGS\"):" not in out
    return out


def counts(out: str) -> tuple:
    tail = [ln for ln in out.splitlines() if " passed" in ln or " failed" in ln or " error" in ln]
    last = tail[-1] if tail else "(no summary line)"
    errors = out.count(" ERROR ")
    return errors, last


def main() -> None:
    text = SRC.read_text(encoding="utf-8")
    guardless = strip_guard(text)

    wt = Path(tempfile.mkdtemp(prefix="r14fals_")) / "wt"
    worktree_at_head(wt)

    print("== falsification at HEAD 2ce1cf4 (PRE-R-14 source) ==")
    results = {}
    for label, body in (("F0 BASELINE (shipped file, guard present)", text),
                        ("F1 GUARDLESS (hasattr guard removed)", guardless)):
        install(wt, body)
        rc, out = run(wt)
        errs, last = counts(out)
        results[label] = (rc, out)
        print(f"\n---- {label} ----")
        print(f"  rc={rc}  summary: {last}")
        # which tests errored / failed
        for ln in out.splitlines():
            if re.search(r"(PASSED|FAILED|ERROR)", ln):
                m = re.search(r"::(\S+)\s+(PASSED|FAILED|ERROR)", ln)
                if m and m.group(2) != "PASSED":
                    print(f"    {m.group(2):6s} {m.group(1)}")
        passes = [ln for ln in out.splitlines() if " PASSED" in ln]
        print(f"    PASSED count = {len(passes)}")
        for ln in passes:
            print("      ", ln.strip()[:120])

    rc0, out0 = results["F0 BASELINE (shipped file, guard present)"]
    rc1, out1 = results["F1 GUARDLESS (hasattr guard removed)"]
    p0 = out0.count(" PASSED")
    f0 = out0.count(" FAILED")
    e0 = out0.count(" ERROR ")
    p1 = out1.count(" PASSED")
    f1 = out1.count(" FAILED")
    e1 = out1.count(" ERROR ")
    print("\n== MATRIX ==")
    print(f"F0 BASELINE   : passed={p0} failed={f0} errors={e0}  rc={rc0}")
    print(f"F1 GUARDLESS  : passed={p1} failed={f1} errors={e1}  rc={rc1}")
    print(f"claim check  '20 failed / 2 passed' at HEAD : {f0 == 20 and p0 == 2 and e0 == 0}")
    print(f"claim check  'guardless flips fences to errors': {e1 > 0 and p1 == 0}")

    # --- same two variants against the SHIPPED module (guard = dead code)
    print("\n== the guard is DEAD CODE on the shipped module ==")
    shutil.copy2(REPO / "gemma_dataset_harvester.py", wt / "gemma_dataset_harvester.py")
    for label, body in (("S0 SHIPPED module + shipped file", text),
                        ("S1 SHIPPED module + guardless file", guardless)):
        install(wt, body)
        rc, out = run(wt)
        last = [ln for ln in out.splitlines() if " passed" in ln or " failed" in ln or " error" in ln]
        print(f"\n---- {label} ----")
        print(f"  rc={rc}  summary: {last[-1] if last else '(none)'}")

    shutil.rmtree(wt.parent, ignore_errors=True)
    subprocess.run(["git", "worktree", "prune"], cwd=str(REPO), capture_output=True, text=True)
    print("\nscratch worktree removed + pruned")


if __name__ == "__main__":
    main()
