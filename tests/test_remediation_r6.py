"""Regression tests for remediation R-6 (revision stage: quarantine as a
work queue) — fixes AUDIT_REPORT H-2 ("revise to latest standard" not
implemented; quarantine was detect-and-discard).

Covers the task acceptance criteria and the plan §3 R-6 brief:

- Codemods are deterministic, token-level, and DERIVED from
  DEPRECATED_SYMBOLS (sync with the R-7 detector pinned by walking every
  symbol): .iteritems( -> .items(, np.bool -> bool, np.int -> int (numpy.
  qualifier forms included). Strings, comments, and formatting survive
  byte-for-byte — a string containing ".iteritems(" is never rewritten
  (mirrors R-7's AST-only philosophy). has_key / py2 print are
  documented future rules and stay untouched.
- End to end: quarantined iteritems AND np.bool records come back
  revised, pass check_freshness, land in corpus staging + materialized
  train/eval on their content-owned split, carrying a bounded
  revision_log; the quarantine staging file is drained to only the
  still-stale remainder (revision_attempted marker); revised.jsonl is
  materialized and never duplicates lines across re-runs; drained
  counters (revised_records / revision_failed / quarantine_remaining)
  surface in the manifest, which records mode="revise".
- Unfixable records (SyntaxError, tokenize-broken, out-of-codemod-set)
  keep their queue slot; one marker pass per run; --revise on a drained
  queue is a byte-level no-op.
- Reintegration is a FRESH WRITE through the normal R-4 machinery: the
  original stale content is never claimed, the revised content is claimed
  once, and its split is stable across later ratio changes.
- DB reintegration recording per the R-5 ruling: HARVESTED_EMPTY /
  YIELD_EXHAUSTED (and plain HARVESTED) rows re-record as HARVESTED
  with records_saved = present-in-corpus incl. revised and a decreased
  quarantined count, resetting the shared streak; REJECTED_BY_GEMMA
  rows (pre-row-loop verdicts) are deliberately untouched; an all-dup
  drain on a zero-corpus dataset keeps its truthful zero-yield row.
- External revisor hook (audit_and_revise.revise_python_record): used
  in PREFERENCE to the built-in codemods when HAS_FRESHNESS_AUDITOR and
  the symbol are available; exceptions degrade loudly (warning + builtin
  fallback); a successful no-change return is authoritative.
- .corrupt hygiene (carried R-2/R-9): line-level torn staging lines
  move to <name>.corrupt (both staging classes), counted into
  staging_warnings.

No network access; the `datasets` package is never imported.
dataset_freshness_auditor is absent here, so the external-hook tests
monkeypatch the module globals (R-15 owns green-with-auditor).
"""

import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

# ---------------------------------------------------------------- fixtures

# Record contents are .strip()ed by normalize_row before staging, so
# every fixture is written in its staged (stripped) form; the REVISED_*
# forms are exactly what the token codemod produces from them.
STALE_ITERITEMS = "def legacy(df):\n    return list(df.iteritems())"
REVISED_ITERITEMS = "def legacy(df):\n    return list(df.items())"
STALE_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return np.bool(x)"
REVISED_NPBOOL = "import numpy as np\n\n\ndef flag(x):\n    return bool(x)"
FRESH_CODE = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b"
# ast.parse fails but tokenize succeeds -> codemod applies, re-audit
# still fails: the revised-but-stale queue-slot path.
STALE_REVISED_BUT_BROKEN = "x = 1 = 2\nv = np.bool"
# tokenize itself fails (unclosed bracket) -> no rule can apply.
STALE_TOKENIZE_BROKEN = "def broken2(:\n    x = (("

QA_MAP = {
    "accept": True,
    "reason": "code column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}


@dataclass
class _Card:
    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _API:
    """hub-1.x-shaped double: accepts expand, serves one rank source."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _global_cfg(tmp_path: Path, tag: str, ratio: float = 0.25) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": ratio,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"state-{tag}.db"),
        "license_missing_policy": "allow",
        "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }


def _write_config(tmp_path: Path, cfg: Dict[str, Any],
                  categories: Optional[Dict[str, Any]] = None, name: str = "categories.yaml") -> str:
    doc = {
        "harvester": cfg,
        "categories": categories
        if categories is not None
        else {"python": {"search_query": "python code", "modality": "code"}},
    }
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return str(path)


def _patch_harvest(monkeypatch: pytest.MonkeyPatch, items: List[_DS],
                   streams: Dict[str, List[Dict[str, Any]]],
                   schema_map: Optional[Dict[str, Any]] = None) -> None:
    monkeypatch.setattr(gh, "HfApi", lambda: _API(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(schema_map or QA_MAP))


def _harvest_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, tag: str,
                 items: List[_DS], streams: Dict[str, List[Dict[str, Any]]],
                 ratio: float = 0.25,
                 schema_map: Optional[Dict[str, Any]] = None) -> str:
    """One full run() harvest pass (the genuine row loop + staging)."""
    _patch_harvest(monkeypatch, items, streams, schema_map)
    cfg_path = _write_config(tmp_path, _global_cfg(tmp_path, tag, ratio))
    assert gh.run(["--config", cfg_path]) == 0
    return cfg_path


def _revise_run(cfg_path: str, category: Optional[str] = None) -> int:
    argv = ["--config", cfg_path, "--revise"]
    if category is not None:
        argv += ["--category", category]
    return gh.run(argv)


def _rows(*codes: str) -> List[Dict[str, Any]]:
    return [{"prompt": f"implement {i}", "content": code} for i, code in enumerate(codes)]


def _category_dir(tmp_path: Path, tag: str) -> Path:
    return tmp_path / f"out-{tag}" / "python"


def _records(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _code_side(out_dir: Path, code: str) -> Optional[str]:
    for side in ("train", "eval"):
        for rec in _records(out_dir / f"{side}.jsonl"):
            if rec["full_code"] == code:
                return side
    return None


def _read_manifest(tmp_path: Path, tag: str) -> Optional[Dict[str, Any]]:
    path = tmp_path / f"out-{tag}" / "harvest_manifest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _db_row(cfg_path: str, ds_id: str) -> Optional[Dict[str, Any]]:
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))["harvester"]
    db = HarvesterStateDB(cfg["state_db"])
    try:
        return db.dataset_row(ds_id, "python")
    finally:
        db.close()


def _stale_mix_items(sha: str = "sha1") -> List[_DS]:
    return [_DS("org/stale-mix", sha, "2026-01-01", card_data=_Card("mit"))]


def _stale_mix_streams() -> Dict[str, List[Dict[str, Any]]]:
    return {"org/stale-mix": _rows(STALE_ITERITEMS, STALE_NPBOOL, STALE_REVISED_BUT_BROKEN)}


# ------------------------------------------------------------- codemod unit


def test_codemod_rewrites_iteritems_call_only_in_call_form():
    rewritten, rules = gh._rewrite_deprecated_code(STALE_ITERITEMS)
    assert rewritten == REVISED_ITERITEMS
    assert rules == ["iteritems->items"]
    # a receiver reference WITHOUT a call mirrors the detector (Call on
    # Attribute only): untouched.
    ref_only = "bound = df.iteritems\n"
    assert gh._rewrite_deprecated_code(ref_only) == (ref_only, [])


def test_codemod_rewrites_numpy_dotted_forms_and_leaves_longer_names():
    rewritten, rules = gh._rewrite_deprecated_code(STALE_NPBOOL)
    assert rewritten == REVISED_NPBOOL
    assert rules == ["np.bool->bool"]
    assert gh._rewrite_deprecated_code("import numpy as np\ny = numpy.int(3)\n") == (
        "import numpy as np\ny = int(3)\n",
        ["np.int->int"],
    )
    # exact-attr equality (no prefix matching), mirroring R-7:
    for untouched in ("q = np.bool_\n", "r = np.int64(1)\n", "s = np.intp(2)\n"):
        assert gh._rewrite_deprecated_code(untouched) == (untouched, [])


def test_codemod_never_touches_strings_comments_or_docstrings():
    src = (
        "def f(d):\n"
        '    """Legacy note: np.bool and d.iteritems() are old."""\n'
        "    # comment mentioning np.int too\n"
        '    s = "use .iteritems( and np.bool freely in text"\n'
        "    return 1\n"
    )
    assert gh._rewrite_deprecated_code(src) == (src, [])


def test_codemod_preserves_formatting_byte_exactly_around_splices():
    src = "def f(d):\n\n    # keep me\n    x = sorted(d.iteritems(  ))   # trailing\n    return x\n"
    rewritten, rules = gh._rewrite_deprecated_code(src)
    assert rewritten == (
        "def f(d):\n\n    # keep me\n    x = sorted(d.items(  ))   # trailing\n    return x\n"
    )
    assert rules == ["iteritems->items"]
    # whitespace inside the qualifier span collapses into the replacement
    assert gh._rewrite_deprecated_code("x = np . bool\n") == ("x = bool\n", ["np.bool->bool"])


def test_codemod_future_rules_and_unfixable_sources_untouched():
    src = 'd.has_key(k)\nprint "py2"\nv = getattr(d, "iteritems")\n'
    assert gh._rewrite_deprecated_code(src) == (src, [])
    for broken in (STALE_TOKENIZE_BROKEN, "def broken(:\n    return np.bool(x)\n"):
        assert gh._rewrite_deprecated_code(broken) == (broken, [])
    assert gh._rewrite_deprecated_code("") == ("", [])
    assert gh._rewrite_deprecated_code("x = 1\n") == ("x = 1\n", [])


def test_codemod_multiple_hits_sorted_unique_rule_ids():
    src = (
        "def multi(d):\n"
        "    a = list(d.iteritems())\n"
        "    b = dict(d.iteritems())\n"
        "    import numpy as np\n"
        "    return np.bool(a)\n"
    )
    rewritten, rules = gh._rewrite_deprecated_code(src)
    assert rules == ["iteritems->items", "np.bool->bool"]
    assert rewritten == (
        "def multi(d):\n"
        "    a = list(d.items())\n"
        "    b = dict(d.items())\n"
        "    import numpy as np\n"
        "    return bool(a)\n"
    )


# ------------------------------------------- DEPRECATED_SYMBOLS sync pins

_SYMBOL_SNIPPETS = {
    "iteritems": "def f(d):\n    return list(d.iteritems())\n",
    "np.bool": "import numpy as np\n\n\ndef g(x):\n    return np.bool(x)\n",
    "np.int": "import numpy as np\n\n\ndef h(x):\n    return np.int(x)\n",
}


def test_codemod_rules_cover_every_deprecated_symbol():
    dotted, bare = gh._codemod_rules()
    detector_dotted, detector_bare = gh._deprecated_symbol_patterns()
    assert set(bare) == set(detector_bare)
    for symbol in gh.DEPRECATED_SYMBOLS:
        if "." in symbol:
            assert symbol.rsplit(".", 1)[1] in dotted
        else:
            assert symbol in bare


@pytest.mark.parametrize("symbol", sorted(gh.DEPRECATED_SYMBOLS))
def test_every_detector_flagged_snippet_is_cleared_by_the_codemod(symbol):
    """The load-bearing sync guarantee: for every deprecated symbol the
    detector flags a genuine usage, and the codemod's rewrite clears it
    (add a symbol without a rule -> this fails loudly)."""
    snippet = _SYMBOL_SNIPPETS[symbol]
    assert gh._python_deprecation_reasons(snippet), "fixture must be flagged"
    rewritten, rules = gh._rewrite_deprecated_code(snippet)
    assert rules, "codemod must apply a rule"
    assert rewritten != snippet
    assert gh._python_deprecation_reasons(rewritten) == []


def test_unknown_bare_symbol_fails_loudly(monkeypatch):
    """A DEPRECATED_SYMBOLS entry the codemod cannot fix raises, naming
    the symbol (R-7 contract style: external list mutation is a loud
    category-level failure, never a silent queue strand)."""
    monkeypatch.setattr(
        gh, "DEPRECATED_SYMBOLS", frozenset(set(gh.DEPRECATED_SYMBOLS) | {"mystery"})
    )
    with pytest.raises(ValueError, match="mystery"):
        gh._codemod_rules()


# ------------------------------------------------- end-to-end acceptance


def test_revise_end_to_end_reintegrates_iteritems_and_np_bool(tmp_path, monkeypatch):
    """
    H-2 acceptance, verbatim: quarantined iteritems / np.bool records
    come back revised and pass check_freshness; the quarantine file
    becomes a drained work queue; revised.jsonl materializes; the
    original stale content is never claimed, the revised content is
    claimed once on its content-owned split.
    """
    cfg_path = _harvest_run(monkeypatch, tmp_path, "e2e", _stale_mix_items(), _stale_mix_streams())
    out = _category_dir(tmp_path, "e2e")
    db = HarvesterStateDB(str(tmp_path / "state-e2e.db"))
    try:
        # the harvest left a full queue (3 stale records, 0 saved)
        quar_files = sorted((out / "staging" / "quarantine").glob("*.jsonl"))
        assert len(quar_files) == 1
        pre_quar = _records(quar_files[0])
        assert sorted(r["full_code"] for r in pre_quar) == sorted(
            [STALE_ITERITEMS, STALE_NPBOOL, STALE_REVISED_BUT_BROKEN]
        )
        assert db.lookup_content(gh._content_sha256(STALE_ITERITEMS)) is None
        assert db.lookup_content(gh._content_sha256(STALE_NPBOOL)) is None

        assert _revise_run(cfg_path) == 0

        # both fixable records are FRESH, staged and materialized on
        # their content-owned split, carrying revision_log.
        side_items = _code_side(out, REVISED_ITERITEMS)
        side_npbool = _code_side(out, REVISED_NPBOOL)
        assert side_items in ("train", "eval")
        assert side_npbool in ("train", "eval")
        rec_items = next(
            r for r in _records(out / f"{side_items}.jsonl") if r["full_code"] == REVISED_ITERITEMS
        )
        rec_npbool = next(
            r for r in _records(out / f"{side_npbool}.jsonl") if r["full_code"] == REVISED_NPBOOL
        )
        for rec, rules in ((rec_items, ["iteritems->items"]), (rec_npbool, ["np.bool->bool"])):
            log = rec["revision_log"]
            assert log["rules"] == rules
            datetime.fromisoformat(log["revised_at"])  # bounded + parseable
            assert log["source_dataset"] == "org/stale-mix"
            assert log["source_sha"] == "sha1"
            # provenance kept; stale audit_failures dropped
            assert rec["source_dataset"] == "org/stale-mix"
            assert rec["sha"] == "sha1"
            assert rec["harvested_at"] == log["revised_at"]
            assert "audit_failures" not in rec
            assert "license" not in rec  # R-9 stamping decision stands

        # content-owned split via the normal R-4 claim path
        assert db.lookup_content(gh._content_sha256(REVISED_ITERITEMS))["split"] == side_items
        assert db.lookup_content(gh._content_sha256(REVISED_NPBOOL))["split"] == side_npbool
        assert db.lookup_category_occurrence(gh._content_sha256(REVISED_ITERITEMS), "python")
        # the ORIGINAL stale content was never claimed
        assert db.lookup_content(gh._content_sha256(STALE_ITERITEMS)) is None
        assert db.lookup_category_occurrence(gh._content_sha256(STALE_NPBOOL), "python") is None

        # queue drained: staging holds only the unfixable remainder
        quar_files = sorted((out / "staging" / "quarantine").glob("*.jsonl"))
        assert [p.name for p in quar_files] == [f"{gh._staging_stem('org/stale-mix')}@sha1.jsonl"]
        remainder = _records(quar_files[0])
        assert [r["full_code"] for r in remainder] == [STALE_REVISED_BUT_BROKEN]
        marker = remainder[0]["revision_attempted"]
        assert marker["rules"] == ["np.bool->bool"]  # the pass tried, re-audit refused
        datetime.fromisoformat(marker["at"])
        assert "SyntaxError" in remainder[0]["audit_failures"][0]  # original reason kept

        # corpus staging holds exactly the two revised records
        corpus_staged = _records(out / "staging" / f"{gh._staging_stem('org/stale-mix')}@sha1.jsonl")
        assert sorted(r["full_code"] for r in corpus_staged) == sorted(
            [REVISED_ITERITEMS, REVISED_NPBOOL]
        )

        # materialized views: quarantine.jsonl = remainder; revised.jsonl
        # = exactly the reintegrated records.
        assert [r["full_code"] for r in _records(out / "quarantine.jsonl")] == [
            STALE_REVISED_BUT_BROKEN
        ]
        revised = _records(out / "revised.jsonl")
        assert sorted(r["full_code"] for r in revised) == sorted(
            [REVISED_ITERITEMS, REVISED_NPBOOL]
        )
        for rec in revised:
            assert rec["revision_log"]["rules"] in (["iteritems->items"], ["np.bool->bool"])
    finally:
        db.close()


def test_revise_manifest_drained_counters_and_mode(tmp_path, monkeypatch):
    """The manifest surfaces the drained work queue: run-header mode,
    per-category revise summary counters, and the per-dataset sparse
    revised_records flag on the re-recorded row."""
    cfg_path = _harvest_run(monkeypatch, tmp_path, "man", _stale_mix_items(), _stale_mix_streams())
    assert _revise_run(cfg_path) == 0

    manifest = _read_manifest(tmp_path, "man")
    assert manifest["run"]["mode"] == "revise"
    assert manifest["run"]["harvester_version"] == gh.HARVESTER_VERSION == "0.9.0-exec1b1"
    assert manifest["categories"] == [
        {
            "category": "python",
            "revised_records": 2,
            "revision_failed": 1,
            # iter-3 audit (F2b): the manifest surfaces the withheld
            # (unqualified acquisition) counter alongside the drained
            # counters. Zero here: the queue's evidence is unpinned
            # (compatibility loader), so nothing is being certified and
            # the merges proceed exactly as before.
            "withheld_unqualified": 0,
            "quarantine_remaining": 1,
            "duplicates_skipped": 0,
            "cross_category_duplicates": 0,
            "staging_warnings": [],
        }
    ]
    entry = manifest["datasets"][0]
    assert entry["dataset_id"] == "org/stale-mix"
    assert entry["status"] == "HARVESTED"
    assert entry["records_saved"] == 2  # present-in-corpus incl. revised
    assert entry["quarantined"] == 1  # decreased from 3
    assert entry["revised_records"] == 2  # sparse event flag
    assert entry["license"] == "mit"


def test_revise_resets_streak_and_heals_yield_exhausted(tmp_path, monkeypatch):
    """
    DB interaction per the carried R-5 ruling: reintegration re-records
    HARVESTED (non-failure -> shared streak reset), which self-heals a
    dataset dead-lettered at YIELD_EXHAUSTED by all-quarantine zero
    yields. No separate attempt bookkeeping exists for revised records.
    """
    cfg_path = _harvest_run(monkeypatch, tmp_path, "heal", _stale_mix_items(), _stale_mix_streams())
    for _ in range(2):  # 3 recordings total on the same version
        assert gh.run(["--config", cfg_path]) == 0
    row = _db_row(cfg_path, "org/stale-mix")
    assert row["status"] == "YIELD_EXHAUSTED"
    assert row["attempts"] == gh.MAX_ZERO_YIELD_ATTEMPTS

    assert _revise_run(cfg_path) == 0

    row = _db_row(cfg_path, "org/stale-mix")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 2
    assert row["quarantined"] == 1
    assert row["attempts"] == 0  # streak reset by the non-failure outcome
    assert row["next_eligible_at"] is None
    payload = json.loads(row["schema_json"])
    assert payload["revised_records"] == 2
    assert payload["quarantine_remaining"] == 1
    # needs_harvest now skips the dataset on the same version: the queue
    # cannot refill from a re-harvest of the still-stale upstream rows.
    db = HarvesterStateDB(str(tmp_path / "state-heal.db"))
    try:
        assert db.needs_harvest("org/stale-mix", "python", "sha1", "2026-01-01") is False
    finally:
        db.close()


def test_revise_updates_harvested_row_counts(tmp_path, monkeypatch):
    """A part-stale dataset (1 fresh + 2 stale saved rows) re-records with
    records_saved = present-in-corpus INCLUDING revised and quarantined
    decreased to the remainder."""
    items = [_DS("org/mix", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {"org/mix": _rows(FRESH_CODE, STALE_ITERITEMS, STALE_NPBOOL)}
    cfg_path = _harvest_run(monkeypatch, tmp_path, "mix", items, streams)
    row = _db_row(cfg_path, "org/mix")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 1
    assert row["quarantined"] == 2

    assert _revise_run(cfg_path) == 0

    row = _db_row(cfg_path, "org/mix")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 3
    assert row["quarantined"] == 0


def test_revise_leaves_pre_row_loop_verdicts_untouched(tmp_path, monkeypatch):
    """Documented asymmetry: REJECTED_BY_GEMMA (a pre-row-loop verdict)
    keeps its row even though its retained quarantine staging drains
    physically — overwriting an LLM rejection would fight the gate."""
    cfg_path = _harvest_run(monkeypatch, tmp_path, "rej", _stale_mix_items(), _stale_mix_streams())
    reject_map = {**QA_MAP, "accept": False, "reason": "not relevant"}
    # R-13 mandated adaptation (Item-D class, minimal + intent-preserving):
    # a same-(category, dataset, columns) re-attempt now hits the R-13
    # schema-map cache, so the patched reject LLM would never be consulted
    # for run 1's cached ACCEPT map (that stickiness is R-13's feature).
    # Run 2 therefore presents a CHANGED preview column set — a genuine
    # cache MISS — so the reject verdict is still bought from the (patched)
    # LLM through the real gate, exactly as pre-R-13. The pin is the
    # pre-row-loop verdict's retention through --revise, not the
    # re-attempt mechanics.
    rej_streams = {
        "org/stale-mix": [
            {**row, "extra_col": "changed column set -> schema-cache miss"}
            for row in _stale_mix_streams()["org/stale-mix"]
        ]
    }
    _patch_harvest(monkeypatch, _stale_mix_items(), rej_streams, reject_map)
    assert gh.run(["--config", cfg_path]) == 0  # same version, re-eligible row loop
    row = _db_row(cfg_path, "org/stale-mix")
    assert row["status"] == "REJECTED_BY_GEMMA"

    assert _revise_run(cfg_path) == 0

    out = _category_dir(tmp_path, "rej")
    # the queue drained into the corpus... (only the unfixable
    # SyntaxError remainder keeps its slot)
    assert _code_side(out, REVISED_ITERITEMS) in ("train", "eval")
    remainder = _records(next((out / "staging" / "quarantine").glob("*.jsonl")))
    assert [r["full_code"] for r in remainder] == [STALE_REVISED_BUT_BROKEN]
    # ...but the DB row keeps the rejection verdict.
    row = _db_row(cfg_path, "org/stale-mix")
    assert row["status"] == "REJECTED_BY_GEMMA"
    assert row["records_saved"] == 0


def test_revise_all_dup_drain_on_zero_corpus_keeps_truthful_row(tmp_path, monkeypatch):
    """A dataset whose every revision duplicates content another dataset
    already owns drains its queue without a corpus row — its zero-yield
    status stays truthful (never HARVESTED with records_saved == 0)."""
    items = [
        _DS("org/owner", "shaO", "2026-01-01", card_data=_Card("mit")),
        _DS("org/stale", "shaS", "2026-01-01", card_data=_Card("mit")),
    ]
    streams = {
        "org/owner": _rows(REVISED_ITERITEMS),  # modern form, already fresh
        "org/stale": _rows(STALE_ITERITEMS),
    }
    cfg_path = _harvest_run(monkeypatch, tmp_path, "dup0", items, streams)
    assert _db_row(cfg_path, "org/stale")["status"] == "HARVESTED_EMPTY"

    assert _revise_run(cfg_path) == 0

    out = tmp_path / "out-dup0" / "python"
    manifest = _read_manifest(tmp_path, "dup0")
    summary = manifest["categories"][0]
    assert summary["revised_records"] == 0
    assert summary["revision_failed"] == 0
    assert summary["quarantine_remaining"] == 0
    assert summary["duplicates_skipped"] == 1  # drained, content owned by org/owner
    # the queue is empty and the row is untouched (zero corpus contribution)
    assert not list((out / "staging" / "quarantine").glob("*.jsonl"))
    row = _db_row(cfg_path, "org/stale")
    assert row["status"] == "HARVESTED_EMPTY"
    assert row["records_saved"] == 0
    # revised.jsonl stays empty: nothing was reintroduced
    assert _records(out / "revised.jsonl") == []


def test_revise_idempotent_on_drained_queue(tmp_path, monkeypatch):
    """R-2 quarantine idempotency survives: re-running --revise on an
    already-drained queue is a byte-level no-op (all records fixable)."""
    items = [_DS("org/all", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {"org/all": _rows(STALE_ITERITEMS, STALE_NPBOOL)}
    cfg_path = _harvest_run(monkeypatch, tmp_path, "idem", items, streams)
    assert _revise_run(cfg_path) == 0
    out = _category_dir(tmp_path, "idem")

    snapshot = {
        name: (out / name).read_bytes()
        for name in ("train.jsonl", "eval.jsonl", "quarantine.jsonl", "revised.jsonl")
    }
    db = HarvesterStateDB(str(tmp_path / "state-idem.db"))
    try:
        row_before = db.dataset_row("org/all", "python")
        claims_before = db.conn.execute(
            "SELECT count(*), coalesce(sum(split = 'eval'), 0) FROM content_index"
        ).fetchone()
    finally:
        db.close()
    assert not list((out / "staging" / "quarantine").glob("*.jsonl"))

    assert _revise_run(cfg_path) == 0

    for name, payload in snapshot.items():
        assert (out / name).read_bytes() == payload, f"{name} changed on a no-op pass"
    assert not list((out / "staging" / "quarantine").glob("*.jsonl"))
    db = HarvesterStateDB(str(tmp_path / "state-idem.db"))
    try:
        row_after = db.dataset_row("org/all", "python")
        claims_after = db.conn.execute(
            "SELECT count(*), coalesce(sum(split = 'eval'), 0) FROM content_index"
        ).fetchone()
    finally:
        db.close()
    assert row_after == row_before  # no DB write, updated_at included
    assert claims_after == claims_before  # no new claims
    manifest = _read_manifest(tmp_path, "idem")
    assert manifest["categories"][0]["revised_records"] == 0
    assert manifest["categories"][0]["quarantine_remaining"] == 0


def test_revise_repass_refreshes_marker_without_new_records(tmp_path, monkeypatch):
    """One attempt pass per run on the still-stale remainder: the marker
    is refreshed, no new corpus rows, no DB write."""
    cfg_path = _harvest_run(monkeypatch, tmp_path, "repass", _stale_mix_items(), _stale_mix_streams())
    assert _revise_run(cfg_path) == 0
    out = _category_dir(tmp_path, "repass")
    db = HarvesterStateDB(str(tmp_path / "state-repass.db"))
    try:
        row_before = db.dataset_row("org/stale-mix", "python")
    finally:
        db.close()

    assert _revise_run(cfg_path) == 0

    remainder = _records(next((out / "staging" / "quarantine").glob("*.jsonl")))
    assert [r["full_code"] for r in remainder] == [STALE_REVISED_BUT_BROKEN]
    datetime.fromisoformat(remainder[0]["revision_attempted"]["at"])  # refreshed
    db = HarvesterStateDB(str(tmp_path / "state-repass.db"))
    try:
        row_after = db.dataset_row("org/stale-mix", "python")
    finally:
        db.close()
    assert row_after == row_before
    manifest = _read_manifest(tmp_path, "repass")
    assert manifest["categories"][0]["revised_records"] == 0
    assert manifest["categories"][0]["revision_failed"] == 1
    assert manifest["categories"][0]["quarantine_remaining"] == 1


def test_out_of_codemod_set_record_stays_queued_without_reaudit(tmp_path, monkeypatch):
    """A record quarantined by something OUTSIDE the codemod set (e.g. an
    external verifier) keeps its slot; unchanged content is NOT
    re-audited (the quarantine decision on identical content is
    deterministic)."""
    out = tmp_path / "out-ext" / "python"
    qdir = out / "staging" / "quarantine"
    qdir.mkdir(parents=True)
    rec = {
        "domain": "python",
        "header": "",
        "full_code": "def k():\n    return 'KEEPSTALE'\n",
        "unit_tests": [],
        "source_dataset": "org/keepstale",
        "sha": "sha1",
        "harvested_at": "2026-01-01T00:00:00+00:00",
        "audit_failures": ["custom verifier: pattern outside the codemod set"],
    }
    qfile = qdir / f"{gh._staging_stem('org/keepstale')}@sha1.jsonl"
    qfile.write_text(json.dumps(rec) + "\n", encoding="utf-8")

    audits = {"n": 0}

    def _spy_checker(record: Dict[str, Any]) -> Tuple[bool, List[str]]:
        audits["n"] += 1
        return (False, ["custom verifier: still stale"])

    monkeypatch.setitem(gh.FRESHNESS_STRATEGY_REGISTRY, "python_ast", _spy_checker)
    cfg = _global_cfg(tmp_path, "ext")
    cfg["output_dir"] = str(tmp_path / "out-ext")
    cfg["state_db"] = str(tmp_path / "state-ext.db")
    cfg_path = _write_config(tmp_path, cfg)

    assert _revise_run(cfg_path) == 0

    assert audits["n"] == 0  # unchanged content is never re-audited
    remainder = _records(qfile)
    assert len(remainder) == 1
    assert remainder[0]["revision_attempted"]["rules"] == []
    manifest = _read_manifest(tmp_path, "ext")
    assert manifest["categories"][0]["revised_records"] == 0
    assert manifest["categories"][0]["revision_failed"] == 1
    assert manifest["categories"][0]["quarantine_remaining"] == 1


def test_tokenizer_broken_record_stays_queued_with_empty_rules(tmp_path, monkeypatch):
    """A SyntaxError record tokenize cannot even read: no rule applies,
    the slot is kept with an empty-rules marker."""
    items = [_DS("org/tok", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {"org/tok": _rows(STALE_TOKENIZE_BROKEN)}
    cfg_path = _harvest_run(monkeypatch, tmp_path, "tok", items, streams)
    assert _revise_run(cfg_path) == 0

    out = _category_dir(tmp_path, "tok")
    remainder = _records(next((out / "staging" / "quarantine").glob("*.jsonl")))
    assert [r["full_code"] for r in remainder] == [STALE_TOKENIZE_BROKEN]
    assert remainder[0]["revision_attempted"]["rules"] == []
    manifest = _read_manifest(tmp_path, "tok")
    assert manifest["categories"][0]["revision_failed"] == 1
    assert manifest["categories"][0]["quarantine_remaining"] == 1


def test_revised_split_stable_across_ratio_flip(tmp_path, monkeypatch):
    """Cross-run split stability (R-4 invariant): a later harvest run at
    a DIFFERENT eval_holdout_ratio cannot reshuffle revised content —
    the content_index claim made at reintegration wins."""
    cfg_path = _harvest_run(monkeypatch, tmp_path, "ratio", _stale_mix_items(), _stale_mix_streams())
    assert _revise_run(cfg_path) == 0
    out = _category_dir(tmp_path, "ratio")
    side_items = _code_side(out, REVISED_ITERITEMS)
    side_npbool = _code_side(out, REVISED_NPBOOL)
    assert side_items is not None and side_npbool is not None

    # ratio 0.25 -> 0.9: dataset skipped (HARVESTED), compaction still
    # rebuilds the materialized splits from the stored claims.
    cfg_flip = _global_cfg(tmp_path, "ratio", ratio=0.9)
    flip_path = _write_config(tmp_path, cfg_flip, name="categories_flip.yaml")
    _patch_harvest(monkeypatch, _stale_mix_items(), _stale_mix_streams())
    assert gh.run(["--config", flip_path]) == 0

    assert _code_side(out, REVISED_ITERITEMS) == side_items
    assert _code_side(out, REVISED_NPBOOL) == side_npbool


def test_revised_jsonl_never_duplicates_across_revisions(tmp_path, monkeypatch):
    """Re-revision across runs must not duplicate lines: after operator
    recovery (DELETE row) a re-harvest re-quarantines the stale upstream
    rows, and the second --revise resolves them as duplicates of content
    the corpus already owns — revised.jsonl stays one line per record."""
    items = [_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {"org/stale": _rows(STALE_ITERITEMS)}
    cfg_path = _harvest_run(monkeypatch, tmp_path, "redq", items, streams)
    assert _revise_run(cfg_path) == 0
    out = tmp_path / "out-redq" / "python"
    assert [r["full_code"] for r in _records(out / "revised.jsonl")] == [REVISED_ITERITEMS]

    # operator recovery on the same version: delete the row, re-harvest
    db = HarvesterStateDB(str(tmp_path / "state-redq.db"))
    try:
        db.conn.execute("DELETE FROM harvested_datasets WHERE dataset_id = 'org/stale'")
        db.conn.commit()
    finally:
        db.close()
    _patch_harvest(monkeypatch, items, streams)
    assert gh.run(["--config", cfg_path]) == 0
    assert _records(next((out / "staging" / "quarantine").glob("*.jsonl")))  # refilled

    assert _revise_run(cfg_path) == 0

    assert [r["full_code"] for r in _records(out / "revised.jsonl")] == [REVISED_ITERITEMS]
    manifest = _read_manifest(tmp_path, "redq")
    summary = manifest["categories"][0]
    assert summary["revised_records"] == 0
    assert summary["duplicates_skipped"] == 1
    assert summary["quarantine_remaining"] == 0
    assert not list((out / "staging" / "quarantine").glob("*.jsonl"))
    # materialized corpus unchanged: exactly one line for the content
    assert len(_records(out / "train.jsonl")) + len(_records(out / "eval.jsonl")) == 1
    row = _db_row(cfg_path, "org/stale")
    assert row["status"] == "HARVESTED"  # healed again via the dup-drain path
    assert row["records_saved"] == 1


# ------------------------------------------------ external revisor hook


def _install_external_hooks(monkeypatch: pytest.MonkeyPatch, reviser, auditor) -> None:
    # raising=False: without the external package installed, the guarded
    # imports leave audit_python_record unbound in the module namespace;
    # the monkeypatch both creates and restores the attribute.
    monkeypatch.setattr(gh, "revise_python_record", reviser)
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(
        gh, "audit_python_record",
        lambda record, deprecated_symbols=None, run_strict_deprecation_check=False: auditor(record),
        raising=False,
    )


def test_external_revisor_preferred_over_builtin_codemods(tmp_path, monkeypatch):
    cfg_path = _harvest_run(monkeypatch, tmp_path, "hook", _stale_mix_items(), _stale_mix_streams())
    out = _category_dir(tmp_path, "hook")
    external_code = "def legacy(df):\n    return list(df.items())  # externally revised"
    seen: List[str] = []

    def reviser(record, deprecated_symbols=None):
        seen.append(record["full_code"])
        if "iteritems" in record["full_code"]:
            return ({**record, "full_code": external_code}, ["external_rule_x"])
        return ({**record}, ["declined: not a revision target"])  # no change

    _install_external_hooks(monkeypatch, reviser, lambda record: ("FRESH", []))

    assert _revise_run(cfg_path) == 0

    assert STALE_ITERITEMS in seen  # the hook ran on the quarantined record
    # the builtin output is absent: the external rewrite won
    assert _code_side(out, external_code) in ("train", "eval")
    assert _code_side(out, REVISED_ITERITEMS) is None
    rec = next(r for r in _records(out / "revised.jsonl"))
    assert rec["full_code"] == external_code
    assert rec["revision_log"]["rules"] == ["external_rule_x"]
    # the records the hook declined stay queued (authoritative no-change)
    remainder = _records(next((out / "staging" / "quarantine").glob("*.jsonl")))
    assert sorted(r["full_code"] for r in remainder) == sorted(
        [STALE_NPBOOL, STALE_REVISED_BUT_BROKEN]
    )
    assert all(r["revision_attempted"]["rules"] == [] for r in remainder)
    manifest = _read_manifest(tmp_path, "hook")
    assert manifest["categories"][0]["revised_records"] == 1


def test_external_revisor_exception_degrades_loudly_to_builtin(tmp_path, monkeypatch):
    cfg_path = _harvest_run(monkeypatch, tmp_path, "hookfail", _stale_mix_items(), _stale_mix_streams())
    out = _category_dir(tmp_path, "hookfail")

    def reviser(record, deprecated_symbols=None):
        raise RuntimeError("hook bug")

    _install_external_hooks(monkeypatch, reviser, lambda record: ("FRESH", []))

    assert _revise_run(cfg_path) == 0

    # builtin fallback still reintegrated both fixable records
    assert _code_side(out, REVISED_ITERITEMS) in ("train", "eval")
    assert _code_side(out, REVISED_NPBOOL) in ("train", "eval")
    manifest = _read_manifest(tmp_path, "hookfail")
    warnings = manifest["categories"][0]["staging_warnings"]
    assert len(warnings) == 1
    assert "external revise hook failed on" in warnings[0]


def test_external_revisor_no_change_is_authoritative(tmp_path, monkeypatch):
    """A functional hook that declines to revise wins over the builtin
    codemod: the record stays queued (never revised behind its back)."""
    cfg_path = _harvest_run(monkeypatch, tmp_path, "hookno", _stale_mix_items(), _stale_mix_streams())
    out = _category_dir(tmp_path, "hookno")

    def reviser(record, deprecated_symbols=None):
        return ({**record}, ["tried something"])

    _install_external_hooks(monkeypatch, reviser, lambda record: ("FRESH", []))

    assert _revise_run(cfg_path) == 0

    assert _code_side(out, REVISED_ITERITEMS) is None  # builtin did NOT run
    manifest = _read_manifest(tmp_path, "hookno")
    assert manifest["categories"][0]["revised_records"] == 0
    assert manifest["categories"][0]["revision_failed"] == 3
    remainder = _records(next((out / "staging" / "quarantine").glob("*.jsonl")))
    assert all(r["revision_attempted"]["rules"] == [] for r in remainder)


def test_external_revisor_pre_signature_positional_form(tmp_path, monkeypatch):
    cfg_path = _harvest_run(monkeypatch, tmp_path, "hookpos", _stale_mix_items(), _stale_mix_streams())
    out = _category_dir(tmp_path, "hookpos")

    def reviser(record):  # no deprecated_symbols kwarg -> TypeError then retry
        return {"full_code": REVISED_ITERITEMS}

    _install_external_hooks(monkeypatch, reviser, lambda record: ("FRESH", []))

    assert _revise_run(cfg_path) == 0
    assert _code_side(out, REVISED_ITERITEMS) in ("train", "eval")


# -------------------------------------------------------- .corrupt hygiene


def test_corrupt_lines_moved_out_of_both_staging_classes(tmp_path):
    out = tmp_path / "out-hyg" / "python"
    cdir = out / "staging"
    qdir = out / "staging" / "quarantine"
    cdir.mkdir(parents=True)
    qdir.mkdir(parents=True)

    corpus_rec = {
        "domain": "python", "header": "", "full_code": FRESH_CODE,
        "unit_tests": [], "source_dataset": "org/clean", "sha": "shaC",
        "harvested_at": "2026-01-01T00:00:00+00:00",
    }
    cfile = cdir / f"{gh._staging_stem('org/clean')}@shaC.jsonl"
    cfile.write_text(json.dumps(corpus_rec) + "\n" + '{"torn corpus line\n', encoding="utf-8")

    stale_rec = {
        "domain": "python", "header": "", "full_code": STALE_ITERITEMS,
        "unit_tests": [], "source_dataset": "org/q", "sha": "shaQ",
        "harvested_at": "2026-01-01T00:00:00+00:00", "audit_failures": ["..."],
    }
    qfile = qdir / f"{gh._staging_stem('org/q')}@shaQ.jsonl"
    qfile.write_text(json.dumps(stale_rec) + "\n" + "{{torn quarantine\n", encoding="utf-8")

    cfg = _global_cfg(tmp_path, "hyg")
    cfg["output_dir"] = str(tmp_path / "out-hyg")
    cfg["state_db"] = str(tmp_path / "state-hyg.db")
    cfg_path = _write_config(tmp_path, cfg)
    assert _revise_run(cfg_path) == 0

    # torn lines preserved verbatim in .corrupt, staging cleaned
    ccorrupt = cdir / (cfile.name + ".corrupt")
    qcorrupt = qdir / (qfile.name + ".corrupt")
    assert '{"torn corpus line' in ccorrupt.read_text(encoding="utf-8")
    assert "{{torn quarantine" in qcorrupt.read_text(encoding="utf-8")
    assert [r["full_code"] for r in _records(cfile)] == [FRESH_CODE]
    # the one stale record was revised -> the queue slot is gone
    assert not qfile.exists()
    # and the revision still happened despite the torn lines
    out_cat = tmp_path / "out-hyg" / "python"
    assert _code_side(out_cat, REVISED_ITERITEMS) in ("train", "eval")

    manifest = _read_manifest(tmp_path, "hyg")
    warnings = manifest["categories"][0]["staging_warnings"]
    assert len(warnings) == 2
    assert all(".corrupt" in w for w in warnings)

    # idempotent: a second pass finds no torn lines and appends nothing
    assert _revise_run(cfg_path) == 0
    assert '{"torn corpus line' in ccorrupt.read_text(encoding="utf-8")
    assert ccorrupt.read_text(encoding="utf-8").count("torn corpus line") == 1


# ---------------------------------------------------------- CLI surface


def test_revise_unknown_category_fails_before_db(tmp_path):
    cfg_path = _write_config(tmp_path, _global_cfg(tmp_path, "unk"))
    with pytest.raises(ValueError, match="Unknown category 'nonexistent'"):
        gh.run(["--config", cfg_path, "--revise", "--category", "nonexistent"])
    assert not (tmp_path / "state-unk.db").exists()
    assert not (tmp_path / "out-unk").exists()


def test_revise_runs_offline_without_hub_client(tmp_path, monkeypatch):
    """Revision is corpus maintenance: no HfApi is constructed or
    required (the harvest path would raise)."""
    monkeypatch.setattr(gh, "HfApi", None)
    items = [_DS("org/off", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {"org/off": _rows(STALE_ITERITEMS)}
    cfg_path = _harvest_run_for_offline(tmp_path, monkeypatch, items, streams)
    assert _revise_run(cfg_path) == 0
    manifest = _read_manifest(tmp_path, "off")
    assert manifest["categories"][0]["revised_records"] == 1


def _harvest_run_for_offline(tmp_path, monkeypatch, items, streams):
    # harvest with a working HfApi double first, THEN disable it.
    _patch_harvest(monkeypatch, items, streams)
    cfg_path = _write_config(tmp_path, _global_cfg(tmp_path, "off"))
    assert gh.run(["--config", cfg_path]) == 0
    monkeypatch.setattr(gh, "HfApi", None)
    return cfg_path


def test_revise_single_category_scope(tmp_path, monkeypatch):
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    categories = {
        "python": {"search_query": "python code", "modality": "code"},
        "physics": {"search_query": "physics", "modality": "science_qa"},
    }
    cfg = _global_cfg(tmp_path, "scope")
    cfg_path = _write_config(tmp_path, cfg, categories=categories)
    items = [_DS("org/s", "sha1", "2026-01-01", card_data=_Card("mit"))]
    _patch_harvest(monkeypatch, items, {"org/s": _rows(STALE_ITERITEMS)})
    assert gh.run(["--config", cfg_path]) == 0  # harvest both categories

    assert _revise_run(cfg_path, category="python") == 0

    manifest = _read_manifest(tmp_path, "scope")
    assert manifest["run"]["category_scope"] == ["python"]
    assert [c["category"] for c in manifest["categories"]] == ["python"]
    assert manifest["categories"][0]["revised_records"] == 1


def test_harvest_manifest_still_records_harvest_mode_and_revised_view(tmp_path, monkeypatch):
    """The harvest mode keeps its R-9 manifest shape (mode="harvest")
    and compaction keeps revised.jsonl a live derived view: a purge of
    superseded revised content removes it from the view."""
    items = [_DS("org/v", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams_v1 = {"org/v": _rows(STALE_ITERITEMS)}
    cfg_path = _harvest_run(monkeypatch, tmp_path, "view", items, streams_v1)
    assert _revise_run(cfg_path) == 0
    out = _category_dir(tmp_path, "view")
    assert [r["full_code"] for r in _records(out / "revised.jsonl")] == [REVISED_ITERITEMS]

    # version bump to a revision whose rows are all fresh: the v1 staging
    # (holding the revised record) is purged by the ratified
    # revise-to-latest policy; the derived view drops it accordingly.
    items2 = [_DS("org/v", "sha2", "2026-02-01", card_data=_Card("mit"))]
    _patch_harvest(monkeypatch, items2, {"org/v": _rows(FRESH_CODE)})
    assert gh.run(["--config", cfg_path]) == 0

    manifest = _read_manifest(tmp_path, "view")
    assert manifest["run"]["mode"] == "harvest"
    assert _records(out / "revised.jsonl") == []
    assert _code_side(out, REVISED_ITERITEMS) is None
    assert _code_side(out, FRESH_CODE) in ("train", "eval")


# ------------------------------------------------- adversarial edge pins


def _hand_rec(code: str, ds: str, sha: str = "sha1") -> Dict[str, Any]:
    return {
        "domain": "python", "header": "", "full_code": code, "unit_tests": [],
        "source_dataset": ds, "sha": sha, "harvested_at": "2026-01-01T00:00:00+00:00",
        "audit_failures": ["Deprecated API pattern: ... at line 1"],
    }


def test_revised_content_owned_by_foreign_category_keeps_its_split(tmp_path):
    """R-4 invariant under revision: revised content already claimed by a
    foreign category materializes on THAT owner's split (not the current
    ratio), counts one cross_category_duplicate, and never re-claims."""
    out = tmp_path / "out-xcat" / "python"
    qdir = out / "staging" / "quarantine"
    qdir.mkdir(parents=True)
    (qdir / f"{gh._staging_stem('org/loc')}@sha1.jsonl").write_text(
        json.dumps(_hand_rec(STALE_ITERITEMS, "org/loc")) + "\n", encoding="utf-8")
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    try:
        db.claim_content(gh._content_sha256(REVISED_ITERITEMS), "eval", "org/foreign", "power_systems")
        cfg = _global_cfg(tmp_path, "xcat")
        cfg["output_dir"] = str(tmp_path / "out-xcat")
        cfg["state_db"] = str(tmp_path / "state.db")
        summary = gh.revise_category("python", cfg, db)

        assert summary["revised_records"] == 1
        assert summary["cross_category_duplicates"] == 1
        assert _code_side(out, REVISED_ITERITEMS) == "eval"  # owner's split
        row = db.conn.execute(
            "SELECT split, first_category FROM content_index WHERE content_sha256=?",
            (gh._content_sha256(REVISED_ITERITEMS),),
        ).fetchone()
        assert row == ("eval", "power_systems")  # original claim untouched
    finally:
        db.close()


def test_mixed_content_quarantine_file_routes_per_record(tmp_path):
    """Orphan-merge shape: one queue file holding records of TWO datasets
    — each record re-enters its OWN dataset's corpus staging (per-record
    routing), the queue slot is removed on full drain, and both datasets'
    DB rows re-record from the record's provenance, not the filename."""
    out = tmp_path / "out-mixed" / "python"
    qdir = out / "staging" / "quarantine"
    qdir.mkdir(parents=True)
    (qdir / f"{gh._staging_stem('org/a')}@sha1.jsonl").write_text(
        json.dumps(_hand_rec(STALE_ITERITEMS, "org/a", "sha1")) + "\n"
        + json.dumps(_hand_rec("import numpy as np\nv = np.bool", "org/b", "shaX")) + "\n",
        encoding="utf-8",
    )
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    try:
        db.record_result("org/a", "python", "downloads", "sha1", "d1", "HARVESTED_EMPTY")
        db.record_result("org/b", "python", "likes", "sha1", "d1", "HARVESTED_EMPTY")
        cfg = _global_cfg(tmp_path, "mixed")
        cfg["output_dir"] = str(tmp_path / "out-mixed")
        cfg["state_db"] = str(tmp_path / "state.db")
        summary = gh.revise_category("python", cfg, db)

        staging = sorted((out / "staging").glob("*.jsonl"))
        assert [p.name for p in staging] == [
            f"{gh._staging_stem('org/a')}@sha1.jsonl",
            f"{gh._staging_stem('org/b')}@shaX.jsonl",
        ]
        staged = {p.name: {r["full_code"] for r in _records(p)} for p in staging}
        assert staged[f"{gh._staging_stem('org/a')}@sha1.jsonl"] == {REVISED_ITERITEMS}
        assert staged[f"{gh._staging_stem('org/b')}@shaX.jsonl"] == {"import numpy as np\nv = bool"}
        assert not list(qdir.glob("*.jsonl"))
        assert summary["revised_records"] == 2
        for ds in ("org/a", "org/b"):
            row = db.dataset_row(ds, "python")
            assert row["status"] == "HARVESTED" and row["records_saved"] == 1
            assert json.loads(row["schema_json"])["revised_records"] == 1
    finally:
        db.close()


def test_crashed_pass_converges_via_duplicate_drain(tmp_path):
    """Crash-window convergence (stage-then-drain ordering): a pass that
    died after staging + claims but before the drain rewrite re-processes
    the undrained queue, resolves every record through the duplicate
    consult, re-records the row, and never duplicates a corpus or
    revised.jsonl line."""
    out = tmp_path / "out-crash" / "python"
    qdir = out / "staging" / "quarantine"
    cdir = out / "staging"
    qdir.mkdir(parents=True)
    qfile = qdir / f"{gh._staging_stem('org/c')}@sha1.jsonl"
    qfile.write_text(json.dumps(_hand_rec(STALE_ITERITEMS, "org/c")) + "\n", encoding="utf-8")
    # the "crashed pass" already staged the revision and made its claims
    crashed_rec = _hand_rec(STALE_ITERITEMS, "org/c")
    crashed_rec.pop("audit_failures")
    crashed_rec["full_code"] = REVISED_ITERITEMS
    crashed_rec["revision_log"] = {
        "rules": ["iteritems->items"], "revised_at": "2026-01-02T00:00:00+00:00",
        "source_dataset": "org/c", "source_sha": "sha1",
    }
    (cdir / f"{gh._staging_stem('org/c')}@sha1.jsonl").write_text(
        json.dumps(crashed_rec) + "\n", encoding="utf-8")
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    try:
        db.record_result("org/c", "python", "downloads", "sha1", "d1", "HARVESTED_EMPTY")
        db.claim_content(gh._content_sha256(REVISED_ITERITEMS), "train", "org/c", "python")
        db.claim_category_occurrence(gh._content_sha256(REVISED_ITERITEMS), "python", "org/c")
        cfg = _global_cfg(tmp_path, "crash")
        cfg["output_dir"] = str(tmp_path / "out-crash")
        cfg["state_db"] = str(tmp_path / "state.db")
        summary = gh.revise_category("python", cfg, db)

        assert summary["revised_records"] == 0
        assert summary["duplicates_skipped"] == 1
        assert summary["quarantine_remaining"] == 0
        assert not list(qdir.glob("*.jsonl"))  # converged: slot drained
        assert [r["full_code"] for r in _records(out / "revised.jsonl")] == [REVISED_ITERITEMS]
        assert len(_records(out / "train.jsonl")) + len(_records(out / "eval.jsonl")) == 1
        row = db.dataset_row("org/c", "python")
        assert row["status"] == "HARVESTED" and row["records_saved"] == 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
