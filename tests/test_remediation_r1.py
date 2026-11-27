"""Regression tests for remediation R-1 (schema-map parsing choke point).

Covers AUDIT_REPORT findings C-1, C-3 (R-1 portion), H-1a, and H-6 (partly):
markdown-fenced JSON replies, stringified booleans, "null" column strings,
hallucinated column names, the single repair re-prompt, the SCHEMA_INVALID
status, the literal-bool accept gate, and normalize_row defensive coercion.

No network access (urllib.request.urlopen is monkeypatched); the `datasets`
package is never imported.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import (
    HarvesterStateDB,
    SchemaMapError,
    ask_gemma_schema_map,
    harvest_category,
    normalize_row,
    parse_schema_map,
)


VALID_MAP = {
    "accept": True,
    "reason": "Clean Python instruction/code/test pairs.",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": "tests",
    "is_raw_code_file": False,
}
COLUMNS = ["prompt", "solution", "tests"]

SAMPLE_ROW = {
    "prompt": "def add(a, b):",
    "solution": 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b\n',
    "tests": ["assert add(2, 3) == 5"],
}


# ---------------------------------------------------------------- parse_schema_map


def test_parse_schema_map_strips_json_fence():
    raw = "```json\n" + json.dumps(VALID_MAP) + "\n```"
    sm = parse_schema_map(raw, COLUMNS)
    assert sm["accept"] is True
    assert sm["target_col"] == "solution"
    assert sm["header_col"] == "prompt"


def test_parse_schema_map_strips_bare_fence_with_surrounding_prose():
    raw = (
        "Here is the mapping you asked for:\n"
        "```\n" + json.dumps(VALID_MAP) + "\n```\n"
        "Let me know if you need anything else."
    )
    sm = parse_schema_map(raw, COLUMNS)
    assert sm["accept"] is True
    assert sm["target_col"] == "solution"


def test_parse_schema_map_extracts_object_from_plain_prose():
    raw = "Sure! " + json.dumps(VALID_MAP) + " Done."
    sm = parse_schema_map(raw, COLUMNS)
    assert sm["accept"] is True
    assert sm["test_col"] == "tests"


def test_parse_schema_map_string_booleans_coerced_to_literal_bools():
    sm = parse_schema_map(dict(VALID_MAP, accept="true", is_raw_code_file="false"), COLUMNS)
    assert sm["accept"] is True
    assert sm["is_raw_code_file"] is False

    sm_ci = parse_schema_map(dict(VALID_MAP, accept="False", is_raw_code_file="TRUE"), COLUMNS)
    assert sm_ci["accept"] is False
    assert sm_ci["is_raw_code_file"] is True


def test_parse_schema_map_null_column_strings_coerce_to_none():
    sm = parse_schema_map(dict(VALID_MAP, header_col="null", test_col="None"), COLUMNS)
    assert sm["header_col"] is None
    assert sm["test_col"] is None


def test_parse_schema_map_requires_target_col_when_accepted():
    with pytest.raises(SchemaMapError):
        parse_schema_map(dict(VALID_MAP, target_col="null"), COLUMNS)


def test_parse_schema_map_rejects_hallucinated_columns():
    for field in ("target_col", "header_col", "test_col"):
        with pytest.raises(SchemaMapError):
            parse_schema_map(dict(VALID_MAP, **{field: "no_such_column"}), COLUMNS)


def test_parse_schema_map_rejects_invalid_or_missing_accept():
    for bad in ("yes", 1, None, ""):
        with pytest.raises(SchemaMapError):
            parse_schema_map(dict(VALID_MAP, accept=bad), COLUMNS)
    missing = {k: v for k, v in VALID_MAP.items() if k != "accept"}
    with pytest.raises(SchemaMapError):
        parse_schema_map(missing, COLUMNS)


def test_parse_schema_map_rejects_non_object_and_broken_json():
    for raw in ("no json here", "[1, 2, 3]", '{"accept": true', 42):
        with pytest.raises(SchemaMapError):
            parse_schema_map(raw, COLUMNS)


def test_parse_schema_map_accepts_bytes_input():
    sm = parse_schema_map(("```json\n" + json.dumps(VALID_MAP) + "\n```").encode("utf-8"), COLUMNS)
    assert sm["accept"] is True


# ------------------------------------------------------- fake Gemma HTTP endpoint


class _FakeResponse:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc_info: Any) -> bool:
        return False


class _FakeGemmaEndpoint:
    """Stands in for urllib.request.urlopen; replays canned message contents."""

    def __init__(self, contents: List[str]):
        self.contents = list(contents)
        self.requests: List[Dict[str, Any]] = []

    def __call__(self, req: Any, timeout: Any = None) -> _FakeResponse:
        body = json.loads(req.data.decode("utf-8"))
        self.requests.append(body)
        content = self.contents[len(self.requests) - 1]
        payload = json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")
        return _FakeResponse(payload)


def _patch_gemma(monkeypatch: pytest.MonkeyPatch, contents: List[str]) -> _FakeGemmaEndpoint:
    endpoint = _FakeGemmaEndpoint(contents)
    monkeypatch.setattr(gh.urllib.request, "urlopen", endpoint)
    return endpoint


def _ask(sample_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    return ask_gemma_schema_map(
        dataset_id="org/qa",
        category="python",
        modality="code",
        sample_rows=sample_rows,
        model="gemma3:12b",
        base_url="http://127.0.0.1:9/v1",
        api_key="local",
    )


# ---------------------------------------------------------- ask_gemma_schema_map


def test_ask_gemma_accepts_fenced_reply_without_crash(monkeypatch):
    fenced = "```json\n" + json.dumps(VALID_MAP) + "\n```"
    endpoint = _patch_gemma(monkeypatch, [fenced])
    sm = _ask([SAMPLE_ROW])
    assert sm["accept"] is True
    assert sm["target_col"] == "solution"
    assert len(endpoint.requests) == 1


def test_ask_gemma_repairs_once_with_concrete_validation_error(monkeypatch):
    bad = '```json\n{"accept": true, "target_col": "code"}\n```'  # fenced + hallucinated column
    good = json.dumps(VALID_MAP)
    endpoint = _patch_gemma(monkeypatch, [bad, good])
    sm = _ask([SAMPLE_ROW])
    assert sm["accept"] is True
    assert sm["target_col"] == "solution"
    assert sm["is_raw_code_file"] is False
    # exactly one repair re-prompt (2 LLM calls total)
    assert len(endpoint.requests) == 2
    repair_prompt = endpoint.requests[1]["messages"][-1]["content"]
    assert "not present in the dataset rows" in repair_prompt


def test_ask_gemma_raises_schema_map_error_after_failed_repair(monkeypatch):
    bad = json.dumps({"accept": True, "target_col": "code"})
    endpoint = _patch_gemma(monkeypatch, [bad, bad, bad])
    with pytest.raises(SchemaMapError):
        _ask([SAMPLE_ROW])
    # no third attempt: repair is capped at a single re-prompt
    assert len(endpoint.requests) == 2


# ------------------------------------------------------------- harvest_category


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False


class _API:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _run_harvest(cfg: Dict[str, Any], db: HarvesterStateDB, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    api = _API([_DS("org/ds", "shaA", "2026-01-01")])
    return harvest_category(
        "python",
        {"search_query": "p", "modality": "code"},
        cfg,
        api,
        db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(rows),
    )


def test_harvest_records_schema_invalid_on_hallucinated_column(tmp_path, monkeypatch):
    hallucinated = json.dumps(
        {"accept": True, "reason": "code column", "header_col": None,
         "target_col": "code", "test_col": None, "is_raw_code_file": True}
    )
    endpoint = _patch_gemma(monkeypatch, [hallucinated, hallucinated])
    db = _db(tmp_path, "scinvalid")
    code = 'def f():\n    """D."""\n    return 1\n'
    res = _run_harvest(_cfg(tmp_path, "scinvalid"), db, [{"content": code}])

    status, saved, schema_json = db.conn.execute(
        "SELECT status, records_saved, schema_json FROM harvested_datasets"
    ).fetchone()
    assert status == "SCHEMA_INVALID"  # short bounded status, no raw exception text
    assert len(status) <= 64
    assert saved == 0
    detail = json.loads(schema_json)
    assert "repair" in detail.get("reason", "") and "code" in detail.get("reason", "")

    # exactly one repair attempt (2 LLM calls), and the dataset stays re-eligible
    assert len(endpoint.requests) == 2
    assert db.needs_harvest("org/ds", "python", "shaA", "2026-01-01") is True
    db.close()

    out_dir = tmp_path / "out-scinvalid" / "python"
    assert res["datasets_harvested"] == 0
    assert not (out_dir / "train.jsonl").read_text(encoding="utf-8").strip()
    assert not (out_dir / "eval.jsonl").read_text(encoding="utf-8").strip()


def test_accept_gate_requires_literal_bool_true(tmp_path, monkeypatch):
    for i, accept_value in enumerate(("true", "false", "yes", 1)):
        raw_map = {
            "accept": accept_value,
            "header_col": None,
            "target_col": "content",
            "test_col": None,
            "is_raw_code_file": True,
        }
        monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kw: dict(raw_map))
        db = _db(tmp_path, f"gate{i}")
        cfg = _cfg(tmp_path, f"gate{i}")
        res = _run_harvest(cfg, db, [{"content": 'def f():\n    """D."""\n    return 1\n'}])

        row = db.conn.execute(
            "SELECT status, records_saved FROM harvested_datasets"
        ).fetchone()
        db.close()
        assert row == ("REJECTED_BY_GEMMA", 0), f"accept={accept_value!r} must not be harvested"
        assert res["datasets_harvested"] == 0
        assert res["datasets_rejected"] == 1
        assert not (tmp_path / f"out-gate{i}" / "python" / "train.jsonl").read_text(encoding="utf-8").strip()


# --------------------------------------------------------- normalize_row defense


def test_normalize_row_coerces_string_booleans():
    schema_bool = dict(VALID_MAP)
    schema_str = dict(VALID_MAP, accept="true", is_raw_code_file="false")
    out_bool = normalize_row(SAMPLE_ROW, "python", "ds", schema_bool)
    out_str = normalize_row(SAMPLE_ROW, "python", "ds", schema_str)
    assert len(out_bool) == 1
    # "false" (string) must no longer be truthy -> no silent AST-slice record loss
    assert out_str == out_bool


def test_normalize_row_treats_null_header_col_like_none():
    row_with_null_key = dict(SAMPLE_ROW, null="NOT A HEADER")
    out_null = normalize_row(row_with_null_key, "physics", "ds", dict(VALID_MAP, header_col="null"))
    out_none = normalize_row(row_with_null_key, "physics", "ds", dict(VALID_MAP, header_col=None))
    assert out_null == out_none
    assert out_null and out_null[0]["header"] == ""
