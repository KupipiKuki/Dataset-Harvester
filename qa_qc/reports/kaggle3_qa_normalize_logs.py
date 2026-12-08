"""KAGGLE-3 QAQC housekeeping: re-encode this session's console-captured logs
under qa_qc/reports/logs/ to UTF-8 / LF (PowerShell redirection wrote them
CRLF + console codepage). Content is NOT edited or trimmed — bytes are decoded
(utf-8, cp1252 fallback) and newlines normalized only. Run once.
"""

from pathlib import Path

LOGS = Path(__file__).resolve().parent / "logs"

for path in sorted(LOGS.glob("KAGGLE-3_iter1_qa_*")):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
        src_enc = "utf-8"
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
        src_enc = "cp1252"
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    path.write_text(text, encoding="utf-8", newline="\n")
    check = path.read_bytes()
    print(
        f"{path.name}: decoded-from={src_enc} now CR={check.count(b'\\r')} "
        f"utf8={'ok' if check.decode('utf-8', errors='strict') is not None else 'FAIL'}"
    )
