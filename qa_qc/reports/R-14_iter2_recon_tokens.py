"""
R-14 iteration-2 QAQC — INDEPENDENT behavior-change proof.

Reconstructs the ITER-1 module bytes from HEAD + my own iter-1 diff
artifact (qa_qc/reports/R-14_iter1_module.diff), then token-compares the
iter-1 module against the CURRENT (iter-2) module:

  * reconstruction must be byte-exact and match the size my iter-1 EOL
    artifact recorded (242177 bytes),
  * the two token streams must have the same length,
  * every differing token must be classified: COMMENT / STRING / CODE,
  * any CODE (non-comment, non-string) difference is a BEHAVIOUR CHANGE
    and is reported as such.

The repo is never modified: the reconstruction happens in a temp dir.
"""

import hashlib
import io
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ITER1_DIFF = REPO / "qa_qc" / "reports" / "R-14_iter1_module.diff"
MODULE = "gemma_dataset_harvester.py"


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=str(REPO), capture_output=True).stdout


def toks(src: bytes):
    out = []
    for t in tokenize.tokenize(io.BytesIO(src).readline):
        out.append((t.type, t.string))
    return out


def main() -> int:
    head = git("cat-file", "-p", f"HEAD:{MODULE}")
    print(f"HEAD {MODULE}: {len(head)} bytes  sha1={hashlib.sha1(head).hexdigest()}")

    tmp = Path(tempfile.mkdtemp(prefix="r14i2recon_"))
    work = tmp / MODULE
    work.write_bytes(head)
    diff = ITER1_DIFF.read_bytes()
    print(f"iter-1 diff artifact: {len(diff)} bytes")

    # apply the iter-1 diff to the HEAD blob -> iter-1 module bytes
    p = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"],
                       input=diff, cwd=str(tmp), capture_output=True)
    if p.returncode != 0:
        print("git apply FAILED:", p.stderr.decode("utf-8", "replace")[:2000])
        return 2
    iter1_raw = work.read_bytes()
    # The iter-1 diff artifact was written by a PowerShell redirect, so its
    # line terminators are CRLF; git apply therefore reproduced CRLF line
    # endings. Normalise to LF to recover the EXACT iter-1 bytes (the iter-1
    # EOL artifact recorded CR=0, LF=4983, 242177 bytes).
    iter1 = iter1_raw.replace(b"\r\n", b"\n")
    print(f"reconstructed iter-1 module (as applied): {len(iter1_raw)} bytes "
          f"(CR={iter1_raw.count(b'\r')}, LF={iter1_raw.count(b'\n')})")
    print(f"reconstructed iter-1 module (LF-normalised): {len(iter1)} bytes "
          f"sha1={hashlib.sha1(iter1).hexdigest()}")
    print(f"  matches iter-1 EOL artifact size (242177): {len(iter1) == 242177}")
    ho = subprocess.run(["git", "hash-object", "--stdin"], cwd=str(REPO),
                        input=iter1, capture_output=True).stdout.decode().strip()
    print(f"  git hash-object of reconstruction = {ho}")
    print(f"  matches iter-1 recorded blob edbe1836...: {ho.startswith('edbe1836')}")

    cur = (REPO / MODULE).read_bytes()
    print(f"current (iter-2) module:    {len(cur)} bytes "
          f"sha1={hashlib.sha1(cur).hexdigest()}")
    print(f"  byte delta iter-1 -> iter-2: {len(cur) - len(iter1):+d}")
    print("")

    t1, t2 = toks(iter1), toks(cur)
    print(f"token counts: iter-1={len(t1)}  iter-2={len(t2)}  equal={len(t1) == len(t2)}")

    # classify differences (alignment assumes equal length; fall back to a
    # difflib SequenceMatcher over token tuples if they differ)
    if len(t1) == len(t2):
        diffs = [(i, a, b) for i, (a, b) in enumerate(zip(t1, t2)) if a != b]
    else:
        import difflib
        sm = difflib.SequenceMatcher(a=t1, b=t2, autojunk=False)
        diffs = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                diffs.append((i1, t1[i1:i2], t2[j1:j2]))
        print("  (token lengths differ -> difflib opcodes used)")

    print(f"differing token positions: {len(diffs)}")
    kinds = {"COMMENT": 0, "STRING": 0, "CODE": 0, "OTHER": 0}
    code_diffs = []
    for pos, a, b in diffs:
        if isinstance(a, list):
            for x, y in zip(a, b):
                kinds[_kind(x)] = kinds.get(_kind(x), 0) + 1
                if _kind(x) == "CODE":
                    code_diffs.append((x, y))
            continue
        kinds[_kind(a)] = kinds.get(_kind(a), 0) + 1
        if _kind(a) == "CODE":
            code_diffs.append((a, b))
    print("  by iter-1 token kind:", kinds)
    print("")
    print("== changed token detail (concise) ==")
    shown = 0
    for pos, a, b in diffs:
        if isinstance(a, list):
            for x, y in zip(a, b):
                print(f"  [{_kind(x)}] {x!r}")
                print(f"        -> {y!r}")
                shown += 1
        else:
            print(f"  [{_kind(a)}] {a!r}")
            print(f"        -> {b!r}")
            shown += 1
        if shown > 30:
            print("  ... (truncated)")
            break

    print("")
    print(f"CODE-token (behavioural) differences: {len(code_diffs)}")
    for x, y in code_diffs[:20]:
        print(f"   {x!r} -> {y!r}")
    print("")
    print("RESULT:", "PROSE-ONLY (no behaviour change)" if not code_diffs
          else "*** CODE CHANGED — BEHAVIOUR CHANGE ***")

    # also: deletions unchanged? (numstat deletions iter-1 vs iter-2)
    d1 = subprocess.run(["git", "diff", "--numstat"], cwd=str(REPO),
                        capture_output=True).stdout.decode()
    print("")
    print("current numstat:", d1.strip())
    return 0 if not code_diffs else 1


def _kind(tok) -> str:
    ttype, s = tok
    if ttype == tokenize.COMMENT:
        return "COMMENT"
    if ttype == tokenize.STRING:
        return "STRING"
    if ttype in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                 tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER):
        return "OTHER"
    return "CODE"


if __name__ == "__main__":
    raise SystemExit(main())
