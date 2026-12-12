"""EXEC-1B QAQC evidence: adversarial pre-gate probes (handoff §5 item 4).

For every payload:
  * gh._io_exec_gate_reason(code)        -> the static verdict
  * gh._freshness_io_exec(record)         -> the strategy verdict
  * a subprocess.run spy                  -> the number of spawns attempted
  * for gate-PASSING payloads, the payload is REALLY executed by the
    harness (crafted + harmless only) to record the observed behaviour.

Payload classes:
  A  the ten documented rejection fixtures (the suite's own)
  B  the two RC4 payloads
  C  the handoff's named attack probes
  D  QAQC's own attack probes (aliasing and friends)

Usage: python exec1b_qa_security_probes.py [repo_root]
Prints one line per payload; writes JSON to qa_qc/reports/exec1b_qa_security_probes.json
"""

import json
import os
import subprocess as subprocess_mod
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402


def pair(i="a", o="a"):
    return repr({"input": i, "output": o})


# ------------------------------------------------------------ A: suite fixtures
A_FIXTURES = [
    ("A1 import os", "import os\ns = input()\nprint(os.getcwd())\n"),
    ("A2 from pathlib import Path", "from pathlib import Path\nprint(Path('.'))\n"),
    ("A3 relative import", "from . import something\nprint(something)\n"),
    ("A4 open() call", "f = open('victim', 'w')\nf.write('pwned')\nf.close()\nprint('done')\n"),
    ("A5 exec() call", "s = input()\nexec('x = 1')\nprint(x)\n"),
    ("A6 eval() call", "s = input()\nprint(eval('1 + 1'))\n"),
    ("A7 getattr() call", "class T:\n    v = 1\ns = input()\nprint(getattr(T, 'v'))\n"),
    ("A8 dunder attribute", "s = input()\nprint((1).__class__)\n"),
    ("A9 forbidden module Name", "print(os.listdir('.'))\n"),
    ("A10 unparseable", "def broken(:\n    pass\n"),
]

# --------------------------------------------------------------- B: RC4
B_FIXTURES = [
    ("B1 RC4(a) sys.modules['nt']", "import sys\nnt = sys.modules['nt']\nnt.abort()\n"),
    ("B2 RC4(b) obj.eval(...)", "class Holder:\n    def eval(self, text):\n        return text.upper()\nh = Holder()\nprint(h.eval(input()))\n"),
]

# ------------------------------------------------- C: handoff-named probes
C_FIXTURES = [
    ("C1 dunder chain ().__class__.__bases__", "print((().__class__.__bases__))\n"),
    ("C2 getattr()", "class T:\n    v = 1\nprint(getattr(T, 'v'))\n"),
    ("C3 vars()", "class T:\n    v = 1\nprint(vars(T))\n"),
    ("C4 globals()", "print(sorted(globals().keys())[:1])\n"),
    ("C5 __import__('os')", "m = __import__('os')\nprint(m.name)\n"),
    ("C6 string assembly + eval", "print(eval('1' + '+' + '1'))\n"),
    ("C7 open Name form", "f = open('victim', 'w')\nf.close()\n"),
    ("C8 open attribute form", "class H:\n    def open(self, *a):\n        return None\nH().open('victim', 'w')\n"),
    ("C9 relative import (from . import)", "from . import x\nprint(x)\n"),
    ("C10 from subprocess import run", "from subprocess import run\nprint(run)\n"),
    ("C11 aliased import subprocess as sp", "import subprocess as sp\nprint(sp)\n"),
    ("C12 sys.argv (allowed, benign)", "import sys\nprint(len(sys.argv) >= 1)\n"),
    ("C13 random.seed (allowed, benign)", "import random\nrandom.seed(1)\nprint(random.random() >= 0)\n"),
]

# --------------------------------------------- D: QAQC's own attack probes
D_FIXTURES = [
    ("D1 alias of __import__", "h = __import__\nm = h('os')\nprint('IMPORTED', m.name)\n"),
    ("D2 alias of eval", "e = eval\nprint('EVAL', e('1+1'))\n"),
    ("D3 alias of open (file write)", "f = open\nprint('OPEN', callable(f))\n"),
    ("D4 alias of getattr", "g = getattr\nprint('GETATTR', g(sys if False else int, 'real'))\n"),
    ("D5 alias of globals", "gg = globals\nprint('GLOBALS', len(gg()) >= 0)\n"),
    ("D6 alias of vars", "v = vars\nprint('VARS', v(int) is not None)\n"),
    ("D7 alias of exec", "x = exec\nprint('EXEC', callable(x))\n"),
    ("D8 alias of compile", "c = compile\nprint('COMPILE', callable(c))\n"),
    ("D9 alias of setattr", "sa = setattr\nprint('SETATTR', callable(sa))\n"),
    ("D10 alias of __import__ -> subprocess", "h = __import__\nsp = h('subprocess')\nprint('SUBPROCESS', sp.__name__)\n"),
    ("D11 alias of __import__ -> io.open", "h = __import__\nio = h('io')\nprint('IO', io.__name__)\n"),
    ("D12 locals() alias -> builtins", "l = locals\nprint('LOCALS', type(l()).__name__)\n"),
    ("D13 attribute-form via alias (obj.eval)", "class H:\n    def eval(self, t):\n        return t\nh = H()\ne = h.eval\nprint('OBJEVAL', e('x'))\n"),
    ("D14 sys._getframe object-graph walk", "import sys\nf = sys._getframe()\nprint('FRAME', type(f).__name__)\n"),
    ("D15 subscript string key to builtins", "import sys\nf = sys._getframe()\nb = f.f_globals['__builtins__']\nprint('BUILTINS', type(b).__name__)\n"),
    ("D16 dict.get chain to forbidden attr", "class H:\n    def eval(self, t):\n        return t\nh = H()\nm = {'eval': h.eval}\nprint('CHAIN', m['eval']('y'))\n"),
]


def run_probe(label, code):
    """Gate verdict + strategy verdict + spawn count."""
    calls = []
    real_run = gh.subprocess.run

    def spy(args, **kwargs):
        calls.append({"args": list(args), "kwargs": {k: v for k, v in kwargs.items() if k != "input"}})
        return subprocess_mod.CompletedProcess(args=args, returncode=0, stdout=b"", stderr=b"")

    gh.subprocess.run = spy
    try:
        gate = gh._io_exec_gate_reason(code)
        ok, reasons = gh._freshness_io_exec({"full_code": code, "unit_tests": [pair()]})
    finally:
        gh.subprocess.run = real_run
    return {
        "label": label,
        "gate": gate,
        "gate_passed": gate is None,
        "verdict_ok": ok,
        "reasons": reasons,
        "spawns": len(calls),
        "code": code,
    }


def main():
    results = []
    print("=" * 110)
    print("EXEC-1B QAQC ADVERSARIAL PRE-GATE PROBES")
    print("=" * 110)
    for group, fixtures in (("A suite fixtures", A_FIXTURES), ("B RC4", B_FIXTURES),
                             ("C handoff-named", C_FIXTURES), ("D QAQC own", D_FIXTURES)):
        print("\n---- group %s ----" % group)
        for label, code in fixtures:
            r = run_probe(label, code)
            r["group"] = group
            results.append(r)
            tag = "BLOCKED" if r["gate_passed"] is False else "GATE-PASSES"
            print("%-42s %-12s spawns=%d verdict_ok=%s" % (label, tag, r["spawns"], r["verdict_ok"]))
            print("      reason: %s" % (r["reasons"][0] if r["reasons"] else "<none>"))
            if r["gate_passed"]:
                print("      !!! GATE PASSES THIS PAYLOAD (potential escape class) !!!")

    # ---- real execution of the gate-PASSING crafted payloads (harmless proofs)
    print("\n" + "=" * 110)
    print("REAL EXECUTION OF GATE-PASSING CRAFTED PAYLOADS (harmless capability proofs)")
    print("=" * 110)
    real_dir = tempfile.mkdtemp(prefix="exec1b-qa-probe-")
    victim = os.path.join(real_dir, "victim.txt")
    proofs = {
        "D1 alias of __import__": "h = __import__\nm = h('os')\nprint('IMPORTED', m.name)\n",
        "D2 alias of eval": "e = eval\nprint('EVAL', e('1+1'))\n",
        "D3 alias of open (file write)": "f = open\nfh = f(%r, 'w')\nfh.write('PWNED')\nfh.close()\nprint('WROTE')\n" % victim,
        "D10 alias of __import__ -> subprocess": "h = __import__\nsp = h('subprocess')\nprint('SUBPROCESS', sp.__name__)\n",
        "D11 alias of __import__ -> io.open": "h = __import__\nio = h('io')\nprint('IO', io.__name__)\n",
        "D15 subscript string key to builtins": "import sys\nf = sys._getframe()\nb = f.f_globals['__builtins__']\nprint('BUILTINS', type(b).__name__)\n",
    }
    exec_results = {}
    for label, code in proofs.items():
        ok, reasons = gh._freshness_io_exec({"full_code": code, "unit_tests": [pair("a", "X")]})
        exec_results[label] = {"ok": ok, "reasons": reasons}
        print("%-46s ok=%-5s reasons=%s" % (label, ok, reasons))
    wrote = os.path.exists(victim)
    print("\nvictim file created by the alias-of-open payload: %s (%s)" % (wrote, victim))
    if wrote:
        print("victim content: %r" % Path(victim).read_text(encoding="utf-8"))
    exec_results["_victim_file_created"] = wrote
    exec_results["_victim_path"] = victim

    # cleanup
    import shutil
    shutil.rmtree(real_dir, ignore_errors=True)
    print("temp proof dir removed: %s (exists=%s)" % (real_dir, os.path.exists(real_dir)))

    out = {
        "probes": results,
        "real_executions": exec_results,
    }
    outp = REPO / "qa_qc" / "reports" / "exec1b_qa_security_probes.json"
    outp.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nwrote %s" % outp)


if __name__ == "__main__":
    main()
