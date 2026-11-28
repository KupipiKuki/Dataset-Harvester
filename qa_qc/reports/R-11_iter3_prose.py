import io, sys, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

PAT = re.compile(
    r"pre-R-11|identical|byte-|backward|compat|unchanged|parity|same budget|no-op|"
    r"pre-existing|before R-11|since R-11|reproduc", re.I)

for path in ["gemma_dataset_harvester.py", "tests/test_remediation_r11.py"]:
    print("=" * 100)
    print("FILE:", path)
    print("=" * 100)
    lines = open(path, encoding="utf-8").read().split("\n")
    for i, l in enumerate(lines, 1):
        if PAT.search(l):
            print(f"{i}: {l}")
    print()
