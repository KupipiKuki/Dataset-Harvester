"""LEVER-GUARD-1 iter-2 QAQC verification (read-only on the repo).

Everything here is MY OWN check, written for the iteration-2 gate. It does
not import or reuse the coder's driver. It:

  1. builds an independent AST census of every static ast.parse /
     ast.literal_eval call in gemma_dataset_harvester.py (function, line,
     enclosing warnings.catch_warnings span, simplefilter present);
  2. proves the reconstruction of the iteration-1 state is FAITHFUL by
     comparing the two re-wrapped functions against the base commit
     (84ded81) copies of the same functions (byte-identical apart from the
     added comment + with-block);
  3. runs the 4 new tests against MUTATED COPIES of the module (temp dir,
     removed on exit) — falsification at the reconstructed iter-1 state,
     one-site unwraps (both directions), a simplefilter-only removal and a
     future 7th site injection;
  4. leaves the checkout untouched.

Usage: python qa_qc/reports/lg1_iter2_qa_verify.py
"""
import ast
import difflib
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULE = REPO / "gemma_dataset_harvester.py"
TESTS = REPO / "tests" / "test_static_ast_sites.py"
BASE = "84ded81"

SITE5_BLOCK = """\
        # F2 site 5 (LEVER-GUARD-1 iter-2, owner option (a)): the same
        # local suppression idiom as the payload-analysis sites — an
        # invalid-escape source must not leak a <unknown>:N SyntaxWarning
        # from this STATIC parse on the production slicing path. The
        # except SyntaxError outcome is byte-identical (the warning never
        # altered the parse result; suppression, zero behavior change).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(source_code)
"""
SITE6_BLOCK = """\
        # F2 site 6 (LEVER-GUARD-1 iter-2, owner option (a)): as site 5 —
        # the local SyntaxWarning ignore on the python-freshness parse.
        # Zero behavior change: unparseable code keeps returning its
        # single SyntaxError reason, and a valid parse is identical with
        # or without the warning (the constant keeps its backslash).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(full_code)
"""
SITE5_UNWRAPPED = "        tree = ast.parse(source_code)\n"
SITE6_UNWRAPPED = "        tree = ast.parse(full_code)\n"

RUNNER = r'''
import importlib.util, sys, traceback
from pathlib import Path
mod_path = Path(sys.argv[1]); tests_path = Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("gemma_dataset_harvester", mod_path)
G = importlib.util.module_from_spec(spec)
sys.modules["gemma_dataset_harvester"] = G
spec.loader.exec_module(G)
tspec = importlib.util.spec_from_file_location("static_ast_sites", tests_path)
T = importlib.util.module_from_spec(tspec)
tspec.loader.exec_module(T)
names = sorted(n for n in dir(T) if n.startswith("test_"))
fails = 0
for n in names:
    try:
        getattr(T, n)()
        print(f"{n}: PASS")
    except BaseException as exc:
        fails += 1
        tb = traceback.format_exc().splitlines()
        why = [l[4:].strip() for l in tb if l.startswith("E ")] or [repr(exc)]
        print(f"{n}: FAIL | " + " | ".join(why)[:230])
print("TOTAL_FAILS", fails)
'''

FAILURES = []


def note(ok, msg):
    if not ok:
        FAILURES.append(msg)
    print(("  OK   " if ok else "  FAIL ") + msg)


def func_text(src_lines, name):
    tree = ast.parse("\n".join(src_lines))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return "\n".join(src_lines[node.lineno - 1: node.end_lineno])
    return None


def enclosing_function(tree, node):
    best = None
    for cand in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        if cand.lineno <= node.lineno <= (cand.end_lineno or cand.lineno):
            if best is None or cand.lineno > best.lineno:
                best = cand
    return best.name if best is not None else "<module>"


def catch_warnings_spans(tree):
    spans = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.With):
            continue
        for item in node.items:
            ce = item.context_expr
            if (isinstance(ce, ast.Call) and isinstance(ce.func, ast.Attribute)
                    and ce.func.attr == "catch_warnings"
                    and isinstance(ce.func.value, ast.Name)
                    and ce.func.value.id == "warnings"):
                spans.append(node)
    return spans


def simplefilter_lines(with_node):
    """Lines of `warnings.simplefilter("ignore", SyntaxWarning)` inside the
    `with warnings.catch_warnings():` block."""
    out = []
    for stmt in with_node.body:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            call = stmt.value
            if (isinstance(call.func, ast.Attribute) and call.func.attr == "simplefilter"
                    and isinstance(call.func.value, ast.Name)
                    and call.func.value.id == "warnings"):
                args = [ast.literal_eval(a) if isinstance(a, ast.Constant) else ast.unparse(a)
                        for a in call.args]
                out.append((stmt.lineno, args))
    return out


def census(text):
    tree = ast.parse(text)
    spans = catch_warnings_spans(tree)
    rows = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "ast"
                and node.func.attr in ("parse", "literal_eval")):
            holder = None
            for w in spans:
                if w.lineno <= node.lineno <= (w.end_lineno or w.lineno):
                    holder = w
            sf = simplefilter_lines(holder) if holder is not None else []
            rows.append({
                "line": node.lineno,
                "call": ast.unparse(node),
                "func": enclosing_function(tree, node),
                "in_with": holder is not None,
                "simplefilter": [a for _, args in sf for a in args
                                 if isinstance(a, str) and a == "ignore"],
            })
    rows.sort(key=lambda r: r["line"])
    return rows


def run_tests(module_copy: Path, label: str):
    tmp = module_copy.parent
    runner = tmp / "_qaqc_runner.py"
    runner.write_text(RUNNER, encoding="utf-8", newline="\n")
    proc = subprocess.run(
        [sys.executable, str(runner), str(module_copy), str(TESTS)],
        capture_output=True, text=True, encoding="utf-8",
    )
    out = proc.stdout + proc.stderr
    print(f"-- {label}")
    for line in out.splitlines():
        if ": PASS" in line or ": FAIL" in line or line.startswith("TOTAL_FAILS"):
            print("   " + line)
    if proc.returncode != 0:
        print("   RUNNER_EXIT", proc.returncode, proc.stderr.strip()[:300])
    verdicts = {}
    for line in out.splitlines():
        if ": PASS" in line or ": FAIL" in line:
            name, rest = line.split(": ", 1)
            verdicts[name] = rest.split()[0]
    return verdicts


def main():
    print("=" * 78)
    print("1. INDEPENDENT AST CENSUS of the delivered module")
    print("=" * 78)
    text = MODULE.read_text(encoding="utf-8")
    rows = census(text)
    for r in rows:
        print(f"  module:{r['line']:>5}  {r['func']:<28} {r['call']:<32}"
              f" with={r['in_with']} simplefilter={r['simplefilter']}")
    note(len(rows) == 6, f"census has exactly 6 static ast calls (observed {len(rows)})")
    note(all(r["in_with"] for r in rows), "every static ast call sits inside a warnings.catch_warnings() span")
    note(all(r["simplefilter"] for r in rows),
         "every static ast call's enclosing block carries simplefilter('ignore', SyntaxWarning)")
    funcs = sorted({r["func"] for r in rows})
    print("  census by function:", {f: sum(1 for r in rows if r['func'] == f) for f in funcs})

    print()
    print("=" * 78)
    print("2. RECONSTRUCTION FIDELITY (iter-1 state vs base 84ded81)")
    print("=" * 78)
    base_text = subprocess.run(
        ["git", "show", f"{BASE}:gemma_dataset_harvester.py"],
        cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    base_lines = base_text.splitlines()
    cur_lines = text.splitlines()
    # (a) the base versions of the two functions must contain the UNWRAPPED
    #     parse statement -> the iter-1 state at those sites == the base state.
    for name, unwrapped in (("slice_python_functions", SITE5_UNWRAPPED),
                            ("_python_deprecation_reasons", SITE6_UNWRAPPED)):
        b = func_text(base_lines, name)
        note(b is not None and unwrapped.strip() in b,
             f"base 84ded81 {name}() contains the UNWRAPPED parse line "
             f"(so iter-1 == base at that site)")
    # (b) my reconstruction of the iter-1 state (revert both wraps) must be
    #     byte-identical to the base at those two functions.
    recon = text
    for block, unwrapped in ((SITE5_BLOCK, SITE5_UNWRAPPED), (SITE6_BLOCK, SITE6_UNWRAPPED)):
        note(recon.count(block) == 1, "wrap block present exactly once (drift guard)")
        recon = recon.replace(block, unwrapped)
    recon_lines = recon.splitlines()
    for name in ("slice_python_functions", "_python_deprecation_reasons"):
        note(func_text(recon_lines, name) == func_text(base_lines, name),
             f"reconstructed iter-1 {name}() is BYTE-IDENTICAL to base 84ded81")
    # (c) the except SyntaxError arms of the CURRENT file must equal the base
    #     arms byte-for-byte.
    for name in ("slice_python_functions", "_python_deprecation_reasons"):
        b = func_text(base_lines, name).splitlines()
        c = func_text(cur_lines, name).splitlines()
        arms_b = [l for l in b if l.strip().startswith("except SyntaxError")
                  or l.strip().startswith("return [f\"SyntaxError")]
        arms_c = [l for l in c if l.strip().startswith("except SyntaxError")
                  or l.strip().startswith("return [f\"SyntaxError")]
        note(arms_b == arms_c and len(arms_c) > 0,
             f"{name}(): except-SyntaxError arm lines byte-identical to base "
             f"({arms_c})")
        # the parse statement itself: only the indentation may differ
        pb = [l for l in b if "ast.parse" in l]
        pc = [l for l in c if "ast.parse" in l]
        note([l.strip() for l in pb] == [l.strip() for l in pc],
             f"{name}(): the ast.parse statement text is unchanged (indent only)")

    print()
    print("=" * 78)
    print("3. MUTATIONS ON COPIES (the checkout is never modified)")
    print("=" * 78)
    with tempfile.TemporaryDirectory(prefix="lg1iter2-qaqc-") as td:
        tmp = Path(td)

        def copy(name, src):
            p = tmp / name
            p.write_text(src, encoding="utf-8", newline="\n")
            return p

        # A — falsification at the reconstructed iter-1 state
        v = run_tests(copy("m_iter1.py", recon), "A: reconstructed iter-1 state (both sites unwrapped)")
        note(set(v.values()) == {"FAIL"},
             f"A: all 4 new tests FAIL at the reconstructed iter-1 state ({v})")

        # B — unwrap site 5 only (QAQC M3 mirror)
        m5 = text.replace(SITE5_BLOCK, SITE5_UNWRAPPED)
        v = run_tests(copy("m_site5.py", m5), "B: site 5 (slice_python_functions) unwrapped")
        note(v.get("test_iter2_slice_python_functions_zero_leak") == "FAIL",
             "B: the site-5 zero-leak test FAILS")
        note(v.get("test_every_static_ast_site_is_locally_suppressed") == "FAIL",
             "B: the structural claim pin FAILS")
        note(v.get("test_all_six_static_sites_zero_total_leaks") == "FAIL",
             "B: the behavioral six-site pin FAILS")
        note(v.get("test_iter2_python_deprecation_reasons_zero_leak") == "PASS",
             "B: the site-6 test stays GREEN (per-site sensitivity)")

        # C — unwrap site 6 only
        m6 = text.replace(SITE6_BLOCK, SITE6_UNWRAPPED)
        v = run_tests(copy("m_site6.py", m6), "C: site 6 (_python_deprecation_reasons) unwrapped")
        note(v.get("test_iter2_python_deprecation_reasons_zero_leak") == "FAIL",
             "C: the site-6 zero-leak test FAILS")
        note(v.get("test_every_static_ast_site_is_locally_suppressed") == "FAIL",
             "C: the structural claim pin FAILS")
        note(v.get("test_all_six_static_sites_zero_total_leaks") == "FAIL",
             "C: the behavioral six-site pin FAILS")
        note(v.get("test_iter2_slice_python_functions_zero_leak") == "PASS",
             "C: the site-5 test stays GREEN (per-site sensitivity)")

        # D — keep the with-block, drop only the simplefilter (suppression gutted)
        gut = text.replace(
            '        with warnings.catch_warnings():\n'
            '            warnings.simplefilter("ignore", SyntaxWarning)\n'
            '            tree = ast.parse(source_code)\n',
            '        with warnings.catch_warnings():\n'
            '            tree = ast.parse(source_code)\n')
        v = run_tests(copy("m_nofilter.py", gut), "D: site 5 with-block kept, simplefilter removed")
        note(v.get("test_iter2_slice_python_functions_zero_leak") == "FAIL",
             "D: the behavioral pin catches a gutted suppression "
             f"(observed {v.get('test_iter2_slice_python_functions_zero_leak')})")
        note(v.get("test_every_static_ast_site_is_locally_suppressed") == "PASS",
             "D: OBSERVATION — the structural pin alone does NOT see a missing "
             "simplefilter (only the behavioral pins do)")

        # E — a FUTURE 7th unsuppressed static site must fail the suite
        inj = text + (
            "\n\ndef _qaqc_injected_future_site(src):\n"
            "    return ast.parse(src)\n"
        )
        v = run_tests(copy("m_seventh.py", inj), "E: a future 7th static ast site injected")
        note(v.get("test_every_static_ast_site_is_locally_suppressed") == "FAIL",
             "E: a future unsuppressed static site FAILS the structural pin")
        note(v.get("test_all_six_static_sites_zero_total_leaks") == "PASS",
             "E: OBSERVATION — the behavioral pin cannot see a site it does not "
             "exercise (the structural pin is the guard for future sites)")

        # F — honest control
        v = run_tests(copy("m_honest.py", text), "F: honest (unmutated) module copy")
        note(set(v.values()) == {"PASS"}, f"F: honest tree — all 4 new tests PASS ({v})")

    print()
    print("=" * 78)
    print("4. FILTER-STATE SEMANTICS (does catch_warnings preserve the outer filter?)")
    print("=" * 78)
    with warnings.catch_warnings(record=True) as outer:
        warnings.simplefilter("always")
        with warnings.catch_warnings():
            warnings.warn("probe", SyntaxWarning)
        inner_recorded = len([w for w in outer if issubclass(w.category, SyntaxWarning)])
    print("  warnings recorded inside a nested catch_warnings:", inner_recorded)
    note(inner_recorded == 1,
         "the outer 'always' filter survives a nested catch_warnings() "
         "(so a missing simplefilter really does leak into the test)")

    print()
    print("=" * 78)
    print("VERIFY RESULT:", "PASS" if not FAILURES else "FAIL")
    for f in FAILURES:
        print("  !!", f)
    print("=" * 78)
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    raise SystemExit(main())
