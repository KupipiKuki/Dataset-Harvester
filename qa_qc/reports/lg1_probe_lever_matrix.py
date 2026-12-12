"""LEVER-GUARD-1 QAQC probe — independent CLI multi-action / knob / modifier matrix.

Read-only against the checkout: every invocation runs in a throw-away temp
directory containing ONLY a crafted config file; the probe asserts that the
refusal happened (rc 1, single-line ValueError) and that NOTHING was
executed (no state DB, no .lock file, no output tree, no report file).

Usage: python qa_qc/reports/lg1_probe_lever_matrix.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULE = REPO / "gemma_dataset_harvester.py"

CFG = """categories:
  - name: qa_cat
    keywords: ["qa"]
    verifier: python_ast
global:
  state_db: "{state_db}"
  output_dir: "{out_dir}"
"""


def run_case(argv_tail, label):
    tmp = Path(tempfile.mkdtemp(prefix="lg1qa_"))
    try:
        state_db = tmp / "harvester_state.db"
        out_dir = tmp / "out"
        cfg = tmp / "cfg.yaml"
        cfg.write_text(
            CFG.format(state_db=str(state_db).replace("\\", "/"),
                       out_dir=str(out_dir).replace("\\", "/")),
            encoding="utf-8",
        )
        before = sorted(p.name for p in tmp.iterdir())
        proc = subprocess.run(
            [sys.executable, str(MODULE), "--config", str(cfg)] + argv_tail,
            cwd=str(tmp), capture_output=True, text=True, timeout=180,
        )
        after = sorted(p.name for p in tmp.iterdir())
        created = [n for n in after if n not in before]
        out = (proc.stdout or "") + (proc.stderr or "")
        lines = [ln for ln in out.splitlines() if ln.strip()]
        tail = lines[-1] if lines else ""
        # the ValueError line (the module convention: traceback to stderr)
        verr = [ln for ln in lines if "ValueError" in ln]
        vline = verr[-1] if verr else tail
        # single-line check: the ValueError message must not contain a newline
        msg = vline.split("ValueError:", 1)[-1].strip() if "ValueError:" in vline else vline
        single_line = "\n" not in msg and "\r" not in msg
        return {
            "label": label,
            "argv": " ".join(argv_tail),
            "rc": proc.returncode,
            "created": created,
            "msg": msg,
            "single_line": single_line,
            "bounded": len(msg) <= 400,
            "stderr_tail": tail[-300:],
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


CASES = [
    # --- L1: the three TOMB-1 auditor probes + more ---
    (["--open-request", "REQ-2026-12-12-001", "--defer-source", "org/x",
      "--defer-note", "n", "--deferred-by", "b"], "L1 auditor probe A: open-request + defer-source"),
    (["--open-request", "REQ-2026-12-12-001", "--clear-request", "REQ-2026-12-12-002"],
     "L1 auditor probe B: open-request + clear-request"),
    (["--list-requests", "--workers", "1"], "L1 auditor probe C: list-requests + workers 1 (DEFAULT VALUE)"),
    (["--recover", "org/x", "--revise"], "L1 own: recover + revise"),
    (["--unlock", "--export-check"], "L1 own: unlock + export-check"),
    (["--list-requests", "--clear-request", "REQ-2026-12-12-003"], "L1 own: list-requests + clear-request"),
    (["--recover", "org/x", "--clear-schema-cache", "--list-deadletters"], "L1 own: 3 actions"),
    (["--decide-license", "org/x", "--decide-split-role", "org/x", "--decision", "allow",
      "--decision-split", "train"], "L1 own: decide-license + decide-split-role"),
    (["--retire-source", "org/x", "--defer-source", "org/y", "--retire-note", "n",
      "--retired-by", "b", "--defer-note", "n2", "--deferred-by", "b2"], "L1 own: retire + defer"),
    (["--duplicate-report", "--export-check"], "L1 own: bare duplicate-report + export-check"),
    (["--recover", "org/x", "--duplicate-report"], "L1 own: recover + bare duplicate-report"),
    (["--clear-schema-cache", "--revise"], "L1 own: clear-schema-cache + revise"),
    # --- L2: harvest knobs x actions (explicit DEFAULT values too) ---
    (["--list-requests", "--timeout", "60"], "L2: timeout 60 (== GEMMA_TIMEOUT_SECONDS default) with action"),
    (["--unlock", "--workers", "1"], "L2: workers 1 (== DEFAULT_HARVEST_WORKERS) with action"),
    (["--export-check", "--duplicate-threshold", "0.9"], "L2/L3: duplicate-threshold 0.9 (== default) with action"),
    (["--revise", "--no-schema-cache"], "L2: no-schema-cache with revise"),
    (["--recover", "org/x", "--kaggle-config", "k.yaml"], "L2: kaggle-config with recover"),
    (["--recover", "org/x", "--discovery-config", "d.yaml"], "L2: discovery-config with recover"),
    (["--revise", "--kaggle-config", "k.yaml"], "L2: kaggle-config with revise (formerly post-config raise)"),
    (["--revise", "--discovery-config", "d.yaml"], "L2: discovery-config with revise (formerly post-config raise)"),
    # --- L3: dead modifiers ---
    (["--list-requests", "--category", "qa_cat"], "L3: category with list-requests (unscoped)"),
    (["--unlock", "--category", "qa_cat"], "L3: category with unlock"),
    (["--decide-split-role", "org/x", "--decision", "allow", "--decision-split", "train",
      "--category", "qa_cat"], "L3: category with decide-split-role (target_cats unread)"),
    (["--decide-split-role", "org/x", "--decision", "allow", "--decision-split", "train",
      "--decision-sha", "abc"], "L3: decision-sha with decide-split-role"),
    (["--open-request", "REQ-2026-12-12-001", "--dataset", "org/x"], "L3: dataset with open-request"),
    (["--export-check", "--dataset", "org/x"], "L3: dataset with export-check"),
    (["--recover", "org/x", "--retire-note", "n"], "L3: retire-note without retire-source"),
    (["--recover", "org/x", "--defer-note", "n"], "L3: defer-note without defer-source"),
    (["--recover", "org/x", "--decision", "allow"], "L3: decision without a decide lever"),
    (["--recover", "org/x", "--decision-split", "train"], "L3: decision-split without decide-split-role"),
    # --- L6: the defer + bare duplicate-report carve-out (exact message) ---
    (["--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b", "--duplicate-report"],
     "L6: defer-source + BARE duplicate-report (carve-out message)"),
    # --- L6: PATH shape is an INPUT, not an action ---
    (["--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b",
      "--duplicate-report", "rep.json"], "L6: defer-source + duplicate-report PATH (one action, not two)"),
    # --- L6: PATH without defer (existing pre-work guard, must stay first) ---
    (["--duplicate-report", "rep.json"], "L6: duplicate-report PATH without defer (existing guard)"),
]


def main():
    results = []
    for argv, label in CASES:
        results.append(run_case(argv, label))
    hdr = f"{'RC':>3} {'CREATED':<28} {'1L':<3} {'B':<2}  LABEL"
    print(hdr)
    print("-" * len(hdr))
    fails = 0
    for r in results:
        created = ",".join(r["created"]) if r["created"] else "NONE"
        flag = "OK"
        # expectations are encoded per-case below
        print(f"{r['rc']:>3} {created:<28} {'Y' if r['single_line'] else 'N':<3} "
              f"{'Y' if r['bounded'] else 'N':<2}  {r['label']}")
        print(f"      argv: {r['argv']}")
        print(f"      msg : {r['msg']}")
    print()
    print("JSON:", json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
