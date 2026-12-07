"""QAQC non-vacuity setup: build two scratch copies of the repo under
Temp\\opencode and apply ONE mutation each (never touching the real tree):

  mut_a (pin_report truthfulness broken): open_stream fail-open
      `pin_report["pinned"] = False`  ->  `pin_report["pinned"] = True`
  mut_b (provider id hard-coded raw): KaggleDatasetInfo
      `self.id = qualified_dataset_key(KAGGLE_PROVIDER, handle)` -> `self.id = handle`

Prints the scratch paths; the pytest runs are done from the shell.
"""
import shutil
from pathlib import Path

SRC = Path(r"C:\Git\Dataset Harvester")
BASE = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode")


def make_scratch(name: str) -> Path:
    dst = BASE / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(
        SRC, dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache",
                                        "logs", "tmp_mut"),
    )
    return dst


# Mutation A: pin_report fail-open
a = make_scratch("k2_mut_a")
f = a / "gemma_dataset_harvester.py"
text = f.read_text(encoding="utf-8")
needle = '        if pin_report is not None:\n            pin_report["pinned"] = False\n'
assert needle in text, "mutation A needle not found"
text = text.replace(needle, '        if pin_report is not None:\n            pin_report["pinned"] = True  # MUTATION-A fail-open\n', 1)
f.write_text(text, encoding="utf-8", newline="")
print("MUT_A:", a)

# Mutation B: raw (unqualified) Kaggle id
b = make_scratch("k2_mut_b")
f = b / "gemma_dataset_harvester.py"
text = f.read_text(encoding="utf-8")
needle = "        self.id = qualified_dataset_key(KAGGLE_PROVIDER, handle)\n"
assert needle in text, "mutation B needle not found"
text = text.replace(needle, "        self.id = handle  # MUTATION-B raw id\n", 1)
f.write_text(text, encoding="utf-8", newline="")
print("MUT_B:", b)
