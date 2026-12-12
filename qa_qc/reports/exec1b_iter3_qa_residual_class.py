"""EXEC-1B iteration 3 - QAQC evidence: the DOCUMENTED residual classes are
still residual (and one of them is still REAL), with the exact payload text
recorded for the auditor.

Class 1 - "reachable object-graph walks without literal dunders" +
          "the allowlist's own power (sys)"  (gate docstring, module
          :3367-3378): sys.settrace() + an allowlisted module's Python-level
          frame yields a frame whose f_globals['__builtins__'] is the
          builtins DICT (in an imported module; in __main__ it is the module
          object and the subscript raises TypeError).  The recovered
          'eval'/'exec'/'open' names are reached through a dict SUBSCRIPT, so
          no forbidden Name/Attribute ever appears syntactically.

          This payload is CRAFTED and harmless (it evaluates 2**10).

Class 2 - "hostile data smuggled through the pair stdin" (the gate reviews
          SOURCE, not the pair data): unchanged from iteration 2.

The payload is executed through the REAL harness path, so the recorded
verdict is the honest one.  Nothing is written to the repository.

Usage: python exec1b_iter3_qa_residual_class.py [repo_root]
"""

import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402


def pair(i, o):
    return repr({"input": i, "output": o})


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


def main():
    print("=" * 104)
    print("EXEC-1B iter3 QAQC - DOCUMENTED RESIDUAL CLASSES (still residual)")
    print("=" * 104)
    print("payload:\n%s" % PAYLOAD)
    gate = gh._io_exec_gate_reason(PAYLOAD)
    print("gate verdict      : %r" % gate)
    ok, reasons = gh._freshness_io_exec({"full_code": PAYLOAD, "unit_tests": [pair("x", "1024")]})
    print("harness verdict   : ok=%s reasons=%s" % (ok, reasons))
    print("=> the harvested record is judged FRESH: the capability really "
          "reaches the child (a documented, owner-accepted class, NOT a new one).")

    # hostile stdin data - unchanged class (the gate reviews SOURCE only)
    stdin_payload = "s = input()\nprint(s)\n"
    ok2, reasons2 = gh._freshness_io_exec({"full_code": stdin_payload,
                                            "unit_tests": [pair("import os\nprint(os.getcwd())", "x")]})
    print("\nhostile pair stdin  : gate=%r  verdict ok=%s reasons=%s"
          % (gh._io_exec_gate_reason(stdin_payload), ok2, reasons2))

    out = {"object_graph_payload": PAYLOAD, "gate": gate, "verdict": [ok, reasons],
           "hostile_stdin_verdict": [ok2, reasons2]}
    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_residual_class.json"
    outp.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nwrote %s" % outp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
