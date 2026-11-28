"""R-11 iteration-3 QAQC verifier, part 2.

  G1  probe_findings.py per-line vs the iteration-2 baseline (UTF-16 + mojibake)
  G2  pyflakes over module + tests + qa_qc
  G3  test-ID census: 100 -> 102, exactly 2 additions, nothing removed
  G4  RC2 mutation falsification (CHARS_PER_SEQ_TOKEN 4->5, shipped seq_len 256->512/257)
  G5  regression subsets (r7 strategy pin, r9 validator predecessor, r13 cache)
  G6  re-run of the iteration-2 7-mutation matrix (assertion-weakening detector)
  G7  the declared adjacency docstring reword: docstring-only?
All scratch work happens outside the repository.
"""
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "qa_qc" / "reports"
SCRATCH = Path(os.environ.get("TEMP", ".")) / "opencode" / "R11_iter3"
SCRATCH.mkdir(parents=True, exist_ok=True)

FAILURES = []
NOTES = []


def say(l=""):
    print(l, flush=True)


def check(cond, label, detail=""):
    if not cond:
        FAILURES.append(f"{label} :: {detail}")
    say(f"[{'PASS' if cond else 'FAIL'}] {label}" + (f" :: {detail}" if detail else ""))
    return bool(cond)


def note(l):
    NOTES.append(l)
    say(f"[NOTE] {l}")


def run(cmd, cwd=None, env=None):
    e = dict(os.environ)
    e["PYTHONIOENCODING"] = "utf-8"
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    if env:
        e.update(env)
    return subprocess.run(cmd, cwd=str(cwd or REPO), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=e)


def decode_artifact(p):
    raw = Path(p).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        txt = raw.decode("utf-16")
    else:
        txt = raw.decode("utf-8-sig")
    for codec in ("cp437", "cp1252", "latin-1"):
        try:
            cand = txt.encode(codec).decode("utf-8")
        except Exception:  # noqa: BLE001
            continue
        if "\ufffd" not in cand and "\u0393" not in cand:
            return cand
    return txt


say("=" * 78)
say("R-11 ITERATION 3 - QAQC VERIFIER (part 2)")
say("=" * 78)

# ---------------------------------------------------------------- G1 probes
say()
say("### G1. probes")
p = run([sys.executable, "qa_qc/probe_findings.py"])
probe_out = p.stdout
(REPORTS / "R-11_iter3_probe_out.txt").write_bytes(probe_out.encode("utf-8"))
probe_lines = [l for l in probe_out.split("\n") if l.startswith("[INFO]") or l.startswith("[BUG-CONFIRMED]")]
say(f"  exit code (ignored by mandate): {p.returncode}")
say(f"  per-probe lines: {len(probe_lines)}")
for l in probe_lines:
    say("   " + l[:150])
info = [l for l in probe_lines if l.startswith("[INFO]")]
bug = [l for l in probe_lines if l.startswith("[BUG-CONFIRMED]")]
check(len(info) == 13, "G1.1 13 INFO probe lines", str(len(info)))
check(not bug, "G1.2 0 BUG-CONFIRMED probe lines", str(bug))

base_txt = decode_artifact(REPORTS / "R-11_iter2_probe_out.txt")
base_lines = [l.rstrip("\r") for l in base_txt.split("\n")
              if l.startswith("[INFO]") or l.startswith("[BUG-CONFIRMED]")]
say(f"  iteration-2 baseline probe lines: {len(base_lines)}")
same = base_lines == probe_lines
if not same:
    say("  DIFFERS:")
    for a, b in zip(base_lines, probe_lines):
        if a != b:
            say(f"    base: {a!r}")
            say(f"    cur : {b!r}")
check(same, "G1.3 probe per-line output byte-identical to the iteration-2 baseline",
      "differs" if not same else "")

# ---------------------------------------------------------------- G2 pyflakes
say()
say("### G2. pyflakes")
pf = run([sys.executable, "-m", "pyflakes", "gemma_dataset_harvester.py", "tests", "qa_qc"])
say(f"  rc={pf.returncode}")
say("  stdout: " + (pf.stdout.strip() or "(empty)"))
say("  stderr: " + (pf.stderr.strip() or "(empty)"))
check(pf.returncode == 0 and not pf.stdout.strip(),
      "G2.1 pyflakes: zero findings over module + tests + qa_qc",
      (pf.stdout + pf.stderr).strip()[:400])

# ---------------------------------------------------------------- G3 test census
say()
say("### G3. test-ID census (r11 file)")
col = run([sys.executable, "-m", "pytest", "tests/test_remediation_r11.py", "--collect-only", "-q",
           "-p", "no:cacheprovider"])
cur_ids = [ln.split("::")[-1].strip() for ln in col.stdout.split("\n")
           if ln.startswith("tests/test_remediation_r11.py::")]
say(f"  current r11 collected ids: {len(cur_ids)}")
check(len(cur_ids) == 102, "G3.1 r11 file collects 102 tests (100 + 2 new)", str(len(cur_ids)))

NEW16 = [
    "test_non_string_top_level_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_top_level_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_top_level_key_is_a_config_error_not_a_crash[None]",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_harvester_key_is_a_config_error_not_a_crash[None]",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_local_llm_key_is_a_config_error_not_a_crash[None]",
    "test_non_string_category_key_is_a_config_error_not_a_crash[42]",
    "test_non_string_category_key_is_a_config_error_not_a_crash[False]",
    "test_non_string_category_key_is_a_config_error_not_a_crash[None]",
    "test_run_with_a_non_string_key_raises_config_error_not_a_crash",
    "test_apply_drops_stale_entries_for_categories_removed_from_the_config",
    "test_verifierless_apply_restores_the_exact_import_time_snapshot",
    "test_run_with_category_removed_from_config_drops_its_stale_strategy",
]
NEW2 = [
    "test_shipped_seq_len_disclosure_budget_is_1024_for_every_category",
    "test_shipped_budget_boundary_through_normalize_row",
]
cur_set = set(cur_ids)
check(all(t in cur_set for t in NEW16), "G3.2 all 16 iteration-2 additions still present")
check(all(t in cur_set for t in NEW2), "G3.3 both iteration-3 additions present")

# iteration-1 census (71 ids) + the 13 registry parametrisations
census_raw = (REPORTS / "R-11_iter1_pre_r11_results.txt").read_bytes()
cen_txt = census_raw.decode("utf-16") if census_raw[:2] in (b"\xff\xfe", b"\xfe\xff") else census_raw.decode("utf-8-sig")
cen_ids = []
for line in cen_txt.split("\n"):
    line = line.strip()
    for tag in ("PASSED ", "FAILED "):
        if line.startswith(tag):
            tid = line[len(tag):].split("::")[-1].strip().split(" - ")[0].strip()
            cen_ids.append(tid)
            break
EXTRA = {
    "test_each_category_key_has_a_live_read_in_code": ["modality", "search_query", "seq_len", "verifier"],
    "test_each_harvester_key_has_a_live_read_in_code": ["eval_holdout_ratio", "license_allowlist",
                                                       "license_missing_policy", "local_llm",
                                                       "max_samples_per_dataset", "output_dir",
                                                       "state_db", "top_k"],
    "test_each_local_llm_key_has_a_live_read_in_code": ["api_key", "base_url", "model"],
    "test_each_top_level_key_has_a_live_read_in_code": ["categories", "harvester"],
}
exp1 = set()
for tid in cen_ids:
    if tid.endswith("[key0]"):
        base = tid[:-len("[key0]")]
        for prm in EXTRA.get(base, []):
            exp1.add(f"{base}[{prm}]")
    else:
        exp1.add(tid)
missing = sorted(exp1 - cur_set)
check(not missing, "G3.4 every iteration-1 test ID (84) still present (none renamed/deleted)",
      str(missing[:10]))
say(f"  iteration-1 expected set: {len(exp1)} ; current: {len(cur_ids)}")

# ---------------------------------------------------------------- G4 falsification
say()
say("### G4. RC2 mutation falsification (scratch copies; repo untouched)")


def scratch_tree(tag):
    d = SCRATCH / tag
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    (d / "tests").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / "gemma_dataset_harvester.py", d / "gemma_dataset_harvester.py")
    shutil.copy2(REPO / "categories.yaml", d / "categories.yaml")
    shutil.copy2(REPO / "tests" / "test_remediation_r11.py", d / "tests" / "test_remediation_r11.py")
    return d


def run_r11(d, extra=None, k=None):
    cmd = [sys.executable, "-m", "pytest", "tests/test_remediation_r11.py", "-q", "--tb=line",
           "-p", "no:cacheprovider"]
    if k:
        cmd += ["-k", k]
    return run(cmd, cwd=d)


# MUT-A: CHARS_PER_SEQ_TOKEN 4 -> 5  (target the ASSIGNMENT, not the comment)
d = scratch_tree("mut_chars")
src = (d / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
anchor_a = "\nCHARS_PER_SEQ_TOKEN = 4\n"
check(anchor_a in src, "G4.0 the CHARS_PER_SEQ_TOKEN assignment anchor is present", "anchor missing")
(d / "gemma_dataset_harvester.py").write_text(
    src.replace(anchor_a, "\nCHARS_PER_SEQ_TOKEN = 5\n", 1), encoding="utf-8")
r = run_r11(d)
say("  -- MUT-A: CHARS_PER_SEQ_TOKEN 4 -> 5")
say("     " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))
for l in r.stdout.splitlines():
    if l.startswith("FAILED") or "AssertionError" in l:
        say("     " + l[:190])
fails_a = [l for l in r.stdout.splitlines() if l.startswith("FAILED")]
check(any("test_shipped_seq_len_disclosure" in l for l in fails_a),
      "G4.1 MUT-A (constant 4->5) FAILS the disclosure test (msg names 1280!=1024 drift)",
      str(fails_a))
check(any("test_derive_max_chars_matrix" in l for l in fails_a),
      "G4.2 MUT-A also fails the pre-existing derivation matrix (independent numeric pin)",
      str(fails_a))

# MUT-B: shipped yaml seq_len 256 -> 512
d = scratch_tree("mut_yaml512")
y = (d / "categories.yaml").read_text(encoding="utf-8")
(d / "categories.yaml").write_text(y.replace("seq_len: 256", "seq_len: 512"), encoding="utf-8")
r = run_r11(d)
say("  -- MUT-B: shipped yaml seq_len 256 -> 512")
say("     " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))
for l in r.stdout.splitlines():
    if l.startswith("FAILED") or "AssertionError" in l:
        say("     " + l[:190])
fails_b = [l for l in r.stdout.splitlines() if l.startswith("FAILED")]
check(any("test_shipped_seq_len_disclosure" in l for l in fails_b),
      "G4.3 MUT-B (yaml 256->512) FAILS the disclosure test", str(fails_b))

# MUT-C: shipped yaml seq_len 256 -> 257 (tighter drift)
d = scratch_tree("mut_yaml257")
y = (d / "categories.yaml").read_text(encoding="utf-8")
(d / "categories.yaml").write_text(y.replace("seq_len: 256", "seq_len: 257"), encoding="utf-8")
r = run_r11(d)
say("  -- MUT-C: shipped yaml seq_len 256 -> 257")
say("     " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))
fails_c = [l for l in r.stdout.splitlines() if l.startswith("FAILED")]
for l in fails_c:
    say("     " + l[:190])
check(any("test_shipped_seq_len_disclosure" in l for l in fails_c),
      "G4.4 MUT-C (yaml 256->257) FAILS the disclosure test", str(fails_c))

# MUT-D: the secondary threshold constant 1.5 -> 2.0 (does the 1536 pin react?)
d = scratch_tree("mut_thresh")
src = (d / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
anchor = "if len(raw_target) > max_chars or (len(header) + len(raw_target)) > max_chars * 1.5:"
check(anchor in src, "G4.5 the secondary-threshold source line is present", "anchor missing")
(d / "gemma_dataset_harvester.py").write_text(
    src.replace(anchor, anchor.replace("max_chars * 1.5", "max_chars * 2.0"), 1), encoding="utf-8")
r = run_r11(d)
say("  -- MUT-D: secondary threshold 1.5 -> 2.0")
say("     " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))
fails_d = [l for l in r.stdout.splitlines() if l.startswith("FAILED")]
for l in fails_d:
    say("     " + l[:190])
check(any("test_shipped_budget_boundary" in l for l in fails_d),
      "G4.6 MUT-D (1.5 -> 2.0) FAILS the boundary test", str(fails_d))

# MUT-E: primary length comparison  >  ->  >=  (does the boundary test pin the
#         EXACT comparison at 1024/1025?)
d = scratch_tree("mut_ge")
src = (d / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
anchor_e = "if len(raw_target) > max_chars or (len(header) + len(raw_target)) > max_chars * 1.5:"
check(anchor_e in src, "G4.8 the primary length comparison anchor is present", "anchor missing")
(d / "gemma_dataset_harvester.py").write_text(
    src.replace(anchor_e, anchor_e.replace("len(raw_target) > max_chars", "len(raw_target) >= max_chars"), 1),
    encoding="utf-8")
r = run_r11(d)
say("  -- MUT-E: primary comparison > -> >=")
say("     " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))
fails_e = [l for l in r.stdout.splitlines() if l.startswith("FAILED")]
for l in fails_e:
    say("     " + l[:190])
check(any("test_shipped_budget_boundary" in l for l in fails_e),
      "G4.9 MUT-E (> -> >=) FAILS the boundary test (exact comparison pinned)", str(fails_e))

# CONTROL: unmutated scratch copy must be green
d = scratch_tree("control")
r = run_r11(d)
say("  -- CONTROL (unmutated scratch copy)")
say("     " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))
check(r.returncode == 0, "G4.7 CONTROL scratch copy is fully green", str(r.returncode))

# ---------------------------------------------------------------- G5 regressions
say()
say("### G5. regression subsets")
for f, kdesc in [("tests/test_remediation_r7.py", "r7 freshness strategy pin"),
                 ("tests/test_remediation_r9.py", "r9 validator predecessor / run()"),
                 ("tests/test_remediation_r13.py", "r13 schema-map cache")]:
    r = run([sys.executable, "-m", "pytest", f, "-q", "--tb=line", "-p", "no:cacheprovider"])
    last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    say(f"  {f}: {last}")
    check(r.returncode == 0, f"G5 {kdesc} green", last)

# r7 strategy pin specifically
r = run([sys.executable, "-m", "pytest", "tests/test_remediation_r7.py", "-q", "--tb=line",
         "-p", "no:cacheprovider", "-k", "strategy or registry or freshness"])
last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
say(f"  r7 strategy-focused subset: {last}")
check(r.returncode == 0, "G5.1 r7 strategy/registry subset green", last)

# r11 BEFORE r7 in one process (no state leakage from the new tests)
r = run([sys.executable, "-m", "pytest", "tests/test_remediation_r11.py", "tests/test_remediation_r7.py",
         "-q", "--tb=line", "-p", "no:cacheprovider"])
last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
say(f"  r11 THEN r7 in one process: {last}")
check(r.returncode == 0, "G5.2 r11 then r7 in one process green (no strategy-table leakage)", last)

# ---------------------------------------------------------------- G6 iter-2 mutation matrix
say()
say("### G6. iteration-2 7-mutation matrix re-run (assertion-weakening detector)")
r = run([sys.executable, str(REPORTS / "R-11_iter2_mutate.py")])
mut_txt = r.stdout
(REPORTS / "R-11_iter3_mutate_replay_out.txt").write_text(mut_txt, encoding="utf-8")

# compare the REACTION COUNTS with the iteration-2 recorded matrix
def reactions(txt):
    out = {}
    cur = None
    for line in txt.split("\n"):
        m = re.match(r"^(MU\d): (.*)$", line.strip())
        if m:
            cur = m.group(1)
            continue
        m2 = re.search(r"target tests: (\d+) ; FAILED cases: (\d+) ; tests that REACTED: (\d+) ; GREEN: (\d+)", line)
        if m2 and cur:
            out[cur] = tuple(int(x) for x in m2.groups())
    return out


base_mut_txt = decode_artifact(REPORTS / "R-11_iter2_mutate_out.txt")
base_react = reactions(base_mut_txt)
now_react = reactions(mut_txt)
say(f"  iteration-2 recorded matrix: {base_react}")
say(f"  iteration-3 replay matrix   : {now_react}")
check(base_react == now_react,
      "G6.1 the assertion-reaction matrix is IDENTICAL to the iteration-2 record (no assertion weakened)",
      f"base={base_react} now={now_react}")

# ---------------------------------------------------------------- G8 disclosure-prose drift
say()
say("### G8. is the DISCLOSURE PROSE itself pinned by a test?")
t = (REPO / "tests" / "test_remediation_r11.py").read_text(encoding="utf-8")
refs = [ph for ph in ("Per-category config wiring", "derive_max_chars) block comment",
                      "module docstring", "validate_config's recorded decisions")
        if ph in t]
say(f"  r11 test file references to the disclosure prose: {refs}")
prose_pinned = any(ph in t for ph in ("_MODULE_SOURCE", "inspect.getsource", "__doc__"))
say(f"  the r11 test file reads the module source/docstring: {prose_pinned}")
note("the disclosure NUMBERS are pinned through the code (derive_max_chars + constants + "
     "the shipped yaml), but the PROSE that states them is not asserted by any test -> "
     "a future prose edit could drift without a red test")

# ---------------------------------------------------------------- G9 raw-code path nuance
say()
say("### G9. python raw-code path: which length does the budget measure?")
import importlib.util as _ilu
spec = _ilu.spec_from_file_location("gh_it3", REPO / "gemma_dataset_harvester.py")
ghx = _ilu.module_from_spec(spec)
sys.modules["gh_it3"] = ghx
spec.loader.exec_module(ghx)
src_text = "def f():\n    return 1\n"
raw_target = src_text + ("# pad\n" * 300)   # > 1200 chars of raw target
raw_schema = {"target_col": "content", "header_col": None, "test_col": None,
              "is_raw_code_file": True}
r1024 = ghx.normalize_row({"content": raw_target}, "python", "d", raw_schema, max_chars=1024)
r1200 = ghx.normalize_row({"content": raw_target}, "python", "d", raw_schema, max_chars=1200)
say(f"  raw-code python row: raw target {len(raw_target)} chars")
say(f"    records kept at budget 1024: {len(r1024)} ; at budget 1200: {len(r1200)}")
note("in the python raw-code path the budget measures the SLICED full_code, not the raw "
     "target; the disclosure's 'targets of 1025-1200 chars are now DROPPED' clause is "
     "literally true for the generic path (header_col present) but not for that sub-path. "
     "Sub-path nuance -> flagged for the auditor, not a material falsity.")

# generic path (header_col present) counter-example check
gen_schema = {"target_col": "content", "header_col": "header", "test_col": None,
              "is_raw_code_file": False}
row = {"content": "x" * 1100, "header": ""}
g1024 = ghx.normalize_row(row, "physics", "d", gen_schema, max_chars=1024)
g1200 = ghx.normalize_row(row, "physics", "d", gen_schema, max_chars=1200)
say(f"  generic path: 1100-char target -> kept@1024={len(g1024)} kept@1200={len(g1200)}")
check(len(g1024) == 0 and len(g1200) == 1,
      "G9.1 generic path: the disclosed 1024/1200 drop is exactly as stated",
      f"{len(g1024)}/{len(g1200)}")

# ---------------------------------------------------------------- G7 adjacency docstring
say()
say("### G7. declared adjacency edit (docstring reword)")
t = (REPO / "tests" / "test_remediation_r11.py").read_text(encoding="utf-8")
m = re.search(r"def test_seq_len_and_verifier_are_optional_with_defaults.*?(?=\n(?:def |@|class )|\Z)",
               t, re.S)
body = m.group(0) if m else ""
say(body)
check(bool(body), "G7.1 test_seq_len_and_verifier_are_optional_with_defaults found", "not found")
if body:
    doc = re.search(r'"""(.*?)"""', body, re.S)
    doc_txt = doc.group(1) if doc else ""
    rest = body[doc.end():] if doc else body
    asserts = [l.strip() for l in rest.split("\n") if l.strip().startswith("assert")]
    say(f"  docstring lines: {len(doc_txt.splitlines())} ; assert lines outside the docstring: {len(asserts)}")
    for a in asserts:
        say("     " + a[:160])
    banned = ["harvest identically", "unchanged config", "byte-identically before and after",
              "byte-compatible", "configs written before R-11", "pre-R-11 configs carry"]
    hits = [ph for ph in banned if ph in doc_txt.lower()]
    check(not hits, "G7.2 the reworded docstring contains NO banned phrase", str(hits))
    check("stay valid" in t.split("\n")[30], "G7.3 the file-header phrasing '(pre-R-11 configs stay valid)' "
          "is still present (judgement item)", "")

say()
say("=" * 78)
if FAILURES:
    say(f"PART-2 SUMMARY: {len(FAILURES)} FAILURE(S)")
    for f in FAILURES:
        say("  - " + f)
else:
    say("PART-2 SUMMARY: ALL CHECKS PASS")
say("=" * 78)
(REPORTS / "R-11_iter3_verify2_out.txt").write_text("\n".join(FAILURES) + "\n", encoding="utf-8")
sys.exit(1 if FAILURES else 0)
