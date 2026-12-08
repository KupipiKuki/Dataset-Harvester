"""KAGGLE-3 QAQC evidence script: compare two d1_dump JSONs (base vs HEAD).

PASS shape: the ONLY differences anywhere in the dumps are the values of
`summaries.<cat>.duplicate_sources` (the new attribution key). Every other
byte — guarded counters, staging files, DB rows, manifests, gate report —
must be identical. Also re-states the skip-only invariant per category.

Usage:
  python qa_qc/reports/kaggle3_qa_d1_compare.py <base.json> <head.json>
"""

import json
import sys
from pathlib import Path


def strip_duplicate_sources(obj, path="$"):
    """Return (pruned_obj, list_of_removed_paths_and_values)."""
    removed = []
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "duplicate_sources" and path.startswith("$.summaries."):
                removed.append((f"{path}.{k}", v))
                continue
            sub, rem = strip_duplicate_sources(v, f"{path}.{k}")
            out[k] = sub
            removed.extend(rem)
        return out, removed
    if isinstance(obj, list):
        out = []
        rem_all = []
        for i, v in enumerate(obj):
            sub, rem = strip_duplicate_sources(v, f"{path}[{i}]")
            out.append(sub)
            rem_all.extend(rem)
        return out, rem_all
    return obj, []


def diff(a, b, path="$", acc=None):
    acc = acc if acc is not None else []
    if type(a) is not type(b):
        acc.append((path, a, b))
        return acc
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                acc.append((f"{path}.{k}", "<absent>", b[k]))
            elif k not in b:
                acc.append((f"{path}.{k}", a[k], "<absent>"))
            else:
                diff(a[k], b[k], f"{path}.{k}", acc)
    elif isinstance(a, list):
        if len(a) != len(b):
            acc.append((path, f"len={len(a)}", f"len={len(b)}"))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diff(x, y, f"{path}[{i}]", acc)
    else:
        if a != b:
            acc.append((path, a, b))
    return acc


def main() -> int:
    base = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    head = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(f"base root: {base['root']}  module: {base['module_file']}")
    print(f"head root: {head['root']}  module: {head['module_file']}")

    b_pruned, b_removed = strip_duplicate_sources(base)
    h_pruned, h_removed = strip_duplicate_sources(head)
    # the top-level "invariant" block is QAQC-derived evidence that restates
    # duplicate_sources; it is not a harvest artefact — drop it from the
    # structural diff and print it separately below.
    b_pruned.pop("invariant", None)
    h_pruned.pop("invariant", None)
    removed_paths = sorted(p for p, _ in b_removed + h_removed)
    print(f"duplicate_sources keys present at: {removed_paths}")
    for p, v in sorted(b_removed + h_removed):
        print(f"  {p} = {v}")

    diffs = diff(b_pruned, h_pruned)
    # ignore the root/module_file provenance lines themselves
    diffs = [d for d in diffs if d[0] not in ("$.root", "$.module_file")]
    if diffs:
        print(f"D1 COMPARISON: DIFFER ({len(diffs)} differing paths beyond duplicate_sources)")
        for path, a, b in diffs[:40]:
            print(f"  {path}: base={a!r} head={b!r}")
        return 1
    print("D1 COMPARISON: IDENTICAL beyond duplicate_sources "
          "(summaries minus that key, all staging file hashes, all DB table rows, "
          "manifests, gate report)")
    print("HEAD invariant (skip-only):")
    for cat, inv in head["invariant"].items():
        print(f"  {cat}: {inv}")
        if inv["sum_equals_skipped"] is not True:
            print(f"  INVARIANT VIOLATION in {cat}")
            return 1
    print("compare exit: 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
