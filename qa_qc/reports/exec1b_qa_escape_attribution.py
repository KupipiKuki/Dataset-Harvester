"""EXEC-1B QAQC evidence: decisive attribution proof for the alias escape.

The alias-of-open payload writes a file from INSIDE the harness child.
The file records the child's own PID and its cwd, so the write is
attributable to the subprocess and not to the QAQC probe process.

Usage: python exec1b_qa_escape_attribution.py [repo_root]
"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

victim_dir = tempfile.mkdtemp(prefix="exec1b-qa-attr-")
victim = os.path.join(victim_dir, "written_by_child.txt")

PAYLOAD = (
    "h = __import__\n"
    "m = h('os')\n"
    "f = open\n"
    "fh = f({victim!r}, 'w')\n"
    "fh.write('PID=' + str(m.getpid()) + ' CWD=' + m.getcwd() + '\\n')\n"
    "fh.close()\n"
    "print('CHILD_PID', m.getpid())\n"
    "print('CHILD_CWD', m.getcwd())\n"
).format(victim=victim)

# NOTE: the payload avoids `import os` (blocked by the allowlist rule); it
# reaches os through the aliased __import__ -- the vector under test.

print("QAQC probe process PID :", os.getpid())
print("QAQC probe process CWD :", os.getcwd())
print("victim path            :", victim)
print("-" * 90)

ok, reasons = gh._freshness_io_exec({
    "full_code": PAYLOAD,
    "unit_tests": [repr({"input": "a", "output": "CHILD_PID"})],
})
print("harness verdict ok     :", ok)
print("harness reasons        :", reasons)
print("-" * 90)
print("victim file exists     :", os.path.exists(victim))
if os.path.exists(victim):
    content = Path(victim).read_text(encoding="utf-8")
    print("victim file content    : %r" % content)
    child_pid = content.split("PID=")[1].split(" ")[0]
    child_cwd = content.split("CWD=")[1].strip()
    print("child PID (from file)  :", child_pid)
    print("child CWD (from file)  :", child_cwd)
    print("child PID == probe PID :", child_pid == str(os.getpid()))
    print("child CWD is the harness temp dir:",
          Path(child_cwd).name.startswith("gemma-exec1b-"))
    print("child CWD != probe CWD :", child_cwd != os.getcwd())
else:
    child_pid = child_cwd = None

shutil.rmtree(victim_dir, ignore_errors=True)
print("-" * 90)
print("probe dir removed      :", not os.path.exists(victim_dir))
print("harness temp dirs left :", sorted(str(p) for p in Path(os.environ["TEMP"]).glob("gemma-exec1b-*")))

outp = REPO / "qa_qc" / "reports" / "exec1b_qa_escape_attribution.json"
outp.write_text(json.dumps({
    "probe_pid": os.getpid(),
    "victim_path": victim,
    "victim_created": os.path.exists(victim) or child_pid is not None,
    "child_pid": child_pid,
    "child_cwd": child_cwd,
    "harness_verdict_ok": ok,
    "harness_reasons": reasons,
    "payload": PAYLOAD,
}, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
print("wrote", outp)
