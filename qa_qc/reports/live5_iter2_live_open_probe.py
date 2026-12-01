"""LIVE-5 iteration-2 QA/QC LIVE probe (read-only; no harvest, no DB write,
no corpus write, no rows pulled).

Calls the FIXED `_open_dataset_stream` with the REAL `datasets` loader and
the REAL metadata seams (spied, delegating) for:

  1. vidore/vidore_v3_physics          -> config 'corpus', split 'test'
  2. PhysicsWallahAI/JEE-Main-2025-Math -> config 'jan',   split 'test'
  3. joey234/mmlu-college_physics-neg-prepend -> splits ['dev','test'], NO config
     (the dominant "Bad split" class: must still resolve REPO-ONLY)

Asserts the resolved (split, config) and that get_dataset_split_names was
called WITH config_name for the config-set datasets (and repo-only for the
non-config one).
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import gemma_dataset_harvester as gh  # noqa: E402

REAL_SPLIT_SEAM = gh.hf_get_dataset_split_names
REAL_CONFIG_SEAM = gh.hf_get_dataset_config_names

split_calls = []
config_calls = []


def spy_split(path, *args, **kwargs):
    split_calls.append((path, kwargs.get("config_name", "<none>")))
    return REAL_SPLIT_SEAM(path, *args, **kwargs)


def spy_config(path, *args, **kwargs):
    config_calls.append((path, kwargs.get("config_name", "<none>")))
    return REAL_CONFIG_SEAM(path, *args, **kwargs)


gh.hf_get_dataset_split_names = spy_split
gh.hf_get_dataset_config_names = spy_config

CASES = [
    ("vidore/vidore_v3_physics", "test", "corpus", True),
    ("PhysicsWallahAI/JEE-Main-2025-Math", "test", "jan", True),
    ("joey234/mmlu-college_physics-neg-prepend", "dev", None, False),
]

results = []
for repo, want_split, want_config, want_config_aware in CASES:
    print(f"=== {repo} ===")
    split_calls.clear()
    config_calls.clear()
    t0 = time.time()
    try:
        stream, used_split, used_config = gh._open_dataset_stream(
            gh.hf_load_dataset, repo, split="train", config=None
        )
        elapsed = time.time() - t0
        print(f"  resolved: split={used_split!r} config={used_config!r}  ({elapsed:.1f}s)")
        print(f"  split seam calls  : {split_calls}")
        print(f"  config seam calls : {config_calls}")
        ok_split = used_split == want_split
        ok_config = used_config == want_config
        cfg_aware = any(c == want_config for _p, c in split_calls) if want_config_aware else \
            all(c == "<none>" for _p, c in split_calls)
        ok = ok_split and ok_config and cfg_aware
        print(f"  EXPECT split={want_split!r} config={want_config!r} "
              f"config_aware_seam={want_config_aware} -> {'PASS' if ok else 'FAIL'}")
        results.append((repo, ok, f"split={used_split!r} config={used_config!r} seam={split_calls}"))
        # close the stream without pulling rows
        try:
            gh._close_stream_best_effort(stream)
        except Exception:  # noqa: BLE001
            pass
    except Exception as exc:  # noqa: BLE001
        elapsed = time.time() - t0
        print(f"  FAILED after {elapsed:.1f}s: {type(exc).__name__}: {str(exc)[:220]}")
        print(f"  split seam calls  : {split_calls}")
        print(f"  config seam calls : {config_calls}")
        results.append((repo, False, f"{type(exc).__name__}: {str(exc)[:160]}"))

print()
failed = [r for r in results if not r[1]]
print(f"LIVE PROBE SUMMARY: {len(results) - len(failed)}/{len(results)} datasets resolved as expected")
for repo, ok, ev in results:
    print(f"  {'PASS' if ok else 'FAIL'}  {repo}  |  {ev}")
sys.exit(1 if failed else 0)
