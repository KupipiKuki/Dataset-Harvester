"""LEVER-GUARD-1 QAQC probe — static ast site SyntaxWarning coverage.

Read-only probe. Does not write to the checkout's harvested_datasets/ or
harvester_state.db. Exercises every static ast.parse / ast.literal_eval
site in gemma_dataset_harvester.py with an invalid-escape payload and
reports how many <unknown>:N SyntaxWarnings each site leaks.

Usage: python qa_qc/reports/lg1_probe_static_ast_sites.py
"""
import ast
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
REPORT_DIR = Path(__file__).resolve().parent

import gemma_dataset_harvester as G  # noqa: E402

BAD = "x = 'a\\*'"          # invalid escape sequence in a string constant
BAD_ELEM = "{'input': 'a\\*', 'output': 'b\\s'}"


def _count(fn, *a, **k):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            fn(*a, **k)
        except Exception as exc:  # noqa: BLE001
            return len([x for x in w if issubclass(x.category, SyntaxWarning)]), repr(exc)
    return len([x for x in w if issubclass(x.category, SyntaxWarning)]), None


def main() -> int:
    print("python:", sys.version.split()[0])

    # --- static ast sites, by module line (current tree) ---
    src = Path(G.__file__).read_text(encoding="utf-8").splitlines()
    sites = []
    for i, line in enumerate(src, 1):
        s = line.strip()
        if s.startswith("tree = ast.parse(") or s.startswith("literal = ast.literal_eval("):
            sites.append((i, s))
    print("STATIC AST SITES (module lines):")
    for i, s in sites:
        print(f"  module:{i}: {s}")

    print()
    # --- leak measurement, per REACHABLE site ---
    checks = [
        ("site1 classify_test_payload literal_eval (module:2955)",
         lambda: G.classify_test_payload([BAD])),
        ("site2 classify_test_payload ast.parse (module:2974)",
         lambda: G.classify_test_payload([BAD])),
        ("site3 io_exec gate ast.parse (module:3435)",
         lambda: G._io_exec_gate_reason(BAD)),
        ("site4 _io_exec_parse_pairs literal_eval (module:3523)",
         lambda: G._io_exec_parse_pairs([BAD_ELEM])),
    ]
    # The two NON-io_exec residual sites named by EXEC-1B-REFINE QAQC FLAG-1
    # (module:2487 slice_python_functions / module:3056
    #  _python_deprecation_reasons at base; 2499 / 3071 now).
    for nm in dir(G):
        if nm in ("slice_python_functions", "_python_deprecation_reasons"):
            fn = getattr(G, nm)
            if nm == "slice_python_functions":
                checks.append((f"RESIDUAL {nm} (ast.parse)", lambda f=fn: f(BAD)))
            else:
                checks.append((f"RESIDUAL {nm} (ast.parse)", lambda f=fn: f(BAD)))

    print("LEAK MEASUREMENT (SyntaxWarning count per call):")
    total = 0
    for label, fn in checks:
        n, err = _count(fn)
        total += n
        print(f"  {label}: warnings={n}" + (f" exc={err}" if err else ""))
    print(f"TOTAL_WARNINGS={total}")

    # --- direct static-site probe: raw ast.parse on an invalid-escape text ---
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            ast.parse(BAD)
        except SyntaxError:
            pass
    raw = len([x for x in w if issubclass(x.category, SyntaxWarning)])
    print(f"RAW ast.parse(invalid-escape) warnings={raw} "
          f"(category={SyntaxWarning.__name__})")

    # --- the exact header sentence under test ---
    print()
    print("HEADER CLAIM CHECK:")
    import re
    hdr = re.sub(r"\s+", " ", " ".join(src[925:960]).replace("#", " "))
    claim = "the static ast.parse / ast.literal_eval calls suppress their SyntaxWarning locally"
    print("  claim present at module header:", claim in hdr)
    print("  coder's added sentence 'the claim above holds for every static site':",
          "the claim above holds for every static site" in hdr)
    tsrc = Path(REPORT_DIR).parent.parent / "tests" / "test_exec1b_io_exec.py"
    thdr = re.sub(r"\s+", " ", " ".join(
        tsrc.read_text(encoding="utf-8").splitlines()[1153:1161]).replace("#", " "))
    print("  test-comment sentence 'makes the claim true for EVERY static site':",
          "makes the claim true for EVERY static site" in thdr)
    print("  UNSUPPRESSED static ast sites (no catch_warnings within 6 lines above):")
    for i, s in sites:
        window = src[max(0, i - 7):i]
        if not any("catch_warnings" in w for w in window):
            print(f"    module:{i}: {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
