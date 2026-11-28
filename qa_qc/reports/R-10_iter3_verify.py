"""QAQC R-10 iter-3 scoped checks: class completeness + end-to-end hash stability."""
import hashlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import ast
import gemma_dataset_harvester as gh

fails = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        fails.append(name)


# ---- class completeness: Unicode line separators that splitlines() would over-split
def two_fn(sep):
    return ("def a():\n    x = 1\n    y = 2\n    return x + y\n" + sep +
            "\ndef b():\n    y = 2\n    z = 3\n    return y + z\n")


for label, sep in (("U+2028 line separator", "\u2028"), ("U+0085 NEXT LINE", "\x85"),
                   ("form feed U+000C", "\x0c"), ("vertical tab U+000B", "\x0b")):
    src = two_fn(sep)
    try:
        ast.parse(src)
        parses = True
    except SyntaxError as exc:
        parses = f"SyntaxError({exc})"
    got = gh.slice_python_functions(src)
    print(f"[NOTE] separator {label}: tokenizer_accepts={parses} slices={len(got)} headers={[h for h, _ in got]}")
    if parses is True:
        check(f"separator {label}: both functions sliced, no body mangling",
              len(got) == 2 and [h for h, _ in got] == ["def a():", "def b():"]
              and "return x + y" in got[0][1] and "return y + z" in got[1][1])
    else:
        check(f"separator {label}: illegal in source -> safe []", got == [])

# ---- end-to-end hash stability: CR-only raw-code row vs LF twin
raw_schema = {"accept": True, "target_col": "content", "header_col": None,
              "test_col": None, "is_raw_code_file": True}
lf_src = ("@cached\n"
          "def f(x):\n"
          "    a = 1\n"
          "    b = 2\n"
          "    return a + b\n")
cr_src = lf_src.replace("\n", "\r")
crlf_src = lf_src.replace("\n", "\r\n")
outs = {}
for label, src in (("LF", lf_src), ("CR", cr_src), ("CRLF", crlf_src)):
    recs = gh.normalize_row({"content": src}, "python", "org/ds", raw_schema)
    outs[label] = recs
    print(f"[NOTE] {label}: records={len(recs)} hashes={[hashlib.sha256(r['full_code'].encode()).hexdigest()[:16] for r in recs]}")

lf_h = [hashlib.sha256(r["full_code"].encode()).hexdigest() for r in outs["LF"]]
cr_h = [hashlib.sha256(r["full_code"].encode()).hexdigest() for r in outs["CR"]]
crlf_h = [hashlib.sha256(r["full_code"].encode()).hexdigest() for r in outs["CRLF"]]
check("(hash) CR-only raw-code row yields the same record count and content hash as LF/CRLF twins",
      len(outs["LF"]) == len(outs["CR"]) == len(outs["CRLF"]) == 1 and lf_h == cr_h == crlf_h,
      f"lf={lf_h} cr={cr_h} crlf={crlf_h}")
check("(hash) record fields are byte-identical across line endings (decorator retained, header clean)",
      outs["LF"][0]["header"] == outs["CR"][0]["header"] == outs["CRLF"][0]["header"] == "def f(x):"
      and outs["LF"][0]["full_code"] == outs["CR"][0]["full_code"] == outs["CRLF"][0]["full_code"]
      and outs["LF"][0]["full_code"].startswith("@cached\ndef f(x):"),
      f"lf_full={outs['LF'][0]['full_code']!r}")

# ---- bonus claim: splitlines' Unicode-class breaks inside strings/comments no longer over-split
unicode_cases = {
    "U+2028 inside docstring": 'def f():\n    """doc \u2028 more"""\n    a = 1\n    return a\n',
    "U+0085 inside comment": "def f():\n    # note \x85 here\n    a = 1\n    b = 2\n    return a + b\n",
    "vertical tab inside string": 'def f():\n    s = "a\x0bb"\n    a = 1\n    b = 2\n    return s + str(a + b)\n',
}
for label, usrc in unicode_cases.items():
    got = gh.slice_python_functions(usrc)
    ok = (len(got) == 1 and "\r" not in got[0][1] and got[0][0] != got[0][1]
          and "return" in got[0][1] and got[0][0].startswith("def f():")
          and usrc.count("\u2028") + usrc.count("\x85") + usrc.count("\x0b") == got[0][1].count("\u2028") + got[0][1].count("\x85") + got[0][1].count("\x0b"))
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: slices={len(got)} header={got[0][0]!r} full={got[0][1]!r}" if got
          else f"[FAIL] {label}: no slice")
    if not ok:
        fails.append(label)

print(f"\nFAILURES: {len(fails)}")
sys.exit(1 if fails else 0)