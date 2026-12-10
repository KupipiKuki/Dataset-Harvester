"""HANDOFF-1 regression tests — HF discovery metadata + opt-in filter.

Covers the handoff acceptance criteria:

E1  "tags" is part of the expand contract (`_LICENSE_EXPAND_PROPERTIES`),
    so a discovered candidate's tags reach the descriptor helper, and the
    R-12 contract fallback (TypeError / duck-typed HTTP-400 -> the plain
    unenriched call) still degrades unchanged.

E2  `_discovery_metadata` — the PURE, TOTAL descriptor helper: derives
    {modality, task_categories, size_categories, language, format,
    has_tags} from any DatasetInfo-like object and NEVER raises —
    tags=None, non-list tags, malformed entries and doubles with no
    `.tags` attribute all degrade to the empty descriptor.

E3  default OFF: `harvest_category` without `discovery_filter` adds NO
    summary key, filters nothing, and (per the worktree diff recorded in
    qa_qc/reports/HANDOFF-1_coder_notes.md §5) produces byte-identical
    candidate ids/order/counters/outputs against 53ca89b.

E4  exact filter semantics: modals / tasks / min_size / exclude_variants,
    each with the KEEP-ON-MISSING-METADATA rule (unknown != bad; the
    camel-ai/physics shape survives modals via its matching task), and
    `discovery_filtered` counting exactly what was dropped.

E5  `validate_discovery_config` / `_load_discovery_config` — the same
    bounded-error discipline as validate_kaggle_config (exact key paths,
    bounded value reprs, one bulleted ConfigError, suppression cap), the
    harvest-mode-only CLI flag, and loud pre-work failures.

E6  scope guard: the discovery surface lives OUTSIDE the R-11 registries
    (no CONFIG_*_KEYS change) and the shipped categories.yaml stays valid.

No network access: every Hub seam is an injected double,
ask_gemma_schema_map is stubbed, and the `datasets` package is never
imported.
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


VALID_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"


@dataclass
class _Card:
    """DatasetCardData-shaped double (hub 1.x exposes .license)."""

    license: Any = None


@dataclass
class _DS:
    """DatasetInfo-like discovery double: .id/.sha/.last_modified/.tags."""

    id: str
    sha: str = "sha1"
    last_modified: str = "2026-01-01"
    gated: bool = False
    license: Any = None
    card_data: Any = None
    tags: Any = None


class _EnrichedAPI:
    """hub-1.x-shaped double: accepts expand and records the requests."""

    def __init__(self, items: List[_DS]):
        self.items = items
        self.expand_calls: List[Optional[List[str]]] = []

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        self.expand_calls.append(list(expand or ()))
        return self.items if sort == "downloads" else []


class _FencedAPI:
    """EXACT fenced MockHfApi signature: no expand kwarg, no **kwargs."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: str, sort: str, limit: int = 40) -> List[_DS]:
        return self.items if sort == "downloads" else []


class _Duck400Response:
    """Duck-typed failed response: the only thing the fallback reads."""

    status_code = 400


class _Duck400Error(Exception):
    """Duck-typed hub error carrying .response.status_code = 400."""

    response = _Duck400Response()


class _Duck400API:
    """A hub double answering the enriched call with a duck-typed HTTP-400
    (the shape _is_expand_fallback_exception retries)."""

    def __init__(self, items: List[_DS]):
        self.items = items
        self.expands_seen: List[Optional[List[str]]] = []

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        self.expands_seen.append(list(expand or ()))
        if expand:
            raise _Duck400Error("Unsupported expand option")
        return self.items if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"state-{tag}.db"),
        "license_allowlist": ["mit"],
        "license_missing_policy": "allow",
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _spy_schema_map(monkeypatch: pytest.MonkeyPatch, schema_map: Dict[str, Any]) -> Dict[str, int]:
    calls = {"llm": 0}

    def spy(**kwargs: Any) -> Dict[str, Any]:
        calls["llm"] += 1
        return dict(schema_map)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", spy)
    return calls


def _loader(rows: List[Dict[str, Any]]) -> Any:
    materialized = list(rows)

    def _load(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(materialized))

    return _load


# ============================================================== E2: descriptor


def test_descriptor_full_tags_exact_shape():
    """Every recognized namespace lands under its key, in tag order,
    duplicates collapsed, has_tags True."""
    ds = _DS(
        "org/full",
        tags=[
            "modality:text",
            "modality:document",
            "format:text",
            "size_categories:n<1K",
            "language:en",
            "language:de",
            "task_categories:text-generation",
            "task_categories:question-answering",
            "modality:text",  # duplicate collapses
            "unrelated:thing",  # unrecognized namespace ignored
        ],
    )
    assert gh._discovery_metadata(ds) == {
        "modality": ["text", "document"],
        "task_categories": ["text-generation", "question-answering"],
        "size_categories": ["n<1K"],
        "language": ["en", "de"],
        "format": ["text"],
        "has_tags": True,
    }


def test_descriptor_tags_none_and_missing_attribute():
    """tags=None (what the Hub answers under expand=[cardData] alone) and a
    double with NO .tags attribute both give the empty descriptor."""

    class Bare:  # no .tags at all — the suite's doubles
        pass

    for ds in (_DS("org/x", tags=None), Bare(), object()):
        assert gh._discovery_metadata(ds) == {
            "modality": [],
            "task_categories": [],
            "size_categories": [],
            "language": [],
            "format": [],
            "has_tags": False,
        }


def test_descriptor_empty_and_non_list_tags():
    """tags=[] and non-list tags (int/float/bool/dict/bytes/object) degrade
    to the empty descriptor — tolerated, never raised."""

    class Weird:
        tags = 42

    cases = [_DS("org/e", tags=[]), _DS("org/i", tags=7), _DS("org/f", tags=2.5),
             _DS("org/b", tags=True), _DS("org/d", tags={"modality": "text"}),
             _DS("org/y", tags=b"modality:text"), Weird(), object()]
    for ds in cases:
        assert gh._discovery_metadata(ds)["has_tags"] is False
        assert gh._discovery_metadata(ds)["modality"] == []


def test_descriptor_bare_string_tags_lenient():
    """A bare string is accepted leniently as ONE tag entry."""
    assert gh._discovery_metadata(_DS("org/s", tags="modality:text"))["modality"] == ["text"]
    # whitespace-only -> no usable tags at all
    meta = gh._discovery_metadata(_DS("org/s2", tags="   "))
    assert meta["has_tags"] is False


def test_descriptor_malformed_entries_skipped():
    """Malformed entries (non-strings, no ':', empty value, unknown prefix)
    are skipped individually; a present-but-mangled collection still
    reports has_tags=True (the hub DID answer with tags)."""
    meta = gh._discovery_metadata(
        _DS("org/m", tags=[None, 123, 4.5, b"x", {"a": 1}, "nocolon", "modality:",
                           "MODALITY:VIDEO", "task_categories: text-generation"])
    )
    assert meta == {
        "modality": ["VIDEO"],
        "task_categories": ["text-generation"],
        "size_categories": [],
        "language": [],
        "format": [],
        "has_tags": True,
    }


def test_descriptor_never_raises_on_hostile_shapes():
    """Total function: a pile of hostile tags shapes must all return the
    bounded six-key dict without raising."""
    shapes = [
        None, 0, 3.14, True, b"bytes", {"modality": "text"}, object(),
        [], ["modality:text"], [None, 1, "x"], [":", "::", "a:b:c"],
        [["nested"], ("tup:le",)], {"modality:text"}, "modality:text",
        ["modality:" + "v" * 500],
    ]
    for tags in shapes:
        meta = gh._discovery_metadata(_DS("org/h", tags=tags))
        assert set(meta) == {
            "modality", "task_categories", "size_categories", "language",
            "format", "has_tags",
        }
        assert all(isinstance(meta[k], list) for k in meta if k != "has_tags")


# =================================================================== E1: tags


def test_expand_properties_include_tags():
    """E1: the expand contract now carries tags (and still every R-8
    property: cardData/gated/lastModified/sha)."""
    assert "tags" in gh._LICENSE_EXPAND_PROPERTIES
    for prop in ("cardData", "gated", "lastModified", "sha"):
        assert prop in gh._LICENSE_EXPAND_PROPERTIES


def test_enriched_call_passes_tags_to_the_double():
    """The enriched list_datasets call observable at the seam requests
    tags — so a live hub's candidates carry their tags."""
    api = _EnrichedAPI([_DS("org/a", card_data=_Card("mit"), tags=["modality:text"])])
    list(gh._list_datasets_enriched(api, "physics", "downloads", 10))
    assert api.expand_calls == [
        ["cardData", "gated", "lastModified", "sha", "tags"]
    ]


def test_fallback_typeerror_still_plain_retry():
    """E1 (contract unchanged): the fenced no-expand signature still raises
    TypeError on the enriched attempt and the plain retry still succeeds."""
    api = _FencedAPI([_DS("org/a")])
    result = list(gh._list_datasets_enriched(api, "physics", "downloads", 10))
    assert [ds.id for ds in result] == ["org/a"]


def test_fallback_duck_typed_http400_still_plain_retry():
    """E1 (contract unchanged): a duck-typed HTTP-400 on the enriched call
    still degrades to the plain call."""
    api = _Duck400API([_DS("org/a")])
    result = list(gh._list_datasets_enriched(api, "physics", "downloads", 10))
    assert [ds.id for ds in result] == ["org/a"]
    assert api.expands_seen[0] == ["cardData", "gated", "lastModified", "sha", "tags"]
    assert api.expands_seen[1] == []


def test_fetched_candidate_tags_reach_descriptor():
    """E1: tags travel the real discovery path (fetch_top_datasets) into
    the descriptor helper."""
    api = _EnrichedAPI(
        [
            _DS("org/with-tags", card_data=_Card("mit"), tags=["modality:text",
                                                             "size_categories:1K<n<10K"]),
            _DS("org/without-tags", card_data=_Card("mit"), tags=None),
        ]
    )
    ordered = gh.fetch_top_datasets(api, search_query="physics", top_k=5)
    assert [ds.id for _, ds in ordered] == ["org/with-tags", "org/without-tags"]
    assert gh._discovery_metadata(ordered[0][1])["modality"] == ["text"]
    assert gh._discovery_metadata(ordered[0][1])["has_tags"] is True
    assert gh._discovery_metadata(ordered[1][1])["has_tags"] is False


# ================================================== E4: filter unit semantics


def _rule(**kwargs: Any) -> Dict[str, Any]:
    return gh.validate_discovery_config({"discovery": {"physics": kwargs}})["physics"]


def test_modals_keeps_matching_modality_drops_others():
    """modals: [\"text\"] keeps text (alone or combined) and drops the
    measured unusable families (modality:3d / modality:video)."""
    rule = _rule(modals=["text"])
    assert gh._candidate_passes_discovery_filter("org/a", gh._discovery_metadata(
        _DS("org/a", tags=["modality:text"])), rule)
    assert gh._candidate_passes_discovery_filter("org/b", gh._discovery_metadata(
        _DS("org/b", tags=["modality:document", "modality:text"])), rule)
    assert not gh._candidate_passes_discovery_filter("org/c", gh._discovery_metadata(
        _DS("org/c", tags=["modality:3d"])), rule)
    assert not gh._candidate_passes_discovery_filter("org/d", gh._discovery_metadata(
        _DS("org/d", tags=["modality:video", "task_categories:image-to-video"])), rule)
    # matching is case-insensitive on both sides
    assert gh._candidate_passes_discovery_filter("org/e", gh._discovery_metadata(
        _DS("org/e", tags=["MODALITY:Text"])), rule)


def test_modals_keeps_missing_modality_with_matching_task():
    """The handoff's camel-ai/physics shape: no modality tag, task
    text-generation -> survives modals: [\"text\"] via the task fallback."""
    rule = _rule(modals=["text"], tasks=["text-generation", "question-answering"])
    camel = gh._discovery_metadata(_DS("camel-ai/physics", tags=["task_categories:text-generation"]))
    assert gh._candidate_passes_discovery_filter("camel-ai/physics", camel, rule)


def test_modals_keeps_when_both_absent():
    """No modality AND no task tags at all -> kept (unknown != bad)."""
    rule = _rule(modals=["text"], tasks=["text-generation"])
    assert gh._candidate_passes_discovery_filter(
        "org/blank", gh._discovery_metadata(_DS("org/blank", tags=None)), rule
    )


def test_modals_drops_missing_modality_with_contradictory_task():
    """The task fallback is a real check: unknown modality + task metadata
    that contradicts the rule's tasks -> dropped."""
    rule = _rule(modals=["text"], tasks=["text-generation"])
    assert not gh._candidate_passes_discovery_filter(
        "org/i2v",
        gh._discovery_metadata(_DS("org/i2v", tags=["task_categories:image-to-video"])),
        rule,
    )


def test_modals_keeps_missing_modality_when_rule_has_no_tasks():
    """Documented limitation: unknown modality + a rule WITHOUT a tasks key
    has no cross-check -> kept (unknown != bad)."""
    rule = _rule(modals=["text"])
    assert gh._candidate_passes_discovery_filter(
        "org/i2v",
        gh._discovery_metadata(_DS("org/i2v", tags=["task_categories:image-to-video"])),
        rule,
    )


def test_tasks_check_keeps_missing_task():
    """Standalone tasks check: a matching task passes, a contradicting one
    drops, a missing one is kept."""
    rule = _rule(tasks=["text-generation"])
    assert gh._candidate_passes_discovery_filter("org/a", gh._discovery_metadata(
        _DS("org/a", tags=["task_categories:text-generation"])), rule)
    assert not gh._candidate_passes_discovery_filter("org/b", gh._discovery_metadata(
        _DS("org/b", tags=["task_categories:image-to-video"])), rule)
    assert gh._candidate_passes_discovery_filter("org/c", gh._discovery_metadata(
        _DS("org/c", tags=["modality:text"])), rule)


def test_min_size_floor_semantics():
    """min_size orders the HF buckets; at-or-above the floor passes, below
    drops, unknown size is kept."""
    rule = _rule(min_size="1K")
    below = gh._discovery_metadata(_DS("org/s", tags=["size_categories:n<1K"]))
    at = gh._discovery_metadata(_DS("org/m", tags=["size_categories:1K<n<10K"]))
    above = gh._discovery_metadata(_DS("org/l", tags=["size_categories:n>1T"]))
    unknown = gh._discovery_metadata(_DS("org/u", tags=["modality:text"]))
    assert not gh._candidate_passes_discovery_filter("org/s", below, rule)
    assert gh._candidate_passes_discovery_filter("org/m", at, rule)
    assert gh._candidate_passes_discovery_filter("org/l", above, rule)
    assert gh._candidate_passes_discovery_filter("org/u", unknown, rule)
    # a floor at the smallest bucket keeps everything with a KNOWN bucket
    rule_floor_n1k = _rule(min_size="n<1K")
    assert gh._candidate_passes_discovery_filter("org/s", below, rule_floor_n1k)


def test_min_size_multiple_values_any_at_or_above_passes():
    """Several size_categories values: ANY bucket at/above the floor
    passes; values outside the ladder are unknown (kept)."""
    rule = _rule(min_size="1M")
    mixed = gh._discovery_metadata(_DS("org/x", tags=["size_categories:n<1K",
                                                      "size_categories:1M<n<10M"]))
    assert gh._candidate_passes_discovery_filter("org/x", mixed, rule)
    ladderless = gh._discovery_metadata(_DS("org/y", tags=["size_categories:about-42-rows"]))
    assert gh._candidate_passes_discovery_filter("org/y", ladderless, rule)


def test_exclude_variants_family_matches():
    """The benchmark-permutation families drop: MMLU re-publications under
    any owner (incl. the canonical cais/mmlu) and the numbered
    Lots-of-LoRAs task-permutation ids, case-insensitively."""
    rule = _rule(exclude_variants=True)
    variants = [
        "joey234/mmlu-anatomy-chemistry-neg",
        "joey234/mmlu-chemistry-neg",
        "Lots-of-LoRAs/task695_machine_learning_easy",
        "cais/mmlu",
        "JOEY234/MMLU-Anatomy",
        "mmlu-chemistry-neg",  # bare id: the slug is the whole id
    ]
    for ds_id in variants:
        assert gh._is_benchmark_variant_id(ds_id), ds_id
        assert not gh._candidate_passes_discovery_filter(
            ds_id, gh._discovery_metadata(_DS(ds_id)), rule
        ), ds_id


def test_exclude_variants_no_false_positive_on_regular_ids():
    """Corpora are untouched: ids whose slug merely CONTAINS the family
    words (tasksource-, task_force-) never match; non-string / blank ids
    (provider doubles) are never variants."""
    rule = _rule(exclude_variants=True)
    keepers = [
        "camel-ai/physics",
        "openai/gsm8k",
        "someorg/tasksource-mixed",   # 'tasks...' — no digits after 'task'
        "acme/task_force",            # 'task_' — no digits after 'task'
        "acme/physics-mmlu-review",   # family word NOT at the slug start
    ]
    for ds_id in keepers:
        assert not gh._is_benchmark_variant_id(ds_id), ds_id
        assert gh._candidate_passes_discovery_filter(
            ds_id, gh._discovery_metadata(_DS(ds_id)), rule
        ), ds_id
    for weird_id in (None, 42, "", "   "):
        assert not gh._is_benchmark_variant_id(weird_id)
        assert gh._candidate_passes_discovery_filter(
            weird_id, gh._discovery_metadata(_DS("org/a")), rule
        )


def test_apply_preserves_order_and_rank_sources():
    """_apply_discovery_filter keeps the ORIGINAL (rank_source, ds_info)
    tuples in the ORIGINAL order — only the dropped ones disappear."""
    ds_keep1 = _DS("camel-ai/physics", tags=["task_categories:text-generation"])
    ds_drop = _DS("joey234/mmlu-physics-neg", tags=["modality:text"])
    ds_keep2 = _DS("openai/gsm8k", tags=["modality:text", "size_categories:1K<n<10K"])
    candidates = [
        ("downloads", ds_keep1),
        ("likes", ds_drop),
        ("trending_score", ds_keep2),
    ]
    rule = _rule(modals=["text"], min_size="1K", exclude_variants=True)
    kept = gh._apply_discovery_filter(candidates, rule)
    assert kept == [("downloads", ds_keep1), ("trending_score", ds_keep2)]
    assert kept[0][1] is ds_keep1 and kept[1][1] is ds_keep2
    # the caller's drop arithmetic: len(before) - len(after)
    assert len(candidates) - len(kept) == 1


# ============================== E3/E4: harvest_category wiring + the counter


def test_harvest_category_counts_discovery_filtered(tmp_path, monkeypatch):
    """E4 end-to-end: the filter runs BEFORE the plans loop — dropped
    candidates spend no state-DB write and are counted in
    summary['discovery_filtered']; the survivor harvests normally."""
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "filtered")
    api = _EnrichedAPI(
        [
            _DS("camel-ai/physics", sha="shaA", card_data=_Card("mit"),
                tags=["task_categories:text-generation"]),
            _DS("joey234/mmlu-physics-neg", sha="shaB", card_data=_Card("mit"),
                tags=["modality:text", "size_categories:n<1K"]),
            _DS("home3d2001/OpenUsd_Physics_Showcase", sha="shaC", card_data=_Card("mit"),
                tags=["modality:3d"]),
        ]
    )
    rule = _rule(modals=["text"], min_size="1K", exclude_variants=True)

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        _cfg(tmp_path, "filtered"),
        api,
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
        discovery_filter=rule,
    )

    assert res["discovery_filtered"] == 2
    assert res["datasets_checked"] == 1
    assert res["datasets_harvested"] == 1
    # the survivors/dropped are exactly the expected ids
    assert db.dataset_row("camel-ai/physics", "physics") is not None
    assert db.dataset_row("joey234/mmlu-physics-neg", "physics") is None
    assert db.dataset_row("home3d2001/OpenUsd_Physics_Showcase", "physics") is None
    db.close()


def test_harvest_category_unconfigured_has_no_discovery_filtered_key(tmp_path, monkeypatch):
    """E3: with no discovery_filter the summary keeps the pre-HANDOFF-1 key
    set — discovery_filtered is never added — and nothing is filtered."""
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "plain")
    api = _EnrichedAPI(
        [
            _DS("camel-ai/physics", sha="shaA", card_data=_Card("mit"),
                tags=["task_categories:text-generation"]),
            _DS("joey234/mmlu-physics-neg", sha="shaB", card_data=_Card("mit"),
                tags=["modality:text", "size_categories:n<1K"]),
        ]
    )
    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        _cfg(tmp_path, "plain"),
        api,
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
    )
    assert "discovery_filtered" not in res
    assert res["datasets_checked"] == 2
    db.close()


def test_harvest_category_filter_dropping_everything_warns(tmp_path, monkeypatch):
    """E4: a rule that drops EVERYTHING leaves the category empty — the
    zero-candidates path fires with the drop count named, and no state row
    is written."""
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "alldropped")
    api = _EnrichedAPI(
        [
            _DS("joey234/mmlu-physics-neg", sha="shaB", card_data=_Card("mit"),
                tags=["modality:text", "size_categories:n<1K"]),
        ]
    )
    rule = _rule(min_size="1K")

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        _cfg(tmp_path, "alldropped"),
        api,
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
        discovery_filter=rule,
    )

    assert res["discovery_filtered"] == 1
    assert res["datasets_checked"] == 0
    assert res["discovery_empty"] is True
    assert db.dataset_row("joey234/mmlu-physics-neg", "physics") is None
    db.close()


def test_harvest_category_rule_active_zero_dropped_still_counts(tmp_path, monkeypatch):
    """A rule that drops nothing still records discovery_filtered: 0 — the
    counter is visible whenever a rule is active, never silent."""
    _spy_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "zerodropped")
    api = _EnrichedAPI(
        [_DS("camel-ai/physics", sha="shaA", card_data=_Card("mit"),
             tags=["task_categories:text-generation"])]
    )
    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        _cfg(tmp_path, "zerodropped"),
        api,
        db,
        dataset_loader=_loader([{"content": CODE_A}]),
        discovery_filter=_rule(modals=["text"]),
    )
    assert res["discovery_filtered"] == 0
    assert res["datasets_checked"] == 1
    db.close()


# ======================================================== E5: config validation


def test_validate_discovery_config_accepts_documented_shape():
    """The handoff §2.2.3 YAML shape validates and normalizes: modals/tasks
    lowercased, min_size resolved to its canonical bucket name."""
    validated = gh.validate_discovery_config(
        {
            "discovery": {
                "physics": {
                    "modals": ["Text"],
                    "tasks": ["Text-Generation", "question-answering"],
                    "min_size": "1K",
                    "exclude_variants": True,
                },
                "chemistry": {"modals": ["text"], "exclude_variants": True},
            }
        }
    )
    assert validated == {
        "physics": {
            "modals": ["text"],
            "tasks": ["text-generation", "question-answering"],
            "min_size": "1K<n<10K",
            "exclude_variants": True,
        },
        "chemistry": {"modals": ["text"], "exclude_variants": True},
    }


def test_validate_discovery_config_accepts_full_bucket_names_and_shorthands():
    """Every HF bucket name and every lower-bound shorthand resolves."""
    for spelling, canonical in [
        ("n<1K", "n<1K"),
        ("1K<n<10K", "1K<n<10K"),
        ("10K<n<100K", "10K<n<100K"),
        ("100K<n<1M", "100K<n<1M"),
        ("1M<n<10M", "1M<n<10M"),
        ("10M<n<100M", "10M<n<100M"),
        ("100M<n<1B", "100M<n<1B"),
        ("1B<n<10B", "1B<n<10B"),
        ("10B<n<100B", "10B<n<100B"),
        ("100B<n<1T", "100B<n<1T"),
        ("n>1T", "n>1T"),
        ("1k", "1K<n<10K"),
        ("100B", "100B<n<1T"),
        ("1t", "n>1T"),
    ]:
        validated = gh.validate_discovery_config(
            {"discovery": {"physics": {"min_size": spelling}}}
        )
        assert validated["physics"]["min_size"] == canonical, spelling


@pytest.mark.parametrize(
    "raw,fragment",
    [
        ("not-a-mapping", "root must be a mapping"),
        ({"discovery": {}}, "must be a non-empty mapping"),
        ({"discovery": {"physics": {}}}, "must be a non-empty mapping of filter keys"),
        ({"discovery": {"physics": "text"}}, "must be a non-empty mapping of filter keys"),
        ({"discovery": {"": {"modals": ["text"]}}}, "non-empty string"),
        (
            {"discovery": {"physics": {"modals": ["text"]}}, "harvester": {}},
            "unknown discovery-config top-level",
        ),
        (
            {"discovery": {"physics": {"modals": ["text"], "typo": 1}}},
            "unknown 'discovery.physics' key(s)",
        ),
        ({"discovery": {"physics": {"modals": []}}}, "'discovery.physics.modals'"),
        ({"discovery": {"physics": {"modals": "text"}}}, "'discovery.physics.modals'"),
        ({"discovery": {"physics": {"modals": ["text", ""]}}}, "non-empty string"),
        ({"discovery": {"physics": {"modals": [42]}}}, "non-empty string"),
        ({"discovery": {"physics": {"tasks": []}}}, "'discovery.physics.tasks'"),
        ({"discovery": {"physics": {"min_size": "1M<n<10M<x"}}},
         "'discovery.physics.min_size' is not an HF size bucket"),
        ({"discovery": {"physics": {"min_size": 1000}}},
         "'discovery.physics.min_size' must be an HF size bucket string"),
        ({"discovery": {"physics": {"min_size": True}}},
         "'discovery.physics.min_size' must be an HF size bucket string"),
        ({"discovery": {"physics": {"exclude_variants": 1}}},
         "'discovery.physics.exclude_variants' must be a boolean"),
        ({"discovery": {"physics": {"exclude_variants": "true"}}},
         "'discovery.physics.exclude_variants' must be a boolean"),
        ({"discovery": {7: {"modals": ["text"]}}}, "non-empty string"),
    ],
)
def test_validate_discovery_config_rejects_bad_surface_with_bounded_paths(
    raw, fragment
):
    """E5: the validate_kaggle_config discipline — one bulleted ConfigError
    naming the EXACT key path, bounded reprs, bounded message."""
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_discovery_config(raw)
    message = str(excinfo.value)
    assert fragment in message
    assert "discovery" in message  # exact key paths on every error line
    assert len(message) < 4000  # bounded, the validate_config discipline


def test_validate_discovery_config_unknown_category_fails(tmp_path):
    """A rule for a category absent from categories.yaml is a loud error —
    a filter that could never apply must not validate silently."""
    with pytest.raises(gh.ConfigError, match="absent from categories.yaml"):
        gh.validate_discovery_config(
            {"discovery": {"nosuch": {"modals": ["text"]}}},
            allowed_categories=["physics", "chemistry"],
        )


def test_validate_discovery_config_caps_pathological_input():
    """Pathological input stays bounded: first _CONFIG_ERROR_MAX_ITEMS
    violations + one suppression line."""
    raw = {
        "discovery": {
            f"cat{n}": {"min_size": "not-a-bucket"} for n in range(80)
        }
    }
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_discovery_config(raw)
    message = str(excinfo.value)
    assert "more violations suppressed" in message
    assert len(message) < 12000


def test_load_discovery_config_missing_file_fails_loud(tmp_path):
    with pytest.raises(RuntimeError, match="--discovery-config file could not be read"):
        gh._load_discovery_config(str(tmp_path / "absent.yaml"))


def test_load_discovery_config_invalid_yaml_fails_loud(tmp_path):
    path = tmp_path / "broken.yaml"
    path.write_text("discovery: [1, 2\n", encoding="utf-8", newline="\n")
    with pytest.raises(RuntimeError, match="--discovery-config file is not valid YAML"):
        gh._load_discovery_config(str(path))


def test_load_discovery_config_validates_schema(tmp_path):
    path = tmp_path / "dc.yaml"
    path.write_text(
        json.dumps({"discovery": {"physics": {"modals": ["text"], "min_size": "1K"}}}),
        encoding="utf-8",
        newline="\n",
    )
    validated = gh._load_discovery_config(str(path), allowed_categories=["physics"])
    assert validated == {"physics": {"modals": ["text"], "min_size": "1K<n<10K"}}


# ==================================================== E5/E6: run()-level wiring


def _main_cfg(tmp_path: Path) -> str:
    cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "license_allowlist": ["mit"],
            "license_missing_policy": "allow",
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1",
                          "api_key": "local"},
        },
        "categories": {"physics": {"search_query": "physics", "modality": "text"}},
    }
    path = tmp_path / "categories.yaml"
    path.write_text(json.dumps(cfg), encoding="utf-8", newline="\n")
    return str(path)


def test_help_lists_discovery_config(capsys):
    """--help documents the new flag (the handoff battery's --help check)."""
    with pytest.raises(SystemExit) as exc:
        gh.run(["--help"])
    assert exc.value.code == 0
    assert "--discovery-config PATH" in capsys.readouterr().out


def test_run_rejects_discovery_config_with_revise(tmp_path):
    """--discovery-config is harvest-mode only (the --kaggle-config shape):
    loud ValueError before any work."""
    cfg_path = _main_cfg(tmp_path)
    dcfg = tmp_path / "discovery.yaml"
    dcfg.write_text(
        json.dumps({"discovery": {"physics": {"modals": ["text"]}}}),
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(ValueError, match="harvest-mode flag"):
        gh.run(["--config", cfg_path, "--revise", "--discovery-config", str(dcfg)])


def test_run_discovery_config_fails_before_any_work(tmp_path):
    """A schema-invalid discovery config fails BEFORE any lock/DB/network
    work — no state DB file, no output tree."""
    cfg_path = _main_cfg(tmp_path)
    dcfg = tmp_path / "discovery.yaml"
    dcfg.write_text(
        json.dumps({"discovery": {"nosuch": {"modals": ["text"]}}}),
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(gh.ConfigError, match="absent from categories.yaml"):
        gh.run(["--config", cfg_path, "--discovery-config", str(dcfg),
                "--category", "physics"])
    assert not (tmp_path / "state.db").exists()
    assert not (tmp_path / "out").exists()


def test_run_end_to_end_with_discovery_config_filters_and_counts(
    tmp_path, monkeypatch
):
    """E4 at the CLI boundary: run() loads the filter file, the category's
    candidates are filtered pre-pre-check, discovery_filtered lands in the
    manifest, and the survivor harvests."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(VALID_MAP))
    monkeypatch.setattr(gh, "hf_load_dataset",
                        lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]))
    api = _EnrichedAPI(
        [
            _DS("camel-ai/physics", sha="shaA", card_data=_Card("mit"),
                tags=["task_categories:text-generation"]),
            _DS("joey234/mmlu-physics-neg", sha="shaB", card_data=_Card("mit"),
                tags=["modality:text", "size_categories:n<1K"]),
            _DS("home3d2001/OpenUsd_Physics_Showcase", sha="shaC", card_data=_Card("mit"),
                tags=["modality:3d"]),
        ]
    )
    monkeypatch.setattr(gh, "HfApi", lambda: api)
    cfg_path = _main_cfg(tmp_path)
    dcfg = tmp_path / "discovery.yaml"
    dcfg.write_text(
        json.dumps({"discovery": {"physics": {"modals": ["text"],
                                              "exclude_variants": True}}}),
        encoding="utf-8",
        newline="\n",
    )

    rc = gh.run(["--config", cfg_path, "--discovery-config", str(dcfg),
                 "--category", "physics"])

    assert rc == 0
    manifest = json.loads(
        (tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    summary = manifest["categories"][0]
    assert summary["discovery_filtered"] == 2
    assert summary["datasets_checked"] == 1
    assert summary["datasets_harvested"] == 1
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    assert db.dataset_row("camel-ai/physics", "physics") is not None
    assert db.dataset_row("joey234/mmlu-physics-neg", "physics") is None
    db.close()


# ============================================================== E6: scope guard


def test_discovery_surface_stays_outside_the_r11_registries():
    """E6: the discovery config is a SEPARATE file — no key added to any
    CONFIG_*_KEYS registry, and the shipped categories.yaml still
    validates (the r11 canary, asserted here directly too)."""
    assert gh.DISCOVERY_CONFIG_TOP_KEY == "discovery"
    assert "discovery" not in gh.CONFIG_TOP_LEVEL_KEYS
    assert "discovery" not in gh.CONFIG_HARVESTER_KEYS
    assert "discovery" not in gh.CONFIG_CATEGORY_KEYS
    assert gh.CONFIG_DISCOVERY_KEYS == frozenset(
        {"modals", "tasks", "min_size", "exclude_variants"}
    )
    repo_yaml = Path(__file__).resolve().parents[1] / "categories.yaml"
    cfg = gh.yaml.safe_load(repo_yaml.read_text(encoding="utf-8"))
    assert gh.validate_config(cfg) is cfg
