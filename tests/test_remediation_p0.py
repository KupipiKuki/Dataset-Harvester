"""Regression tests for the P0 remediations (remediation report
2026-12-02: docs/HARVESTER_OPTIMIZATION_AND_REMEDIATION_REPORT.md).

Covers the three P0 items — each pinned against a synthetic reproduction
of the exact failure mechanism the report evidences:

- **P0-1 Pin dataset bytes to the recorded revision**: the loader and the
  metadata seams receive `revision=` on EVERY open (preview and bulk) when
  they can accept it; a loader that cannot fails CLOSED (pre-P0 behavior,
  the suite's doubles keep working); the bulk open's resolved shape must
  MATCH the schema decision (a moving head between the two opens is a
  LOAD_ERROR with a restart-qualification detail, never a silent shape
  change); every successful row loop writes a per-(dataset, revision)
  provenance sidecar (the stable evidence location the export gate
  resolves against), purged with the superseded staging.
- **P0-2 Keep upstream held-out splits out of training**: the fallback
  chooser refuses named evaluation splits (a test/val/dev-only dataset
  load-errors instead of re-qualifying); the split-role policy is
  config-driven with module defaults (DEFAULT-BOTH, like the license
  pair); the pre-bulk guard withholds a stream whose shape resolved to a
  holdout role; the effective role rides the payload as the sparse
  `split_role` review flag for non-train roles (e.g. `filedata`).
- **P0-3 Enforce license policy at promotion**: the strict export gate
  resolves a policy decision for EVERY contributor and revision against
  the MATERIALIZED train/eval views — explicit decisions (the
  `license_decisions` ledger, schema v7) win; clean single allowlist
  matches resolve by policy; missing/custom/ambiguous licenses, revision
  staleness, missing state, legacy (pre-sidecar) provenance and
  holdout-split provenance all BLOCK (exit 3 via --export-check).

Mirrors the suite's doubles conventions (mirrored-not-imported); no
network access — the LLM seam is monkeypatched and the loaders are
in-memory iterables.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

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

BAD_SPLIT_ERROR = "Bad split: train. Available splits: ['filedata']"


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
    """hub-1.x-shaped double: accepts expand, serves every sort."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None,
                      limit: Any = None, expand: Optional[List[str]] = None) -> List[_DS]:
        return list(self.items)


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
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


def _patch_seams(
    monkeypatch: pytest.MonkeyPatch,
    splits: Any = None,
    configs: Any = None,
) -> None:
    def split_seam(ds_id: str, config_name: Optional[str] = None) -> Any:
        if isinstance(splits, Exception):
            raise splits
        return list(splits) if splits is not None else None

    def config_seam(ds_id: str) -> Any:
        if isinstance(configs, Exception):
            raise configs
        return list(configs) if configs is not None else None

    monkeypatch.setattr(gh, "hf_get_dataset_split_names", split_seam)
    monkeypatch.setattr(gh, "hf_get_dataset_config_names", config_seam)


# ===================================================== P0-1: revision pinning


def test_open_stream_passes_revision_to_loader_and_seams(monkeypatch):
    """The P0-1 core: the resolved SHA reaches the loader on every open
    attempt AND the metadata seams consulted during fallback."""
    seen: List[Tuple[str, Optional[str], str, Optional[str]]] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True, revision: Optional[str] = None) -> Any:
        seen.append(("open", name, split, revision))
        if name is None:
            raise ValueError(
                "Config name is missing. Please pick one among the available configs: ['corpus']"
            )
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([])

    def split_seam(ds_id: str, config_name: Optional[str] = None,
                   revision: Optional[str] = None) -> List[str]:
        seen.append(("split_seam", config_name, "n/a", revision))
        return ["filedata"]

    def config_seam(ds_id: str, revision: Optional[str] = None) -> List[str]:
        seen.append(("config_seam", None, "n/a", revision))
        return ["corpus"]

    monkeypatch.setattr(gh, "hf_get_dataset_split_names", split_seam)
    monkeypatch.setattr(gh, "hf_get_dataset_config_names", config_seam)

    _stream, used_split, used_config = gh._open_dataset_stream(
        loader, "org/x", split="train", config=None, revision="sha-abc"
    )
    assert (used_split, used_config) == ("filedata", "corpus")
    # open 1 (train, no config), open 2 (corpus, train), open 3 (corpus,
    # filedata) — every open carries revision="sha-abc".
    opens = [entry for entry in seen if entry[0] == "open"]
    assert [(e[1], e[2], e[3]) for e in opens] == [
        (None, "train", "sha-abc"),
        ("corpus", "train", "sha-abc"),
        ("corpus", "filedata", "sha-abc"),
    ]
    # both metadata lookups were revision-pinned too (the config lookup
    # has no config_name dimension; the split lookup carries the resolved
    # config AND the revision).
    assert ("config_seam", None, "n/a", "sha-abc") in seen
    assert ("split_seam", "corpus", "n/a", "sha-abc") in seen


def test_loader_without_revision_support_fails_closed(monkeypatch):
    """A loader double with the pre-P0 signature keeps working — the
    revision kwarg is probed, never forced (no TypeError mid-stream), and
    the fallback machinery behaves exactly as pre-P0."""
    seen: List[str] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        seen.append(split)
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([{"content": "x"}])

    def split_seam(ds_id: str, config_name: Optional[str] = None) -> List[str]:
        # The pre-P0 signature: NO revision kwarg. If the code passed
        # one anyway, this raises TypeError — the test fails loudly.
        return ["filedata"]

    monkeypatch.setattr(gh, "hf_get_dataset_split_names", split_seam)
    monkeypatch.setattr(gh, "hf_get_dataset_config_names", lambda ds_id: None)

    _stream, used_split, _used_config = gh._open_dataset_stream(
        loader, "org/x", split="train", config=None, revision="sha-1"
    )
    assert used_split == "filedata"
    assert seen == ["train", "filedata"]


def test_revision_reaches_both_preview_and_bulk_opens(tmp_path, monkeypatch):
    """End-to-end: discovery's SHA pins BOTH the preview open and the
    post-verdict bulk open — the moving-head vector the synthetic
    harvest exposed (bulk read 'head-B' while discovery stamped
    'head-A') is closed at the source."""
    _patch_llm(monkeypatch)
    opens: List[Tuple[Optional[str], str, Optional[str]]] = []
    rows = [{"content": "revision-pinned row one"}, {"content": "revision-pinned row two"}]

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True, revision: Optional[str] = None) -> Any:
        opens.append((name, split, revision))
        return iter(list(rows))

    db = _db(tmp_path, "pinned")
    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path, "pinned"), _EnrichedAPI([_DS("org/pin", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    assert len(opens) == 2  # preview + bulk
    assert all(split == "train" and revision == "sha1" for _name, split, revision in opens)
    db.close()


def test_bulk_shape_mismatch_load_errors_and_stages_nothing(tmp_path, monkeypatch):
    """The P0-1 gate: when the bulk open resolves a DIFFERENT shape than
    the schema decision was formed on (the moving-head signature), the
    dataset load-errors with the restart-qualification detail instead of
    silently streaming different bytes; nothing is staged, and the
    previously published contribution is untouched."""
    _patch_llm(monkeypatch)
    open_count = {"n": 0}

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        open_count["n"] += 1
        if split == "train":
            if open_count["n"] == 1:
                # the PREVIEW open succeeds on train (the decision forms here)
                return iter([{"content": "preview row"}])
            # the BULK open: the upstream moved — train now refuses
            raise ValueError("Bad split: train. Available splits: ['filedata']")
        return iter([{"content": "different-revision row"}])

    _patch_seams(monkeypatch, splits=["filedata"], configs=None)
    db = _db(tmp_path, "shapegate")
    cfg = _cfg(tmp_path, "shapegate")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/move", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    row = db.dataset_row("org/move", "physics")
    assert row["status"] == "LOAD_ERROR"
    detail = _payload(db, "org/move")["error_detail"]
    assert "restarting qualification" in detail
    assert "filedata" in detail and "train" in detail
    # nothing was staged for the moving dataset
    staging_dir = Path(cfg["output_dir"]) / "physics" / "staging"
    assert not any(staging_dir.glob("*.jsonl"))
    # no sidecar either
    assert not any(staging_dir.glob("*.provenance.json"))
    db.close()


def test_provenance_sidecar_written_and_superseded_purged(tmp_path, monkeypatch):
    """The provenance sidecar: written atomically next to the staging on
    every successful row loop, describing the resolved revision, stream
    shape, row-locator scheme, scan counts and transformation version;
    a re-harvest at a new revision purges the SUPERSEDED sidecar with
    the superseded staging."""
    _patch_llm(monkeypatch)
    cfg = _cfg(tmp_path, "prov")
    db = _db(tmp_path, "prov")

    def loader_v1(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "prov row one"}])

    res1 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/prov", "sha1", "2026-01-01")]), db,
        dataset_loader=loader_v1,
    )
    assert res1["datasets_harvested"] == 1

    out_dir = Path(cfg["output_dir"]) / "physics"
    sidecar_v1 = gh._provenance_path(out_dir, "org/prov", "sha1")
    assert sidecar_v1.exists()
    payload = json.loads(sidecar_v1.read_text(encoding="utf-8"))
    assert payload["schema"] == gh.PROVENANCE_SCHEMA_VERSION
    assert payload["dataset_id"] == "org/prov"
    assert payload["revision"] == "sha1"
    assert payload["split"] == "train"
    assert payload["split_role"] == "train"
    assert payload["config"] is None
    assert payload["source_row_locator"] == gh._SOURCE_ROW_LOCATOR
    assert payload["rows_scanned"] == 1
    assert payload["records_staged"] == 1
    assert payload["quarantined_staged"] == 0
    assert payload["scan_truncated"] is False
    assert payload["transform_version"] == gh.HARVESTER_VERSION
    # iter-2 audit (F2): the compatibility loader (no revision kwarg) is
    # recorded TRUTHFULLY as unpinned — the acquisition result survives,
    # but the export gate blocks it (REVISION_UNPINNED).
    assert payload["revision_pinned_preview"] is False
    assert payload["revision_pinned_bulk"] is False
    assert "written_at" in payload

    # re-harvest at a NEW revision with DIFFERENT content: the sha1
    # sidecar (like the sha1 staging) is purged, the sha2 sidecar lands.
    def loader_v2(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "prov row two"}])

    res2 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/prov", "sha2", "2026-02-01")]), db,
        dataset_loader=loader_v2,
    )
    assert res2["datasets_harvested"] == 1
    assert not sidecar_v1.exists()
    sidecar_v2 = gh._provenance_path(out_dir, "org/prov", "sha2")
    assert sidecar_v2.exists()
    assert json.loads(sidecar_v2.read_text(encoding="utf-8"))["revision"] == "sha2"
    db.close()


def test_read_staging_provenance_tolerates_damage(tmp_path):
    """The sidecar reader is the gate's evidence lookup: a missing file
    (legacy pre-P0 staging) or JSON-damaged file returns None — the gate
    flags, it never crashes on external damage."""
    out_dir = tmp_path / "out" / "cat" / "staging"
    out_dir.mkdir(parents=True)
    assert gh._read_staging_provenance(out_dir.parent, "org/x", "sha1") is None
    path = gh._provenance_path(out_dir.parent, "org/x", "sha1")
    path.write_text("{ not json", encoding="utf-8")
    assert gh._read_staging_provenance(out_dir.parent, "org/x", "sha1") is None


# ================================================ P0-2: split-role policy


def test_holdout_only_dataset_never_reaches_training(tmp_path, monkeypatch):
    """P0-2 headline: a dataset whose ONLY splits are named evaluation
    splits (the 25-rows-from-`test` live finding) is NOT harvested into
    training — the fallback refuses, the original error stands as
    LOAD_ERROR, and nothing is staged."""
    _patch_llm(monkeypatch)
    calls: List[str] = []

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        calls.append(split)
        if split == "train":
            raise ValueError("Bad split: train. Available splits: ['test']")
        return iter([{"content": "SHOULD NEVER BE READ"}])

    _patch_seams(monkeypatch, splits=["test"], configs=None)
    db = _db(tmp_path, "holdoutonly")
    cfg = _cfg(tmp_path, "holdoutonly")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/testonly", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    assert db.dataset_row("org/testonly", "physics")["status"] == "LOAD_ERROR"
    # the fallback was consulted and refused: exactly one open attempt
    assert calls == ["train"]
    payload = _payload(db, "org/testonly")
    # no split/config choice is recorded on the withheld dataset
    assert "split" not in payload
    staging_dir = Path(cfg["output_dir"]) / "physics" / "staging"
    assert not any(staging_dir.glob("*.jsonl"))
    db.close()


def test_train_alias_preferred_and_holdout_skipped_in_order():
    """The chooser's P0-2 semantics: a train-role alias (e.g. 'training')
    is eligible; holdout names are skipped even when they come first;
    the API's own order is preserved for the rest."""
    choose = gh._choose_fallback_split
    assert choose(["test", "training"]) == "training"
    assert choose(["holdout", "filedata", "validation"]) == "filedata"
    assert choose(["Training"]) == "Training"  # case-insensitive role, name preserved
    assert choose(["TEST"]) is None            # case-insensitive holdout refusal


def test_split_role_policy_respects_config_overrides():
    """The policy is operator-configurable (DEFAULT-BOTH): present keys
    override the module defaults; a reset call restores them."""
    try:
        assert gh._source_split_role("nightly_eval") == "other"
        gh._apply_split_role_policy({"train_split_aliases": ["train", "corpus"],
                                     "heldout_source_splits": ["nightly_eval"]})
        assert gh._source_split_role("corpus") == "train"
        assert gh._source_split_role("nightly_eval") == "holdout"
        assert gh._source_split_role("test") == "other"  # the DEFAULT holdouts no longer hold
        # empty lists fall back to the defaults (the validator forbids
        # empties on the run() path; direct callers fail closed to defaults)
        gh._apply_split_role_policy({"train_split_aliases": [], "heldout_source_splits": []})
        assert gh._source_split_role("test") == "holdout"
    finally:
        gh._apply_split_role_policy({})
    assert gh._source_split_role("test") == "holdout"
    assert gh._source_split_role("train") == "train"
    assert gh._source_split_role("corpus") == "other"


def test_pre_bulk_guard_withholds_holdout_stream_shape(tmp_path, monkeypatch):
    """Defense in depth: when the RESOLVED stream shape itself is a
    holdout role (here: the policy marks 'train' holdout, so the
    canonical default resolves to a holdout role), the pre-bulk guard
    withholds the dataset — LOAD_ERROR with the explicit reason, nothing
    staged, the category continues."""
    _patch_llm(monkeypatch)
    # Mark 'train' holdout AND empty the train aliases, so the canonical
    # default split resolves to the holdout role.
    monkeypatch.setitem(gh.SPLIT_ROLE_POLICY, "holdout_splits", ("train",))
    monkeypatch.setitem(gh.SPLIT_ROLE_POLICY, "train_aliases", ())
    db = _db(tmp_path, "guard")
    cfg = _cfg(tmp_path, "guard")

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> Any:
        return iter([{"content": "should never stage"}])

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/guard", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 0
    row = db.dataset_row("org/guard", "physics")
    assert row["status"] == "LOAD_ERROR"
    detail = _payload(db, "org/guard")["error_detail"]
    assert "held-out split" in detail
    assert "withheld" in detail
    staging_dir = Path(cfg["output_dir"]) / "physics" / "staging"
    assert not any(staging_dir.glob("*.jsonl"))
    db.close()


def test_split_role_signal_flagged_for_unknown_roles(tmp_path, monkeypatch):
    """A non-train, non-holdout source split (the `filedata` class the
    report marks 'role should be reviewed') still harvests — its rows are
    not silently mislabeled train-role data: the sparse `split_role`
    review flag rides the recording (and the sidecar)."""
    _patch_llm(monkeypatch)

    def loader(ds_id: str, name: Optional[str] = None, split: str = "train",
               streaming: bool = True) -> Any:
        if split == "train":
            raise ValueError(BAD_SPLIT_ERROR)
        return iter([{"content": "filedata row"}])

    _patch_seams(monkeypatch, splits=["filedata"], configs=None)
    db = _db(tmp_path, "otherrole")
    cfg = _cfg(tmp_path, "otherrole")

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        cfg, _EnrichedAPI([_DS("org/fd", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    assert res["datasets_harvested"] == 1
    payload = _payload(db, "org/fd")
    assert payload["split"] == "filedata"
    assert payload["split_role"] == "other"
    sidecar = json.loads(
        gh._provenance_path(Path(cfg["output_dir"]) / "physics", "org/fd", "sha1")
        .read_text(encoding="utf-8")
    )
    assert sidecar["split_role"] == "other"
    db.close()


def test_validate_config_split_policy_keys():
    """The two P0-2 config keys validate: string lists (a bare string is
    one alias), non-string/empty items rejected."""
    ok = gh.validate_config({
        "harvester": {
            "top_k": 1, "max_samples_per_dataset": 1, "eval_holdout_ratio": 0.1,
            "output_dir": "o", "state_db": "s",
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
            "train_split_aliases": "train",
            "heldout_source_splits": ["test", "dev"],
        },
        "categories": {"python": {"search_query": "q", "modality": "code"}},
    })
    assert ok["harvester"]["train_split_aliases"] == "train"
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({
            "harvester": {
                "top_k": 1, "max_samples_per_dataset": 1, "eval_holdout_ratio": 0.1,
                "output_dir": "o", "state_db": "s",
                "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
                "train_split_aliases": [1, ""],
            },
            "categories": {"python": {"search_query": "q", "modality": "code"}},
        })
    assert "train_split_aliases" in str(excinfo.value)


# ============================================= P0-3: strict export gate


def _stage_contributor(
    cat_dir: Path,
    db: HarvesterStateDB,
    index: int,
    ds_id: str,
    sha_key: str,
    *,
    with_sidecar: bool = True,
    sidecar_split: str = "train",
    state_status: Optional[str] = "HARVESTED",
    state_sha: Optional[str] = None,
    state_license: Optional[str] = None,
) -> None:
    """Materialize one contributor's row into train.jsonl (+ state row
    + optional sidecar) for the gate fixtures."""
    rec = {
        "full_code": f"def fn_{index}():\n    return {index}\n",
        "source_dataset": ds_id,
        "sha": sha_key,
        "header": f"# {ds_id}",
    }
    with open(cat_dir / "train.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    if state_status is not None:
        db.record_result(
            ds_id, "python", "downloads", state_sha if state_sha is not None else sha_key,
            "2026-01-01", state_status, records_saved=1,
            # iter-2 audit (F2): the state row records the stream shape
            # (the LIVE-5 split signal) the gate validates the sidecar
            # against.
            schema_map={"split": sidecar_split},
            license=state_license,
        )
    # iter-2 audit (F2, content binding): a truthful fixture also stages
    # the records the sidecar claims.
    (cat_dir / "staging").mkdir(parents=True, exist_ok=True)
    gh._atomic_write_jsonl(gh._corpus_staging_path(cat_dir, ds_id, sha_key), [rec])
    if with_sidecar:
        gh._atomic_write_json(
            gh._provenance_path(cat_dir, ds_id, sha_key),
            {
                "schema": gh.PROVENANCE_SCHEMA_VERSION,
                "dataset_id": ds_id,
                "revision": sha_key,
                "split": sidecar_split,
                "split_role": gh._source_split_role(sidecar_split),
                "config": None,
                "source_row_locator": gh._SOURCE_ROW_LOCATOR,
                "rows_scanned": 1,
                "records_staged": 1,
                "quarantined_staged": 0,
                "scan_truncated": False,
                "transform_version": gh.HARVESTER_VERSION,
                # iter-2 audit (F2): truthful pin evidence — the fixture
                # contributor is pinned by construction.
                "revision_pinned_preview": True,
                "revision_pinned_bulk": True,
                # iter-2 audit (F2): content binding to the staged bytes.
                "staging_sha256": gh._file_sha256(
                    gh._corpus_staging_path(cat_dir, ds_id, sha_key)
                ),
                "written_at": "2026-12-02T00:00:00+00:00",
            },
        )


def _gate_fixture(tmp_path: Path, tag: str) -> Tuple[Path, HarvesterStateDB, Callable[..., None]]:
    """A hand-built corpus: materialized train view + state rows +
    sidecars, one contributor per gate verdict class."""
    out_root = tmp_path / f"gate-{tag}"
    cat_dir = out_root / "python"
    cat_dir.mkdir(parents=True)
    (cat_dir / "staging").mkdir()
    db = HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))
    return out_root, db, (
        lambda index, ds_id, sha_key, **kwargs: _stage_contributor(
            cat_dir, db, index, ds_id, sha_key, **kwargs
        )
    )


def test_export_gate_full_verdict_matrix(tmp_path):
    """Every gate verdict class, one contributor each: explicit decisions
    win (allow AND block); clean single allowlist matches resolve by
    policy; missing / custom ('other') / ambiguous (multi-license) go to
    review; not-allowlisted licenses, missing state, revision-stale
    staging, legacy (sidecar-less) staging and holdout-split provenance
    all BLOCK."""
    out_root, db, stage = _gate_fixture(tmp_path, "matrix")

    # a: clean allowlist match (mit) -> ALLOWED / POLICY_RESOLVED
    stage(0, "org/a", "shaA", state_license="mit")
    # b: missing license -> REVIEW / LICENSE_MISSING
    stage(1, "org/b", "shaB")
    # c: custom 'other' -> REVIEW / LICENSE_CUSTOM
    stage(2, "org/c", "shaC", state_license="other")
    # d: ambiguous multi-license -> REVIEW / LICENSE_AMBIGUOUS
    stage(3, "org/d", "shaD", state_license="mit | cc-by-4.0")
    # e: not allowlisted -> BLOCKED / LICENSE_NOT_ALLOWED
    stage(4, "org/e", "shaE", state_license="gpl-3.0")
    # f: no state row at all -> BLOCKED / STATE_MISSING
    stage(5, "org/f", "shaF", state_status=None)
    # g: staging revision differs from the state row -> BLOCKED / REVISION_STALE
    stage(6, "org/g", "shaG", state_sha="shaG-new", state_license="mit")
    # h: healthy state + license, NO sidecar (pre-P0 staging) -> LEGACY_PROVENANCE
    stage(7, "org/h", "shaH", with_sidecar=False, state_license="mit")
    # i: sidecar says the stream came from a holdout split -> HOLDOUT_SPLIT
    stage(8, "org/i", "shaI", sidecar_split="test", state_license="mit")

    report, all_resolved = gh.build_export_gate_report(out_root, db, ["python"], ["mit"])
    by_id = {e["dataset_id"]: e for e in report["categories"]["python"]["contributors"]}

    assert by_id["org/a"]["verdict"] == "ALLOWED" and by_id["org/a"]["reason"] == "POLICY_RESOLVED"
    assert by_id["org/b"]["verdict"] == "REVIEW" and by_id["org/b"]["reason"] == "LICENSE_MISSING"
    assert by_id["org/c"]["reason"] == "LICENSE_CUSTOM"
    assert by_id["org/d"]["reason"] == "LICENSE_AMBIGUOUS"
    assert by_id["org/e"]["verdict"] == "BLOCKED" and by_id["org/e"]["reason"] == "LICENSE_NOT_ALLOWED"
    assert by_id["org/f"]["reason"] == "STATE_MISSING"
    assert by_id["org/g"]["reason"] == "REVISION_STALE"
    assert by_id["org/h"]["reason"] == "LEGACY_PROVENANCE"
    assert by_id["org/i"]["reason"] == "HOLDOUT_SPLIT"
    assert all_resolved is False
    assert report["contributors_total"] == 9
    # every non-ALLOWED verdict blocks the export (REVIEW blocks too)
    assert report["contributors_blocked"] == 8
    # view stats + checksums are recorded
    views = report["categories"]["python"]["views"]
    assert views["train.jsonl"]["rows"] == 9
    assert len(views["train.jsonl"]["sha256"]) == 64
    assert views["eval.jsonl"]["exists"] is False
    assert report["rows_considered"] == 9
    db.close()


def test_decisions_override_and_are_per_revision(tmp_path):
    """The review ledger resolves a reviewer's verdict: 'allow' resolves a
    missing-license contributor; 'block' revokes an ALLOWLISTED one. The
    decision is per (dataset, category, REVISION) — a new revision needs
    its own decision."""
    out_root, db, stage = _gate_fixture(tmp_path, "decide")
    stage(0, "org/b", "shaB")   # license missing -> REVIEW
    stage(1, "org/a", "shaA", state_license="mit")

    db.set_license_decision("org/b", "python", "shaB", "allow",
                            decided_by="reviewer-1", note="MIT-equivalent, verified")
    db.set_license_decision("org/a", "python", "shaA", "block",
                            decided_by="reviewer-1", note="revoked after re-check")

    report, _all_resolved = gh.build_export_gate_report(out_root, db, ["python"], ["mit"])
    by_id = {e["dataset_id"]: e for e in report["categories"]["python"]["contributors"]}
    assert by_id["org/b"]["verdict"] == "ALLOWED" and by_id["org/b"]["reason"] == "DECISION_ALLOW"
    assert by_id["org/a"]["verdict"] == "BLOCKED" and by_id["org/a"]["reason"] == "DECISION_BLOCK"

    # the decision is revision-scoped: a decision recorded for a DIFFERENT
    # revision of the same dataset does not apply (and re-staging this
    # dataset at a new revision would move the state row's sha, making the
    # old contributor REVISION_STALE until re-decided — verified here by
    # deciding the WRONG revision for a fresh contributor and watching the
    # gate keep it at policy resolution).
    stage(2, "org/c", "shaC", state_license="mit")
    db.set_license_decision("org/c", "python", "shaOTHER", "block",
                            decided_by="reviewer-1", note="wrong revision")
    report2, _ = gh.build_export_gate_report(out_root, db, ["python"], ["mit"])
    by_id2 = {e["dataset_id"] + "@" + e["revision"]: e
              for e in report2["categories"]["python"]["contributors"]}
    assert by_id2["org/b@shaB"]["reason"] == "DECISION_ALLOW"
    assert by_id2["org/a@shaA"]["reason"] == "DECISION_BLOCK"
    assert by_id2["org/c@shaC"]["reason"] == "POLICY_RESOLVED"  # the shaOTHER decision didn't leak
    db.close()


def test_set_license_decision_rejects_garbage(tmp_path):
    db = HarvesterStateDB(str(tmp_path / "state-garbage.db"))
    with pytest.raises(ValueError, match="allow.*block"):
        db.set_license_decision("org/x", "python", "shaX", "maybe")
    assert db.get_license_decision("org/x", "python", "shaX") is None
    db.set_license_decision("org/x", "python", "shaX", "ALLOW")
    assert db.get_license_decision("org/x", "python", "shaX")["decision"] == "allow"
    db.close()


# --------------------------------------- CLI surface: --export-check / --decide


def _write_gate_config(
    tmp_path: Path,
    out_root: Path,
    state_db: Path,
    category: str = "python",
    modality: str = "code",
) -> Path:
    cfg_path = tmp_path / f"gate_cfg_{state_db.stem}.yaml"
    cfg_path.write_text(
        "harvester:\n"
        "  top_k: 5\n"
        "  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{state_db.as_posix()}"\n'
        "  local_llm:\n"
        '    model: "m"\n'
        '    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n'
        "  license_allowlist:\n"
        '    - "mit"\n'
        "categories:\n"
        f"  {category}:\n"
        f'    search_query: "{category} code"\n'
        f'    modality: "{modality}"\n',
        encoding="utf-8",
    )
    return cfg_path


def test_export_check_cli_gates_and_recovers(tmp_path, monkeypatch):
    """End-to-end through run(): a corpus with a review-blocking
    contributor exits RUN_EXIT_EXPORT_BLOCKED (3) and writes the report;
    --decide-license resolves the blocker; a re-check exits 0. A freshly
    harvested contributor (with its sidecar + clean license) resolves by
    policy."""
    # Build a REAL corpus through the harvester (doubles, no network):
    # one dataset with clean 'mit' license, one with no license metadata.
    # Iter-2 audit (F2): the loader accepts `revision` so the acquisition
    # is PINNED — a compatibility loader without the kwarg is now
    # truthful-unpinned provenance and BLOCKED from export (see
    # tests/test_remediation_p0p1_iter2.py for that negative).
    out_root = tmp_path / "out"
    state_db_path = tmp_path / "state-e2e.db"
    db = HarvesterStateDB(str(state_db_path))
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))

    def healthy_loader(ds_id: str, split: str = "train", streaming: bool = True,
                       revision: Optional[str] = None) -> Any:
        if ds_id == "org/opaque":
            return iter([{"content": "opaque row one"}])
        return iter([{"content": "clean row one"}])

    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        {
            "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
            "output_dir": str(out_root),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        _EnrichedAPI([
            _DS("org/clean", "sha1", "2026-01-01", card_data=_Card("mit")),
            _DS("org/opaque", "sha1", "2026-01-01", card_data=None),
        ]),
        db,
        dataset_loader=healthy_loader,
    )
    assert res["datasets_harvested"] == 2
    db.close()

    cfg_path = _write_gate_config(
        tmp_path, out_root, state_db_path, category="physics", modality="text"
    )

    # 1) the gate blocks: org/opaque has NO license -> REVIEW.
    assert gh.run(["--config", str(cfg_path), "--export-check"]) == gh.RUN_EXIT_EXPORT_BLOCKED
    report = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    by_id = {e["dataset_id"]: e for e in report["categories"]["physics"]["contributors"]}
    assert by_id["org/clean"]["reason"] == "POLICY_RESOLVED"
    assert by_id["org/opaque"]["reason"] == "LICENSE_MISSING"

    # 2) the operator records the review decision; the gate resolves.
    assert gh.run([
        "--config", str(cfg_path), "--decide-license", "org/opaque",
        "--decision", "allow", "--decided-by", "reviewer-7",
        "--decision-note", "checked upstream: MIT in the repo",
    ]) == 0
    assert gh.run(["--config", str(cfg_path), "--export-check"]) == 0
    report2 = json.loads((out_root / "export_gate_report.json").read_text(encoding="utf-8"))
    by_id2 = {e["dataset_id"]: e for e in report2["categories"]["physics"]["contributors"]}
    assert by_id2["org/opaque"]["reason"] == "DECISION_ALLOW"
    assert report2["contributors_blocked"] == 0
    # the decision evidence is persisted with the contributor
    db2 = HarvesterStateDB(str(state_db_path))
    decision = db2.get_license_decision("org/opaque", "physics", "sha1")
    assert decision["decision"] == "allow" and decision["decided_by"] == "reviewer-7"
    assert "MIT" in (decision["note"] or "")
    db2.close()


def test_decide_license_requires_decision_flag(tmp_path):
    cfg_path = _write_gate_config(tmp_path, tmp_path / "o2", tmp_path / "s2.db")
    with pytest.raises(ValueError, match="--decision"):
        gh.run(["--config", str(cfg_path), "--decide-license", "org/x"])
