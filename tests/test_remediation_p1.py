"""Regression tests for the P1 remediations (remediation report
2026-12-02: docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md).

- **P1-5 Isolate stream failures to the failing dataset**: a mid-scan
  read/transport failure (OSError/EOFError/ValueError/RuntimeError — the
  EXPECTED classes) records LOAD_ERROR(phase=scan, rows_scanned) on the
  FAILING dataset only, keeps its previously published contribution
  (no staging write, no purge), and the category continues with the next
  dataset. Software/invariant failures (KeyError/TypeError/...) stay loud
  at category level. The truncation probe no longer swallows a read
  error into an apparently-untruncated result: StopIteration and the
  expected family both mean "not confirmed", but the error is recorded.
  The PREVIEW stream is closed via `finally` — a mid-preview failure can
  no longer leak the stream.
- **P1-7 Invalidate settled decisions when inputs or policy change**:
  the schema-map cache key composes the column union with the resolved
  stream shape, the preview feature types, the model identity and the
  prompt text. Each input moving produces a different key; the legacy
  column-only keys simply miss (the deliberate one-time invalidation).

Mirrors the suite's doubles conventions (mirrored-not-imported); no
network access.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

# ---------------------------------------------------------------- fixtures

VALID_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _Card:
    def __init__(self, license_value: Optional[str]) -> None:
        self.license = license_value


class _EnrichedAPI:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None,
                      limit: Any = None, expand: Optional[List[str]] = None) -> List[_DS]:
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


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "physics") -> Dict[str, Any]:
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


def _patch_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))


# ===================================================== P1-5: stream isolation


def test_mid_scan_oserror_isolated_and_previous_contribution_survives(tmp_path, monkeypatch):
    """The exact synthetic shape the report evidences: a stream that
    yields one row and raises OSError on the next pull. The failing
    dataset records LOAD_ERROR(phase=scan) with its rows_scanned count;
    its PREVIOUS revision's staging and provenance survive (no staging
    write, no purge); and the SIBLING healthy dataset still harvests."""
    _patch_llm(monkeypatch)
    cfg = _cfg(tmp_path, "iso")
    db = _db(tmp_path, "iso")

    # Run 1: org/ret@sha1 harvests cleanly (one row), sibling untouched.
    def good_loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "retained row one"}])

    res1 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/ret", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=good_loader,
    )
    assert res1["datasets_harvested"] == 1
    out_dir = Path(cfg["output_dir"]) / "physics"
    staging_v1 = gh._corpus_staging_path(out_dir, "org/ret", "sha1")
    assert staging_v1.exists()

    # Run 2: org/ret@sha2's stream dies mid-SCAN (the preview must succeed
    # so the error lands in the bulk phase, past the pre-row-loop handlers):
    # serves 5 rows fine, raises on the 6th.
    class _TornStream:
        def __init__(self) -> None:
            self._served = 0

        def __iter__(self) -> "_TornStream":
            return self

        def __next__(self) -> Dict[str, str]:
            self._served += 1
            if self._served > 5:
                raise OSError("connection reset mid-scan")
            return {"content": "retained row one"}

    def mixed_loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        if ds_id == "org/ret":
            return _TornStream()
        return iter([{"content": "sibling row one"}])

    res2 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([
            _DS("org/ret", "sha2", "2026-02-01", card_data=_Card("mit")),
            _DS("org/sib", "sha1", "2026-01-01", card_data=_Card("mit")),
        ]), db,
        dataset_loader=mixed_loader,
    )

    # the failing dataset: LOAD_ERROR with the phase + examined rows
    # (the preview consumed 3 rows; the bulk scan EXAMINED all 5 served
    # rows — pull 1 re-processed as the self-presence rewrite, pulls 2-5
    # dup-skipped — before pull 6 raised)
    row = db.dataset_row("org/ret", "physics")
    assert row["status"] == "LOAD_ERROR"
    payload = _payload(db, "org/ret")
    assert payload["phase"] == "scan"
    assert payload["rows_scanned"] == 5
    assert "OSError" in payload["error_detail"]
    assert "connection reset mid-scan" in payload["error_detail"]
    # the previously published contribution is untouched: the sha1
    # staging file AND its sidecar survive (no purge), the sha2 staging
    # was never created.
    assert staging_v1.exists()
    assert gh._provenance_path(out_dir, "org/ret", "sha1").exists()
    assert not gh._corpus_staging_path(out_dir, "org/ret", "sha2").exists()
    # the sibling dataset still harvested and published
    assert res2["datasets_harvested"] == 1
    assert db.dataset_row("org/sib", "physics")["status"] == "HARVESTED"
    assert gh._provenance_path(out_dir, "org/sib", "sha1").exists()
    # the materialized corpus still contains the first-run record
    assert len(gh._read_jsonl(out_dir / "train.jsonl")) >= 1
    db.close()


def test_internal_bug_stays_loud_at_category_level(tmp_path, monkeypatch):
    """P1-5's boundary is the EXPECTED read/transport classes only: a
    KeyError (a software/invariant failure) raised mid-scan still
    propagates and fails the category — it must not be disguised as a
    dataset-level transport failure."""
    _patch_llm(monkeypatch)
    db = _db(tmp_path, "loud")

    class _BuggyStream:
        def __init__(self) -> None:
            self._served = 0

        def __iter__(self) -> "_BuggyStream":
            return self

        def __next__(self) -> Dict[str, str]:
            self._served += 1
            if self._served > 5:
                # past the 3 preview pulls + 2 bulk pulls: the error
                # lands in the BULK scan, inside the P1-5 boundary.
                raise KeyError("harvester-internal bug")
            return {"content": "row one"}

    with pytest.raises(KeyError):
        harvest_category(
            "physics", {"search_query": "q", "modality": "text"},
            _cfg(tmp_path, "loud"), _EnrichedAPI([_DS("org/bug", "sha1", "2026-01-01")]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: _BuggyStream(),
        )
    db.close()


def test_probe_read_error_recorded_not_silently_untruncated(tmp_path, monkeypatch):
    """P1-5's probe fix: when the scan-cap probe's pull raises an
    expected read error, the result is still 'not truncated' (a failing
    pull cannot CONFIRM unexamined rows), but the error is no longer
    swallowed — the bounded detail rides the recording as the sparse
    `probe_error` flag, and the valid rows already scanned still stage."""
    _patch_llm(monkeypatch)
    # max_samples=5 -> scan_cap = 5*2 + 3 = 13. Pull 1 saves one record;
    # pulls 2..13 are exact duplicates (dup-skip, saved stays 1 < 5) so
    # the range COMPLETES (for-else -> scan_cap_reached) and the probe
    # pulls a 14th row, which raises.
    the_row = {"content": "probe row content"}

    class _ProbeTrapStream:
        def __init__(self) -> None:
            self._served = 0

        def __iter__(self) -> "_ProbeTrapStream":
            return self

        def __next__(self) -> Dict[str, str]:
            self._served += 1
            if self._served > 13:
                raise OSError("probe pull connection reset")
            return dict(the_row)

    db = _db(tmp_path, "probe")
    cfg = _cfg(tmp_path, "probe", max_samples=5)

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/probe", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: _ProbeTrapStream(),
    )

    # the valid rows still staged and the dataset is HARVESTED
    assert res["datasets_harvested"] == 1
    row = db.dataset_row("org/probe", "physics")
    assert row["status"] == "HARVESTED"
    payload = _payload(db, "org/probe")
    # the probe's read error is visible, not silently "untruncated"
    assert "probe_error" in payload
    assert "OSError" in payload["probe_error"]
    assert "probe pull connection reset" in payload["probe_error"]
    assert "truncated" not in payload  # still honestly not-truncated
    # the scan itself examined its full budget; the record staged
    assert payload["rows_scanned"] == 13
    assert row["records_saved"] == 1
    # the sidecar carries the probe error too
    sidecar = json.loads(
        gh._provenance_path(Path(cfg["output_dir"]) / "physics", "org/probe", "sha1")
        .read_text(encoding="utf-8")
    )
    assert "OSError" in sidecar["probe_error"]
    assert sidecar["scan_truncated"] is False
    db.close()


def test_preview_stream_closed_on_mid_preview_read_error(tmp_path, monkeypatch):
    """P1-5's preview fix: the stream is closed via `finally` — a read
    failure after the open (the pre-fix close sat on the success path)
    still releases the stream, and the dataset records LOAD_ERROR."""
    _patch_llm(monkeypatch)

    class _SpyCloseStream:
        def __init__(self) -> None:
            self._served = 0
            self.closed = 0

        def __iter__(self) -> "_SpyCloseStream":
            return self

        def __next__(self) -> Dict[str, str]:
            self._served += 1
            if self._served > 1:
                raise OSError("preview pull torn")
            return {"content": "first preview row"}

        def close(self) -> None:
            self.closed += 1

    streams: List[_SpyCloseStream] = []

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        stream = _SpyCloseStream()
        streams.append(stream)
        return stream

    db = _db(tmp_path, "pclose")
    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "pclose"), _EnrichedAPI([_DS("org/pc", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    assert db.dataset_row("org/pc", "physics")["status"] == "LOAD_ERROR"
    assert len(streams) == 1
    assert streams[0].closed == 1  # the FINALLY ran on the failure path
    db.close()


# ================================== P1-7: composite schema-cache fingerprint


def _fp(columns, rows, split="train", config=None, model="m") -> str:
    return gh._schema_cache_fingerprint(columns, gh._preview_feature_types(rows), split, config, model)


def test_fingerprint_is_stable_and_prefixed():
    """Determinism: input order of columns/pairs does not matter; the
    composite key carries the version prefix (distinguishable from the
    legacy column-array keys, which therefore simply miss)."""
    a = _fp({"b", "a"}, [{"a": 1, "b": "x"}])
    b = _fp(["a", "b"], [{"b": "x", "a": 1}])
    assert a == b
    assert a.startswith("v2:")
    # feature-type pairs are order-stable
    assert gh._preview_feature_types([{"a": 1, "b": "x"}, {"a": 2}]) == [["a", "int"], ["b", "str"]]


def test_fingerprint_discriminates_every_input():
    """The P0 finding's poisoned-steady-state: a verdict cached under one
    shape must not be served after ANY of its inputs moved."""
    base = _fp({"content"}, [{"content": "x"}])
    # same inputs -> same key (cache HIT preserved across re-runs)
    assert _fp(["content"], [{"content": "x"}]) == base
    # split moved
    assert _fp({"content"}, [{"content": "x"}], split="test") != base
    # config resolved
    assert _fp({"content"}, [{"content": "x"}], config="corpus") != base
    # model moved
    assert _fp({"content"}, [{"content": "x"}], model="other-model") != base
    # feature TYPES moved (same column names, value types differ)
    assert _fp({"content"}, [{"content": 42}]) != base
    # the prompt text moved (the prompt hash is part of the key)
    assert _fp({"content"}, [{"content": "x"}]) == base
    original_prompt = gh.GEMMA_SCHEMA_PROMPT
    try:
        gh.GEMMA_SCHEMA_PROMPT = original_prompt + "\n# refreshed"
        assert _fp({"content"}, [{"content": "x"}]) != base
    finally:
        gh.GEMMA_SCHEMA_PROMPT = original_prompt


def test_feature_types_union_across_rows():
    """The type pair set is the UNION across preview rows (a column that
    is int in one row and str in another yields both pairs)."""
    pairs = gh._preview_feature_types([{"a": 1}, {"a": "s", "b": None}, "not-a-dict"])
    assert sorted(pairs) == [["a", "int"], ["a", "str"], ["b", "NoneType"]]


def test_pipeline_cache_still_hits_on_identical_inputs(tmp_path, monkeypatch):
    """The composite key must NOT break the R-13 core: a re-harvest with
    identical inputs (same shape, same columns/types, same model/prompt)
    still HITS — zero LLM calls."""
    calls = {"n": 0}

    def spy_llm(**kwargs: Any) -> Dict[str, Any]:
        calls["n"] += 1
        return dict(VALID_MAP)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", spy_llm)
    db = _db(tmp_path, "hit")
    cfg = _cfg(tmp_path, "hit")
    rows = [{"content": "hit row one"}]

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter(list(rows))

    res1 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/hit", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )
    assert res1["schema_cache_misses"] == 1 and calls["n"] == 1

    # re-harvest at a NEW revision, identical shape: the cache answers.
    res2 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/hit", "sha2", "2026-02-01")]), db,
        dataset_loader=loader,
    )
    assert res2["schema_cache_hits"] == 1
    assert calls["n"] == 1  # ZERO new LLM calls
    db.close()
