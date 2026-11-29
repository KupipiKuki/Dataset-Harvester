"""R-16 iteration 2 — QAQC both-world battery (handoff §7 item 10).

Run the FULL suite with the contract-plausible stub dataset_freshness_auditor
package importable on PYTHONPATH (the WITH-auditor world). Reuses
tests/test_remediation_r15.py::_write_stub_package verbatim (imported by file
path, never copied into the repo). The default-world leg is the battery's
own `pytest tests -q` step; this script supplies the second leg.

Reports the observed pytest exit + summary. Exit 0 iff the stub-world suite
is green. UTF-8 / LF.
Run: python qa_qc/reports/R-16_iter2_bothworld.py
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable


def _load_r15_helper():
    spec = importlib.util.spec_from_file_location(
        "r15_stub_helper", ROOT / "tests" / "test_remediation_r15.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod._write_stub_package


def main() -> int:
    write_stub = _load_r15_helper()
    with tempfile.TemporaryDirectory(prefix="r16-iter2-stub-") as tmp:
        stub_root = write_stub(Path(tmp) / "stub-site")
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join([str(stub_root), str(ROOT)])
        env["PYTHONIOENCODING"] = "utf-8"

        # Import-time flag proof (the with-auditor import path).
        flag = subprocess.run(
            [PY, "-c",
             "import gemma_dataset_harvester as gh; "
             "assert gh.HAS_FRESHNESS_AUDITOR is True; "
             "assert gh.revise_python_record is not None; "
             "print('IMPORT-TIME FLAG: True')"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=120, env=env,
        )
        print(flag.stdout.strip())
        if flag.returncode != 0:
            print(flag.stderr)
            print("BOTHWORLD: FAIL — import-time flag not True with stub importable")
            return 1

        proc = subprocess.run(
            [PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=900, env=env,
        )
        print(proc.stdout)
        if proc.stderr.strip():
            print("--- stderr ---")
            print(proc.stderr)
        print(f"# stub-world pytest exit: {proc.returncode}")
        if proc.returncode == 0:
            print("BOTHWORLD: PASS — suite green WITH stub dataset_freshness_auditor importable")
            return 0
        print("BOTHWORLD: FAIL — stub-world suite not green")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
