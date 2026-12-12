"""EXEC-1B iteration 3 - QAQC evidence: regression direction check + the
remaining documented-class residual capability.

(1) DIRECTION CHECK: over the whole iteration-2 recorded payload corpus
    (62 payloads) prove that NO payload that was BLOCKED at iteration 2
    became unblocked at iteration 3 (RC5 may only ADD rejections).  The
    three payloads whose REASON string changed are listed separately:
    blocked-before -> blocked-after with a different arm is a reason-priority
    shift, not a regression.

(2) RESIDUAL CAPABILITY PROOF: the one shape that still gate-passes and
    reaches a forbidden builtin is the __builtins__ dict-subscript name
    recovery.  It is a PRE-EXISTING class (identical at iteration 2) and it
    is named in the authoritative enumeration (the gate docstring's
    "__builtins__-style dict subscripts" parenthetical / the top block's
    "runtime-built names deferring the check to exec-time").  QAQC proves
    the capability end-to-end with a CRAFTED payload (harmless: 2**10) so
    the flag recorded for the auditor is factually grounded.

Usage: python exec1b_iter3_qa_direction_and_residual.py [repo_root]
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve() if len(sys.argv[1:]) else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

ITER2 = [REPO / "qa_qc" / "reports" / "exec1b_qa_security_probes.json",
         REPO / "qa_qc" / "reports" / "exec1b_qa_alias_vector.json"]


def pair(i="a", o="a"):
    return repr({"input": i, "output": o})


def main():
    recorded = []
    for path in ITER2:
        data = json.loads(path.read_text(encoding="utf-8"))
        for rec in (data.get("probes") or data.get("rows")):
            recorded.append((rec["label"], rec["code"], rec.get("gate")))

    regressions = []       # blocked at iter-2, unblocked at iter-3
    reason_shifts = []     # blocked at iter-2, blocked at iter-3, different reason
    newly = []
    for label, code, g2 in recorded:
        g3 = gh._io_exec_gate_reason(code)
        if g2 is not None and g3 is None:
            regressions.append((label, g2, g3))
        elif g2 is not None and g3 != g2:
            reason_shifts.append((label, g2, g3))
        elif g2 is None and g3 is not None:
            newly.append((label, g3))

    print("=" * 104)
    print("EXEC-1B iter3 QAQC - REGRESSION DIRECTION CHECK over the iteration-2 corpus")
    print("=" * 104)
    print("payloads replayed                       : %d" % len(recorded))
    print("NEWLY blocked by RC5 (the intended class): %d" % len(newly))
    print("blocked -> UNBLOCKED (a REGRESSION)      : %d %s"
          % (len(regressions), [r[0] for r in regressions]))
    print("blocked -> blocked, reason string SHIFTED: %d" % len(reason_shifts))
    for label, a, b in reason_shifts:
        print("   %-46s" % label[:46])
        print("      iter-2: %s" % a)
        print("      iter-3: %s" % b)

    print("\n" + "=" * 104)
    print("RESIDUAL CLASS PROOF: __builtins__ dict-subscript name recovery (crafted, harmless)")
    print("=" * 104)
    payload = "print('EV', __builtins__['eval']('2**10'))\n"
    print("payload          : %r" % payload)
    print("gate verdict     : %r" % gh._io_exec_gate_reason(payload))
    ok, reasons = gh._freshness_io_exec({"full_code": payload, "unit_tests": [pair("a", "EV 1024")]})
    print("harness verdict  : ok=%s reasons=%s" % (ok, reasons))

    # the same payload against the ITERATION-2 gate (arms excised) - it behaved
    # identically there, i.e. the residual is PRE-EXISTING, not introduced by RC5
    import importlib.util
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    lines = src.splitlines(keepends=True)
    idx = [i for i, ln in enumerate(lines) if ln.rstrip("\n") == "            if node.id in _IO_EXEC_FORBIDDEN_CALLS:"]
    assert len(idx) == 1
    i = idx[0]
    m2 = "".join(lines[:i] + lines[i + 12:])
    idx2 = [i for i, ln in enumerate(m2.splitlines(keepends=True))
            if ln.rstrip("\n") == "            if node.attr in _IO_EXEC_FORBIDDEN_CALLS:"]
    assert len(idx2) == 1
    j = idx2[0]
    m2lines = m2.splitlines(keepends=True)
    m2 = "".join(m2lines[:j] + m2lines[j + 9:])
    tmp = Path(tempfile.mkdtemp(prefix="exec1b-iter3-gate2-"))
    dst = tmp / "gemma_dataset_harvester.py"
    dst.write_text(m2, encoding="utf-8", newline="\n")
    spec = importlib.util.spec_from_file_location("gemma_dataset_harvester_iter2", dst)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    print("iteration-2 gate verdict (arms excised): %r" % mod._io_exec_gate_reason(payload))
    ok2, reasons2 = mod._freshness_io_exec({"full_code": payload, "unit_tests": [pair("a", "EV 1024")]})
    print("iteration-2 harness verdict             : ok=%s reasons=%s" % (ok2, reasons2))
    shutil.rmtree(tmp, ignore_errors=True)

    out = {"regressions": regressions, "reason_shifts": reason_shifts,
           "newly_blocked": newly,
           "residual_payload": payload,
           "iter3_gate": gh._io_exec_gate_reason(payload),
           "iter3_verdict": [ok, reasons],
           "iter2_gate": mod._io_exec_gate_reason(payload) if False else None}
    outp = REPO / "qa_qc" / "reports" / "exec1b_iter3_qa_direction.json"
    outp.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print("\nwrote %s" % outp)
    print("\nREGRESSIONS (blocked -> unblocked): %d" % len(regressions))
    return 1 if regressions else 0


if __name__ == "__main__":
    sys.exit(main())
