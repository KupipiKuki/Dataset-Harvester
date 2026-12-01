"""QA/QC iteration-2 targeted falsification.

Reconstructs the ITERATION-1 module (the config-BLIND split-seam call) in a
throw-away directory and runs the 15-test LIVE-5 file against it:
the NEW test (test_split_fallback_seam_is_config_aware) MUST FAIL there
(it pins exactly the iteration-1 defect) while the other 14 must still
pass (the iteration-2 change must not have broken iteration-1 behaviour).

Nothing in the repository is touched: the reconstruction happens under the
OS temp dir.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
TMP = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\live5-iter1-module")

if TMP.exists():
    shutil.rmtree(TMP, ignore_errors=True)
(TMP / "tests").mkdir(parents=True, exist_ok=True)

src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")

# revert the iteration-2 hunk: the split seam is called REPO-ONLY again
iter2 = """                    if current_config is not None:
                        split_names = hf_get_dataset_split_names(
                            ds_id, config_name=current_config
                        )
                    else:
                        split_names = hf_get_dataset_split_names(ds_id)
"""
iter1 = """                    split_names = hf_get_dataset_split_names(ds_id)
"""
if iter2 not in src:
    print("FATAL: the iteration-2 hunk was not found in the module (shape changed)")
    sys.exit(2)
reverted = src.replace(iter2, iter1)
(TMP / "gemma_dataset_harvester.py").write_text(reverted, encoding="utf-8")
shutil.copy2(REPO / "tests" / "conftest.py", TMP / "tests" / "conftest.py")
shutil.copy2(REPO / "tests" / "test_remediation_live5.py", TMP / "tests" / "test_remediation_live5.py")

print("reconstructed the iteration-1 (config-blind) module at:", TMP)
proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_remediation_live5.py", "-q", "-rf"],
    cwd=str(TMP), capture_output=True, text=True,
)
tail = [ln for ln in proc.stdout.splitlines() if ln.strip()][-22:]
print("\n".join(tail))
print("pytest exit:", proc.returncode)
names = re.findall(r"FAILED tests/test_remediation_live5.py::(\S+)", proc.stdout)
print("\nfailed tests:", names)
sys.exit(0)
