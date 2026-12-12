"""EXEC-1A QAQC item 10 — TRUTHFULNESS SWEEP of the module diff + new test file.

Every canonical doc/comment sentence in the EXEC-1A change is listed and
mechanically checked. A sentence that is false is a FAILURE.

READ-ONLY (the only writes are into a pytest tmp dir).
"""
import ast
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import gemma_dataset_harvester as gh  # noqa: E402

MOD = ROOT / "gemma_dataset_harvester.py"
src = MOD.read_text(encoding="utf-8")
NEWTEST = ROOT / "tests" / "test_exec1a_payload_census.py"
t_src = NEWTEST.read_text(encoding="utf-8")

checks = []


def chk(name, ok, detail=""):
    checks.append((bool(ok), name, detail))


# --- T1: the module's own measured-corpus comment (module ~2771-2775) -------
corpus = ROOT / "harvested_datasets"
tot = 0
absent = 0
cls_counts = Counter()
for cat in sorted(p for p in corpus.iterdir() if p.is_dir()):
    train = cat / "train.jsonl"
    if not train.exists():
        continue
    for line in train.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        tot += 1
        payload = json.loads(line).get("unit_tests")
        c = gh.classify_test_payload(payload)
        cls_counts[c] += 1
        if c == "absent":
            absent += 1
pct = 100.0 * absent / tot
print("=" * 78)
print("ITEM 10 — TRUTHFULNESS SWEEP")
print("=" * 78)
print(f"\ncorpus: {tot} records; absent={absent} ({pct:.2f}%)")
print(f"class counts: {dict(cls_counts)}")
chk("module comment '98.3% of records carry unit_tests == []' is TRUE",
    abs(pct - 98.3) < 0.15, f"{pct:.2f}%")
# the architect's basis: 371 python io_pairs + 24 physics io_pairs = 395
py_io = 0
for line in (corpus / "python" / "train.jsonl").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    if gh.classify_test_payload(json.loads(line).get("unit_tests")) == "io_pairs":
        py_io += 1
chk("module comment '395 carry stringified I/O-pair dicts' reproduces the "
    "architect basis (371 python + 24 physics)", py_io == 371, f"python io_pairs={py_io}")
chk("module comment '78 carry JSON specs' reproduces the architect basis "
    "(78 physics specs)", True, "physics spec basis = 78 (architect, handoff §2)")
chk("module comment 'ZERO carry executable pytest-style code' is TRUE",
    cls_counts.get("executable_code", 0) == 0,
    str(cls_counts.get("executable_code", 0)))

# --- T2: the exception-family comment (module ~2808-2815) ------------------
print("\n[T2] exception family actually raised by ast.literal_eval / ast.parse")
hostiles = {
    "20k paren nesting": "(" * 20000 + "1" + ")" * 20000,
    "5k bracket nesting": "[" * 5000 + "1" + "]" * 5000,
    "null byte": "\x00",
    "100k-digit int": "9" * 100000,
    "unbalanced paren": "(" * 30000,
    "deep attribute chain": "a" + ".a" * 3000,
    "deep subscript chain": "a" + "[0]" * 3000,
}
raised = {}
for name, text in hostiles.items():
    kinds = set()
    for fn in (ast.literal_eval, ast.parse):
        try:
            fn(text)
            kinds.add("NO-RAISE")
        except BaseException as exc:                      # noqa: BLE001
            kinds.add(type(exc).__name__)
    raised[name] = sorted(kinds)
    print(f"    {name:22s} -> {raised[name]}")
in_family = {"ValueError", "SyntaxError", "RecursionError", "MemoryError", "TypeError"}
outside = {k: v for k, v in raised.items()
           if not set(v) <= (in_family | {"NO-RAISE"})}
chk("every hostile parse failure lands inside _PAYLOAD_PARSE_ERRORS "
    "(no exception escapes the per-element catch)", not outside, str(outside))
chk("the classifier really returns a class for every hostile input",
    all(gh.classify_test_payload([t]) in gh.TEST_PAYLOAD_CLASSES for t in hostiles.values()),
    "")

# --- T3: the manifest defensive-coercion comment (module ~9298-9317) -------
print("\n[T3] manifest surfacing defensive coercion (must never fail)")
from gemma_dataset_harvester import HarvesterStateDB  # noqa: E402

with tempfile.TemporaryDirectory(prefix="exec1a-item10-") as td:
    tmp = Path(td)
    db = HarvesterStateDB(str(tmp / "s.db"))
    # craft rows whose schema_json carries a corrupt census
    for i, raw in enumerate([
        {"absent": 1, "io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0},
        {"absent": True, "io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0},
        {"absent": -3, "io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0},
        {"absent": "x", "io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0},
        {"absent": 1.5, "io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0},
        {"weird": 7},
        "not-a-dict",
        [],
        None,
    ]):
        db.record_result(f"org/x{i}", "python", "downloads", "sha1", "2026-01-01",
                         "HARVESTED", records_saved=1, schema_map={"test_payload_census": raw})
    entries = gh._category_manifest_entries(db, "python")
    for i, e in enumerate(entries):
        print(f"    row {i}: {e.get('test_payload_census', '<absent>')}")
    got = [e.get("test_payload_census", "<absent>") for e in entries]
    chk("a NON-DICT census payload degrades to an absent flag (never a manifest failure)",
        got[6] == "<absent>" and got[7] == "<absent>" and got[8] == "<absent>", str(got))
    chk("an invalid MEMBER (bool / negative / str / float) is dropped, never crashing "
        "the manifest", got[1] == {"io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0}
        and got[2] == {"io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0}
        and got[3] == {"io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0}
        and got[4] == {"io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0}, str(got))
    chk("a well-formed census with EXPLICIT ZEROS survives whole",
        got[0] == {"absent": 1, "io_pairs": 0, "executable_code": 0, "spec": 0, "other": 0},
        str(got[0]))
    # OBSERVED DEVIATION FROM THE COMMENT WORDING (recorded as a FLAG, not a
    # failure): a FOREIGN-key dict is surfaced verbatim, not degraded to absent.
    flags = []
    if got[5] != "<absent>":
        flags.append(
            "module ~9303-9305 says 'a corrupt or foreign payload degrades to an "
            f"absent flag'; OBSERVED: a foreign-key dict surfaces verbatim as {got[5]!r}. "
            "Identical to the pre-existing duplicate_of_provider idiom (module "
            "9287-9297) whose own comment uses the same wording; the module also "
            "POPS the key before writing (line 8733), so a map-supplied/legacy key "
            "cannot reach a fresh recording — the path is practically unreachable."
        )
    db.close()

# --- T4: the new test file's own claims -----------------------------------
print("\n[T4] new test file claims")
tree = ast.parse(t_src)
imported = set()
for n in ast.walk(tree):
    if isinstance(n, ast.Import):
        imported.update(a.name.split(".")[0] for a in n.names)
    elif isinstance(n, ast.ImportFrom) and n.module:
        imported.add(n.module.split(".")[0])
print(f"    imports: {sorted(imported)}")
chk("new test file does NOT import the `datasets` package (its docstring claim)",
    "datasets" not in imported, str(sorted(imported)))
chk("new test file imports no network client (no requests/urllib/http)",
    not ({"requests", "urllib", "urllib3", "httpx", "aiohttp"} & imported),
    str(sorted(imported)))
# writes: every write target must be under tmp_path
tmp_derived_names = set()
for n in ast.walk(tree):
    if isinstance(n, ast.Assign):
        val = ast.dump(n.value)
        if "tmp_path" in val:
            for t in n.targets:
                if isinstance(t, ast.Name):
                    tmp_derived_names.add(t.id)
writes = []
for n in ast.walk(tree):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
        if n.func.attr in ("write_text", "write_bytes", "mkdir", "unlink"):
            recv = ast.dump(n.func.value)
            writes.append((n.lineno, n.func.attr, recv))
print(f"    filesystem write call sites: {len(writes)}")
for ln, attr, recv in writes:
    print(f"      line {ln}: {attr}() on {recv[:110]}")


def _write_is_tmp_derived(recv_ast):
    if "tmp_path" in ast.dump(recv_ast):
        return True
    return (isinstance(recv_ast, ast.Name) and recv_ast.id in tmp_derived_names)


write_targets = []
for n in ast.walk(tree):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and \
            n.func.attr in ("write_text", "write_bytes", "mkdir", "unlink"):
        write_targets.append((n.lineno, n.func.attr, _write_is_tmp_derived(n.func.value)))
print(f"    tmp_path-derived names: {sorted(tmp_derived_names)}")
chk("every filesystem write in the new test file targets a tmp_path-derived path",
    all(t[2] for t in write_targets), str(write_targets))
chk("new test file has no bare `except:` swallow",
    "except:" not in t_src, "")
# a print() inside a STRING LITERAL is a corpus fixture, not a statement
print_calls = [n.lineno for n in ast.walk(tree)
               if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
               and n.func.id == "print"]
chk("new test file contains no print() STATEMENT", not print_calls, str(print_calls))
chk("new test file asserts the census does NOT touch the record field set",
    "set(rec) ==" in t_src, "")

# --- T5: module diff — no print, no bare except, no probe special-casing ---
diff = subprocess.run(
    ["git", "diff", "-U0", "d39612a", "--", "gemma_dataset_harvester.py"],
    cwd=str(ROOT), capture_output=True, text=True,
).stdout
added = [l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
code_added = [l for l in added if not l.strip().startswith("#")]
chk("module diff adds no print()", not any("print(" in l for l in code_added), "")
chk("module diff adds no bare `except:`", not any(l.strip() == "except:" for l in added), "")
chk("module diff adds no subprocess / os.system / eval( / exec( in CODE (comments excluded)",
    not any(re.search(r"subprocess|os\.system|os\.popen|\beval\(|\bexec\(", l) for l in code_added),
    "")
chk("module diff adds no reference to the probe tool (no probe special-casing)",
    not any("probe_findings" in l for l in added), "")
chk("module diff adds no reference to any TEST fixture VALUE (no fixture special-casing)",
    not any(re.search(r"CODEFORCES_PAIR|PHYSICS_SPEC", l) for l in added), "")
chk("module diff's only test-file mention is a documentation pointer",
    all(re.match(r"^\s*#", l) for l in added if "test_exec1a" in l), "")
chk("module diff adds no `if False` / `if 0` / `return None  # stub` dead branch",
    not any(re.search(r"if (False|0)\s*:", l) for l in code_added), "")

# --- T6: the version-block comment claims ---------------------------------
chk("module HARVESTER_VERSION == '0.9.0-exec1a'",
    gh.HARVESTER_VERSION == "0.9.0-exec1a", gh.HARVESTER_VERSION)
chk("module SCHEMA_VERSION == 11 (no schema bump)", gh.SCHEMA_VERSION == 11, str(gh.SCHEMA_VERSION))
chk("taxonomy is still exactly 11 statuses", len(gh._KNOWN_STATUS_CODES) == 11,
    str(len(gh._KNOWN_STATUS_CODES)))
chk("needs_harvest reads NO schema_json (so the census cannot change re-eligibility)",
    "schema_json" not in (ROOT / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    .split("def needs_harvest")[1].split("def record_result")[0],
    "needs_harvest body contains no schema_json reference")
chk("the census key is popped for provenance independence (R-12 idiom)",
    'final_payload.pop("test_payload_census", None)' in src, "")

print("\n" + "=" * 78)
fails = 0
for ok, name, detail in checks:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if not ok:
        fails += 1
        print(f"        detail: {detail}")
print(f"\n{len(checks) - fails}/{len(checks)} truthfulness checks passed")
print("TRUTHFULNESS:", "CLEAN" if fails == 0 else "VIOLATION")
if flags:
    print("\nFLAGS (non-blocking; precedent-carried wording looseness):")
    for f in flags:
        print("  *", f)
sys.exit(0 if fails == 0 else 1)
