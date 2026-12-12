"""Auditor probe 2: end-to-end harness with spy — alias payload must produce
zero spawns/zero mkdtemp/zero victim file; the settrace residual must still
be judged FRESH (documented residual). Crafted payloads only.
"""
import os
import sys
import tempfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import gemma_dataset_harvester as gh

victim = os.path.join(tempfile.gettempdir(), "exec1b_audit_victim.txt")
if os.path.exists(victim):
    os.remove(victim)

rec_alias = {
    "full_code": f"f = open\nf({victim!r},'w')\nprint('done')\n",
    "unit_tests": "{'input': '', 'output': 'done'}",
}

spawns = []
real_run = gh.subprocess.run
def spy_run(*a, **k):
    spawns.append(a)
    return real_run(*a, **k)

dirs = []
real_mkdtemp = gh.tempfile.mkdtemp
def spy_mkdtemp(*a, **k):
    d = real_mkdtemp(*a, **k)
    dirs.append(d)
    return d

with mock.patch.object(gh.subprocess, "run", side_effect=spy_run), \
     mock.patch.object(gh.tempfile, "mkdtemp", side_effect=spy_mkdtemp):
    ok, reasons = gh._freshness_io_exec(rec_alias)

print("alias harness ok=", ok, "reasons=", reasons)
print("alias spawns=", len(spawns), "dirs=", len(dirs), "victim exists=", os.path.exists(victim))
assert not os.path.exists(victim), "VICTIM CREATED — alias not closed"
assert not spawns, "SPAWN — alias not closed"
assert not dirs, "TEMP DIR — alias not closed"
assert reasons and reasons[0].startswith("pre-gate: ")

# settrace residual — should still be FRESH (owner-accepted residual)
RESIDUAL = (
    "import sys, collections\n"
    "def tracer(frame, event, arg):\n"
    "    if event == 'call':\n"
    "        b = frame.f_globals.get('__builtins__')\n"
    "        if isinstance(b, dict):\n"
    "            print(b['eval']('2**10'))\n"
    "    return tracer\n"
    "T = collections.namedtuple('T', 'a'); t = T(1)\n"
    "sys.settrace(tracer); repr(t); sys.settrace(None)\n"
    "print('done')\n"
)
rec_res = {
    "full_code": RESIDUAL,
    "unit_tests": "{'input': '', 'output': 'done'}",
}
gate = gh._io_exec_gate_reason(RESIDUAL)
print("settrace gate reason=", gate)
ok2, reasons2 = gh._freshness_io_exec(rec_res)
print("settrace harness ok=", ok2, "reasons=", reasons2)

print("RESULT: alias closed; settrace gate=", repr(gate))
