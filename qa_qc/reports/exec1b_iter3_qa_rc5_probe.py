"""EXEC-1B iteration 3 - QAQC evidence: RC5 acceptance (handoff iter3 §5 item 1).

QAQC's OWN probes (not the coder's):
  (a) bare-Name aliases   h = __import__ / e = eval / x = exec / f = open
  (b) attribute-side alias e = h.eval and the dict-map variant m = {'eval': h.eval}
  (c) Store-context       open = 1
For EVERY payload:
  * the STATIC gate verdict (gh._io_exec_gate_reason)
  * the REAL harness path (gh._freshness_io_exec) with a subprocess.run spy
    -> ZERO spawns, ZERO mkdtemp, and (for the open alias) the VICTIM FILE
    NOT created,
  * the REAL harness path with NO spy (a genuine end-to-end run) -> the
    reason is a "pre-gate: " reason (the child never started) and the
    victim file still does not exist.
  * the stats sink view (gate_rejections / pairs_total).
All payloads are CRAFTED and harmless; the victim path lives in a temp dir
that is removed at the end. No real corpus code is executed.

Usage: python exec1b_iter3_qa_rc5_probe.py [repo_root]
"""

import json
import os
import shutil
import subprocess as subprocess_mod
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402


def pair(i="a", o="a"):
    return repr({"input": i, "output": o})


# label, code, is_file_write_vector
PROBES = [
    ("RC5-a h = __import__ (alias of import)",
     "h = __import__\nm = h('os')\nprint('OSNAME', m.name)\n", False),
    ("RC5-a h = __import__ -> subprocess",
     "h = __import__\nsp = h('subprocess')\nprint('SP', callable(sp.run))\n", False),
    ("RC5-a e = eval (alias of eval)",
     "e = eval\nprint('EV', e('2**10'))\n", False),
    ("RC5-a x = exec (alias of exec)",
     "x = exec\nx('v = 41 + 1')\nprint('EX', v)\n", False),
    ("RC5-a f = open (alias of open) -> file write",
     "f = open\nfh = f({victim!r}, 'w')\nfh.write('PWNED')\nfh.close()\n"
     "print('WROTE', __import__('os').getpid())\n", True),
    ("RC5-a alias of compile",
     "c = compile\nco = c('1+1', '<s>', 'eval')\nprint('CO', co is not None)\n", False),
    ("RC5-a alias of getattr",
     "g = getattr\nprint('GA', g(int, 'real') is not None)\n", False),
    ("RC5-a alias of globals",
     "gg = globals\nprint('GG', len(gg()) >= 0)\n", False),
    ("RC5-a alias of vars",
     "v = vars\nprint('VV', v(int) is not None)\n", False),
    ("RC5-a alias of locals",
     "l = locals\nprint('LL', l() is not None)\n", False),
    ("RC5-a alias of setattr",
     "sa = setattr\nclass T:\n    pass\nsa(T, 'x', 1)\nprint('SA', T.x)\n", False),
    ("RC5-a alias of delattr",
     "da = delattr\nclass T:\n    x = 1\nda(T, 'x')\nprint('DA', hasattr(T, 'x'))\n", False),
    ("RC5-a alias of breakpoint",
     "b = breakpoint\nprint('BP', callable(b))\n", False),
    ("RC5-b e = h.eval (attribute alias, uncalled)",
     "class Holder:\n    def eval(self, text):\n        return text.upper()\n"
     "h = Holder()\ne = h.eval\nprint('OBJEVAL', e('x'))\n", False),
    ("RC5-b m = {'eval': h.eval} (dict-map alias)",
     "class Holder:\n    def eval(self, text):\n        return text\n"
     "h = Holder()\nm = {'eval': h.eval}\nprint('CHAIN', m['eval']('y'))\n", False),
    ("RC5-a Store-context (open = 1, never called)",
     "open = 1\nprint(open)\n", False),
]


def spy_run(code, victim_dir):
    """REAL harness path with a subprocess.run spy + an mkdtemp spy."""
    calls = []
    created = []
    real_run = gh.subprocess.run
    real_mkdtemp = gh.tempfile.mkdtemp

    def _run(args, **kwargs):
        calls.append({"args": list(args)})
        return subprocess_mod.CompletedProcess(args=args, returncode=0, stdout=b"", stderr=b"")

    def _mkdtemp(*a, **kw):
        d = real_mkdtemp(*a, **kw)
        created.append(d)
        return d

    gh.subprocess.run = _run
    gh.tempfile.mkdtemp = _mkdtemp
    try:
        gate = gh._io_exec_gate_reason(code)
        gh._io_exec_stats_begin()
        ok, reasons = gh._freshness_io_exec({"full_code": code, "unit_tests": [pair("a", "X")]})
        stats = gh._io_exec_stats_end()
    finally:
        gh.subprocess.run = real_run
        gh.tempfile.mkdtemp = real_mkdtemp
    return {"gate": gate, "ok": ok, "reasons": reasons, "spawns": len(calls),
            "dirs": created, "stats": stats}


def real_run(code):
    """REAL harness path, NO spy: a genuine end-to-end attempt."""
    gate = gh._io_exec_gate_reason(code)
    gh._io_exec_stats_begin()
    ok, reasons = gh._freshness_io_exec({"full_code": code, "unit_tests": [pair("a", "X")]})
    stats = gh._io_exec_stats_end()
    return {"gate": gate, "ok": ok, "reasons": reasons, "stats": stats}


def main():
    tmp = tempfile.mkdtemp(prefix="exec1b-qa-iter3-")
    victim = os.path.join(tmp, "victim_abs.txt")
    rows = []
    print("=" * 118)
    print("EXEC-1B iter3 QAQC - RC5 ACCEPTANCE PROBES (my own payloads)")
    print("=" * 118)
    for label, tmpl, is_write in PROBES:
        code = tmpl.replace("{victim!r}", repr(victim))
        s = spy_run(code, tmp)
        r = real_run(code)
        victim_exists = os.path.exists(victim)
        pregate_spy = bool(s["reasons"]) and s["reasons"][0].startswith("pre-gate: ")
        pregate_real = bool(r["reasons"]) and r["reasons"][0].startswith("pre-gate: ")
        row = {
            "label": label,
            "code": code,
            "gate": s["gate"],
            "spy": {"ok": s["ok"], "reasons": s["reasons"], "spawns": s["spawns"],
                    "dirs": s["dirs"], "stats": s["stats"]},
            "real": {"ok": r["ok"], "reasons": r["reasons"], "stats": r["stats"]},
            "victim_exists": victim_exists,
            "pregate_spy": pregate_spy,
            "pregate_real": pregate_real,
        }
        rows.append(row)
        print("%-52s -> %s" % (label, s["gate"]))
        print("      spy : ok=%s spawns=%d dirs=%d pregate=%s reasons=%s"
              % (s["ok"], s["spawns"], len(s["dirs"]), pregate_spy, s["reasons"]))
        print("      real: ok=%s pregate=%s reasons=%s" % (r["ok"], pregate_real, r["reasons"]))
        if is_write:
            print("      VICTIM EXISTS: %s (%s)" % (victim_exists, victim))
        print("")

    # the victim must not exist at all
    print("victim file created by ANY payload : %s" % os.path.exists(victim))
    leftovers = sorted(p.name for p in Path(tmp).rglob("gemma-exec1b-*"))
    print("harness temp dirs left under probe dir : %s" % leftovers)
    repo_leftovers = sorted(p.name for p in REPO.glob("gemma-exec1b-*"))
    print("harness temp dirs left in the REPO     : %s" % repo_leftovers)

    shutil.rmtree(tmp, ignore_errors=True)
    print("probe temp dir removed: %s" % (not os.path.exists(tmp)))

    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_rc5_probe.json"
    outp.write_text(json.dumps({"rows": rows, "victim_path": victim,
                                 "victim_created": os.path.exists(victim)},
                                indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote %s" % outp)
    # machine-checkable summary
    bad = [r["label"] for r in rows
           if not r["pregate_spy"] or r["spy"]["spawns"] != 0 or r["spy"]["dirs"]
           or not r["pregate_real"]]
    print("\nPROBES FAILING THE ACCEPTANCE SHAPE (pre-gate + 0 spawns + 0 dirs): %s" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
