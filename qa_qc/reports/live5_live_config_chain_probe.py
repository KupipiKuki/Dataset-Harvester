"""QA/QC live-read-only evidence for the LIVE-5 CONFIG-SET chain gap.

Read-only: streaming=True opens, no rows are pulled for the failing case,
nothing is written anywhere (no DB, no corpus, no repo file).
"""
import sys

from datasets import get_dataset_split_names, load_dataset

REPOS = [
    "vidore/vidore_v3_physics",
    "PhysicsWallahAI/JEE-Main-2025-Math",
]

for repo in REPOS:
    print(f"=== {repo} ===")
    # 1) the split seam AS THE IMPLEMENTATION CALLS IT (no config name)
    try:
        print("  get_dataset_split_names(repo) ->", get_dataset_split_names(repo))
    except Exception as exc:  # noqa: BLE001
        print(f"  get_dataset_split_names(repo) -> {type(exc).__name__}: {str(exc)[:120]}")

    # 2) the same call WITH the config the implementation would have chosen
    from datasets import get_dataset_config_names
    try:
        cfgs = get_dataset_config_names(repo)
    except Exception as exc:  # noqa: BLE001
        cfgs = []
        print(f"  get_dataset_config_names(repo) -> {type(exc).__name__}: {str(exc)[:100]}")
    first = cfgs[0] if cfgs else None
    print("  configs:", cfgs, "| implementation would choose:", first)
    if first:
        try:
            print(f"  get_dataset_split_names(repo, {first!r}) ->",
                  get_dataset_split_names(repo, first))
        except Exception as exc:  # noqa: BLE001
            print(f"  get_dataset_split_names(repo, {first!r}) -> {type(exc).__name__}: {str(exc)[:120]}")

        # 3) what the implementation's SECOND attempt does: (config, split='train')
        try:
            load_dataset(repo, first, split="train", streaming=True)
            print(f"  open(name={first!r}, split='train') -> OK (train exists in that config)")
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            print(f"  open(name={first!r}, split='train') -> {type(exc).__name__}: {msg[:140]}")
            print(f"  matcher 'bad split' hits: {'bad split' in msg.lower()}")
            m = re.match(r"Available splits: \[(.*)\]", msg) if (re := __import__("re")) else None
            if m:
                avail = [s.strip().strip("'\"") for s in m.group(1).split(",") if s.strip()]
                print("  available splits in that config:", avail)
                for cand in avail:
                    try:
                        load_dataset(repo, first, split=cand, streaming=True)
                        print(f"  open(name={first!r}, split={cand!r}) -> OK  <-- the shape a "
                              f"config-aware seam would pick")
                        break
                    except Exception as exc2:  # noqa: BLE001
                        print(f"  open(name={first!r}, split={cand!r}) -> {type(exc2).__name__}: {str(exc2)[:80]}")

sys.exit(0)
