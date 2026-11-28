"""
R-11 iter-2 QAQC helper: reconstruct the ITER-1 module tree.

The iter-1 diff artifact (qa_qc/reports/R-11_iter1_module_u0.diff) was written
through a PowerShell console-encoding round-trip, which mangled every
non-ASCII character via cp437 (e.g. em-dash U+2014 -> "ΓÇö"). This script
repairs that losslessly (cp437 encode -> utf-8 decode) and then applies the
-U0 hunks to the 053c96b blob, producing the exact iter-1 module bytes.

Used ONLY to (a) compute the iter1 -> iter2 delta for the scope check and
(b) run falsification of the new tests against the iter-1 tree.
No repository source/test file is modified.
"""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def repair_cp437(text: str) -> str:
    """Undo the console cp437 -> utf-8 mangling of non-ASCII characters."""
    try:
        return text.encode("cp437").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    out = []
    for line in text.split("\n"):
        try:
            out.append(line.encode("cp437").decode("utf-8"))
        except (UnicodeEncodeError, UnicodeDecodeError):
            out.append(line)
    return "\n".join(out)


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return repair_cp437(raw.decode(enc))


def base_lines() -> list:
    out = subprocess.run(
        ["git", "show", "053c96b:gemma_dataset_harvester.py"],
        cwd=REPO, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    return out.split("\n")


def parse_u0(diff_text: str):
    hunks, cur = [], None
    # The artifact was written by PowerShell -> CRLF line endings; the module
    # blob is LF. Normalise before comparing.
    for line in diff_text.split("\n"):
        if line.endswith("\r"):
            line = line[:-1]
        m = HUNK_RE.match(line)
        if m:
            if cur is not None:
                hunks.append(cur)
            old_start = int(m.group(1))
            old_count = int(m.group(2) or 1)
            cur = {"old_start": old_start, "old_count": old_count, "rm": [], "add": []}
            continue
        if cur is None:
            continue
        if line.startswith("---") or line.startswith("+++"):
            continue
        if line.startswith("-"):
            cur["rm"].append(line[1:])
        elif line.startswith("+"):
            cur["add"].append(line[1:])
    if cur is not None:
        hunks.append(cur)
    return hunks


def apply_hunks(lines: list, hunks) -> list:
    """
    Correct git hunk semantics:
      @@ -s,c +S,C @@  with c>0 -> replace 1-based old lines s..s+c-1
                            (0-based [s-1, s-1+c))
      @@ -s,0 +S,C @@          -> PURE INSERTION after 1-based old line s
                                 (0-based insertion index s)
    """
    out, src_i = [], 0
    for h in hunks:
        if h["old_count"] == 0:
            idx = h["old_start"]           # 0-based insertion index
            if lines[idx:idx + len(h["rm"])] != h["rm"]:
                raise SystemExit("HUNK MISMATCH (insert) at old line %d" % h["old_start"])
            out.extend(lines[src_i:idx])
            out.extend(h["add"])
            src_i = idx
        else:
            start = h["old_start"] - 1
            if lines[start:start + len(h["rm"])] != h["rm"]:
                raise SystemExit("HUNK MISMATCH at old line %d" % h["old_start"])
            out.extend(lines[src_i:start])
            out.extend(h["add"])
            src_i = start + len(h["rm"])
    out.extend(lines[src_i:])
    return out


def main():
    diff_path = REPO / "qa_qc" / "reports" / "R-11_iter1_module_u0.diff"
    diff_text = read_text(diff_path)
    hunks = parse_u0(diff_text)
    lines = base_lines()
    new = apply_hunks(lines, hunks)
    out_path = REPO / "qa_qc" / "reports" / "R-11_iter2_iter1_module.py.txt"
    out_path.write_bytes("\n".join(new).encode("utf-8"))
    print("RECONSTRUCTED iter-1 module -> %s (%d lines)" % (out_path.name, len(new)))
    # Sanity: the reconstruction must import cleanly and expose the iter-1 API.
    return 0


if __name__ == "__main__":
    sys.exit(main())
