"""Regression tests for EXEC-1A (test-payload classifier + informational census).

Handoff: handoffs/EXEC-1A_coder_handoff.md (criteria E1-E10, verbatim). Stage
D of the owner-approved EXEC-1 program (D -> B -> C): classification and
MEASUREMENT only — the executor is stage B and nothing here builds or runs
one. The defining safety fence is ZERO EXECUTION of harvested content
(E10): the classifier's only analysis primitives are ast.literal_eval and
ast.parse, both static; a payload string that would write a file if executed
must leave no such file behind.

Coverage map:
- E1  classifier unit pins: the five classes, the exact precedence (io_pairs
      beats marker-bearing text embedded in io values; mixed io+code ->
      executable_code; mixed dict+unparseable -> other), the real corpus
      shapes (Codeforces repr dicts, the physics JSON tolerance spec, a
      def-test-assert string, a pytest import string), totality over
      malformed/hostile inputs (huge nesting, null bytes, oversized int,
      non-str elements, bare strings, empty/None), purity + determinism.
- E2  census counts EVERY normalize_row output at normalization time —
      duplicate-skipped and quarantined records included (end-to-end fake
      harvest with an exact five-key count).
- E3  sparse schema_json key with all five keys including explicit zeros;
      no key when the scan normalized zero records; SCHEMA_VERSION stays 11.
- E4  manifest entry surfacing (end-to-end through gh.run), including the
      absent-entry case for datasets that never reached a row loop.
- E5  no record changes: exact record field set, staging bytes carry no
      census key, _record_surface_sha invariance, dedup key target-only.
- E6  the census routes nothing: identical decisions for identical inputs
      regardless of payload class; taxonomy frozen at 11.
- E7  version pins follow the bump (0.10.0-exec1c).
- E10 zero execution: no file appears, and a module AST scan pins the
      execution-free surface (only re.compile; no exec/eval/compile calls).

No network access (HfApi/ask_gemma_schema_map/hf_load_dataset are
monkeypatched; the `datasets` package is never imported). No writes outside
tmp_path.
"""

import ast
import json
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

# Four-line defs: the slicer's minimum shape for the raw-code-file map, and
# plain short code for the test_col map. Distinct bodies keep content shas
# apart (dedup must not silently merge fixtures).
CODE_A = (
    "def add(a, b):\n"
    "    \"\"\"Add two numbers.\"\"\"\n"
    "    total = a + b\n"
    "    return total\n"
)
CODE_B = (
    "def mul(a, b):\n"
    "    \"\"\"Multiply two numbers.\"\"\"\n"
    "    total = a * b\n"
    "    return total\n"
)
CODE_C = (
    "def sub(a, b):\n"
    "    \"\"\"Subtract two numbers.\"\"\"\n"
    "    total = a - b\n"
    "    return total\n"
)
CODE_D = (
    "def neg(a):\n"
    "    \"\"\"Negate a number.\"\"\"\n"
    "    total = -a\n"
    "    return total\n"
)
CODE_E = (
    "def inc(a):\n"
    "    \"\"\"Increment a number.\"\"\"\n"
    "    total = a + 1\n"
    "    return total\n"
)
CODE_F = (
    "def dec(a):\n"
    "    \"\"\"Decrement a number.\"\"\"\n"
    "    total = a - 1\n"
    "    return total\n"
)
# Freshness-failing (DEPRECATED_SYMBOLS: np.int) — quarantined at admission;
# the census must still count it (E2: regardless of admission outcome).
DEPRECATED_CODE = (
    "def old_bitmask(values):\n"
    "    \"\"\"Legacy bitmask helper.\"\"\"\n"
    "    import numpy as np\n"
    "    return np.int(1)\n"
)
# No top-level def: the raw-code-file slicer yields ZERO records from this.
PLAIN_STMT = "value = 1\nprint(value)\nprint(value)\nprint(value)\n"

# Real corpus shapes measured by the architect census (2026-12-11): the
# Codeforces-style stringified I/O pair, and the physics JSON tolerance spec.
CODEFORCES_PAIR = "{'input': 'ApPLe', 'output': 'ApPLe'}"
PHYSICS_SPEC = '{"tolerance": 1e-06, "answer": 9.8, "unit": "m/s^2"}'

# test_col map: records carry unit_tests payloads (the classifier's input).
TEST_MAP = {
    "accept": True,
    "reason": "code column with tests column",
    "header_col": None,
    "target_col": "content",
    "test_col": "tests",
    "is_raw_code_file": False,
}
# raw-code-file map: the slicer path; PLAIN_STMT yields no records at all.
RAW_MAP = {
    "accept": True,
    "reason": "raw python source",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}


@dataclass
class _Card:
    """DatasetCardData-shaped double (hub 1.x exposes .license)."""

    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _EnrichedAPI:
    """hub-1.x-shaped double: accepts expand, serves every sort."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return list(self.items)


def _cfg(tmp_path: Path, tag: str, max_samples: int = 50) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": max_samples,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _patch_llm(monkeypatch: pytest.MonkeyPatch, schema_map: Optional[Dict[str, Any]] = None) -> None:
    monkeypatch.setattr(
        gh, "ask_gemma_schema_map",
        lambda **kwargs: dict(schema_map or TEST_MAP),
    )


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "python") -> Dict[str, Any]:
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


def _write_config(tmp_path: Path, max_samples: int = 50) -> str:
    cfg = {
        "harvester": {
            "top_k": 20,
            "max_samples_per_dataset": max_samples,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
        },
        "categories": {"python": {"search_query": "python code", "modality": "code"}},
    }
    path = tmp_path / "categories.yaml"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


def _read_manifest(tmp_path: Path) -> Optional[Dict[str, Any]]:
    path = tmp_path / "out" / "harvest_manifest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# ================================================== E1: classifier unit pins


def test_empty_and_none_are_absent():
    """E1 rule 1: the empty list and None (coerced to empty) are absent —
    and absent never falls through to the later rules."""
    assert gh.classify_test_payload([]) == "absent"
    assert gh.classify_test_payload(None) == "absent"
    assert gh.classify_test_payload(tuple()) == "absent"


def test_io_pairs_real_corpus_shape():
    """E1 rule 2 / E8 corpus shape: the Codeforces-style stringified I/O
    pair dict, single and repeated; EVERY element must literal-eval to a
    dict with BOTH input and output keys."""
    assert gh.classify_test_payload([CODEFORCES_PAIR]) == "io_pairs"
    assert gh.classify_test_payload([CODEFORCES_PAIR, "{'input': '5', 'output': '25'}"]) == "io_pairs"
    # Surrounding whitespace is stripped before the literal probe.
    assert gh.classify_test_payload(["   " + CODEFORCES_PAIR + "  "]) == "io_pairs"
    # An I/O dict missing either key is not an io_pair (falls to spec).
    assert gh.classify_test_payload(["{'input': 'a'}"]) == "spec"
    assert gh.classify_test_payload(["{'output': 'a'}"]) == "spec"


def test_executable_code_real_corpus_shapes():
    """E1 rule 3 / E8 corpus shapes: a def test_x(): assert ... string and
    a pytest import string (and the unittest import family)."""
    assert gh.classify_test_payload(["def test_x():\n    assert 1\n"]) == "executable_code"
    assert gh.classify_test_payload(["import pytest\n"]) == "executable_code"
    assert gh.classify_test_payload(["from unittest import TestCase\n"]) == "executable_code"
    assert gh.classify_test_payload(["import unittest.mock\n"]) == "executable_code"
    assert gh.classify_test_payload(["assert solution(1) == 1\n"]) == "executable_code"
    # Parses as Python but carries NO marker: not executable (E1 marker
    # heuristic — a plain assignment is never test code by itself).
    assert gh.classify_test_payload(["x = 1"]) == "other"
    # FunctionDef named without the test_ prefix is not a marker.
    assert gh.classify_test_payload(["def helper():\n    return 1\n"]) == "other"
    # Unparseable code never counts as executable.
    assert gh.classify_test_payload(["def broken(:\n"]) == "other"


def test_spec_real_corpus_shape():
    """E1 rule 4 / E8 corpus shape: the physics JSON tolerance spec
    (literal-evaluable dict that is not an io_pair) and list specs."""
    assert gh.classify_test_payload([PHYSICS_SPEC]) == "spec"
    assert gh.classify_test_payload(["{'fields': ['g', 'h']}", "[1, 2]"]) == "spec"
    # A bare scalar is not a dict/list container: not spec.
    assert gh.classify_test_payload(["1"]) == "other"


def test_precedence_conflicts():
    """E8 precedence conflicts, exactly as the handoff names them:
    - an all-io_pairs payload whose VALUES contain code-marker text stays
      io_pairs (markers are structural AST facts, not substrings);
    - mixed io + code -> executable_code (rule 2 fails, rule 3 fires);
    - mixed dict + unparseable -> other (rules 2 and 4 fail, no marker)."""
    embedded = "{'input': 'import pytest', 'output': 'def test_x(): assert 1'}"
    assert gh.classify_test_payload([embedded]) == "io_pairs"
    assert gh.classify_test_payload([embedded, CODEFORCES_PAIR]) == "io_pairs"
    assert gh.classify_test_payload([CODEFORCES_PAIR, "def test_x():\n    assert 1"]) == "executable_code"
    assert gh.classify_test_payload(["{'a': 1}", "not code ((("]) == "other"
    # absent beats every later rule on the empty payload.
    assert gh.classify_test_payload([]) == "absent"


def test_hostile_payloads_never_raise():
    """E1 totality / E8: huge nesting, null bytes, oversized integer
    literals, non-str elements (coerced per the List[str] contract), bare
    strings, non-iterable input — the function returns a class name and
    never propagates an exception."""
    hostiles = [
        ["(" * 20000 + "1" + ")" * 20000],
        ["\x00"],
        ["def test_x():\n    assert 1\x00"],
        ["9" * 100000],
        ["[" * 5000 + "1" + "]" * 5000],
        ["   ", "\t\n"],
        [b"import pytest"],
        [{"input": "a", "output": "b"}, 42, None],
        ["'" * 500],
        ["def test_x():" * 3],
    ]
    for payload in hostiles:
        got = gh.classify_test_payload(payload)  # must not raise
        assert got in gh.TEST_PAYLOAD_CLASSES, (payload[:1], got)
    # Non-container inputs still classify without raising.
    assert gh.classify_test_payload("def test_x():\n    assert 1") == "executable_code"
    assert gh.classify_test_payload(7) == "other"  # type: ignore[arg-type]
    # A real dict element coerces to its literal text and counts as io.
    assert gh.classify_test_payload([{"input": "c", "output": "d"}]) == "io_pairs"


def test_classifier_is_pure_and_deterministic():
    """E1: pure and deterministic — same input always yields the same
    class, and the input list is never mutated."""
    payload = ["{'input': 'a', 'output': 'b'}", "def test_x():\n    assert 1", "\x00"]
    snapshot = list(payload)
    first = gh.classify_test_payload(payload)
    assert payload == snapshot  # no mutation (E5 support pin)
    assert first == gh.classify_test_payload(list(payload)) == gh.classify_test_payload(payload)
    assert first in gh.TEST_PAYLOAD_CLASSES


def test_classification_never_executes_payload(tmp_path):
    """E10 pin: payloads that WOULD create a file if executed leave no
    file behind — in both the marker-bearing (executable_code) and the
    plain-expression (other) classifications."""
    victim = tmp_path / "exec1a_pwned.txt"
    marker_payload = f"import pytest\nwith open({str(victim)!r}, 'w') as fh:\n    fh.write('executed')\n"
    assert gh.classify_test_payload([marker_payload]) == "executable_code"
    assert not victim.exists()
    plain_payload = f"open({str(victim)!r}, 'w').write('executed')"
    assert gh.classify_test_payload([plain_payload]) == "other"
    assert not victim.exists()


def test_module_has_no_execution_surface():
    """E10 static pin over the module source: no exec/eval/compile BUILTIN
    calls anywhere; the only .compile calls remain re.compile (the E10
    battery grep); ast.literal_eval / ast.parse are the only payload
    parsing attributes; subprocess appears ONLY as the sanctioned surface
    (EXEC-1C iter-2 amendment): exactly one `import subprocess` at
    module top level and subprocess.run call sites ONLY inside the two
    sanctioned functions, as an EXACT per-function census —
    _io_exec_run_record (the EXEC-1B opt-in I/O-harness executor child
    spawn) has exactly ONE site and _exec1c_preflight (the EXEC-1C
    fail-closed `bwrap --version` and python3-resolve probes; harness
    probes, never candidate execution) has exactly TWO. Any subprocess.run
    anywhere else in the module (or an unexpected extra site inside those
    functions) fails this pin."""
    source = Path(gh.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    # Enclosing-function tracking (RC1: AST walk with parent chain).
    parents: Dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node

    def _enclosing_function(node: ast.AST) -> Optional[str]:
        current = parents.get(node)
        while current is not None:
            if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return current.name
            current = parents.get(current)
        return None

    subprocess_imports: List[ast.stmt] = []
    subprocess_run_sites: List[ast.Call] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id not in {"exec", "eval", "compile"}, (
                    f"builtin execution surface at module line {node.lineno}"
                )
            elif isinstance(func, ast.Attribute):
                if func.attr in {"exec", "eval", "compile"}:
                    assert func.attr == "compile" and isinstance(func.value, ast.Name) and func.value.id == "re", (
                        f"non-re.compile execution-family call at module line {node.lineno}"
                    )
                if (
                    func.attr == "run"
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "subprocess"
                ):
                    subprocess_run_sites.append(node)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""])
            if any(n.partition(".")[0] == "subprocess" for n in names):
                subprocess_imports.append(node)
    # EXEC-1B sanctioned surface: one top-level import (a from-import or a
    # function-nested import is NOT the sanctioned shape).
    assert len(subprocess_imports) == 1, (
        f"expected exactly one subprocess import, found lines "
        f"{[n.lineno for n in subprocess_imports]}"
    )
    imp = subprocess_imports[0]
    assert isinstance(imp, ast.Import) and any(imp is stmt for stmt in tree.body), (
        f"subprocess import at module line {imp.lineno} is not a top-level import"
    )
    # ...and an EXACT per-function census of subprocess.run call sites:
    # one EXEC-1B child-spawn site in _io_exec_run_record, two EXEC-1C
    # fail-closed probe sites in _exec1c_preflight — nowhere else.
    census: Dict[str, int] = {}
    for site in subprocess_run_sites:
        fn = _enclosing_function(site)
        census[fn] = census.get(fn, 0) + 1
    assert census == {"_io_exec_run_record": 1, "_exec1c_preflight": 2}, (
        f"unexpected subprocess.run census {census} "
        f"(sites at module lines {[n.lineno for n in subprocess_run_sites]})"
    )


# ==================================== E2/E3/E4/E5: fake-harvest census pins


def _seven_row_harvest(tmp_path, monkeypatch):
    """One dataset, seven normalized records covering every census class
    plus a same-scan duplicate (dedup-skipped) and a quarantined record
    (admission-failed) — both must STILL be counted (E2)."""
    rows = [
        {"content": CODE_A, "tests": CODEFORCES_PAIR},                      # io_pairs, staged
        {"content": CODE_B, "tests": "def test_mul():\n    assert mul(2, 3) == 6"},  # executable, staged
        {"content": CODE_C, "tests": PHYSICS_SPEC},                         # spec, staged
        {"content": CODE_D, "tests": "def broken(:"},                       # other, staged
        {"content": CODE_A, "tests": "{'input': '9', 'output': '9'}"},      # io_pairs, DUPLICATE skip
        {"content": CODE_E, "tests": []},                                   # absent, staged
        {"content": DEPRECATED_CODE, "tests": "import pytest"},             # executable, QUARANTINED
    ]
    db = _db(tmp_path, "census")
    _patch_llm(monkeypatch)
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "census"),
        _EnrichedAPI([_DS("org/census", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    return res, db


def test_census_counts_every_normalized_record(tmp_path, monkeypatch):
    """E2+E3: exact five-key counts over ALL normalize_row output —
    duplicate-skipped and quarantined records included — on a HARVESTED
    recording; rows_scanned proves the seven source rows were examined."""
    res, db = _seven_row_harvest(tmp_path, monkeypatch)
    assert res["datasets_harvested"] == 1
    row = db.dataset_row("org/census", "python")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 5  # 7 normalized - 1 dup skip - 1 quarantine
    assert row["quarantined"] == 1
    payload = _payload(db, "org/census")
    assert payload["rows_scanned"] == 7
    assert payload["test_payload_census"] == {
        "absent": 1,
        "io_pairs": 2,
        "executable_code": 2,
        "spec": 1,
        "other": 1,
    }
    db.close()


def test_census_carries_all_five_keys_with_explicit_zeros(tmp_path, monkeypatch):
    """E3 explicit-zero idiom (duplicate_of_provider precedent): a
    homogeneous io_pairs scan still records ALL FIVE class keys; the four
    unmeasured classes are 0, never missing."""
    rows = [{"content": CODE_A, "tests": CODEFORCES_PAIR}]
    db = _db(tmp_path, "zeros")
    _patch_llm(monkeypatch)
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "zeros"),
        _EnrichedAPI([_DS("org/zeros", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    census = _payload(db, "org/zeros")["test_payload_census"]
    assert census == {"absent": 0, "io_pairs": 1, "executable_code": 0, "spec": 0, "other": 0}
    assert list(census) == list(gh.TEST_PAYLOAD_CLASSES)
    db.close()


def test_census_key_absent_when_no_record_normalized(tmp_path, monkeypatch):
    """E3 sparse idiom: a scan that normalized ZERO records (every row
    dropped by the raw-code-file slicer) records no census key at all —
    neither in schema_json nor on the manifest entry."""
    rows = [{"content": PLAIN_STMT}, {"content": PLAIN_STMT}]
    db = _db(tmp_path, "sparse")
    _patch_llm(monkeypatch, RAW_MAP)
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "sparse"),
        _EnrichedAPI([_DS("org/sparse", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    payload = _payload(db, "org/sparse")
    assert payload["rows_scanned"] == 2  # examined, but nothing normalized
    assert "test_payload_census" not in payload
    entries = gh._category_manifest_entries(db, "python")
    assert all("test_payload_census" not in e for e in entries)
    db.close()


def test_census_surfaces_on_manifest_entry(tmp_path, monkeypatch):
    """E4: the per-dataset manifest entry surfaces test_payload_census
    exactly when the schema_json carries it (duplicate_of_provider
    surfacing precedent), end-to-end through run()."""
    items = [
        _DS("org/census", "sha1", "2026-01-01", card_data=_Card("mit")),
        _DS("org/empty", "sha2", "2026-01-01", card_data=_Card("mit")),
    ]
    streams = {
        "org/census": [
            {"content": CODE_A, "tests": CODEFORCES_PAIR},
            {"content": CODE_B, "tests": "def test_mul():\n    assert mul(2, 3) == 6"},
            {"content": CODE_C, "tests": PHYSICS_SPEC},
        ],
        "org/empty": [],  # EMPTY_DATASET: never reaches a row loop
    }
    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    _patch_llm(monkeypatch)
    cfg_path = _write_config(tmp_path)
    assert gh.run(["--config", cfg_path]) == 0

    manifest = _read_manifest(tmp_path)
    by_id = {e["dataset_id"]: e for e in manifest["datasets"]}
    assert by_id["org/census"]["test_payload_census"] == {
        "absent": 0,
        "io_pairs": 1,
        "executable_code": 1,
        "spec": 1,
        "other": 0,
    }
    # Datasets without a normalized-record scan surface nothing.
    assert "test_payload_census" not in by_id["org/empty"]
    conn = sqlite3.connect(str(tmp_path / "state.db"))
    try:
        stored = conn.execute(
            "SELECT schema_json FROM harvested_datasets WHERE dataset_id='org/census'"
        ).fetchone()[0]
    finally:
        conn.close()
    census = json.loads(stored)["test_payload_census"]
    assert census == by_id["org/census"]["test_payload_census"]


def test_census_manifest_entry_key_position(tmp_path, monkeypatch):
    """E4: the census rides the entry at its fixed END position after the
    twelve stable keys (the sparse-flag precedent) — and the entry gains
    nothing else."""
    rows = [{"content": CODE_A, "tests": CODEFORCES_PAIR}]
    db = _db(tmp_path, "keys")
    _patch_llm(monkeypatch)
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "keys"),
        _EnrichedAPI([_DS("org/keys", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    entry = gh._category_manifest_entries(db, "python")[0]
    assert list(entry) == [
        "dataset_id", "category", "rank_source", "sha", "last_modified",
        "status", "records_saved", "quarantined", "duplicates_skipped",
        "rows_scanned", "license", "updated_at", "test_payload_census",
    ]
    db.close()


def test_census_rewritten_each_scan_not_accumulated(tmp_path, monkeypatch):
    """R-12 semantics (the rows_scanned/truncated precedent): the census
    describes the LAST scan. A version bump whose new scan normalized only
    absent records leaves no trace of the previous io_pairs counts."""
    items = [_DS("org/rewind", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {"org/rewind": [{"content": CODE_A, "tests": CODEFORCES_PAIR}]}
    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    _patch_llm(monkeypatch)
    cfg_path = _write_config(tmp_path)
    assert gh.run(["--config", cfg_path]) == 0
    entry = _read_manifest(tmp_path)["datasets"][0]
    assert entry["test_payload_census"]["io_pairs"] == 1

    # Version bump: the new revision carries a payload-free row.
    items[0] = _DS("org/rewind", "sha2", "2026-02-01", card_data=_Card("mit"))
    streams = {"org/rewind": [{"content": CODE_F, "tests": []}]}
    assert gh.run(["--config", cfg_path]) == 0
    entry = _read_manifest(tmp_path)["datasets"][0]
    assert entry["test_payload_census"] == {
        "absent": 1,
        "io_pairs": 0,
        "executable_code": 0,
        "spec": 0,
        "other": 0,
    }


# ================================================= E5: export-surface pins


def _load_staging_records(tmp_path: Path, tag: str) -> List[Dict[str, Any]]:
    staging = sorted((tmp_path / f"out-{tag}" / "python" / "staging").glob("*.jsonl"))
    assert staging, "staging file missing"
    records: List[Dict[str, Any]] = []
    for path in staging:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    return records


def test_record_surface_sha_invariance_and_field_set(tmp_path, monkeypatch):
    """E5: the census is a SCHEMA-JSON signal ONLY. Staged records carry
    exactly the pre-EXEC-1A field set (no new record fields), the staging
    bytes carry no census key, the dedup content key stays target-only,
    and each record's _record_surface_sha matches the same record
    rebuilt from its known fields — identical export identity."""
    _seven_row_harvest(tmp_path, monkeypatch)
    records = _load_staging_records(tmp_path, "census")
    assert len(records) == 5
    for rec in records:
        assert set(rec) == {
            "domain", "header", "full_code", "unit_tests",
            "source_dataset", "sha", "harvested_at",
        }
        rebuilt = {
            "domain": rec["domain"],
            "header": rec["header"],
            "full_code": rec["full_code"],
            "unit_tests": rec["unit_tests"],
            "source_dataset": rec["source_dataset"],
            "sha": rec["sha"],
            "harvested_at": rec["harvested_at"],
        }
        assert gh._record_surface_sha(rec) == gh._record_surface_sha(rebuilt)
        # Dedup key untouched: target-only content identity (E5/E6).
        assert gh._record_content_sha(rec) == gh._content_sha256(rec["full_code"])
    raw = b"".join(
        p.read_bytes()
        for p in (tmp_path / "out-census" / "python" / "staging").glob("*.jsonl")
    )
    assert b"test_payload_census" not in raw
    assert b"payload_census" not in raw


def test_quarantine_staging_unchanged_and_counted(tmp_path, monkeypatch):
    """E5 + E2: the quarantined record is classified (census counts it),
    lands in the quarantine staging with the same legacy field set plus
    the pre-existing audit_failures stamp — the census adds no field."""
    _seven_row_harvest(tmp_path, monkeypatch)
    qdir = tmp_path / "out-census" / "python" / "staging" / "quarantine"
    qfiles = sorted(qdir.glob("*.jsonl")) if qdir.exists() else []
    assert qfiles, "quarantine staging file missing"
    lines = [
        json.loads(line)
        for path in qfiles
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lines) == 1
    rec = lines[0]
    assert rec["unit_tests"] == ["import pytest"]
    assert "audit_failures" in rec  # pre-existing quarantine stamp
    assert "test_payload_census" not in rec
    assert gh.classify_test_payload(rec["unit_tests"]) == "executable_code"


# ================================================= E6/E7: routing + version


def test_census_routes_nothing(tmp_path, monkeypatch):
    """E6: two IDENTICAL-shaped fake harvests differing ONLY in the
    payload class produce byte-equivalent decisions — same status, same
    records_saved/quarantined/duplicates, same needs_harvest outcomes —
    while their censuses differ (proving the payload varied and the
    decisions did not). The taxonomy stays frozen at 11 and SCHEMA_VERSION
    stays 11 (E3 no-bump pin)."""
    assert len(gh._KNOWN_STATUS_CODES) == 11  # frozen taxonomy (R-9)
    assert gh.SCHEMA_VERSION == 11  # EXEC-1A records NO schema bump (E3)
    assert "TEST_PAYLOAD_CENSUS" not in gh._KNOWN_STATUS_CODES

    results = {}
    for tag, tests in (("io", CODEFORCES_PAIR), ("code", "def test_x():\n    assert 1\n")):
        rows = [{"content": CODE_A, "tests": tests}]
        db = _db(tmp_path, tag)
        _patch_llm(monkeypatch)
        harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            _cfg(tmp_path, tag),
            _EnrichedAPI([_DS("org/route", "sha1", "2026-01-01")]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
        )
        row = db.dataset_row("org/route", "python")
        results[tag] = {
            "status": row["status"],
            "saved": row["records_saved"],
            "quarantined": row["quarantined"],
            "same_version": db.needs_harvest("org/route", "python", "sha1", "2026-01-01"),
            "bumped": db.needs_harvest("org/route", "python", "sha2", "2026-02-01"),
            "census": _payload(db, "org/route")["test_payload_census"],
        }
        db.close()
    io_run, code_run = results["io"], results["code"]
    assert io_run["status"] == code_run["status"] == "HARVESTED"
    assert io_run["saved"] == code_run["saved"] == 1
    assert io_run["quarantined"] == code_run["quarantined"] == 0
    assert io_run["same_version"] is False and code_run["same_version"] is False
    assert io_run["bumped"] is True and code_run["bumped"] is True
    # The payloads DID differ (non-vacuity): only the census sees it.
    assert io_run["census"]["io_pairs"] == 1 and code_run["census"]["io_pairs"] == 0
    assert code_run["census"]["executable_code"] == 1 and io_run["census"]["executable_code"] == 0


def test_version_constants_follow_the_bump(tmp_path):
    """E7: the code-state marker is the idlock1 build; SCHEMA_VERSION is
    unchanged at 11 (EXEC-1A adds no table — schema_json is the extension
    surface; the census never bumps it)."""
    assert gh.HARVESTER_VERSION == "0.10.0-exec1c"
    assert gh.SCHEMA_VERSION == 11
    db = HarvesterStateDB(str(tmp_path / "pin.db"))
    try:
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11
        tables = {
            r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "test_payload_census" not in "".join(tables)
    finally:
        db.close()
