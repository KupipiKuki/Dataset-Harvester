"""R-14 iter-3 QAQC: leak-class sweep, WHOLE suite.

Question: outside tests/test_remediation_r14.py, does any test leave
run()-owned PROCESS GLOBALS dirty for a later file?

Witnesses injected (scratch tree only, no repo file touched):
  W1  RUN_PARALLEL_SETTINGS  — asserted at the start of the LAST
      collected file's test (test_remediation_r9.py) == the import-time
      seam {workers:1, llm_timeout:60.0}
  W2  FRESHNESS_STRATEGIES    — asserted at the start of the same test
      == the import-time table (captured at import of the module)

Both witnesses are placed in r9 (the LAST file pytest collects
alphabetically: ...r14, r15, r2..r9), so they observe the ambient state
left by EVERY earlier file.

Variants:
  S0  shipped tree (r14 fixture ON)  -> what the fix leaves behind
  S1  r14 fixture DISABLED            -> the pre-fix behaviour
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")

WITNESS = '''

def test_qaqc_global_leak_witness():
    """Injected by QAQC iter-3: the run()-owned process globals must be
    at their import-time values when a LATE file's test starts."""
    import gemma_dataset_harvester as _gh
    assert _gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}, (
        f"W1 RUN_PARALLEL_SETTINGS leaked: {_gh.RUN_PARALLEL_SETTINGS}"
    )
    assert dict(_gh.FRESHNESS_STRATEGIES) == _IMPORT_TIME_FRESHNESS, (
        f"W2 FRESHNESS_STRATEGIES leaked: {dict(_gh.FRESHNESS_STRATEGIES)}"
    )
'''

HEADER = '''

# --- QAQC iter-3 injected: the import-time FRESHNESS_STRATEGIES table ---
import gemma_dataset_harvester as _gh_for_snapshot  # noqa: E402
_IMPORT_TIME_FRESHNESS = dict(_gh_for_snapshot.FRESHNESS_STRATEGIES)
'''


def build(disable_fixture: bool) -> Path:
    d = Path(tempfile.mkdtemp(prefix="r14globals_"))
    shutil.copytree(REPO / "tests", d / "tests")
    shutil.copy2(REPO / "gemma_dataset_harvester.py", d / "gemma_dataset_harvester.py")
    if disable_fixture:
        t = d / "tests" / "test_remediation_r14.py"
        txt = t.read_text(encoding="utf-8").replace(
            "@pytest.fixture(autouse=True)\ndef _hermetic_run_owned_seams():",
            "@pytest.fixture\ndef _hermetic_run_owned_seams():", 1)
        t.write_text(txt, encoding="utf-8")
    r9 = d / "tests" / "test_remediation_r9.py"
    r9.write_text(r9.read_text(encoding="utf-8") + HEADER + WITNESS, encoding="utf-8")
    return d


def run(d: Path) -> tuple:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(d)
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
         "-p", "no:cacheprovider", "--tb=line"],
        cwd=str(d), env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main() -> None:
    for label, disable in (("S0 shipped (r14 fixture ON)", False),
                           ("S1 r14 fixture DISABLED (pre-fix)", True)):
        d = build(disable)
        rc, out = run(d)
        print(f"\n---- {label} ----")
        for ln in out.splitlines():
            if ("passed" in ln or "failed" in ln or "leaked" in ln
                    or "AssertionError" in ln or "FAILED" in ln
                    or "ERROR" in ln):
                print("   |", ln.strip()[:240])
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
