"""AUDITOR LEVER-GUARD-1 probe: independent multi-action / knob / dead-modifier
refusal checks with real CLI subprocesses. Crafted config in a throw-away temp
dir; asserts rc 1, single-line bounded message, and NOTHING created (no
state DB, no .lock, no out/, no report). Read-only w.r.t. the repo."""
import json, subprocess, sys, tempfile
from pathlib import Path

MODULE = r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py"


def cfg(tmp: Path):
    p = tmp / "cfg.yaml"
    p.write_text(json.dumps({
        "harvester": {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.1,
            "output_dir": (tmp / "out").as_posix(),
            "state_db": (tmp / "state.db").as_posix(),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
            "license_allowlist": ["mit"],
        },
        "categories": {"caps": {"search_query": "c", "modality": "text"}},
    }), encoding="utf-8")
    return p


CASES = [
    ("TOMB find2 #1 open+defer", ["--open-request", "REQ-2026-12-12-001", "--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b"]),
    ("TOMB find2 #2 open+clear", ["--open-request", "REQ-2026-12-12-001", "--clear-request", "REQ-2026-12-12-002"]),
    ("TOMB find2 #3 list-requests+workers=1 (default val)", ["--list-requests", "--workers", "1"]),
    ("3-action recover+clear+deadletters", ["--recover", "org/x", "--clear-schema-cache", "--list-deadletters"]),
    ("decide-license+decide-split-role", ["--decide-license", "org/x", "--decide-split-role", "org/x", "--decision", "allow", "--decision-split", "train"]),
    ("bare dup + export-check", ["--duplicate-report", "--export-check"]),
    ("revise+kaggle (subsumed)", ["--revise", "--kaggle-config", "k.yaml"]),
    ("dead: list-requests+category", ["--list-requests", "--category", "caps"]),
    ("dead: decide-split-role+category", ["--decide-split-role", "org/x", "--decision", "allow", "--decision-split", "train", "--category", "caps"]),
    ("dead: defer+threshold", ["--defer-source", "org/x", "--defer-note", "n", "--deferred-by", "b", "--duplicate-report", "r.json", "--duplicate-threshold", "0.5"]),
]

ok = True
for name, argv in CASES:
    with tempfile.TemporaryDirectory(prefix="lg1aud_") as td:
        t = Path(td)
        cp = cfg(t)
        before = {p.name for p in t.iterdir()}
        proc = subprocess.run([sys.executable, MODULE, "--config", str(cp)] + argv,
                              capture_output=True, text=True)
        after = {p.name for p in t.iterdir()}
        created = after - before
        tail = [ln for ln in (proc.stderr or "").strip().splitlines() if ln.strip()]
        last = tail[-1] if tail else ""
        one_line = "\n" not in last and "\r" not in last
        bounded = len(last) < 500
        row_ok = proc.returncode == 1 and not created and one_line and bounded and "ValueError" in last
        ok = ok and row_ok
        print(f"{'PASS' if row_ok else 'FAIL'} rc={proc.returncode} created={sorted(created) or 'NONE'}")
        print(f"     {name}")
        print(f"     msg: {last[:240]}")

print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
