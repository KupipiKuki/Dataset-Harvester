"""EXEC-1A QAQC item 9b — is M1 (io/code precedence inversion) an EQUIVALENT
mutant, or a genuine coverage gap?

M1 swaps the E1 rule-2 / rule-3 order:

    shipped :  if all_io_pairs: return "io_pairs"
               if any_executable: return "executable_code"
    M1      :  if any_executable: return "executable_code"
               if all_io_pairs: return "io_pairs"

M1 is DETECTED by no test (the suite stayed green), which would normally be a
failure. This probe decides whether the two orders are OBSERVATIONALLY
EQUIVALENT — i.e. whether a payload can satisfy BOTH "every element is an
io dict" AND "some element carries a test marker" at the same time.

The argument (proved empirically below):
  * ast.literal_eval(text) succeeds ONLY for text whose parse tree consists
    exclusively of literal nodes (Constant/Str/Num/Tuple/List/Dict/Set);
    such a tree contains NO Assert, NO FunctionDef and NO Import node.
  * therefore, if EVERY element of a payload literal-evals to an io dict,
    NO element of that payload can carry a test marker, so rule 2 and rule 3
    can never both hold -> the two orders are observationally identical.

Evidence produced:
  A. theorem check over a large text battery + every distinct corpus element
  B. exhaustive pair / random-triple search over a curated element set
  C. differential run: the M1 MUTANT classifier vs the SHIPPED classifier
     over the whole real corpus and over the probe battery -> must agree
     on every input
"""
import ast
import itertools
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

MUTANT_DIR = ROOT / "qa_qc" / "reports" / "EXEC-1A_iter1_qa_mutants" / "M1_invert_io_code_precedence"


def markers(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            return True
        if isinstance(node, ast.Import):
            if any(a.name.partition(".")[0] in ("unittest", "pytest") for a in node.names):
                return True
        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.partition(".")[0] in ("unittest", "pytest"):
                return True
    return False


def is_io_dict(text):
    try:
        lit = ast.literal_eval(text)
    except (ValueError, SyntaxError, RecursionError, MemoryError, TypeError):
        return False
    return isinstance(lit, dict) and "input" in lit and "output" in lit


def predicates(elements):
    """independent re-implementation of the two rule predicates."""
    texts = []
    for e in elements:
        try:
            texts.append((e if isinstance(e, str) else str(e)).strip())
        except Exception:
            texts.append("")
    all_io = all(is_io_dict(t) for t in texts) and bool(texts)
    any_exec = False
    for t in texts:
        try:
            tree = ast.parse(t)
        except (ValueError, SyntaxError, RecursionError, MemoryError, TypeError):
            continue
        if markers(tree):
            any_exec = True
            break
    return all_io, any_exec


def main() -> int:
    print("=" * 78)
    print("ITEM 9b — IS THE M1 PRECEDENCE INVERSION AN EQUIVALENT MUTANT?")
    print("=" * 78)
    fails = 0

    # ---------------------------------------------------------------- A
    print("\n[A] THEOREM: literal_eval(text) succeeds => ast.parse(text) has NO")
    print("    test marker (Assert / test_* FunctionDef / unittest|pytest Import)")
    battery = [
        "{'input': 'a', 'output': 'b'}",
        '{"input": "a", "output": "b"}',
        "{'input': 'import pytest', 'output': 'def test_x(): assert 1'}",
        "{'input': 'x', 'output': 'y', 'extra': [1, 2, 3]}",
        "{'input': None, 'output': True}",
        "{'input': (1, 2), 'output': {3, 4}}",
        "{'input': 1e-06, 'output': 9.8}",
        "{'input': 'a', 'output': 'b', **{'k': 'v'}}",
        "{'input': b'x', 'output': 'y'}",
        "{'input': 'a', 'output': 'b', 'n': None}",
    ]
    # every distinct corpus element too
    corpus_elements = set()
    for cat in sorted((ROOT / "harvested_datasets").iterdir()):
        train = cat / "train.jsonl"
        if not train.exists():
            continue
        for line in train.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            for el in rec.get("unit_tests") or []:
                corpus_elements.add(el if isinstance(el, str) else str(el))
    corpus_elements = sorted(corpus_elements)
    print(f"    corpus elements collected: {len(corpus_elements)}")

    violation = []
    checked = 0
    for text in battery + corpus_elements:
        t = text.strip()
        try:
            ast.literal_eval(t)
        except (ValueError, SyntaxError, RecursionError, MemoryError, TypeError):
            continue          # literal_eval fails -> cannot be an io dict
        checked += 1
        try:
            tree = ast.parse(t)
        except Exception:
            continue
        if markers(tree):
            violation.append(t[:120])
    print(f"    texts whose literal_eval succeeded and were checked: {checked}")
    print(f"    theorem violations: {len(violation)}")
    for v in violation[:5]:
        print("      ", v)
    if violation:
        fails += 1
    else:
        print("    A: PASS — no literal-evaluable text can carry a test marker")

    # ---------------------------------------------------------------- B
    print("\n[B] EXHAUSTIVE CONFLICT SEARCH: can all_io_pairs AND any_executable")
    print("    hold simultaneously?")
    elements = [
        "{'input': 'a', 'output': 'b'}",
        "{'input': 'import pytest', 'output': 'def test_x(): assert 1'}",
        "{'input': 'x', 'output': 'y'}",
        "def test_x():\n    assert 1",
        "import pytest",
        "from unittest import TestCase",
        "assert 1 == 1",
        "class T:\n    def test_m(self):\n        assert 1",
        "x = 1",
        "{'a': 1}",
        "[1, 2]",
        "not code (((",
        "1",
        "",
    ]
    conflicts = []
    for combo in itertools.product(elements, repeat=2):
        all_io, any_exec = predicates(list(combo))
        if all_io and any_exec:
            conflicts.append(combo)
    rng = random.Random(20261212)
    for _ in range(200000):
        combo = tuple(rng.choice(elements) for _ in range(rng.randint(3, 5)))
        all_io, any_exec = predicates(list(combo))
        if all_io and any_exec:
            conflicts.append(combo)
            break
    print(f"    pairs searched: {len(elements) ** 2}   random 3-5 tuples: 200000")
    print(f"    simultaneous conflicts found: {len(conflicts)}")
    if conflicts:
        fails += 1
        for c in conflicts[:3]:
            print("      ", c)
    else:
        print("    B: PASS — the two rules are MUTUALLY EXCLUSIVE; rule 2 wins by")
        print("       construction, so the E8 'io_pairs wins' conflict is only")
        print("       reachable in its TEXT-EMBEDDED form (which the suite pins)")

    # ---------------------------------------------------------------- C
    print("\n[C] DIFFERENTIAL RUN: M1 mutant classifier vs SHIPPED classifier")
    mutant_path = MUTANT_DIR / "gemma_dataset_harvester.py"
    if not mutant_path.exists():
        print("    MUTANT NOT BUILT — skip")
        fails += 1
    else:
        import importlib.util

        spec = importlib.util.spec_from_file_location("m1_mutant", mutant_path)
        m1 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m1)

        diffs = []
        # (i) the whole real corpus, element-wise and payload-wise
        n = 0
        for cat in sorted((ROOT / "harvested_datasets").iterdir()):
            train = cat / "train.jsonl"
            if not train.exists():
                continue
            for line in train.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                payload = json.loads(line).get("unit_tests") or []
                n += 1
                if gh.classify_test_payload(payload) != m1.classify_test_payload(payload):
                    diffs.append(("corpus", payload))
        print(f"    corpus records differentially classified: {n}")
        # (ii) the probe battery + all pairs of the curated element set
        probes = elements + battery + [
            [], None, (), "def test_x():\n    assert 1", 7,
            ["(" * 20000 + "1" + ")" * 20000], ["\x00"], ["9" * 100000],
            [b"import pytest"], [None], [42], [{"input": "a", "output": "b"}],
        ]
        np = 0
        for p in probes:
            np += 1
            if gh.classify_test_payload(p) != m1.classify_test_payload(p):
                diffs.append(("probe", p))
        for combo in itertools.product(elements, repeat=2):
            np += 1
            if gh.classify_test_payload(list(combo)) != m1.classify_test_payload(list(combo)):
                diffs.append(("pair", combo))
        for combo in itertools.product(elements, repeat=3):
            np += 1
            if gh.classify_test_payload(list(combo)) != m1.classify_test_payload(list(combo)):
                diffs.append(("triple", combo))
        print(f"    additional inputs differentially classified: {np - 1}")
        print(f"    DIFFERENCES between shipped and M1: {len(diffs)}")
        for d in diffs[:5]:
            print("      ", d)
        if diffs:
            fails += 1
        else:
            print("    C: PASS — the two classifiers agree on EVERY input tested;")
            print("       M1 is an EQUIVALENT MUTANT (observationally identical)")

    print("\n" + "=" * 78)
    print("CONCLUSION:", "M1 is an EQUIVALENT MUTANT — the green suite is CORRECT"
          if fails == 0 else
          "M1 is NOT equivalent — the suite has a genuine coverage gap")
    print("=" * 78)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
