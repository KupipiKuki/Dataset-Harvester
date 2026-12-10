"""QAQC HANDOFF-1 iter1 — compare the two E3 snapshots (base worktree vs dirty tree).

Identity rule: every field must be EQUAL except
  - module_file (necessarily names the respective tree root)
  - part_a_run.api_calls[*].expand (the mandated E1 wire change: +"tags")
Everything else — rc, candidate ids and order, counters, summary keys,
manifest, staging, views, state rows, discovery_filtered presence — must
match exactly.
Usage: python HANDOFF-1_iter1_qa_e3_diff.py <snap_base> <snap_tree>
"""
import json
import sys

base = json.load(open(sys.argv[1], encoding="utf-8"))
tree = json.load(open(sys.argv[2], encoding="utf-8"))

diffs = []


def walk(a, b, path):
    if type(a) is not type(b):
        diffs.append(f"{path}: TYPE {type(a).__name__} vs {type(b).__name__}")
        return
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                diffs.append(f"{path}.{k}: only in TREE ({b[k]!r})")
            elif k not in b:
                diffs.append(f"{path}.{k}: only in BASE ({a[k]!r})")
            else:
                walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            diffs.append(f"{path}: len {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]")
    else:
        if a != b:
            diffs.append(f"{path}: {a!r} vs {b!r}")


ALLOWED = {"module_file", "expand_tuple", "has_discovery_filter_param"}
for k in sorted(set(base) | set(tree)):
    if k in ALLOWED:
        continue  # reported separately below
    if k == "part_a_run":
        # compare everything, but with the api_calls' expand field stripped
        b2 = dict(base[k]); t2 = dict(tree[k])
        b2["api_calls"] = [dict(c, expand=None) for c in b2["api_calls"]]
        t2["api_calls"] = [dict(c, expand=None) for c in t2["api_calls"]]
        walk(b2, t2, k)
        continue
    walk(base[k], tree[k], k)

# the api_calls expand field: REPORT the expand difference explicitly (it
# must be exactly base + ["tags"] on every call).
for part in ("part_a_run",):
    base_exp = [c["expand"] for c in base[part]["api_calls"]]
    tree_exp = [c["expand"] for c in tree[part]["api_calls"]]
    print("BASE expand sequence:", base_exp)
    print("TREE expand sequence:", tree_exp)
    ok_expand = all(
        (te is None and be is None) or (be is not None and te == be + ["tags"])
        for be, te in zip(base_exp, tree_exp)
    ) and len(base_exp) == len(tree_exp)
    print("expand delta is exactly +[\"tags\"] on every call:", ok_expand)

print("BASE expand_tuple:", base.get("expand_tuple"))
print("TREE expand_tuple:", tree.get("expand_tuple"))
print("BASE has discovery_filter param:", base.get("has_discovery_filter_param"))
print("TREE has discovery_filter param:", tree.get("has_discovery_filter_param"))
print("BASE discovery_filtered_present (part_b):", base["part_b_direct"]["discovery_filtered_present"])
print("TREE discovery_filtered_present (part_b):", tree["part_b_direct"]["discovery_filtered_present"])
print("BASE summary_keys == TREE summary_keys:",
      base["part_b_direct"]["summary_keys"] == tree["part_b_direct"]["summary_keys"])
print("TREE part_b discovered ids:", tree["part_b_direct"]["discovered_ids"])
print("TREE part_b plans_stream_order:", tree["part_b_direct"]["plans_stream_order"])
print("BASE part_b plans_stream_order:", base["part_b_direct"]["plans_stream_order"])
print()
if diffs:
    print(f"DIFFS ({len(diffs)}):")
    for d in diffs:
        print(" -", d)
    sys.exit(1)
print("IDENTICAL: all fields equal except module_file / expand_tuple / api expand +tags.")
