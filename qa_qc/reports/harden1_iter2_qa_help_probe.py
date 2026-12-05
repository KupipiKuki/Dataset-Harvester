"""QAQC iter2 evidence probe: --help raw-byte identity vs the 6e038eb module blob.

Runs `git show 6e038eb:gemma_dataset_harvester.py` (raw bytes via subprocess),
writes it to a temp dir, then runs BOTH modules' `--help` with the same
interpreter, capturing RAW stdout bytes, and compares them. Read-only on the repo.
"""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
PY = sys.executable

# 1) Extract the 6e038eb blob byte-faithfully.
blob = subprocess.run(
    ["git", "show", "6e038eb:gemma_dataset_harvester.py"],
    cwd=REPO, capture_output=True, check=True,
).stdout
base_hash = hashlib.sha256(blob).hexdigest()
expected = subprocess.run(
    ["git", "rev-parse", "6e038eb:gemma_dataset_harvester.py"],
    cwd=REPO, capture_output=True, check=True,
).stdout.decode().strip()
print(f"base blob sha256        : {base_hash}")
print(f"git rev-parse 6e038eb:  : {expected}")

tmp = Path(tempfile.mkdtemp(prefix="harden1_iter2_qa_help_"))
base_copy = tmp / "gemma_dataset_harvester.py"
base_copy.write_bytes(blob)
print(f"base copy git-hash-object:",
      subprocess.run(["git", "hash-object", str(base_copy)],
                     cwd=REPO, capture_output=True, check=True).stdout.decode().strip())

# 2) Run --help on both, raw bytes.
def help_bytes(script: Path):
    r = subprocess.run([PY, str(script), "--help"], cwd=str(tmp),
                       capture_output=True, timeout=120)
    return r.returncode, r.stdout, r.stderr

cur_rc, cur_out, cur_err = help_bytes(REPO / "gemma_dataset_harvester.py")
base_rc, base_out, base_err = help_bytes(base_copy)

print(f"current --help: rc={cur_rc} stdout={len(cur_out)}B stderr={len(cur_err)}B")
print(f"base    --help: rc={base_rc} stdout={len(base_out)}B stderr={len(base_err)}B")
same = cur_out == base_out
print("HELP BYTE-IDENTICAL" if same else "HELP DIFFERS")
if not same:
    for i, (a, b) in enumerate(zip(cur_out.splitlines(), base_out.splitlines())):
        if a != b:
            print(f"  first diff at line {i}: {a!r} != {b!r}")
            break

# 3) The current module really is live13 (base really is live12).
cur_src = (REPO / "gemma_dataset_harvester.py").read_bytes()
print(f"current is live13: {b'0.9.0-live13' in cur_src}  base is live12: {b'0.9.0-live12' in blob}")
sys.exit(0 if (same and cur_rc == 0 and base_rc == 0) else 1)
