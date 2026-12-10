"""Regression tests for remediation R-8 (license capture & allowlist).

Covers AUDIT_REPORT finding H-4 (no license/provenance capture: NC or
research-only licensed data could enter the training corpus with no audit
trail) and the plan §3 R-8 brief:

- Discovery enrichment: list_datasets is called with
  expand=["cardData", "gated", "lastModified", "sha"] (live-verified on the
  installed hub 1.33.0: `expand=["license"]` is a server-side 400 and
  expand-less list responses carry card_data=None). The task row's
  "expand=[\"license\"]" wording is realized as cardData -> card_data.license.
- Mock compatibility (fenced-suite contract): every call site that lacks
  the expand kwarg raises TypeError on the enriched attempt; the harvest
  must fall back to the plain call and degrade to license-unknown.
- LICENSE_BLOCKED: terminal-for-this-version (skipped until the upstream
  (sha, last_modified) pair changes), recorded pre-stream/pre-LLM, never
  consuming the R-5 attempts streak; pre-row-loop family (never purges).
- State DB: `license` column (nullable) via SCHEMA_VERSION 3 -> 4 on the
  PRAGMA user_version path; dataset_row exposes it for R-9's manifest work.
- Config: license_allowlist (fnmatch, case-insensitive; multi-license
  datasets pass only when every listed license passes) +
  license_missing_policy (allow|block); missing keys -> permissive
  defaults.

No network access: ask_gemma_schema_map is monkeypatched; the `datasets`
package is never imported.
"""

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


VALID_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}

REJECT_MAP = {
    "accept": False,
    "reason": "irrelevant image-only dataset",
    "header_col": None,
    "target_col": None,
    "test_col": None,
    "is_raw_code_file": False,
}

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"
CODE_B = "def sub(a, b):\n    \"\"\"Subtract b from a.\"\"\"\n    return a - b\n"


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
    license: Any = None  # direct attribute (future hub versions / doubles)
    card_data: Any = None  # DatasetCardData-like object, or plain mapping


class _EnrichedAPI:
    """hub-1.x-shaped double: accepts expand and records the requests."""

    def __init__(self, items: List[_DS]):
        self.items = items
        self.expand_calls: List[tuple] = []

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        self.expand_calls.append((sort, tuple(expand or ())))
        return self.items if sort == "downloads" else []


class _RecordingPlainAPI:
    """
    Fenced-suite semantics, instrumented: accepts **kwargs but reproduces
    the fenced MockHfApi contract by raising TypeError when expand is
    passed — so the enriched ATTEMPT is observable while the fallback is
    exercised.
    """

    def __init__(self, items: List[_DS]):
        self.items = items
        self.enriched_attempts = 0
        self.plain_calls = 0

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = 40,
                      **kwargs: Any) -> List[_DS]:
        if "expand" in kwargs:
            self.enriched_attempts += 1
            raise TypeError("list_datasets() got an unexpected keyword argument 'expand'")
        self.plain_calls += 1
        return self.items if sort == "downloads" else []


class _FencedAPI:
    """EXACT fenced MockHfApi signature: no expand kwarg, no **kwargs."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: str, sort: str, limit: int = 40) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str, allowlist: Optional[List[str]] = None,
         missing_policy: Optional[str] = None) -> Dict[str, Any]:
    cfg = {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1", "api_key": "local"},
    }
    if allowlist is not None:
        cfg["license_allowlist"] = allowlist
    if missing_policy is not None:
        cfg["license_missing_policy"] = missing_policy
    return cfg


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _spy_schema_map(monkeypatch: pytest.MonkeyPatch, schema_map: Dict[str, Any]) -> Dict[str, int]:
    calls = {"llm": 0}

    def spy(**kwargs: Any) -> Dict[str, Any]:
        calls["llm"] += 1
        return dict(schema_map)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", spy)
    return calls


def _loader(rows: Optional[List[Dict[str, Any]]], calls: Optional[Dict[str, int]] = None) -> Any:
    materialized = list(rows or [])

    def _load(ds_id: str, split: str = "train", streaming: bool = True):
        if calls is not None:
            calls["loader"] += 1
        return iter(list(materialized))

    return _load


def _corpus_codes(out_dir: Path) -> List[str]:
    """full_code of every materialized corpus record (train + eval)."""
    codes: List[str] = []
    for side in ("train", "eval"):
        path = out_dir / f"{side}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                codes.append(json.loads(line)["full_code"])
    return codes


def _staging_file(out_dir: Path, ds_id: str, sha: str, code: str) -> Path:
    record = {
        "domain": "physics",
        "header": "h",
        "full_code": code,
        "unit_tests": [],
        "source_dataset": ds_id,
        "sha": sha,
        "harvested_at": "2026-01-01T00:00:00+00:00",
    }
    path = out_dir / "staging" / f"{gh._staging_stem(ds_id)}@{sha}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    return path


# ------------------------------------------------- (a) blocked -> pre-LLM skip


def test_blocked_license_skips_pre_llm_and_pre_stream(tmp_path, monkeypatch):
    """The audit's headline case: an NC-licensed dataset must never spend a
    stream-open or LLM call."""
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    stream_calls = {"loader": 0}
    db = _db(tmp_path, "block")
    cfg = _cfg(tmp_path, "block", allowlist=["mit", "apache-2.0"])
    ds = _DS("org/nc-ds", "sha1", "2026-01-01", card_data=_Card("cc-by-nc-4.0"))

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}], stream_calls),
    )

    assert llm_calls["llm"] == 0  # zero LLM calls
    assert stream_calls["loader"] == 0  # zero stream rows consumed
    row = db.dataset_row("org/nc-ds", "physics")
    assert row["status"] == "LICENSE_BLOCKED"
    assert len(row["status"]) <= 64  # M-6 bound
    assert row["license"] == "cc-by-nc-4.0"  # captured for the audit trail
    assert row["records_saved"] == 0
    assert res["datasets_harvested"] == 0
    payload = json.loads(row["schema_json"])
    assert "cc-by-nc-4.0" in payload["reason"]
    db.close()


def test_blocked_license_reason_is_bounded(tmp_path, monkeypatch):
    db = _db(tmp_path, "longlic")
    cfg = _cfg(tmp_path, "longlic", allowlist=["mit"])
    giant_license = "z" * 600
    ds = _DS("org/giant", "sha1", "2026-01-01", card_data=_Card(giant_license))
    _spy_schema_map(monkeypatch, VALID_MAP)

    harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    row = db.dataset_row("org/giant", "physics")
    assert row["status"] == "LICENSE_BLOCKED"
    assert len(row["license"]) == gh._LICENSE_MAX_CHARS  # capped, bounded
    payload = json.loads(row["schema_json"])
    assert len(payload["reason"]) <= 500
    db.close()


# ------------------------------------------- (b) allowed proceeds; license kept


def test_allowed_license_proceeds_normally(tmp_path, monkeypatch):
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "allow")
    cfg = _cfg(tmp_path, "allow", allowlist=["mit", "bsd-*"])
    ds = _DS("org/fine", "sha1", "2026-01-01", card_data=_Card("mit"))

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )

    assert llm_calls["llm"] == 1
    assert res["datasets_harvested"] == 1
    row = db.dataset_row("org/fine", "physics")
    assert row["status"] == "HARVESTED"
    assert row["license"] == "mit"
    payload = json.loads(row["schema_json"])
    assert "license_warning" not in payload  # known license -> no warning
    db.close()


def test_license_recorded_on_every_status_family(tmp_path, monkeypatch):
    """Requirement: license lands on EVERY recording, not just HARVESTED."""
    db = _db(tmp_path, "everystatus")
    cfg = _cfg(tmp_path, "everystatus", allowlist=["mit"])
    spy_calls = {"llm": 0}

    def replying_spy(**kwargs: Any) -> Dict[str, Any]:
        spy_calls["llm"] += 1
        return dict(REJECT_MAP)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", replying_spy)
    items = [
        _DS("org/rejected", "shaR", "2026-01-01", card_data=_Card("mit")),
        _DS("org/empty", "shaE", "2026-01-01", card_data=_Card("mit")),
    ]

    def per_ds_loader(ds_id: str, split: str = "train", streaming: bool = True):
        # org/rejected previews a row (-> LLM -> REJECTED_BY_GEMMA);
        # org/empty streams nothing (-> EMPTY_DATASET before the LLM)
        return iter([{"content": CODE_A}] if ds_id == "org/rejected" else [])

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI(items),
        db,
        dataset_loader=per_ds_loader,
    )
    assert res["datasets_rejected"] == 1
    assert spy_calls["llm"] == 1
    assert db.dataset_row("org/rejected", "physics")["status"] == "REJECTED_BY_GEMMA"
    assert db.dataset_row("org/rejected", "physics")["license"] == "mit"
    assert db.dataset_row("org/empty", "physics")["status"] == "EMPTY_DATASET"
    assert db.dataset_row("org/empty", "physics")["license"] == "mit"
    db.close()


# --------------------------------------------------- (c) matching semantics


@pytest.mark.parametrize(
    "license_value,expected",
    [
        ("mit", True),
        ("MIT", True),  # case-insensitive
        ("Apache-2.0", True),
        ("bsd-3-clause", True),  # wildcard
        ("BSD-2-Clause", True),
        ("cc-by", True),  # exact pattern, no wildcard
        ("cc-by-4.0", True),  # explicit version pattern
        ("cc-by-sa", True),  # exact pattern
        ("cc-by-sa-4.0", True),  # versioned share-alike via cc-by-sa-*
        ("cc-by-nc-4.0", False),  # NC blocked under the narrowed patterns
        ("cc-by-nd-4.0", False),  # ND blocked
        ("cc-by-nc-sa-4.0", False),  # NC combinations blocked
        ("cc-by-2.0", False),  # not in the explicit list — deliberate strictness
        ("gpl-3.0", False),
        ("cc-by-4.0 | mit", True),  # multi-license: every part passes
        ("cc-by-4.0 | gpl-3.0", False),  # one disallowed part blocks
        ("", False),  # defensive: empty never matches
    ],
)
def test_license_matching_wildcards_and_case(license_value, expected):
    allowlist = ["mit", "apache-2.0", "bsd-*", "cc-by", "cc-by-3.0", "cc-by-4.0", "cc-by-sa", "cc-by-sa-*"]
    assert gh._license_allowed(license_value, allowlist) is expected


@pytest.mark.parametrize(
    "license_value,expected",
    [
        ("mit", True),
        ("MIT", True),
        ("Apache-2.0", True),
        ("bsd-3-clause", True),
        ("BSD-2-Clause", True),
        ("cc-by", True),  # attribution accepted
        ("cc-by-3.0", True),
        ("cc-by-4.0", True),
        ("cc-by-sa", True),  # share-alike accepted
        ("cc-by-sa-4.0", True),  # versioned share-alike via cc-by-sa-*
        ("cc0-1.0", True),
        ("CC0-1.0", True),
        ("public-domain", True),
        ("unlicense", True),
        ("other", True),
        ("cc-by-nc-4.0", False),  # NC blocked by the narrowed default
        ("cc-by-nd-4.0", False),  # ND blocked
        ("cc-by-nc-sa-4.0", False),  # NC combinations blocked
        ("cc-by-2.0", False),  # not in the explicit list — deliberate strictness
        ("gpl-3.0", False),
        ("agpl-3.0", False),
        ("cc-by-nc-4.0 | gpl-3.0", False),
        ("unknown-custom-license", False),
    ],
)
def test_default_allowlist_composition(license_value, expected):
    """The owner-narrowed default (2026-11-27, qa_qc/cycle_log.md): CC-BY
    (attribution) and CC-BY-SA (share-alike) pass; NC/ND variants and
    combinations are BLOCKED out of the box, as are copyleft (GPL/AGPL)
    and unrecognized licenses."""
    assert gh._license_allowed(license_value, list(gh.DEFAULT_LICENSE_ALLOWLIST)) is expected


def test_default_policy_config_missing_keys_are_permissive(tmp_path, monkeypatch):
    """Fenced-suite config shape: no license keys at all -> defaults."""
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "defaults")
    cfg = _cfg(tmp_path, "defaults")  # no license keys
    ds = _DS("org/cc-by", "sha1", "2026-01-01", card_data=_Card("cc-by-4.0"))

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert res["datasets_harvested"] == 1  # cc-by-4.0 passes the narrowed default list (explicit pattern)
    # and gpl-3.0 is blocked by the very same default
    db2 = _db(tmp_path, "defaults2")
    ds2 = _DS("org/gpl", "sha1", "2026-01-01", card_data=_Card("gpl-3.0"))
    harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        _cfg(tmp_path, "defaults2"),
        _EnrichedAPI([ds2]),
        db2,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert db2.dataset_row("org/gpl", "physics")["status"] == "LICENSE_BLOCKED"
    assert llm_calls["llm"] == 1  # only the allowed dataset reached the LLM
    db.close()
    db2.close()


def test_default_config_blocks_nc_licensed_dataset_pre_llm(tmp_path, monkeypatch):
    """Owner ruling (2026-11-27, qa_qc/cycle_log.md): NC variants are
    excluded OUT OF THE BOX — a default-config harvest (no license keys at
    all, i.e. the pre-R-8 config shape every existing caller uses) must
    block an NC-licensed dataset before spending a stream-open or LLM
    call."""
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    stream_calls = {"loader": 0}
    db = _db(tmp_path, "defaultnc")
    cfg = _cfg(tmp_path, "defaultnc")  # NO license keys -> DEFAULT allowlist
    ds = _DS("org/nc-default", "sha1", "2026-01-01", card_data=_Card("cc-by-nc-4.0"))

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}], stream_calls),
    )
    assert llm_calls["llm"] == 0  # zero LLM calls, default config
    assert stream_calls["loader"] == 0  # zero stream rows consumed
    assert res["datasets_harvested"] == 0
    row = db.dataset_row("org/nc-default", "physics")
    assert row["status"] == "LICENSE_BLOCKED"
    assert row["license"] == "cc-by-nc-4.0"  # provenance kept for the audit trail
    db.close()


# ----------------------------------------------- (d) missing-license policies


def test_missing_license_allow_policy_proceeds_with_warning(tmp_path, monkeypatch):
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "missallow")
    cfg = _cfg(tmp_path, "missallow", allowlist=["mit"], missing_policy="allow")
    # no license published: card_data present but license None
    ds = _DS("org/nolic", "sha1", "2026-01-01", card_data=_Card(None))

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert res["datasets_harvested"] == 1  # proceeds
    assert llm_calls["llm"] == 1
    row = db.dataset_row("org/nolic", "physics")
    assert row["license"] is None  # nothing captured
    payload = json.loads(row["schema_json"])
    assert "license_missing_policy=allow" in payload["license_warning"]
    db.close()


def test_missing_license_block_policy_blocks(tmp_path, monkeypatch):
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    stream_calls = {"loader": 0}
    db = _db(tmp_path, "missblock")
    cfg = _cfg(tmp_path, "missblock", allowlist=["mit"], missing_policy="block")
    # NO card_data at all (plain discovery object / fallback discovery)
    ds = _DS("org/opaque", "sha1", "2026-01-01")

    harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}], stream_calls),
    )
    assert llm_calls["llm"] == 0
    assert stream_calls["loader"] == 0
    row = db.dataset_row("org/opaque", "physics")
    assert row["status"] == "LICENSE_BLOCKED"
    assert row["license"] is None
    payload = json.loads(row["schema_json"])
    assert "license_missing_policy=block" in payload["reason"]
    db.close()


# --------------------------------------------- (e) expand fallback (mock traps)


def test_enriched_call_requests_carddata_plus_contract_properties():
    """expand must request cardData (the ONLY license carrier on hub 1.x,
    live-verified: expand=["license"] is a server-side 400) PLUS the
    discovery contract fields (dropping them would break gated filtering
    and version tracking: the Hub returns only the listed properties) PLUS
    "tags" (HANDOFF-1: with cardData expanded the Hub answers tags: None,
    so the descriptor/filter would be blind without it)."""
    api = _EnrichedAPI([])
    list(gh._list_datasets_enriched(api, "physics", "downloads", 10))
    assert api.expand_calls == [
        ("downloads", ("cardData", "gated", "lastModified", "sha", "tags"))
    ]


def test_list_datasets_enriched_falls_back_on_binding_type_error():
    """The exact fenced-suite signature (no expand kwarg, no **kwargs)
    raises a binding-level TypeError on the enriched attempt; the helper
    must retry the plain call and succeed."""
    api = _FencedAPI([_DS("org/a", "sha1", "2026-01-01")])
    result = list(gh._list_datasets_enriched(api, "physics", "downloads", 10))
    assert [ds.id for ds in result] == ["org/a"]


def test_expand_typeerror_fallback_end_to_end_with_recording_mock(tmp_path, monkeypatch):
    """Instrumented fenced-contract mock: the enriched call is ATTEMPTED,
    raises TypeError, and the plain retry completes the harvest; the
    dataset degrades to license-unknown -> allow policy."""
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "fallback")
    cfg = _cfg(tmp_path, "fallback", allowlist=["mit"])  # mit-only allowlist
    api = _RecordingPlainAPI([_DS("org/plain", "sha1", "2026-01-01")])

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        api,
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert api.enriched_attempts >= 1  # the enriched call WAS attempted
    assert api.plain_calls >= 1  # and the fallback engaged
    assert res["datasets_harvested"] == 1  # license unknown -> policy allow
    assert llm_calls["llm"] == 1  # the harvest completed through the LLM path
    row = db.dataset_row("org/plain", "physics")
    assert row["license"] is None
    payload = json.loads(row["schema_json"])
    assert "license_warning" in payload  # marker recorded
    db.close()


def test_fenced_mock_signature_harvest_end_to_end(tmp_path, monkeypatch):
    """The byte-identity fenced MockHfApi (search/sort/limit only) is the
    canonical compatibility vehicle: the whole two-pass flow must complete
    exactly as the fenced suite expects, with license unknown throughout."""
    llm_calls = _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "fenced")
    cfg = _cfg(tmp_path, "fenced")
    ds = _DS("org/py-scripts", "sha_v1", "2026-11-01")
    api = _FencedAPI([ds])

    cat_cfg = {"search_query": "python code", "modality": "code"}
    res1 = harvest_category(
        "python", cat_cfg, cfg, api, db, dataset_loader=_loader([{"content": CODE_A}])
    )
    assert res1["datasets_harvested"] == 1
    assert llm_calls["llm"] == 1
    row = db.dataset_row("org/py-scripts", "python")
    assert row["license"] is None
    assert "license_warning" in json.loads(row["schema_json"])

    # re-run at the same version: skipped, row untouched
    res2 = harvest_category(
        "python", cat_cfg, cfg, api, db, dataset_loader=_loader([{"content": CODE_A}])
    )
    assert res2["datasets_skipped"] == 1
    db.close()


# ------------------------------------------- (f) R-5 taxonomy integration


def test_license_blocked_is_version_stable_and_version_change_reenables(tmp_path, monkeypatch):
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "vstable")
    cfg = _cfg(tmp_path, "vstable", allowlist=["mit"])
    stream_calls = {"loader": 0}

    blocked = _DS("org/lic", "sha1", "2026-01-01", card_data=_Card("gpl-3.0"))
    harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([blocked]),
        db,
        dataset_loader=_loader([{"content": CODE_A}], stream_calls),
    )
    assert db.dataset_row("org/lic", "physics")["status"] == "LICENSE_BLOCKED"

    # same version: skipped outright (no second recording, no stream)
    assert db.needs_harvest("org/lic", "physics", "sha1", "2026-01-01") is False
    reblocked = _DS("org/lic", "sha1", "2026-01-01", card_data=_Card("gpl-3.0"))
    res2 = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([reblocked]),
        db,
        dataset_loader=_loader([{"content": CODE_A}], stream_calls),
    )
    assert res2["datasets_skipped"] == 1
    assert stream_calls["loader"] == 0  # never re-opened

    # ANY upstream version change re-enables (like REJECTED_BY_GEMMA)
    assert db.needs_harvest("org/lic", "physics", "sha2", "2026-02-01") is True
    # ...and if the new version is allowed, the harvest proceeds normally
    allowed = _DS("org/lic", "sha2", "2026-02-01", card_data=_Card("mit"))
    res3 = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([allowed]),
        db,
        dataset_loader=_loader([{"content": CODE_A}], stream_calls),
    )
    assert res3["datasets_harvested"] == 1
    row = db.dataset_row("org/lic", "physics")
    assert row["status"] == "HARVESTED"
    assert row["license"] == "mit"
    db.close()


def test_license_blocked_never_consumes_attempts_streak(tmp_path):
    """A policy decision is not a failure: repeated LICENSE_BLOCKED
    recordings never increment attempts nor arm a backoff timer."""
    db = _db(tmp_path, "streak")
    for _ in range(5):
        db.record_result("org/b", "physics", "downloads", "sha1", "2026-01-01", "LICENSE_BLOCKED")
        status, attempts, next_eligible = db.conn.execute(
            "SELECT status, attempts, next_eligible_at FROM harvested_datasets WHERE dataset_id='org/b'"
        ).fetchone()
        assert status == "LICENSE_BLOCKED"
        assert attempts == 0  # never consumed
        assert next_eligible is None  # no timer: not the backoff family
    assert db.needs_harvest("org/b", "physics", "sha1", "2026-01-01") is False

    # like every non-failure outcome (R-5 rule), it RESETS a prior streak
    db.record_result("org/c", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    db.record_result("org/c", "physics", "downloads", "sha1", "2026-01-01", "LICENSE_BLOCKED")
    _, attempts, _ = db.conn.execute(
        "SELECT status, attempts, next_eligible_at FROM harvested_datasets WHERE dataset_id='org/c'"
    ).fetchone()
    assert attempts == 0  # reset, consistent with REJECTED_BY_GEMMA
    db.close()


def test_license_blocked_is_a_known_terminal_status():
    assert "LICENSE_BLOCKED" in gh.TERMINAL_STATUSES
    assert "LICENSE_BLOCKED" in gh._KNOWN_STATUS_CODES  # R-5 extension point
    # short bounded code (M-6)
    assert len("LICENSE_BLOCKED") <= 64


def test_license_blocked_never_purges_staging(tmp_path, monkeypatch):
    """Pre-row-loop family (R-5 taxonomy): a blocked dataset's last good
    version stays staged and materialized; a decoy foreign-sha staging file
    is likewise untouchable (the row-loop purge never runs for it)."""
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "purge")
    cfg = _cfg(tmp_path, "purge", allowlist=["mit"])
    out = tmp_path / "out-purge" / "physics"

    # v1: allowed license -> staged + materialized
    v1 = _DS("org/ds", "sha1", "2026-01-01", card_data=_Card("mit"))
    harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([v1]),
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert (out / "staging" / f"{gh._staging_stem('org/ds')}@sha1.jsonl").exists()

    # v2: upstream flips to a disallowed license -> LICENSE_BLOCKED
    v2 = _DS("org/ds", "sha2", "2026-02-01", card_data=_Card("gpl-3.0"))
    res2 = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([v2]),
        db,
        dataset_loader=_loader([{"content": CODE_B}]),
    )
    row = db.dataset_row("org/ds", "physics")
    assert row["status"] == "LICENSE_BLOCKED"
    assert res2["datasets_harvested"] == 0

    # decoy: a superseded-LOOKING staging file at a foreign sha
    _staging_file(out, "org/ds", "sha9", CODE_B)

    # re-run at the blocked version: skipped; NOTHING is purged
    res3 = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([v2]),
        db,
        dataset_loader=_loader([{"content": CODE_B}]),
    )
    assert res3["datasets_skipped"] == 1
    names = {p.name for p in (out / "staging").glob("*.jsonl")}
    assert f"{gh._staging_stem('org/ds')}@sha1.jsonl" in names  # last good version
    assert f"{gh._staging_stem('org/ds')}@sha9.jsonl" in names  # decoy untouched
    assert any(code.strip() == CODE_A.strip() for code in _corpus_codes(out))
    db.close()


# ------------------------------------------------- (g) schema migration 3 -> 4


_PRE_R8_SCHEMA = """
CREATE TABLE harvested_datasets (
    dataset_id TEXT NOT NULL,
    category TEXT NOT NULL,
    rank_source TEXT NOT NULL,
    sha TEXT,
    last_modified TEXT,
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


def _seed_v3_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute(_PRE_R8_SCHEMA)  # schema 3: attempts + next_eligible_at, no license
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " status, records_saved, quarantined, schema_json, attempts, next_eligible_at, updated_at)"
        " VALUES ('org/legacy', 'python', 'downloads', 'shaL', '2026-01-01',"
        " 'HARVESTED', 7, 0, '{\"reason\": \"kept\"}', 0, NULL, '2026-01-01')"
    )
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " status, records_saved, quarantined, schema_json, attempts, next_eligible_at, updated_at)"
        " VALUES ('org/backoff', 'python', 'downloads', 'shaB', '2026-02-01',"
        " 'LOAD_ERROR', 0, 0, '{}', 2, NULL, '2026-02-01')"
    )
    conn.execute("PRAGMA user_version = 3")
    conn.commit()
    conn.close()


def test_migration_v3_to_v4_adds_license_column(tmp_path):
    db_path = str(tmp_path / "v3.db")
    _seed_v3_db(db_path)

    # R-13 mandated adaptation (Item-D precedent — same class as R-5's
    # own `>= 3` floor pin above): the R-13 schema_map_cache table raised
    # the live schema floor to 5, so a point-in-time `== 4` literal would
    # contradict the new mandate. This test pins the v3 -> v4 STEP (the
    # license column lands, the version-gated migration fires); the
    # floor claim is therefore `>= 4`.
    assert gh.SCHEMA_VERSION >= 4
    db = HarvesterStateDB(db_path)
    columns = [row[1] for row in db.conn.execute("PRAGMA table_info(harvested_datasets)")]
    assert "license" in columns
    assert columns.count("license") == 1  # ALTER ran exactly once
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION

    # legacy data intact; license NULL (never captured at harvest time)
    row = db.dataset_row("org/legacy", "python")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 7
    assert row["license"] is None
    assert json.loads(row["schema_json"])["reason"] == "kept"
    backoff = db.dataset_row("org/backoff", "python")
    assert backoff["status"] == "LOAD_ERROR"
    assert backoff["attempts"] == 2
    assert backoff["license"] is None

    # semantics preserved: HARVESTED same-version skips; upsert fills license
    assert db.needs_harvest("org/legacy", "python", "shaL", "2026-01-01") is False
    db.record_result(
        "org/legacy", "python", "downloads", "shaL", "2026-01-01", "HARVESTED",
        records_saved=7, license="mit",
    )
    assert db.dataset_row("org/legacy", "python")["license"] == "mit"
    db.close()


def test_migration_is_idempotent_no_rerun(tmp_path):
    db_path = str(tmp_path / "v3-again.db")
    _seed_v3_db(db_path)

    db = HarvesterStateDB(db_path)  # migrates
    db.close()

    # re-open: the migration must NOT re-run (no duplicate ALTER, version
    # stays put, data still intact)
    db2 = HarvesterStateDB(db_path)
    columns = [row[1] for row in db2.conn.execute("PRAGMA table_info(harvested_datasets)")]
    assert columns.count("license") == 1
    assert db2.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
    assert db2.dataset_row("org/legacy", "python")["status"] == "HARVESTED"
    assert db2.dataset_row("org/legacy", "python")["records_saved"] == 7
    db2.close()


def test_fresh_db_created_at_schema_v4(tmp_path):
    db = _db(tmp_path, "fresh")
    columns = {row[1] for row in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    assert "license" in columns
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
    db.record_result(
        "org/new", "physics", "downloads", "sha1", "2026-01-01", "HARVESTED",
        records_saved=1, license="mit",
    )
    row = db.dataset_row("org/new", "physics")
    assert row["license"] == "mit"
    db.close()


# --------------------------------------------- (h) extraction & config units


@pytest.mark.parametrize(
    "ds_kwargs,expected",
    [
        ({"license": "mit"}, "mit"),  # direct attribute
        ({"license": "  Apache-2.0  "}, "Apache-2.0"),  # trimmed
        ({"card_data": _Card("cc-by-4.0")}, "cc-by-4.0"),  # hub 1.x shape
        ({"card_data": {"license": "mit"}}, "mit"),  # mapping-shaped double
        ({"card_data": _Card(["cc-by-sa-4.0", "mit"])}, "cc-by-sa-4.0 | mit"),  # multi-license
        ({"card_data": _Card(["cc-by-sa-4.0", None, ""])} , "cc-by-sa-4.0"),  # junk entries skipped
        ({"card_data": _Card(None)}, None),  # card without a license
        ({"card_data": _Card("")}, None),
        ({}, None),  # plain discovery object, nothing published
        ({"license": ""}, None),  # empty direct attr falls through to card_data
    ],
)
def test_extract_dataset_license_variants(ds_kwargs, expected):
    ds = _DS("org/x", "sha1", "2026-01-01", **ds_kwargs)
    assert gh._extract_dataset_license(ds) == expected


def test_extract_license_caps_untrusted_card_blobs():
    giant = _DS("org/x", "sha1", "2026-01-01", card_data=_Card("z" * 600))
    stored = gh._extract_dataset_license(giant)
    assert stored is not None
    assert len(stored) == gh._LICENSE_MAX_CHARS


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, None),  # missing key -> module default (asserted inside)
        (["mit", "bsd-*"], ["mit", "bsd-*"]),
        (["mit", "  apache-2.0  ", ""], ["mit", "apache-2.0"]),  # trimmed, empties dropped
        ("mit", ["mit"]),  # a bare string is one pattern
        ([], None),  # explicitly empty -> fail-open default
        (42, None),  # junk -> default (R-9 validates)
    ],
)
def test_license_allowlist_from_config(raw, expected):
    result = gh._license_allowlist_from_config(raw)
    if expected is None:
        assert result == list(gh.DEFAULT_LICENSE_ALLOWLIST)
    else:
        assert result == expected


def test_missing_policy_value_is_case_and_whitespace_insensitive(tmp_path, monkeypatch):
    """'BLOCK' with stray case/whitespace must engage the block policy."""
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "policycase")
    cfg = _cfg(tmp_path, "policycase", missing_policy="  BLOCK  ")
    ds = _DS("org/opaque", "sha1", "2026-01-01")  # no license published

    harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _EnrichedAPI([ds]),
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert db.dataset_row("org/opaque", "physics")["status"] == "LICENSE_BLOCKED"
    db.close()


def test_categories_yaml_carries_documented_license_config():
    yaml = pytest.importorskip("yaml")
    repo_root = Path(__file__).resolve().parents[1]
    cfg = yaml.safe_load((repo_root / "categories.yaml").read_text(encoding="utf-8"))
    harvester = cfg["harvester"]
    assert harvester["license_allowlist"] == list(gh.DEFAULT_LICENSE_ALLOWLIST)
    assert harvester["license_missing_policy"] == gh.DEFAULT_LICENSE_MISSING_POLICY


if __name__ == "__main__":
    raise SystemExit("Run via pytest")
