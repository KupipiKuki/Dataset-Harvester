"""KAGGLE-3 tests — cross-provider duplicate attribution (attribution only).

Every test here is OFFLINE: the HF side uses the r4-style API/loader
doubles, the Kaggle side uses the real ``KaggleSource`` with an injected
fake downloader (the KAGGLE-2 fixture style); no kagglehub import, no
network, no credentials.

What is pinned:

D1  No behaviour change: the guarded counters keep their exact values and
    the corpus files keep their exact bytes on every fixture here — the
    attribution counters only ADD keys/fields. (The cross-tree byte
    comparison against ef1dfbc lives in the coder report; these tests pin
    the same invariants in-suite.)
D2  Duplicate rows are attributed to the OWNER's provider, never the
    reader's: Kaggle mirrors of HF content count under "huggingface" and
    HF readers of Kaggle-owned content count under "kaggle" — via the
    category-presence skip and the same-scan repeat, the only two true
    skip branches. The global-claim (cross-category) hit is NOT counted:
    that row IS staged, so `duplicate_sources` stays a skip count and
    sum(duplicate_sources) == duplicates_skipped always.
D3  Per-dataset attribution: a zero-yield Kaggle mirror records its
    ``duplicate_of_provider`` tally; a fully unique Kaggle dataset records
    the explicit zero ({} on the payload, no manifest key).
D4  Split integrity: a cross-provider duplicate never enters the corpus
    twice and never crosses train/eval — the content_index split ownership
    still wins (a Kaggle row duplicating an HF TRAIN row is staged as
    train / skipped entirely even when the current holdout ratio would
    make it eval, and vice versa).
D5  ``provider_of_dataset_id``: raw hub ids and "unknown" -> "huggingface";
    "kaggle:"-prefixed ids -> "kaggle"; a colon string that names no
    qualified provider ("weird:literal", "a:b:c") is the HF identity by
    the documented rule; the parse follows the qualified-key namespace
    table (no second hard-coded prefix list).
"""

import csv
import io
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import (
    HF_PROVIDER,
    KAGGLE_PROVIDER,
    HarvesterStateDB,
    KaggleSource,
    harvest_category,
    provider_of_dataset_id,
    qualified_dataset_key,
)

QA_MAP: Dict[str, Any] = {
    "accept": True,
    "reason": "instruction/code pairs",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}

# No trailing newline: normalize_row strips targets, so these must equal
# the exact full_code that reaches the content ledgers.
CODE_A = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
CODE_B = 'def sub(a: int, b: int) -> int:\n    """Sub."""\n    return a - b'
CODE_C = 'def mul(a: int, b: int) -> int:\n    """Mul."""\n    return a * b'
CODE_D = 'def div(a: int, b: int) -> int:\n    """Div."""\n    return a // b'
CODE_X = 'def uniq(x: int) -> int:\n    """Unique."""\n    return x * 2'


# ---------------------------------------------------------------------------
# HF-side fixture machinery (r4/r9 style — the default source path)
# ---------------------------------------------------------------------------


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


def _rows(*codes: str) -> List[Dict[str, Any]]:
    return [{"prompt": f"implement {i}", "solution": code} for i, code in enumerate(codes)]


def _cfg(tmp_path: Path, tag: str, ratio: float = 0.25) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": ratio,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"state-{tag}.db"),
        "license_allowlist": ["cc0-*", "mit"],
        "license_missing_policy": "allow",
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _run_hf(
    monkeypatch: pytest.MonkeyPatch,
    cfg: Dict[str, Any],
    db: HarvesterStateDB,
    category: str,
    streams: Dict[str, List[Dict[str, Any]]],
    items: Optional[List[_DS]] = None,
) -> Dict[str, Any]:
    """One HF-path harvest over a {dataset_id: rows} mock catalog."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    if items is None:
        items = [_DS(ds_id, "sha1", "2026-01-01") for ds_id in streams]
    api = _API(items)

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    return harvest_category(
        category,
        {"search_query": "q", "modality": "code"},
        cfg,
        api,
        db,
        dataset_loader=loader,
    )


# ---------------------------------------------------------------------------
# Kaggle-side fixture machinery (KAGGLE-2 style — real KaggleSource, fake
# downloader, no kagglehub import, no network, no credentials)
# ---------------------------------------------------------------------------

HANDLE = "acme/mirror"
KAGGLE_QUALIFIED = f"kaggle:{HANDLE}"


def _csv_bytes(*codes: str) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["prompt", "solution"])
    for index, code in enumerate(codes):
        writer.writerow([f"implement {index}", code])
    return buffer.getvalue()


class _FakeHub:
    """Fake kagglehub.dataset_download double: serves a fixed file map,
    records every call. No network, no credentials."""

    def __init__(
        self,
        root: Path,
        files: Optional[Dict[Tuple[str, int, str], Union[str, bytes]]] = None,
    ):
        self.root = Path(root)
        self.files = dict(files or {})
        self.calls: List[Tuple[str, str]] = []

    def __call__(self, versioned_handle: str, file_path: str) -> Path:
        self.calls.append((versioned_handle, file_path))
        owner, slug, _, version = versioned_handle.split("/")
        handle = f"{owner}/{slug}"
        key = (handle, int(version), file_path)
        if key not in self.files:
            raise RuntimeError(f"404 Client Error: dataset {handle!r} version {version} not found")
        target = self.root / f"{owner}__{slug}" / f"v{version}" / file_path
        target.parent.mkdir(parents=True, exist_ok=True)
        content = self.files[key]
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="")
        return target


def _pin(version: int = 1, file: str = "data.csv", dataset: str = HANDLE, **overrides: Any) -> Dict[str, Any]:
    entry: Dict[str, Any] = {"dataset": dataset, "version": version, "file": file, "license": "CC0-1.0"}
    entry.update(overrides)
    return entry


def _run_kaggle(
    monkeypatch: pytest.MonkeyPatch,
    cfg: Dict[str, Any],
    db: HarvesterStateDB,
    tmp_path: Path,
    tag: str,
    category: str,
    hub: _FakeHub,
    pins: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """One pinned-Kaggle harvest through the real KaggleSource."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    source = KaggleSource(pins, cache_dir=str(tmp_path / f"cache-{tag}"), downloader=hub)
    return harvest_category(
        category,
        {"search_query": "unused-by-the-kaggle-source", "modality": "code"},
        cfg,
        object(),  # api sentinel: a wrongly-routed HF discovery path explodes
        db,
        dataset_loader=lambda *args, **kwargs: iter(()),
        source=source,
    )


def _materialized(out_dir: Path) -> List[Dict[str, Any]]:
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


def _payload(db: HarvesterStateDB, ds_id: str, category: str) -> Dict[str, Any]:
    row = db.dataset_row(ds_id, category)
    assert row is not None
    return json.loads(row["schema_json"] or "{}")


def _content_claims(db: HarvesterStateDB, sha_hex: str) -> List[Dict[str, Any]]:
    import hashlib

    return [
        dict(zip(("content_sha256", "split", "first_source_dataset", "first_category"), row))
        for row in db.conn.execute(
            "SELECT content_sha256, split, first_source_dataset, first_category"
            " FROM content_index WHERE content_sha256 = ?",
            (hashlib.sha256(sha_hex.encode("utf-8")).hexdigest(),),
        ).fetchall()
    ]


def _empty_sources() -> Dict[str, int]:
    return {"huggingface": 0, "kaggle": 0}


# ---------------------------------------------------------------------------
# D5 — provider_of_dataset_id
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dataset_id", "expected"),
    [
        ("kaggle:acme/mirror", "kaggle"),  # the minted qualified form
        ("kaggle:owner/ds/versions/3", "kaggle"),  # first ':' wins
        ("kaggle:", "kaggle"),  # provider prefix with empty payload
        ("org/hub-ds", "huggingface"),  # raw hub id
        ("unknown", "huggingface"),  # the legacy sentinel
        ("weird:literal", "huggingface"),  # colon, no qualified provider
        ("a:b:c", "huggingface"),  # multi-colon, unknown prefix
        ("huggingface:x", "huggingface"),  # HF never mints a prefixed form
        ("KAGGLE:acme/mirror", "huggingface"),  # exact membership, not case-folded
        ("kagglex:acme", "huggingface"),  # prefix must match to the ':'
        ("", "huggingface"),
        (":", "huggingface"),  # empty prefix is no provider
        (":org/ds", "huggingface"),
    ],
)
def test_provider_of_dataset_id_rules(dataset_id: str, expected: str):
    assert provider_of_dataset_id(dataset_id) == expected


def test_provider_of_dataset_id_round_trips_through_qualified_dataset_key():
    assert (
        provider_of_dataset_id(qualified_dataset_key(KAGGLE_PROVIDER, HANDLE)) == "kaggle"
    )
    # HF passthrough: the raw id is its own key and parses as HF.
    assert qualified_dataset_key(HF_PROVIDER, "org/ds") == "org/ds"
    assert provider_of_dataset_id(qualified_dataset_key(HF_PROVIDER, "org/ds")) == "huggingface"


def test_provider_parse_follows_the_qualified_key_table(monkeypatch: pytest.MonkeyPatch):
    """No second prefix list: the parse reads QUALIFIED_KEY_PROVIDERS, so a
    provider added to the qualified-key scheme is parsed automatically."""
    assert gh.QUALIFIED_KEY_PROVIDERS == frozenset({KAGGLE_PROVIDER})
    assert provider_of_dataset_id("zenodo:1234") == "huggingface"
    monkeypatch.setattr(
        gh, "QUALIFIED_KEY_PROVIDERS", frozenset({KAGGLE_PROVIDER, "zenodo"})
    )
    assert provider_of_dataset_id("zenodo:1234") == "zenodo"
    assert provider_of_dataset_id("kaggle:acme/mirror") == "kaggle"  # unchanged


def test_provider_of_dataset_id_stays_bounded_for_hostile_ids():
    """Total function: every stored-source_dataset-shaped string maps into
    the bounded {HF} | QUALIFIED_KEY_PROVIDERS output set without raising."""
    hostile = ["", ":", "::", "unknown", "weird:literal", "kaggle", " ", "a" * 500, "\n:x"]
    for value in hostile:
        result = provider_of_dataset_id(value)
        assert result in {HF_PROVIDER} | gh.QUALIFIED_KEY_PROVIDERS


# ---------------------------------------------------------------------------
# D2 — attribution to the OWNER's provider, both directions
# ---------------------------------------------------------------------------


def test_kaggle_mirror_of_hf_content_attributes_to_huggingface_owner(tmp_path, monkeypatch):
    """A Kaggle dataset whose rows duplicate HF-owned content: the skipped
    rows are attributed to "huggingface" (the OWNER), never the reader."""
    cfg = _cfg(tmp_path, "mir")
    db = _db(tmp_path, "mir")

    hf_summary = _run_hf(
        monkeypatch, cfg, db, "python", {"org/first": _rows(CODE_A, CODE_B)}
    )
    assert hf_summary["train_rows"] + hf_summary["eval_rows"] == 2
    assert hf_summary["duplicate_sources"] == _empty_sources()

    hub = _FakeHub(tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A, CODE_B)})
    k_summary = _run_kaggle(
        monkeypatch, cfg, db, tmp_path, "mir", "python", hub, [_pin(version=1)]
    )

    assert k_summary["duplicates_skipped"] == 2  # semantics unchanged
    assert k_summary["cross_category_duplicates"] == 0
    assert k_summary["datasets_dup_only"] == 1
    assert k_summary["duplicate_sources"] == {"huggingface": 2, "kaggle": 0}
    # The mirror entered the corpus zero times.
    out_dir = Path(cfg["output_dir"]) / "python"
    assert [rec["full_code"] for rec in _materialized(out_dir)].count(CODE_A) == 1
    assert len(_content_claims(db, CODE_A)) == 1
    db.close()


def test_hf_reader_of_kaggle_owned_content_attributes_to_kaggle_owner(tmp_path, monkeypatch):
    """The sharp direction: the READER is HF, the OWNER is Kaggle — the
    attribution must say "kaggle" (owner), not "huggingface" (reader)."""
    cfg = _cfg(tmp_path, "rev")
    db = _db(tmp_path, "rev")

    hub = _FakeHub(tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A)})
    k_summary = _run_kaggle(
        monkeypatch, cfg, db, tmp_path, "rev", "python", hub, [_pin(version=1)]
    )
    assert k_summary["train_rows"] + k_summary["eval_rows"] == 1

    hf_summary = _run_hf(
        monkeypatch, cfg, db, "python", {"org/second": _rows(CODE_A)}
    )
    assert hf_summary["duplicates_skipped"] == 1
    assert hf_summary["duplicate_sources"] == {"huggingface": 0, "kaggle": 1}
    assert hf_summary["datasets_dup_only"] == 1
    # Exactly one corpus copy, owned by the Kaggle first writer.
    out_dir = Path(cfg["output_dir"]) / "python"
    assert [rec["full_code"] for rec in _materialized(out_dir)].count(CODE_A) == 1
    claims = _content_claims(db, CODE_A)
    assert len(claims) == 1
    assert claims[0]["first_source_dataset"] == KAGGLE_QUALIFIED
    db.close()


def test_cross_category_claim_hit_attributes_to_owner_kaggle_reads_hf(tmp_path, monkeypatch):
    """Cross-category global-claim hit (gh:7608 site): the Kaggle reader's
    row is staged under the OWNER's split (unchanged). The claim branch is
    NOT attributed to duplicate_sources — the row enters the corpus, so
    counting it would break the skip-only invariant; the staged row's
    owner still shows in cross_category_duplicates."""
    cfg_owner = _cfg(tmp_path, "xc", ratio=0.0)
    cfg_reader = _cfg(tmp_path, "xc", ratio=1.0)  # fresh draw would be eval
    # NOTE: one output_dir + one state DB for both runs — the R-2 layout
    # contract (the presence ledger is derived from the category's staging
    # dir, so a second output dir would rebuild it empty).
    db = _db(tmp_path, "xc")

    hf_summary = _run_hf(monkeypatch, cfg_owner, db, "python", {"org/first": _rows(CODE_A)})
    assert hf_summary["duplicate_sources"] == _empty_sources()
    claims = _content_claims(db, CODE_A)
    assert claims[0]["split"] == "train"  # owner claimed it TRAIN (ratio 0.0)

    hub = _FakeHub(tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A)})
    k_summary = _run_kaggle(
        monkeypatch, cfg_reader, db, tmp_path, "xc", "physics", hub, [_pin(version=1)]
    )

    assert k_summary["cross_category_duplicates"] == 1  # semantics unchanged
    assert k_summary["train_rows"] == 1 and k_summary["eval_rows"] == 0
    # The claim branch stages the row (train_rows == 1 above), so it is a
    # corpus row, not a skip: NOT in duplicate_sources.
    assert k_summary["duplicates_skipped"] == 0
    assert k_summary["duplicate_sources"] == _empty_sources()
    # D4: the row landed on the owner's TRAIN side, never eval, once.
    reader_out = Path(cfg_reader["output_dir"]) / "physics"
    assert [rec["full_code"] for rec in _materialized(reader_out)] == [CODE_A]
    # ...and it sits on the TRAIN side: eval.jsonl contributes nothing, so
    # the materialized copy came from train.jsonl.
    assert (reader_out / "train.jsonl").is_file()
    assert not (reader_out / "eval.jsonl").exists() or not (
        reader_out / "eval.jsonl"
    ).read_text(encoding="utf-8").strip()
    assert len(_content_claims(db, CODE_A)) == 1
    assert _content_claims(db, CODE_A)[0]["first_source_dataset"] == "org/first"
    db.close()


def test_cross_category_claim_hit_attributes_to_owner_hf_reads_kaggle(tmp_path, monkeypatch):
    """Vice versa: HF reader duplicating Kaggle-owned content inherits the
    Kaggle owner's TRAIN split. The claim branch stages the row, so it is
    not counted in duplicate_sources (skip-only invariant)."""
    cfg_owner = _cfg(tmp_path, "xk", ratio=0.0)
    cfg_reader = _cfg(tmp_path, "xk", ratio=1.0)
    # One output_dir + one state DB for both runs (R-2 layout contract).
    db = _db(tmp_path, "xk")

    hub = _FakeHub(tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A)})
    k_summary = _run_kaggle(
        monkeypatch, cfg_owner, db, tmp_path, "xk", "python", hub, [_pin(version=1)]
    )
    assert k_summary["duplicate_sources"] == _empty_sources()
    assert _content_claims(db, CODE_A)[0]["first_source_dataset"] == KAGGLE_QUALIFIED

    hf_summary = _run_hf(
        monkeypatch, cfg_reader, db, "physics", {"org/second": _rows(CODE_A)}
    )
    assert hf_summary["cross_category_duplicates"] == 1
    # Staged row (train/eval below prove it entered the corpus), not a
    # skip: NOT in duplicate_sources.
    assert hf_summary["train_rows"] == 1 and hf_summary["eval_rows"] == 0
    assert hf_summary["duplicates_skipped"] == 0
    assert hf_summary["duplicate_sources"] == _empty_sources()
    reader_out = Path(cfg_reader["output_dir"]) / "physics"
    assert [rec["full_code"] for rec in _materialized(reader_out)] == [CODE_A]
    assert (reader_out / "train.jsonl").exists()
    assert not (reader_out / "eval.jsonl").exists() or not (
        reader_out / "eval.jsonl"
    ).read_text(encoding="utf-8").strip()
    db.close()


def test_same_scan_repeat_attributes_to_the_reader_itself(tmp_path, monkeypatch):
    """A Kaggle dataset repeating its OWN row: the skipped repeat is owned
    by the reader itself, so it attributes to "kaggle" — and it is not a
    foreign-owner duplicate, so the per-dataset tally stays empty."""
    cfg = _cfg(tmp_path, "self")
    db = _db(tmp_path, "self")
    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A, CODE_A)}
    )
    summary = _run_kaggle(
        monkeypatch, cfg, db, tmp_path, "self", "python", hub, [_pin(version=1)]
    )
    assert summary["duplicates_skipped"] == 1
    assert summary["duplicate_sources"] == {"huggingface": 0, "kaggle": 1}
    payload = _payload(db, KAGGLE_QUALIFIED, "python")
    assert payload["duplicate_of_provider"] == {}
    assert len(_materialized(Path(cfg["output_dir"]) / "python")) == 1
    db.close()


def test_self_presence_rewrite_attributes_to_itself_and_keeps_the_rewrite(tmp_path, monkeypatch):
    """KAGGLE-3 touches the presence branch but not the C-2 rewrite: a
    version bump whose content is unchanged re-stages the record under the
    new version (the rewrite), skips the write, and attributes the skip to
    the reader itself."""
    cfg = _cfg(tmp_path, "rewrite")
    db = _db(tmp_path, "rewrite")
    hub = _FakeHub(
        tmp_path / "hub",
        files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A), (HANDLE, 2, "data.csv"): _csv_bytes(CODE_A)},
    )
    summary1 = _run_kaggle(
        monkeypatch, cfg, db, tmp_path, "rewrite", "python", hub, [_pin(version=1)]
    )
    assert summary1["duplicate_sources"] == _empty_sources()

    summary2 = _run_kaggle(
        monkeypatch, cfg, db, tmp_path, "rewrite", "python", hub, [_pin(version=2)]
    )
    assert summary2["duplicates_skipped"] == 1
    assert summary2["duplicate_sources"] == {"huggingface": 0, "kaggle": 1}
    # The rewrite survived: the v2 staging holds the record.
    row = db.dataset_row(KAGGLE_QUALIFIED, "python")
    assert row is not None and row["status"] == "HARVESTED" and row["records_saved"] == 1
    assert row["sha"] == "2"
    db.close()


def test_duplicate_sources_equals_duplicates_skipped_with_claim_branch_firing(tmp_path, monkeypatch):
    """The invariant the counter exists for: duplicate_sources counts only
    rows that did NOT enter the corpus, so
    sum(duplicate_sources) == duplicates_skipped holds even when the
    global-claim branch fires. Fixture: a Kaggle reader in a fresh
    category pulls two cross-category HF-owned rows (claim hits -> STAGED
    into this category, never counted) plus a same-scan repeat of the
    first row (a true skip, counted under the reader's own provider)."""
    cfg_owner = _cfg(tmp_path, "inv", ratio=0.0)
    cfg_reader = _cfg(tmp_path, "inv", ratio=1.0)  # a fresh claim would be eval
    # One output_dir + one state DB for both runs (R-2 layout contract).
    db = _db(tmp_path, "inv")

    hf_summary = _run_hf(
        monkeypatch, cfg_owner, db, "python", {"org/first": _rows(CODE_A, CODE_B)}
    )
    assert hf_summary["train_rows"] + hf_summary["eval_rows"] == 2

    hub = _FakeHub(
        tmp_path / "hub",
        files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A, CODE_A, CODE_B)},
    )
    summary = _run_kaggle(
        monkeypatch, cfg_reader, db, tmp_path, "inv", "physics", hub, [_pin(version=1)]
    )

    # Both claim hits staged (split ownership: the owner claimed TRAIN at
    # ratio 0.0, which beats the reader's ratio 1.0); the repeat skipped.
    assert summary["cross_category_duplicates"] == 2
    assert summary["train_rows"] == 2 and summary["eval_rows"] == 0
    assert summary["duplicates_skipped"] == 1
    # The skip-only invariant: exactly the true skips are attributed.
    assert summary["duplicate_sources"] == {"huggingface": 0, "kaggle": 1}
    assert sum(summary["duplicate_sources"].values()) == summary["duplicates_skipped"]
    # The claim-hit rows DID enter the corpus — and none is counted.
    out_dir = Path(cfg_reader["output_dir"]) / "physics"
    codes = [rec["full_code"] for rec in _materialized(out_dir)]
    assert codes.count(CODE_A) == 1 and codes.count(CODE_B) == 1
    db.close()


# ---------------------------------------------------------------------------
# D3 — per-dataset duplicate-of-provider tally
# ---------------------------------------------------------------------------


def test_kaggle_zero_yield_mirror_records_tally_and_unique_records_zero(tmp_path, monkeypatch):
    """Mixed pin list: a Kaggle mirror (all rows HF-owned) records its
    duplicate_of_provider tally; a unique Kaggle dataset records the
    explicit zero; HF payloads gain nothing."""
    cfg = _cfg(tmp_path, "tally")
    db = _db(tmp_path, "tally")
    _run_hf(monkeypatch, cfg, db, "python", {"org/first": _rows(CODE_A)})

    hub = _FakeHub(
        tmp_path / "hub",
        files={
            (HANDLE, 1, "data.csv"): _csv_bytes(CODE_A),  # mirrors HF content
            ("acme/fresh", 1, "data.csv"): _csv_bytes(CODE_X),  # fully unique
        },
    )
    summary = _run_kaggle(
        monkeypatch,
        cfg,
        db,
        tmp_path,
        "tally",
        "python",
        hub,
        [_pin(version=1), _pin(version=1, dataset="acme/fresh")],
    )

    assert summary["datasets_harvested"] == 1
    assert summary["datasets_dup_only"] == 1
    assert summary["duplicates_skipped"] == 1
    assert summary["duplicate_sources"] == {"huggingface": 1, "kaggle": 0}

    mirror_payload = _payload(db, KAGGLE_QUALIFIED, "python")
    assert mirror_payload["duplicate_of_provider"] == {"huggingface": 1}
    fresh_payload = _payload(db, "kaggle:acme/fresh", "python")
    assert fresh_payload["duplicate_of_provider"] == {}  # explicit zero

    entries = {
        entry["dataset_id"]: entry
        for entry in gh._category_manifest_entries(db, "python")
    }
    assert entries[KAGGLE_QUALIFIED]["duplicate_of_provider"] == {"huggingface": 1}
    assert "duplicate_of_provider" not in entries["kaggle:acme/fresh"]  # sparse zero
    assert entries["org/first"]["duplicates_skipped"] == 0
    assert "duplicate_of_provider" not in entries["org/first"]  # HF payload untouched
    db.close()


def test_kaggle_mirror_inherits_nothing_unique_rows_flow_normally(tmp_path, monkeypatch):
    """A Kaggle dataset with one HF-owned duplicate and one unique row:
    only the unique row enters the corpus; the tally counts exactly the
    skipped row; the duplicate never appears in the split files."""
    cfg = _cfg(tmp_path, "mix")
    db = _db(tmp_path, "mix")
    _run_hf(monkeypatch, cfg, db, "python", {"org/first": _rows(CODE_A)})

    hub = _FakeHub(
        tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A, CODE_X)}
    )
    summary = _run_kaggle(
        monkeypatch, cfg, db, tmp_path, "mix", "python", hub, [_pin(version=1)]
    )
    assert summary["duplicates_skipped"] == 1
    assert summary["train_rows"] + summary["eval_rows"] == 1
    assert summary["duplicate_sources"] == {"huggingface": 1, "kaggle": 0}

    out_dir = Path(cfg["output_dir"]) / "python"
    codes = [rec["full_code"] for rec in _materialized(out_dir)]
    assert codes.count(CODE_A) == 1 and codes.count(CODE_X) == 1
    payload = _payload(db, KAGGLE_QUALIFIED, "python")
    assert payload["duplicates_skipped"] == 1
    assert payload["duplicate_of_provider"] == {"huggingface": 1}
    db.close()


def test_duplicate_sources_seed_is_deterministic_on_a_clean_run(tmp_path, monkeypatch):
    """The summary key is always present with the deterministic bounded
    key set ("huggingface", "kaggle" — sorted), all zero when nothing was
    a duplicate."""
    cfg = _cfg(tmp_path, "seed")
    db = _db(tmp_path, "seed")
    summary = _run_hf(
        monkeypatch, cfg, db, "python", {"org/one": _rows(CODE_A, CODE_B)}
    )
    assert summary["duplicate_sources"] == {"huggingface": 0, "kaggle": 0}
    assert list(summary["duplicate_sources"]) == sorted(summary["duplicate_sources"])
    db.close()


# ---------------------------------------------------------------------------
# D4 — split integrity preserved (same-category mirror never re-enters)
# ---------------------------------------------------------------------------


def test_kaggle_mirror_of_hf_eval_row_never_creates_a_train_double(tmp_path, monkeypatch):
    """Same-category presence hit against an EVAL-owned row: the Kaggle
    mirror's row is skipped entirely — no second corpus entry, no train
    side, whichever ratio the Kaggle run would draw."""
    cfg_owner = _cfg(tmp_path, "edup", ratio=1.0)  # owner claims eval
    cfg_reader = _cfg(tmp_path, "edup", ratio=0.0)  # reader would draw train
    # One output_dir + one state DB for both runs (R-2 layout contract:
    # the presence ledger is derived from the category's staging dir).
    db = _db(tmp_path, "edup")

    _run_hf(monkeypatch, cfg_owner, db, "python", {"org/first": _rows(CODE_A)})
    claims = _content_claims(db, CODE_A)
    assert claims[0]["split"] == "eval"

    hub = _FakeHub(tmp_path / "hub", files={(HANDLE, 1, "data.csv"): _csv_bytes(CODE_A)})
    summary = _run_kaggle(
        monkeypatch, cfg_reader, db, tmp_path, "edup", "python", hub, [_pin(version=1)]
    )
    assert summary["duplicates_skipped"] == 1
    assert summary["train_rows"] == 0 and summary["eval_rows"] == 0
    out_dir = Path(cfg_reader["output_dir"]) / "python"
    records = _materialized(out_dir)
    assert len(records) == 1  # exactly the owner's copy
    assert records[0]["source_dataset"] == "org/first"
    assert not (out_dir / "train.jsonl").exists() or not (
        out_dir / "train.jsonl"
    ).read_text(encoding="utf-8").strip()
    assert len(_content_claims(db, CODE_A)) == 1
    db.close()
