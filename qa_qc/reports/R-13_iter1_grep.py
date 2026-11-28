"""QAQC helper: locate manifest/summary plumbing in the harvester module."""
import re
import sys

PATH = "gemma_dataset_harvester.py"
PATTERNS = [
    r"manifest\[",
    r"cat_summaries",
    r'"categories"',
    r"summary\b",
]

src = open(PATH, encoding="utf-8").read().splitlines()
targets = sys.argv[1:] or PATTERNS
for i, line in enumerate(src, 1):
    if any(re.search(p, line) for p in targets):
        print(f"{i}: {line}")
