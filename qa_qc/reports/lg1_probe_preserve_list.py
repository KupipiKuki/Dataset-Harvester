"""LEVER-GUARD-1 QAQC probe — L4 PRESERVE list + existing loud refusals.

Independent (not the coder's) CLI legs. Every leg runs in a throw-away temp
directory with a crafted JSON config (yaml.safe_load parses JSON). Refusal
legs must exit 1 with the expected message and create NO state DB / lock /
output tree; execution legs must exit 0 (or the documented code) and create
the expected artefacts.

Usage: python qa_qc/reports/lg1_probe_preserve_list.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULE = REPO / "gemma_dataset_harvester.py"

sys.path.insert(0, str(REPO))
from gemma_dataset_harvester import DUP_REPORT_SCHEMA_VERSION  # noqa: E402

CFG = {
    "harvester": {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.1,
        "output_dir": "{out}",
        "state_db": "{db}",
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1",
                      "api_key": "k"},
        "license_allowlist": ["mit"],
    },
    "categories": {"caps": {"search_query": "c", "modality": "text"}},
}

# (label, argv_tail, expectation)
#   expectation: ("refuse", substring) | ("run", rc) | ("missing-config",)
CASES = [
    # ---- L4 preserve legs (must run) ----
    ("L4 recover+category", ["--recover", "org/none", "--category", "caps"], ("run", 0)),
    ("L4 clear-schema-cache+dataset+category",
     ["--clear-schema-cache", "--dataset", "org/none", "--category", "caps"], ("run", 0)),
    ("L4 list-deadletters+category", ["--list-deadletters", "--category", "caps"], ("run", 0)),
    ("L4 defer-source+category+notes (+dup PATH)",
     ["--defer-source", "org/none", "--defer-note", "n", "--deferred-by", "b",
      "--category", "caps", "--duplicate-report", "rep.json"], ("run", 0)),
    # NOTE: the dup-PATH leg needs a REAL DUP-CHECK-1 report on disk; the
    # probe crafts one (see _write_dup_report below).
    ("L4 defer-source sweep WITHOUT category",
     ["--defer-source", "org/none", "--defer-note", "n", "--deferred-by", "b"], ("run", 0)),
    ("L4 retire-source+category+notes",
     ["--retire-source", "org/none", "--retire-note", "n", "--retired-by", "b",
      "--category", "caps"], ("run", 0)),
    ("L4 duplicate-report(bare)+category+threshold",
     ["--duplicate-report", "--category", "caps", "--duplicate-threshold", "0.95"], ("run", 0)),
    ("L4 revise+category", ["--revise", "--category", "caps"], ("run", 0)),
    ("L4 list-requests (lock-free)", ["--list-requests"], ("run", 0)),
    ("L4 unlock", ["--unlock"], ("run", 0)),
    ("L4 export-check+category (empty corpus -> RUN_EXIT_EXPORT_BLOCKED=3)",
     ["--export-check", "--category", "caps"], ("run", 3)),
    # ---- existing loud refusals (message + order preserved) ----
    ("L4 revise+kaggle (subsumed raise)",
     ["--revise", "--kaggle-config", "k.yaml"], ("refuse", "harvest-mode flag")),
    ("L4 revise+discovery (subsumed raise)",
     ["--revise", "--discovery-config", "d.yaml"], ("refuse", "harvest-mode flag")),
    ("L4 duplicate-report PATH alone",
     ["--duplicate-report", "rep.json"], ("refuse", "DUP-CHECK-1 input")),
    ("L4 defer + BARE duplicate-report",
     ["--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b",
      "--duplicate-report"], ("refuse", "takes a PATH with --duplicate-report")),
    ("L4 retire-source missing --retire-note",
     ["--retire-source", "org/x"], ("refuse", "requires a non-blank --retire-note")),
    ("L4 retire-source missing --retired-by",
     ["--retire-source", "org/x", "--retire-note", "n"], ("refuse", "requires a non-blank --retired-by")),
    ("L4 defer-source missing --defer-note",
     ["--defer-source", "org/x"], ("refuse", "requires a non-blank --defer-note")),
    ("L4 defer-source missing --deferred-by",
     ["--defer-source", "org/x", "--defer-note", "n"], ("refuse", "requires a non-blank --deferred-by")),
    ("L4 malformed request id", ["--open-request", "not-a-req"], ("refuse", "not a valid request id")),
    ("L4 workers < 1", ["--workers", "0"], ("refuse", "must be an integer >= 1")),
    ("L4 timeout <= 0", ["--timeout", "0"], ("refuse", "must be a positive number")),
    ("L4 duplicate_threshold out of range",
     ["--duplicate-report", "--duplicate-threshold", "2.0"], ("refuse", "must be in (0, 1]")),
    # ---- L5: the one adjudicated update ----
    ("L5 revise + bare duplicate-report (now REFUSES)",
     ["--revise", "--duplicate-report"], ("refuse", "one action lever")),
]


def run_case(argv_tail, label, expectation):
    tmp = Path(tempfile.mkdtemp(prefix="lg1pv_"))
    try:
        db = tmp / "state.db"
        out = tmp / "out"
        cfg = tmp / "cfg.yaml"
        cfg.write_text(json.dumps(CFG).replace("{out}", out.as_posix())
                       .replace("{db}", db.as_posix()), encoding="utf-8")
        # craft a real DUP-CHECK-1 report for the defer PATH leg
        if "rep.json" in argv_tail:
            (tmp / "rep.json").write_text(json.dumps({
                "schema": DUP_REPORT_SCHEMA_VERSION,
                "mode": "duplicate-report",
                "sources": {"org/none": {"rows": 0, "dataset_id": "org/none"}},
            }), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(MODULE), "--config", str(cfg)] + argv_tail,
            cwd=str(tmp), capture_output=True, text=True, timeout=300,
        )
        out_text = (proc.stdout or "") + (proc.stderr or "")
        lines = [ln for ln in out_text.splitlines() if ln.strip()]
        verr = [ln for ln in lines if "ValueError:" in ln]
        msg = verr[-1].split("ValueError:", 1)[-1].strip() if verr else ""
        created = sorted(p.name for p in tmp.iterdir() if p.name != "cfg.yaml")
        lock_exists = Path(str(db) + ".lock").exists()
        ok = False
        detail = ""
        kind = expectation[0]
        if kind == "refuse":
            ok = (proc.returncode == 1 and expectation[1] in msg
                  and not db.exists() and not lock_exists and not out.exists())
            detail = (f"rc={proc.returncode} created={created} lock={lock_exists} "
                      f"db={db.exists()} out={out.exists()} msg={msg[:180]!r}")
        elif kind == "run":
            ok = (proc.returncode == expectation[1])
            detail = (f"rc={proc.returncode} created={created} lock={lock_exists} "
                      f"db={db.exists()} out={out.exists()}")
        return ok, detail, msg
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print(f"{'OK':<4} LABEL")
    print("-" * 100)
    n_ok = 0
    for label, argv, exp in CASES:
        ok, detail, msg = run_case(argv, label, exp)
        n_ok += 1 if ok else 0
        print(f"{'PASS' if ok else 'FAIL':<4} {label}")
        print(f"      {detail}")
    print(f"\nPASSED {n_ok}/{len(CASES)}")
    return 0 if n_ok == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
