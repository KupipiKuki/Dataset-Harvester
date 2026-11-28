import io, sys, re, subprocess
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
mod = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
lines = mod.split("\n")

print("### RC1 region boundaries (are they prose-only?)")
anchors = {
    "R1 module docstring": "Per-category config wiring (R-11, M-2 closed)",
    "R2 derive_max_chars block comment": "R-11 (M-2): per-category `seq_len` -> record-size budget (max_chars).",
    "R3 validate_config docstring": "Decisions recorded by R-11 (M-2: every config key is now read by",
}
for label, a in anchors.items():
    i = next(k for k, l in enumerate(lines) if a in l)
    print(f"  {label}: anchor at line {i+1}")
    for k in range(max(0, i - 3), min(len(lines), i + 3)):
        print(f"      {k+1}: {lines[k][:120]}")

print()
print("### every line inside the three RC1 regions is prose (comment/docstring)?")
r1 = [k for k, l in enumerate(lines) if "Per-category config wiring" in l][0]
r2 = [k for k, l in enumerate(lines) if "R-11 (M-2): per-category `seq_len`" in l][0]
r3 = [k for k, l in enumerate(lines) if "Decisions recorded by R-11" in l][0]
r2_start = r2
while not lines[r2_start].startswith("# ---"):
    r2_start -= 1
r2_end = r2
while not lines[r2_end].startswith("# ---"):
    r2_end += 1
r3_end = r3
while "- Unknown keys are ERRORS" not in lines[r3_end]:
    r3_end += 1
regions = [("R1", r1 - 6, r1 + 14), ("R2", r2_start, r2_end + 1), ("R3", r3, r3_end)]
for name, s, e in regions:
    print(f"  {name}: lines {s+1}..{e}")
    bad = [(k + 1, lines[k]) for k in range(s, min(e, len(lines)))
           if lines[k].strip() and not lines[k].lstrip().startswith("#")
           and not lines[k].lstrip().startswith("-")
           and not lines[k].lstrip().startswith('"')
           and not lines[k].lstrip().startswith("`")]
    for k, l in bad:
        print(f"      NON-PROSE {k}: {l[:130]}")

print()
print("### test-file hygiene: skips / xfails / tautologies")
t = (REPO / "tests" / "test_remediation_r11.py").read_text(encoding="utf-8")
for pat in ["pytest.skip", "pytest.xfail", "@pytest.mark.skip", "@pytest.mark.xfail",
            "assert True", "pass  #", "TODO", "FIXME"]:
    n = t.count(pat)
    print(f"  {pat}: {n}")

print()
print("### _shipped_cfg helper: does it read the REAL shipped yaml?")
m = re.search(r"def _shipped_cfg.*?(?=\n\ndef |\n\n@|\n\nclass )", t, re.S)
print(m.group(0) if m else "NOT FOUND")
m2 = re.search(r"QA_MAP\s*=.*?\n", t, re.S)
print("QA_MAP:", m2.group(0) if m2 else "NOT FOUND")

print()
print("### assertion census of the r11 file")
funcs = re.split(r"^def ", t, flags=re.M)[1:]
nassert = sum(len(re.findall(r"^\s+assert\b", f, re.M)) for f in funcs)
print(f"  test functions: {len(funcs)} ; assert statements: {nassert}")

print()
print("### git scope (final)")
print(subprocess.run(["git", "status", "--porcelain", "--untracked-files=normal"],
                     capture_output=True, text=True).stdout)
