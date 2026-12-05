"""QAQC iter2 falsification probe: 6e038eb module + ONLY tests/test_exclusion_durability.py.

Extracts the 6e038eb tree via `git archive` (byte-faithful, no worktree admin
residue), copies ONLY the current new test file in, runs pytest, prints the
fail/pass set with short reasons. Read-only on the repo.
"""
import subprocess
import sys
import tempfile
import tarfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
PY = sys.executable

tmp = Path(tempfile.mkdtemp(prefix="harden1_iter2_qa_falsify_"))
tar_path = tmp / "base.tar"
subprocess.run(["git", "archive", "--format=tar", "6e038eb", "-o", str(tar_path)],
               cwd=REPO, check=True, capture_output=True)
wt = tmp / "wt"
wt.mkdir()
with tarfile.open(tar_path) as tf:
    tf.extractall(wt)
print(f"worktree copy at {wt}")
src = (wt / "gemma_dataset_harvester.py").read_bytes()
print(f"base module is live12: {b'0.9.0-live12' in src}  (bytes={len(src)})")
(wt / "tests").mkdir(exist_ok=True)
test_src = (REPO / "tests" / "test_exclusion_durability.py").read_bytes()
(wt / "tests" / "test_exclusion_durability.py").write_bytes(test_src)
print(f"copied ONLY tests/test_exclusion_durability.py ({len(test_src)} B, current iter2 version)")

r = subprocess.run([PY, "-m", "pytest", "tests/test_exclusion_durability.py", "-v"],
                   cwd=str(wt), capture_output=True, timeout=600)
out_path = tmp / "pytest_out.txt"
out_path.write_bytes(r.stdout + b"\n--STDERR--\n" + r.stderr)
text = r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace")
print(f"full pytest output written to {out_path}")
print(f"FALSIFY_EXIT={r.returncode}")
FAILED = [ln.split("::")[-1].split(" ")[0] for ln in text.splitlines() if "FAILED" in ln]
PASSED = [ln.split("::")[-1].split(" ")[0] for ln in text.splitlines() if "PASSED" in ln]
print(f"FAILED_COUNT={len(FAILED)} PASSED_COUNT={len(PASSED)}")
for t in FAILED:
    print(f"  FAILED {t}".encode("ascii", "replace").decode())
for t in PASSED:
    print(f"  PASSED {t}".encode("ascii", "replace").decode())
summary = [ln for ln in text.splitlines() if "failed" in ln and "passed" in ln]
for ln in summary:
    print("SUMMARY:", ln.encode("ascii", "replace").decode())
sys.exit(0 if (r.returncode == 1 and len(FAILED) == 8 and len(PASSED) == 1) else 1)
