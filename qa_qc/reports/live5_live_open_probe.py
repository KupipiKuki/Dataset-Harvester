"""QA/QC live-read-only evidence for LIVE-5 (NO harvester run, NO DB write,
NO corpus write): opens ONE real Hub dataset in streaming mode to prove the
LIVE-5 fallback shape actually opens, and that the pre-fix hard-coded
split="train" really raises the "Bad split" error the matcher targets.

Read-only: streaming=True, at most ONE row is pulled, nothing is stored.
"""
import sys

from datasets import load_dataset

CASES = [
    # (repo_id, expected fallback split, expected available splits)
    ("joey234/mmlu-college_physics-neg-prepend", "dev", ["dev", "test"]),
]

for repo, want_split, want_splits in CASES:
    print(f"=== {repo} ===")
    try:
        load_dataset(repo, split="train", streaming=True)
        print("  pre-fix open(split='train'): NO ERROR (unexpected)")
    except Exception as exc:  # noqa: BLE001
        print(f"  pre-fix open(split='train') -> {type(exc).__name__}: {str(exc)[:160]}")
        print(f"  matcher 'bad split' hits: {'bad split' in str(exc).lower()}")
    try:
        ds = load_dataset(repo, split=want_split, streaming=True)
        row = next(iter(ds))
        keys = sorted(row)[:8]
        print(f"  LIVE-5 fallback open(split={want_split!r}): OK, row keys={keys}")
    except Exception as exc:  # noqa: BLE001
        print(f"  LIVE-5 fallback open(split={want_split!r}) -> {type(exc).__name__}: {str(exc)[:200]}")

sys.exit(0)
