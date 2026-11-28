"""R-11 iteration-3 QAQC verifier (read-only; scratch work only).

Sections:
  A  EOL / blob-hash audit of the module + the r11 test file
  B  reconstruction of the iteration-2 module and a semantic (EOL-normalised)
     content delta vs the CURRENT module -> unclaimed-change detection
  C  banned-phrase sweep (module = governed surface; whole repo = reported)
  D  truthfulness arithmetic of the three rewritten regions
  E  RC2 test bodies: are they real (normalize_row) and do they pin constants?
  F  scope / byte-fence audit
"""
import difflib
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "qa_qc" / "reports"
SCRATCH = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "opencode" / "R11_iter3"
SCRATCH.mkdir(parents=True, exist_ok=True)

FAILURES = []
NOTES = []


def say(line=""):
    print(line, flush=True)


def check(cond, label, detail=""):
    tag = "[PASS]" if cond else "[FAIL]"
    if not cond:
        FAILURES.append(f"{label} :: {detail}")
    say(f"{tag} {label}" + (f" :: {detail}" if detail else ""))
    return bool(cond)


def note(line):
    NOTES.append(line)
    say(f"[NOTE] {line}")


def run(cmd, cwd=None, check_rc=False):
    p = subprocess.run(cmd, cwd=str(cwd or REPO), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check_rc and p.returncode != 0:
        say(f"  ! cmd failed rc={p.returncode}: {' '.join(map(str,cmd))}")
        say("  stderr tail: " + (p.stderr or "")[-800:])
    return p


def read_bytes(p):
    return Path(p).read_bytes()


def eol_profile(b):
    cr = b.count(b"\r")
    lf = b.count(b"\n")
    lone_cr = 0
    lone_lf = 0
    for i, ch in enumerate(b):
        if ch == 13 and (i + 1 >= len(b) or b[i + 1] != 10):
            lone_cr += 1
        elif ch == 10 and (i == 0 or b[i - 1] != 13):
            lone_lf += 1
    return dict(bytes=len(b), cr=cr, lf=lf, lone_cr=lone_cr, lone_lf=lone_lf)


def git_blob_sha(path_bytes):
    """git hash-object of the given bytes (blob header 'blob <len>\\0')."""
    return hashlib.sha1(b"blob %d\0" % len(path_bytes) + path_bytes).hexdigest()


say("=" * 78)
say("R-11 ITERATION 3 - QAQC VERIFIER")
say("=" * 78)

# ---------------------------------------------------------------- section A
say()
say("### A. EOL / blob-hash audit")
mod_path = REPO / "gemma_dataset_harvester.py"
mod_b = read_bytes(mod_path)
prof = eol_profile(mod_b)
say(f"  module EOL profile: {prof}")
check(prof["cr"] == 0, "A1 module has ZERO CR bytes (pure LF)", str(prof))
check(prof["lone_cr"] == 0, "A2 module has ZERO lone CR", str(prof))

r11 = REPO / "tests" / "test_remediation_r11.py"
r11_b = read_bytes(r11)
r11p = eol_profile(r11_b)
say(f"  r11 test EOL profile: {r11p}")
check(r11p["cr"] == 0, "A3 r11 test file has ZERO CR bytes (pure LF)", str(r11p))
check(r11p["lone_cr"] == 0, "A4 r11 test file has ZERO lone CR", str(r11p))

# git hash-object of the working file vs python-computed LF blob hash
gh = run(["git", "hash-object", "gemma_dataset_harvester.py"]).stdout.strip()
say(f"  git hash-object gemma_dataset_harvester.py = {gh}")
check(gh == git_blob_sha(mod_b), "A5 git hash-object == python blob hash of the working file",
      f"{gh} vs {git_blob_sha(mod_b)}")

# LF-normalised blob hash of the ORIGINAL CRLF-era file must equal the same
# blob only if the file is already LF; compare against a CRLF->LF normalised
# version of itself (identity check) and against the base's CRLF variant.
norm = mod_b.replace(b"\r\n", b"\n")
check(git_blob_sha(norm) == gh, "A6 LF-normalised blob hash == working-tree blob hash",
      f"{git_blob_sha(norm)} vs {gh}")

# base blob EOL (053c96b)
base_b = subprocess.run(["git", "show", "053c96b:gemma_dataset_harvester.py"],
                         capture_output=True).stdout
bp = eol_profile(base_b)
say(f"  base(053c96b) EOL profile: {bp}")

ns = run(["git", "diff", "--numstat", "053c96b", "--", "gemma_dataset_harvester.py"]).stdout.strip()
say(f"  git diff --numstat 053c96b -- module: {ns}")
nums = ns.split()
check(nums and nums[0] == "411" and nums[1] == "50",
      "A7 numstat == 411/50 (semantic scale, NOT a whole-file rewrite)", ns)

u0 = run(["git", "diff", "-U0", "053c96b", "--", "gemma_dataset_harvester.py"]).stdout
hunks = [l for l in u0.splitlines() if l.startswith("@@")]
check(len(hunks) == 28, "A8 -U0 hunk count == 28", f"{len(hunks)} hunks")

# ---------------------------------------------------------------- section B
say()
say("### B. semantic content delta: iteration-2 module -> current module")

# B1: reconstruct the iteration-2 module by applying the iter-2 -U0 diff to the base
#     NOTE: the iteration-2 diff artifact is UTF-16LE (PowerShell Out-File) with
#     CRLF terminators; it must be decoded before parsing.
base_dir = SCRATCH / "base_tree"
if base_dir.exists():
    import shutil
    shutil.rmtree(base_dir)
base_dir.mkdir(parents=True)
(base_dir / "gemma_dataset_harvester.py").write_bytes(base_b)

iter2_diff_raw = read_bytes(REPORTS / "R-11_iter2_module_u0.diff")
if iter2_diff_raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
    iter2_diff_txt = iter2_diff_raw.decode("utf-16")
    say(f"  iteration-2 diff artifact decoded as UTF-16 ({len(iter2_diff_txt)} chars)")
else:
    iter2_diff_txt = iter2_diff_raw.decode("utf-8")
# The artifact went through a PowerShell console round-trip: the UTF-8 bytes were
# decoded with the OEM console code page (cp437) and re-encoded.  Repair by
# re-encoding with the matching code page and decoding as UTF-8.  Try the
# plausible code pages and keep the one that yields valid UTF-8.
repaired = None
for codec in ("cp437", "cp1252", "latin-1"):
    try:
        cand = iter2_diff_txt.encode(codec).decode("utf-8")
    except Exception:  # noqa: BLE001
        continue
    if "\ufffd" not in cand and "\u0393" not in cand:
        repaired = cand
        say(f"  iteration-2 diff artifact mojibake repaired via {codec} -> utf-8")
        break
if repaired is not None:
    iter2_diff_txt = repaired
else:
    say("  [warn] no mojibake repair candidate worked; continuing with raw text")
diff_lines = [l.rstrip("\r") for l in iter2_diff_txt.split("\n")]
if diff_lines and diff_lines[-1] == "":
    diff_lines.pop()


def apply_unified_patch(old_lines, patch_lines):
    """Apply a unified diff (git style) to a list of lines. Returns new lines."""
    out = []
    old_pos = 0          # 0-based index into old_lines
    i = 0
    n = len(patch_lines)
    hunks = []
    while i < n:
        if patch_lines[i].startswith("@@"):
            m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", patch_lines[i])
            if not m:
                raise ValueError("bad hunk header: " + patch_lines[i])
            o_start = int(m.group(1))
            o_len = int(m.group(2) or 1)
            i += 1
            body = []
            consumed = 0
            while i < n and consumed < o_len + 100000:
                l = patch_lines[i]
                if l.startswith("@@") or l.startswith("diff --git"):
                    break
                if l.startswith("\\"):
                    i += 1
                    continue
                if l.startswith("-"):
                    consumed += 1
                    body.append(l)
                elif l.startswith("+"):
                    body.append(l)
                elif l.startswith(" ") or l == "":
                    consumed += 1
                    body.append(l)
                else:
                    break
                i += 1
            hunks.append((o_start, o_len, body))
        else:
            i += 1
    for o_start, o_len, body in hunks:
        # old_start is 1-based; -U0 hunks with o_len 0 are pure insertions
        idx = o_start - 1 if o_len > 0 else o_start
        # sanity: the deleted/context lines must match the old file
        expect = [l[1:] for l in body if l.startswith("-") or l.startswith(" ")]
        got = old_lines[idx:idx + len(expect)]
        if expect != got:
            raise ValueError(
                f"context mismatch at old line {o_start}: expected {expect[:3]} got {got[:3]}")
        out.extend(old_lines[old_pos:idx])
        for l in body:
            if l.startswith("-"):
                continue
            if l.startswith("+"):
                out.append(l[1:])
            else:
                out.append(l[1:] if l.startswith(" ") else l)
        old_pos = idx + len(expect)
    out.extend(old_lines[old_pos:])
    return out


base_lines = base_b.decode("utf-8").split("\n")
recon_lines = apply_unified_patch(base_lines, diff_lines)
iter2_b = ("\n".join(recon_lines)).encode("utf-8")
say(f"  reconstructed iter-2 module bytes: {len(iter2_b)} (base {len(base_b)})")
check(iter2_b != base_b, "B1 iteration-2 module reconstructed (diff applied)")

# sanity: the reconstruction must contain the iteration-1/2 markers
it2_txt = iter2_b.decode("utf-8", "replace")
check("FRESHNESS_STRATEGIES.clear()" in it2_txt,
      "B2 reconstruction contains the iteration-2 F2 reset code")
check("so pre-R-11 configs harvest identically" in it2_txt,
      "B3 reconstruction contains the REJECTED iteration-2 doc claim (baseline truth)")

# B4: semantic delta iter2 -> current, EOL-normalised on both sides
def norm_text(b):
    return b.replace(b"\r\n", b"\n").decode("utf-8", "replace")

a_lines = norm_text(iter2_b).splitlines()
b_lines = norm_text(mod_b).splitlines()
delta = list(difflib.unified_diff(a_lines, b_lines, "iter2", "iter3", lineterm="", n=3))
say(f"  semantic delta hunks (unified, n=3): {len([l for l in delta if l.startswith('@@')])}")
out = []
for l in delta:
    out.append(l)
(REPORTS / "R-11_iter3_delta_iter2_iter3.txt").write_text("\n".join(out) + "\n", encoding="utf-8")

# classify the delta: every changed region must be inside an RC1 region
RC1_MARKERS = [
    "Per-category config wiring (R-11, M-2 closed)",
    "R-11 (M-2): per-category `seq_len` -> record-size budget (max_chars).",
    "Decisions recorded by R-11 (M-2: every config key is now read by",
]
changed_blocks = []
cur = []
for l in delta:
    if l.startswith("@@"):
        if cur:
            changed_blocks.append(cur)
        cur = [l]
    else:
        cur.append(l)
if cur:
    changed_blocks.append(cur)
say(f"  changed blocks: {len(changed_blocks)}")
for i, blk in enumerate(changed_blocks, 1):
    head = blk[0]
    adds = [l for l in blk if l.startswith("+")]
    dels = [l for l in blk if l.startswith("-")]
    say(f"   block {i}: {head}  (+{len(adds)}/-{len(dels)})")
    for l in adds[:60]:
        say("      " + l[:170])
    for l in dels[:60]:
        say("      " + l[:170])

# B5: the delta must consist of EXACTLY THREE changed regions (the three RC1
#     regions).  B6 below is the authoritative content check (a strict splice
#     reconstruction that must be byte-exact).
real_blocks = [blk for blk in changed_blocks
               if not (blk[0].startswith("--- ") or blk[0].startswith("+++ "))]
check(len(real_blocks) == 3,
      "B5 exactly THREE changed regions between iteration-2 and iteration-3 (the three RC1 regions)",
      f"{len(real_blocks)} blocks")
for i, blk in enumerate(real_blocks, 1):
    say(f"   RC-region {i}: {blk[0]}")

# B6: no change OUTSIDE the RC1 regions at all - rebuild the iter-2 module with
#     the three RC1 regions replaced by the current text and require byte equality
say()
say("  B6: strict reconstruction check - apply only the RC1 region edits to iter-2")
it2_lines = it2_txt.replace("\r\n", "\n").split("\n")
cur_lines = norm_text(mod_b).split("\n")

def region_bounds(lines, marker, back=0):
    idx = [i for i, l in enumerate(lines) if marker in l]
    if not idx:
        return None
    return idx[0] - back, idx[-1] + 1

# locate the RC1 regions by their unique anchors in BOTH versions
ANCHORS = {
    "docstring": "Per-category config wiring (R-11, M-2 closed)",
    "blockcomment": "R-11 (M-2): per-category `seq_len` -> record-size budget (max_chars).",
    "validatedoc": "Decisions recorded by R-11 (M-2: every config key is now read by",
}

def extract_region(lines, anchor, kind):
    i = next(i for i, l in enumerate(lines) if anchor in l)
    if kind == "docstring":
        # module docstring paragraph: from the anchor line back to the '- ' bullet
        s = i
        while s > 0 and not lines[s].startswith("- "):
            s -= 1
        e = i
        while e < len(lines) and not lines[e].strip().endswith("."):
            e += 1
        e += 1
        return s, e
    if kind == "blockcomment":
        s = i - 1  # the '# ---' banner line
        while not lines[s].startswith("# ---"):
            s -= 1
        e = i
        while not lines[e].startswith("# ---"):
            e += 1
        e += 1
        return s, e
    if kind == "validatedoc":
        s = i
        # back to the line starting the bullet list
        e = i
        while e < len(lines) and not lines[e].startswith("- Unknown keys are ERRORS"):
            e += 1
        return s, e
    raise ValueError(kind)

reg2 = {}
reg3 = {}
for kind, anchor in ANCHORS.items():
    reg2[kind] = extract_region(it2_lines, anchor, kind)
    reg3[kind] = extract_region(cur_lines, anchor, kind)
    say(f"   {kind}: iter2 region {reg2[kind]}  current region {reg3[kind]}")

# splice the CURRENT region texts into the iter-2 text and compare to current
spliced = list(it2_lines)
# replace from the bottom up so indices stay valid
for kind in sorted(reg2, key=lambda k: reg2[k][0], reverse=True):
    s2, e2 = reg2[kind]
    s3, e3 = reg3[kind]
    spliced[s2:e2] = cur_lines[s3:e3]
check(spliced == cur_lines,
      "B6 iter-2 module + ONLY the three RC1 region texts == current module (byte-exact, LF)",
      "residual difference:\n" + "\n".join(
          list(difflib.unified_diff(spliced, cur_lines, "spliced", "current", lineterm="", n=1))[:60]))

# B7: cross-check against the iteration-1 diff artifact (hunk header comparison)
i1_raw = read_bytes(REPORTS / "R-11_iter1_module_u0.diff")
if i1_raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
    i1_txt = i1_raw.decode("utf-16")
else:
    i1_txt = i1_raw.decode("utf-8-sig")
for _codec in ("cp437", "cp1252", "latin-1"):
    try:
        _cand = i1_txt.encode(_codec).decode("utf-8")
    except Exception:  # noqa: BLE001
        continue
    if "\ufffd" not in _cand and "\u0393" not in _cand:
        i1_txt = _cand
        break
i1_txt = i1_txt.replace("\r\n", "\n")
i1_hunks = [l for l in i1_txt.splitlines() if l.startswith("@@")]
say(f"  iteration-1 -U0 diff: {len(i1_hunks)} hunks (artifact)")
cur_hunks = hunks
say(f"  current     -U0 diff: {len(cur_hunks)} hunks")

# B8: the CURRENT diff vs base must contain the iteration-1 hunks' semantics.
#     Rebuild the iter-1 module from base + iter-1 diff and diff it against the
#     CURRENT module: the delta must be exactly the iter-3 RC1 edits.
i1_lines = [l.rstrip("\r") for l in i1_txt.split("\n")]
if i1_lines and i1_lines[-1] == "":
    i1_lines.pop()
try:
    iter1_lines = apply_unified_patch(base_lines, i1_lines)
    iter1_b = ("\n".join(iter1_lines)).encode("utf-8")
    say(f"  reconstructed iter-1 module bytes: {len(iter1_b)}")
    d13 = list(difflib.unified_diff(
        iter1_b.decode("utf-8", "replace").split("\n"),
        norm_text(mod_b).split("\n"), "iter1", "iter3", lineterm="", n=0))
    say(f"  iter1 -> iter3 delta hunks: {len([l for l in d13 if l.startswith('@@')])}")
    (REPORTS / "R-11_iter3_delta_iter1_iter3.txt").write_text("\n".join(d13) + "\n", encoding="utf-8")
    for l in d13:
        if l.startswith("@@"):
            say("   " + l)
except Exception as exc:  # noqa: BLE001
    say(f"  [warn] iter-1 reconstruction failed: {exc}")

# ---------------------------------------------------------------- section C
say()
say("### C. banned-phrase sweep")
BANNED = [
    "harvest identically",
    "unchanged config",
    "byte-identically before and after",
    "byte-compatible",
    "configs written before R-11",
    "pre-R-11 configs carry",
]
mod_txt = mod_b.decode("utf-8", "replace")
for ph in BANNED:
    n = mod_txt.lower().count(ph.lower())
    check(n == 0, f"C1 module contains ZERO occurrences of banned phrase {ph!r}", f"count={n}")

# whole-repo sweep (reported, not a gate on historical records)
repo_hits = {}
for p in REPO.rglob("*"):
    if not p.is_file():
        continue
    rel = str(p.relative_to(REPO)).replace("\\", "/")
    if rel.startswith(".git/") or "__pycache__" in rel or ".pytest_cache" in rel:
        continue
    if rel.startswith("qa_qc/reports/R-11_iter3"):
        continue
    try:
        t = p.read_bytes().decode("utf-8", "replace")
    except Exception:
        continue
    hits = {ph: t.lower().count(ph.lower()) for ph in BANNED if ph.lower() in t.lower()}
    if hits:
        repo_hits[rel] = hits
say("  repo-wide hits (excluding .git/__pycache__/.pytest_cache):")
for k, v in sorted(repo_hits.items()):
    say(f"    {k}: {v}")
note(f"repo-wide banned-phrase hits: {sorted(repo_hits)}")

# ---------------------------------------------------------------- section D
say()
say("### D. truthfulness arithmetic of the rewritten regions")
import importlib.util
spec = importlib.util.spec_from_file_location("gh_mod", mod_path)
gh = importlib.util.module_from_spec(spec)
sys.modules["gh_mod"] = gh
spec.loader.exec_module(gh)
check(gh.CHARS_PER_SEQ_TOKEN == 4, "D1 CHARS_PER_SEQ_TOKEN == 4", str(gh.CHARS_PER_SEQ_TOKEN))
check(gh.MAX_CHARS_FLOOR == 200, "D2 MAX_CHARS_FLOOR == 200", str(gh.MAX_CHARS_FLOOR))
check(gh.MAX_CHARS_CAP == 8000, "D3 MAX_CHARS_CAP == 8000", str(gh.MAX_CHARS_CAP))
check(gh.DEFAULT_SEQ_LEN == 300, "D4 DEFAULT_SEQ_LEN == 300", str(gh.DEFAULT_SEQ_LEN))
check(gh.derive_max_chars(300) == 1200, "D5 keyless default -> 1200", str(gh.derive_max_chars(300)))
check(gh.derive_max_chars(256) == 1024, "D6 shipped seq_len 256 -> 1024", str(gh.derive_max_chars(256)))
check(gh.derive_max_chars(50) == 200, "D7 floor example seq_len 50 -> 200", str(gh.derive_max_chars(50)))
check(gh.derive_max_chars(2000) == 8000, "D8 cap example seq_len 2000 -> 8000", str(gh.derive_max_chars(2000)))
check(gh.derive_max_chars(1) == 200, "D9 seq_len 1 -> floor 200", str(gh.derive_max_chars(1)))
check(gh.derive_max_chars(10**9) == 8000, "D10 huge seq_len -> cap 8000", str(gh.derive_max_chars(10**9)))

# shipped yaml: every category carries seq_len 256
import yaml
shipped = yaml.safe_load((REPO / "categories.yaml").read_text(encoding="utf-8"))
cats = shipped["categories"]
check(len(cats) == 7, "D11 shipped categories.yaml has 7 categories", str(len(cats)))
seqs = {c: v.get("seq_len") for c, v in cats.items()}
say(f"  shipped seq_len map: {seqs}")
check(all(v == 256 for v in seqs.values()),
      "D12 EVERY shipped category carries seq_len: 256 (-> budget 1024)", str(seqs))
budgets = {c: gh.derive_max_chars(v["seq_len"]) for c, v in cats.items()}
check(set(budgets.values()) == {1024}, "D13 every shipped category budget == 1024", str(budgets))

# the 1025..1200 drop claim, through the REAL normalize_row
def nr(target_len, header_len=0, max_chars=1024, raw_code=False):
    row = {"t": "x" * target_len, "h": "y" * header_len}
    schema = {"target_col": "t", "header_col": "h", "test_col": None, "is_raw_code_file": raw_code}
    return gh.normalize_row(row, "science_qa", "ds", schema, max_chars)

check(nr(1024) != [], "D14 target of exactly 1024 chars is KEPT at budget 1024")
check(nr(1025) == [], "D15 target of 1025 chars is DROPPED at budget 1024")
check(nr(1200) == [], "D16 target of 1200 chars is DROPPED at budget 1024")
check(nr(1200, max_chars=1200) != [], "D17 the same 1200-char target was KEPT at the old budget 1200")
check(nr(1025, max_chars=1200) != [], "D18 ...and a 1025-char target was kept at the old budget")
# secondary threshold: header+target > max_chars*1.5
check(nr(1000, header_len=537) == [], "D19 header700+target... 1.5*1024=1536 threshold honoured")
check(nr(1000, header_len=536) != [], "D20 header+target == 1536 exactly is KEPT")
check(nr(1000, header_len=600, max_chars=1200) != [], "D21 old budget: 1600 <= 1800 kept")

# ---------------------------------------------------------------- section E
say()
say("### E. RC2 test bodies")
r11_txt = r11_b.decode("utf-8", "replace")
for tname in ["test_shipped_seq_len_disclosure_budget_is_1024_for_every_category",
              "test_shipped_budget_boundary_through_normalize_row"]:
    check(tname in r11_txt, f"E1 RC2 test {tname} present", "missing")
# the boundary test must go through normalize_row
m = re.search(r"def test_shipped_budget_boundary_through_normalize_row.*?(?=\ndef |\Z)",
              r11_txt, re.S)
body = m.group(0) if m else ""
check("normalize_row" in body, "E2 boundary test body calls normalize_row",
      "no normalize_row reference in the body")
check("derive_max_chars" not in body or "normalize_row" in body,
      "E3 boundary test is not a pure hand-computed re-implementation")
say("  ---- boundary test body ----")
for l in body.splitlines():
    say("   " + l)

m2 = re.search(r"def test_shipped_seq_len_disclosure_budget_is_1024_for_every_category.*?(?=\ndef |\Z)",
               r11_txt, re.S)
body2 = m2.group(0) if m2 else ""
say("  ---- disclosure test body ----")
for l in body2.splitlines():
    say("   " + l)
for const in ["CHARS_PER_SEQ_TOKEN", "MAX_CHARS_FLOOR", "MAX_CHARS_CAP", "DEFAULT_SEQ_LEN"]:
    check(const in body2, f"E4 disclosure test pins {const}", "not referenced")
check("categories.yaml" in body2, "E5 disclosure test walks the shipped categories.yaml",
      "no yaml reference")

# ---------------------------------------------------------------- section F
say()
say("### F. scope / byte-fence")
ns_all = run(["git", "diff", "--name-status", "053c96b"]).stdout.strip()
say(f"  git diff --name-status 053c96b:\n{ns_all}")
check(ns_all.strip() == "M\tgemma_dataset_harvester.py",
      "F1 only the module is modified vs 053c96b", ns_all)
status = run(["git", "status", "--porcelain", "--untracked-files=all"]).stdout.splitlines()
tracked_mod = [l for l in status if l and not l.startswith("??")]
untracked = [l[3:] for l in status if l.startswith("??")]
non_report_untracked = [u for u in untracked
                        if not (u.startswith("qa_qc/reports/") or u == "tests/test_remediation_r11.py")]
check(all(l[3:].strip() == "gemma_dataset_harvester.py" for l in tracked_mod),
      "F2 exactly one tracked modification (the module)", str(tracked_mod))
check(not non_report_untracked,
      "F3 untracked set = r11 test + qa_qc reports only", str(non_report_untracked))
say(f"  untracked count: {len(untracked)}")

# ---------------------------------------------------------------- summary
say()
say("=" * 78)
if FAILURES:
    say(f"VERIFY SUMMARY: {len(FAILURES)} FAILURE(S)")
    for f in FAILURES:
        say("  - " + f)
else:
    say("VERIFY SUMMARY: ALL CHECKS PASS")
say("=" * 78)

(REPORTS / "R-11_iter3_verify_out.txt").write_text(
    "\n".join(FAILURES) + "\n", encoding="utf-8")
sys.exit(1 if FAILURES else 0)
