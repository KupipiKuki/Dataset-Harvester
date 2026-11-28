"""
QAQC adversarial verification for remediation R-12 (iteration 1).

INDEPENDENT of the coder's suite (tests/test_remediation_r12.py). Every
check below is written from the binding brief (REMEDIATION_PLAN.md §3
R-12) and the task row (AUDIT_REPORT.md §6), not from the coder's report.

Run:  python qa_qc/reports/R-12_iter1_verify.py
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

RESULTS: List[tuple] = []


def check(name):
    def deco(fn):
        def wrapper():
            try:
                detail = fn()
                RESULTS.append((name, "PASS", detail or ""))
            except Exception as exc:  # noqa: BLE001
                RESULTS.append((name, "FAIL", f"{type(exc).__name__}: {exc}"))

        return wrapper

    return deco


# --------------------------------------------------------------- doubles
@dataclass
class _DS:
    id: str
    sha: str = "sha1"
    last_modified: str = "2026-01-01T00:00:00Z"
    gated: bool = False
    license: Any = "mit"
    card_data: Any = None


class _API:
    """API double: list_datasets per sort; `fail` sorts raise."""

    def __init__(self, items, fail_sorts=()):
        self.items = list(items)
        self.fail_sorts = set(fail_sorts)

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        if sort in self.fail_sorts:
            raise RuntimeError(f"429 Too Many Requests (simulated, sort={sort})")
        return list(self.items)


class _EventStream:
    """
    A dataset-stream double that REGISTERS close() and GeneratorExit.

    close() appends "close:<tag>"; the generator's finally-block appends
    "genexit:<tag>" when the generator is closed/exhausted.  This is how
    we observe "the preview stream is closed before the LLM call".
    """

    def __init__(self, tag, rows, events):
        self.tag = tag
        self.rows = list(rows)
        self.events = events
        self.closed = False

    def __iter__(self):
        events, tag = self.events, self.tag
        try:
            for r in self.rows:
                yield r
        finally:
            events.append(f"genexit:{tag}")

    def close(self):
        if not self.closed:
            self.closed = True
            self.events.append(f"close:{self.tag}")


def _func_rows(n):
    """Rows whose content slices into exactly ONE record each (R-10 slicer)."""
    out = []
    for i in range(n):
        out.append({"content": f"def f{i}(a, b):\n    \"\"\"d{i}\"\"\"\n    total = a + b\n    return total\n"})
    return out


def _stmt_rows(n):
    """Rows with a content column that the slicer DROPS (0 records)."""
    return [{"content": f"print('not a function {i}')"} for i in range(n)]


def _low_yield_rows(n_total):
    """
    A LOW-YIELD catalog: row 1 yields exactly one record, every other row
    is dropped by the slicer.  With max_samples=2 -> scan_cap = 2*2+3 = 7,
    so the cap binds BELOW the saved target (1 < 2) whenever the stream
    holds more than 7 rows: the genuine M-5 truncation scenario.
    """
    return [{"content": _func_rows(1)[0]["content"]}] + _stmt_rows(n_total - 1)


def _cfg(tmp: Path, max_samples=50, out="out", allowlist=("mit",)):
    return {
        "top_k": 5,
        "max_samples_per_dataset": max_samples,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / out),
        "license_allowlist": list(allowlist),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


VALID_MAP = {
    "accept": True,
    "reason": "raw python source",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}

_ORIG_LLM = gh.ask_gemma_schema_map
_ORIG_LOADER = gh.hf_load_dataset
_ORIG_HFAPI = gh.HfApi


def _patch_llm(verdict, events=None, tag="llm"):
    def fake(**kwargs):
        if events is not None:
            events.append(tag)
        if isinstance(verdict, Exception):
            raise verdict
        return dict(verdict)

    gh.ask_gemma_schema_map = fake


def _restore():
    gh.ask_gemma_schema_map = _ORIG_LLM
    gh.hf_load_dataset = _ORIG_LOADER
    gh.HfApi = _ORIG_HFAPI


def _harvest(tmp, rows_fn, max_samples=50, verdict=None, loader=None,
             api=None, cat="python", events=None):
    """Runs harvest_category with a double; returns (res, row, payload)."""
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    api = api or _API([_DS("d1")])

    def default_loader(ds_id, split="train", streaming=True):
        return iter(rows_fn())

    _patch_llm(verdict or VALID_MAP, events)
    res = gh.harvest_category(cat, {"search_query": "p", "modality": "code"},
                              _cfg(tmp, max_samples=max_samples), api, db,
                              dataset_loader=loader or default_loader)
    row = db.dataset_row("d1", cat)
    payload = json.loads(row["schema_json"]) if row else {}
    db.close()
    return res, row, payload


def _write_config(tmp: Path, cats=None, harvester=None, name="categories.yaml"):
    cfg = {
        "harvester": harvester or {
            "top_k": 20,
            "max_samples_per_dataset": 2,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"),
            "state_db": str(tmp / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        "categories": cats or {"python": {"search_query": "python code", "modality": "code"}},
    }
    p = tmp / name
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


# =================================================================== (i)
@check("i1: preview stream closed BEFORE the LLM call (accept path)")
def _i1():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    streams: List[_EventStream] = []

    def loader(ds_id, split="train", streaming=True):
        s = _EventStream(f"open{len(streams) + 1}", _func_rows(5), events)
        streams.append(s)
        events.append(f"open:{s.tag}")
        return s

    _harvest(tmp, lambda: [], loader=loader, events=events)
    assert events.index("close:open1") < events.index("llm"), events
    assert "genexit:open1" in events, events
    assert len(streams) == 2, f"loader must be called twice, got {len(streams)}"
    return f"events={events}"

@check("i2: preview stream closed on the REJECTED path (Gemma says no)")
def _i2():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    streams: List[_EventStream] = []

    def loader(ds_id, split="train", streaming=True):
        s = _EventStream(f"open{len(streams) + 1}", _func_rows(5), events)
        streams.append(s)
        events.append(f"open:{s.tag}")
        return s

    rejected = {"accept": False, "reason": "nope", "target_col": "content",
                "header_col": None, "test_col": None, "is_raw_code_file": True}
    _patch_llm(rejected, events)
    res = gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                              _cfg(tmp), _API([_DS("d1")]),
                              gh.HarvesterStateDB(str(tmp / "s.db")),
                              dataset_loader=loader)
    assert "close:open1" in events, f"preview not closed: {events}"
    assert events.index("close:open1") < events.index("llm"), events
    assert len(streams) == 1, f"REJECTED must not open a bulk stream, got {len(streams)}"
    assert res["datasets_rejected"] == 1, res
    return f"events={events}"


@check("i3: preview stream closed on the SCHEMA_INVALID path (SchemaMapError)")
def _i3():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    streams: List[_EventStream] = []

    def loader(ds_id, split="train", streaming=True):
        s = _EventStream(f"open{len(streams) + 1}", _func_rows(5), events)
        streams.append(s)
        events.append(f"open:{s.tag}")
        return s

    _patch_llm(gh.SchemaMapError("bad json"), events)
    gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                        _cfg(tmp), _API([_DS("d1")]),
                        gh.HarvesterStateDB(str(tmp / "s.db")),
                        dataset_loader=loader)
    assert "close:open1" in events, f"preview not closed on SCHEMA_INVALID: {events}"
    assert events.index("close:open1") < events.index("llm"), events
    assert len(streams) == 1, f"no bulk stream expected, got {len(streams)}"
    return f"events={events}"


@check("i4: preview stream closed on the R-3 target_col-missing SCHEMA_INVALID path")
def _i4():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    streams: List[_EventStream] = []

    def loader(ds_id, split="train", streaming=True):
        s = _EventStream(f"open{len(streams) + 1}", _func_rows(5), events)
        streams.append(s)
        events.append(f"open:{s.tag}")
        return s

    bad = dict(VALID_MAP)
    bad["target_col"] = "does_not_exist"
    _patch_llm(bad, events)
    gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                        _cfg(tmp), _API([_DS("d1")]),
                        gh.HarvesterStateDB(str(tmp / "s.db")),
                        dataset_loader=loader)
    assert "close:open1" in events, f"preview not closed: {events}"
    assert events.index("close:open1") < events.index("llm"), events
    assert len(streams) == 1, f"no bulk stream expected, got {len(streams)}"
    return f"events={events}"


@check("i5: preview stream closed on the EMPTY_DATASET path")
def _i5():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    streams: List[_EventStream] = []

    def loader(ds_id, split="train", streaming=True):
        s = _EventStream(f"open{len(streams) + 1}", [], events)
        streams.append(s)
        events.append(f"open:{s.tag}")
        return s

    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    _patch_llm(VALID_MAP, events)
    gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                        _cfg(tmp), _API([_DS("d1")]), db, dataset_loader=loader)
    row = db.dataset_row("d1", "python")
    db.close()
    assert "close:open1" in events, f"preview not closed on EMPTY: {events}"
    assert len(streams) == 1
    assert row and row["status"] == "EMPTY_DATASET", row
    return f"events={events} status={row['status']}"


@check("i6: bulk stream is closed after the scan (no leaked stream)")
def _i6():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    streams: List[_EventStream] = []

    def loader(ds_id, split="train", streaming=True):
        s = _EventStream(f"open{len(streams) + 1}", _func_rows(5), events)
        streams.append(s)
        events.append(f"open:{s.tag}")
        return s

    _harvest(tmp, lambda: [], loader=loader)
    assert "close:open2" in events, f"bulk stream not closed: {events}"
    assert "genexit:open2" in events, events
    return f"events={events}"


@check("i7: bulk stream re-opens from row 0 (preview rows re-examined, not resumed)")
def _i7():
    events: List[str] = []
    tmp = Path(tempfile.mkdtemp())
    seen: List[List[str]] = []

    def loader(ds_id, split="train", streaming=True):
        rows = _func_rows(5)
        seen.append([r["content"] for r in rows])
        s = _EventStream(f"open{len(seen)}", rows, events)
        events.append(f"open:{s.tag}")
        return s

    res, row, payload = _harvest(tmp, lambda: [], loader=loader)
    assert len(seen) == 2, seen
    assert seen[0] == seen[1], f"bulk stream must start at row 0: {seen}"
    return (f"rows_scanned={payload.get('rows_scanned')} "
            f"records_saved={row['records_saved']} dup_skipped={payload.get('duplicates_skipped')}")


@check("i8: no records_saved inflation from the fresh re-read (preview rows counted once)")
def _i8():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: _func_rows(5), max_samples=50)
    # 5 source rows -> 5 records, NOT 8 (preview 3 + fresh 5)
    assert row["records_saved"] == 5, row["records_saved"]
    assert payload["rows_scanned"] == 5, payload
    assert payload["duplicates_skipped"] == 0, payload
    return f"records_saved={row['records_saved']} rows_scanned={payload['rows_scanned']} dups={payload['duplicates_skipped']}"


# =================================================================== (ii)
@check("ii1: all-three-fail raises, writes NO state-DB row, runs NO R-2 heal")
def _ii1():
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    api = _API([_DS("d1")],
               fail_sorts=("downloads", "likes", "trending_score", "trendingScore"))
    healed = []
    orig = (gh._migrate_legacy_tree, gh._reconcile_staging_versions, gh._compact_category)
    gh._migrate_legacy_tree = lambda *a, **k: healed.append("migrate")
    gh._reconcile_staging_versions = lambda *a, **k: healed.append("reconcile")
    gh._compact_category = lambda *a, **k: healed.append("compact")
    try:
        try:
            gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                                _cfg(tmp), api, db,
                                dataset_loader=lambda *a, **k: iter(_func_rows(3)))
            raise AssertionError("expected RuntimeError")
        except RuntimeError as exc:
            assert "all rank sources failed" in str(exc), str(exc)
    finally:
        (gh._migrate_legacy_tree, gh._reconcile_staging_versions,
         gh._compact_category) = orig
    assert db.dataset_row("d1", "python") is None, "a DB row was written"
    assert db.category_rows("python") == [], db.category_rows("python")
    assert healed == [], f"R-2 heal ran: {healed}"
    db.close()
    return "no DB row, no heal calls, RuntimeError raised"


@check("ii2: all-three-fail end-to-end via run(): manifest JSON valid, categories_failed=1, rc=1")
def _ii2():
    tmp = Path(tempfile.mkdtemp())
    cfg_path = _write_config(tmp)
    api = _API([_DS("d1")],
               fail_sorts=("downloads", "likes", "trending_score", "trendingScore"))
    gh.HfApi = lambda: api
    gh.hf_load_dataset = lambda *a, **k: iter(_func_rows(3))
    try:
        rc = gh.run(["--config", cfg_path])
    finally:
        _restore()
    manifest_path = tmp / "out" / "harvest_manifest.json"
    assert manifest_path.exists(), "incremental manifest NOT written"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert rc == 1, rc
    assert manifest["run"]["categories_failed"] == 1, manifest["run"]
    entry = manifest["categories"][0]
    assert set(entry) == {"category", "error"}, entry
    assert "all rank sources failed" in entry["error"], entry
    assert len(entry["error"]) <= 500, len(entry["error"])
    assert manifest["datasets"] == [], manifest["datasets"]
    return f"rc={rc} error_len={len(entry['error'])} error={entry['error'][:100]}..."


@check("ii3: partial failure (1 of 3 sources) -> summary discovery_errors non-empty, run continues rc=0")
def _ii3():
    tmp = Path(tempfile.mkdtemp())
    cfg_path = _write_config(tmp)
    api = _API([_DS("d1")], fail_sorts=("likes",))
    gh.HfApi = lambda: api
    gh.hf_load_dataset = lambda *a, **k: iter(_func_rows(3))
    try:
        rc = gh.run(["--config", cfg_path])
    finally:
        _restore()
    manifest = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    cat = manifest["categories"][0]
    assert rc == 0, rc
    assert cat["discovery_errors"], cat
    assert len(cat["discovery_errors"]) == 1, cat["discovery_errors"]
    assert cat["discovery_errors"][0].startswith("likes: "), cat["discovery_errors"]
    return f"discovery_errors={cat['discovery_errors']}"


@check("ii4: zero-results source is a SUCCESS (no discovery_errors, no abort)")
def _ii4():
    errs = {}
    cands = gh.fetch_top_datasets(_API([]), "p", top_k=5, errors_out=errs)
    assert errs == {}, errs
    assert cands == [], cands
    return "errors_out empty for a zero-result catalog"


@check("ii5: fetch_top_datasets without errors_out keeps the pre-R-12 contract")
def _ii5():
    cands = gh.fetch_top_datasets(_API([_DS("d1")]), "p", top_k=5)
    assert len(cands) == 1, cands
    return f"candidates={len(cands)}"


# =================================================================== (iii)
@check("iii1: worst-case discovery error strings fit run()'s 500-char manifest bound")
def _iii1():
    tmp = Path(tempfile.mkdtemp())
    cfg_path = _write_config(tmp)
    huge = "X" * 5000 + "\u00e9\u4e2d\u6587\U0001f600" * 50

    class _HugeAPI:
        def list_datasets(self, search=None, sort=None, limit=None, expand=None):
            raise RuntimeError(huge)

    gh.HfApi = lambda: _HugeAPI()
    gh.hf_load_dataset = lambda *a, **k: iter(_func_rows(3))
    try:
        rc = gh.run(["--config", cfg_path])
    finally:
        _restore()
    manifest = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    entry = manifest["categories"][0]
    err = entry["error"]
    assert rc == 1, rc
    assert len(err) <= 500, len(err)
    return f"manifest error len={len(err)} (bound 500) rc={rc}"


@check("iii2: _describe_exception bounds every source entry to <=120 chars")
def _iii2():
    for msg in ("", "x" * 5000, "\u00e9" * 5000, "a\nb\tc" * 500):
        s = gh._describe_exception(RuntimeError(msg))
        assert len(s) <= 120, len(s)
    return "all bounded <=120"


@check("iii3: the raw all-fail RuntimeError message is <=500 chars BEFORE run() truncation")
def _iii3():
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    api = _API([_DS("d1")],
               fail_sorts=("downloads", "likes", "trending_score", "trendingScore"))
    try:
        gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                            _cfg(tmp), api, db,
                            dataset_loader=lambda *a, **k: iter(_func_rows(3)))
        raise AssertionError("expected RuntimeError")
    except RuntimeError as exc:
        msg = str(exc)
    db.close()
    assert len(msg) <= 500, len(msg)
    return f"RuntimeError message len={len(msg)}: {msg[:80]}..."


# =================================================================== (iv)
@check("iv1: stream ends EXACTLY at scan cap -> NO truncated flag")
def _iv1():
    tmp = Path(tempfile.mkdtemp())
    # max_samples=2 -> scan_cap = 2*2 + 3 preview = 7; stream has exactly 7 rows
    res, row, payload = _harvest(tmp, lambda: _func_rows(7), max_samples=2)
    assert "truncated" not in payload, payload
    return f"rows_scanned={payload.get('rows_scanned')} status={row['status']}"


@check("iv2: stream LONGER than cap (low-yield) -> truncated flag set, status still HARVESTED")
def _iv2():
    tmp = Path(tempfile.mkdtemp())
    # max_samples=2 -> cap 7; low-yield stream of 50 rows: 1 record saved,
    # 7 rows examined, the cap (not the dataset) bound the scan.
    res, row, payload = _harvest(tmp, lambda: _low_yield_rows(50), max_samples=2)
    assert payload.get("truncated") is True, payload
    assert row["status"] == "HARVESTED", row["status"]
    assert row["records_saved"] == 1, row
    assert payload["rows_scanned"] == 7, payload
    return (f"rows_scanned={payload['rows_scanned']} records_saved={row['records_saved']} "
            f"status={row['status']} truncated=True")


@check("iv3: target met before the cap -> NO truncated flag")
def _iv3():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: _func_rows(50), max_samples=3)
    assert "truncated" not in payload, payload
    assert payload["rows_scanned"] == 3, payload
    assert row["records_saved"] == 3, row
    return f"rows_scanned={payload['rows_scanned']} status={row['status']}"


@check("iv4: empty dataset -> EMPTY_DATASET, no row-loop payload, NO truncated flag")
def _iv4():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: [], max_samples=2)
    assert row["status"] == "EMPTY_DATASET", row
    assert "truncated" not in payload
    assert payload.get("rows_scanned") is None, payload
    return f"status={row['status']} payload={payload}"


@check("iv5: max_samples=0 edge -> no crash, no truncated flag")
def _iv5():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: _func_rows(10), max_samples=0)
    assert "truncated" not in payload, payload
    assert row["status"] in ("HARVESTED_EMPTY", "HARVESTED"), row["status"]
    return f"status={row['status']} payload={payload}"


@check("iv6: probe raising a non-StopIteration -> reports NOT truncated")
def _iv6():
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    state = {"n": 0}

    def loader(ds_id, split="train", streaming=True):
        state["n"] += 1
        n = state["n"]

        class _S:
            def __iter__(self):
                yield from _func_rows(7)
                if n == 2:
                    raise RuntimeError("boom mid-stream")

        return _S()

    _patch_llm(VALID_MAP)
    try:
        gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                            _cfg(tmp, max_samples=2), _API([_DS("d1")]), db,
                            dataset_loader=loader)
    except RuntimeError as exc:
        db.close()
        return f"mid-scan error propagated (pre-existing class): {exc}"
    row = db.dataset_row("d1", "python")
    payload = json.loads(row["schema_json"]) if row else {}
    db.close()
    assert "truncated" not in payload, payload
    return f"payload={payload}"


@check("iv7: truncation surfaces in the manifest entry (end-to-end through run())")
def _iv7():
    tmp = Path(tempfile.mkdtemp())
    harvester = {
        "top_k": 20, "max_samples_per_dataset": 2, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
        "license_missing_policy": "allow", "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }
    cfg_path = _write_config(tmp, harvester=harvester)
    gh.HfApi = lambda: _API([_DS("d1")])
    gh.hf_load_dataset = lambda *a, **k: iter(_low_yield_rows(50))
    _patch_llm(VALID_MAP)
    try:
        rc = gh.run(["--config", cfg_path])
    finally:
        _restore()
    manifest = json.loads((tmp / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    entry = manifest["datasets"][0]
    assert rc == 0, rc
    assert entry.get("truncated") is True, entry
    assert entry["rows_scanned"] == 7, entry
    assert entry["status"] == "HARVESTED", entry
    return f"manifest entry: status={entry['status']} rows_scanned={entry['rows_scanned']} truncated={entry.get('truncated')} rc={rc}"


@check("iv8: low-yield stream ending EXACTLY at the cap -> NO truncated flag")
def _iv8():
    tmp = Path(tempfile.mkdtemp())
    # max_samples=2 -> cap 7; exactly 7 low-yield rows -> the stream ends
    # where the budget ends -> everything the dataset had was examined.
    res, row, payload = _harvest(tmp, lambda: _low_yield_rows(7), max_samples=2)
    assert payload["rows_scanned"] == 7, payload
    assert "truncated" not in payload, payload
    return f"rows_scanned={payload['rows_scanned']} status={row['status']} no truncated flag"


@check("iv9: cap < preview is impossible by construction (max_samples=0 -> cap=preview)")
def _iv9():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: _low_yield_rows(50), max_samples=0)
    assert payload["rows_scanned"] == 0, payload
    assert "truncated" not in payload, payload
    assert row["status"] == "HARVESTED_EMPTY", row["status"]
    return f"max_samples=0 -> rows_scanned={payload['rows_scanned']} status={row['status']}"


@check("iv10: PROBE runs BEFORE the bulk close (a closer-armed stream must not fake StopIteration)")
def _iv10():
    """
    Adversarial check of the coder's explicit ordering claim: the one-row
    probe must run BEFORE _close_stream_best_effort.  The double below is
    CLOSER-ARMED: once close() is called the stream answers StopIteration
    forever.  If the implementation closed before probing, the probe would
    see a false StopIteration and the truncation flag would be lost.
    """
    tmp = Path(tempfile.mkdtemp())
    events: List[str] = []
    rows = _low_yield_rows(50)

    class _ArmedStream:
        def __init__(self):
            self.closed = False
            self.it = iter(rows)

        def __iter__(self):
            for r in self.it:
                yield r
                if self.closed:
                    return

        def close(self):
            self.closed = True
            events.append("close:bulk")

    def loader(ds_id, split="train", streaming=True):
        return _ArmedStream()

    res, row, payload = _harvest(tmp, lambda: [], loader=loader, max_samples=2,
                                  events=events)
    assert payload.get("rows_scanned") == 7, payload
    assert payload.get("truncated") is True, (
        f"probe answered a false StopIteration -> {payload}")
    assert events[-1] == "close:bulk", events
    return f"truncated=True with a closer-armed stream; events={events}"


# =================================================================== (v)
@check("v1: taxonomy frozen at 11 - TRUNCATED is not a status anywhere")
def _v1():
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    assert "TRUNCATED" not in gh._KNOWN_STATUS_CODES, gh._KNOWN_STATUS_CODES
    assert len(gh._KNOWN_STATUS_CODES) == 11, sorted(gh._KNOWN_STATUS_CODES)
    assert '"TRUNCATED"' not in src and "'TRUNCATED'" not in src, "TRUNCATED used as a status literal"
    return f"statuses={len(gh._KNOWN_STATUS_CODES)}"


@check("v2: needs_harvest semantics unchanged for a truncated HARVESTED row (incl. sha change)")
def _v2():
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))
    api = _API([_DS("d1")])

    def loader(ds_id, split="train", streaming=True):
        return iter(_low_yield_rows(50))

    _patch_llm(VALID_MAP)
    gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                        _cfg(tmp, max_samples=2), api, db, dataset_loader=loader)
    row = db.dataset_row("d1", "python")
    payload = json.loads(row["schema_json"])
    assert payload.get("truncated") is True, payload
    assert row["status"] == "HARVESTED", row["status"]
    same = db.needs_harvest("d1", "python", row["sha"], row["last_modified"])
    changed = db.needs_harvest("d1", "python", "sha2", row["last_modified"])
    db.close()
    assert same is False, f"truncated HARVESTED must stay terminal: {same}"
    assert changed is True, f"a sha change must re-enable: {changed}"
    return f"same_sha needs_harvest={same} changed_sha needs_harvest={changed}"


@check("v3: truncated HARVESTED_EMPTY stays re-eligible (zero-yield family unchanged)")
def _v3():
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))

    def loader(ds_id, split="train", streaming=True):
        return iter(_stmt_rows(50))

    _patch_llm(VALID_MAP)
    gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                        _cfg(tmp, max_samples=2), _API([_DS("d1")]), db,
                        dataset_loader=loader)
    row = db.dataset_row("d1", "python")
    payload = json.loads(row["schema_json"])
    db.close()
    assert row["status"] == "HARVESTED_EMPTY", row["status"]
    assert payload.get("rows_scanned", 0) > 0, payload
    assert payload.get("truncated") is True, payload
    return (f"status={row['status']} rows_scanned={payload['rows_scanned']} "
            f"truncated={payload.get('truncated')}")


# =================================================================== (vi)
@check("vi1: rows_scanned>0 with records_saved=0 -> HARVESTED_EMPTY fires (R-3/R-5 zero-yield)")
def _vi1():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: _stmt_rows(10), max_samples=2)
    assert row["status"] == "HARVESTED_EMPTY", row["status"]
    assert row["records_saved"] == 0, row["records_saved"]
    assert payload["rows_scanned"] > 0, payload
    return (f"status={row['status']} records_saved={row['records_saved']} "
            f"rows_scanned={payload['rows_scanned']}")


@check("vi2: truncated + HARVESTED_EMPTY -> backoff/attempt semantics still apply")
def _vi2():
    tmp = Path(tempfile.mkdtemp())
    db = gh.HarvesterStateDB(str(tmp / "s.db"))

    def loader(ds_id, split="train", streaming=True):
        return iter(_stmt_rows(50))

    _patch_llm(VALID_MAP)
    gh.harvest_category("python", {"search_query": "p", "modality": "code"},
                        _cfg(tmp, max_samples=2), _API([_DS("d1")]), db,
                        dataset_loader=loader)
    row = db.dataset_row("d1", "python")
    payload = json.loads(row["schema_json"])
    nh = db.needs_harvest("d1", "python", row["sha"], row["last_modified"])
    db.close()
    assert nh is True, f"HARVESTED_EMPTY must stay re-eligible, got {nh}"
    assert payload.get("truncated") is True, payload
    return f"needs_harvest(same sha)={nh} truncated={payload.get('truncated')}"


@check("vi3: rows_scanned is present and truthful on a normal HARVESTED row")
def _vi3():
    tmp = Path(tempfile.mkdtemp())
    res, row, payload = _harvest(tmp, lambda: _func_rows(10), max_samples=3)
    assert payload["rows_scanned"] == 3, payload
    assert row["records_saved"] == 3, row
    return f"rows_scanned={payload['rows_scanned']} records_saved={row['records_saved']}"


# =================================================================== (vii)
@check("vii1: module imports when huggingface_hub.errors is unavailable")
def _vii1():
    code = (
        "import sys\n"
        "class Blocker:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'huggingface_hub.errors':\n"
        "            raise ImportError('blocked')\n"
        "        return None\n"
        "sys.meta_path.insert(0, Blocker())\n"
        "for m in list(sys.modules):\n"
        "    if m.startswith('huggingface_hub'):\n"
        "        del sys.modules[m]\n"
        "import gemma_dataset_harvester as gh\n"
        "assert gh._HubBadRequestError is None, gh._HubBadRequestError\n"
        "assert gh._is_expand_fallback_exception(TypeError('x')) is True\n"
        "class R:\n"
        "    status_code = 400\n"
        "assert gh._is_expand_fallback_exception(R()) is True\n"
        "class R429:\n"
        "    status_code = 429\n"
        "assert gh._is_expand_fallback_exception(R429()) is False\n"
        "print('OK')\n"
    )
    p = subprocess.run([sys.executable, "-c", code], cwd=str(REPO),
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "OK" in p.stdout, p.stdout
    return "imports with _HubBadRequestError=None; duck-typed 400 detected; 429 not"


@check("vii2: headless import works; requirements.txt unchanged (no new deps)")
def _vii2():
    p = subprocess.run([sys.executable, "-c",
                        "import gemma_dataset_harvester as gh; print(gh.HARVESTER_VERSION)"],
                       cwd=str(REPO), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    d = subprocess.run(["git", "diff", "8b48442", "--", "requirements.txt"],
                       cwd=str(REPO), capture_output=True, text=True)
    assert d.stdout.strip() == "", d.stdout
    return f"import ok, version={p.stdout.strip()}, requirements.txt unchanged"


@check("vii3: the module uses no new third-party import (httpx/requests/etc.)")
def _vii3():
    src = (REPO / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    for bad in ("import httpx", "import requests", "from httpx", "import aiohttp"):
        assert bad not in src, f"new dependency surface: {bad}"
    return "no new imports"


# =================================================================== (viii)
def _load_module(path, tag):
    spec = importlib.util.spec_from_file_location(f"ghq_{tag}", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[f"ghq_{tag}"] = m
    spec.loader.exec_module(m)
    return m


PRE_PATH = Path(tempfile.mkdtemp()) / "pre_gh.py"
PRE_PATH.write_text(
    subprocess.run(["git", "show", "8b48442:gemma_dataset_harvester.py"], cwd=str(REPO),
                   capture_output=True, text=True, check=True).stdout, encoding="utf-8")


def _run_mod(mod, tmp, tag, n_rows, max_samples, counted="normalize", rows_fn=None):
    examined = {"n": 0}
    pulled = {"n": 0}

    class _D:
        id = "d1"
        sha = "s"
        last_modified = "2026-01-01T00:00:00Z"
        gated = False
        license = "mit"
        card_data = None

    class _A:
        def list_datasets(self, search=None, sort=None, limit=None, expand=None):
            return [_D()]

    if counted == "normalize":
        def counting(raw_row, category, ds_id, schema_map, *a, **k):
            examined["n"] += 1
            return []

        mod.normalize_row = counting

    def loader(*a, **k):
        def gen():
            for r in (rows_fn or _func_rows)(n_rows):
                pulled["n"] += 1
                yield r
        return gen()

    mod.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)
    cfg = {"top_k": 5, "max_samples_per_dataset": max_samples, "eval_holdout_ratio": 0.25,
           "output_dir": str(tmp / f"o-{tag}"), "license_allowlist": ["mit"],
           "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
    db = mod.HarvesterStateDB(str(tmp / f"{tag}.db"))
    mod.harvest_category("python", {"search_query": "p", "modality": "code"}, cfg,
                         _A(), db, dataset_loader=loader)
    db.close()
    return examined["n"], pulled["n"]


@check("viii1: examined-row ceiling identical pre-R-12 vs post-R-12 (cap-bound case)")
def _viii1():
    tmp = Path(tempfile.mkdtemp())
    pre = _load_module(PRE_PATH, "pre")
    post = _load_module(REPO / "gemma_dataset_harvester.py", "post")
    e_pre, p_pre = _run_mod(pre, tmp, "pre", 500, 2)
    e_post, p_post = _run_mod(post, tmp, "post", 500, 2)
    assert e_pre == e_post, f"examined ceiling differs: pre={e_pre} post={e_post}"
    return (f"max_samples=2, 500-row catalog: examined pre={e_pre} post={e_post} "
            f"(cap=2*2+3=7); rows pulled pre={p_pre} post={p_post}")


@check("viii2: examined-row count identical when the TARGET is met early")
def _viii2():
    tmp = Path(tempfile.mkdtemp())
    pre = _load_module(PRE_PATH, "pre")
    post = _load_module(REPO / "gemma_dataset_harvester.py", "post")
    e_pre, p_pre = _run_mod(pre, tmp, "pre", 500, 3, rows_fn=_func_rows)
    e_post, p_post = _run_mod(post, tmp, "post", 500, 3, rows_fn=_func_rows)
    assert e_pre == e_post, f"examined count differs: pre={e_pre} post={e_post}"
    return f"max_samples=3: examined pre={e_pre} post={e_post}; pulled pre={p_pre} post={p_post}"


@check("viii3: rows pulled from the loader (transport cost) - pre vs post (informational)")
def _viii3():
    tmp = Path(tempfile.mkdtemp())
    pre = _load_module(PRE_PATH, "pre")
    post = _load_module(REPO / "gemma_dataset_harvester.py", "post")
    _, p_pre = _run_mod(pre, tmp, "pre", 500, 2)
    _, p_post = _run_mod(post, tmp, "post", 500, 2)
    return f"rows pulled from the loader: pre={p_pre} post={p_post}"


# =================================================================== main
def main():
    fns = (_i1, _i2, _i3, _i4, _i5, _i6, _i7, _i8,
           _ii1, _ii2, _ii3, _ii4, _ii5,
           _iii1, _iii2, _iii3,
           _iv1, _iv2, _iv3, _iv4, _iv5, _iv6, _iv7, _iv8, _iv9, _iv10,
           _v1, _v2, _v3,
           _vi1, _vi2, _vi3,
           _vii1, _vii2, _vii3,
           _viii1, _viii2, _viii3)
    for fn in fns:
        fn()
    print("\n" + "=" * 78)
    n_fail = 0
    for name, verdict, detail in RESULTS:
        if verdict == "FAIL":
            n_fail += 1
        print(f"[{verdict}] {name}\n        {detail}")
    print("=" * 78)
    print(f"{len(RESULTS) - n_fail}/{len(RESULTS)} checks passed")
    return 1 if n_fail else 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        _restore()
    raise SystemExit(code)
