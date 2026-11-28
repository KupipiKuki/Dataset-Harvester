import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import ast
import gemma_dataset_harvester as gh

src = "def a():\n    x = 1\n    y = 2\n    return x + y\n\x0c\ndef b():\n    y = 2\n    z = 3\n    return y + z\n"
print("formfeeds:", src.count("\x0c"))
tree = ast.parse(src)
print("AST:", [(n.name, n.lineno, n.end_lineno) for n in tree.body])
print("splitlines:", len(src.splitlines()), "split-n:", len(src.split("\n")))
print("splitlines list:", [repr(x) for x in src.splitlines()])
sliced = gh.slice_python_functions(src)
print("slices:", len(sliced))
for h, f in sliced:
    print("---")
    print("header:", repr(h))
    print("full:", repr(f))