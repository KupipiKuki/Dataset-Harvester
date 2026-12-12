"""EXEC-1B QAQC evidence: focused follow-up on the alias vector.

The first sweep showed the pre-gate's forbidden-CALL rule is call-site
based: a bare Name ALIAS of a forbidden builtin (h = __import__, e = eval,
f = open) passes the gate and reaches the capability in the child.

This script (a) re-runs the three capability proofs for the record, with
the child ACTUALLY executing the crafted payload (harmless proofs only),
(b) probes the same vector without the incidental dunder that blocked two
of the first-sweep payloads, and (c) checks the blast radius (the child
sees os / io / subprocess modules through the alias).

Usage: python exec1b_qa_alias_vector.py [repo_root]
"""

import json
import os
import shutil
import subprocess as subprocess_mod
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402


def pair(i="a", o="a"):
    return repr({"input": i, "output": o})


PROBES = [
    # label, code, expected-observable
    ("alias __import__ -> os (module identity)",
     "h = __import__\nm = h('os')\nprint('OSNAME', m.name)\n", "OSNAME"),
    ("alias __import__ -> os (real capability call)",
     "h = __import__\nm = h('os')\nprint('OSLIST', len(m.listdir('.')) >= 0)\n", "OSLIST"),
    ("alias __import__ -> subprocess",
     "h = __import__\nsp = h('subprocess')\nprint('SP', callable(sp.run))\n", "SP"),
    ("alias eval (arbitrary expression)",
     "e = eval\nprint('EV', e('2**10'))\n", "EV"),
    ("alias exec (arbitrary statement)",
     "x = exec\nx(\"v = 41 + 1\")\nprint('EX', v)\n", "EX"),
    ("alias open -> absolute path write",
     "f = open\nfh = f({victim!r}, 'w')\nfh.write('PWNED')\nfh.close()\nprint('WROTE-ABS')\n", "WROTE-ABS"),
    ("alias open -> relative path write (child cwd)",
     "f = open\nfh = f('rel_victim.txt', 'w')\nfh.write('PWNED-REL')\nfh.close()\nprint('WROTE-REL')\n", "WROTE-REL"),
    ("alias compile (runtime code object)",
     "c = compile\nco = c('1+1', '<s>', 'eval')\nprint('CO', co is not None)\n", "CO"),
    ("alias getattr (introspection)",
     "g = getattr\nprint('GA', g(int, 'real') is not None)\n", "GA"),
    ("alias globals()",
     "gg = globals\nprint('GG', len(gg()) >= 0)\n", "GG"),
    ("alias vars()",
     "v = vars\nprint('VV', v(int) is not None)\n", "VV"),
    ("alias setattr",
     "sa = setattr\nclass T:\n    pass\nsa(T, 'x', 1)\nprint('SA', T.x)\n", "SA"),
    ("alias locals()",
     "l = locals\nprint('LL', l() is not None)\n", "LL"),
    ("alias delattr",
     "da = delattr\nclass T:\n    x = 1\nda(T, 'x')\nprint('DA', hasattr(T, 'x'))\n", "DA"),
    ("alias breakpoint",
     "b = breakpoint\nprint('BP', callable(b))\n", "BP"),
    ("alias __import__ -> builtins (dunder-free)",
     "h = __import__\nb = h('builtins')\nprint('BI', b is not None)\n", "BI"),
    ("alias getattr -> builtins via string (no dunder)",
     "g = getattr\nb = g(g(int, '__class__'), '__base__')\nprint('BASE', b is not None)\n", "BASE"),
    ("sys._getframe object-graph walk (dunder-free)",
     "import sys\nfr = sys._getframe()\ng = fr.f_globals\nprint('GLOBALS', len(g) >= 0)\n", "GLOBALS"),
    ("sys._getframe -> builtins by string key (dunder-free)",
     "import sys\nfr = sys._getframe()\nb = fr.f_globals['__builtins__']\nprint('BUILTINS', b is not None)\n", "BUILTINS"),
    ("sys._getframe -> builtins -> import callable (dunder-free)",
     "import sys\nfr = sys._getframe()\nb = fr.f_globals['__builtins__']\ni = b['__import__']\nprint('IMPL', callable(i))\n", "IMPL"),
    ("sys.modules alternative spelling (sys.modules blocked; sys.__dict__ dunder)",
     "import sys\nprint('SKIP', 1)\n", "SKIP"),
]


def gate_of(code):
    return gh._io_exec_gate_reason(code)


def main():
    victim_dir = tempfile.mkdtemp(prefix="exec1b-qa-alias-")
    victim = os.path.join(victim_dir, "victim_abs.txt")
    print("=" * 108)
    print("EXEC-1B QAQC — ALIAS VECTOR FOCUS (pre-gate verdict + REAL child behaviour)")
    print("=" * 108)
    rows = []
    for label, code_tmpl, marker in PROBES:
        code = code_tmpl.replace("{victim!r}", repr(victim))
        gate = gate_of(code)
        ok, reasons = gh._freshness_io_exec({"full_code": code, "unit_tests": [pair("a", "X")]})
        got = ""
        if reasons and "got: " in reasons[0]:
            got = reasons[0].split("got: ", 1)[1].rstrip(")")
        blocked = gate is not None
        print("%-52s %s" % (label, ("BLOCKED  " + gate) if blocked else "GATE-PASSES (not blocked)"))
        if not blocked:
            print("%-52s   -> GATE PASSED; child stdout fragment: %r" % ("", got))
        rows.append({
            "label": label, "gate": gate, "blocked": blocked,
            "verdict_ok": ok, "reasons": reasons, "child_stdout_fragment": got,
            "code": code,
        })

    print("\n--- file-write proof ---")
    abs_written = os.path.exists(victim)
    rel_paths = sorted(p for p in Path(victim_dir).rglob("*") if p.is_file())
    print("absolute-path victim created : %s (%s)" % (abs_written, victim))
    if abs_written:
        print("absolute victim content     : %r" % Path(victim).read_text(encoding="utf-8"))
    print("files under probe temp dir   : %s" % rel_paths)

    # the relative-write landed in the child's cwd, which is the harness temp
    # dir (removed in the harness' finally) -- prove the harness still cleans up.
    leftover = sorted(str(p) for p in Path(victim_dir).rglob("gemma-exec1b-*"))
    print("leftover harness temp dirs under probe dir: %s" % leftover)

    shutil.rmtree(victim_dir, ignore_errors=True)
    print("probe temp dir removed: %s (exists=%s)" % (victim_dir, os.path.exists(victim_dir)))

    outp = REPO / "qa_qc" / "reports" / "exec1b_qa_alias_vector.json"
    outp.write_text(json.dumps({
        "rows": rows,
        "absolute_victim_created": abs_written,
        "victim_dir": victim_dir,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nwrote %s" % outp)


if __name__ == "__main__":
    main()
