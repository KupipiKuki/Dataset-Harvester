"""QAQC R-10 iteration 2 scoped verification (verifier-written; no source edits).

  rc1: docstring prefix wording is truthful; no header-alone-prefix claim anywhere
  rc2: split("\\n") replacement fixes splitlines loss beyond form feeds (\\x0b, \\x1c),
       preserves string-literal form feeds, CRLF byte-parity, trailing-empty safety,
       and does not regress bare-CR sources
  fence: the three other splitlines readers untouched; falsification of the 3 new tests
Run: python qa_qc/reports/R-10_iter2_verify.py
"""
import ast
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = str(Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO)

import gemma_dataset_harvester as gh  # noqa: E402

FAILS = []
NOTES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        FAILS.append(f"{name}: {detail}")
    return cond


def note(msg):
    NOTES.append(msg)
    print(f"[NOTE] {msg}")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="r10b_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # ================= RC1
    src = Path(REPO, "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    doc = src[src.index('def slice_python_functions('):src.index("    try:\n        tree = ast.parse(source_code)")]
    check(
        "(rc1) corrected sentence present, header-alone-prefix claim removed",
        "The decorators + header therefore remain" in doc
        and "a strict prefix of full_code; the header itself anchors at the" in doc
        and "The header therefore remains a strict prefix" not in doc,
        f"prefix_lines={[ln.strip() for ln in doc.splitlines() if 'prefix' in ln]}",
    )
    header_alone_hits = [
        (i + 1, ln.strip()) for i, ln in enumerate(src.splitlines())
        if "prefix" in ln and "header" in ln.lower()
        and "decorators + header" not in ln
        and "header itself anchors" not in ln
    ]
    check("(rc1) no other module line claims a header-alone prefix", not header_alone_hits,
          f"hits={header_alone_hits}")
    # semantics behind the wording
    s = "@deco(a=1)\ndef f(x: int) -> int:\n    \"\"\"Doc.\"\"\"\n    return x\n"
    h, f = gh.slice_python_functions(s)[0]
    check(
        "(rc1) reality: 'decorators + header' is a strict prefix; header excludes decorators",
        f.startswith("@deco(a=1)\n" + h) and "@deco" not in h and not f.startswith(h),
        f"dec+header_prefix={f.startswith('@deco(a=1)' + chr(10) + h)} header_alone_prefix={f.startswith(h)}",
    )

    # ================= RC2: your ff probe (re-run)
    ff_src = ("def a():\n    x = 1\n    y = 2\n    return x + y\n\x0c\ndef b():\n    y = 2\n    z = 3\n    return y + z\n")
    ff_sliced = gh.slice_python_functions(ff_src)
    check("(rc2) original form-feed page-break case: two slices, bodies intact",
          len(ff_sliced) == 2 and [hh for hh, _ in ff_sliced] == ["def a():", "def b():"]
          and "return x + y" in ff_sliced[0][1] and "return y + z" in ff_sliced[1][1],
          f"n={len(ff_sliced)}")

    def two_fn(sep: str):
        return ("def a():\n    x = 1\n    y = 2\n    return x + y\n" + sep +
                "\ndef b():\n    y = 2\n    z = 3\n    return y + z\n")

    # ================= RC2: legal-vs-illegal terminator classes (corrected premise)
    # Only \x0c (form feed) is LEGAL Python whitespace among the splitlines terminators;
    # \x0b / \x1c-\x1e are rejected by the tokenizer, so such sources can never parse.
    illegal_ok = True
    for label, sep in (("vertical tab \\x0b", "\x0b"), ("file separator \\x1c", "\x1c")):
        source = two_fn(sep)
        try:
            ast.parse(source)
            parses = True
        except SyntaxError:
            parses = False
        got = gh.slice_python_functions(source)
        note(f"(rc2) separator {label}: tokenizer_accepts={parses} (illegal in Python source) slices={len(got)}")
        illegal_ok = illegal_ok and parses is False and got == []
    check(
        "(rc2) non-Python terminator characters cannot reach the slicer (tokenizer rejects them; safe [])",
        illegal_ok,
    )

    # ================= RC2: form feed inside a body string literal survives
    src_ff_str = 'def f():\n    s = "a\x0cb"\n    t = "c\x1cd"\n    return s + t\n'
    sliced_fs = gh.slice_python_functions(src_ff_str)
    hh, fc = (sliced_fs[0] if sliced_fs else ("", ""))
    check(
        "(rc2) \\f / \\x1c inside body string literals survive byte-exactly (no newline injection)",
        len(sliced_fs) == 1 and '\\x0c' not in fc.replace("\x0c", "") and "a\x0cb" in fc and "c\x1cd" in fc
        and len(fc.split("\n")) == 4,
        f"full={fc!r}",
    )

    # ================= RC2: CRLF parity (decorated + async), hash stability
    lf = ("import functools\n"
          "@functools.wraps(fn)\n"
          "async def fetch(session, url):\n"
          '    """Fetch."""\n'
          "    async with session.get(url) as r:\n"
          "        return await r.text()\n")
    crlf = lf.replace("\n", "\r\n")
    lf_out = gh.slice_python_functions(lf)
    crlf_out = gh.slice_python_functions(crlf)
    check(
        "(rc2) CRLF source slices byte-identical to its LF twin (decorated + async), no \\r in fields",
        crlf_out == lf_out and len(lf_out) == 1
        and "\r" not in lf_out[0][1] and "\r" not in lf_out[0][0]
        and hashlib.sha256(json.dumps(crlf_out).encode()).hexdigest()
        == hashlib.sha256(json.dumps(lf_out).encode()).hexdigest(),
        f"equal={crlf_out == lf_out}",
    )
    # and the content hash that drives split ownership is stable across line endings
    check(
        "(rc2) record content hash is line-ending stable (ownership/dedup/presence unaffected)",
        hashlib.sha256(crlf_out[0][1].encode()).hexdigest() == hashlib.sha256(lf_out[0][1].encode()).hexdigest(),
    )

    # ================= RC2: trailing empty element safety
    ends_at_last = "def f():\n    a = 1\n    b = 2\n    return a + b"
    ends_nl = ends_at_last + "\n"
    try:
        a_sliced = gh.slice_python_functions(ends_at_last)
        b_sliced = gh.slice_python_functions(ends_nl)
        err = None
    except Exception as exc:  # noqa: BLE001
        a_sliced, b_sliced, err = [], [], f"{type(exc).__name__}: {exc}"
    check(
        "(rc2) newline-terminated source ending at the last line slices fully (no index error)",
        err is None and len(a_sliced) == 1 and b_sliced == a_sliced,
        f"err={err} no_nl={len(a_sliced)} with_nl={len(b_sliced)}",
    )

    # ================= RC2: bare-CR (\r-only) regression check — all shapes
    bare_cases = {
        "decorated bare-CR": "@dec\rdef f():\r    a = 1\r    b = 2\r    return a + b\r",
        "undecorated bare-CR": "def f():\r    a = 1\r    b = 2\r    return a + b\r",
        "two functions bare-CR": ("def a():\r    x = 1\r    y = 2\r    return x + y\r"
                                  "def b():\r    y = 2\r    z = 3\r    return y + z\r"),
        "mixed CRLF+CR": "@dec\r\ndef f():\r    a = 1\r    b = 2\r    return a + b\r",
    }
    wt = Path(tempfile.gettempdir()) / "r10b_base"
    if wt.exists():
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=REPO, capture_output=True)
    subprocess.run(["git", "worktree", "add", str(wt), "1fc57b5"], cwd=REPO, capture_output=True)
    probe_script = wt / "_barecr.py"
    probe_script.write_text(
        "import json, sys\n"
        "sys.path.insert(0, {!r})\n"
        "import gemma_dataset_harvester as gh\n"
        "print(json.dumps(gh.slice_python_functions(json.loads(sys.stdin.read()))))\n".format(str(wt)),
        encoding="utf-8",
    )
    bare_results = {}
    for label, b_src in bare_cases.items():
        try:
            new = gh.slice_python_functions(b_src)
            new_err = None
        except Exception as exc:  # noqa: BLE001
            new, new_err = [], f"{type(exc).__name__}: {exc}"
        old = json.loads(subprocess.run([sys.executable, str(probe_script)], input=json.dumps(b_src),
                                        capture_output=True, text=True, timeout=120).stdout.strip())
        sane = all(hd and hd != fc for hd, fc in new)
        bare_results[label] = {"new": len(new), "old": len(old), "err": new_err, "sane": sane}
    note(f"(rc2) bare-CR shapes (new vs pre-fix): {bare_results}")
    check(
        "(rc2) \\r-only sources are not a regression (>= pre-fix slice count, sane header!=full_code)",
        all(r["new"] >= r["old"] and r["sane"] and r["err"] is None for r in bare_results.values()),
        f"results={bare_results}",
    )

    # ================= FENCE: other splitlines readers untouched
    diff = subprocess.run(["git", "diff", "1fc57b5", "--", "gemma_dataset_harvester.py"],
                          cwd=REPO, capture_output=True, text=True).stdout
    touched_new = [
        ln for ln in diff.splitlines()
        if ln.startswith("+") and ".splitlines()" in ln and not ln.lstrip("+ ").startswith("#")
    ]
    check(
        "(fence) no new splitlines call was added/changed outside the slice function",
        len(touched_new) == 0,
        f"added_splitlines_lines={touched_new}",
    )
    sl_sites = [i + 1 for i, ln in enumerate(src.splitlines()) if ".splitlines()" in ln]
    note(f"(fence) remaining .splitlines() readers (untouched, R-16 scope): lines {sl_sites}")

    # ================= FALSIFICATION: 3 new tests fail pre-fix, fences pass both sides
    import shutil
    shutil.copy(Path(REPO, "tests", "test_remediation_r10.py"), wt / "tests" / "test_remediation_r10.py")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r10.py", "-q",
         "-k", "form_feed or crlf_source"],
        cwd=str(wt), capture_output=True, text=True, timeout=300,
    )
    tail = [ln for ln in (proc.stdout + proc.stderr).splitlines() if ln.strip()][-6:]
    check(
        "(falsification) the three new RC2 tests fail at 1fc57b5",
        proc.returncode != 0 and "3 failed" in " ".join(tail),
        f"tail={tail}",
    )
    proc2 = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_remediation_r10.py", "-q",
         "-k", "signature_unchanged or byte_identical_to_pre_r10"],
        cwd=str(wt), capture_output=True, text=True, timeout=300,
    )
    check(
        "(falsification) the two fence pins still pass on the pre-fix side (by design)",
        proc2.returncode == 0, f"rc={proc2.returncode} tail={proc2.stdout.strip().splitlines()[-1:]}",
    )
    proc3 = subprocess.run([sys.executable, "-m", "pytest", "tests/test_remediation_r10.py", "-q"],
                           cwd=str(wt), capture_output=True, text=True, timeout=300)
    line = [ln for ln in proc3.stdout.splitlines() if "failed" in ln or "passed" in ln][-1:]
    note(f"(falsification) full r10 suite at 1fc57b5: {line}")

    # ================= iter-1 test comment (coder's non-change note)
    test_src = Path(REPO, "tests", "test_remediation_r10.py").read_text(encoding="utf-8")
    check(
        "(note) the untouched '# prefix coherence' comment annotates a true substring check",
        "# Strict-prefix coherence: full_code = decorators + header + rest." in test_src
        and 'full_code.startswith("@deco(a=1)\\n" + header)' in test_src,
    )

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())