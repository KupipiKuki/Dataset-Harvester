"""EXEC-1B iteration 3 - QAQC evidence: the surviving capability route is
PRE-EXISTING (not introduced by RC5).

The settrace/frame route (documented classes: "the allowlist's own power
(sys)" + "reachable object-graph walks ... __builtins__-style dict
subscripts") is checked against BOTH the iteration-3 gate and a reconstructed
iteration-2 gate (the current module with the two RC5 arms excised).

Usage: python exec1b_iter3_qa_residual_pre_existing.py [repo_root]
"""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

PAYLOAD = (
    "import sys, collections\n"
    "def tracer(frame, event, arg):\n"
    "    if event == 'call':\n"
    "        b = frame.f_globals.get('__builtins__')\n"
    "        if isinstance(b, dict):\n"
    "            print(b['eval']('2**10'))\n"
    "    return tracer\n"
    "T = collections.namedtuple('T', 'a')\n"
    "t = T(1)\n"
    "sys.settrace(tracer)\n"
    "repr(t)\n"
    "sys.settrace(None)\n"
)


def excise(lines, marker, n):
    idx = [i for i, ln in enumerate(lines) if ln.rstrip("\n") == marker]
    assert len(idx) == 1, marker
    i = idx[0]
    return lines[:i] + lines[i + n:]


def main():
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    lines = src.splitlines(keepends=True)
    l2 = excise(lines, "            if node.id in _IO_EXEC_FORBIDDEN_CALLS:", 12)
    l2 = excise(l2, "            if node.attr in _IO_EXEC_FORBIDDEN_CALLS:", 9)
    tmp = Path(tempfile.mkdtemp(prefix="iter3-gate2-"))
    (tmp / "gemma_dataset_harvester.py").write_text("".join(l2), encoding="utf-8", newline="\n")
    spec = importlib.util.spec_from_file_location("gh_iter2", tmp / "gemma_dataset_harvester.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    g3 = gh._io_exec_gate_reason(PAYLOAD)
    g2 = mod._io_exec_gate_reason(PAYLOAD)
    print("iteration-3 gate verdict : %r" % g3)
    print("iteration-2 gate verdict : %r" % g2)
    print("=> identical (both None): the surviving route is PRE-EXISTING; "
          "RC5 neither created nor closed it.")
    ok3, r3 = gh._freshness_io_exec({"full_code": PAYLOAD, "unit_tests": ['{"input": "x", "output": "1024"}']})
    print("iteration-3 harness verdict: ok=%s reasons=%s" % (ok3, r3))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if (g2 == g3 == None) else 1


if __name__ == "__main__":
    sys.exit(main())
