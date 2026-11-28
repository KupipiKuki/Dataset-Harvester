"""Regression tests for remediation R-12 (discovery & streaming robustness).

Task row (AUDIT_REPORT.md section 6, verbatim): "R-12 | P2 | Discovery:
log/count list_datasets exceptions; abort category loudly if all rank
sources fail; re-open stream after LLM verdict; track rows_scanned and
TRUNCATED flag | M-3, M-4, M-5 | 1 dd | Simulated API failure produces
logged warning + nonzero error count in summary; truncation visible in
state DB".

Covers the three findings plus the two carried audit directives folded
into the plan's R-12 brief:

- M-3 (discovery swallowed silently): every per-rank-source
  list_datasets failure is captured into the category summary's
  discovery_errors list (staging_warnings pattern, bounded strings) —
  a source answering with ZERO results is a success, never an error;
  ALL THREE sources failing aborts the category LOUDLY (RuntimeError ->
  run()'s per-category isolation -> manifest {"category", "error"}
  entry + nonzero exit code, manifest still written incrementally).
- M-4 (stream idles across the LLM call): the preview stream is
  closed/discarded BEFORE the blocking Gemma call; the bulk pass opens
  a FRESH stream after the verdict (loader called twice; the preview
  stream is never resumed — it is closed even on the EMPTY_DATASET
  path; a fresh-open failure records LOAD_ERROR instead of killing the
  category).
- M-5 (silent truncation by the row cap): the bulk scan tracks
  rows_scanned (every EXAMINED row, dropped ones included); TRUNCATED
  is a sparse schema_json + manifest-entry signal, NEVER a 12th status
  (taxonomy frozen at 11 post-R-9), and it changes no re-eligibility
  semantics (a truncated HARVESTED row stays terminal until the
  upstream sha/last_modified changes).
- [carried R-8 audit] _list_datasets_enriched's fallback is broadened
  beyond TypeError: the HTTP-400 BadRequestError the Hub answers to an
  unsupported expand option (plus duck-typed 400s) retries the plain
  call; every OTHER failure propagates into the discovery-error
  machinery instead of being swallowed.
- [carried R-9 audit] discovery_errors is a list-counter surfaced per
  rank source in the manifest (the category summary rides the
  manifest's categories[] verbatim).

Fence pins (legitimately pass on both pre- and post-fix sources; they
guard the R-5/R-8/R-10 surfaces this task must not disturb): the R-10
decorator/async slicer contract, the R-8 pre-LLM license gate, the R-5
needs_harvest backoff matrix.

No network access: HfApi/ask_gemma_schema_map/hf_load_dataset are
monkeypatched; the `datasets` package is never imported. The real
huggingface_hub BadRequestError class is used for the expand-fallback
contract test (hub 1.33 is a pinned requirement; the module itself
guards the import).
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
# No top-level def: the raw-code-file slicer yields ZERO records from
# these statements (a dropped-but-examined row). CODE_A/CODE_B above are
# deliberately 4-line defs — the slicer's minimum (shorter defs yield
# nothing).
PLAIN_STMT = "print('not a function')\nprint('still not a function')\n"

VALID_MAP = {
    "accept": True,
    "reason": "raw python source",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}
VALID_TEXT_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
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


class _FailingSourcesAPI:
    """
    Enriched-API double that RAISES for the sorts in fail_sorts (the
    simulated Hub outage). Sorts not in fail_sorts answer normally
    ([] for non-downloads = success-with-zero). For the all-fail case
    the caller passes BOTH the snake_case and camelCase trending keys:
    the 0.x camel retry must fail too, exactly as it would live.
    """

    def __init__(self, items: List[_DS], fail_sorts: set):
        self.items = items
        self.fail_sorts = set(fail_sorts)

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        if sort in self.fail_sorts:
            raise RuntimeError(f"429 Too Many Requests (simulated outage, sort={sort})")
        return list(self.items) if sort == "downloads" else []


class _ExpandContractAPI:
    """
    Double for the _list_datasets_enriched fallback contract: behavior is
    selected per call via the expand kwarg and (optionally) the sort key.
    """

    def __init__(self, items: List[_DS], enriched_exc_factory=None, plain_exc=None,
                 fail_sorts: Optional[set] = None):
        self.items = items
        self.enriched_exc_factory = enriched_exc_factory
        self.plain_exc = plain_exc
        self.fail_sorts = fail_sorts or set()
        self.enriched_calls = 0
        self.plain_calls = 0

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        if expand is not None:
            self.enriched_calls += 1
            if self.enriched_exc_factory is not None and (
                not self.fail_sorts or sort in self.fail_sorts
            ):
                raise self.enriched_exc_factory()
            return list(self.items) if sort == "downloads" else []
        self.plain_calls += 1
        if self.plain_exc is not None and (not self.fail_sorts or sort in self.fail_sorts):
            raise self.plain_exc
        return list(self.items) if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str, max_samples: int = 50,
         allowlist: Optional[List[str]] = None) -> Dict[str, Any]:
    cfg = {
        "top_k": 5,
        "max_samples_per_dataset": max_samples,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
    }
    if allowlist is not None:
        cfg["license_allowlist"] = allowlist
    return cfg


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _patch_llm(monkeypatch: pytest.MonkeyPatch, schema_map: Optional[Dict[str, Any]] = None,
               calls: Optional[Dict[str, int]] = None) -> None:
    """Canned Gemma verdict (no network); optionally counts calls."""

    def fake(**kwargs: Any) -> Dict[str, Any]:
        if calls is not None:
            calls["llm"] += 1
        return dict(schema_map or VALID_MAP)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", fake)


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "python") -> Dict[str, Any]:
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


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


# ==================================================== (a) M-3: discovery errors


def test_zero_results_is_success_not_error(tmp_path, monkeypatch):
    """A rank source answering with ZERO results is a SUCCESS — it must
    stay distinguishable from a failure (fetch_top_datasets contract),
    so a healthy-but-thin catalog records no discovery error."""
    _patch_llm(monkeypatch)
    db = _db(tmp_path, "zero")
    items = [_DS("org/a", "sha1", "2026-01-01")]

    class _OnlyDownloadsAPI(_EnrichedAPI):
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                          expand: Optional[List[str]] = None) -> List[_DS]:
            return list(self.items) if sort == "downloads" else []

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "zero"), _OnlyDownloadsAPI(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    assert res["discovery_errors"] == []  # zero results != failure
    assert res["datasets_checked"] == 1
    db.close()


def test_partial_source_failure_recorded_harvest_proceeds(tmp_path, monkeypatch):
    """One failing rank source: the error lands in the summary's
    discovery_errors list (per-source, bounded), and the harvest still
    completes over the answering sources."""
    _patch_llm(monkeypatch)
    db = _db(tmp_path, "partial")
    items = [_DS("org/ok", "sha1", "2026-01-01")]
    api = _FailingSourcesAPI(items, fail_sorts={"likes"})

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "partial"), api, db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    assert len(res["discovery_errors"]) == 1  # nonzero error count
    assert res["discovery_errors"][0].startswith("likes: RuntimeError: 429")
    assert res["datasets_checked"] == 1  # downloads + trending answered
    assert res["datasets_harvested"] == 1  # the harvest proceeded
    db.close()


def test_discovery_error_strings_are_bounded(tmp_path, monkeypatch):
    """M-6 discipline: no unbounded exception text into summaries — a
    giant server body is capped at the discovery-error message bound."""
    _patch_llm(monkeypatch)
    db = _db(tmp_path, "bounded")
    huge = "E" * 5000

    class _HugeErrorAPI(_EnrichedAPI):
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                          expand: Optional[List[str]] = None) -> List[_DS]:
            if sort == "likes":
                raise RuntimeError(huge)
            return list(self.items) if sort == "downloads" else []

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "bounded"), _HugeErrorAPI([_DS("org/x", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    entry = res["discovery_errors"][0]
    assert entry.startswith("likes: RuntimeError: ")
    assert len(entry) <= len("trending_score: ") + gh._DISCOVERY_ERROR_MAX_CHARS
    assert huge[:200] not in entry  # the unbounded tail never leaks
    db.close()


def test_all_sources_fail_raises_loud_abort(tmp_path, monkeypatch):
    """All three rank sources failed -> NO silent zero-candidate run:
    harvest_category raises with every source's bounded error (the
    pre-R-12 behavior was an all-zeros summary with no warning)."""
    _patch_llm(monkeypatch)
    db = _db(tmp_path, "allfail")
    api = _FailingSourcesAPI(
        [_DS("org/x", "sha1", "2026-01-01")],
        fail_sorts={"downloads", "likes", "trending_score", "trendingScore"},
    )

    with pytest.raises(RuntimeError) as excinfo:
        harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            _cfg(tmp_path, "allfail"), api, db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
        )
    message = str(excinfo.value)
    assert "all rank sources failed" in message
    for source in gh.RANK_SOURCES:
        assert f"{source}: RuntimeError: 429" in message
    # the whole error line fits run()'s 500-char manifest bound
    assert len(f"RuntimeError: {message}") <= 500
    # no dataset row was recorded: the category did no work
    assert db.dataset_row("org/x", "python") is None
    db.close()


def test_all_sources_fail_end_to_end_manifest_incremental_and_exit_code(tmp_path, monkeypatch):
    """run()-level acceptance: a total discovery outage produces the
    category-level {"category", "error"} manifest entry, the run exits
    nonzero, and the manifest is STILL written incrementally (R-9
    isolation) with its run header."""
    items = [_DS("org/x", "sha1", "2026-01-01")]
    api = _FailingSourcesAPI(
        items, fail_sorts={"downloads", "likes", "trending_score", "trendingScore"}
    )
    monkeypatch.setattr(gh, "HfApi", lambda: api)
    monkeypatch.setattr(
        gh, "hf_load_dataset", lambda ds_id, split="train", streaming=True: iter([])
    )
    cfg_path = _write_config(tmp_path)

    rc = gh.run(["--config", cfg_path])

    assert rc == 1  # a failed category makes the run nonzero
    manifest = _read_manifest(tmp_path)
    assert manifest is not None  # incremental write happened anyway
    assert manifest["run"]["mode"] == "harvest"
    assert manifest["run"]["categories_failed"] == 1
    failed = manifest["categories"][0]
    assert set(failed) == {"category", "error"}
    assert "all rank sources failed" in failed["error"]
    assert "trending_score" in failed["error"]
    assert len(failed["error"]) <= 500
    assert manifest["datasets"] == []  # no dataset work happened


def test_partial_failure_end_to_end_warning_and_manifest(tmp_path, monkeypatch, capsys):
    """run()-level acceptance for the PARTIAL case: exit code 0 (the
    category completed), the discovery errors surface in the manifest's
    category summary AND as a console WARNING line, and the harvest's
    dataset entry is intact."""
    items = [_DS("org/ok", "sha1", "2026-01-01")]
    api = _FailingSourcesAPI(items, fail_sorts={"likes"})
    monkeypatch.setattr(gh, "HfApi", lambda: api)
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    _patch_llm(monkeypatch)
    cfg_path = _write_config(tmp_path)

    rc = gh.run(["--config", cfg_path])

    assert rc == 0  # a partial outage does not fail the run
    out = capsys.readouterr().out
    assert "WARNING 'python'" in out  # the logged-warning surface (pre-R-16 print fence)
    assert "1 discovery rank source(s) failed" in out
    assert "likes: RuntimeError: 429" in out
    manifest = _read_manifest(tmp_path)
    assert manifest["run"]["categories_failed"] == 0
    errs = manifest["categories"][0]["discovery_errors"]
    assert len(errs) == 1  # nonzero error count, surfaced per rank source
    assert errs[0].startswith("likes: RuntimeError: 429")
    assert manifest["datasets"][0]["status"] == "HARVESTED"  # the harvest itself ran


def test_fetch_top_datasets_errors_out_optional_keeps_contract(tmp_path):
    """Backward compatibility: errors_out omitted (the pre-R-12 call
    shape every existing caller uses) behaves exactly as before — the
    failing source is simply absent from the ordered result, no crash;
    with errors_out provided, dedup/gated filtering is unchanged."""
    items = [
        _DS("org/a", "sha1", "2026-01-01"),
        _DS("org/gated", "shaG", "2026-01-01", gated=True),
        _DS("org/b", "sha2", "2026-01-01"),
    ]

    class _MixedAPI(_EnrichedAPI):
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                          expand: Optional[List[str]] = None) -> List[_DS]:
            if sort == "likes":
                raise RuntimeError("503 Service Unavailable")
            return list(self.items)

    api = _MixedAPI(items)
    ordered = gh.fetch_top_datasets(api, search_query="q", top_k=5)
    assert [ds.id for _, ds in ordered] == ["org/a", "org/b"]  # gated filtered, no crash

    errors: Dict[str, str] = {}
    ordered2 = gh.fetch_top_datasets(api, search_query="q", top_k=5, errors_out=errors)
    assert [ds.id for _, ds in ordered2] == ["org/a", "org/b"]
    assert errors == {"likes": "RuntimeError: 503 Service Unavailable"}


# ================================================ (b) M-4: fresh stream per pass


class _SpyStream:
    """
    Iterable double with observable close(): __iter__ yields a fresh
    iteration over its rows (the real `datasets` contract — each call
    opens a new stream) while counting pulls, and close() records the
    discard into the shared event log.
    """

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


def test_preview_stream_closed_before_llm_bulk_uses_fresh_stream(tmp_path, monkeypatch):
    """The M-4 core: the preview stream is closed BEFORE the blocking
    LLM call and never resumed; the bulk pass opens a FRESH stream
    (loader called twice) whose iteration starts at row 0 again."""
    rows = [{"content": f"text row {i}"} for i in range(10)]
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
        return dict(VALID_TEXT_MAP)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    db = _db(tmp_path, "spy")

    # Text-shaped rows under a PASSTHROUGH-freshness category: the
    # point of this test is the stream lifecycle, not the slicer.
    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "spy"), _EnrichedAPI([_DS("org/spy", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )
    assert res["datasets_harvested"] == 1

    # Order is the whole fix: preview open -> preview CLOSE -> LLM ->
    # bulk open (a fresh stream) -> bulk close. The pre-R-12 code held
    # the preview iterator open ACROSS the LLM call and resumed it.
    assert events == [
        ("open", "s1"), ("close", "s1"), ("llm",), ("open", "s2"), ("close", "s2"),
    ]
    assert llm_calls["llm"] == 1
    # The preview stream was never resumed: it pulled exactly its 3
    # preview rows and both streams were closed exactly once.
    assert streams[0].pulled == 3
    assert streams[0].closed == 1
    # The bulk pass re-opened from row 0 (fresh stream) and examined
    # the whole dataset (10 rows < the scan cap).
    assert streams[1].pulled == 10
    assert streams[1].closed == 1
    # rows_scanned reflects the fresh bulk scan, preview re-yields included.
    assert _payload(db, "org/spy", category="physics")["rows_scanned"] == 10
    db.close()


def test_preview_stream_closed_on_empty_dataset(tmp_path, monkeypatch):
    """EMPTY_DATASET path hygiene: the stream answered with nothing, the
    preview stream is still closed, and only ONE loader call happens."""
    _patch_llm(monkeypatch)
    events: List[tuple] = []
    streams: List[_SpyStream] = []

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> _SpyStream:
        tag = f"s{len(streams) + 1}"
        stream = _SpyStream([], events, tag)
        streams.append(stream)
        events.append(("open", tag))
        return stream

    db = _db(tmp_path, "empty")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "empty"), _EnrichedAPI([_DS("org/none", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )
    assert res["discovery_errors"] == []
    assert db.dataset_row("org/none", "python")["status"] == "EMPTY_DATASET"
    assert events == [("open", "s1"), ("close", "s1")]  # closed, never re-opened
    assert streams[0].closed == 1
    db.close()


def test_bulk_reopen_failure_records_load_error_not_category_crash(tmp_path, monkeypatch):
    """The second (bulk) stream open is a NEW failure point M-4 adds:
    it must record LOAD_ERROR (bounded detail, R-5 backoff applies) and
    let the category complete — not kill it mid-loop."""
    _patch_llm(monkeypatch)
    calls = {"n": 0}

    def flaky_second_open(ds_id: str, split: str = "train", streaming: bool = True):
        calls["n"] += 1
        if calls["n"] == 1:
            return iter([{"content": CODE_A}, {"content": CODE_B}])
        raise RuntimeError("connection reset on bulk re-open")

    db = _db(tmp_path, "reopen")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "reopen"), _EnrichedAPI([_DS("org/flaky", "sha1", "2026-01-01")]), db,
        dataset_loader=flaky_second_open,
    )
    assert res["datasets_harvested"] == 0  # category survived the failure
    row = db.dataset_row("org/flaky", "python")
    assert row["status"] == "LOAD_ERROR"
    assert len(row["status"]) <= 64
    payload = _payload(db, "org/flaky")
    assert "connection reset on bulk re-open" in payload["error_detail"]
    assert len(payload["error_detail"]) <= 500
    assert row["attempts"] == 1  # R-5 streak armed
    db.close()


# ============================================ (c) M-5: rows_scanned + TRUNCATED


def test_rows_scanned_counts_dropped_rows(tmp_path, monkeypatch):
    """rows_scanned counts every EXAMINED row — including rows dropped
    by normalization (unmapped column, sliced function exceeding
    max_chars), not just the saved ones."""
    _patch_llm(monkeypatch)
    # 4-line def with a >1200-char body: the slicer yields exactly one
    # slice, and the raw path's max_chars check drops it.
    oversize_func = (
        "def big(x):\n"
        "    \"\"\"Deliberately oversized doc.\"\"\"\n"
        + "    y = x + 1\n" * 300
        + "    return y\n"
    )
    rows = [
        {"content": CODE_A},        # saved
        {"other": "no target col"},  # dropped: target_col not in row
        {"content": oversize_func},  # dropped: slice exceeds max_chars
        {"content": CODE_B},         # saved
    ]
    db = _db(tmp_path, "scanned")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "scanned"), _EnrichedAPI([_DS("org/mixed", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res["datasets_harvested"] == 1
    payload = _payload(db, "org/mixed")
    assert payload["rows_scanned"] == 4  # examined, dropped ones included
    assert db.dataset_row("org/mixed", "python")["records_saved"] == 2
    assert "truncated" not in payload  # the stream ended before the cap
    db.close()


def test_truncated_flag_set_when_cap_binds_still_harvested(tmp_path, monkeypatch):
    """The M-5 acceptance: a low-yield dataset whose scan the row cap
    bounds below max_samples_per_dataset is recorded HARVESTED (the
    taxonomy is FROZEN — TRUNCATED is never a 12th status) with a
    truncated flag + rows_scanned in the state DB, and stays
    terminal-until-sha-change (truncation changes no re-eligibility)."""
    _patch_llm(monkeypatch)
    # max_samples=2 -> scan_cap = 2*2 + 3 preview = 7. Row 1 yields the
    # only record; rows 2-7 yield none; row 8 proves unexamined rows
    # existed past the cap.
    rows = [{"content": CODE_A}] + [{"content": PLAIN_STMT} for _ in range(9)]
    db = _db(tmp_path, "trunc")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "trunc", max_samples=2),
        _EnrichedAPI([_DS("org/low-yield", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res["datasets_harvested"] == 1  # truncated is NOT a failure
    row = db.dataset_row("org/low-yield", "python")
    payload = _payload(db, "org/low-yield")

    assert row["status"] == "HARVESTED"  # no 12th status, ever
    assert "TRUNCATED" not in gh._KNOWN_STATUS_CODES  # taxonomy freeze pin
    assert row["records_saved"] == 1  # < configured max_samples (2)
    assert payload["rows_scanned"] == 7  # the whole scan budget examined
    assert payload["truncated"] is True  # ...and the stream had more

    # Frozen re-eligibility: truncation is informational only — the
    # HARVESTED row stays terminal until the upstream version changes.
    assert db.needs_harvest("org/low-yield", "python", "sha1", "2026-01-01") is False
    assert db.needs_harvest("org/low-yield", "python", "sha2", "2026-02-01") is True
    db.close()


def test_no_truncated_flag_when_stream_exhausted(tmp_path, monkeypatch):
    """A short dataset is not truncated: the stream ended before the
    scan budget did, so the harvest examined everything it had."""
    _patch_llm(monkeypatch)
    rows = [{"content": CODE_A}, {"content": PLAIN_STMT}]
    db = _db(tmp_path, "short")

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "short", max_samples=2),
        _EnrichedAPI([_DS("org/short", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    payload = _payload(db, "org/short")
    assert payload["rows_scanned"] == 2
    assert "truncated" not in payload
    db.close()


def test_no_truncated_flag_when_target_met(tmp_path, monkeypatch):
    """A high-yield dataset that reaches max_samples_per_dataset is not
    truncated: the saved target ended the scan, not the row cap."""
    _patch_llm(monkeypatch)
    rows = [{"content": f"def f{i}(x):\n    \"\"\"Doc {i}.\"\"\"\n    val = x + {i}\n    return val\n"}
            for i in range(10)]
    db = _db(tmp_path, "full")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "full", max_samples=2),
        _EnrichedAPI([_DS("org/rich", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    row = db.dataset_row("org/rich", "python")
    assert res["datasets_harvested"] == 1
    assert row["records_saved"] == 2  # the configured target
    payload = _payload(db, "org/rich")
    assert payload["rows_scanned"] == 2  # stopped scanning once served
    assert "truncated" not in payload
    db.close()


def test_no_truncated_flag_when_stream_ends_exactly_at_cap(tmp_path, monkeypatch):
    """Truthfulness edge of the truncated flag: a stream that merely
    ENDS exactly at the scan budget was fully examined — flagging it
    would be a lie, so the one-row probe must keep the flag clear."""
    _patch_llm(monkeypatch)
    # 7 rows total == scan_cap (max_samples=2 -> 2*2+3); row 1 saves the
    # only record, rows 2-7 yield none, and NOTHING exists past row 7.
    rows = [{"content": CODE_A}] + [{"content": PLAIN_STMT} for _ in range(6)]
    db = _db(tmp_path, "edge")

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "edge", max_samples=2),
        _EnrichedAPI([_DS("org/exact", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    payload = _payload(db, "org/exact")
    assert payload["rows_scanned"] == 7
    assert "truncated" not in payload  # everything the dataset had was scanned
    db.close()


def test_truncation_surfaces_in_manifest_end_to_end(tmp_path, monkeypatch):
    """R-9-surface acceptance: the per-dataset manifest entry carries
    rows_scanned and the sparse truncated flag; a truncated harvest is
    a COMPLETED category (exit code 0, categories_failed 0)."""
    rows = [{"content": CODE_A}] + [{"content": PLAIN_STMT} for _ in range(9)]
    streams = {
        "org/low-yield": rows,
        "org/nothing": [],  # EMPTY_DATASET: never reaches a row loop
    }
    monkeypatch.setattr(
        gh, "HfApi",
        lambda: _EnrichedAPI([
            _DS("org/low-yield", "sha1", "2026-01-01"),
            _DS("org/nothing", "shaN", "2026-01-01"),
        ]),
    )
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    _patch_llm(monkeypatch)
    cfg_path = _write_config(tmp_path)  # default harvester: max_samples=2

    rc = gh.run(["--config", cfg_path])

    assert rc == 0  # truncation is informational, never a run failure
    manifest = _read_manifest(tmp_path)
    assert manifest["run"]["categories_failed"] == 0
    by_id = {e["dataset_id"]: e for e in manifest["datasets"]}
    entry = by_id["org/low-yield"]
    assert entry["status"] == "HARVESTED"
    assert entry["records_saved"] == 1
    assert entry["rows_scanned"] == 7
    assert entry["truncated"] is True  # sparse flag on the entry

    # Default surfaces for a recording that never reached a row loop
    # (EMPTY_DATASET previews nothing): rows_scanned 0, no flag.
    empty = by_id["org/nothing"]
    assert empty["status"] == "EMPTY_DATASET"
    assert empty["rows_scanned"] == 0
    assert "truncated" not in empty


# ==================================== (d) carried R-8: expand fallback broadened


def _real_bad_request_error():
    """The real hub 1.x class, constructed offline (httpx is hub's HTTP
    layer; the module's own import guard covers hub-less environments)."""
    import httpx
    from huggingface_hub.errors import BadRequestError

    request = httpx.Request("GET", "https://huggingface.co/api/datasets")
    response = httpx.Response(400, request=request)
    return BadRequestError("Invalid option: expected one of ... cardData ...", response=response)


def test_enriched_badrequest_falls_back_to_plain(tmp_path):
    """[carried R-8 audit] A server-side HTTP-400 on the expand option
    (the live-verified hub 1.x behavior for an unsupported expand) now
    retries the PLAIN call instead of falling into the M-3 swallow
    class — and it is not an error: the fallback is a contract fix."""
    api = _ExpandContractAPI([_DS("org/a", "sha1", "2026-01-01")], enriched_exc_factory=_real_bad_request_error)
    result = list(gh._list_datasets_enriched(api, "q", "downloads", 10))
    assert [ds.id for ds in result] == ["org/a"]
    assert api.enriched_calls == 1
    assert api.plain_calls == 1  # the plain retry engaged

    # and through discovery: no error recorded (the fallback succeeded)
    errors: Dict[str, str] = {}
    gh.fetch_top_datasets(api, "q", 5, errors_out=errors)
    assert errors == {}


def test_enriched_duck_typed_400_falls_back_to_plain(tmp_path):
    """[carried R-8 audit] Hub lines/doubles without the dedicated class
    express the same 400 contract via the failed response's
    status_code — the fallback must catch that shape too."""
    from types import SimpleNamespace

    class _DuckBadRequest(Exception):
        def __init__(self) -> None:
            super().__init__("400 Bad Request (duck-typed)")
            self.response = SimpleNamespace(status_code=400)

    api = _ExpandContractAPI(
        [_DS("org/a", "sha1", "2026-01-01")], enriched_exc_factory=_DuckBadRequest
    )
    result = list(gh._list_datasets_enriched(api, "q", "downloads", 10))
    assert [ds.id for ds in result] == ["org/a"]
    assert api.plain_calls == 1


def test_enriched_non_contract_error_propagates(tmp_path):
    """[carried R-8 audit + M-3] A 429/auth/network failure on the
    enriched call is orthogonal to expand — it must PROPAGATE (and be
    recorded by the discovery machinery), never be retried away."""
    api = _ExpandContractAPI(
        [_DS("org/a", "sha1", "2026-01-01")],
        enriched_exc_factory=lambda: RuntimeError("429 Too Many Requests"),
    )
    with pytest.raises(RuntimeError, match="429 Too Many Requests"):
        gh._list_datasets_enriched(api, "q", "downloads", 10)
    assert api.plain_calls == 0  # no masked plain retry for a non-400


def test_enriched_fallback_failure_recorded_not_swallowed(tmp_path):
    """[carried R-8 audit + M-3] When the plain retry ALSO fails, the
    final failure lands in the per-source discovery errors — the
    pre-R-12 code swallowed this whole class."""
    api = _ExpandContractAPI(
        [_DS("org/a", "sha1", "2026-01-01")],
        enriched_exc_factory=_real_bad_request_error,
        plain_exc=RuntimeError("boom on plain retry"),
        fail_sorts={"downloads"},
    )
    errors: Dict[str, str] = {}
    ordered = gh.fetch_top_datasets(api, "q", 5, errors_out=errors)
    assert ordered == []
    assert errors == {"downloads": "RuntimeError: boom on plain retry"}
    assert api.plain_calls == 1


# ================================= (e) fence pins: R-5/R-8/R-10 surfaces untouched
# These intentionally pass on BOTH pre- and post-fix sources; they guard
# the frozen surfaces this task must not disturb.


def test_fence_r10_slicer_contract_untouched():
    """R-10 fence: decorator-inclusive spans and async parity."""
    dec_src = (
        "import functools\n\n"
        "@functools.lru_cache(maxsize=32)\n"
        "def fib(n: int) -> int:\n"
        "    \"\"\"Cached fibonacci.\"\"\"\n"
        "    if n < 2:\n"
        "        return n\n"
        "    return fib(n-1) + fib(n-2)\n"
    )
    sliced = gh.slice_python_functions(dec_src)
    assert sliced and "@functools" in sliced[0][1]

    async_src = (
        "async def fetch(session, url):\n"
        "    \"\"\"Fetch a URL.\"\"\"\n"
        "    async with session.get(url) as resp:\n"
        "        return await resp.text()\n"
    )
    assert gh.slice_python_functions(async_src) != []


def test_fence_r8_license_gate_still_pre_llm(tmp_path, monkeypatch):
    """R-8 fence: a disallowed license still spends neither a
    stream-open nor an LLM call (the R-12 stream re-open must not
    regress the pre-LLM ordering of the license gate)."""
    llm_calls = {"llm": 0}
    stream_calls = {"loader": 0}

    def spy_llm(**kwargs: Any) -> Dict[str, Any]:
        llm_calls["llm"] += 1
        return dict(VALID_MAP)

    def spy_loader(ds_id: str, split: str = "train", streaming: bool = True):
        stream_calls["loader"] += 1
        return iter([{"content": CODE_A}])

    monkeypatch.setattr(gh, "ask_gemma_schema_map", spy_llm)
    db = _db(tmp_path, "fence8")

    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "fence8", allowlist=["mit"]),
        _EnrichedAPI([_DS("org/gpl", "sha1", "2026-01-01", card_data=_Card("gpl-3.0"))]), db,
        dataset_loader=spy_loader,
    )
    assert llm_calls["llm"] == 0
    assert stream_calls["loader"] == 0
    assert res["license_blocked"] == 1
    assert db.dataset_row("org/gpl", "python")["status"] == "LICENSE_BLOCKED"
    db.close()


def test_fence_r5_backoff_matrix_unchanged(tmp_path):
    """R-5 fence: the needs_harvest matrix is untouched by R-12 —
    transient errors back off on the same version, the zero-yield
    family stays immediately re-eligible, statuses stay bounded."""
    db = _db(tmp_path, "fence5")
    db.record_result("org/e", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    assert db.needs_harvest("org/e", "python", "sha1", "2026-01-01") is False  # backoff armed
    db.record_result("org/z", "python", "downloads", "sha1", "2026-01-01", "HARVESTED_EMPTY")
    assert db.needs_harvest("org/z", "python", "sha1", "2026-01-01") is True  # count-capped family
    for ds_id in ("org/e", "org/z"):
        status = db.dataset_row(ds_id, "python")["status"]
        assert len(status) <= 64
    db.close()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
