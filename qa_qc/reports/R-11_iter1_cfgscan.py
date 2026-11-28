"""R-11 iteration-1 QAQC — config-read surface scan.

Enumerates EVERY `cfg["key"]` / `cfg.get("key")` style read of the four
config containers in the module source (comments and string literals
excluded) and checks each read key against the CONFIG_* registries:
 - a code-read key missing from the registry  => the validator would
   FALSE-REJECT a config the code can actually use;
 - a registry key with no code read          => a dead registry entry
   (the very lie M-2 was).
"""
import io
import re
import sys
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

src = Path(gh.__file__).read_text(encoding="utf-8")


def blank_comments(text):
    """Blank out COMMENT tokens in place (length preserved)."""
    chars = list(text)
    lines = text.splitlines(keepends=True)
    offsets = []
    acc = 0
    for l in lines:
        offsets.append(acc)
        acc += len(l)
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except tokenize.TokenError:
        return text, []
    string_spans = []
    for tok in toks:
        if tok.type == tokenize.COMMENT:
            (r1, c1), (r2, c2) = tok.start, tok.end
            if r1 == r2:
                start = offsets[r1 - 1] + c1
                for i in range(start, offsets[r1 - 1] + c2):
                    if chars[i] != "\n":
                        chars[i] = " "
        elif tok.type == tokenize.STRING:
            (r1, c1), (r2, c2) = tok.start, tok.end
            if r1 == r2:
                string_spans.append((offsets[r1 - 1] + c1, offsets[r1 - 1] + c2))
    return "".join(chars), string_spans


code, string_spans = blank_comments(src)

PAT = re.compile(r"\b(\w*cfg)\s*(?:\[\s*[\"']([^\"']+)[\"']\s*\]|\.get\(\s*[\"']([^\"']+)[\"']\s*)")

reads = {}
for m in PAT.finditer(code):
    if any(a <= m.start() < b for a, b in string_spans):
        continue  # the match itself is inside a string literal
    var = m.group(1)
    key = m.group(2) or m.group(3)
    reads.setdefault(var, set()).add(key)

REG = {
    "cfg": gh.CONFIG_TOP_LEVEL_KEYS,
    "global_cfg": gh.CONFIG_HARVESTER_KEYS,
    "llm_cfg": gh.CONFIG_LOCAL_LLM_KEYS,
    "cat_cfg": gh.CONFIG_CATEGORY_KEYS,
}

print("code-read keys per config container (comments/strings excluded):")
bad = []
for var in sorted(REG):
    keys = reads.get(var, set())
    reg = set(REG[var])
    missing = keys - reg
    extra = reg - keys
    print(f"  {var}:")
    print(f"     read in code           : {sorted(keys)}")
    print(f"     registry               : {sorted(reg)}")
    print(f"     read but UNREGISTERED  : {sorted(missing)}")
    print(f"     registered but UNREAD  : {sorted(extra)}")
    if missing:
        bad.append(f"{var}: code-read key not in the registry -> validator FALSE-REJECT: "
                   f"{sorted(missing)}")
    if extra:
        bad.append(f"{var}: registry key never read in code (dead entry): {sorted(extra)}")

print()
others = sorted(v for v in reads if v not in REG)
if others:
    print("other *cfg containers seen:", others)
    for v in others:
        print(f"   {v}: {sorted(reads[v])}")

if bad:
    print("MISMATCHES:")
    for b in bad:
        print("  -", b)
else:
    print("MATCH: every code-read key is registered AND every registered key is read in code.")
sys.exit(1 if bad else 0)
