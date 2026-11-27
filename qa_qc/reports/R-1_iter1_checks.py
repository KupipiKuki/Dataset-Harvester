"""QA/QC adversarial spot-checks for R-1 (read-only; no repo mutation).

Run: python qa_qc/reports/R-1_iter1_checks.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gemma_dataset_harvester as gh  # noqa: E402

COLS = ["prompt", "solution", "tests"]
BASE = {"accept": True, "reason": "r", "header_col": "prompt",
        "target_col": "solution", "test_col": "tests", "is_raw_code_file": False}


def show(label, fn):
    try:
        out = fn()
        print(f"[OK ] {label}: {out!r}")
    except gh.SchemaMapError as exc:
        print(f"[RAISE SchemaMapError] {label}: {exc}")
    except Exception as exc:  # noqa: BLE001
        print(f"[RAISE {type(exc).__name__}] {label}: {exc}")


print("== parse_schema_map adversarial inputs ==")
show("nested fences (fence inside fence)",
     lambda: gh.parse_schema_map("```json\n```json\n" + json.dumps(BASE) + "\n```\n```", COLS))
show("fence + trailing prose after closing fence",
     lambda: gh.parse_schema_map("```json\n" + json.dumps(BASE) + "\n```\nHope that helps!", COLS))
show("closing fence on same line as object",
     lambda: gh.parse_schema_map("```json\n" + json.dumps(BASE) + "```", COLS))
show("uppercase TRUE / mixed False",
     lambda: gh.parse_schema_map(dict(BASE, accept="TRUE", is_raw_code_file="False"), COLS))
show("header_col='NULL' (uppercase), target_col valid",
     lambda: gh.parse_schema_map(dict(BASE, header_col="NULL"), COLS))
show("trailing comma in JSON",
     lambda: gh.parse_schema_map('{"accept": true, "target_col": "solution",}', COLS))
show("empty-string reply", lambda: gh.parse_schema_map("", COLS))
show("whitespace reply", lambda: gh.parse_schema_map("   \n\t ", COLS))
show("prose with brace before JSON object",
     lambda: gh.parse_schema_map('Here { is the mapping: {"accept": true, "target_col": "solution"}', COLS))
show("missing is_raw_code_file key (default?)",
     lambda: gh.parse_schema_map({"accept": True, "target_col": "solution"}, COLS))
show("missing test_col/header_col keys (defaults None?)",
     lambda: gh.parse_schema_map({"accept": True, "target_col": "solution"}, COLS))
show("preview_columns=None escape hatch (no existence check)",
     lambda: gh.parse_schema_map({"accept": True, "target_col": "made_up"}, None))
show("accept=false string, no target_col",
     lambda: gh.parse_schema_map({"accept": "false"}, COLS))
show("accept=1 int (strictly rejected?)",
     lambda: gh.parse_schema_map(dict(BASE, accept=1), COLS))
show("column name with surrounding whitespace",
     lambda: gh.parse_schema_map(dict(BASE, target_col="  solution  "), COLS))
show("bytes with BOM + fence",
     lambda: gh.parse_schema_map(("\ufeff```json\n" + json.dumps(BASE) + "\n```").encode("utf-8"), COLS))

print()
print("== root-cause generality of normalize_row coercion ==")
row = {"prompt": "p", "solution": "s", "tests": ["t"], "null": "NOT A HEADER"}
show("normalize_row is_raw_code_file='FALSE' vs False (python category)",
     lambda: [len(gh.normalize_row(row, "python", "ds", dict(BASE, is_raw_code_file=v)))
              for v in ("FALSE", False, "false", None, 0)])
show("normalize_row test_col='Null' / 'NONE' / ' '",
     lambda: [gh.normalize_row(row, "physics", "ds", dict(BASE, test_col=v))[0]["unit_tests"]
              for v in ("Null", "NONE", " ", "tests")])
show("normalize_row target_col='NULL' (no target -> no records?)",
     lambda: gh.normalize_row(row, "physics", "ds", dict(BASE, target_col="NULL")))

print()
print("== repair / status detail sizing ==")
print("status literal:", "SCHEMA_INVALID", "len:", len("SCHEMA_INVALID"))
bounded = json.dumps({"reason": ("x" * 5000)[:500]})
print("schema_json detail payload length with 5000-char error:", len(bounded))

print()
print("== end-to-end accept gate through the REAL ask_gemma_schema_map path ==")
import tempfile  # noqa: E402

from dataclasses import dataclass  # noqa: E402
from typing import List  # noqa: E402


class _Resp:
    def __init__(self, payload: bytes):
        self._p = payload

    def read(self):
        return self._p

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Endpoint:
    def __init__(self, contents: List[str]):
        self.contents = list(contents)
        self.calls = 0

    def __call__(self, req, timeout=None):
        self.calls += 1
        content = self.contents[min(self.calls - 1, len(self.contents) - 1)]
        return _Resp(json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8"))


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False


class _API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None):
        return self.items if sort == "downloads" else []


_REAL_URLOPEN = gh.urllib.request.urlopen


def _harvest(replies, tmp, tag, row):
    ep = _Endpoint(replies)
    gh.urllib.request.urlopen = ep
    try:
        cfg = {"top_k": 5, "max_samples_per_dataset": 10, "eval_holdout_ratio": 0.25,
               "output_dir": str(Path(tmp) / f"out-{tag}"),
               "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"}}
        db = gh.HarvesterStateDB(str(Path(tmp) / f"state-{tag}.db"))
        gh.harvest_category("python", {"search_query": "p", "modality": "code"}, cfg,
                            _API([_DS("org/ds", "shaA", "2026-01-01")]), db,
                            dataset_loader=lambda *a, **k: iter([row]))
        rec = db.conn.execute("SELECT status, records_saved FROM harvested_datasets").fetchone()
        out = Path(cfg["output_dir"]) / "python" / "train.jsonl"
        body = out.read_text(encoding="utf-8").strip() if out.exists() else ""
        db.close()
        return rec, ep.calls, body
    finally:
        gh.urllib.request.urlopen = _REAL_URLOPEN


ROW = {"prompt": "p", "solution": 'def f():\n    """D."""\n    return 1\n'}

with tempfile.TemporaryDirectory() as tmp:
    # real path: LLM says accept: "false" (string) -> must be REJECTED, not harvested
    rec, calls, body = _harvest(['{"accept": "false", "target_col": "solution"}'], tmp, "strfalse", ROW)
    print(f"accept='false' string via real path -> status/records={rec}, llm_calls={calls}, output_empty={body == ''}")

    # real path: accept: 1 (invalid) -> repair -> SCHEMA_INVALID with bounded status
    rec, calls, body = _harvest(['{"accept": 1, "target_col": "solution"}'], tmp, "intaccept", ROW)
    print(f"accept=1 int via real path -> status/records={rec}, llm_calls={calls}, output_empty={body == ''}")

    # real path: fenced + hallucinated header_col -> repair -> harvested
    good = json.dumps({"accept": True, "header_col": "prompt", "target_col": "solution",
                       "test_col": None, "is_raw_code_file": False})
    rec, calls, body = _harvest(['```json\n{"accept": true, "header_col": "nope"}\n```', good], tmp, "repair", ROW)
    print(f"fenced+hallucinated then good -> status/records={rec}, llm_calls={calls}, harvested_row={bool(body)}")

print()
print("== pyflakes-relevant: this script has no repo mutations ==")
print("ok")