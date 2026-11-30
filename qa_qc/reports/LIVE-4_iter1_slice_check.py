import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh  # noqa: E402

CODE = "def add(a, b):\n    \"\"\"Add.\"\"\"\n    return a + b\n"
print("slice_python_functions ->", gh.slice_python_functions(CODE))
print("normalize_row ->", gh.normalize_row(
    {"content": CODE}, "python", "ds",
    {"accept": True, "reason": "r", "header_col": None, "target_col": "content",
     "test_col": None, "is_raw_code_file": True}))
