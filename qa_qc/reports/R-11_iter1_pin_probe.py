"""QAQC helper: mutate a COPY of the module in the scratch worktree to test
the soundness of the R-11 source-scan pins.

usage: python R-11_iter1_pin_probe.py <worktree> <mode>
modes:
  remove_allowlist_read  -> delete the harvest-path read of license_allowlist
  comment_allowlist_read -> keep the literal text but as a COMMENT
  remove_topk_read       -> delete the only read of harvester.top_k
  comment_topk_read      -> keep the literal text but as a COMMENT
  restore                -> restore from the pristine copy
"""
import shutil
import sys
from pathlib import Path

wt = Path(sys.argv[1])
mode = sys.argv[2]
p = wt / "gemma_dataset_harvester.py"
pristine = wt / "gemma_dataset_harvester.py.orig"

if mode == "restore":
    shutil.copyfile(pristine, p)
    print("restored module")
    raise SystemExit(0)

if not pristine.exists():
    shutil.copyfile(p, pristine)

s = p.read_text(encoding="utf-8")

MUT = {
    "remove_allowlist_read": (
        'license_allowlist = _license_allowlist_from_config(global_cfg.get("license_allowlist"))',
        'license_allowlist = _license_allowlist_from_config(None)',
    ),
    "comment_allowlist_read": (
        'license_allowlist = _license_allowlist_from_config(global_cfg.get("license_allowlist"))',
        '# license_allowlist = _license_allowlist_from_config(global_cfg.get("license_allowlist"))',
    ),
    "remove_topk_read": (
        'api, cat_cfg["search_query"], top_k=global_cfg["top_k"], errors_out=discovery_errors',
        'api, cat_cfg["search_query"], top_k=20, errors_out=discovery_errors',
    ),
    "comment_topk_read": (
        'api, cat_cfg["search_query"], top_k=global_cfg["top_k"], errors_out=discovery_errors',
        '# api, cat_cfg["search_query"], top_k=global_cfg["top_k"], errors_out=discovery_errors',
    ),
}

old, new = MUT[mode]
assert old in s, f"anchor not found for {mode}"
s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print(f"mutated module: {mode}")
