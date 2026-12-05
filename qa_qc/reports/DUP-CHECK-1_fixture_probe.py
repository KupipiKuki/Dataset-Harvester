r"""DUP-CHECK-1 firsthand fixture probe (one-off, not part of the suite).

Builds a small output tree with hand-verified duplicate classes and prints
the report sections so the coder can verify each class by hand BEFORE
relying on the tests. Writes under a temp dir only; never the repo tree.

Fixture design (expected by hand, verified against the printed report):
  alpha/train lines:
    1  src_a  base  "# H1"   \ twin of line 5 (exact_record+target)
    2  src_a  hi    "# H2"     near vs base (>=1 token change)
    3  src_a  base  "# H3"     target with 1/5 (different header)
    4  src_b  codeX "# HP"     header group member
    5  src_a  base  "# H1"     exact twin of 1
    6  src_a  lo    "# H4"     near-BELOW-threshold variant of base
    7  src_a  mid   "# H5"     near mid variant
    8  <torn "not json">       skipped MALFORMED_JSONL
    9  <"[1,2,3]">             skipped NON_OBJECT_RECORD
  alpha/eval lines:
    1  src_a  base  "# HE"     target with train 1/3/5, same src cross split
    2  src_b  codeY "# HP"     header pair with train-4 (same src, cross split)
    3  src_a  codeZ "# HP"     header pairs with train-4 (cross src cross split)
                               and eval-2 (cross src same split)
  beta/train lines:
    1  src_c  base  "# B1"     cross-category target/near vs alpha base rows
    2  src_c  codeW "# B2"     unique
  gamma: train.jsonl empty, eval.jsonl absent -> 0 rows.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh  # noqa: E402

BASE = "def calc(value):\n" + "".join(f"    step_{i} = value * {i} + {i}\n" for i in range(1, 61))
HI = BASE.replace("step_30 = value * 30 + 30", "step_30 = value * 30 + 31", 1)
MID = BASE.replace("def calc(value):\n", "def calc(total):\n", 1).replace(
    "    step_1 = value * 1 + 1\n", "    step_1 = total * 1 + 1\n"
    "    step_2 = total * 2 + 2\n    step_3 = total * 3 + 3\n", 1)
LO = "def calc(value):\n" + "".join(
    f"    other_{i} = value * {i + 11} + {i}\n" if i % 2 else f"    step_{i} = value * {i} + {i}\n"
    for i in range(1, 61))

def rec(src, sha, code, header):
    return {"domain": "d", "header": header, "full_code": code, "unit_tests": [],
            "source_dataset": src, "sha": sha, "harvested_at": "2026-01-01T00:00:00+00:00"}

def main():
    root = Path(tempfile.mkdtemp(prefix="dupcheck_probe_"))
    out = root / "out"
    views = {
        ("alpha", "train"): [
            rec("src_a", "s1", BASE, "# H1"),
            rec("src_a", "s1", HI, "# H2"),
            rec("src_a", "s1", BASE, "# H3"),
            rec("src_b", "s1", "# SHARED\npass\n", "# HP"),
            rec("src_a", "s1", BASE, "# H1"),
            rec("src_a", "s1", LO, "# H4"),
            rec("src_a", "s1", MID, "# H5"),
            "not json at all",
            "[1, 2, 3]",
        ],
        ("alpha", "eval"): [
            rec("src_a", "s1", BASE, "# HE"),
            rec("src_b", "s1", "print(1)\nprint(2)\nprint(3)\nprint(4)\nprint(5)\n", "# HP"),
            rec("src_a", "s1", "print(9)\nprint(8)\nprint(7)\nprint(6)\nprint(5)\n", "# HP"),
        ],
        ("beta", "train"): [
            rec("src_c", "s1", BASE, "# B1"),
            rec("src_c", "s1", "print(42)\nprint('x')\n", "# B2"),
        ],
    }
    for (cat, split), lines in views.items():
        d = out / cat
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{split}.jsonl", "w", encoding="utf-8") as fh:
            for line in lines:
                fh.write((line if isinstance(line, str) else json.dumps(line, ensure_ascii=False)) + "\n")
    (out / "gamma").mkdir(parents=True, exist_ok=True)
    (out / "gamma" / "train.jsonl").write_text("", encoding="utf-8")

    sig = {n: gh._near_signature(c)[0] for n, c in
           [("base", BASE), ("hi", HI), ("mid", MID), ("lo", LO)]}
    print("estimates vs base: hi", gh._near_estimate(sig["base"], sig["hi"]),
          "| mid", gh._near_estimate(sig["base"], sig["mid"]),
          "| lo", gh._near_estimate(sig["base"], sig["lo"]))
    print("est base/hi", sig["base"] == sig["hi"], "exact-identical-sig flags above are equality only")

    report = gh.build_duplicate_report(out, ["alpha", "beta", "gamma"], 0.9)
    print("\nTOTALS")
    for cls in gh.DUP_CLASSES:
        agg = report["totals"]["classes"][cls]
        print(f"  {cls}: groups={agg['groups']} pairs={agg['pairs']} rwd={agg['rows_with_duplicates']} "
              f"split={agg['pair_split']}")
    print("  totals rows/sources:", report["totals"]["rows"], report["totals"]["sources"])
    print("\nPER CATEGORY (pairs per class)")
    for cat, cv in report["categories"].items():
        print(f"  {cat}: rows={cv['rows']} train={cv['train']} eval={cv['eval']} "
              + json.dumps({k: v["pairs"] for k, v in cv["classes"].items()}))
    for cat in report["categories"]:
        for cls in gh.DUP_CLASSES:
            b = report["categories"][cat]["classes"][cls]
            if b["pairs"]:
                print(f"  split {cat}/{cls}: {b['pair_split']} groups={b['groups']} rwd={b['rows_with_duplicates']}")
    print("\nCROSS CATEGORY:", json.dumps(report["cross_category"]["pairs"]))
    print("\nNEAR EXAMPLES:", json.dumps(report["totals"]["classes"]["near"]["examples"], indent=1))
    print("\nTARGET EXAMPLES:", json.dumps(report["totals"]["classes"]["target"]["examples"], indent=1))
    print("\nHEADER EXAMPLES:", json.dumps(report["totals"]["classes"]["header"]["examples"], indent=1))
    print("\nEXACT EXAMPLES:", json.dumps(report["totals"]["classes"]["exact_record"]["examples"], indent=1))
    print("\nSOURCES")
    for s, sv in report["sources"].items():
        print(" ", s, json.dumps(sv))
    print("\nSCAN:", json.dumps({k: v for k, v in report["scan"].items() if k != "near"}))
    print("SCAN.near:", json.dumps(report["scan"]["near"]))

    # threshold sensitivity
    for t in (1.0, 0.9, 0.7, 0.5):
        r = gh.build_duplicate_report(out, ["alpha", "beta", "gamma"], t)
        print(f"near pairs @ {t}:", r["totals"]["classes"]["near"]["pairs"],
              "candidate_pairs:", r["scan"]["near"]["candidate_pairs"])
    pair_sims = {}
    names = {"base": BASE, "hi": HI, "mid": MID, "lo": LO}
    for na in names:
        for nb in names:
            pair_sims[f"{na}/{nb}"] = gh._near_estimate(sig[na], sig[nb])
    print("sim matrix:", json.dumps(pair_sims))

    # --- >=1,000-row performance/candidate-growth check -------------------
    import time
    big = root / "big"
    (big / "wide").mkdir(parents=True, exist_ok=True)
    variants = [
        f"def f{j}():\n" + "".join(f"    v_{j}_{i} = j * {i} + {i}\n".replace("j", str(j))
                                   for i in range(1, 25))
        for j in range(40)
    ]
    with open(big / "wide" / "train.jsonl", "w", encoding="utf-8") as fh:
        pass
    (big / "wide").mkdir(parents=True, exist_ok=True)
    lines = []
    for i in range(1200):
        code = variants[i % 40]
        if i % 60 == 0 and lines:  # exact target-duplicate of the previous row
            code = lines[-1]["full_code"]
        lines.append(rec(f"src_{i % 6}", "s1", code, f"# BH {i % 60}"))
    with open(big / "wide" / "train.jsonl", "w", encoding="utf-8") as fh:
        for row in lines:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    (big / "wide" / "eval.jsonl").write_text("", encoding="utf-8")
    start = time.perf_counter()
    report_big = gh.build_duplicate_report(big, ["wide"], 0.9)
    elapsed = time.perf_counter() - start
    print(f"\nBIG: rows={report_big['totals']['rows']} elapsed={elapsed:.2f}s "
          f"near_pairs={report_big['totals']['classes']['near']['pairs']} "
          f"candidates={report_big['scan']['near']['candidate_pairs']} "
          f"buckets_skipped={report_big['scan']['near']['buckets_skipped_over_cap']} "
          f"truncated={report_big['scan']['near']['candidates_truncated']} "
          f"target_pairs={report_big['totals']['classes']['target']['pairs']}")

if __name__ == "__main__":
    main()
