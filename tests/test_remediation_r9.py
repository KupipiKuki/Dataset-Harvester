"""Regression tests for remediation R-9 (main() hardening + observability).

Covers AUDIT_REPORT finding H-5 (main() fragility: manifest lost on
partial failure; yaml=None crash path; no per-category isolation) and the
plan §3 R-9 brief, including the two carried R-8 audit bullets:

- Missing PyYAML -> clear RuntimeError with install hint (previously
  AttributeError on the None sentinel).
- Unknown --category fails BEFORE any state-DB/network work (spies prove
  neither HfApi() nor HarvesterStateDB(...) runs; no DB file is created).
- Config schema validation (validate_config): required keys with types,
  every error naming the exact key path; seq_len/verifier optional
  with defaults — WIRED and strictly checked since R-11, whose suite
  owns the full-schema unknown-key rejection; an explicitly-EMPTY
  license_allowlist is rejected loudly while a MISSING one stays
  permissively defaulted.
- Per-category try/except: one failing category is recorded in the
  manifest ({"category", "error"}) and the run continues; run() returns a
  nonzero code for partial failure.
- Incremental manifest: rewritten atomically after EVERY attempted
  category — valid JSON on disk at each step, always covering the
  completed categories.
- Manifest restructure: run header (generated_at, config path, category
  scope, harvester version), per-dataset entries sourced from the state
  DB (license listed for harvested AND LICENSE_BLOCKED rows), per-run
  status counters over the frozen 11-status taxonomy, retention_policy
  and records_saved_semantics notes.
- Purge-event visibility: a version bump whose row loop stages zero
  records flags version_bump_purged_to_zero on the dataset entry.
- HARVESTED_DUP_ONLY position: excluded from datasets_harvested, counted
  by its own datasets_dup_only counter.

No network access: HfApi/ask_gemma_schema_map/hf_load_dataset are
monkeypatched; the `datasets` package is never imported.
"""

import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"

VALID_MAP = {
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
    """hub-1.x-shaped double: accepts expand, serves one rank source."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _base_harvester_cfg(tmp_path: Path) -> Dict[str, Any]:
    return {
        "top_k": 20,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / "out"),
        "state_db": str(tmp_path / "state.db"),
        "license_missing_policy": "allow",
        "license_allowlist": ["mit"],
        "local_llm": {
            "model": "gemma3:12b",
            "base_url": "http://127.0.0.1:1/v1",
            "api_key": "local",
        },
    }


def _write_config(tmp_path: Path, categories: Optional[Dict[str, Any]] = None,
                  harvester: Optional[Dict[str, Any]] = None,
                  name: str = "categories.yaml") -> str:
    """
    Writes a config file as JSON (valid YAML) and returns its path — the
    run()/validate_config paths under test parse it with yaml.safe_load.
    """
    cfg = {
        "harvester": harvester if harvester is not None else _base_harvester_cfg(tmp_path),
        "categories": categories
        if categories is not None
        else {"physics": {"search_query": "physics", "modality": "science_qa"}},
    }
    path = tmp_path / name
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


def _read_manifest(tmp_path: Path) -> Optional[Dict[str, Any]]:
    """Parses the on-disk manifest, or None when not yet written."""
    path = tmp_path / "out" / "harvest_manifest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------ config schema


def test_validate_config_accepts_repo_shaped_config(tmp_path):
    """Full repo-shaped config validates, INCLUDING the dead keys."""
    cfg = {
        "harvester": {
            **_base_harvester_cfg(tmp_path),
            "license_allowlist": ["mit", "apache-2.0", "bsd-*", "cc-by*", "other"],
        },
        "categories": {
            "physics": {"search_query": "physics", "modality": "science_qa",
                        "seq_len": 256, "verifier": "sympy_symbolic"},
            "python": {"search_query": "python code", "modality": "code",
                       "seq_len": 256, "verifier": "python_ast_exec"},
        },
    }
    assert gh.validate_config(cfg) is cfg  # returns the config unchanged


def test_validate_config_canary_on_shipped_categories_yaml():
    """The repo's own categories.yaml must always pass validation."""
    repo_yaml = Path(__file__).resolve().parents[1] / "categories.yaml"
    cfg = gh.yaml.safe_load(repo_yaml.read_text(encoding="utf-8"))
    assert gh.validate_config(cfg) is cfg


def test_validate_config_missing_required_key_names_exact_path(tmp_path):
    cfg = {
        "harvester": {k: v for k, v in _base_harvester_cfg(tmp_path).items() if k != "top_k"},
        "categories": {"physics": {"search_query": "physics", "modality": "science_qa"}},
    }
    with pytest.raises(gh.ConfigError, match=r"missing required key 'harvester\.top_k'"):
        gh.validate_config(cfg)


def test_validate_config_wrong_types_name_exact_path(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    cases = [
        ({**base, "top_k": "twenty"}, "harvester.top_k"),
        ({**base, "max_samples_per_dataset": True}, "harvester.max_samples_per_dataset"),
        ({**base, "eval_holdout_ratio": "high"}, "harvester.eval_holdout_ratio"),
        ({**base, "eval_holdout_ratio": 1.5}, "harvester.eval_holdout_ratio"),
        ({**base, "output_dir": 42}, "harvester.output_dir"),
        ({**base, "state_db": ""}, "harvester.state_db"),
    ]
    for bad_cfg, path in cases:
        with pytest.raises(gh.ConfigError, match=rf"'{path}'") as excinfo:
            gh.validate_config(
                {"harvester": bad_cfg,
                 "categories": {"physics": {"search_query": "p", "modality": "qa"}}}
            )
        assert path in str(excinfo.value)


def test_validate_config_missing_local_llm_key_names_nested_path(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    llm = {k: v for k, v in base["local_llm"].items() if k != "base_url"}
    with pytest.raises(gh.ConfigError, match=r"harvester\.local_llm\.base_url"):
        gh.validate_config(
            {"harvester": {**base, "local_llm": llm},
             "categories": {"physics": {"search_query": "p", "modality": "qa"}}}
        )


def test_validate_config_license_missing_policy_value_checked(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    with pytest.raises(gh.ConfigError, match=r"license_missing_policy.*allow.*block"):
        gh.validate_config(
            {"harvester": {**base, "license_missing_policy": "sometimes"},
             "categories": {"physics": {"search_query": "p", "modality": "qa"}}}
        )


def test_validate_config_rejects_explicitly_empty_allowlist(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    cats = {"physics": {"search_query": "p", "modality": "qa"}}
    for bad in ([], [""], ["mit", ""]):
        with pytest.raises(gh.ConfigError, match="license_allowlist") as excinfo:
            gh.validate_config({"harvester": {**base, "license_allowlist": bad}, "categories": cats})
        assert "empty" in str(excinfo.value) or "non-empty" in str(excinfo.value)
    # a non-string item names its index
    with pytest.raises(gh.ConfigError, match=r"license_allowlist\[1\]"):
        gh.validate_config({"harvester": {**base, "license_allowlist": ["mit", 5]}, "categories": cats})


def test_validate_config_missing_allowlist_stays_defaulted(tmp_path):
    """R-8 audit directive: MISSING allowlist -> permissive default (valid);
    only an explicitly-empty one is a config error."""
    base = _base_harvester_cfg(tmp_path)
    base.pop("license_allowlist")
    cfg = gh.validate_config(
        {"harvester": base, "categories": {"physics": {"search_query": "p", "modality": "qa"}}}
    )
    assert "license_allowlist" not in cfg["harvester"]
    assert gh._license_allowlist_from_config(cfg["harvester"].get("license_allowlist")) == list(
        gh.DEFAULT_LICENSE_ALLOWLIST
    )


def test_validate_config_category_entries_validated_per_key(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    missing_query = {"physics": {"modality": "science_qa"}}
    with pytest.raises(gh.ConfigError, match=r"categories\.physics\.search_query"):
        gh.validate_config({"harvester": base, "categories": missing_query})

    wrong_modality = {"physics": {"search_query": "physics", "modality": ["qa"]}}
    with pytest.raises(gh.ConfigError, match=r"categories\.physics\.modality"):
        gh.validate_config({"harvester": base, "categories": wrong_modality})


def test_validate_config_rejects_broken_roots(tmp_path):
    with pytest.raises(gh.ConfigError, match="config root"):
        gh.validate_config(["not", "a", "mapping"])
    with pytest.raises(gh.ConfigError, match="missing required key 'harvester'"):
        gh.validate_config({"categories": {"physics": {"search_query": "p", "modality": "qa"}}})
    base = _base_harvester_cfg(tmp_path)
    for bad_cats in (None, {}, {"physics": ["not-a-mapping"]}):
        with pytest.raises(gh.ConfigError, match="categories"):
            gh.validate_config({"harvester": base, "categories": bad_cats})


def test_validate_config_collects_all_errors_in_one_message(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    del base["top_k"]
    base["license_missing_policy"] = "sometimes"
    cfg = {"harvester": base,
           "categories": {"physics": {"search_query": "p", "modality": "qa"},
                          "java": {"modality": "code"}}}
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config(cfg)
    msg = str(excinfo.value)
    for path in ("harvester.top_k", "harvester.license_missing_policy",
                  "categories.java.search_query"):
        assert path in msg


# ------------------------------------------------- run(): pre-work hardening


def test_run_unknown_category_fails_before_db_and_network(tmp_path, monkeypatch):
    cfg_path = _write_config(tmp_path)
    spy = {"hfapi": 0, "db": 0}

    def spy_api_factory():
        spy["hfapi"] += 1
        return _EnrichedAPI([])

    class _SpyDB:
        def __init__(self, *args, **kwargs):
            spy["db"] += 1

    monkeypatch.setattr(gh, "HfApi", spy_api_factory)
    monkeypatch.setattr(gh, "HarvesterStateDB", _SpyDB)

    with pytest.raises(ValueError, match="Unknown category 'nonexistent'"):
        gh.run(["--config", cfg_path, "--category", "nonexistent"])

    assert spy == {"hfapi": 0, "db": 0}
    assert not (tmp_path / "state.db").exists()  # no DB file created
    assert not (tmp_path / "out").exists()  # no manifest/output written


def test_run_missing_pyyaml_raises_clear_runtimeerror(tmp_path, monkeypatch):
    cfg_path = _write_config(tmp_path)
    monkeypatch.setattr(gh, "yaml", None)
    with pytest.raises(RuntimeError, match="PyYAML") as excinfo:
        gh.run(["--config", cfg_path])
    assert "pip install" in str(excinfo.value)


def test_run_invalid_config_raises_config_error_naming_path(tmp_path):
    base = _base_harvester_cfg(tmp_path)
    del base["state_db"]
    cfg_path = _write_config(tmp_path, harvester=base)
    with pytest.raises(gh.ConfigError, match=r"harvester\.state_db"):
        gh.run(["--config", cfg_path])


# ------------------------------------------- run(): per-category isolation


def _fake_harvest_setup(monkeypatch, fail_on=None):
    """Installs a fake harvest_category that (optionally) raises for one
    category; returns the call log."""
    calls: List[str] = []

    def fake_harvest(category, cat_cfg, global_cfg, api, state_db):
        calls.append(category)
        if fail_on is not None and category == fail_on:
            raise RuntimeError("kaboom")
        return {"category": category, "datasets_harvested": 1}

    monkeypatch.setattr(gh, "harvest_category", fake_harvest)
    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI([]))
    return calls


def test_run_category_failure_isolated_and_manifest_incremental(tmp_path, monkeypatch):
    """
    H-5 acceptance: killing category 3/5 still yields a manifest covering
    the completed categories, records the failure, and completes the
    remaining categories. The manifest is valid JSON and reflects the
    completed categories at EVERY step (snapshotted from disk at each
    fake-harvest invocation — i.e. after every incremental write).
    """
    categories = {f"cat{i}": {"search_query": f"q{i}", "modality": "science_qa"}
                  for i in range(1, 6)}
    cfg_path = _write_config(tmp_path, categories=categories)
    snapshots: List[Optional[Dict[str, Any]]] = []

    calls = _fake_harvest_setup(monkeypatch, fail_on="cat3")

    def snapshot_harvest(category, cat_cfg, global_cfg, api, state_db):
        # The manifest on disk at this moment = the state after the
        # PREVIOUS category's incremental write.
        snapshots.append(_read_manifest(tmp_path))
        calls.append(category)
        if category == "cat3":
            raise RuntimeError("kaboom")
        return {"category": category, "datasets_harvested": 1}

    monkeypatch.setattr(gh, "harvest_category", snapshot_harvest)

    rc = gh.run(["--config", cfg_path])

    assert rc == 1
    assert calls == ["cat1", "cat2", "cat3", "cat4", "cat5"]  # run continued

    # Incremental crash safety: each snapshot (after the first category,
    # before which nothing was written) is valid JSON with a stable shape
    # and covers exactly the categories completed so far.
    assert snapshots[0] is None
    for idx, snap in enumerate(snapshots[1:], start=1):
        assert snap is not None
        # R-16 mandated adaptation (documented deviation, R-12's
        # rows_scanned precedent): the manifest gains the scan_semantics
        # note key (R-12 audit (e) — surface rows_scanned/truncated so
        # consumers need no docstring archaeology) at its fixed end
        # position. LIVE-4/DOC-2 adaptation (same precedent): the second
        # note key quarantine_semantics (the event-vs-queue semantics
        # note) extends that fixed end position.
        assert list(snap) == ["run", "categories", "datasets",
                             "retention_policy", "records_saved_semantics",
                             "scan_semantics", "quarantine_semantics"]
        assert len(snap["categories"]) == idx
        assert isinstance(snap["retention_policy"], str)

    manifest = _read_manifest(tmp_path)
    assert manifest is not None
    # Manifest covers the four completed categories AND records the failure.
    assert [c["category"] for c in manifest["categories"]] == ["cat1", "cat2", "cat3", "cat4", "cat5"]
    failed = manifest["categories"][2]
    assert "error" in failed and "RuntimeError: kaboom" in failed["error"]
    assert len(failed["error"]) <= 500
    assert manifest["categories"][0] == {"category": "cat1", "datasets_harvested": 1}
    assert manifest["run"]["categories_failed"] == 1


def test_run_success_returns_zero_and_writes_run_header(tmp_path, monkeypatch):
    categories = {
        "physics": {"search_query": "physics", "modality": "science_qa"},
        "python": {"search_query": "python code", "modality": "code"},
    }
    cfg_path = _write_config(tmp_path, categories=categories)
    _fake_harvest_setup(monkeypatch)

    rc = gh.run(["--config", cfg_path])

    assert rc == 0
    manifest = _read_manifest(tmp_path)
    assert manifest["run"]["categories_failed"] == 0
    assert manifest["run"]["config"] == cfg_path
    assert manifest["run"]["category_scope"] == ["physics", "python"]
    assert manifest["run"]["harvester_version"] == gh.HARVESTER_VERSION
    assert manifest["run"]["state_schema_version"] == gh.SCHEMA_VERSION
    datetime.fromisoformat(manifest["run"]["generated_at"])  # parseable UTC ISO
    assert [c["category"] for c in manifest["categories"]] == ["physics", "python"]


def test_run_single_category_scope_runs_only_that_category(tmp_path, monkeypatch):
    categories = {
        "physics": {"search_query": "physics", "modality": "science_qa"},
        "java": {"search_query": "java code", "modality": "code"},
    }
    cfg_path = _write_config(tmp_path, categories=categories)
    calls = _fake_harvest_setup(monkeypatch)

    rc = gh.run(["--config", cfg_path, "--category", "java"])

    assert rc == 0
    assert calls == ["java"]
    manifest = _read_manifest(tmp_path)
    assert manifest["run"]["category_scope"] == ["java"]
    assert [c["category"] for c in manifest["categories"]] == ["java"]


# --------------------------------------- manifest content (real harvest path)


def _install_real_harvest_doubles(monkeypatch, items, rows):
    """Wires run()'s real harvest_category to a fake Hub API, a fake
    streaming loader, and a canned Gemma verdict (no network, no
    `datasets` import)."""
    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(gh, "hf_load_dataset", lambda ds_id, split="train", streaming=True:
                        iter(rows[ds_id]))
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))


def test_run_manifest_per_dataset_entries_with_licenses_and_counters(tmp_path, monkeypatch):
    """
    Manifest restructure: per-dataset entries sourced from the state DB,
    license listed for the harvested row AND the LICENSE_BLOCKED row
    (carried R-8 audit directive), per-run status counters, and the
    documented HARVESTED_DUP_ONLY position (own counter, excluded from
    datasets_harvested).
    """
    items = [
        _DS("org/harvest-mit", "shaH", "2026-01-01", card_data=_Card("mit")),
        _DS("org/blocked-nc", "shaB", "2026-01-01", card_data=_Card("cc-by-nc-4.0")),
        _DS("org/dup-only", "shaD", "2026-01-01", card_data=_Card("mit")),
    ]
    rows = {
        "org/harvest-mit": [{"content": CODE_A}],
        "org/blocked-nc": [{"content": "never streamed"}],  # blocked pre-LLM
        "org/dup-only": [{"content": CODE_A}],  # exact duplicate content
    }
    _install_real_harvest_doubles(monkeypatch, items, rows)
    cfg_path = _write_config(tmp_path)

    rc = gh.run(["--config", cfg_path])
    assert rc == 0

    manifest = _read_manifest(tmp_path)
    summary = manifest["categories"][0]
    assert summary["category"] == "physics"
    assert summary["datasets_checked"] == 3
    assert summary["datasets_harvested"] == 1  # dup-only EXCLUDED (position)
    assert summary["datasets_dup_only"] == 1
    assert summary["license_blocked"] == 1
    assert summary["duplicates_skipped"] == 1
    assert summary["schema_invalid"] == 0
    assert summary["harvested_empty"] == 0

    entries = manifest["datasets"]
    assert [e["dataset_id"] for e in entries] == ["org/blocked-nc", "org/dup-only", "org/harvest-mit"]
    by_id = {e["dataset_id"]: e for e in entries}

    blocked = by_id["org/blocked-nc"]
    assert blocked["status"] == "LICENSE_BLOCKED"
    assert blocked["license"] == "cc-by-nc-4.0"  # auditable policy decision
    assert blocked["records_saved"] == 0

    dup = by_id["org/dup-only"]
    assert dup["status"] == "HARVESTED_DUP_ONLY"
    assert dup["license"] == "mit"
    assert dup["records_saved"] == 0
    assert dup["duplicates_skipped"] == 1  # per-dataset visibility

    harvested = by_id["org/harvest-mit"]
    assert harvested["status"] == "HARVESTED"
    assert harvested["license"] == "mit"
    assert harvested["records_saved"] == 1
    assert harvested["duplicates_skipped"] == 0
    assert harvested["rank_source"] == "downloads"

    # Stable key order on every per-dataset entry.
    # R-12 mandated adaptation (documented deviation, R-5 precedent): the
    # binding R-12 brief requires rows_scanned on the manifest entry; the
    # key list gains it at its fixed position (after duplicates_skipped).
    # EXEC-1A mandated adaptation (same precedent): the sparse
    # test_payload_census signal (informational payload-class tally, the
    # duplicate_of_provider surfacing idiom) rides the entry at its fixed
    # end position — this scan normalized one record.
    assert list(harvested) == [
        "dataset_id", "category", "rank_source", "sha", "last_modified",
        "status", "records_saved", "quarantined", "duplicates_skipped",
        "rows_scanned", "license", "updated_at", "test_payload_census",
    ]

    # Manifest README fields (retention + records_saved semantics).
    assert "PURGED" in manifest["retention_policy"] and "RETAINED" in manifest["retention_policy"]
    assert "HARVESTED_EMPTY" in manifest["retention_policy"]
    assert "records_saved" in manifest["records_saved_semantics"]
    assert "LICENSE_BLOCKED" in manifest["records_saved_semantics"]


def test_manifest_records_version_bump_purge_event(tmp_path, monkeypatch):
    """
    Carried R-2 audit: a version bump whose row loop stages zero corpus
    records purges the old version's staging — the event is surfaced as
    version_bump_purged_to_zero on the dataset's manifest entry, and the
    run summary counts harvested_empty.
    """
    items = [_DS("org/ds", "sha1", "2026-01-01", card_data=_Card("mit"))]
    rows = {"org/ds": [{"content": CODE_A}]}
    _install_real_harvest_doubles(monkeypatch, items, rows)
    cfg_path = _write_config(tmp_path)

    assert gh.run(["--config", cfg_path]) == 0
    run1_entry = _read_manifest(tmp_path)["datasets"][0]
    assert run1_entry["status"] == "HARVESTED"
    assert run1_entry["records_saved"] == 1
    assert "version_bump_purged_to_zero" not in run1_entry  # sparse event flag

    # Version bump: new sha/last_modified, new revision filters to zero
    # records (oversize target) -> completed row loop, zero staged, purge.
    items[0] = _DS("org/ds", "sha2", "2026-02-01", card_data=_Card("mit"))
    rows["org/ds"] = [{"content": "x" * 2000}]

    assert gh.run(["--config", cfg_path]) == 0
    manifest = _read_manifest(tmp_path)
    assert manifest["categories"][0]["harvested_empty"] == 1

    entry = manifest["datasets"][0]
    assert entry["status"] == "HARVESTED_EMPTY"
    assert entry["sha"] == "sha2"
    assert entry["records_saved"] == 0
    assert entry["license"] == "mit"
    assert entry["version_bump_purged_to_zero"] is True

    # The purge the flag reports actually happened: the superseded
    # version's staging is gone and nothing replaced it.
    staging = sorted((tmp_path / "out" / "physics" / "staging").glob("*.jsonl"))
    assert staging == []


# ------------------------------------------------- direct unit-level pins


def test_reconcile_surfaces_unattributable_staging_file(tmp_path, monkeypatch):
    """Carried R-2 audit: unattributable/torn staging files are left in
    place but must no longer be silent — reconciliation warnings land in
    the category summary."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))
    out_dir = tmp_path / "out" / "physics"
    staging_dir = out_dir / "staging"
    staging_dir.mkdir(parents=True)
    torn = staging_dir / "torn__deadbeef0000@shaX.jsonl"
    torn.write_text("{this is not json\n", encoding="utf-8")

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    cfg = _base_harvester_cfg(tmp_path)
    cfg["output_dir"] = str(tmp_path / "out")
    items = [_DS("org/fine", "sha1", "2026-01-01", card_data=_Card("mit"))]

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "science_qa"},
        cfg,
        _EnrichedAPI(items),
        db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    db.close()

    assert res["datasets_harvested"] == 1  # the run proceeds regardless
    assert len(res["staging_warnings"]) == 1
    assert "torn__deadbeef0000@shaX.jsonl" in res["staging_warnings"][0]
    assert torn.exists()  # policy: left in place, only surfaced


def test_record_result_returns_stored_status(tmp_path):
    """The R-9 counter contract: record_result exposes the status it
    STORED (post escalation), which is what _record counts."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    assert db.record_result("org/x", "physics", "downloads", "s1", "d1", "GEMMA_ERROR") == "GEMMA_ERROR"
    assert db.record_result("org/y", "physics", "downloads", "s1", "d1", "HARVESTED_EMPTY") == "HARVESTED_EMPTY"
    assert db.record_result("org/y", "physics", "downloads", "s1", "d1", "HARVESTED_EMPTY") == "HARVESTED_EMPTY"
    # third consecutive zero-yield failure on the same version dead-letters
    assert db.record_result("org/y", "physics", "downloads", "s1", "d1", "HARVESTED_EMPTY") == "YIELD_EXHAUSTED"
    assert db.record_result("org/z", "physics", "downloads", "s1", "d1",
                            "HARVESTED", records_saved=2) == "HARVESTED"
    db.close()


def test_category_rows_ordered_scoped_and_shaped(tmp_path):
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    db.record_result("org/b", "physics", "downloads", "s1", "d1", "HARVESTED", records_saved=1)
    db.record_result("org/a", "physics", "likes", "s2", "d2", "LICENSE_BLOCKED")
    db.record_result("org/c", "java", "downloads", "s3", "d3", "GEMMA_ERROR")

    rows = db.category_rows("physics")
    db.close()

    assert [r["dataset_id"] for r in rows] == ["org/a", "org/b"]  # ordered, scoped
    assert rows[0]["license"] is None
    assert set(rows[0]) == set(gh._dataset_row_dict(
        ("org/a", "physics", "likes", "s2", "d2", None, "LICENSE_BLOCKED", 0, 0, "{}", 0, None, "t")
    ))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
