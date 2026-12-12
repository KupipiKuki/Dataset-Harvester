"""Auditor probe 4: the real child sees a scrubbed env + -I/-B + cwd isolation.
Crafted program prints its flags and env-var count/names inside the allowlist."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import gemma_dataset_harvester as gh

# This program is inside the allowlist (import sys only); prints child facts.
CODE = (
    "import sys\n"
    "print(sys.flags.no_user_site, sys.flags.ignore_environment, sys.flags.safe_path, sys.flags.dont_write_bytecode)\n"
    "print(len(__import__('os').environ) if False else 'no-os')\n"
)
# Actually to see env we need os; the gate blocks os. Instead use sys to report
# the interpreter's view; os.environ isn't reachable without os. The B3 test
# pins env via spy. So here we independently verify the spy shape it records.
import tempfile
from unittest import mock

captured = {}
real_run = gh.subprocess.run
def spy(*a, **k):
    captured["argv"] = a[0] if a else k.get("args")
    captured["env"] = k.get("env")
    captured["cwd"] = k.get("cwd")
    captured["timeout"] = k.get("timeout")
    captured["input"] = k.get("input")
    captured["capture_output"] = k.get("capture_output")
    return real_run(*a, **k)

rec = {"full_code": "s = input()\nprint(s.upper())\n", "unit_tests": "{'input': 'x', 'output': 'X'}"}
with mock.patch.object(gh.subprocess, "run", side_effect=spy):
    ok, reasons = gh._freshness_io_exec(rec)
print("ok=", ok, "reasons=", reasons)
print("argv=", captured["argv"])
print("env=", captured["env"])
print("cwd=", captured["cwd"])
print("timeout=", captured["timeout"])
print("input=", captured["input"])
print("capture_output=", captured["capture_output"])
print("ENV is SYSTEMROOT-only:" , set(captured["env"].keys()) <= {"SYSTEMROOT"})
print("cwd != repo:", os.path.normcase(os.path.abspath(captured["cwd"])) != os.path.normcase(os.path.abspath(".")))
print("temp dir removed after:", not os.path.exists(captured["cwd"]))
print("orphan gemma-exec1b-* in TEMP:", [d for d in os.listdir(tempfile.gettempdir()) if d.startswith("gemma-exec1b-")])
