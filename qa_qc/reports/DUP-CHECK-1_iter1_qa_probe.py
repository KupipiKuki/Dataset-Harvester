"""QAQC independent probe for DUP-CHECK-1 iteration 1.

Deliberately DIFFERENT from the coder's fixture/probe: a three-category
tree (m/n/q) with a full-record twin across categories, a 5-row target
group, a 3-row header group, a near pair ABOVE the default threshold
(reference-derived estimate 0.90625) and one BELOW every threshold used
(0.421875), plus skipped lines, an empty view, two absent views, staging
+ quarantine + revised files and a pre-populated state DB.

Every expected number below was derived BY HAND from the row table in
this docstring BEFORE running the report; the near estimates come from
qa_qc/near_dup_measure.py (the reference), not from the harvester.

Row table (global scan order R0..R8):
  m/train L1 R0 (srcA,s1,X ,H1)   m/eval L1 R4 (srcA,s1,X ,H5)
  m/train L2 R1 (srcA,s1,X ,H2)   m/eval L2 R5 (srcB,s2,Y2,H6)
  m/train L3 R2 (srcB,s1,X ,H4)   m/eval L3 R6 (srcC,s1,Z ,HZ)
  m/train L4 R3 (srcB,s2,Y ,H1)   n/train L1 R7 (srcA,s1,X ,H1) == R0 twin
  m/train L5 torn line (MALFORMED_JSONL)   n/train L2 R8 (srcC,s1,W,HW)
  m/train L6 "[1, 2, 3]" (NON_OBJECT_RECORD)   n/eval empty; q/* absent

Hand-derived expectations (X = shared target code; H1 group = {R0,R3,R7};
Y/Y2 near estimate 0.90625; every X pair is exact-code => estimate 1.0):
  totals rows=9 sources=3 categories=3
  scan views_read=4 absent=2 empty=1 skipped=2 {MALFORMED_JSONL:1,
    NON_OBJECT_RECORD:1}
  exact_record: groups=1 pairs=1 rwd=2 split {1,0,0,0}; cross-cat 1
  target:      groups=1 pairs=10 rwd=5 split {3,3,3,1}; m {6,{1,2,2,1},4};
               n 0; cross-cat 4
  header:      groups=1 pairs=3 rwd=3 split {1,0,2,0}; m {1,{0,0,1,0},2};
               n 0; cross-cat 2
  near:        groups=2 pairs=11 rwd=7 split {3,4,3,1}; m {7,{1,3,2,1},6};
               n 0; cross-cat 4
  srcA: rows 4 rwd {2,4,2,4} internal {1,6,1,6} cross {0,4,2,4} unique 0
  srcB: rows 3 rwd {0,1,1,3} internal {0,0,0,1} cross {0,4,2,4} unique 0
  srcC: rows 2 rwd {0,0,0,0} internal {0,0,0,0} cross {0,0,0,0} unique 2
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

SPLITS = ("same_source_same_split", "same_source_cross_split",
          "cross_source_same_split", "cross_source_cross_split")
FAILS = []


def check(name, actual, expected):
    if actual != expected:
        FAILS.append(f"{name}: expected {expected!r}, got {actual!r}")


def split_t(d):
    return {k: d[k] for k in SPLITS}


# ---- reference-derived near estimates (qa_qc/near_dup_measure.py) ------
_spec = importlib.util.spec_from_file_location(
    "near_dup_measure", REPO / "qa_qc" / "near_dup_measure.py")
ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ref)

Y = "def solve(items):\n" + "".join(
    f"    buf_{i} = items[{i}] * {i} - {i}\n" for i in range(1, 41))
Y2 = Y.replace("def solve(items):\n", "def solve(values):\n", 1).replace(
    "    buf_1 = items[1] * 1 - 1\n    buf_2 = items[2] * 2 - 2\n"
    "    buf_3 = items[3] * 3 - 3\n",
    "    buf_1 = values[1] * 1 - 1\n    buf_2 = values[2] * 2 - 2\n"
    "    buf_3 = values[3] * 3 - 3\n", 1)
YLO = "def solve(items):\n" + "".join(
    (f"    alt_{i} = items[{i}] + {i}\n" if i % 2
     else f"    buf_{i} = items[{i}] * {i} - {i}\n") for i in range(1, 41))
sig_y, sig_y2, sig_ylo = (ref.signature(c) for c in (Y, Y2, YLO))
jac = lambda a, b: sum(1 for x, z in zip(a, b) if x == z) / len(a)  # noqa: E731
check("ref estimate Y/Y2", jac(sig_y, sig_y2), 0.90625)
check("ref estimate Y/YLO", jac(sig_y, sig_ylo), 0.421875)
check("ref LSH finds Y/Y2",
      any(sig_y[k * 4:(k + 1) * 4] == sig_y2[k * 4:(k + 1) * 4]
          for k in range(16)), True)

X = "class Alpha:\n    n = 1\n\n    def go(self, v):\n        return v + 1\n" * 3
Z = "def zeta():\n    return 7\n" * 2
W = "def omega(a, b):\n    return a * b - a\n" * 2


def rec(src, code, header):
    return {"domain": "d", "header": header, "full_code": code,
            "unit_tests": [], "source_dataset": src, "sha": "s1",
            "harvested_at": "2026-01-01T00:00:00+00:00"}


def write_view(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for ln in lines:
            fh.write((ln if isinstance(ln, str)
                      else json.dumps(ln, ensure_ascii=False)) + "\n")


def build(base: Path):
    out = base / "out"
    cfg = base / "cfg.yaml"
    cat_block = "".join(
        f'  {c}:\n    search_query: "{c}"\n    modality: "text"\n'
        for c in ("m", "n", "q"))
    cfg.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{(base / "out").as_posix()}"\n'
        f'  state_db: "{(base / "state.db").as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        f"categories:\n{cat_block}", encoding="utf-8")
    write_view(out / "m" / "train.jsonl", [
        rec("srcA", X, "H1"), rec("srcA", X, "H2"), rec("srcB", X, "H4"),
        rec("srcB", Y, "H1"), "not json at all", "[1, 2, 3]"])
    write_view(out / "m" / "eval.jsonl", [
        rec("srcA", X, "H5"), rec("srcB", Y2, "H6"), rec("srcC", Z, "HZ")])
    write_view(out / "n" / "train.jsonl", [
        rec("srcA", X, "H1"), rec("srcC", W, "HW")])
    write_view(out / "n" / "eval.jsonl", [])  # empty readable view
    # q/* intentionally absent
    # read-only surfaces that must survive untouched
    (out / "m" / "staging").mkdir(parents=True, exist_ok=True)
    (out / "m" / "staging" / "srcA@s1.jsonl").write_text(
        '{"full_code": "x"}\n', encoding="utf-8")
    (out / "m" / "quarantine.jsonl").write_text('{"full_code": "y"}\n',
                                                encoding="utf-8")
    (out / "m" / "revised.jsonl").write_text("", encoding="utf-8")
    state = gh.HarvesterStateDB(str(base / "state.db"))
    state.record_result("srcA", "m", "downloads", "s1", "2026-01-01",
                        "HARVESTED", records_saved=1)
    state.close()
    return cfg, out


def digest(root: Path):
    d = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            d[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return d


def main():
    base = Path(tempfile.mkdtemp(prefix="dupcheck1-qaqc-"))
    try:
        cfg, out = build(base)
        before = digest(out)
        db_before = (base / "state.db").read_bytes()
        lock_path = base / "state.db.lock"

        # ---- 8. held lock -> RUN_EXIT_LOCKED, no report -----------------
        lock_path.write_text(json.dumps({"pid": 9999, "mode": "harvest"}),
                             encoding="utf-8")
        lock_bytes = lock_path.read_bytes()
        rc = gh.run(["--config", str(cfg), "--duplicate-report"])
        check("lock rc", rc, gh.RUN_EXIT_LOCKED)
        check("lock: no report", (out / "duplicate_report.json").exists(), False)
        check("lock: holder untouched", lock_path.read_bytes(), lock_bytes)
        lock_path.unlink()

        # ---- 1. success run ---------------------------------------------
        rc = gh.run(["--config", str(cfg), "--duplicate-report"])
        check("rc", rc, 0)
        check("lock released", lock_path.exists(), False)
        rp = out / "duplicate_report.json"
        check("report exists", rp.exists(), True)
        check("no .tmp survives", (out / "duplicate_report.json.tmp").exists(),
              False)
        rep = json.loads(rp.read_text(encoding="utf-8"))

        # ---- metadata / scan --------------------------------------------
        check("mode", rep["mode"], "duplicate-report")
        check("schema", rep["schema"], 1)
        check("harvester_version", rep["harvester_version"],
              gh.HARVESTER_VERSION)
        check("threshold", rep["threshold"], 0.9)
        check("scope", rep["scope"],
              {"requested_category": None, "categories": ["m", "n", "q"]})
        s = rep["scan"]
        check("scan.rows", s["rows"], 9)
        check("scan.views_read", s["views_read"], 4)
        check("scan.absent_views", s["absent_views"], 2)
        check("scan.empty_views", s["empty_views"], 1)
        check("scan.skipped_lines", s["skipped_lines"], 2)
        check("scan.skipped_reasons", s["skipped_reasons"],
              {"MALFORMED_JSONL": 1, "NON_OBJECT_RECORD": 1})
        check("totals", {k: rep["totals"][k] for k in ("rows", "sources",
                                                       "categories")},
              {"rows": 9, "sources": 3, "categories": 3})

        # ---- near honesty block -----------------------------------------
        n = s["near"]
        check("near.estimated", n["estimated"], True)
        check("near.params", (n["hashes"], n["bands"], n["rows_per_band"],
                              n["shingle_tokens"], n["bucket_cap"],
                              n["candidate_cap"]), (64, 16, 4, 4, 60,
                                                    gh.NEAR_CANDIDATE_PAIR_CAP))
        check("near.candidate_pairs", n["candidate_pairs"], 11)
        check("near.verified_pairs", n["verified_pairs"], 11)
        check("near.buckets_skipped", n["buckets_skipped_over_cap"], 0)
        check("near.truncated", n["candidates_truncated"], False)
        check("near note", "lower bound" in n["note"], True)

        # ---- per-class totals (hand-derived) -----------------------------
        t = rep["totals"]["classes"]
        check("exact_record totals", (t["exact_record"]["groups"],
                                      t["exact_record"]["pairs"],
                                      t["exact_record"]["rows_with_duplicates"],
                                      split_t(t["exact_record"]["pair_split"])),
              (1, 1, 2, {"same_source_same_split": 1,
                         "same_source_cross_split": 0,
                         "cross_source_same_split": 0,
                         "cross_source_cross_split": 0}))
        check("target totals", (t["target"]["groups"], t["target"]["pairs"],
                                t["target"]["rows_with_duplicates"],
                                split_t(t["target"]["pair_split"])),
              (1, 10, 5, {"same_source_same_split": 3,
                          "same_source_cross_split": 3,
                          "cross_source_same_split": 3,
                          "cross_source_cross_split": 1}))
        check("header totals", (t["header"]["groups"], t["header"]["pairs"],
                                t["header"]["rows_with_duplicates"],
                                split_t(t["header"]["pair_split"])),
              (1, 3, 3, {"same_source_same_split": 1,
                         "same_source_cross_split": 0,
                         "cross_source_same_split": 2,
                         "cross_source_cross_split": 0}))
        check("near totals", (t["near"]["groups"], t["near"]["pairs"],
                              t["near"]["rows_with_duplicates"],
                              split_t(t["near"]["pair_split"])),
              (2, 11, 7, {"same_source_same_split": 3,
                          "same_source_cross_split": 4,
                          "cross_source_same_split": 3,
                          "cross_source_cross_split": 1}))
        check("exact examples digest present",
              all(len(e["key_digest"]) == 32 for e in t["exact_record"]["examples"]),
              True)

        # ---- per-category blocks -----------------------------------------
        cats = rep["categories"]
        check("categories listed", sorted(cats), ["m", "n", "q"])
        m, nm = cats["m"], cats["n"]
        check("m rows/train/eval", (m["rows"], m["train"], m["eval"]), (7, 4, 3))
        check("n rows/train/eval", (nm["rows"], nm["train"], nm["eval"]),
              (2, 2, 0))
        check("q rows", cats["q"]["rows"], 0)
        check("m target block", (m["classes"]["target"]["pairs"],
                                 m["classes"]["target"]["rows_with_duplicates"],
                                 split_t(m["classes"]["target"]["pair_split"])),
              (6, 4, {"same_source_same_split": 1,
                      "same_source_cross_split": 2,
                      "cross_source_same_split": 2,
                      "cross_source_cross_split": 1}))
        check("m header block", (m["classes"]["header"]["pairs"],
                                 m["classes"]["header"]["rows_with_duplicates"],
                                 split_t(m["classes"]["header"]["pair_split"])),
              (1, 2, {"same_source_same_split": 0,
                      "same_source_cross_split": 0,
                      "cross_source_same_split": 1,
                      "cross_source_cross_split": 0}))
        check("m near block", (m["classes"]["near"]["pairs"],
                               m["classes"]["near"]["rows_with_duplicates"],
                               split_t(m["classes"]["near"]["pair_split"])),
              (7, 6, {"same_source_same_split": 1,
                      "same_source_cross_split": 3,
                      "cross_source_same_split": 2,
                      "cross_source_cross_split": 1}))
        check("m exact block zero", (m["classes"]["exact_record"]["pairs"],
                                     m["classes"]["exact_record"]["rows_with_duplicates"]),
              (0, 0))
        check("n all-zero", all(nm["classes"][c]["pairs"] == 0
                                for c in gh.DUP_CLASSES), True)

        # ---- cross-category ----------------------------------------------
        cc = rep["cross_category"]
        check("cc.available", cc["available"], True)
        check("cc.pairs", cc["pairs"], {"exact_record": 1, "target": 4,
                                        "header": 2, "near": 4})

        # ---- per-source (pair vs row counts) ------------------------------
        srcs = rep["sources"]
        zs = lambda cls: {c: 0 for c in gh.DUP_CLASSES}  # noqa: E731
        check("srcA rows/train/eval",
              (srcs["srcA"]["rows"], srcs["srcA"]["train"], srcs["srcA"]["eval"]),
              (4, 3, 1))
        check("srcA rwd", srcs["srcA"]["rows_with_duplicates"],
              {"exact_record": 2, "target": 4, "header": 2, "near": 4})
        check("srcA internal", srcs["srcA"]["internal"],
              {"exact_record": 1, "target": 6, "header": 1, "near": 6})
        check("srcA cross", srcs["srcA"]["cross_source"],
              {"exact_record": 0, "target": 4, "header": 2, "near": 4})
        check("srcA unique", srcs["srcA"]["unique_rows"], 0)
        check("srcB rwd", srcs["srcB"]["rows_with_duplicates"],
              {"exact_record": 0, "target": 1, "header": 1, "near": 3})
        check("srcB internal", srcs["srcB"]["internal"],
              {"exact_record": 0, "target": 0, "header": 0, "near": 1})
        check("srcB cross", srcs["srcB"]["cross_source"],
              {"exact_record": 0, "target": 4, "header": 2, "near": 4})
        check("srcB unique", srcs["srcB"]["unique_rows"], 0)
        check("srcC rwd", srcs["srcC"]["rows_with_duplicates"], zs("x"))
        check("srcC internal", srcs["srcC"]["internal"], zs("x"))
        check("srcC cross", srcs["srcC"]["cross_source"], zs("x"))
        check("srcC unique", srcs["srcC"]["unique_rows"], 2)

        # ---- examples bounded ---------------------------------------------
        for cls in gh.DUP_CLASSES:
            check(f"{cls} examples <= cap",
                  len(t[cls]["examples"]) <= gh.DUP_EXAMPLE_CAP, True)
        check("near examples full cap", len(t["near"]["examples"]), 10)
        check("near examples all sim-1.0 pairs first",
              all(e["estimated_jaccard"] == 1.0 for e in t["near"]["examples"]),
              True)

        # ---- semantics documentation --------------------------------------
        sem = rep["semantics"]
        check("semantics keys", sorted(sem),
              ["classes_overlap", "exact_record", "header", "near",
               "pair_scope", "read_model", "target"])
        check("near documented estimate",
              "estimate" in sem["near"].lower()
              or "estimated" in sem["near"].lower(), True)
        check("exact documented exact", "exact" in sem["exact_record"].lower(),
              True)

        # ---- determinism: repeat + different hash seed --------------------
        first = rp.read_bytes()
        check("second run rc", gh.run(["--config", str(cfg),
                                       "--duplicate-report"]), 0)
        check("byte-identical repeat", rp.read_bytes(), first)
        for needle in ("generated_at", "updated_at", "started_at", "timestamp"):
            check(f"no wall-clock field {needle}",
                  needle in first.decode("utf-8"), False)
        script = (
            "import sys; sys.path.insert(0, {repo!r});"
            "import gemma_dataset_harvester as gh;"
            "rc = gh.run(['--config', {cfg!r}, '--duplicate-report']);"
            "sys.exit(rc)"
        ).format(repo=str(REPO), cfg=str(cfg))
        proc = subprocess.run(
            [sys.executable, "-X", "hash_seed=98765", "-c", script],
            capture_output=True, text=True)
        check("hash-seed subprocess rc", proc.returncode, 0)
        check("byte-identical under PYTHONHASHSEED", rp.read_bytes(), first)

        # ---- read-only proof ----------------------------------------------
        after = digest(out)
        check("only new file", set(after) - set(before),
              {"duplicate_report.json"})
        changed = [k for k, v in before.items() if after.get(k) != v]
        check("no existing file changed", changed, [])
        check("state db byte-identical", (base / "state.db").read_bytes(),
              db_before)

        # ---- --category scoping -------------------------------------------
        rc = gh.run(["--config", str(cfg), "--category", "m",
                     "--duplicate-report"])
        check("scoped rc", rc, 0)
        srep = json.loads(rp.read_text(encoding="utf-8"))
        check("scoped scope", srep["scope"],
              {"requested_category": "m", "categories": ["m"]})
        check("scoped rows", srep["totals"]["rows"], 7)
        check("scoped target pairs", srep["totals"]["classes"]["target"]["pairs"], 6)
        check("scoped cc available", srep["cross_category"]["available"], False)
        check("scoped cc pairs", srep["cross_category"]["pairs"],
              {c: 0 for c in gh.DUP_CLASSES})
        check("scoped scan", (srep["scan"]["views_read"],
                              srep["scan"]["absent_views"],
                              srep["scan"]["empty_views"]), (2, 0, 0))

        # ---- composition: --revise runs the audit; --export-check wins ----
        rc = gh.run(["--config", str(cfg), "--revise", "--duplicate-report"])
        check("revise+audit rc", rc, 0)
        check("revise+audit report exists", rp.exists(), True)
        check("revise+audit no manifest",
              (out / "harvest_manifest.json").exists(), False)
        rc = gh.run(["--config", str(cfg), "--export-check",
                     "--duplicate-report"])
        check("export-check precedence rc", rc, gh.RUN_EXIT_EXPORT_BLOCKED)
        check("export-check wrote its report",
              (out / "export_gate_report.json").exists(), True)
        rp.unlink(missing_ok=True)
        rc = gh.run(["--config", str(cfg), "--export-check",
                     "--duplicate-report"])
        check("export-check wins over audit (no dup report rewritten)",
              rp.exists(), False)

        # ---- threshold sensitivity ----------------------------------------
        gh.run(["--config", str(cfg), "--duplicate-report",
                "--duplicate-threshold", "1.0"])
        r10 = json.loads(rp.read_text(encoding="utf-8"))
        check("near pairs at t=1.0", r10["totals"]["classes"]["near"]["pairs"], 10)
        gh.run(["--config", str(cfg), "--duplicate-report",
                "--duplicate-threshold", "0.95"])
        r95 = json.loads(rp.read_text(encoding="utf-8"))
        check("near pairs at t=0.95 (Y/Y2 = 0.90625 drops)",
              r95["totals"]["classes"]["near"]["pairs"], 10)
        gh.run(["--config", str(cfg), "--duplicate-report",
                "--duplicate-threshold", "0.90625"])
        r9 = json.loads(rp.read_text(encoding="utf-8"))
        check("near pairs at t=0.90625 (boundary inclusive)",
              r9["totals"]["classes"]["near"]["pairs"], 11)

        # ---- verdict -------------------------------------------------------
        if FAILS:
            print(f"QAQC-PROBE FAIL ({len(FAILS)}):")
            for f in FAILS:
                print(f"  - {f}")
            return 1
        print("QAQC-PROBE OK — all hand-derived expectations matched "
              "(fixture rows 9, exact 1/1, target 10, header 3, near 11; "
              "determinism, read-only, lock, scoping, composition, threshold "
              "sensitivity all verified against the reference MinHash).")
        return 0
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
