"""KAGGLE-2 tests — pinned Kaggle reads as the second DatasetSource.

Covers the handoff acceptance criteria (no live network anywhere; the
kagglehub client is always an injected fake, the Hub seams are the
KAGGLE-1 doubles):

B1  A pinned ``owner/dataset`` + version + file streams its rows through
    the EXISTING harvest pipeline (CSV, JSONL and Parquet fixtures) and
    yields harvested records; ``discover`` returns EXACTLY the configured
    pins (no catalog search, ``top_k`` never truncates them).
B2  ``pin_report["pinned"]`` is True only when the exact configured
    version+file were the bytes opened; a contradicting revision raises
    and the report stays False; the export gate still blocks unpinned
    provenance.
B3  The Kaggle provenance sidecar carries the additive fields (provider,
    source_version, source_file, source_checksum, source_url,
    declared_license-or-absence) while an HF sidecar's key set stays
    exactly the pre-KAGGLE-2 one (no new keys).
B4  Provider-qualified identity: a Kaggle id and an HF id that share a
    string do not collide in state/staging/provenance; the carried item —
    ``qualified_dataset_key`` rejects an empty or ':'-bearing provider.
B5  The module imports and the pipeline statuses a missing kagglehub as a
    per-dataset LOAD_ERROR (in-process double + subprocess meta_path
    blocker).
B6  auth/not-found/format/failed-resolution failures land in the existing
    LOAD_ERROR family with bounded schema_json detail and the R-5 backoff.
B7  The download cache is keyed by dataset+version+file: same version is
    idempotent (downloader called once), a newer version never reuses the
    older file, and a version bump re-harvests.
B8  No regression: the shipped categories.yaml still validates, the HF
    default path is unchanged, and provider selection happens only via
    the run()-layer pin mapping.
"""

import csv
import io
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import (
    HarvesterStateDB,
    KaggleSource,
    KaggleSourceError,
    qualified_dataset_key,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Shared fixture machinery (mirrors the KAGGLE-1 / r2 harness shape)
# ---------------------------------------------------------------------------

QA_MAP: Dict[str, Any] = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}

# No trailing newline: normalize_row strips targets, so this must equal the
# exact full_code that reaches staging.
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'

HANDLE = "acme/code-pins"
QUALIFIED_ID = f"kaggle:{HANDLE}"


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"kstate-{tag}.db"),
        "license_allowlist": ["cc0-*", "mit"],
        "license_missing_policy": "allow",
        "local_llm": {
            "model": "gemma3:12b",
            "base_url": "http://127.0.0.1:9/v1",
            "api_key": "local",
        },
    }


def _pin(version: int = 3, file: str = "data.csv", **overrides: Any) -> Dict[str, Any]:
    entry: Dict[str, Any] = {"dataset": HANDLE, "version": version, "file": file}
    entry.update(overrides)
    return entry


def _csv_bytes(*codes: str) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["prompt", "solution"])
    for index, code in enumerate(codes):
        writer.writerow([f"implement {index}", code])
    return buffer.getvalue()


def _jsonl_bytes(*codes: str) -> str:
    return "\n".join(
        json.dumps({"prompt": f"implement {index}", "solution": code})
        for index, code in enumerate(codes)
    )


class _FakeHub:
    """Fake kagglehub.dataset_download double: serves a fixed file map
    (and optionally seeded exceptions), records every call. No network."""

    def __init__(
        self,
        root: Path,
        files: Optional[Dict[Tuple[str, int, str], Union[str, bytes]]] = None,
        errors: Optional[Dict[Tuple[str, int, str], Exception]] = None,
    ):
        self.root = Path(root)
        self.files = dict(files or {})
        self.errors = dict(errors or {})
        self.calls: List[Tuple[str, str]] = []

    def __call__(self, versioned_handle: str, file_path: str) -> Path:
        self.calls.append((versioned_handle, file_path))
        owner, slug, _, version = versioned_handle.split("/")
        handle = f"{owner}/{slug}"
        key = (handle, int(version), file_path)
        if key in self.errors:
            raise self.errors[key]
        if key not in self.files:
            raise RuntimeError(
                f"404 Client Error: dataset {handle!r} version {version} not found"
            )
        content = self.files[key]
        target = self.root / f"{owner}__{slug}" / f"v{version}" / file_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="")
        return target


def _run_kaggle_harvest(
    tmp_path: Path,
    tag: str,
    pins: List[Dict[str, Any]],
    hub: _FakeHub,
    monkeypatch: pytest.MonkeyPatch,
    category: str = "python",
) -> Tuple[Dict[str, Any], HarvesterStateDB, Path]:
    """One offline harvest_category run through KaggleSource (the pin
    file's runtime shape: run() builds the source, harvest_category
    consumes it via source=)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = HarvesterStateDB(str(tmp_path / f"kstate-{tag}.db"))
    cfg = _cfg(tmp_path, tag)
    source = KaggleSource(
        pins, cache_dir=str(tmp_path / f"cache-{tag}"), downloader=hub
    )
    summary = gh.harvest_category(
        category,
        {"search_query": "unused-by-the-kaggle-source", "modality": "code"},
        cfg,
        object(),  # api sentinel: a wrongly-routed HF discovery path explodes
        db,
        dataset_loader=lambda *args, **kwargs: iter(()),
        source=source,
    )
    out_dir = Path(cfg["output_dir"]) / category
    return summary, db, out_dir


def _materialized_records(out_dir: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for name in ("train.jsonl", "eval.jsonl"):
        path = out_dir / name
        if path.exists():
            records.extend(
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line
            )
    return records


def _read_sidecar(out_dir: Path, ds_id: str, sha: str) -> Dict[str, Any]:
    path = gh._provenance_path(out_dir, ds_id, sha)
    assert path.exists(), f"missing sidecar {path}"
    return json.loads(path.read_text(encoding="utf-8"))


# Pre-KAGGLE-2 sidecar key set (the byte-identity contract for HF): the
# payload of _write_staging_provenance minus the KAGGLE-2 additive fields;
# probe_error rides only when the truncation probe recorded one (never in
# these fixtures).
HF_SIDECAR_KEYS_PRE_KAGGLE2 = frozenset(
    {
        "schema",
        "dataset_id",
        "revision",
        "split",
        "split_role",
        "config",
        "source_row_locator",
        "rows_scanned",
        "records_staged",
        "quarantined_staged",
        "scan_truncated",
        "transform_version",
        "revision_pinned_preview",
        "revision_pinned_bulk",
        "written_at",
        "staging_sha256",
    }
)


# ---------------------------------------------------------------------------
# B1 — pinned read works end to end (fake client, no network)
# ---------------------------------------------------------------------------


def test_pinned_csv_rows_flow_through_the_pipeline(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub",
        files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A, CODE_B)},
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "csv", [_pin(version=3, file="data.csv", license="CC0-1.0")],
        hub, monkeypatch,
    )

    assert summary["datasets_harvested"] == 1
    assert summary["datasets_checked"] == 1
    assert summary["train_rows"] + summary["eval_rows"] == 2

    records = _materialized_records(out_dir)
    assert sorted(rec["full_code"] for rec in records) == [CODE_A, CODE_B]
    assert all(rec["source_dataset"] == QUALIFIED_ID for rec in records)

    row = db.dataset_row(QUALIFIED_ID, "python")
    assert row is not None and row["status"] == "HARVESTED"
    assert row["sha"] == "3" and row["last_modified"] == "kaggle-v3"

    # The corpus identity is the qualified id everywhere.
    staging = gh._corpus_staging_path(out_dir, QUALIFIED_ID, "3")
    assert staging.exists()
    assert staging.parent == out_dir / "staging"


def test_pinned_jsonl_rows_flow_through_the_pipeline(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub",
        files={(HANDLE, 7, "nested/rows.jsonl"): _jsonl_bytes(CODE_A, CODE_B)},
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "jsonl",
        [_pin(version=7, file="nested/rows.jsonl")], hub, monkeypatch,
    )

    assert summary["datasets_harvested"] == 1
    records = _materialized_records(out_dir)
    assert sorted(rec["full_code"] for rec in records) == [CODE_A, CODE_B]
    assert db.dataset_row(QUALIFIED_ID, "python")["status"] == "HARVESTED"


def test_pinned_parquet_rows_flow_through_the_pipeline(tmp_path, monkeypatch):
    pyarrow = pytest.importorskip("pyarrow")
    buffer = io.BytesIO()
    pyarrow.parquet.write_table(
        pyarrow.table(
            {
                "prompt": ["implement 0", "implement 1"],
                "solution": [CODE_A, CODE_B],
            }
        ),
        buffer,
    )
    hub = _FakeHub(
        tmp_path / "hub",
        files={(HANDLE, 2, "rows.parquet"): buffer.getvalue()},
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "parquet", [_pin(version=2, file="rows.parquet")], hub, monkeypatch,
    )

    assert summary["datasets_harvested"] == 1
    records = _materialized_records(out_dir)
    assert sorted(rec["full_code"] for rec in records) == [CODE_A, CODE_B]
    assert db.dataset_row(QUALIFIED_ID, "python")["status"] == "HARVESTED"


def test_discover_returns_exactly_the_configured_pins_no_search(tmp_path):
    hub = _FakeHub(tmp_path / "hub")
    pins = [
        {"dataset": "acme/ds-a", "version": 3, "file": "a.csv", "license": "mit"},
        {"dataset": "acme/ds-b", "version": 4, "file": "b.jsonl"},
    ]
    source = KaggleSource(pins, cache_dir=str(tmp_path / "c"), downloader=hub)

    errors: Dict[str, str] = {}
    candidates = source.discover("ANY QUERY — IGNORED", top_k=1, errors_out=errors)

    # N pins -> N candidates, NOT truncated by top_k, NOT a search.
    assert len(candidates) == 2
    assert all(rank == gh.KAGGLE_RANK_SOURCE for rank, _ in candidates)
    ids = [info.id for _, info in candidates]
    assert ids == ["kaggle:acme/ds-a", "kaggle:acme/ds-b"]
    first = candidates[0][1]
    assert (first.sha, first.last_modified, first.gated) == ("3", "kaggle-v3", False)
    assert first.handle == "acme/ds-a" and first.version == 3 and first.file == "a.csv"
    assert first.url == "https://www.kaggle.com/datasets/acme/ds-a/versions/3"
    assert errors == {}
    assert hub.calls == []  # discovery performs no downloads at all
    assert source.extract_license(candidates[0][1]) == "mit"
    assert source.extract_license(candidates[1][1]) is None


def test_run_level_kaggle_config_selects_the_pinned_source(tmp_path, monkeypatch):
    """End-to-end run() wiring: --kaggle-config selects KaggleSource for the
    listed category only; everything else keeps the HF default."""
    main_cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "license_allowlist": ["cc0-*"],
            "license_missing_policy": "allow",
            "local_llm": {
                "model": "m",
                "base_url": "http://127.0.0.1:9/v1",
                "api_key": "local",
            },
        },
        "categories": {
            "python": {"search_query": "python code", "modality": "code"},
            "physics": {"search_query": "physics", "modality": "science_qa"},
        },
    }
    cfg_path = tmp_path / "categories.yaml"
    cfg_path.write_text(json.dumps(main_cfg), encoding="utf-8", newline="\n")
    kaggle_cfg = {
        "kaggle_datasets": {
            "python": [
                {"dataset": HANDLE, "version": 2, "file": "rows.csv", "license": "CC0-1.0"}
            ]
        }
    }
    kaggle_path = tmp_path / "kaggle_datasets.yaml"
    kaggle_path.write_text(json.dumps(kaggle_cfg), encoding="utf-8", newline="\n")

    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 2, "rows.csv"): _csv_bytes(CODE_A)}
    )
    monkeypatch.setattr(gh, "_kagglehub_dataset_download", hub)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    # Isolate the bounded cache from any persistent default (the default
    # cache root is deliberately shared state across runs; a test must not
    # inherit a stale entry — the env override is the documented knob).
    monkeypatch.setenv("GEMMA_KAGGLE_CACHE_DIR", str(tmp_path / "kcache"))

    exit_code = gh.run(
        ["--config", str(cfg_path), "--kaggle-config", str(kaggle_path),
         "--category", "python"]
    )

    assert exit_code == 0
    manifest = json.loads(
        (tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["categories"][0]["datasets_harvested"] == 1
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    row = db.dataset_row(QUALIFIED_ID, "python")
    assert row is not None and row["status"] == "HARVESTED"
    # preview downloaded once; the bulk open reused the cache
    assert hub.calls == [(f"{HANDLE}/versions/2", "rows.csv")]
    db.close()


def test_run_kaggle_config_unknown_category_fails_before_any_work(
    tmp_path, monkeypatch
):
    main_cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "local_llm": {
                "model": "m",
                "base_url": "http://127.0.0.1:9/v1",
                "api_key": "local",
            },
        },
        "categories": {"python": {"search_query": "q", "modality": "code"}},
    }
    cfg_path = tmp_path / "categories.yaml"
    cfg_path.write_text(json.dumps(main_cfg), encoding="utf-8", newline="\n")
    kaggle_path = tmp_path / "kaggle_datasets.yaml"
    kaggle_path.write_text(
        json.dumps({"kaggle_datasets": {"nosuch": [_pin()]}}),
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(gh.ConfigError, match="absent from categories.yaml"):
        gh.run(
            ["--config", str(cfg_path), "--kaggle-config", str(kaggle_path),
             "--category", "python"]
        )
    # Pre-work contract: no state DB, no output tree.
    assert not (tmp_path / "state.db").exists()
    assert not (tmp_path / "out").exists()


def test_run_rejects_kaggle_config_with_revise(tmp_path):
    main_cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "local_llm": {
                "model": "m",
                "base_url": "http://127.0.0.1:9/v1",
                "api_key": "local",
            },
        },
        "categories": {"python": {"search_query": "q", "modality": "code"}},
    }
    cfg_path = tmp_path / "categories.yaml"
    cfg_path.write_text(json.dumps(main_cfg), encoding="utf-8", newline="\n")
    kaggle_path = tmp_path / "kaggle_datasets.yaml"
    kaggle_path.write_text(
        json.dumps({"kaggle_datasets": {"python": [_pin()]}}),
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(ValueError, match="harvest-mode flag"):
        gh.run(
            ["--config", str(cfg_path), "--kaggle-config", str(kaggle_path),
             "--revise"]
        )


# ---------------------------------------------------------------------------
# B2 — truthful pin evidence + the export gate's unpinned block
# ---------------------------------------------------------------------------


def test_pin_report_truthful_on_exact_version_and_file(tmp_path):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A)}
    )
    source = KaggleSource(
        [_pin(version=3, file="data.csv")], cache_dir=str(tmp_path / "c"),
        downloader=hub,
    )
    report: Dict[str, Any] = {}
    stream, split_used, config_used = source.open_stream(
        QUALIFIED_ID, revision="3", pin_report=report
    )
    rows = list(stream)

    assert report["pinned"] is True
    assert report["source_version"] == 3
    assert report["source_file"] == "data.csv"
    assert report["source_checksum"] == gh._file_sha256(
        Path(tmp_path / "c") / "acme__code-pins" / "v3" / "data.csv"
    )
    assert report["source_url"] == (
        f"https://www.kaggle.com/datasets/{HANDLE}/versions/3"
    )
    assert (split_used, config_used) == ("train", None)
    assert len(rows) == 1


def test_pin_report_stays_false_when_revision_contradicts_the_pin(tmp_path):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A)}
    )
    source = KaggleSource(
        [_pin(version=3, file="data.csv")], cache_dir=str(tmp_path / "c"),
        downloader=hub,
    )
    report: Dict[str, Any] = {}
    with pytest.raises(KaggleSourceError, match="mismatch"):
        source.open_stream(QUALIFIED_ID, revision="999", pin_report=report)
    assert report["pinned"] is False
    # Nothing was downloaded for the foreign revision request.
    assert hub.calls == []


def test_unknown_dataset_id_fails_loud_and_unpinned(tmp_path):
    source = KaggleSource(
        [_pin()], cache_dir=str(tmp_path / "c"), downloader=_FakeHub(tmp_path / "hub")
    )
    report: Dict[str, Any] = {}
    with pytest.raises(KaggleSourceError, match="no pinned kaggle entry"):
        source.open_stream("kaggle:other/dataset", pin_report=report)
    assert report["pinned"] is False


def test_export_gate_blocks_unpinned_provenance_and_accepts_the_pinned_sidecar(
    tmp_path, monkeypatch
):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A, CODE_B)}
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "gate", [_pin(version=3, file="data.csv", license="CC0-1.0")],
        hub, monkeypatch,
    )
    assert summary["datasets_harvested"] == 1

    provenance = _read_sidecar(out_dir, QUALIFIED_ID, "3")
    state_row = db.dataset_row(QUALIFIED_ID, "python")
    # The REAL kaggle sidecar — additive fields included — resolves clean.
    assert (
        gh._validate_staging_provenance(
            provenance, QUALIFIED_ID, "3", state_row, out_dir
        )
        is None
    )
    # Tampered pin evidence is still blocked exactly as for HF.
    unpinned = dict(provenance)
    unpinned["revision_pinned_bulk"] = False
    assert (
        gh._validate_staging_provenance(
            unpinned, QUALIFIED_ID, "3", state_row, out_dir
        )
        == "REVISION_UNPINNED"
    )


# ---------------------------------------------------------------------------
# B3 — provenance: additive fields for kaggle, byte-identical HF sidecars
# ---------------------------------------------------------------------------


def test_kaggle_sidecar_writes_additive_provenance_fields(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A)}
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "prov", [_pin(version=3, file="data.csv", license="CC0-1.0")],
        hub, monkeypatch,
    )
    assert summary["datasets_harvested"] == 1

    provenance = _read_sidecar(out_dir, QUALIFIED_ID, "3")
    cache_file = (
        Path(tmp_path / "cache-prov") / "acme__code-pins" / "v3" / "data.csv"
    )
    assert provenance["provider"] == "kaggle"
    assert provenance["source_version"] == 3
    assert provenance["source_file"] == "data.csv"
    assert provenance["source_checksum"] == gh._file_sha256(cache_file)
    assert provenance["source_url"] == (
        f"https://www.kaggle.com/datasets/{HANDLE}/versions/3"
    )
    assert provenance["declared_license"] == "CC0-1.0"
    # The schema tag is NOT bumped.
    assert provenance["schema"] == gh.PROVENANCE_SCHEMA_VERSION == "provenance.v2"


def test_kaggle_sidecar_records_declared_license_absence(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A)}
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "provnone", [_pin(version=3, file="data.csv")], hub, monkeypatch,
    )
    assert summary["datasets_harvested"] == 1
    provenance = _read_sidecar(out_dir, QUALIFIED_ID, "3")
    # "the declared license or its absence" — the absence is recorded, not
    # omitted, and the row carries the license_warning idiom instead.
    assert "declared_license" in provenance
    assert provenance["declared_license"] is None
    row = db.dataset_row(QUALIFIED_ID, "python")
    assert json.loads(row["schema_json"]).get("license_warning", "").startswith(
        "license information unavailable"
    )


def _hf_fixture_harvest(tmp_path, monkeypatch):
    """The KAGGLE-1 HF fixture shape: discovery/open/license via the HF
    seams, raw ids end to end."""

    class _DS:
        def __init__(self, ds_id, sha, last_modified):
            self.id = ds_id
            self.sha = sha
            self.last_modified = last_modified
            self.gated = False

    class _API:
        def __init__(self, items):
            self.items = items

        def list_datasets(self, search=None, sort=None, limit=None):
            return self.items if sort == "downloads" else []

    ds_id = "hf-org/hf_ds"
    rows = [{"prompt": f"implement {i}", "solution": code} for i, code in
            enumerate((CODE_A, CODE_B))]
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = HarvesterStateDB(str(tmp_path / "hfstate.db"))
    cfg = _cfg(tmp_path, "hf")
    summary = gh.harvest_category(
        "python",
        {"search_query": "q", "modality": "code"},
        cfg,
        _API([_DS(ds_id, "hfsha1", "2026-01-01")]),
        db,
        dataset_loader=lambda ds, split="train", streaming=True: iter(list(rows)),
    )
    out_dir = Path(cfg["output_dir"]) / "python"
    return summary, db, out_dir, ds_id, "hfsha1"


def test_hf_sidecar_has_no_new_keys(tmp_path, monkeypatch):
    summary, db, out_dir, ds_id, sha = _hf_fixture_harvest(tmp_path, monkeypatch)
    assert summary["datasets_harvested"] == 1
    provenance = _read_sidecar(out_dir, ds_id, sha)
    # Byte-identity contract (B3): the HF sidecar's key set is EXACTLY the
    # pre-KAGGLE-2 one — no provider/source_* keys may leak into HF.
    assert set(provenance) == HF_SIDECAR_KEYS_PRE_KAGGLE2
    assert "provider" not in provenance and "source_version" not in provenance
    assert "source_file" not in provenance and "source_checksum" not in provenance
    assert "source_url" not in provenance and "declared_license" not in provenance
    assert provenance["schema"] == "provenance.v2"


# ---------------------------------------------------------------------------
# B4 — provider-qualified identity + the carried provider validation
# ---------------------------------------------------------------------------


def test_hf_and_kaggle_ids_sharing_a_string_do_not_collide(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_C)}
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))

    db = HarvesterStateDB(str(tmp_path / "collide.db"))
    cfg = _cfg(tmp_path, "collide")

    class _DS:
        def __init__(self, ds_id, sha, last_modified):
            self.id = ds_id
            self.sha = sha
            self.last_modified = last_modified
            self.gated = False

    class _API:
        def __init__(self, items):
            self.items = items

        def list_datasets(self, search=None, sort=None, limit=None):
            return self.items if sort == "downloads" else []

    shared = "acme/code-pins"  # the SAME string as the kaggle handle
    hf_rows = [{"prompt": "implement 9", "solution": CODE_D}]
    summary_hf = gh.harvest_category(
        "python",
        {"search_query": "q", "modality": "code"},
        cfg,
        _API([_DS(shared, "hfsha", "2026-01-01")]),
        db,
        dataset_loader=lambda ds, split="train", streaming=True: iter(list(hf_rows)),
    )
    kaggle_source = KaggleSource(
        [_pin(version=3, file="data.csv")],
        cache_dir=str(tmp_path / "cache-collide"),
        downloader=hub,
    )
    summary_kaggle = gh.harvest_category(
        "python",
        {"search_query": "unused", "modality": "code"},
        cfg,
        object(),
        db,
        dataset_loader=lambda *args, **kwargs: iter(()),
        source=kaggle_source,
    )

    assert summary_hf["datasets_harvested"] == 1
    assert summary_kaggle["datasets_harvested"] == 1
    hf_row = db.dataset_row(shared, "python")
    kaggle_row = db.dataset_row(QUALIFIED_ID, "python")
    assert hf_row is not None and hf_row["status"] == "HARVESTED"
    assert kaggle_row is not None and kaggle_row["status"] == "HARVESTED"
    # Distinct state rows, distinct staging stems, distinct sidecars.
    assert gh._staging_stem(shared) != gh._staging_stem(QUALIFIED_ID)
    assert gh._corpus_staging_path(
        Path(cfg["output_dir"]) / "python", shared, "hfsha"
    ).exists()
    assert gh._corpus_staging_path(
        Path(cfg["output_dir"]) / "python", QUALIFIED_ID, "3"
    ).exists()
    records = _materialized_records(Path(cfg["output_dir"]) / "python")
    owners = {rec["source_dataset"] for rec in records}
    assert owners == {shared, QUALIFIED_ID}


def test_qualified_key_rejects_empty_and_colon_provider():
    # The carried KAGGLE-1 item: a malformed provider must fail LOUDLY.
    for bad_provider in ("", ":", "a:b", "hf:", ":x", None, 7, b"kaggle"):
        with pytest.raises(ValueError):
            qualified_dataset_key(bad_provider, "owner/dataset")
    # HF passthrough is byte-identical (the data-integrity invariant).
    assert qualified_dataset_key("huggingface", "microsoft/wiki_text") == (
        "microsoft/wiki_text"
    )
    assert qualified_dataset_key("huggingface", "weird:literal") == "weird:literal"
    # Valid non-HF providers keep the namespaced form.
    assert qualified_dataset_key("kaggle", "owner/dataset") == "kaggle:owner/dataset"


# ---------------------------------------------------------------------------
# B5 — optional dependency: absent kagglehub is a statused per-dataset
# failure, never a crash
# ---------------------------------------------------------------------------


def test_missing_kagglehub_raises_clear_error_and_pipeline_statuses_it(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(gh, "_kagglehub_module", lambda: None)
    source = KaggleSource(
        [_pin()], cache_dir=str(tmp_path / "c"), downloader=None
    )
    report: Dict[str, Any] = {}
    with pytest.raises(KaggleSourceError) as excinfo:
        source.open_stream(QUALIFIED_ID, revision="3", pin_report=report)
    assert "kagglehub" in str(excinfo.value)
    assert report["pinned"] is False

    # The pipeline turns that into the existing LOAD_ERROR family.
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    db = HarvesterStateDB(str(tmp_path / "nodep.db"))
    cfg = _cfg(tmp_path, "nodep")
    summary = gh.harvest_category(
        "python",
        {"search_query": "unused", "modality": "code"},
        cfg,
        object(),
        db,
        dataset_loader=lambda *args, **kwargs: iter(()),
        source=KaggleSource(
            [_pin()], cache_dir=str(tmp_path / "cache-nodep"), downloader=None
        ),
    )
    assert summary["datasets_harvested"] == 0
    row = db.dataset_row(QUALIFIED_ID, "python")
    assert row["status"] == "LOAD_ERROR"
    detail = json.loads(row["schema_json"])["error_detail"]
    assert "kagglehub" in detail and len(detail) <= 500


def test_module_imports_and_kaggle_source_fails_clearly_without_kagglehub(
    tmp_path,
):
    """Subprocess proof (B5): with every kaggle* import blocked at
    sys.meta_path, the module imports, the source constructs, and the
    missing dependency surfaces as the clear KaggleSourceError."""
    script = tmp_path / "no_kagglehub_check.py"
    script.write_text(
        textwrap.dedent(
            f"""
            import sys

            class _Block:
                def find_spec(self, fullname, path=None, target=None):
                    top = fullname.split(".")[0]
                    if top.startswith("kaggle"):
                        raise ImportError("kaggle blocked (KAGGLE-2 test)")
                    return None

            sys.meta_path.insert(0, _Block())

            try:
                import kagglehub  # noqa: F401
            except ImportError:
                pass
            else:
                raise AssertionError("kagglehub was importable; blocker failed")

            sys.path.insert(0, {str(REPO_ROOT)!r})
            import gemma_dataset_harvester as gh

            assert gh.KaggleSource([]).provider == "kaggle"
            source = gh.KaggleSource(
                [{{"dataset": "acme/ds", "version": 1, "file": "x.csv"}}],
                cache_dir={str(tmp_path)!r},
            )
            report = {{}}
            try:
                source.open_stream("kaggle:acme/ds", revision="1", pin_report=report)
            except gh.KaggleSourceError as exc:
                assert "kagglehub" in str(exc)
            else:
                raise AssertionError("missing dependency did not fail loudly")
            assert report["pinned"] is False
            assert gh.qualified_dataset_key("kaggle", "o/d") == "kaggle:o/d"
            print("NO-KAGGLEHUB-OK")
            """
        ),
        encoding="utf-8",
        newline="\n",
    )
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    proc = subprocess.run(
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "NO-KAGGLEHUB-OK" in proc.stdout


# ---------------------------------------------------------------------------
# B6 — failures surfaced: existing statuses + schema_json signals, backoff
# ---------------------------------------------------------------------------


def test_auth_failure_maps_to_load_error_with_backoff(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub",
        errors={(HANDLE, 3, "data.csv"): RuntimeError(
            "401 Unauthorized: bad Kaggle credentials"
        )},
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "auth", [_pin(version=3, file="data.csv")], hub, monkeypatch,
    )
    assert summary["datasets_harvested"] == 0
    row = db.dataset_row(QUALIFIED_ID, "python")
    assert row["status"] == "LOAD_ERROR"  # the transient family — no 12th status
    assert "401" in json.loads(row["schema_json"])["error_detail"]
    assert row["attempts"] == 1
    assert row["next_eligible_at"] is not None  # the R-5 backoff matrix applies


def test_not_found_failure_maps_to_load_error(tmp_path, monkeypatch):
    hub = _FakeHub(tmp_path / "hub")  # serves nothing: every pin 404s
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "notfound", [_pin(version=3, file="missing.csv")], hub,
        monkeypatch,
    )
    row = db.dataset_row(QUALIFIED_ID, "python")
    assert summary["datasets_harvested"] == 0
    assert row["status"] == "LOAD_ERROR"
    assert "404" in json.loads(row["schema_json"])["error_detail"]


def test_format_failure_isolated_to_its_dataset(tmp_path, monkeypatch):
    # Two pins: the first serves a corrupt JSONL, the second a healthy CSV.
    # The category must continue — the corrupt one load-errors alone.
    bad_handle = "acme/broken-pins"
    bad_id = f"kaggle:{bad_handle}"
    hub = _FakeHub(
        tmp_path / "hub",
        files={
            (bad_handle, 1, "rows.jsonl"): '{"prompt": "p", "solution": "x"}\nNOT JSON{\n',
            (HANDLE, 3, "data.csv"): _csv_bytes(CODE_A),
        },
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "format",
        [
            _pin(dataset=bad_handle, version=1, file="rows.jsonl"),
            _pin(version=3, file="data.csv"),
        ],
        hub, monkeypatch,
    )
    assert db.dataset_row(bad_id, "python")["status"] == "LOAD_ERROR"
    assert db.dataset_row(QUALIFIED_ID, "python")["status"] == "HARVESTED"
    assert summary["datasets_harvested"] == 1


def test_decode_failure_isolated_to_its_dataset(tmp_path, monkeypatch):
    # A CSV whose tail is invalid UTF-8: the decode failure (inside the
    # EXPECTED_STREAM_ERROR_TYPES families) is isolated to THIS dataset —
    # LOAD_ERROR with a bounded error_detail — while the healthy pinned
    # dataset beside it still harvests (B6: per-dataset isolation, no
    # category abort, no 12th status).
    good_handle = "acme/good-pins"
    good_id = f"kaggle:{good_handle}"
    corrupt_csv = (
        _csv_bytes(CODE_A, CODE_B, CODE_C, CODE_D).encode("utf-8")
        + b"\n\xff\xfe broken tail"
    )
    hub = _FakeHub(
        tmp_path / "hub",
        files={
            (HANDLE, 3, "broken.csv"): corrupt_csv,
            (good_handle, 1, "data.csv"): _csv_bytes(CODE_A),
        },
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "scan",
        [
            _pin(version=3, file="broken.csv"),
            _pin(dataset=good_handle, version=1, file="data.csv"),
        ],
        hub, monkeypatch,
    )
    broken_row = db.dataset_row(QUALIFIED_ID, "python")
    assert broken_row["status"] == "LOAD_ERROR"
    payload = json.loads(broken_row["schema_json"])
    assert "utf-8" in payload["error_detail"]
    assert db.dataset_row(good_id, "python")["status"] == "HARVESTED"
    assert summary["datasets_harvested"] == 1


def test_unsupported_file_format_maps_to_load_error(tmp_path, monkeypatch):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "archive.zip"): b"PK\x03\x04"}
    )
    summary, db, out_dir = _run_kaggle_harvest(
        tmp_path, "fmt", [_pin(version=3, file="archive.zip")], hub, monkeypatch,
    )
    row = db.dataset_row(QUALIFIED_ID, "python")
    assert row["status"] == "LOAD_ERROR"
    assert "unsupported" in json.loads(row["schema_json"])["error_detail"]


def test_parquet_without_pyarrow_is_a_loud_dataset_failure(tmp_path, monkeypatch):
    class _BlockPyArrow:
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0] == "pyarrow":
                raise ImportError("pyarrow blocked (KAGGLE-2 test)")
            return None

    monkeypatch.setattr(sys, "meta_path", [_BlockPyArrow(), *sys.meta_path])
    monkeypatch.delitem(sys.modules, "pyarrow", raising=False)
    monkeypatch.delitem(sys.modules, "pyarrow.parquet", raising=False)

    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "rows.parquet"): b"not-really-parquet"}
    )
    source = KaggleSource(
        [_pin(version=3, file="rows.parquet")],
        cache_dir=str(tmp_path / "c"),
        downloader=hub,
    )
    stream, _, _ = source.open_stream(QUALIFIED_ID, revision="3")
    with pytest.raises(KaggleSourceError, match="pyarrow"):
        list(stream)


# ---------------------------------------------------------------------------
# B7 — the bounded, version-and-file-keyed cache
# ---------------------------------------------------------------------------


def test_cache_hit_is_idempotent_and_skips_the_downloader(tmp_path):
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 3, "data.csv"): _csv_bytes(CODE_A)}
    )
    cache_dir = str(tmp_path / "cache")
    source = KaggleSource([_pin(version=3, file="data.csv")],
                          cache_dir=cache_dir, downloader=hub)

    first = source._ensure_pinned_file(
        dict(_pin(version=3, file="data.csv"))
    )
    second = source._ensure_pinned_file(
        dict(_pin(version=3, file="data.csv"))
    )
    assert first == second
    assert first == Path(cache_dir) / "acme__code-pins" / "v3" / "data.csv"
    assert hub.calls == [(f"{HANDLE}/versions/3", "data.csv")]

    # A SECOND instance over the SAME cache dir reuses the file (the cache
    # is on-disk state, not instance state).
    again = KaggleSource([_pin(version=3, file="data.csv")],
                         cache_dir=cache_dir, downloader=hub)
    third = again._ensure_pinned_file(dict(_pin(version=3, file="data.csv")))
    assert third == first
    assert len(hub.calls) == 1


def test_newer_version_never_reuses_the_older_file(tmp_path, monkeypatch):
    files_v3 = _csv_bytes(CODE_A)
    files_v4 = _csv_bytes(CODE_B, CODE_C)
    hub = _FakeHub(
        tmp_path / "hub",
        files={(HANDLE, 3, "data.csv"): files_v3, (HANDLE, 4, "data.csv"): files_v4},
    )
    # Harvest v3, then re-pin to v4 in a fresh run over the SAME db/out/cache.
    summary3, db, out_dir = _run_kaggle_harvest(
        tmp_path, "bump", [_pin(version=3, file="data.csv", license="mit")],
        hub, monkeypatch,
    )
    assert summary3["datasets_harvested"] == 1
    v3_path = Path(tmp_path / "cache-bump") / "acme__code-pins" / "v3" / "data.csv"
    assert v3_path.read_text(encoding="utf-8") == files_v3

    # Same version again: skipped entirely (HARVESTED is terminal), the
    # downloader is not called again.
    summary_again, db, out_dir = _run_kaggle_harvest(
        tmp_path, "bump", [_pin(version=3, file="data.csv", license="mit")],
        hub, monkeypatch,
    )
    assert summary_again["datasets_harvested"] == 0
    assert summary_again["datasets_skipped"] == 1
    assert len(hub.calls) == 1

    # Pin the NEWER version: a fresh download (no v3 reuse), a new cache
    # entry, a new staging revision — and the old v3 cache file untouched.
    summary4, db, out_dir = _run_kaggle_harvest(
        tmp_path, "bump", [_pin(version=4, file="data.csv", license="mit")],
        hub, monkeypatch,
    )
    assert summary4["datasets_harvested"] == 1
    assert (f"{HANDLE}/versions/4", "data.csv") in hub.calls
    v4_path = Path(tmp_path / "cache-bump") / "acme__code-pins" / "v4" / "data.csv"
    assert v4_path.read_text(encoding="utf-8") == files_v4
    assert v3_path.read_text(encoding="utf-8") == files_v3

    row = db.dataset_row(QUALIFIED_ID, "python")
    assert row["sha"] == "4" and row["status"] == "HARVESTED"
    assert gh._corpus_staging_path(out_dir, QUALIFIED_ID, "4").exists()
    # The R-2 purge removed the superseded v3 staging.
    assert not gh._corpus_staging_path(out_dir, QUALIFIED_ID, "3").exists()
    records = _materialized_records(out_dir)
    assert sorted(rec["full_code"] for rec in records) == [CODE_C, CODE_B]


# ---------------------------------------------------------------------------
# B8 — no regression: config validation, shipped yaml, HF default
# ---------------------------------------------------------------------------


def test_shipped_categories_yaml_still_validates():
    cfg = gh.yaml.safe_load(
        (REPO_ROOT / "categories.yaml").read_text(encoding="utf-8")
    )
    assert gh.validate_config(cfg) == cfg
    # The shipped yaml's category key surface is untouched by KAGGLE-2.
    for entry in cfg["categories"].values():
        assert set(entry) == set(gh.CONFIG_CATEGORY_KEYS)


def test_provider_selection_defaults_to_hf_without_pins():
    assert gh._category_dataset_source("python", None) is None
    assert gh._category_dataset_source("python", {}) is None
    assert gh._category_dataset_source("python", {"physics": [_pin()]}) is None
    source = gh._category_dataset_source("python", {"python": [_pin()]})
    assert isinstance(source, KaggleSource)
    assert source.provider == "kaggle"


def test_validate_kaggle_config_accepts_the_documented_shape():
    cfg = {
        "kaggle_datasets": {
            "python": [
                {"dataset": "acme/ds", "version": 3, "file": "data/train.csv",
                 "license": "CC0-1.0"},
                {"dataset": "acme/other", "version": 1, "file": "rows.jsonl",
                 "license": None},
            ]
        }
    }
    validated = gh.validate_kaggle_config(cfg)
    assert validated == {
        "python": [
            {"dataset": "acme/ds", "version": 3, "file": "data/train.csv",
             "license": "CC0-1.0"},
            {"dataset": "acme/other", "version": 1, "file": "rows.jsonl",
             "license": None},
        ]
    }
    # license is optional (absent == None).
    minimal = gh.validate_kaggle_config(
        {"kaggle_datasets": {"python": [_pin()]}}
    )
    assert minimal["python"][0]["license"] is None


@pytest.mark.parametrize(
    "raw,fragment",
    [
        ({"kaggle_datasets": {}}, "must be a non-empty mapping"),
        ({"kaggle_datasets": {"python": []}}, "must be a non-empty list"),
        ({"kaggle_datasets": {"python": "x"}}, "must be a non-empty list"),
        ({"kaggle_datasets": {"": [_pin()]}}, "non-empty string"),
        (
            {"kaggle_datasets": {"python": [_pin()]}, "harvester": {}},
            "unknown kaggle-config top-level",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "nodlash", "version": 1,
                                             "file": "a.csv"}]}},
            "owner/dataset",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b/c", "version": 1,
                                             "file": "a.csv"}]}},
            "owner/dataset",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a b/c", "version": 1,
                                             "file": "a.csv"}]}},
            "owner/dataset",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 0,
                                             "file": "a.csv"}]}},
            "positive integer",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": True,
                                             "file": "a.csv"}]}},
            "positive integer",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": "3",
                                             "file": "a.csv"}]}},
            "positive integer",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1}]}},
            "'file'",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "../escape.csv"}]}},
            "'file'",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "/abs.csv"}]}},
            "'file'",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "C:\\\\evil.csv"}]}},
            "'file'",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "a\\\\b.csv"}]}},
            "'file'",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "a//b.csv"}]}},
            "'file'",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "a.csv",
                                             "license": "   "}]}},
            "'license'",
        ),
        (
            {"kaggle_datasets": {"python": [_pin(), _pin()]}},
            "duplicates an earlier pinned entry",
        ),
        (
            {"kaggle_datasets": {"python": [{"dataset": "a/b", "version": 1,
                                             "file": "a.csv", "typo": 1}]}},
            "unknown key(s)",
        ),
    ],
)
def test_validate_kaggle_config_rejects_bad_surface_with_bounded_paths(
    raw, fragment
):
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_kaggle_config(raw)
    message = str(excinfo.value)
    assert fragment in message
    assert "kaggle_datasets" in message  # exact key paths, every error
    assert len(message) < 4000  # bounded, the validate_config discipline


def test_validate_kaggle_config_caps_pathological_input():
    entries = [
        {"dataset": f"o{n}/d", "version": 0, "file": "a.csv"} for n in range(80)
    ]
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_kaggle_config({"kaggle_datasets": {"python": entries}})
    message = str(excinfo.value)
    assert "more violations suppressed" in message
    assert len(message) < 12000
