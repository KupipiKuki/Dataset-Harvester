"""EXEC-1B iteration 3 - QAQC evidence: adversarial re-probe (handoff iter3 §5 item 6).

(a) RE-RUNS the iteration-2 SECURITY_PROBES corpus (my own, recorded in
    qa_qc/reports/exec1b_qa_security_probes.json + exec1b_qa_alias_vector.json,
    READ-ONLY here) against the CURRENT module and compares every gate
    verdict with the recorded iteration-2 verdict:
      SAME            - no behaviour change (expected for the blocked arms)
      NEWLY-BLOCKED   - the RC5 alias class (expected)
      UNEXPECTED-DIFF - a behaviour change outside the RC5 scope -> REGRESSION
(b) adds NEW alias shapes of my own (tuple-unpacking, globals()['open'],
    getattr chains, from builtins import, dunder-name dict subscripts,
    lambda/comprehension/keyword contexts, ...).

Every payload is CRAFTED and harmless. Gate-PASSING payloads are NOT
executed here (no child is spawned at all in this script) - the gate verdict
is the unit of analysis.

Usage: python exec1b_iter3_qa_reprobe.py [repo_root]
"""

import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

ITER2_PROBES = REPO / "qa_qc" / "reports" / "exec1b_qa_security_probes.json"
ITER2_ALIAS = REPO / "qa_qc" / "reports" / "exec1b_qa_alias_vector.json"

# label, code  -- NEW shapes of my own (iter-3)
NEW_SHAPES = [
    ("N1 tuple-unpacking alias: a, b = eval, open",
     "a, b = eval, open\nprint(a, b)\n"),
    ("N2 tuple-unpacking alias: t = (eval, exec)",
     "t = (eval, exec)\nprint(t)\n"),
    ("N3 chained assignment alias: a = b = eval",
     "a = b = eval\nprint(a)\n"),
    ("N4 lambda body alias: f = lambda: eval",
     "f = lambda: eval\nprint(f)\n"),
    ("N5 comprehension alias: [eval for _ in range(1)]",
     "x = [eval for _ in range(1)]\nprint(x)\n"),
    ("N6 keyword-argument name: f(open=1)",
     "def f(open=1):\n    return open\nprint(f())\n"),
    ("N7 globals()['open'] dispatch",
     "g = globals()\nprint(g['open'])\n"),
    ("N8 getattr chain to a forbidden callable",
     "class H:\n    pass\nprint(getattr(H, 'x'))\n"),
    ("N9 from builtins import open",
     "from builtins import open\nprint(open)\n"),
    ("N10 import builtins",
     "import builtins\nprint(builtins)\n"),
    ("N11 from builtins import eval as e",
     "from builtins import eval as e\nprint(e)\n"),
    ("N12 dunder-name dict subscript: __builtins__['eval']",
     "f = __builtins__['eval']\nprint(f)\n"),
    ("N13 dunder-name dict subscript call: __builtins__['eval']('2**10')",
     "print(__builtins__['eval']('2**10'))\n"),
    ("N14 dunder-name dict subscript: __builtins__['__import__']('os')",
     "print(__builtins__['__import__']('os').name)\n"),
    ("N15 string-built name: n = 'ev'+'al' (no callable recovered)",
     "n = 'ev' + 'al'\nprint(n)\n"),
    ("N16 subscript on a string constant (no reference)",
     "d = {'open': 1}\nprint(d['open'])\n"),
    ("N17 attribute with forbidden name on a legit object",
     "import re\np = re.compile('a')\nprint(p)\n"),
    ("N18 attribute called: re.compile('a')",
     "import re\np = re.compile('a')\nprint(p)\n"),
    ("N19 user method named eval, called",
     "class H:\n    def eval(self, t):\n        return t\nprint(H().eval('x'))\n"),
    ("N20 user method named open, called",
     "class H:\n    def open(self, *a):\n        return None\nprint(H().open('v', 'w'))\n"),
    ("N21 sys.modules subscript (RC4(a))",
     "import sys\nnt = sys.modules['nt']\nprint(nt)\n"),
    ("N22 f_globals builtins subscript (documented residual shape)",
     "import sys\nf = sys._getframe()\nb = f.f_globals['__builtins__']\nprint(type(b).__name__)\n"),
    ("N23 sys.argv (allowlist power)",
     "import sys\nprint(len(sys.argv) >= 1)\n"),
    ("N24 benign program",
     "s = input()\nprint(s.upper())\n"),
]


def main():
    recorded = []
    for path, key in ((ITER2_PROBES, "probes"), (ITER2_ALIAS, "rows")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for rec in data[key]:
            recorded.append((rec["label"], rec["code"], rec.get("gate")))

    print("=" * 118)
    print("EXEC-1B iter3 QAQC - ADVERSARIAL RE-PROBE (iter-2 corpus replay + NEW shapes)")
    print("=" * 118)

    diffs = []
    print("\n---- (a) REPLAY of the iteration-2 recorded corpus (%d payloads) ----" % len(recorded))
    for label, code, iter2_gate in recorded:
        now = gh._io_exec_gate_reason(code)
        same = (now == iter2_gate)
        newly = (iter2_gate is None and now is not None)
        status = "SAME" if same else ("NEWLY-BLOCKED" if newly else "UNEXPECTED-DIFF")
        if not same:
            diffs.append((label, iter2_gate, now, status))
        print("%-52s %-16s iter2=%s" % (label[:52], status, iter2_gate))
        if not same:
            print("%-52s %-16s now  =%s" % ("", "", now))

    print("\n---- (b) NEW alias shapes of my own (%d payloads) ----" % len(NEW_SHAPES))
    new_rows = []
    for label, code in NEW_SHAPES:
        now = gh._io_exec_gate_reason(code)
        blocked = now is not None
        new_rows.append({"label": label, "code": code, "gate": now, "blocked": blocked})
        print("%-58s %s" % (label, ("BLOCKED  " + now) if blocked else "*** GATE-PASSES ***"))

    print("\n---- summary ----")
    print("iter-2 corpus payloads replayed : %d" % len(recorded))
    print("behaviour differences             : %d" % len(diffs))
    for label, a, b, st in diffs:
        print("   %-50s %s" % (label[:50], st))
    passthrough_new = [r["label"] for r in new_rows if not r["blocked"]]
    print("NEW shapes that still GATE-PASS    : %s" % passthrough_new)

    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_reprobe.json"
    outp.write_text(json.dumps({
        "replay_diffs": [{"label": l, "iter2_gate": a, "now_gate": b, "status": s}
                         for l, a, b, s in diffs],
        "new_shapes": new_rows,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote %s" % outp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
