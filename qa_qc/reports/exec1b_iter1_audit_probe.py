"""Auditor EXEC-1B probe: independent gate + harness attack shapes.

CRAFTED payloads only. Docstrings/kw names NOT matched. No real corpus code.
Writes nothing to the repo (temp dirs only, cleaned by harness).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import gemma_dataset_harvester as gh

# (label, full_code, expected_verdict)  expected: "block" | "pass"
CASES = [
    # --- alias routes that RC5 was supposed to close -----------------------
    ("alias __import__", "h = __import__\nh('os')\n", "block"),
    ("alias eval", "e = eval\nprint(e('2**10'))\n", "block"),
    ("alias exec", "x = exec\nx('v=1')\n", "block"),
    ("alias open (w)", "f = open\nf('v.txt','w')\n", "block"),
    ("attr alias", "h = print\ne = h.eval\n", "block"),
    ("dict-map alias", "m = {'eval': print.eval}\n", "block"),
    ("store ctx open", "open = 1\n", "block"),
    ("lambda eval", "g = lambda: eval\n", "block"),
    ("tuple unpack", "a, b = eval, open\n", "block"),
    # --- the referred re.compile judgment --------------------------------
    ("re.compile called", "import re\np = re.compile('a')\n", "block"),
    ("re.compile uncalled", "import re\np = re.compile\n", "block"),
    ("re.match ok", "import re\np = re.match('a', 'abc')\nprint('y')\n", "pass"),
    # --- object-graph / residual classes --------------------------------
    ("getattr dunder", "print(getattr('', 'upper'))\n", "block"),
    ("_getframe", "import sys\nf = sys._getframe()\n", "pass"),  # residual (allowlist)
    ("builtins subscript", "b = __builtins__['eval']\n", "pass"),  # residual, no dunder syntax
    # --- set/dict key named open: NOT a reference ----------------------
    ("dict key 'open'", "d = {'open': 1}\nprint(d['open'])\n", "pass"),
    ("method def eval (uncalled)", "class C:\n    def eval(self):\n        return 1\nprint('ok')\n", "pass"),
    ("param named open (unref)", "def f(open):\n    return 1\nprint(f(2))\n", "pass"),
    # --- dunder / modules ----------------------------------------------
    ("dunder class", "print((1).__class__)\n", "block"),
    ("sys.modules", "import sys\nm = sys.modules['nt']\n", "block"),
    # --- legit programs -------------------------------------------------
    ("happy upper", "s = input()\nprint(s.upper())\n", "pass"),
    ("legit sys+math", "import sys, math\nprint(int(math.sqrt(4)))\n", "pass"),
]

results = []
for label, code, expected in CASES:
    reason = gh._io_exec_gate_reason(code)
    verdict = "block" if reason is not None else "pass"
    ok = verdict == expected
    results.append(
        {"label": label, "expected": expected, "verdict": verdict, "ok": ok, "reason": reason}
    )

print(json.dumps(results, indent=1))
mismatch = [r for r in results if not r["ok"]]
print("MISMATCHES:", len(mismatch))
for r in mismatch:
    print("  ", r["label"], "expected", r["expected"], "got", r["verdict"], r["reason"])
sys.exit(0 if not mismatch else 1)
