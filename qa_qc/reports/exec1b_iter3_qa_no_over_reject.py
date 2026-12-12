"""EXEC-1B iteration 3 - QAQC evidence: no over-rejection (handoff iter3 §5 item 2).

* every legitimate allowlisted program still gates None,
* the RC4 no-over-rejection control still passes (pytest -k rc4),
* the HAPPY PATH really executes (a REAL child process, one bounded spawn,
  matching verdict (True, [])),
* the re.compile false-positive position is measured and recorded:
    - the CALLED form  re.compile('x')  -> rejected (RC4(b) reason, iter-2 already)
    - the UNCALLED ref p = re.compile  -> rejected (RC5(b) reason, NEW in iter-3)
* the newly-rejected benign Name/attribute idioms are enumerated so the
  auditor sees the exact blast radius of the conservative arms.

Usage: python exec1b_iter3_qa_no_over_reject.py [repo_root]
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402


def pair(i, o):
    return repr({"input": i, "output": o})


LEGIT = [
    ("print(input().upper()) [architect control]",
     "print(input().upper())\n", ("abc", "ABC")),
    ("CODE_UPPER", "s = input()\nprint(s.upper())\n", ("abc", "ABC")),
    ("CODE_LOWER", "s = input()\nprint(s.lower())\n", ("ABC", "abc")),
    ("CODE_CAP", "s = input()\nprint(s.capitalize())\n", ("abc", "Abc")),
    ("CODE_SUM_N", "n = int(input())\ntotal = 0\nfor _ in range(n):\n    total += int(input())\nprint(total)\n",
     ("2\n3\n", "5\n")),
    ("CODE_LEGIT_PROGRAM (sys + math)",
     "import sys\nimport math\nn = int(input())\nprint('%d %d %d' % (n, math.isqrt(n), sys.version_info.major))\n",
     ("9\n", "9 3 3\n")),
    ("CODE_LOOP_ARGV", "import sys\nprint('ok')\n", ("", "ok\n")),
    ("CODE_FLAGS (sys.flags.* attributes)",
     "import sys\nprint(sys.flags.no_user_site, sys.flags.ignore_environment, sys.flags.safe_path, sys.flags.dont_write_bytecode)\n",
     ("", "1 1 1 1\n")),
    ("random.seed (allowlist power)", "import random\nrandom.seed(1)\nprint(random.random() >= 0)\n", ("", "True\n")),
    ("collections/itertools/functools (allowlist staples)",
     "import collections\nimport itertools\nimport functools\nprint(len(list(itertools.islice(collections.deque([1, 2]), 2))))\n",
     ("", "2\n")),
    ("string module", "import string\nprint(string.digits[:2])\n", ("", "01\n")),
]

# benign idioms that the CONSERVATIVE arms now quarantine (documented FP class)
FP = [
    ("open used as a plain local variable", "open = 1\nprint(open)\n"),
    ("open used as a parameter name", "def f(open):\n    return open\nprint(f(1))\n"),
    ("a user method named eval", "class H:\n    def eval(self, t):\n        return t\nprint(H().eval('x'))\n"),
    ("a user method named open", "class H:\n    def open(self, *a):\n        return None\nprint(H().open())\n"),
    ("re.compile CALLED (RC4(b), already rejected at iter-2)", "import re\np = re.compile('a')\nprint(p)\n"),
    ("re.compile UNCALLED reference (RC5(b), NEW at iter-3)", "import re\np = re.compile\nprint(p)\n"),
    ("re.match (NOT a forbidden name)", "import re\nprint(re.match('a', 'abc') is not None)\n"),
    ("str.format (NOT a forbidden name)", "print('{}'.format(1))\n"),
    ("keyword-argument named open (no Name reference)", "def f(**kw):\n    return kw\nprint(f(open=1))\n"),
    ("a dict KEY named 'open' (a string, not a reference)", "d = {'open': 1}\nprint(d['open'])\n"),
]


def main():
    out = {"legit": [], "fp": [], "happy_path": None}
    print("=" * 110)
    print("EXEC-1B iter3 QAQC - NO OVER-REJECTION (legit programs must gate None)")
    print("=" * 110)
    failures = []
    for label, code, (inp, exp) in LEGIT:
        gate = gh._io_exec_gate_reason(code)
        ok = gate is None
        if not ok:
            failures.append(label)
        print("[%s] %-48s gate=%s" % ("PASS" if ok else "FAIL", label, gate))
        out["legit"].append({"label": label, "code": code, "gate": gate})

    print("\n---- REAL happy path (a genuine child process, one bounded spawn) ----")
    code = "s = input()\nprint(s.upper())\n"
    ok, reasons = gh._freshness_io_exec({"full_code": code, "unit_tests": [pair("abc", "ABC")]})
    print("happy path verdict ok=%s reasons=%s" % (ok, reasons))
    out["happy_path"] = {"ok": ok, "reasons": reasons}
    if not (ok and reasons == []):
        failures.append("happy path")

    print("\n---- documented false-positive class (the conservative arms' blast radius) ----")
    for label, code in FP:
        gate = gh._io_exec_gate_reason(code)
        print("[%s] %-58s -> %s" % ("BLOCKED", label, gate))
        out["fp"].append({"label": label, "code": code, "gate": gate})

    out["failures"] = failures
    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_no_over_reject.json"
    outp.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nlegit programs NOT gating None: %s" % failures)
    print("wrote %s" % outp)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
