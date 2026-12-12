"""EXEC-1B iteration 3 - QAQC evidence: the exact boundary of the conservative
arms (which benign shapes ARE and ARE NOT quarantined).

This is the precision note for the auditor: the RC5 arms match NAME NODES
(Name/Attribute).  A method DEFINITION or a parameter name is an ast.arg /
ast.FunctionDef name (a plain string), NOT a Name node - so the boundary of
the "the match is by NAME" claim is worth pinning down precisely.

Usage: python exec1b_iter3_qa_arm_boundary.py [repo_root]
"""
import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

CASES = [
    ("def f(open): pass", "parameter named open, never referenced in the body"),
    ("def f(open):\n    return open", "parameter named open, referenced in the body"),
    ("class H:\n    def eval(self, t):\n        return t", "method named eval, DEFINED, never referenced"),
    ("class H:\n    def eval(self, t):\n        return t\nprint(H().eval(1))", "method named eval, referenced"),
    ("def f(**kw):\n    return kw\nprint(f(open=1))", "keyword argument named open"),
    ("x = {'open': 1}", "dict KEY named 'open' (a string constant)"),
    ("x = 'open'", "a plain string 'open'"),
    ("import re\np = re.compile", "re.compile UNCALLED (RC5(b))"),
    ("import re\np = re.compile('a')", "re.compile CALLED (RC4(b), pre-existing)"),
    ("import re\nprint(re.match('a', 'abc') is not None)", "re.match (not a forbidden name)"),
    ("print('{}'.format(1))", "str.format (not a forbidden name)"),
]


def main():
    rows = []
    print("=" * 104)
    print("EXEC-1B iter3 QAQC - THE PRECISE BOUNDARY OF THE CONSERVATIVE ARMS")
    print("=" * 104)
    for code, label in CASES:
        gate = gh._io_exec_gate_reason(code)
        rows.append({"code": code, "label": label, "gate": gate})
        print("[%s] %-52s -> %s" % ("BLOCKED" if gate else "ALLOWED", label, gate))
    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_arm_boundary.json"
    outp.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    print("\nwrote %s" % outp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
