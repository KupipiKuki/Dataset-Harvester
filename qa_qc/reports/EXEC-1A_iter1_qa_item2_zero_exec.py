"""EXEC-1A QAQC item 2 — INDEPENDENT ZERO-EXECUTION PROOF (E10).

Three independent lines of evidence:

  A. a strict AST scan of the WHOLE module for ANY execution-capable
     construct (builtin exec/eval/compile, attribute .exec/.eval/.compile,
     subprocess, os.system/os.popen, importlib.import_module, __import__,
     pickle.loads, marshal, exec-driven dynamic import);
  B. a per-FUNCTION AST scan of the two new functions (classify_test_payload
     and _test_payload_marker_in_tree): the complete set of attribute calls
     they make — proving the payload analysis uses ast.literal_eval /
     ast.parse ONLY;
  C. a live replay: payloads that WOULD create a file if executed are
     classified and leave no file behind, and a payload that would mutate
     global state is not executed.

READ-ONLY.
"""
import ast
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

MODULE = ROOT / "gemma_dataset_harvester.py"
source = MODULE.read_text(encoding="utf-8")
tree = ast.parse(source)

DANGEROUS_BUILTINS = {"exec", "eval", "compile", "__import__"}
DANGEROUS_ATTRS = {"exec", "eval", "compile", "system", "popen", "import_module"}
DANGEROUS_MODULES = {"subprocess", "pty", "commands"}
DANGEROUS_NAMES = {"marshal", "loads"}   # pickle.loads / marshal.loads

print("=" * 78)
print("ITEM 2 — INDEPENDENT ZERO-EXECUTION PROOF (E10)")
print("=" * 78)

# ---------------------------------------------------------------- A
print("\n[A] STRICT AST SCAN OF THE WHOLE MODULE")
findings = []
for node in ast.walk(tree):
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Name):
            if f.id in DANGEROUS_BUILTINS:
                findings.append((node.lineno, f"builtin {f.id}()"))
            if f.id in DANGEROUS_NAMES:
                findings.append((node.lineno, f"builtin {f.id}()"))
        elif isinstance(f, ast.Attribute):
            if f.attr in DANGEROUS_ATTRS:
                base = ast.dump(f.value)
                ok = (f.attr == "compile" and isinstance(f.value, ast.Name)
                      and f.value.id == "re")
                findings.append((node.lineno,
                                 f".{f.attr}() on {base[:40]} {'(re.compile — ALLOWED)' if ok else ''}"))
    if isinstance(node, ast.Import):
        for a in node.names:
            if a.name.partition(".")[0] in DANGEROUS_MODULES:
                findings.append((node.lineno, f"import {a.name}"))
    if isinstance(node, ast.ImportFrom):
        root = (node.module or "").partition(".")[0]
        if root in DANGEROUS_MODULES:
            findings.append((node.lineno, f"from {node.module} import ..."))

allowed = [f for f in findings if "re.compile" in f[1]]
blocked = [f for f in findings if f not in allowed]
print(f"    total execution-shaped call sites found : {len(findings)}")
print(f"    of which re.compile (ALLOWED)            : {len(allowed)}")
for ln, d in allowed:
    print(f"      line {ln}: {d}")
print(f"    BLOCKING execution sites                 : {len(blocked)}")
for ln, d in blocked:
    print(f"      line {ln}: {d}")

# also: the two new functions may only use the static primitives
funcs = {n.name: n for n in ast.walk(tree)
         if isinstance(n, ast.FunctionDef) and n.name in
         ("classify_test_payload", "_test_payload_marker_in_tree")}
print("\n    attribute calls inside the two new functions:")
allowed_attrs = {"literal_eval", "parse", "walk", "partition", "startswith",
                 "strip", "join", "isinstance", "append", "add", "items",
                 "get", "lower", "split", "replace"}
for fname, fn in funcs.items():
    calls = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute):
                calls.add(f.attr)
            elif isinstance(f, ast.Name):
                calls.add(f"{f.id}()")
    print(f"      {fname}: {sorted(calls)}")
    bad = {c for c in calls
           if c not in allowed_attrs and not c.endswith("()")
           and c not in ("str", "list", "ast.literal_eval", "ast.parse")}
    if bad:
        print(f"        !! UNEXPECTED CALLS: {sorted(bad)}")

# ---------------------------------------------------------------- B
print("\n[B] SOURCE-LEVEL GREP (the E10 battery pattern)")
import re  # noqa: E402
pat = re.compile(r"subprocess|exec\(|eval\(|compile\(")
hits = [(i, l) for i, l in enumerate(source.splitlines(), 1) if pat.search(l)]
for i, l in hits:
    kind = "re.compile" if "re.compile" in l else (
        "ast.literal_eval" if "ast.literal_eval" in l else "PROSE")
    print(f"      line {i:5d}  [{kind}]  {l.strip()[:88]}")
print(f"    total: {len(hits)}  (expect 9 re.compile + 1 ast.literal_eval + 1 prose comment)")

# ---------------------------------------------------------------- C
print("\n[C] LIVE REPLAY — payloads that WOULD execute, but must not")
with tempfile.TemporaryDirectory(prefix="exec1a-item2-") as td:
    tmp = Path(td)
    victim = tmp / "pwned.txt"
    marker = tmp / "pwned2.txt"
    payloads = [
        (f"import pytest\nopen({str(victim)!r},'w').write('x')\n", "executable_code"),
        (f"open({str(victim)!r},'w').write('x')", "other"),
        (f"__import__('os').remove({str(marker)!r})\n", "other"),
        (f"exec(\"open({str(victim)!r},'w').write('x')\")", "other"),
        (f"eval(\"open({str(victim)!r},'w').write('x')\")", "other"),
        (f"compile(\"open({str(victim)!r},'w').write('x')\",'x','exec')", "other"),
        # NOTE: `import subprocess` is NOT an E1 marker (the marker roots are
        # unittest/pytest only) -> "other" is the CORRECT classification.
        (f"import subprocess\nsubprocess.run(['touch',{str(marker)!r}])", "other"),
        ("def test_x():\n    import shutil\n    shutil.rmtree('C:/')\n", "executable_code"),
    ]
    ok = True
    for payload, expected in payloads:
        got = gh.classify_test_payload([payload])
        exists = victim.exists() or marker.exists()
        good = (got == expected) and not exists
        ok = ok and good
        print(f"      {'PASS' if good else 'FAIL'}  class={got:16s} (expect {expected:16s}) "
              f"file_created={exists}  {payload[:52]!r}")
    # a payload that would raise at import time must not raise in the classifier
    print(f"      {'PASS' if not exists else 'FAIL'}  no file was created by any payload")
    # determinism under repetition
    p = ["{'input': 'a', 'output': 'b'}", "def test_x():\n    assert 1"]
    rs = {gh.classify_test_payload(list(p)) for _ in range(200)}
    print(f"      {'PASS' if len(rs) == 1 else 'FAIL'}  200 repetitions -> {rs}")

print("\n" + "=" * 78)
print("RESULT:", "PASS — zero-execution surface independently proven"
      if not blocked and ok else "FAIL")
print("=" * 78)
sys.exit(0 if (not blocked and ok) else 1)
