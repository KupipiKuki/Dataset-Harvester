"""R-16 iteration 2 — QAQC disposition evidence (handoff §8).

Print-only static evidence for the seven disposition rulings. Exit 0 always
(informational; the rulings are judgment, made by the verifier from these
hashed facts). Every line is a file:line citation or a command output the
verifier can re-hash. UTF-8 / LF.
Run: python qa_qc/reports/R-16_iter2_evidence.py
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "gemma_dataset_harvester.py"


def grep(path: Path, pattern: str, label: str) -> None:
    print(f"\n## {label}: {path.relative_to(ROOT)}  /{pattern}/")
    if not path.exists():
        print("  (missing)")
        return
    rx = re.compile(pattern)
    hits = 0
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if rx.search(line):
            print(f"  {path.relative_to(ROOT)}:{i}: {line.strip()[:160]}")
            hits += 1
    if hits == 0:
        print("  (no matches)")


def main() -> int:
    print("=== R-16 iter2 disposition evidence ===")

    # D1 — module split plan: line count + any plan doc in the repo.
    lines = MODULE.read_text(encoding="utf-8").splitlines()
    print(f"\n## D1 module line count: {len(lines)}")
    print("## D1 candidate split-plan docs (filename or 'split' heading):")
    found = False
    for p in sorted(ROOT.rglob("*.md")):
        if any(part in {".git", "archive", "node_modules"} for part in p.parts):
            continue
        name_hit = "split" in p.name.lower()
        text_hit = False
        try:
            text_hit = bool(re.search(r"module\s+split|split\s+plan", p.read_text(encoding="utf-8"), re.I))
        except OSError:
            pass
        if name_hit or text_hit:
            print(f"  {p.relative_to(ROOT)}  (name={name_hit}, text={text_hit})")
            found = True
    if not found:
        print("  (no module-split-plan document found)")

    # D2 — L-7 server_close() in test_harvester.py.
    grep(ROOT / "tests" / "test_harvester.py", r"server_close|shutdown|serve_forever|HTTPServer",
         "D2 L-7 server lifecycle")

    # D3 — probe assertions unchanged + additive-only diff.
    probe = ROOT / "qa_qc" / "probe_findings.py"
    asserts = [i for i, l in enumerate(probe.read_text(encoding="utf-8").splitlines(), 1)
               if re.search(r"\bassert\b", l)]
    print(f"\n## D3 probe assert-statement lines: {len(asserts)} -> {asserts}")
    diff = subprocess.run(["git", "diff", "-U0", "--", "qa_qc/probe_findings.py"],
                          cwd=str(ROOT), capture_output=True, text=True)
    print("## D3 git diff -U0 -- qa_qc/probe_findings.py:")
    print(diff.stdout or "  (no diff)")
    removed = [l for l in diff.stdout.splitlines() if l.startswith("-") and not l.startswith("---")]
    print(f"## D3 removed (-) lines: {len(removed)}")
    for l in removed:
        print(f"  {l[:160]}")

    # D4 — sentinel inverted-exit-semantics test pin.
    print("\n## D4 tests referencing the sentinel mode:")
    any_hit = False
    for p in sorted((ROOT / "tests").glob("*.py")):
        for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"expect[-_]fixed|expect_fixed", l):
                print(f"  {p.relative_to(ROOT)}:{i}: {l.strip()[:160]}")
                any_hit = True
    if not any_hit:
        print("  (no test pins --expect-fixed exit semantics)")

    # D5 — datasets documentary record in pyproject.toml.
    print("\n## D5 pyproject.toml datasets / CPython record:")
    for i, l in enumerate((ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines(), 1):
        if re.search(r"datasets|3\.14|5\.2\.0|pyarrow|2\.19\.0", l):
            print(f"  pyproject.toml:{i}: {l.strip()[:160]}")

    # D6 — shipped --timeout help text + the real timeout call sites.
    print("\n## D6 shipped --timeout help argument:")
    src = MODULE.read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(src, 1):
        if "per-call timeout" in l or ("--timeout" in l and "add_argument" in l):
            print(f"  gemma_dataset_harvester.py:{i}: {l.strip()[:160]}")
    grep(MODULE, r"urlopen|timeout\s*=|GEMMA_TIMEOUT_SECONDS|socket\.settimeout",
         "D6 timeout implementation sites")

    # D7 — repo-wide order-insensitive DB comparison grep pin.
    print("\n## D7 tests referencing DB-order / physical-order / grep-acceptance pins:")
    any_hit = False
    for p in sorted((ROOT / "tests").glob("*.py")):
        for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"order[- ]insensitive|physical[- ]order|rowid|grep[- ]acceptance|no order", l, re.I):
                print(f"  {p.relative_to(ROOT)}:{i}: {l.strip()[:160]}")
                any_hit = True
    if not any_hit:
        print("  (no DB-order grep-acceptance pin found)")

    print("\n=== end evidence (exit 0; informational) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
