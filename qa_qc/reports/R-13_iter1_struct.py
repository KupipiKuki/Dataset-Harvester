"""QAQC structural checks for R-13:
  S1  exactly ONE parse_schema_map call inside harvest_category (no third layer)
  S2  the cache-hit path hands the REHYDRATED canonical map to normalize_row
  S3  the cache-hit path never calls ask_gemma_schema_map
  S4  no new module-level helper that re-implements validation
  S5  the cache-hit path does not reuse the preview iterator (no `preview_rows`
      consumption after the verdict block)
"""
import ast
import json
import sys
from pathlib import Path

REPO = Path(r"O:\Data\Programming\Github\Dataset Harvester")
sys.path.insert(0, str(REPO))
import gemma_dataset_harvester as gh  # noqa: E402

SRC = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
tree = ast.parse(SRC)
fails = []


def ok(name, cond, detail=""):
    print(f"[{'OK ' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))
    if not cond:
        fails.append(name)


fn = None
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == "harvest_category":
        fn = node
assert fn is not None

calls = [n for n in ast.walk(fn)
         if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "parse_schema_map"]
ok("S1 exactly ONE parse_schema_map call site inside harvest_category",
   len(calls) == 1, f"call lines={[c.lineno for c in calls]}")
args = calls[0].args if calls else []
ok("S1 the single call site passes the LIVE preview key union (2nd positional arg)",
   len(args) == 2 and isinstance(args[1], ast.Name) and args[1].id == "preview_keys",
   ast.dump(args[1]) if len(args) > 1 else "n/a")

# S2/S3: runtime evidence
CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    total = a + b\n    return total\n"
ACCEPT = {"accept": True, "reason": "r", "header_col": None, "target_col": "content",
          "test_col": None, "is_raw_code_file": True}
import tempfile
TMP = Path(tempfile.mkdtemp())


class _DS:
    def __init__(self, i, s, m):
        self.id, self.sha, self.last_modified, self.gated, self.card_data = i, s, m, False, None


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


db = gh.HarvesterStateDB(str(TMP / "s.db"))
items = [_DS("org/x", "sha1", "2026-01-01")]
cfg = {"top_k": 5, "max_samples_per_dataset": 5, "eval_holdout_ratio": 0.25,
       "output_dir": str(TMP / "out"),
       "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
ask_calls = {"n": 0}
norm_seen = []


def fake_ask(**kw):
    ask_calls["n"] += 1
    return dict(ACCEPT)


real_norm = gh.normalize_row


def spy_norm(row, category, ds_id, schema_map):
    norm_seen.append(json.loads(json.dumps(schema_map, default=str)))
    return real_norm(row, category, ds_id, schema_map)


gh.ask_gemma_schema_map = fake_ask
gh.normalize_row = spy_norm
gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                    _API(items), db,
                    dataset_loader=lambda ds_id, split="train", streaming=True:
                    iter([{"content": CODE_A}]))
ok("S3 LLM path calls ask_gemma_schema_map exactly once",
   ask_calls["n"] == 1, f"ask_calls={ask_calls['n']}")

items[0] = _DS("org/x", "sha2", "2026-02-01")
norm_seen.clear()
gh.harvest_category("python", {"search_query": "q", "modality": "code"}, cfg,
                    _API(items), db,
                    dataset_loader=lambda ds_id, split="train", streaming=True:
                    iter([{"content": CODE_A}]))
ok("S3 cache-hit path calls ask_gemma_schema_map ZERO times", ask_calls["n"] == 1,
   f"ask_calls_total={ask_calls['n']}")
ok("S2 the cache-hit path hands a CANONICAL literal-typed map to normalize_row",
   bool(norm_seen) and norm_seen[0]["accept"] is True
   and norm_seen[0]["target_col"] == "content"
   and norm_seen[0]["is_raw_code_file"] is True
   and set(norm_seen[0]) == {"accept", "reason", "header_col", "target_col", "test_col",
                             "is_raw_code_file"},
   f"norm_schema_map={norm_seen[0] if norm_seen else None}")
gh.normalize_row = real_norm

# S4: module-level helpers added by R-13 must not re-implement validation
SCRATCH_MOD = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\R13_scratch\gemma_dataset_harvester.py")
old_tree = ast.parse(SCRATCH_MOD.read_text(encoding="utf-8"))


def top_funcs(t):
    return {n.name for n in t.body if isinstance(n, ast.FunctionDef)}


def top_classes(t):
    return {n.name: {m.name for m in n.body if isinstance(m, ast.FunctionDef)}
            for n in t.body if isinstance(n, ast.ClassDef)}


old_f, new_f = top_funcs(old_tree), top_funcs(tree)
ok("S4 exactly ONE new module-level function (_column_fingerprint, a pure key encoder)",
   (new_f - old_f) == {"_column_fingerprint"},
   f"new module-level funcs = {sorted(new_f - old_f)}")
old_c, new_c = top_classes(old_tree), top_classes(tree)
new_methods = {c: sorted(new_c.get(c, set()) - old_c.get(c, set())) for c in new_c}
added_methods = {c: m for c, m in new_methods.items() if m}
ok("S4 exactly two NEW class methods, both cache accessors",
   added_methods == {"HarvesterStateDB": ["lookup_schema_map", "store_schema_map"]},
   str(added_methods))
ok("S4 no new module-level validation/parsing helper was introduced",
   not any(any(k in d.lower() for k in ("parse", "validate", "coerce", "normal", "canonical"))
           for d in sorted(new_f - old_f)),
   str(sorted(new_f - old_f)))

# S5: the preview rows must not be consumed by the row loop after the verdict
preview_consumption = [n.lineno for n in ast.walk(fn)
                       if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name)
                       and n.value.id == "preview_rows"]
ok("S5 preview_rows is not indexed/sliced anywhere in harvest_category "
   "(the preview iterator is never reused for the bulk pass)",
   not preview_consumption, f"preview_rows subscripts at lines {preview_consumption}")

print()
print(f"===== structural checks: {5 - len(fails)}/5 passed =====")
sys.exit(1 if fails else 0)
