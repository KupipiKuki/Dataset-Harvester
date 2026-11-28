"""R-14 iter-3 QAQC: quantify the fixture docstring's claim

  "in full-suite order every post-r14 direct call in the other files
   silently took the parallel path (green by ambient accident, the
   iter-1 F1 defect class)"

Method: in a scratch tree, the MODULE is instrumented so every
harvest_category / fetch_top_datasets call records
  (function, resolved workers at call time, calling FILE)
and the tally is dumped at exit.  run()'s internal calls are excluded
by the caller file (the module itself vs a test file).

Variants:
  S0 shipped (r14 fixture ON)
  S1 r14 fixture DISABLED (pre-fix behaviour)

Then report, per calling test file, how many DIRECT calls saw
workers == 4 (i.e. silently took the parallel path) vs workers == 1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")

INSTRUMENT = '''

# --- QAQC iter-3 instrumentation (scratch tree only) ---
import atexit as _qaqc_atexit
import sys as _qaqc_sys
_QAQC_CALLS = []


def _qaqc_wrap(_name, _fn):
    def _inner(*a, **k):
        try:
            _w = RUN_PARALLEL_SETTINGS.get("workers")
        except Exception:
            _w = "?"
        try:
            _caller = _qaqc_sys._getframe(1).f_code.co_filename
        except Exception:
            _caller = "?"
        _QAQC_CALLS.append((_name, _w, _caller))
        return _fn(*a, **k)
    return _inner


harvest_category = _qaqc_wrap("harvest_category", harvest_category)
fetch_top_datasets = _qaqc_wrap("fetch_top_datasets", fetch_top_datasets)


@_qaqc_atexit.register
def _qaqc_dump():
    try:
        with open(os.environ["QAQC_CALLS_OUT"], "w", encoding="utf-8") as _fh:
            for _n, _w, _c in _QAQC_CALLS:
                _fh.write(f"{_n}\\t{_w}\\t{_c}\\n")
    except Exception:
        pass
'''


def build(disable_fixture: bool, tag: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix=f"r14calls_{tag}_"))
    shutil.copytree(REPO / "tests", d / "tests")
    shutil.copy2(REPO / "gemma_dataset_harvester.py", d / "gemma_dataset_harvester.py")
    mod = d / "gemma_dataset_harvester.py"
    mod.write_text(mod.read_text(encoding="utf-8") + INSTRUMENT, encoding="utf-8")
    if disable_fixture:
        t = d / "tests" / "test_remediation_r14.py"
        txt = t.read_text(encoding="utf-8").replace(
            "@pytest.fixture(autouse=True)\ndef _hermetic_run_owned_seams():",
            "@pytest.fixture\ndef _hermetic_run_owned_seams():", 1)
        t.write_text(txt, encoding="utf-8")
    return d


def run(d: Path, out: Path) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(d)
    env["QAQC_CALLS_OUT"] = str(out)
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
         "-p", "no:cacheprovider", "--tb=line"],
        cwd=str(d), env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main() -> None:
    for label, disable, tag in (("S0 shipped (fixture ON)", False, "s0"),
                                ("S1 fixture DISABLED (pre-fix)", True, "s1")):
        d = build(disable, tag)
        out = d / "calls.tsv"
        rc, so = run(d, out)
        print(f"\n---- {label} ----  rc={rc}")
        for ln in so.splitlines():
            if "passed" in ln or "failed" in ln:
                print("   |", ln.strip()[:160])
        if not out.exists():
            print("   (no tally file)")
            continue
        rows = [ln.split("\t") for ln in out.read_text(encoding="utf-8").splitlines() if ln]
        per = {}
        for name, w, caller in rows:
            base = Path(caller).name
            if base == "gemma_dataset_harvester.py":
                continue  # run()-internal call
            try:
                wv = int(w)
            except ValueError:
                wv = w
            per.setdefault(base, []).append(wv)
        print(f"   direct calls (caller = a test file), per file:")
        total4 = total1 = 0
        for base in sorted(per):
            ws = per[base]
            n4 = sum(1 for x in ws if x == 4)
            n1 = sum(1 for x in ws if x == 1)
            other = len(ws) - n4 - n1
            total4 += n4
            total1 += n1
            print(f"      {base:<30} direct calls={len(ws):<4} workers=4: {n4:<4} "
                  f"workers=1: {n1:<4} other: {other}")
        print(f"   TOTAL direct calls with workers==4 (parallel path taken silently): {total4}")
        print(f"   TOTAL direct calls with workers==1 (serial baseline):              {total1}")
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
