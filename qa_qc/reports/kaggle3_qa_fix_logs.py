"""KAGGLE-3 QAQC housekeeping, pass 2: byte-exact recovery of this session's
console-captured logs under qa_qc/reports/logs/.

Windows PowerShell 5.1 wrote the `>` captures as cp1252+CRLF and the `>>`
exit-code appends as UTF-16LE (BOM). Pass 1 (kaggle3_qa_normalize_logs.py)
decoded the mix as cp1252, which mojibake'd the UTF-16 tail. This pass undoes
that exactly: utf-8 -> cp1252 gives back the pre-pass-1 bytes; the UTF-16LE
tail is then decoded properly. Result: pure UTF-8, LF only, no NUL.
"""

from pathlib import Path

LOGS = Path(__file__).resolve().parent / "logs"

for path in sorted(LOGS.glob("KAGGLE-3_iter1_qa_*")):
    cur = path.read_bytes()
    text = cur.decode("utf-8")
    try:
        orig = text.encode("cp1252")
    except UnicodeEncodeError:
        # file was already clean utf-8 (the .json dumps): just normalize LF
        out = text.replace("\r\n", "\n").replace("\r", "\n")
        path.write_text(out, encoding="utf-8", newline="\n")
        check = path.read_bytes()
        print(f"{path.name}: utf-8 passthrough CR={check.count(bytes([13]))} nul={check.count(bytes([0]))}")
        continue

    if orig.startswith(b"\xff\xfe"):
        orig = orig[2:]
        body, tail, split_at = b"", orig, 0
    else:
        # find first UTF-16LE ASCII pattern (printable byte followed by NUL)
        split_at = None
        for i in range(len(orig) - 1):
            if orig[i + 1] == 0 and 32 <= orig[i] < 127:
                split_at = i
                break
        if split_at is None:
            body, tail = orig, b""
        else:
            body, tail = orig[:split_at], orig[split_at:]

    body_text = body.decode("cp1252", errors="replace")
    tail_text = tail.decode("utf-16-le", errors="replace") if tail else ""
    combined = (body_text + tail_text).replace("\r\n", "\n").replace("\r", "\n")
    path.write_text(combined, encoding="utf-8", newline="\n")
    check = path.read_bytes()
    check.decode("utf-8")  # raises if not valid utf-8
    print(
        f"{path.name}: CR={check.count(bytes([13]))} nul={check.count(bytes([0]))} "
        f"utf8=ok tail={combined.splitlines()[-1] if combined.splitlines() else ''!r}"
    )
