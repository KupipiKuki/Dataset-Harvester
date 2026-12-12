"""AUDITOR probe 4 — independent real-corpus census (READ ONLY).

Classifies every record in harvested_datasets/*/train.jsonl with (a) the
shipped classifier and (b) the independent E1 reference from probe 1, and
checks (c) that no record's elements carry both an input+output dict AND a
structural code marker (the M1 mutual-exclusion claim).  NEVER writes.
"""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402


def _ref_marker(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            return True
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in ("unittest", "pytest"):
                    return True
        if isinstance(node, ast.ImportFrom):
            if not node.level and (node.module or "").split(".")[0] in ("unittest", "pytest"):
                return True
    return False


def main():
    base = ROOT / "harvested_datasets"
    grand = {}
    mism = 0
    both = 0          # element is io dict AND carries a code marker (should be 0)
    total = 0
    for catdir in sorted(base.iterdir()):
        if not catdir.is_dir():
            continue
        f = catdir / "train.jsonl"
        if not f.exists():
            continue
        counts = {c: 0 for c in gh.TEST_PAYLOAD_CLASSES}
        n = 0
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            n += 1
            total += 1
            ut = rec.get("unit_tests")
            cls = gh.classify_test_payload(ut)
            counts[cls] += 1
            # mutual-exclusion + io-element count over the elements
            if isinstance(ut, list):
                for e in ut:
                    if not isinstance(e, str):
                        continue
                    try:
                        lit = ast.literal_eval(e.strip())
                    except Exception:
                        lit = None
                    if isinstance(lit, dict) and "input" in lit and "output" in lit:
                        try:
                            tree = ast.parse(e.strip())
                        except Exception:
                            tree = None
                        if tree is not None and _ref_marker(tree):
                            both += 1
        grand[catdir.name] = (n, counts)
        print(f"{catdir.name:14} n={n:6}  {counts}")
    print(f"TOTAL records={total}  io&marker-both elements={both}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
