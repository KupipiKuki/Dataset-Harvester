"""AUDITOR LEVER-GUARD-1: run the delivered test_static_ast_sites.py against
mutated module copies to characterise the structural pin's exact blind spot,
through the REAL delivered assertions (not a reimplementation).

Mutations (temp dir copies only; checkout untouched):
  N1  a nested 7th site inside slice_python_functions WITHOUT its own
      simplefilter (count for that function 1 -> 2)
  N2  a nested site added AND the count preserved by removing site 6's call
      (net census unchanged for the injected function? see output)
  D   with-block kept, simplefilter removed at site 5 (QAQC mutation D)
"""
import importlib.util, subprocess, sys, tempfile
from pathlib import Path

REPO = Path(r"C:\Git\Dataset Harvester")
MOD = REPO / "gemma_dataset_harvester.py"
TESTS = REPO / "tests" / "test_static_ast_sites.py"
RUNNER = r'''
import importlib.util, sys, traceback
from pathlib import Path
mod_path = Path(sys.argv[1]); tests_path = Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("gemma_dataset_harvester", mod_path)
G = importlib.util.module_from_spec(spec); sys.modules["gemma_dataset_harvester"] = G
spec.loader.exec_module(G)
tspec = importlib.util.spec_from_file_location("sas", tests_path)
T = importlib.util.module_from_spec(tspec); tspec.loader.exec_module(T)
for n in sorted(x for x in dir(T) if x.startswith("test_")):
    try:
        getattr(T, n)(); print(f"{n}: PASS")
    except BaseException as exc:
        print(f"{n}: FAIL | {repr(exc)[:180]}")
'''


def run(text, label):
    with tempfile.TemporaryDirectory(prefix="lg1aud_pin_") as td:
        p = Path(td) / "m.py"
        p.write_text(text, encoding="utf-8", newline="\n")
        r = Path(td) / "r.py"
        r.write_text(RUNNER, encoding="utf-8", newline="\n")
        out = subprocess.run([sys.executable, str(r), str(p), str(TESTS)],
                             capture_output=True, text=True, encoding="utf-8").stdout
        print(f"-- {label}")
        for ln in out.splitlines():
            if ln.strip():
                print("   ", ln)


text = MOD.read_text(encoding="utf-8")

# N1: nested 7th site inside slice_python_functions, no own simplefilter
n1 = text.replace(
    '        with warnings.catch_warnings():\n'
    '            warnings.simplefilter("ignore", SyntaxWarning)\n'
    '            tree = ast.parse(source_code)\n',
    '        with warnings.catch_warnings():\n'
    '            warnings.simplefilter("ignore", SyntaxWarning)\n'
    '            _aud = ast.parse(source_code)\n'
    '            tree = ast.parse(source_code)\n', 1)
assert n1 != text
run(n1, "N1: nested 7th site in slice_python_functions (count 1->2, no own filter)")

# D: with-block kept, simplefilter removed (site 5)
d = text.replace(
    '        with warnings.catch_warnings():\n'
    '            warnings.simplefilter("ignore", SyntaxWarning)\n'
    '            tree = ast.parse(source_code)\n',
    '        with warnings.catch_warnings():\n'
    '            tree = ast.parse(source_code)\n', 1)
assert d != text
run(d, "D: site 5 with-block kept, simplefilter removed")

run(text, "HONEST: unmutated")
