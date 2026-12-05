"""Regression tests for remediation R-13 (schema-map cache, Opt-1).

Task row (AUDIT_REPORT.md section 6, verbatim): "R-13 | P2 | Schema-map
cache keyed by column fingerprint (skip LLM when unchanged) | Opt-1, cost
| 0.5 dd | Second run with identical columns makes 0 LLM calls (counter
in manifest)".

Acceptance evidence mapping (the brief's two clauses):
- "Second run with identical columns makes 0 LLM calls": pinned at the
  honest layer — an UNCHANGED catalog is skip-driven (needs_harvest,
  test_run_second_run_identical_catalog_zero_llm_calls), while the
  cache's own contribution is a re-harvest (upstream version change)
  with UNCHANGED columns: zero LLM calls, nonzero hits
  (test_version_bump_same_columns_hits_cache_zero_llm_calls and the
  run()-level test_run_version_bump_same_columns_zero_llm_calls_and_
  manifest_counters).
- "(counter in manifest)": the bounded schema_cache_hits /
  schema_cache_misses scalars ride the category summary, which rides
  manifest["categories"] verbatim — asserted through the real run()
  manifest, not a reconstructed dict.

Binding items covered:
- [carried R-1] every rehydrated entry passes back through the ONE
  strict choke point (parse_schema_map) with the live preview keys;
  poisoned rows (hallucinated column, non-coercible boolean, broken
  JSON) are MISSes, never silently accepted; there is NO third parsing
  layer (the rehydrated map is produced by parse_schema_map itself).
- [carried R-1 suggestion, adopted] preview_columns is a REQUIRED
  positional argument of parse_schema_map — pinned here so no future
  caller can silently skip existence validation.
- [carried R-12, BINDING] pipeline shape: preview -> close -> verdict
  (cache hit OR LLM) -> FRESH bulk open. A cache hit must NOT reuse the
  preview iterator; the stream lifecycle event log is pinned on BOTH
  paths (test_cache_hit_preserves_r12_stream_lifecycle and the
  test_fence_llm_path_lifecycle_unchanged fence).
- Invalidation honesty: keyed by (category, dataset_id, column
  fingerprint), deliberately NOT the upstream sha/last_modified —
  a version bump with identical column names reuses the verdict
  (that is the feature); the R-3 harvest-site re-validation and R-5
  sha-driven eligibility stay authoritative.
- Cached REJECTED verdicts re-record REJECTED_BY_GEMMA without an LLM
  call (rejections are the expensive steady-state waste); unvalidated
  replies (SCHEMA_INVALID / GEMMA_ERROR) cache nothing.

Design decisions pinned for the auditor:
- dedicated `schema_map_cache` table (schema v5) over harvest_meta KV:
  composite primary key (category, dataset_id, col_fingerprint), clean
  upsert semantics, no stringly-typed key encoding; category is IN the
  key because the Gemma verdict is category-relative (the prompt names
  the target category) — test_cache_key_is_category_scoped.
- Truthfulness pin on the one inherent leniency of reusing the R-1
  choke point: a cache row carrying COERCIBLE string booleans ("true"/
  "false") re-normalizes exactly as an LLM reply would — the pipeline
  and every persisted surface only ever see the canonical literal-typed
  map (test_coercible_string_boolean_row_normalizes_canonical).

Fence pins (legitimately pass on BOTH pre- and post-fix sources; they
guard surfaces this task must not disturb): the LLM-path stream
lifecycle and parse_schema_map strictness on direct calls.

Falsification inventory (declared for QAQC; verified against pre-fix
HEAD 2902a06 in a scratch worktree): the 22 new-behavior tests below
FAIL on the pre-fix source (AttributeError: no _column_fingerprint /
no lookup_schema_map / store_schema_map, sqlite3 "no such table:
schema_map_cache", KeyError: no schema_cache_* counters,
SCHEMA_VERSION == 4, parse_schema_map signature pin, and the LLM
call-count deltas the cache eliminates); the 2 test_fence_* tests
pass on BOTH sides by design.
"""

import inspect
import json
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category, parse_schema_map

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

ACCEPT_MAP = {
    "accept": True,
    "reason": "raw python source",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}
REJECT_MAP = {
    "accept": False,
    "reason": "irrelevant for the target category",
    "header_col": None,
    "target_col": None,
    "test_col": None,
    "is_raw_code_file": False,
}


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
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


def _spy_llm(monkeypatch: pytest.MonkeyPatch, schema_map: Dict[str, Any],
             calls: Optional[Dict[str, int]] = None) -> None:
    """Canned Gemma verdict (no network); optionally counts calls."""

    def fake(**kwargs: Any) -> Dict[str, Any]:
        if calls is not None:
            calls["llm"] += 1
        return dict(schema_map)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", fake)


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "python") -> Dict[str, Any]:
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


def _cache_rows(db: HarvesterStateDB, category: str = "python") -> List[tuple]:
    return db.conn.execute(
        "SELECT category, dataset_id, col_fingerprint, schema_json FROM schema_map_cache"
        " WHERE category=?",
        (category,),
    ).fetchall()


# ----------------------------------------------- (a) fingerprint units


def test_column_fingerprint_order_stable_and_collision_free():
    """The cache key fragment is the sorted union as a canonical JSON
    array: input order never matters, and the encoding cannot collide
    the way a delimiter join would."""
    assert gh._column_fingerprint({"b", "a"}) == gh._column_fingerprint(["a", "b"])
    assert gh._column_fingerprint(iter(["b", "a"])) == gh._column_fingerprint(("a", "b"))
    fp = gh._column_fingerprint({"content", "prompt", "tests"})
    assert isinstance(fp, str)
    assert json.loads(fp) == ["content", "prompt", "tests"]  # sorted, round-trips
    # The delimiter-join collision class: {"a,b", "c"} vs {"a", "b,c"}
    # would both join to "a,b,c"; the JSON array keeps them distinct.
    assert gh._column_fingerprint({"a,b", "c"}) != gh._column_fingerprint({"a", "b,c"})
    assert gh._column_fingerprint({"a,b", "c"}) == '["a,b", "c"]'


def test_column_fingerprint_ignores_row_order_in_pipeline(tmp_path, monkeypatch):
    """Pipeline-level order stability: two versions whose preview rows
    present the same columns in different dict-insertion order share one
    fingerprint, so the second harvest is a HIT (no LLM call)."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "order")
    items = [_DS("org/ord", "sha1", "2026-01-01")]

    def rows_v1(ds_id: str, split: str = "train", streaming: bool = True):
        return iter([{"content": CODE_A, "meta": "x"}])

    def rows_v2(ds_id: str, split: str = "train", streaming: bool = True):
        # same column SET, reversed insertion order
        return iter([{"meta": "x", "content": CODE_A}])

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "order"), _EnrichedAPI(items), db, dataset_loader=rows_v1,
    )
    assert calls["llm"] == 1
    items[0] = _DS("org/ord", "sha2", "2026-02-01")  # version bump

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "order"), _EnrichedAPI(items), db, dataset_loader=rows_v2,
    )
    assert calls["llm"] == 1  # unchanged columns -> cache hit, no new call
    assert res["schema_cache_hits"] == 1
    assert res["schema_cache_misses"] == 0
    db.close()


# ------------------------------------------------- (b) DB-layer units


def test_store_and_lookup_schema_map_roundtrip(tmp_path):
    """store_schema_map persists the canonical map as JSON text;
    lookup returns exactly those bytes; upsert preserves created_at and
    bumps updated_at."""
    db = _db(tmp_path, "rt")
    db.store_schema_map("python", "org/ds", '["content"]', ACCEPT_MAP)
    stored = db.lookup_schema_map("python", "org/ds", '["content"]')
    assert stored is not None
    assert json.loads(stored) == ACCEPT_MAP
    # rehydration through the choke point round-trips the identical map
    assert parse_schema_map(stored, {"content"}) == ACCEPT_MAP

    created, updated = db.conn.execute(
        "SELECT created_at, updated_at FROM schema_map_cache"
        " WHERE category='python' AND dataset_id='org/ds'"
    ).fetchone()
    db.store_schema_map("python", "org/ds", '["content"]', dict(ACCEPT_MAP, reason="refreshed"))
    created2, updated2 = db.conn.execute(
        "SELECT created_at, updated_at FROM schema_map_cache"
        " WHERE category='python' AND dataset_id='org/ds'"
    ).fetchone()
    assert created2 == created  # first-capture provenance preserved
    assert json.loads(db.lookup_schema_map("python", "org/ds", '["content"]'))["reason"] == "refreshed"
    assert created2 is not None and updated2 is not None
    db.close()


def test_lookup_miss_returns_none(tmp_path):
    db = _db(tmp_path, "miss")
    assert db.lookup_schema_map("python", "org/none", '["content"]') is None
    db.store_schema_map("python", "org/ds", '["content"]', ACCEPT_MAP)
    # wrong fingerprint, wrong dataset, wrong category: all misses
    assert db.lookup_schema_map("python", "org/ds", '["other"]') is None
    assert db.lookup_schema_map("python", "org/other", '["content"]') is None
    assert db.lookup_schema_map("physics", "org/ds", '["content"]') is None
    db.close()


def test_cache_key_is_category_scoped(tmp_path):
    """Design-decision pin: the Gemma verdict is CATEGORY-relative (the
    prompt names the target category), so category is part of the cache
    key — one category's cached verdict must never be served to another."""
    db = _db(tmp_path, "catscope")
    db.store_schema_map("python", "org/ds", '["content"]', ACCEPT_MAP)
    assert db.lookup_schema_map("physics", "org/ds", '["content"]') is None

    db.store_schema_map("physics", "org/ds", '["content"]', REJECT_MAP)
    assert json.loads(db.lookup_schema_map("python", "org/ds", '["content"]'))["accept"] is True
    assert json.loads(db.lookup_schema_map("physics", "org/ds", '["content"]'))["accept"] is False
    # two coexisting rows, one per (category, dataset, fingerprint)
    assert len(db.conn.execute(
        "SELECT 1 FROM schema_map_cache WHERE dataset_id='org/ds'"
    ).fetchall()) == 2
    db.close()


# ------------------------- (c) cache semantics through harvest_category


def test_version_bump_same_columns_hits_cache_zero_llm_calls(tmp_path, monkeypatch):
    """The R-13 core: a re-harvest (upstream version change) with
    UNCHANGED columns makes ZERO LLM calls — the cached validated map
    is reused, the fresh bulk row loop still runs (rows_scanned again),
    and the outcome recording is identical to the LLM path's."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "bump")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    res1 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "bump"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res1["schema_cache_misses"] == 1
    assert res1["schema_cache_hits"] == 0
    assert calls["llm"] == 1
    assert res1["datasets_harvested"] == 1
    assert db.dataset_row("org/ds", "python")["status"] == "HARVESTED"
    # the validated map was cached
    assert len(_cache_rows(db)) == 1
    assert json.loads(_cache_rows(db)[0][3]) == ACCEPT_MAP

    # version bump, identical columns: needs_harvest re-enables, the
    # cache answers the verdict, no LLM call is made
    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res2 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "bump"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 1  # ZERO new LLM calls
    assert res2["schema_cache_hits"] == 1
    assert res2["schema_cache_misses"] == 0
    assert res2["datasets_harvested"] == 1  # the row loop genuinely ran
    row = db.dataset_row("org/ds", "python")
    assert row["status"] == "HARVESTED"
    assert row["sha"] == "sha2"
    assert row["records_saved"] == 1  # self-presence rewrite of surviving content
    assert _payload(db, "org/ds")["rows_scanned"] == 1  # fresh bulk scan re-ran
    db.close()


def test_cached_rejected_verdict_records_rejected_without_llm_call(tmp_path, monkeypatch):
    """A cached REJECTED map re-records REJECTED_BY_GEMMA without an LLM
    call — rejections are the expensive steady-state waste the cache
    exists to eliminate."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, REJECT_MAP, calls)
    db = _db(tmp_path, "rej")
    items = [_DS("org/rej", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    res1 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "rej"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res1["datasets_rejected"] == 1
    assert calls["llm"] == 1
    assert db.dataset_row("org/rej", "python")["status"] == "REJECTED_BY_GEMMA"

    items[0] = _DS("org/rej", "sha2", "2026-02-01")  # version bump, same columns
    res2 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "rej"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 1  # no new LLM call for the cached rejection
    assert res2["schema_cache_hits"] == 1
    assert res2["datasets_rejected"] == 1
    row = db.dataset_row("org/rej", "python")
    assert row["status"] == "REJECTED_BY_GEMMA"  # same verdict semantics
    assert row["sha"] == "sha2"
    assert row["records_saved"] == 0
    db.close()


def test_changed_columns_miss_llm_resumes_and_new_fingerprint_cached(tmp_path, monkeypatch):
    """Invalidation honesty: the key is the COLUMN fingerprint, so a
    changed column set is a MISS — the LLM is re-consulted and the new
    verdict is cached under the new fingerprint (a later unchanged
    bump of the NEW columns hits again)."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "cols")
    items = [_DS("org/ds", "sha1", "2026-01-01")]

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "cols"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    assert calls["llm"] == 1

    # column rename: content -> body. The map must follow the columns.
    def changed_llm(**kwargs: Any) -> Dict[str, Any]:
        calls["llm"] += 1
        return dict(ACCEPT_MAP, target_col="body")

    monkeypatch.setattr(gh, "ask_gemma_schema_map", changed_llm)
    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res2 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "cols"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"body": CODE_A}]),
    )
    assert calls["llm"] == 2  # changed columns -> LLM re-consulted
    assert res2["schema_cache_hits"] == 0
    assert res2["schema_cache_misses"] == 1
    assert res2["datasets_harvested"] == 1

    # both fingerprints are cached (old column set kept, new one added).
    # P1-7: the fingerprint is the COMPOSITE schema-decision key
    # (v2:<digest>) — same inputs, same key, per column set.
    fingerprints = {row[2] for row in _cache_rows(db)}
    assert fingerprints == {
        gh._schema_cache_fingerprint(
            {"content"}, gh._preview_feature_types([{"content": CODE_A}]), "train", None, "gemma3:12b"
        ),
        gh._schema_cache_fingerprint(
            {"body"}, gh._preview_feature_types([{"body": CODE_A}]), "train", None, "gemma3:12b"
        ),
    }

    # another bump of the NEW columns: hit again, zero LLM calls
    items[0] = _DS("org/ds", "sha3", "2026-03-01")
    res3 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "cols"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"body": CODE_A}]),
    )
    assert calls["llm"] == 2
    assert res3["schema_cache_hits"] == 1
    db.close()


def test_poisoned_cache_row_hallucinated_column_is_miss_not_verdict(tmp_path, monkeypatch):
    """[carried R-1, binding] a poisoned cache row (hallucinated column)
    CANNOT reach the pipeline: re-validation through the strict choke
    point fails, the run treats it as a MISS, the LLM is re-consulted,
    the LLM's own verdict is what gets recorded, and the poisoned row is
    overwritten by the fresh validated map."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "poison-col")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "poison-col"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 1

    # Tamper with the state DB: the cached map now names a column that
    # does not exist in the live preview rows.
    poisoned = dict(ACCEPT_MAP, target_col="ghost_col")
    db.conn.execute(
        "UPDATE schema_map_cache SET schema_json=? WHERE dataset_id='org/ds'",
        (json.dumps(poisoned),),
    )
    db.conn.commit()

    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "poison-col"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    # the poison never reached the pipeline: the LLM was re-consulted
    assert calls["llm"] == 2
    assert res["schema_cache_hits"] == 0
    assert res["schema_cache_misses"] == 1
    assert res["datasets_harvested"] == 1  # the LLM's accept verdict stands
    # the recorded map is the LLM's, never the poisoned one
    assert _payload(db, "org/ds")["target_col"] == "content"
    # and the cache row is healed (overwritten with the validated map).
    # P1-7: the cache key is the composite schema-decision fingerprint.
    assert json.loads(
        db.lookup_schema_map(
            "python",
            "org/ds",
            gh._schema_cache_fingerprint(
                {"content"}, gh._preview_feature_types(rows), "train", None, "gemma3:12b"
            ),
        )
    ) == ACCEPT_MAP
    db.close()


def test_poisoned_cache_row_non_coercible_boolean_is_miss(tmp_path, monkeypatch):
    """Poison shape 2: a string boolean that strict validation REJECTS
    ("yes" is neither true nor false) makes the row a MISS; the LLM
    refresh decides the verdict."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "poison-bool")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "poison-bool"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    poisoned = dict(ACCEPT_MAP, is_raw_code_file="yes")
    db.conn.execute(
        "UPDATE schema_map_cache SET schema_json=? WHERE dataset_id='org/ds'",
        (json.dumps(poisoned),),
    )
    db.conn.commit()

    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "poison-bool"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 2  # miss -> the LLM was re-consulted
    assert res["schema_cache_hits"] == 0
    assert res["datasets_harvested"] == 1
    assert _payload(db, "org/ds")["is_raw_code_file"] is True  # canonical literal
    db.close()


def test_poisoned_cache_row_broken_json_is_miss(tmp_path, monkeypatch):
    """Poison shape 3: a torn/corrupt row (unbalanced JSON) fails the
    choke point's own JSON parsing -> MISS -> LLM refresh."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "poison-json")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "poison-json"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    db.conn.execute(
        "UPDATE schema_map_cache SET schema_json='{this is not json' WHERE dataset_id='org/ds'"
    )
    db.conn.commit()

    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "poison-json"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 2
    assert res["schema_cache_hits"] == 0
    assert res["datasets_harvested"] == 1
    db.close()


def test_coercible_string_boolean_row_normalizes_canonical(tmp_path, monkeypatch):
    """Truthfulness pin on the ONE inherent leniency of reusing the R-1
    choke point for rehydration: a cache row carrying COERCIBLE string
    booleans ("true"/"false") normalizes exactly as an LLM reply would —
    parse_schema_map is the single strict contract, and a second
    validation layer is explicitly forbidden. The invariant that
    matters: the pipeline and every persisted surface only ever see the
    canonical literal-typed map; the non-canonical row itself reaches
    nothing."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "coerce")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "coerce"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    poisoned = dict(ACCEPT_MAP, accept="true", is_raw_code_file="false")
    db.conn.execute(
        "UPDATE schema_map_cache SET schema_json=? WHERE dataset_id='org/ds'",
        (json.dumps(poisoned),),
    )
    db.conn.commit()

    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "coerce"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 1  # a coercible row is a HIT, not a miss
    assert res["schema_cache_hits"] == 1
    assert res["datasets_harvested"] == 1
    payload = _payload(db, "org/ds")
    # the recorded map is CANONICAL: literal bools, never the strings
    assert payload["accept"] is True
    assert payload["is_raw_code_file"] is False
    db.close()


def test_unvalidated_replies_are_never_cached(tmp_path, monkeypatch):
    """Cache WRITE discipline: only post-validation canonical maps are
    stored. A SchemaMapError (SCHEMA_INVALID) and a transport failure
    (GEMMA_ERROR) both leave no row — the next eligible attempt re-buy
    the verdict from the LLM, which is exactly the natural retry."""
    def broken_llm(**kwargs: Any) -> Dict[str, Any]:
        raise gh.SchemaMapError("reply is not valid JSON: boom")

    monkeypatch.setattr(gh, "ask_gemma_schema_map", broken_llm)
    db = _db(tmp_path, "novalid")
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    rows = [{"content": CODE_A}]

    res1 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "novalid"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res1["schema_invalid"] == 1
    assert _cache_rows(db) == []  # nothing valid to store

    # SCHEMA_INVALID is count-capped re-eligible on the same version:
    # the next attempt asks the LLM again (still nothing cached).
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    res2 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "novalid"), _EnrichedAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert calls["llm"] == 1  # LLM re-consulted, no cache interference
    assert res2["schema_cache_misses"] == 1
    assert len(_cache_rows(db)) == 1  # now a VALID map is cached

    # Same discipline for the GEMMA_ERROR path: a fresh DB, endpoint down.
    def dead_llm(**kwargs: Any) -> Dict[str, Any]:
        raise RuntimeError("connection refused")

    monkeypatch.setattr(gh, "ask_gemma_schema_map", dead_llm)
    db2 = _db(tmp_path, "novalid2")
    res3 = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "novalid2"), _EnrichedAPI([_DS("org/ds", "sha1", "2026-01-01")]), db2,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res3["schema_cache_misses"] == 1
    assert db2.dataset_row("org/ds", "python")["status"] == "GEMMA_ERROR"
    assert _cache_rows(db2) == []
    db.close()
    db2.close()


def test_verdict_block_scoping_license_blocked_counts_neither(tmp_path, monkeypatch):
    """Counter scope: datasets that never reach the verdict block count
    in neither cache counter — a LICENSE_BLOCKED candidate spends no
    cache consultation (pre-stream/pre-LLM gate, R-8 fence)."""
    calls = {"llm": 0}
    _spy_llm(monkeypatch, ACCEPT_MAP, calls)
    db = _db(tmp_path, "scope")
    cfg = _cfg(tmp_path, "scope")
    cfg["license_allowlist"] = ["mit"]

    @dataclass
    class _Card:
        license: Any = None

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        cfg, _EnrichedAPI([_DS("org/gpl", "sha1", "2026-01-01", card_data=_Card("gpl-3.0"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    assert res["license_blocked"] == 1
    assert res["schema_cache_hits"] == 0
    assert res["schema_cache_misses"] == 0
    assert calls["llm"] == 0
    db.close()


# ------------------------- (d) [carried R-12] pipeline shape on a cache hit


class _SpyStream:
    """Iterable double with observable close(): __iter__ yields a fresh
    iteration over its rows while counting pulls; close() records the
    discard into the shared event log."""

    def __init__(self, rows: List[Dict[str, Any]], events: List[tuple], tag: str):
        self.rows = list(rows)
        self.events = events
        self.tag = tag
        self.pulled = 0
        self.closed = 0

    def __iter__(self):
        for row in self.rows:
            self.pulled += 1
            yield row

    def close(self) -> None:
        self.closed += 1
        self.events.append(("close", self.tag))


def test_cache_hit_preserves_r12_stream_lifecycle(tmp_path, monkeypatch):
    """[carried R-12, BINDING] the cache hit must NOT reuse the preview
    iterator: the event log stays open -> close -> (cache verdict, no
    LLM event) -> fresh bulk open -> close, the preview stream pulls
    exactly its 3 rows, and the bulk scan runs over a FRESH stream."""
    rows = [{"content": f"def f{i}(x):\n    \"\"\"Doc {i}.\"\"\"\n    val = x + {i}\n    return val\n"}
            for i in range(10)]
    events: List[tuple] = []
    streams: List[_SpyStream] = []
    llm_calls = {"llm": 0}

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> _SpyStream:
        tag = f"s{len(streams) + 1}"
        stream = _SpyStream(rows, events, tag)
        streams.append(stream)
        events.append(("open", tag))
        return stream

    def llm(**kwargs: Any) -> Dict[str, Any]:
        llm_calls["llm"] += 1
        events.append(("llm",))
        return dict(ACCEPT_MAP)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    db = _db(tmp_path, "shape")
    items = [_DS("org/spy", "sha1", "2026-01-01")]

    # run 1: the LLM path — the R-12 shape, unchanged by R-13
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "shape"), _EnrichedAPI(items), db, dataset_loader=loader,
    )
    assert events == [
        ("open", "s1"), ("close", "s1"), ("llm",), ("open", "s2"), ("close", "s2"),
    ]
    assert streams[0].pulled == 3  # preview only
    assert streams[1].pulled == 10  # fresh bulk scan from row 0

    # run 2: version bump, identical columns -> cache verdict. The shape
    # must be IDENTICAL minus the ("llm",) event — in particular the
    # bulk pass still opens a FRESH stream (no preview-iterator reuse).
    events.clear()
    streams.clear()
    items[0] = _DS("org/spy", "sha2", "2026-02-01")
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "shape"), _EnrichedAPI(items), db, dataset_loader=loader,
    )
    assert llm_calls["llm"] == 1  # no new LLM call
    assert res["schema_cache_hits"] == 1
    assert events == [("open", "s1"), ("close", "s1"), ("open", "s2"), ("close", "s2")]
    assert streams[0].pulled == 3  # preview closed before the verdict
    assert streams[1].pulled == 10  # FRESH bulk open after the cache verdict
    # the scan statistics stayed cache-independent (no row-model fork)
    assert _payload(db, "org/spy")["rows_scanned"] == 10
    db.close()


def test_fence_llm_path_lifecycle_unchanged(tmp_path, monkeypatch):
    """FENCE (passes on pre- and post-fix sources): a cache MISS keeps
    the exact R-12 order — preview open, preview CLOSE, LLM, fresh bulk
    open, bulk close. Guards the miss path against R-13 regressions."""
    rows = [{"content": CODE_A}]
    events: List[tuple] = []
    llm_calls = {"llm": 0}

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> _SpyStream:
        tag = f"s{len(events) // 2 + 1}"
        stream = _SpyStream(rows, events, tag)
        events.append(("open", tag))
        return stream

    def llm(**kwargs: Any) -> Dict[str, Any]:
        llm_calls["llm"] += 1
        events.append(("llm",))
        return dict(ACCEPT_MAP)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    db = _db(tmp_path, "fence-shape")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "fence-shape"), _EnrichedAPI([_DS("org/fresh", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )
    assert res["datasets_harvested"] == 1
    assert events == [("open", "s1"), ("close", "s1"), ("llm",), ("open", "s2"), ("close", "s2")]
    assert llm_calls["llm"] == 1
    db.close()


# --------------------------------------- (e) parse_schema_map signature


def test_parse_schema_map_columns_argument_is_required():
    """[carried R-1 directive, adopted] preview_columns has NO default:
    a one-argument call is a TypeError, so no caller (cache
    rehydration included) can silently skip existence validation."""
    signature = inspect.signature(parse_schema_map)
    param = signature.parameters["preview_columns"]
    assert param.default is inspect.Parameter.empty
    with pytest.raises(TypeError):
        parse_schema_map('{"accept": true, "target_col": "content"}')


def test_fence_parse_schema_map_strictness_unchanged():
    """FENCE (passes on pre- and post-fix sources): the choke point's
    own contract is untouched — hallucinated columns and non-boolean
    accept values raise; canonical input round-trips identically."""
    good = {
        "accept": True, "reason": "ok", "header_col": None,
        "target_col": "content", "test_col": None, "is_raw_code_file": True,
    }
    assert parse_schema_map(json.dumps(good), {"content"}) == good
    with pytest.raises(gh.SchemaMapError):
        parse_schema_map(dict(good, target_col="ghost"), {"content"})
    with pytest.raises(gh.SchemaMapError):
        parse_schema_map(dict(good, accept="maybe"), {"content"})


# ------------------------------------------------- (f) migration v4 -> v5

_PRE_R13_SCHEMA = """
CREATE TABLE harvested_datasets (
    dataset_id TEXT NOT NULL,
    category TEXT NOT NULL,
    rank_source TEXT NOT NULL,
    sha TEXT,
    last_modified TEXT,
    license TEXT,
    status TEXT NOT NULL,
    records_saved INTEGER DEFAULT 0,
    quarantined INTEGER DEFAULT 0,
    schema_json TEXT,
    attempts INTEGER DEFAULT 0,
    next_eligible_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, category)
)
"""


def _seed_v4_db(db_path: str) -> None:
    """A pre-R-13 state DB (schema 4: license era, no cache table)."""
    conn = sqlite3.connect(db_path)
    conn.execute(_PRE_R13_SCHEMA)
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " license, status, records_saved, quarantined, schema_json, attempts, next_eligible_at,"
        " updated_at) VALUES ('org/legacy', 'python', 'downloads', 'shaL', '2026-01-01', 'mit',"
        " 'HARVESTED', 7, 0, '{\"reason\": \"kept\"}', 0, NULL, '2026-01-01')"
    )
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " license, status, records_saved, quarantined, schema_json, attempts, next_eligible_at,"
        " updated_at) VALUES ('org/backoff', 'python', 'downloads', 'shaB', '2026-02-01', NULL,"
        " 'LOAD_ERROR', 0, 0, '{}', 2, NULL, '2026-02-01')"
    )
    # One content_index claim WITHOUT its content_category mirror: the
    # 4 -> 5 transition re-runs the version-gated backfill (the same
    # one-shot semantics the 2 -> 3 and 3 -> 4 bumps re-ran), and the
    # mirror must appear exactly once.
    conn.execute(
        "CREATE TABLE content_index (content_sha256 TEXT PRIMARY KEY, split TEXT NOT NULL,"
        " first_source_dataset TEXT NOT NULL, first_category TEXT NOT NULL,"
        " first_seen_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO content_index VALUES ('deadbeef', 'train', 'org/legacy', 'python',"
        " '2026-01-01')"
    )
    conn.execute("PRAGMA user_version = 4")
    conn.commit()
    conn.close()


def test_migration_v4_to_v5_creates_cache_table(tmp_path):
    db_path = str(tmp_path / "v4.db")
    _seed_v4_db(db_path)

    # P0-3 (remediation report 2026-12-02) bumped the schema to v7
    # (license_decisions), the iter-2 audit to v8 (split_role_decisions),
    # SRC-RETIRE-1 to v9 (retired_sources) and DEFER-UNVERIFIED-1 to v10
    # (deferred_sources); the pin follows the constant.
    assert gh.SCHEMA_VERSION == 10
    db = HarvesterStateDB(db_path)  # migrates: table created + version bumped
    tables = {
        row[0]
        for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert "schema_map_cache" in tables
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION

    # legacy data intact
    row = db.dataset_row("org/legacy", "python")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 7
    assert row["license"] == "mit"
    assert json.loads(row["schema_json"])["reason"] == "kept"
    backoff = db.dataset_row("org/backoff", "python")
    assert backoff["status"] == "LOAD_ERROR"
    assert backoff["attempts"] == 2

    # the version-gated backfill re-ran on the 4 -> 5 transition and
    # materialized the missing presence mirror exactly once
    mirrors = db.conn.execute(
        "SELECT content_sha256, category FROM content_category"
    ).fetchall()
    assert mirrors == [("deadbeef", "python")]

    # semantics preserved + the new cache is immediately usable
    assert db.needs_harvest("org/legacy", "python", "shaL", "2026-01-01") is False
    db.store_schema_map("python", "org/legacy", '["content"]', ACCEPT_MAP)
    assert json.loads(db.lookup_schema_map("python", "org/legacy", '["content"]')) == ACCEPT_MAP
    db.close()


def test_migration_is_idempotent_no_rerun(tmp_path):
    db_path = str(tmp_path / "v4-again.db")
    _seed_v4_db(db_path)

    db = HarvesterStateDB(db_path)  # migrates
    db.store_schema_map("python", "org/legacy", '["content"]', ACCEPT_MAP)
    db.close()

    # re-open: the migration must NOT re-run (version stays put, the
    # cache row survives, the backfill mirror is not duplicated)
    db2 = HarvesterStateDB(db_path)
    assert db2.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
    assert json.loads(db2.lookup_schema_map("python", "org/legacy", '["content"]')) == ACCEPT_MAP
    mirrors = db2.conn.execute("SELECT count(*) FROM content_category").fetchone()[0]
    assert mirrors == 1
    db2.close()


def test_fresh_db_created_at_schema_v5(tmp_path):
    db = _db(tmp_path, "fresh")
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
    tables = {
        row[0]
        for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert "schema_map_cache" in tables
    db.store_schema_map("physics", "org/new", '["question", "answer"]', ACCEPT_MAP)
    assert db.lookup_schema_map("physics", "org/new", '["question", "answer"]') is not None
    db.close()


# --------------------------------------- (g) end-to-end through run()


def _write_config(tmp_path: Path, categories: Optional[Dict[str, Any]] = None,
                  harvester: Optional[Dict[str, Any]] = None, name: str = "categories.yaml") -> str:
    """JSON-as-YAML config file (the run() path parses it with yaml.safe_load)."""
    cfg = {
        "harvester": harvester
        if harvester is not None
        else {
            "top_k": 20,
            "max_samples_per_dataset": 2,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
        },
        "categories": categories
        if categories is not None
        else {"python": {"search_query": "python code", "modality": "code"}},
    }
    path = tmp_path / name
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


def _read_manifest(tmp_path: Path) -> Optional[Dict[str, Any]]:
    path = tmp_path / "out" / "harvest_manifest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def test_run_second_run_identical_catalog_zero_llm_calls(tmp_path, monkeypatch):
    """The literal acceptance clause, pinned honestly: a second run over
    an UNCHANGED catalog makes 0 LLM calls — via needs_harvest skips
    (the verdict block is never reached), so the cache counters stay 0
    and the run spends neither lookup nor LLM. The cache's own savings
    are pinned by the version-bump tests; this one guards the skip
    path's counter scope."""
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    streams = {"org/ds": [{"content": CODE_A}]}
    calls = {"llm": 0}

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    def llm(**kwargs: Any) -> Dict[str, Any]:
        calls["llm"] += 1
        return dict(ACCEPT_MAP)

    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(gh, "hf_load_dataset", loader)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    cfg_path = _write_config(tmp_path)

    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 1
    assert _read_manifest(tmp_path)["datasets"][0]["status"] == "HARVESTED"

    assert gh.run(["--config", cfg_path]) == 0  # identical catalog
    assert calls["llm"] == 1  # ZERO new LLM calls (skip-driven)
    summary = _read_manifest(tmp_path)["categories"][0]
    assert summary["datasets_skipped"] == 1
    assert summary["schema_cache_hits"] == 0  # verdict block never reached
    assert summary["schema_cache_misses"] == 0


def test_run_version_bump_same_columns_zero_llm_calls_and_manifest_counters(tmp_path, monkeypatch):
    """THE R-13 acceptance evidence, end-to-end through run(): two
    datasets, both re-harvested after upstream version changes with
    UNCHANGED columns -> 0 LLM calls on the second run, nonzero
    schema_cache_hits in the manifest's category summary, both datasets
    HARVESTED again with the fresh row loop genuinely re-run."""
    items = [
        _DS("org/one", "sha1", "2026-01-01"),
        _DS("org/two", "sha1", "2026-01-01"),
    ]
    streams = {
        "org/one": [{"content": CODE_A}],
        "org/two": [{"content": CODE_B}],
    }
    calls = {"llm": 0}

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    def llm(**kwargs: Any) -> Dict[str, Any]:
        calls["llm"] += 1
        return dict(ACCEPT_MAP)

    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(gh, "hf_load_dataset", loader)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    cfg_path = _write_config(tmp_path)

    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 2  # one verdict per dataset, bought from the LLM
    manifest1 = _read_manifest(tmp_path)
    assert manifest1["categories"][0]["schema_cache_misses"] == 2
    assert manifest1["categories"][0]["schema_cache_hits"] == 0
    assert manifest1["run"]["state_schema_version"] == gh.SCHEMA_VERSION

    # upstream version changes, IDENTICAL column sets
    items[0] = _DS("org/one", "sha2", "2026-02-01")
    items[1] = _DS("org/two", "sha2", "2026-02-01")

    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 2  # ZERO new LLM calls — the acceptance clause

    manifest = _read_manifest(tmp_path)
    summary = manifest["categories"][0]
    assert summary["schema_cache_hits"] == 2  # nonzero hits, in the manifest
    assert summary["schema_cache_misses"] == 0
    assert summary["datasets_harvested"] == 2  # row loops genuinely re-ran
    assert summary["datasets_skipped"] == 0

    by_id = {e["dataset_id"]: e for e in manifest["datasets"]}
    for ds_id in ("org/one", "org/two"):
        entry = by_id[ds_id]
        assert entry["status"] == "HARVESTED"
        assert entry["sha"] == "sha2"  # the re-harvest really happened
        assert entry["records_saved"] == 1  # self-presence rewrite survived
        assert entry["rows_scanned"] == 1  # fresh bulk scan re-ran per dataset


def test_run_sha_change_then_column_change_calls_resume_then_re_cache(tmp_path, monkeypatch):
    """The full three-phase cost story: unchanged-columns bump -> 0 LLM
    calls; changed-columns bump -> the LLM is re-consulted; another
    unchanged (new-columns) bump -> 0 calls again (the new fingerprint
    was cached by the middle phase)."""
    items = [_DS("org/ds", "sha1", "2026-01-01")]
    streams = {"org/ds": [{"content": CODE_A}]}
    calls = {"llm": 0}
    current_map = {"map": dict(ACCEPT_MAP)}

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    def llm(**kwargs: Any) -> Dict[str, Any]:
        calls["llm"] += 1
        return dict(current_map["map"])

    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(gh, "hf_load_dataset", loader)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    cfg_path = _write_config(tmp_path)

    # phase 1: initial harvest, columns {content}
    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 1

    # phase 2: version bump, same columns -> cache verdict, 0 new calls
    items[0] = _DS("org/ds", "sha2", "2026-02-01")
    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 1
    assert _read_manifest(tmp_path)["categories"][0]["schema_cache_hits"] == 1

    # phase 3: version bump AND changed columns (content -> body)
    items[0] = _DS("org/ds", "sha3", "2026-03-01")
    streams["org/ds"] = [{"body": CODE_A}]
    current_map["map"] = dict(ACCEPT_MAP, target_col="body")
    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 2  # changed columns -> the LLM was re-consulted
    summary = _read_manifest(tmp_path)["categories"][0]
    assert summary["schema_cache_hits"] == 0
    assert summary["schema_cache_misses"] == 1
    assert summary["datasets_harvested"] == 1

    # phase 4: another bump of the NEW columns -> cached, 0 new calls
    items[0] = _DS("org/ds", "sha4", "2026-04-01")
    assert gh.run(["--config", cfg_path]) == 0
    assert calls["llm"] == 2
    assert _read_manifest(tmp_path)["categories"][0]["schema_cache_hits"] == 1
