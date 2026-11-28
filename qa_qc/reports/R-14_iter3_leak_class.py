"""R-14 iter-3 QAQC: cross-file leak-class verification.

Claim under test (r14 test file, _hermetic_run_owned_seams docstring):
  "in full-suite order every post-r14 direct call in the other files
   silently took the parallel path (green by ambient accident, the
   iter-1 F1 defect class)"

Experiment: in a scratch copy of the whole tests/ tree, inject ONE
witness assertion into the FIRST r15 test (r15 is collected AFTER r14
in the default alphabetical order):

    assert gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}

Variants:
  L0  fixture ON  (shipped)          -> the witness must PASS (no leak)
  L1  fixture OFF (pre-fix behaviour) -> the witness must FAIL with
                                         workers == 4  (the leak is real)

The witness is injected into a COPY of r15 in the scratch tree only;
no repo file is modified.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")

WITNESS = '''

def test_qaqc_leak_witness():
    """Injected by QAQC iter-3: the seam must be at its import-time
    serial baseline when a POST-r14 file's test starts."""
    import gemma_dataset_harvester as _gh
    assert _gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}, (
        f"seam leaked across files: {_gh.RUN_PARALLEL_SETTINGS}"
    )
'''


def build(disable_fixture: bool) -> Path:
    d = Path(tempfile.mkdtemp(prefix="r14leak_"))
    shutil.copytree(REPO / "tests", d / "tests")
    shutil.copy2(REPO / "gemma_dataset_harvester.py", d / "gemma_dataset_harvester.py")
    r14 = d / "tests" / "test_remediation_r14.py"
    txt = r14.read_text(encoding="utf-8")
    if disable_fixture:
        txt = txt.replace(
            "@pytest.fixture(autouse=True)\ndef _hermetic_run_owned_seams():",
            "@pytest.fixture\ndef _hermetic_run_owned_seams():", 1)
    r14.write_text(txt, encoding="utf-8")
    r15 = d / "tests" / "test_remediation_r15.py"
    r15.write_text(r15.read_text(encoding="utf-8") + WITNESS, encoding="utf-8")
    return d


def run(d: Path) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(d)
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
         "-p", "no:cacheprovider", "--tb=line",
         "-k", "leak_witness or default_path_constructs_no_pool or "
               "shipped_defaults or full_seven_category_run_parallel_speedup"],
        cwd=str(d), env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main() -> None:
    for label, disable in (("L0 fixture ON (shipped)", False),
                           ("L1 fixture OFF (pre-fix behaviour)", True)):
        d = build(disable)
        rc, out = run(d)
        print(f"\n---- {label} ----  scratch={d}")
        for ln in out.splitlines():
            if ("leak_witness" in ln or "passed" in ln or "failed" in ln
                    or "seam leaked" in ln or "AssertionError" in ln):
                print("   |", ln.strip()[:200])
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
