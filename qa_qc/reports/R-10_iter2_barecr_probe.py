"""QAQC R-10 iter-2 focused probe: bare-CR (\\r-only) sources.

The iter-2 fix switches from str.splitlines() to split("\\n") + rstrip("\\r").
CPython's tokenizer counts BOTH \\r and \\r\\n as line breaks, so \\r-only sources
used to align (splitlines) and may now desynchronize. Compare new vs 1fc57b5.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import ast
import gemma_dataset_harvester as gh

cases = {
    "decorated bare-CR": "@dec\rdef f():\r    a = 1\r    b = 2\r    return a + b\r",
    "undecorated bare-CR": "def f():\r    a = 1\r    b = 2\r    return a + b\r",
    "two functions bare-CR": "def a():\r    x = 1\r    y = 2\r    return x + y\rdef b():\r    y = 2\r    z = 3\r    return y + z\r",
    "mixed CRLF+CR": "@dec\r\ndef f():\r    a = 1\r    b = 2\r    return a + b\r",
}

wt = Path(tempfile.gettempdir()) / "r10b_base"
if not wt.exists():
    subprocess.run(["git", "worktree", "add", str(wt), "1fc57b5"], cwd=str(REPO), capture_output=True)
script = wt / "_probe.py"
script.write_text(
    "import json, sys\n"
    "sys.path.insert(0, {!r})\n"
    "import gemma_dataset_harvester as gh\n"
    "print(json.dumps(gh.slice_python_functions(json.loads(sys.stdin.read()))))\n".format(str(wt)),
    encoding="utf-8",
)

for label, src in cases.items():
    try:
        tree = ast.parse(src)
        ast_info = [(n.name, n.lineno, n.end_lineno) for n in tree.body]
    except SyntaxError as exc:
        ast_info = f"SyntaxError: {exc}"
    try:
        new = gh.slice_python_functions(src)
        new_err = None
    except Exception as exc:  # noqa: BLE001
        new, new_err = None, f"{type(exc).__name__}: {exc}"
    old_raw = subprocess.run([sys.executable, str(script)], input=json.dumps(src),
                             capture_output=True, text=True, timeout=120).stdout.strip()
    print(f"\n== {label}")
    print(f"   ast: {ast_info}")
    print(f"   new: err={new_err} n={len(new) if new is not None else None} {new!r}")
    print(f"   old: {old_raw}")