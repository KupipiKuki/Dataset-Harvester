"""Regression tests for LIVE-4 + DOC-2 (post-closure live work items).

LIVE-4 (LIVE_WORK_PLAN.md: "Warn when every rank source returns zero
candidates (silent `datasets_checked: 0`)"; live/LIVE_RUN_NOTES.md
2026-11-30 finding 3): the shipped `power_systems` query
"power systems grid" matched NOTHING on the Hub, and the run reported
`datasets_checked: 0`, `discovery_errors: []`, exit 0 — a silent no-op
that hid a config bug for a whole production pass. The fix, inside
harvest_category directly after the all-sources-failed RuntimeError (M-3)
and before the staging heal: when `candidates` is empty, ONE LOG.warning
names the category and the exact search_query with an actionable
"check search_query" hint (any partial discovery_errors ride the same
line), and the sparse summary flag `discovery_empty` is set — ONLY in
this case, so normal runs keep the existing summary key set. Exit code,
the 11-status taxonomy and discovery_errors semantics are untouched;
nothing is raised.

DOC-2 (live/LIVE_RUN_NOTES.md 2026-11-30 finding 2): the per-dataset
`quarantined` counter sums freshness-failure EVENTS, while the
materialized quarantine.jsonl is a content-deduped work queue
(_compact_category dedups by sha256(full_code)) — LIVE-2 measured
6,680 events -> 4,745 unique records. The fix adds
_QUARANTINE_SEMANTICS_NOTE next to the existing semantics notes and
emits "quarantine_semantics" in BOTH manifest writers (harvest and
--revise).

Pinned here (C1-C6): the zero-candidate warning surface (exactly one
line, category + query + hint, partial-outage variant), the non-empty
and all-fail neighbors staying flag-free / raise-only, and both
manifests carrying the note with its dedup/queue/events semantics.

No network access; the `datasets` package is never imported (the tests
pass dataset_loader doubles / monkeypatch the seams run() consults).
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

VALID_MAP = {
    "accept": True,
    "reason": "raw python source",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": True,
}


# ------------------------------------------------------------ local fixtures
# Mirrored from tests/test_remediation_r12.py (the suite's mirrored-not-
# imported convention): the smallest doubles that drive the discovery
# phase through fetch_top_datasets' real machinery.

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


class _ZeroResultsAPI:
    """Every rank source ANSWERS (a fetch_top_datasets SUCCESS) with zero
    results — the healthy-but-thin-catalog shape behind the LIVE-4
    finding (the shipped power_systems query matched nothing)."""

    def list_datasets(self, search: Any = None, sort: Any = None,
                      limit: Any = None, expand: Optional[List[str]] = None) -> List[Any]:
        return []


class _OutageAPI:
    """Raises for the sorts in fail_sorts (the simulated Hub outage); the
    remaining sorts answer SUCCESSFULLY with zero results. The fail_sorts
    size selects the branch boundary: 0-of-3 failed = the pure LIVE-4
    shape (C1), 1-of-3 = partial outage + zero candidates (C2), 2-of-3 =
    still the LIVE-4 branch (C4 contrast leg), 3-of-3 = the M-3 loud
    abort, which fires before LIVE-4 ever runs (C4)."""

    def __init__(self, fail_sorts: "frozenset[str]"):
        self.fail_sorts = fail_sorts

    def list_datasets(self, search: Any = None, sort: Any = None,
                      limit: Any = None, expand: Optional[List[str]] = None) -> List[Any]:
        if sort in self.fail_sorts:
            raise RuntimeError("429 Too Many Requests (simulated outage)")
        return []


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
        "local_llm": {
            "model": "gemma3:12b",
            "base_url": "http://127.0.0.1:1/v1",
            "api_key": "local",
        },
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _patch_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Canned Gemma verdict (no network)."""

    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))


def _write_config(tmp_path: Path) -> str:
    """JSON-as-YAML config file (run() parses it with yaml.safe_load)."""
    doc = {
        "harvester": {
            "top_k": 20,
            "max_samples_per_dataset": 2,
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
        },
        "categories": {"python": {"search_query": "python code", "modality": "code"}},
    }
    path = tmp_path / "categories.yaml"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return str(path)


def _read_manifest(tmp_path: Path) -> Dict[str, Any]:
    path = tmp_path / "out" / "harvest_manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _zero_candidate_lines(out: str) -> List[str]:
    """The console lines carrying the LIVE-4 marker substring."""
    return [line for line in out.splitlines() if "ZERO candidates" in line]


# =================================================================== LIVE-4


def test_zero_candidates_warn_once_and_set_flag(tmp_path, capsys):
    """C1: every source answers EMPTY (healthy Hub, no-match query) ->
    exactly ONE WARNING naming the category, the query and the actionable
    check-search_query hint; the sparse discovery_empty flag is True; no
    exception; the rest of the summary stays at its zero baselines."""
    gh._configure_console_logging()  # bind the console handler to capsys
    db = _db(tmp_path, "zero")

    res = harvest_category(
        "power_systems",
        {"search_query": "power systems grid", "modality": "code"},
        _cfg(tmp_path, "zero"),
        _ZeroResultsAPI(),
        db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
    )

    out = capsys.readouterr().out
    lines = _zero_candidate_lines(out)
    assert len(lines) == 1  # exactly one warning line, not a per-source burst
    assert "power_systems" in lines[0]
    assert "power systems grid" in lines[0]
    assert "check search_query" in lines[0]
    assert res["discovery_empty"] is True
    # summary otherwise zeros: the flag is the ONLY key set beyond baseline
    for key in (
        "datasets_checked",
        "datasets_skipped",
        "datasets_harvested",
        "datasets_rejected",
        "train_rows",
        "eval_rows",
        "quarantined",
        "duplicates_skipped",
        "cross_category_duplicates",
        "datasets_dup_only",
        "schema_invalid",
        "harvested_empty",
        "yield_exhausted",
        "error_exhausted",
        "license_blocked",
        "schema_cache_hits",
        "schema_cache_misses",
    ):
        assert res[key] == 0, key
    assert res["staging_warnings"] == []
    assert res["discovery_errors"] == []  # healthy Hub: zero results != failure
    db.close()


def test_zero_candidates_partial_outage_still_warns(tmp_path, capsys):
    """C2: one source errors while the answering sources return zero ->
    the WARNING still fires (with the partial errors riding the line) and
    the flag is still set, while discovery_errors keeps listing that
    source (its semantics are unchanged by LIVE-4)."""
    gh._configure_console_logging()
    db = _db(tmp_path, "partial")

    res = harvest_category(
        "python",
        {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "partial"),
        _OutageAPI(fail_sorts=frozenset({"likes"})),
        db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
    )

    assert res["discovery_empty"] is True
    assert len(res["discovery_errors"]) == 1
    assert res["discovery_errors"][0].startswith("likes: RuntimeError: 429")
    out = capsys.readouterr().out
    lines = _zero_candidate_lines(out)
    assert len(lines) == 1
    assert "check search_query" in lines[0]
    assert "likes: RuntimeError: 429" in lines[0]  # partial errors ride the line
    assert res["datasets_checked"] == 0
    db.close()


def test_nonempty_candidates_no_warning_no_flag(tmp_path, monkeypatch, capsys):
    """C3: a normal (non-empty) discovery keeps the pre-change surface —
    no zero-candidate WARNING and the sparse flag key is absent entirely.
    The CONTRAST leg runs first (the zero-result Hub shape, same
    fixtures/config) so the negative is not vacuous: the branch exists
    and warns+flags for empty discovery, and the non-empty call below
    provably differs from it."""
    gh._configure_console_logging()
    _patch_llm(monkeypatch)
    db = _db(tmp_path, "nonempty")
    cat_cfg = {"search_query": "q", "modality": "code"}
    loader = lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}])

    # contrast leg: same category, zero-result Hub -> warned + flagged
    res_zero = harvest_category(
        "python", cat_cfg, _cfg(tmp_path, "nonempty"), _ZeroResultsAPI(), db,
        dataset_loader=loader,
    )
    assert res_zero["discovery_empty"] is True  # fails on the pre-fix module
    capsys.readouterr()  # drop the contrast leg's output

    res = harvest_category(
        "python", cat_cfg, _cfg(tmp_path, "nonempty"),
        _EnrichedAPI([_DS("org/a", "sha1", "2026-01-01")]), db,
        dataset_loader=loader,
    )

    out = capsys.readouterr().out
    assert _zero_candidate_lines(out) == []
    assert "discovery_empty" not in res  # sparse: normal runs keep the key set
    assert res["discovery_errors"] == []
    assert res["datasets_checked"] == 1  # the harvest itself proceeded
    db.close()


def test_all_sources_fail_still_raises_without_warning(tmp_path, capsys):
    """C4: ALL sources failing stays the M-3 loud abort, byte-for-byte
    unchanged in behavior: the RuntimeError fires BEFORE the LIVE-4 branch
    (that branch is for ANSWERING-but-empty sources), so no zero-candidate
    WARNING is emitted and no flag is ever set. The CONTRAST leg runs
    first — two of three sources failed and the survivor answered with
    zero results, which is STILL the LIVE-4 branch (warn + flag, no
    raise) — so the raises assertion below pins the 2-of-3 vs 3-of-3
    branch boundary, not an accidental pass-through."""
    gh._configure_console_logging()
    db = _db(tmp_path, "allfail")
    cat_cfg = {"search_query": "q", "modality": "code"}
    loader = lambda ds_id, split="train", streaming=True: iter([])

    # contrast leg: 2-of-3 failed, one ANSWERING source with zero results
    # -> the LIVE-4 branch (flag set), NOT the abort
    res = harvest_category(
        "python", cat_cfg, _cfg(tmp_path, "allfail"),
        _OutageAPI(fail_sorts=frozenset({"downloads", "likes"})), db,
        dataset_loader=loader,
    )
    assert res["discovery_empty"] is True  # fails on the pre-fix module
    assert len(res["discovery_errors"]) == 2
    capsys.readouterr()  # drop the contrast leg's output

    with pytest.raises(RuntimeError) as excinfo:
        harvest_category(
            "python", cat_cfg, _cfg(tmp_path, "allfail"),
            # both trending spellings must fail: the 0.x camelCase retry
            # would otherwise answer and downgrade the abort to 2-of-3
            # (the r12 all-fail pattern)
            _OutageAPI(fail_sorts=frozenset({"downloads", "likes", "trending_score", "trendingScore"})),
            db,
            dataset_loader=loader,
        )
    message = str(excinfo.value)
    assert "all rank sources failed" in message
    for source in gh.RANK_SOURCES:
        assert f"{source}: RuntimeError: 429" in message
    assert _zero_candidate_lines(capsys.readouterr().out) == []
    # no dataset row was recorded: the category did no work
    assert db.dataset_row("org/x", "python") is None
    db.close()


# ==================================================================== DOC-2


def test_harvest_manifest_carries_quarantine_semantics(tmp_path, monkeypatch):
    """C5 (DOC-2): the harvest-mode manifest carries the new
    quarantine_semantics note beside the existing semantics notes, and the
    note states the event-vs-queue semantics: events summed per dataset,
    the work queue deduped by sha256(full_code), NOT queue depth, and the
    LIVE-2 anchor numbers."""
    api = _EnrichedAPI([_DS("org/a", "sha1", "2026-01-01")])
    monkeypatch.setattr(gh, "HfApi", lambda: api)
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    _patch_llm(monkeypatch)
    cfg_path = _write_config(tmp_path)

    assert gh.run(["--config", cfg_path]) == 0

    manifest = _read_manifest(tmp_path)
    assert manifest["run"]["mode"] == "harvest"
    note = manifest["quarantine_semantics"]
    assert note == gh._QUARANTINE_SEMANTICS_NOTE
    lowered = note.lower()
    assert "events" in lowered  # the counter counts events...
    assert "work queue" in lowered  # ...while quarantine.jsonl is the queue
    assert "dedup" in lowered  # ...compaction dedups it...
    assert "sha256(full_code)" in note  # ...by content hash...
    assert "not queue depth" in lowered  # ...so the counter is not depth
    assert "6,680" in note and "4,745" in note  # the LIVE-2 anchor
    # it rides beside the pre-existing notes, not replacing them
    assert manifest["scan_semantics"] == gh._SCAN_SEMANTICS_NOTE
    assert manifest["records_saved_semantics"] == gh._RECORDS_SAVED_NOTE


def test_revise_manifest_carries_quarantine_semantics(tmp_path):
    """C6 (DOC-2): the --revise manifest (the second writer) carries the
    same note — the two writers must stay symmetric."""
    cfg_path = _write_config(tmp_path)

    assert gh.run(["--config", cfg_path, "--revise"]) == 0

    manifest = _read_manifest(tmp_path)
    assert manifest["run"]["mode"] == "revise"
    assert manifest["quarantine_semantics"] == gh._QUARANTINE_SEMANTICS_NOTE
