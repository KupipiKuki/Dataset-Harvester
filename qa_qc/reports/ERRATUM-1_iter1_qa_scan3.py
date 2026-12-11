"""Byte-fidelity check of the cycle-log KAGGLE-3 parenthetical quoted in
docs/PROJECT_STATE_HANDOFF_2026-12-10.md §5.4 item 4 (A2 / §5 item 2)."""
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
cl = (REPO / "qa_qc" / "cycle_log.md").read_text(encoding="utf-8")
doc = (REPO / "docs" / "PROJECT_STATE_HANDOFF_2026-12-10.md").read_text(encoding="utf-8")

m = re.search(r'final Evidence parenthetical: "(.*?)"\)\n', doc, re.S)
doc_quote = " ".join(m.group(1).split())

s = re.search(r"\(The auditor pass for KAGGLE-3 was performed inline.*?\)", cl, re.S)
cyc_full = " ".join(s.group(0).split())
cyc_inner = cyc_full[1:-1]

print("doc quote   :", doc_quote)
print("cycle inner :", cyc_inner)
print("IDENTICAL (whitespace-normalised, outer parens stripped):",
      doc_quote == cyc_inner)
print("doc  non-ascii codepoints:", sorted({hex(ord(c)) for c in doc_quote if ord(c) > 127}))
print("cycle non-ascii codepoints:", sorted({hex(ord(c)) for c in cyc_inner if ord(c) > 127}))
print("doc  U+2014 count:", doc_quote.count("\u2014"),
      "| cycle U+2014 count:", cyc_inner.count("\u2014"))
print("doc  hyphen-minus count:", doc_quote.count("-"),
      "| cycle hyphen-minus count:", cyc_inner.count("-"))

raw = subprocess.run(["git", "-C", str(REPO), "show", "HEAD:qa_qc/cycle_log.md"],
                     capture_output=True).stdout
i = raw.find(b"(The auditor pass for KAGGLE-3")
print()
print("cycle_log.md raw bytes (HEAD):")
print(repr(raw[i:i + 340].decode("utf-8")))
j = raw.find(b"The auditor pass for KAGGLE-3 was performed inline", i + 10)
print("em-dash bytes present in cycle log raw:", b"\xe2\x80\x94" in raw[i:i + 340])
