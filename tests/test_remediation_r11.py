"""Regression tests for remediation R-11 (config wiring — M-2 closed).

Covers AUDIT_REPORT finding M-2 (dead configuration: the per-category
`seq_len` and `verifier` keys in categories.yaml were never read by any
code; `max_chars` was a hardcoded 1200 in normalize_row) and the R-11
brief's acceptance criteria:

- seq_len -> max_chars derivation matrix (chars = seq_len * 4, clamped
  to [MAX_CHARS_FLOOR, MAX_CHARS_CAP]) incl. the floor, the cap, and
  the DEFAULT_SEQ_LEN backward-compatibility identity (300 * 4 = 1200
  = the pre-R-11 hardcoded budget).
- The derivation is genuinely WIRED: harvest_category threads the
  derived budget into the row loop (a small seq_len drops a row the
  default budget keeps — pre-R-11 the key was inert).
- verifier -> freshness strategy dispatch (python_ast_exec /
  java_static / sympy_symbolic / factual_qa), including passthrough
  semantics — check_freshness returns (True, []): never quarantined —
  the no-stale-inheritance re-wire contract, and loud ConfigError
  rejection of unknown verifier values (never a silent fallback;
  internal strategy names are not config spellings).
- Grep acceptance as a permanent pin: every key in the shipped
  categories.yaml is a key the code reads (walked against the module's
  CONFIG_* registries), every registry key appears in the shipped yaml
  (no dead registry entries), and each registry key has a live READ in
  the module source (a registry without a read would be the same lie
  M-2 was).
- License-constants reconciliation: the shipped yaml mirrors the module
  defaults exactly; config wins when present, module constants are the
  documented default source.
- Full-schema validator enforcement: seq_len/verifier optional with
  documented defaults (a config carrying neither key stays valid),
  wrong types and unknown keys are loud errors naming the exact key
  path and listing the allowed set, error messages are bounded, and
  the license policy/allowlist asymmetry is unified DEFAULT-BOTH (a
  missing license_missing_policy is valid; an invalid value still
  errors).
- The carried R-7 ruling, recorded by R-11: DEPRECATED_SYMBOLS is
  still passed to the external auditor BY IDENTITY (the per-call
  set() copy was explicitly rejected) — unchanged by the wiring.
- Iter-2 regressions (qa_qc/reports/R-11_iter1_qa.md, F1/F2): a
  non-string config key — a plain YAML-1.1 typo (`no:` parses as a
  bool key, `1:` as int, `~:` as None) — is a loud ConfigError at
  every validator level and through run(), never a raw TypeError off
  the validator's own error path (the iter-1 message join crashed on
  raw keys); and table hygiene covers categories REMOVED from the
  config (reset-first wiring): no stale entry survives a config that
  omits the category, and a verifier-less run leaves the table
  exactly at its import-time contents.

No network access; the `datasets` package is never imported.
"""

import ast
import inspect
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category


REPO_YAML = Path(__file__).resolve().parents[1] / "categories.yaml"
_MODULE_SOURCE = Path(gh.__file__).read_text(encoding="utf-8")

# Parametrize source for the registry-walk tests: the real R-11 registry
# keys, or a single loud placeholder when the registry does not exist
# (pre-R-11 worktree) so the test FAILS on its first assert — collection
# must not crash, and a skipped test would be a silent pass.
_MISSING_REGISTRY = object()


def _registry_keys(name: str) -> list:
    value = getattr(gh, name, None)
    return sorted(value) if isinstance(value, frozenset) else [_MISSING_REGISTRY]

STALE_CODE = "def legacy(df):\n    return list(df.iteritems())"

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
        return list(self.items) if sort == "downloads" else []


@pytest.fixture(autouse=True)
def _restore_freshness_strategies():
    """Module-global seam state: run()/_apply_verifier_strategies mutate
    FRESHNESS_STRATEGIES; every test in this file leaves it exactly as
    it found it so no later suite (r7 pins the import-time table) ever
    observes this file's wiring."""
    snapshot = dict(gh.FRESHNESS_STRATEGIES)
    yield
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(snapshot)


def _shipped_cfg() -> Dict[str, Any]:
    return gh.yaml.safe_load(REPO_YAML.read_text(encoding="utf-8"))


def _base_cfg(tmp_path: Path) -> Dict[str, Any]:
    return {
        "top_k": 20,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / "out"),
        "state_db": str(tmp_path / "state.db"),
        "license_missing_policy": "allow",
        "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


def _cats(**overrides: Any) -> Dict[str, Any]:
    entry: Dict[str, Any] = {"search_query": "q", "modality": "code"}
    entry.update(overrides)
    return {"python": entry}


def _write_config(tmp_path: Path, categories: Dict[str, Any],
                  harvester: Optional[Dict[str, Any]] = None, name: str = "categories.yaml") -> str:
    """JSON-as-YAML config file (the run() path parses it with yaml.safe_load)."""
    cfg = {
        "harvester": harvester if harvester is not None else _base_cfg(tmp_path),
        "categories": categories,
    }
    path = tmp_path / name
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


def _patch_run_doubles(monkeypatch: pytest.MonkeyPatch, items: List[_DS],
                       rows: List[Dict[str, Any]], tag: str) -> None:
    """Hub API + streaming loader + canned Gemma verdict (no network)."""
    monkeypatch.setattr(gh, "HfApi", lambda: _API(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))


def _run_and_read_summary(tmp_path: Path) -> Dict[str, Any]:
    manifest = json.loads(
        (tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    return manifest["categories"][0]


# ============================================== seq_len -> max_chars matrix


@pytest.mark.parametrize(
    "seq_len,expected",
    [
        (256, 1024),  # shipped value for all 7 categories
        (300, 1200),  # DEFAULT_SEQ_LEN -> the pre-R-11 universal budget
        (64, 256),
        (50, 200),  # floor boundary: 50 * 4 == floor, taken verbatim
        (10, 200),  # floor binds
        (1, 200),  # pathological-but-valid: clamped, never a 100% filter
        (2000, 8000),  # cap boundary: 2000 * 4 == cap, taken verbatim
        (2500, 8000),  # cap binds
    ],
)
def test_derive_max_chars_matrix(seq_len, expected):
    assert gh.derive_max_chars(seq_len) == expected


def test_derivation_constants_and_backward_compat_identity():
    """The recorded formula: chars = seq_len * 4 clamped to [200, 8000];
    DEFAULT_SEQ_LEN reproduces the pre-R-11 hardcoded 1200 EXACTLY, so
    KEYLESS configs keep the pre-R-11 record-generation budget (the
    seq_len axis only — freshness/verifier dispatch is a separate
    axis, and the shipped yaml's seq_len: 256 -> 1024 budget is the
    disclosed tightening pinned by the disclosure tests below)."""
    assert gh.CHARS_PER_SEQ_TOKEN == 4
    assert gh.MAX_CHARS_FLOOR == 200
    assert gh.MAX_CHARS_CAP == 8000
    assert gh.DEFAULT_SEQ_LEN == 300
    assert gh.derive_max_chars(gh.DEFAULT_SEQ_LEN) == 1200


def test_normalize_row_default_is_the_pre_r11_budget():
    """Direct normalize_row callers keep the exact pre-R-11 default."""
    default = inspect.signature(gh.normalize_row).parameters["max_chars"].default
    assert default == 1200
    assert default == gh.derive_max_chars(gh.DEFAULT_SEQ_LEN)


@pytest.mark.parametrize("bad", [True, "300", 300.0, None, 0, -1])
def test_derive_max_chars_rejects_non_positive_int_loudly(bad):
    # bools, strings, floats, zero, negatives: loud, never a silent default.
    with pytest.raises(ValueError, match="seq_len must be a positive integer"):
        gh.derive_max_chars(bad)


# ==================================== derivation wired: real row-loop e2e


def test_harvest_threads_derived_max_chars_into_the_row_loop(tmp_path, monkeypatch):
    """M-2 acceptance, harvest side: the per-category seq_len actually
    changes what is harvested through the REAL row loop. One 600-char
    row: kept under seq_len=256 (budget 1024), dropped as oversize
    under seq_len=100 (budget 400). Pre-R-11 both budgets were the
    same inert 1200 and BOTH runs saved the row."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    row = {"content": "x" * 600}
    assert 400 < len(row["content"]) < 1024  # between the two budgets

    def run_with(seq_len: int) -> Dict[str, Any]:
        cfg = _base_cfg(tmp_path)
        cfg["output_dir"] = str(tmp_path / f"out-{seq_len}")
        cfg["state_db"] = str(tmp_path / f"state-{seq_len}.db")
        db = HarvesterStateDB(cfg["state_db"])
        res = harvest_category(
            "python",
            {"search_query": "q", "modality": "code", "seq_len": seq_len},
            cfg, _API(items), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list([row])),
        )
        db.close()
        return res

    kept = run_with(256)
    dropped = run_with(100)
    assert kept["train_rows"] + kept["eval_rows"] == 1
    assert dropped["train_rows"] + dropped["eval_rows"] == 0
    # the drop really happened in the row loop: a zero-yield harvest of
    # an accepted, non-empty dataset records HARVESTED_EMPTY (R-3), not
    # HARVESTED.
    assert kept["harvested_empty"] == 0
    assert dropped["harvested_empty"] == 1


def test_missing_seq_len_keeps_the_pre_r11_budget(tmp_path, monkeypatch):
    """Defaulted key (recorded decision): a config WITHOUT seq_len
    harvests with the old universal 1200 — the 2000-char row that the
    pre-R-11 code dropped is still dropped (parity, both sides)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    cfg = _base_cfg(tmp_path)
    db = HarvesterStateDB(cfg["state_db"])
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},  # no seq_len
        cfg, _API(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True:
            iter(list([{"content": "x" * 2000}])),
    )
    db.close()
    assert res["train_rows"] + res["eval_rows"] == 0
    assert res["harvested_empty"] == 1


# ---- iter-3 (auditor RC1/RC2): the operator-impact DISCLOSURE pin.
# The module now documents the seq_len -> max_chars change in operator
# terms, and these tests pin the DISCLOSED numbers against the shipped
# tree: keyless configs -> DEFAULT_SEQ_LEN 300 -> 1200 (parity for
# KEYLESS configs only); the SHIPPED categories.yaml sets seq_len: 256
# on all seven categories -> budget 1024, which DROPS targets of
# 1025-1200 chars (and header+target above 1536 via the 1.5 secondary
# threshold) that the old 1200 budget kept; per-category values
# between floor and cap are taken verbatim.


def test_shipped_seq_len_disclosure_budget_is_1024_for_every_category():
    """Auditor RC2(a): derive_max_chars(entry["seq_len"]) == 1024 for
    EVERY category of the shipped categories.yaml (seq_len: 256 ->
    256 * 4 = 1024), plus the KEYLESS parity case the disclosure also
    states (DEFAULT_SEQ_LEN = 300 -> 1200, the pre-R-11 budget). This
    test's PURPOSE is to FAIL whenever the shipped seq_len,
    DEFAULT_SEQ_LEN, or a derivation clamp (CHARS_PER_SEQ_TOKEN /
    MAX_CHARS_FLOOR / MAX_CHARS_CAP) changes: that is a corpus-shape
    change for every shipped category, and the operator disclosure
    (module docstring bullet, derive_max_chars block comment,
    validate_config docstring) must be revisited together with it —
    the numbers 256 -> 1024 and 300 -> 1200 are load-bearing operator
    facts, not incidental test fixtures."""
    for cat, entry in _shipped_cfg()["categories"].items():
        # R-15 (carried R-11 doc+pin pass): entry.get + an explicit
        # message — a shipped category that ever DROPS its seq_len must
        # fail with this assertion's disclosure-revisit instruction,
        # not a bare KeyError from entry["seq_len"].
        seq_len = entry.get("seq_len")
        assert seq_len is not None and gh.derive_max_chars(seq_len) == 1024, (
            f"category {cat!r}: shipped seq_len {seq_len!r} no "
            "longer derives the disclosed 1024-char budget — revisit the "
            "R-11 operator disclosure (module docstring, derive_max_chars "
            "block comment, validate_config docstring)"
        )
    assert gh.CHARS_PER_SEQ_TOKEN == 4
    assert gh.MAX_CHARS_FLOOR == 200
    assert gh.MAX_CHARS_CAP == 8000
    assert gh.DEFAULT_SEQ_LEN == 300
    assert gh.derive_max_chars(gh.DEFAULT_SEQ_LEN) == 1200


def test_shipped_budget_boundary_through_normalize_row():
    """Auditor RC2(b): the disclosed drop boundary, pinned through
    normalize_row itself. At the SHIPPED budget (max_chars=1024, what
    derive_max_chars(256) gives every shipped category): a 1024-char
    target is KEPT, a 1025-char target is DROPPED. At the KEYLESS
    budget (max_chars=1200, derive_max_chars(DEFAULT_SEQ_LEN)):
    1100- and 1200-char targets are KEPT. Together those pin the
    disclosed corpus-shape tightening — targets of 1025-1200 chars the
    old 1200 budget kept are dropped under the shipped 1024 budget —
    and the secondary threshold the disclosure names (header+target
    above 1024 * 1.5 = 1536 drops at the shipped budget what the 1200
    budget's 1800 keeps). This pins the boundary SEMANTICS at the
    disclosed numbers — a keep/drop flip at 1024/1025 under the
    shipped budget, at 1100/1200 under the keyless budget, or in the
    1.5 secondary threshold fails here; drift in the shipped seq_len /
    DEFAULT_SEQ_LEN / clamps themselves is caught by the companion
    disclosure test above, whose constant pins make any such move a
    loud failure that demands revisiting the disclosure."""
    schema = dict(QA_MAP)  # header_col None -> header "" -> pure target boundary
    kept = gh.normalize_row(
        {"content": "x" * 1024}, "physics", "org/a", schema, max_chars=1024
    )
    assert len(kept) == 1 and kept[0]["full_code"] == "x" * 1024
    assert gh.normalize_row(
        {"content": "x" * 1025}, "physics", "org/a", schema, max_chars=1024
    ) == []
    for n in (1100, 1200):
        kept = gh.normalize_row(
            {"content": "x" * n}, "physics", "org/a", schema, max_chars=1200
        )
        assert len(kept) == 1 and kept[0]["full_code"] == "x" * n
    # secondary threshold: header 700 + target 900 = 1600 is above
    # 1024 * 1.5 = 1536 (dropped at the shipped budget) but under the
    # 1200 budget's 1800 (kept).
    header_schema = {**QA_MAP, "header_col": "prompt"}
    row = {"prompt": "h" * 700, "content": "x" * 900}
    assert gh.normalize_row(
        row, "physics", "org/a", header_schema, max_chars=1024
    ) == []
    assert len(
        gh.normalize_row(row, "physics", "org/a", header_schema, max_chars=1200)
    ) == 1


def test_module_disclosure_prose_names_the_operator_impact_numbers():
    """R-15 doc pass (carried R-11 audit): the module's operator-impact
    DISCLOSURE must keep naming the load-bearing numbers — 1024 (the
    shipped budget), 1200 (the keyless parity budget), 1536 (the 1.5
    secondary threshold), and the shipped seq_len: 256 — in the module
    docstring itself. Prose drift now goes red independently of the
    numeric pins above: a rewrite that deletes the disclosure while
    leaving the constants would otherwise pin a contract nobody
    states. The final assert also pins the R-15 J1 scoping clause
    (the 1536 threshold is disclosed as the GENERIC path's; the python
    raw-code path budgets the sliced full_code)."""
    doc = gh.__doc__
    for anchor in ("1024", "1200", "1536", "seq_len: 256"):
        assert anchor in doc, (
            f"module docstring no longer discloses {anchor!r} — the R-11"
            " operator disclosure was load-bearing prose, not commentary;"
            " restore it (or re-disclose the new numbers) together with"
            " any budget change"
        )
    assert "raw-code path budgets" in doc  # the J1 scoping clause


# ========================================= verifier -> strategy dispatch


@pytest.mark.parametrize(
    "verifier,strategy",
    [
        ("python_ast_exec", "python_ast"),
        ("java_static", "java_external"),
        ("sympy_symbolic", "passthrough"),
        ("factual_qa", "passthrough"),
    ],
)
def test_verifier_spellings_map_to_registry_strategies(verifier, strategy):
    gh._apply_verifier_strategies({"physics": {"search_query": "q", "modality": "science_qa",
                                               "verifier": verifier}})
    assert gh.FRESHNESS_STRATEGIES["physics"] == strategy
    assert callable(gh.FRESHNESS_STRATEGY_REGISTRY[strategy])


def test_apply_restores_defaults_for_categories_without_verifier():
    """No stale inheritance: wire an override, then re-wire the same
    category WITHOUT the key -> the import-time default wins again."""
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code", "verifier": "sympy_symbolic"}}
    )
    assert gh.FRESHNESS_STRATEGIES["python"] == "passthrough"
    gh._apply_verifier_strategies({"python": {"search_query": "q", "modality": "code"}})
    assert gh.FRESHNESS_STRATEGIES["python"] == "python_ast"


def test_apply_removes_stale_overrides_of_non_default_categories():
    """A non-default category wired by a previous config, then re-wired
    without a verifier: the entry is REMOVED (check_freshness's
    .get(cat, "passthrough") default governs), never left stale."""
    gh._apply_verifier_strategies(
        {"physics": {"search_query": "q", "modality": "science_qa", "verifier": "python_ast_exec"}}
    )
    assert gh.FRESHNESS_STRATEGIES["physics"] == "python_ast"
    gh._apply_verifier_strategies({"physics": {"search_query": "q", "modality": "science_qa"}})
    assert "physics" not in gh.FRESHNESS_STRATEGIES
    assert gh.check_freshness({"full_code": "x = 1"}, "physics") == (True, [])


@pytest.mark.parametrize("verifier", ["sympy_symbolic", "factual_qa"])
def test_passthrough_verifiers_never_quarantine_any_content(verifier):
    """Passthrough contract, spelled out: check_freshness returns
    (True, []) — unconditionally fresh, no reasons, no quarantine
    routing — regardless of content. These modalities have no checker
    in this pipeline (documented no-op)."""
    gh._apply_verifier_strategies(
        {"physics": {"search_query": "q", "modality": "science_qa", "verifier": verifier}}
    )
    stale = {"full_code": "import numpy as np\nx = np.bool\n", "header": "h"}
    assert gh.check_freshness(stale, "physics") == (True, [])


def test_python_family_check_can_be_disabled_via_config_spelling():
    """The wiring is a real override, not a no-op read: an operator may
    route the python category to a passthrough modality, and the R-7
    check stops firing for it."""
    stale = {"full_code": "import numpy as np\nx = np.bool\n", "header": "h"}
    assert gh.check_freshness(stale, "python")[0] is False  # default table
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code", "verifier": "sympy_symbolic"}}
    )
    assert gh.check_freshness(stale, "python") == (True, [])


def test_verifierless_apply_leaves_the_import_time_table_untouched():
    """Cross-run hygiene, pinned: re-wiring a verifier-less config must
    not grow or change the default table (r7 pins its import-time
    contents — a verifier-less run may never violate that pin)."""
    before = dict(gh.FRESHNESS_STRATEGIES)
    gh._apply_verifier_strategies(
        {
            "python": {"search_query": "q", "modality": "code"},
            "physics": {"search_query": "p", "modality": "science_qa"},
        }
    )
    assert dict(gh.FRESHNESS_STRATEGIES) == before


# ---- iter-2 (F2): table hygiene must cover categories REMOVED from
# the config. The iter-1 pop/restore visited only the CURRENT config's
# categories, so a category absent from the new config kept the
# previous run's entry — QAQC falsified the docstring's "a verifier-less
# run leaves the table exactly at its import-time contents" with
# exactly that shape (physics kept 'python_ast' after removal). The
# iter-2 design RESETS the table to the import-time snapshot before
# applying the config, so the invariant holds for the whole table.


def test_apply_drops_stale_entries_for_categories_removed_from_the_config():
    """F2, the QAQC repro shape: run 1 wires BOTH a non-default
    category (physics) and a default-table category (java) with
    explicit overrides; run 2's config contains NEITHER. No stale
    entry may survive run 2: physics ends with NO entry
    (check_freshness's .get(cat, "passthrough") default governs
    again), java is back at its import-time value, and the whole
    table is exactly the import-time snapshot."""
    gh._apply_verifier_strategies(
        {
            "physics": {"search_query": "q", "modality": "science_qa",
                        "verifier": "python_ast_exec"},
            "java": {"search_query": "j", "modality": "code",
                     "verifier": "sympy_symbolic"},
        }
    )
    assert gh.FRESHNESS_STRATEGIES["physics"] == "python_ast"
    assert gh.FRESHNESS_STRATEGIES["java"] == "passthrough"
    # run 2: a config WITHOUT physics and WITHOUT java.
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code"}}
    )
    assert "physics" not in gh.FRESHNESS_STRATEGIES  # non-default: gone
    assert gh.FRESHNESS_STRATEGIES["java"] == "java_external"  # default restored
    assert gh.check_freshness(
        {"full_code": "import numpy as np\nx = np.bool\n"}, "physics"
    ) == (True, [])
    assert list(gh.FRESHNESS_STRATEGIES.items()) == list(
        gh._FRESHNESS_STRATEGY_DEFAULTS.items()
    )


def test_verifierless_apply_restores_the_exact_import_time_snapshot():
    """The module-comment invariant, made TRUE by the reset-first
    design (F2 option a): whatever a PREVIOUS config wired — a
    default-table category overridden, a non-default category added —
    a verifier-less apply whose config even OMITS the previously
    wired categories restores the table EXACTLY to the import-time
    snapshot: same keys, same values, same order."""
    gh._apply_verifier_strategies(
        {
            "python": {"search_query": "q", "modality": "code",
                       "verifier": "sympy_symbolic"},
            "physics": {"search_query": "q", "modality": "science_qa",
                        "verifier": "java_static"},
        }
    )
    assert gh.FRESHNESS_STRATEGIES["python"] == "passthrough"
    assert gh.FRESHNESS_STRATEGIES["physics"] == "java_external"
    # verifier-less config that also drops `physics` entirely:
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code"}}
    )
    assert list(gh.FRESHNESS_STRATEGIES.items()) == list(
        gh._FRESHNESS_STRATEGY_DEFAULTS.items()
    )
    assert gh.FRESHNESS_STRATEGIES == {
        "python": "python_ast",
        "power_systems": "python_ast",
        "java": "java_external",
    }


def test_run_wires_verifier_and_routes_freshness_e2e(tmp_path, monkeypatch):
    """THE M-2 acceptance, end to end through run(): the same stale
    iteritems record quarantines under verifier=python_ast_exec and
    flows into the corpus under verifier=sympy_symbolic (passthrough).
    Pre-R-11 the key was dead and BOTH configs quarantined."""
    items = [_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]
    rows = [{"prompt": "implement", "content": STALE_CODE, "tests": []}]

    def run_with(verifier: str) -> Dict[str, Any]:
        sub = tmp_path / f"case-{verifier}"
        sub.mkdir()
        cfg = _base_cfg(sub)
        _patch_run_doubles(monkeypatch, items, rows, verifier)
        cats = {"python": {"search_query": "q", "modality": "code", "verifier": verifier}}
        cfg_path = _write_config(sub, cats, harvester=cfg, name=f"cfg-{verifier}.yaml")
        assert gh.run(["--config", cfg_path]) == 0
        assert gh.FRESHNESS_STRATEGIES["python"] == gh.VERIFIER_STRATEGIES[verifier]
        manifest = json.loads(
            (sub / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
        )
        return manifest["categories"][0]

    strict = run_with("python_ast_exec")
    assert strict["quarantined"] == 1
    assert strict["train_rows"] + strict["eval_rows"] == 0

    passing = run_with("sympy_symbolic")
    assert passing["quarantined"] == 0
    assert passing["train_rows"] + passing["eval_rows"] == 1


def test_run_without_verifier_keys_preserves_default_dispatch(tmp_path, monkeypatch):
    """Parity pin (passes pre- and post-fix): no verifier keys -> the
    import-time defaults keep dispatching — python still quarantines
    stale code through a real run."""
    items = [_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]
    rows = [{"prompt": "implement", "content": STALE_CODE, "tests": []}]
    _patch_run_doubles(monkeypatch, items, rows, "default")
    cfg_path = _write_config(
        tmp_path, {"python": {"search_query": "q", "modality": "code"}}
    )
    assert gh.run(["--config", cfg_path]) == 0
    summary = _run_and_read_summary(tmp_path)
    assert summary["quarantined"] == 1
    assert summary["train_rows"] + summary["eval_rows"] == 0


def test_run_rewire_does_not_inherit_previous_runs_strategy(tmp_path, monkeypatch):
    """Two run() calls in one process: the second config (no verifier)
    must not inherit the first config's override — run() re-wires
    every category from ITS OWN config."""
    items = [_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]
    rows = [{"prompt": "implement", "content": STALE_CODE, "tests": []}]
    _patch_run_doubles(monkeypatch, items, rows, "stale")

    first = tmp_path / "first"
    first.mkdir()
    _patch_run_doubles(monkeypatch, items, rows, "first")
    path_a = _write_config(
        first,
        {"python": {"search_query": "q", "modality": "code", "verifier": "sympy_symbolic"}},
        harvester=_base_cfg(first), name="a.yaml",
    )
    assert gh.run(["--config", path_a]) == 0
    assert gh.FRESHNESS_STRATEGIES["python"] == "passthrough"

    second = tmp_path / "second"
    second.mkdir()
    path_b = _write_config(
        second, {"python": {"search_query": "q", "modality": "code"}},
        harvester=_base_cfg(second), name="b.yaml",
    )
    assert gh.run(["--config", path_b]) == 0
    assert gh.FRESHNESS_STRATEGIES["python"] == "python_ast"


def test_run_with_category_removed_from_config_drops_its_stale_strategy(tmp_path, monkeypatch):
    """F2 at the run() seam — QAQC's exact repro: run 1's config wires
    `physics` (verifier python_ast_exec -> strategy python_ast); run
    2's config has no `physics` category at all. The iter-1 wiring
    loop visited only the current config's categories, so the stale
    'python_ast' entry survived run 2; the reset-first wiring drops
    it, and the verifier-less run 2 leaves the table exactly at its
    import-time contents."""
    items = [_DS("org/a", "sha1", "2026-01-01", card_data=_Card("mit"))]
    rows = [{"prompt": "implement", "content": STALE_CODE, "tests": []}]
    sub = tmp_path / "f2-run"
    sub.mkdir()
    _patch_run_doubles(monkeypatch, items, rows, "f2-run")

    path_a = _write_config(
        sub,
        {"physics": {"search_query": "q", "modality": "science_qa",
                     "verifier": "python_ast_exec"}},
        harvester=_base_cfg(sub), name="with-physics.yaml",
    )
    assert gh.run(["--config", path_a]) == 0
    assert gh.FRESHNESS_STRATEGIES["physics"] == "python_ast"  # run 1 wired it

    path_b = _write_config(
        sub, {"python": {"search_query": "q", "modality": "code"}},
        harvester=_base_cfg(sub), name="without-physics.yaml",
    )
    assert gh.run(["--config", path_b]) == 0
    assert "physics" not in gh.FRESHNESS_STRATEGIES  # run 2 dropped it
    assert gh.FRESHNESS_STRATEGIES == {
        "python": "python_ast",
        "power_systems": "python_ast",
        "java": "java_external",
    }


def test_run_rejects_unknown_verifier_before_any_work(tmp_path, monkeypatch):
    """Unknown verifier value: a LOUD ConfigError (never a silent
    fallback) raised before any Hub client is constructed — and the
    strategy table is left untouched (wiring happens after validation)."""
    calls = {"hfapi": 0}

    def spy_api():
        calls["hfapi"] += 1
        return _API([])

    monkeypatch.setattr(gh, "HfApi", spy_api)
    cfg_path = _write_config(
        tmp_path,
        {"python": {"search_query": "q", "modality": "code", "verifier": "definitely_not_a_verifier"}},
    )
    with pytest.raises(gh.ConfigError, match=r"categories\.python\.verifier.*python_ast_exec"):
        gh.run(["--config", cfg_path])
    assert calls["hfapi"] == 0
    assert gh.FRESHNESS_STRATEGIES == {
        "python": "python_ast",
        "power_systems": "python_ast",
        "java": "java_external",
    }


def test_revise_mode_re_audits_under_config_selected_strategy(tmp_path, monkeypatch):
    """The wiring runs before BOTH loops: --revise re-audits codemod
    candidates through check_freshness, so the config-selected strategy
    governs the revision stage too. The fixture is R-6's
    revised-but-unparseable record (codemod rewrites np.bool -> bool,
    but "x = 1 = 2" never parses): under the default python strategy it
    keeps its queue slot; under a passthrough verifier the same staging
    is reintegrated — the declared no-op applies to revise as well."""
    rows = [{"prompt": "implement", "content": "x = 1 = 2\nv = np.bool", "tests": []}]
    items = [_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]

    def scenario(verifier_for_revise: str) -> Dict[str, Any]:
        sub = tmp_path / f"revise-{verifier_for_revise}"
        sub.mkdir()
        cfg = _base_cfg(sub)
        _patch_run_doubles(monkeypatch, items, rows, "revise")
        harvest_path = _write_config(
            sub,
            {"python": {"search_query": "q", "modality": "code", "verifier": "python_ast_exec"}},
            harvester=cfg, name="harvest.yaml",
        )
        assert gh.run(["--config", harvest_path]) == 0  # quarantined under the AST check
        revise_cfg = {**cfg}
        revise_path = _write_config(
            sub,
            {"python": {"search_query": "q", "modality": "code", "verifier": verifier_for_revise}},
            harvester=revise_cfg, name="revise.yaml",
        )
        assert gh.run(["--config", revise_path, "--revise"]) == 0
        manifest = json.loads(
            (sub / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
        )
        return manifest["categories"][0]

    strict = scenario("python_ast_exec")
    assert strict["revised_records"] == 0
    assert strict["revision_failed"] == 1
    assert strict["quarantine_remaining"] == 1

    passing = scenario("sympy_symbolic")
    assert passing["revised_records"] == 1
    assert passing["revision_failed"] == 0
    assert passing["quarantine_remaining"] == 0


# ================================================ validator: full schema


def test_seq_len_and_verifier_are_optional_with_defaults(tmp_path):
    """Recorded decision: OPTIONAL WITH DOCUMENTED DEFAULTS — a config
    carrying NEITHER key stays valid; the keyless defaults are the
    pre-R-11 budget (DEFAULT_SEQ_LEN -> 1200) and the default strategy
    table, so parity holds for KEYLESS configs only — the shipped
    yaml's seq_len: 256 -> 1024 budget is the disclosed tightening,
    pinned by the disclosure tests above."""
    cfg = {"harvester": _base_cfg(tmp_path), "categories": _cats()}
    assert gh.validate_config(cfg) is cfg


@pytest.mark.parametrize("bad", [True, "256", 25.5, 0, -3, None])
def test_seq_len_wrong_values_are_loud(tmp_path, bad):
    with pytest.raises(gh.ConfigError, match=r"categories\.python\.seq_len"):
        gh.validate_config(
            {"harvester": _base_cfg(tmp_path), "categories": _cats(seq_len=bad)}
        )


@pytest.mark.parametrize(
    "bad",
    ["definitely_not", "", "  ", 42, None, "PYTHON_AST_EXEC",
     # internal strategy names are NOT config spellings:
     "python_ast", "java_external", "passthrough"],
)
def test_verifier_unknown_values_are_loud_listing_accepted(tmp_path, bad):
    with pytest.raises(gh.ConfigError, match=r"categories\.python\.verifier") as excinfo:
        gh.validate_config(
            {"harvester": _base_cfg(tmp_path), "categories": _cats(verifier=bad)}
        )
    msg = str(excinfo.value)
    for accepted in ("python_ast_exec", "java_static", "sympy_symbolic", "factual_qa"):
        assert accepted in msg


@pytest.mark.parametrize(
    "good", ["python_ast_exec", "java_static", "sympy_symbolic", "factual_qa"]
)
def test_verifier_known_values_pass(tmp_path, good):
    cfg = {"harvester": _base_cfg(tmp_path), "categories": _cats(verifier=good)}
    assert gh.validate_config(cfg) is cfg


def test_unknown_category_key_rejected(tmp_path):
    """The M-2 recurrence guard: a typo'd key fails loudly naming the
    key, the category, and the allowed set (pre-R-11 it sat inert)."""
    # iter-2 format note: unknown keys are listed in repr form (the F1
    # fix stringifies keys so a YAML-1.1 non-string key cannot crash
    # the message builder), so the string key appears quoted.
    with pytest.raises(gh.ConfigError, match=r"unknown 'categories\.python' key\(s\): 'seq_lent'"):
        gh.validate_config(
            {
                "harvester": _base_cfg(tmp_path),
                "categories": {"python": {"search_query": "q", "modality": "code",
                                          "seq_lent": 512}},
            }
        )


def test_unknown_harvester_key_rejected(tmp_path):
    base = _base_cfg(tmp_path)
    base["topk"] = 5  # typo of top_k
    # iter-2 format note: keys are listed in repr form (F1 fix).
    with pytest.raises(gh.ConfigError, match="unknown 'harvester' key\\(s\\): 'topk'") as excinfo:
        gh.validate_config({"harvester": base, "categories": _cats()})
    assert "top_k" in str(excinfo.value)  # allowed set listed


def test_unknown_top_level_key_rejected(tmp_path):
    # iter-2 format note: keys are listed in repr form (F1 fix).
    with pytest.raises(gh.ConfigError, match="unknown top-level key\\(s\\): 'notes'"):
        gh.validate_config(
            {"harvester": _base_cfg(tmp_path), "categories": _cats(), "notes": "hi"}
        )


def test_unknown_local_llm_key_rejected(tmp_path):
    base = _base_cfg(tmp_path)
    base["local_llm"] = {**base["local_llm"], "modell": "typo"}
    # iter-2 format note: keys are listed in repr form (F1 fix).
    with pytest.raises(gh.ConfigError, match="unknown 'harvester.local_llm' key\\(s\\): 'modell'"):
        gh.validate_config({"harvester": base, "categories": _cats()})


# ---- iter-2 (F1): non-string keys must produce the promised
# ConfigError, never a raw TypeError. PyYAML (YAML 1.1) turns plain
# operator typos into non-string mapping keys — `no:` -> False, `1:`
# -> 1, `~:` -> None — so this is the REACHABLE error path, not an
# exotic one; the iter-1 message join crashed on the raw keys at all
# four validator levels and the TypeError escaped run() uncaught.
# pytest.raises(gh.ConfigError) fails these tests if any TypeError
# leaks instead, and each message must still name the key (repr'd)
# and the allowed set.

_NON_STRING_KEYS = [42, False, None]


@pytest.mark.parametrize("key", _NON_STRING_KEYS)
def test_non_string_top_level_key_is_a_config_error_not_a_crash(tmp_path, key):
    cfg = {"harvester": _base_cfg(tmp_path), "categories": _cats(), key: "typo"}
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config(cfg)
    msg = str(excinfo.value)
    assert f"unknown top-level key(s): {key!r}" in msg
    assert "allowed: categories, harvester" in msg


@pytest.mark.parametrize("key", _NON_STRING_KEYS)
def test_non_string_harvester_key_is_a_config_error_not_a_crash(tmp_path, key):
    base = _base_cfg(tmp_path)
    base[key] = "typo"
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({"harvester": base, "categories": _cats()})
    msg = str(excinfo.value)
    assert f"unknown 'harvester' key(s): {key!r}" in msg
    assert "top_k" in msg  # the allowed set is still named
    # A2 (R-15): the full "(allowed: ...)" set is asserted verbatim.
    assert f"(allowed: {', '.join(sorted(gh.CONFIG_HARVESTER_KEYS))})" in msg


@pytest.mark.parametrize("key", _NON_STRING_KEYS)
def test_non_string_local_llm_key_is_a_config_error_not_a_crash(tmp_path, key):
    base = _base_cfg(tmp_path)
    base["local_llm"] = {**base["local_llm"], key: "typo"}
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({"harvester": base, "categories": _cats()})
    assert f"unknown 'harvester.local_llm' key(s): {key!r}" in str(excinfo.value)
    # A2 (R-15): the full "(allowed: ...)" set is asserted verbatim.
    assert (
        f"(allowed: {', '.join(sorted(gh.CONFIG_LOCAL_LLM_KEYS))})"
        in str(excinfo.value)
    )


@pytest.mark.parametrize("key", _NON_STRING_KEYS)
def test_non_string_category_key_is_a_config_error_not_a_crash(tmp_path, key):
    cats = {"python": {"search_query": "q", "modality": "code", key: "typo"}}
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({"harvester": _base_cfg(tmp_path), "categories": cats})
    assert f"unknown 'categories.python' key(s): {key!r}" in str(excinfo.value)
    # A2 (R-15): the full "(allowed: ...)" set is asserted verbatim.
    assert (
        f"(allowed: {', '.join(sorted(gh.CONFIG_CATEGORY_KEYS))})"
        in str(excinfo.value)
    )


def test_run_with_a_non_string_key_raises_config_error_not_a_crash(tmp_path, monkeypatch):
    """F1, the run()-level escape QAQC reproduced: PyYAML parses a
    top-level `no:` as a YAML-1.1 bool key, so a plain typo in a real
    config FILE reaches run(); the failure must be run()'s documented
    ConfigError (validate_config raises before any Hub/DB work),
    never a raw TypeError escaping the process entry point. Doubles
    are patched so a validator that wrongly TOLERATES the key (the
    pre-R-11 behaviour) completes the run hermetically and fails this
    test as DID NOT RAISE instead of touching the network."""
    cfg = {"harvester": _base_cfg(tmp_path), "categories": _cats()}
    path = tmp_path / "cfg.yaml"
    # `no:` is a plain YAML-1.1 bool key (False), not the string "no".
    path.write_text("no: oops\n" + gh.yaml.safe_dump(cfg), encoding="utf-8")
    # reachability is real, not theoretical:
    parsed = gh.yaml.safe_load(path.read_text(encoding="utf-8"))
    assert False in parsed and parsed[False] == "oops"
    _patch_run_doubles(monkeypatch, [], [], "f1-escape")
    with pytest.raises(gh.ConfigError, match="unknown top-level key\\(s\\): False"):
        gh.run(["--config", str(path)])


def test_license_policy_missing_is_valid_default_both(tmp_path):
    """The carried R-9 asymmetry, unified by R-11 as DEFAULT-BOTH: a
    MISSING license_missing_policy (previously a required-key error) is
    now valid — harvest_category falls back to the module default."""
    base = _base_cfg(tmp_path)
    del base["license_missing_policy"]
    cfg = gh.validate_config({"harvester": base, "categories": _cats()})
    assert gh.DEFAULT_LICENSE_MISSING_POLICY == "allow"
    assert "license_missing_policy" not in cfg["harvester"]


def test_license_policy_invalid_value_still_loud(tmp_path):
    base = _base_cfg(tmp_path)
    base["license_missing_policy"] = "sometimes"
    with pytest.raises(gh.ConfigError, match=r"license_missing_policy.*allow.*block"):
        gh.validate_config({"harvester": base, "categories": _cats()})


def test_config_error_lines_bound_untrusted_values(tmp_path):
    """M-6 discipline: a huge yaml value cannot balloon the message."""
    cats = {"python": {"search_query": "q", "modality": "code", "seq_len": "x" * 10000}}
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({"harvester": _base_cfg(tmp_path), "categories": cats})
    msg = str(excinfo.value)
    assert len(msg) < 2000
    assert "truncated" in msg
    assert "categories.python.seq_len" in msg


def test_config_error_list_is_capped_with_suppression_count(tmp_path):
    """A pathological many-violation config: the first
    _CONFIG_ERROR_MAX_ITEMS violations are reported, the rest counted."""
    cats = {
        f"cat{i}": {"search_query": "q", "modality": "code", "verifier": f"bogus{i}"}
        for i in range(80)
    }
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({"harvester": _base_cfg(tmp_path), "categories": cats})
    msg = str(excinfo.value)
    assert len(msg) < 12000
    assert "more violations suppressed" in msg
    assert "categories.cat0.verifier" in msg  # first violations reported exactly


def test_shipped_categories_yaml_still_validates(tmp_path):
    """Canary: the repo's own categories.yaml passes the full schema."""
    cfg = _shipped_cfg()
    assert gh.validate_config(cfg) is cfg


# ============================================ grep acceptance (permanent)


# ---- R-15 (carried G3): the live-read half of the grep acceptance is
# AST-based, not a raw substring scan. A registry key mentioned only in
# a COMMENT or a DOCSTRING could satisfy the old `pattern in source`
# check while the harvesting code never reads it — exactly the silent
# dead-key lie M-2 was. The scan below parses the module AST and counts
# only constant-string KEY reads (container["key"] subscripts and
# container.get("key") calls); reads made inside validate_config (or
# its nested helpers) do NOT count — the claim under test is that the
# HARVEST/RUN code reads the key, not that the validator references it.

def _live_key_reads_outside_validator(module_source: str) -> set:
    """(container_name, key) pairs for constant-string KEY reads in the
    parsed module AST, excluding every read made inside validate_config.
    Comments and docstrings never enter the AST, so a mention there is
    invisible to this scan by construction."""
    tree = ast.parse(module_source)
    reads: set = set()

    class _Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self._validator_depth = 0

        @staticmethod
        def _receiver(node: ast.AST) -> object:
            if isinstance(node, ast.Name):
                return node.id
            if isinstance(node, ast.Attribute):
                return node.attr
            return None

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            if node.name == "validate_config":
                self._validator_depth += 1
            self.generic_visit(node)
            if node.name == "validate_config":
                self._validator_depth -= 1

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Subscript(self, node: ast.Subscript) -> None:
            if self._validator_depth == 0:
                sl = node.slice
                if isinstance(sl, ast.Constant) and isinstance(sl.value, str):
                    recv = self._receiver(node.value)
                    if recv is not None:
                        reads.add((recv, sl.value))
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            if self._validator_depth == 0:
                func = node.func
                if (
                    isinstance(func, ast.Attribute)
                    and func.attr == "get"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                ):
                    recv = self._receiver(func.value)
                    if recv is not None:
                        reads.add((recv, node.args[0].value))
            self.generic_visit(node)

    _Visitor().visit(tree)
    return reads


_LIVE_READS = _live_key_reads_outside_validator(_MODULE_SOURCE)


def test_g3_ast_scan_ignores_comments_docstrings_and_validator_reads():
    """Scan self-test (G3's replacement is discriminating): a key
    mentioned only in a comment, only in a docstring, or only inside
    validate_config does NOT count as a live read; a real subscript or
    .get read outside the validator does."""
    probe_src = (
        "# cat_cfg['search_query'] appears in a comment only\n"
        '"""docstring mentioning top_k and output_dir"""\n'
        "def validate_config(cfg):\n"
        "    return cfg['state_db']\n"
        "def run(cfg):\n"
        "    return cfg['top_k'], cfg.get('output_dir')\n"
    )
    reads = _live_key_reads_outside_validator(probe_src)
    assert ("cfg", "top_k") in reads            # subscript read: live
    assert ("cfg", "output_dir") in reads        # .get read: live
    assert ("cfg", "search_query") not in reads   # comment-only mention
    assert ("cfg", "state_db") not in reads      # validate_config-only read
    # sanity: every excluded anchor IS present in the raw text, so the
    # exclusions come from the AST context, not from missing mentions.
    for anchor in ("search_query", "state_db"):
        assert f"'{anchor}'" in probe_src


def test_shipped_yaml_every_key_is_read_by_code():
    """The task's acceptance criterion as a permanent pin: every key in
    the shipped categories.yaml is a key the code reads (walked against
    the CONFIG_* registries — the machine-readable read-set)."""
    cfg = _shipped_cfg()
    unknown_top = set(cfg) - set(gh.CONFIG_TOP_LEVEL_KEYS)
    assert not unknown_top, f"dead top-level key(s): {sorted(unknown_top, key=repr)}"
    harvester = cfg["harvester"]
    unknown_h = set(harvester) - set(gh.CONFIG_HARVESTER_KEYS)
    assert not unknown_h, f"dead harvester key(s): {sorted(unknown_h, key=repr)}"
    unknown_llm = set(harvester["local_llm"]) - set(gh.CONFIG_LOCAL_LLM_KEYS)
    assert not unknown_llm, f"dead local_llm key(s): {sorted(unknown_llm, key=repr)}"
    for cat, entry in cfg["categories"].items():
        unknown = set(entry) - set(gh.CONFIG_CATEGORY_KEYS)
        assert not unknown, (
            f"dead key(s) {sorted(unknown, key=repr)} in category '{cat}' — "
            "R-11 grep acceptance: every key must be read by code or removed"
        )
        # values are schema-valid too (seq_len int, verifier known)
        assert isinstance(entry["seq_len"], int) and entry["seq_len"] >= 1
        assert entry["verifier"] in gh.VERIFIER_STRATEGIES


def test_shipped_yaml_uses_every_registry_key():
    """Reverse direction: the read-key registries have no dead entries —
    every key the code documents as read is exercised by the shipped
    config (a registry key without a yaml counterpart is registry rot)."""
    cfg = _shipped_cfg()
    assert set(cfg) == set(gh.CONFIG_TOP_LEVEL_KEYS)
    assert set(cfg["harvester"]) == set(gh.CONFIG_HARVESTER_KEYS)
    assert set(cfg["harvester"]["local_llm"]) == set(gh.CONFIG_LOCAL_LLM_KEYS)
    for entry in cfg["categories"].values():
        assert set(entry) == set(gh.CONFIG_CATEGORY_KEYS)


@pytest.mark.parametrize("key", _registry_keys("CONFIG_CATEGORY_KEYS"))
def test_each_category_key_has_a_live_read_in_code(key):
    """The grep half, G3-hardened (R-15): the READ exists as a real
    constant-key subscript/.get OUTSIDE validate_config in the parsed
    module AST — a comment or docstring mention cannot satisfy it, and
    a key only the validator references does not count."""
    assert isinstance(key, str), "R-11 registry CONFIG_CATEGORY_KEYS missing"
    assert ("cat_cfg", key) in _LIVE_READS, key


@pytest.mark.parametrize("key", _registry_keys("CONFIG_HARVESTER_KEYS"))
def test_each_harvester_key_has_a_live_read_in_code(key):
    assert isinstance(key, str), "R-11 registry CONFIG_HARVESTER_KEYS missing"
    assert ("global_cfg", key) in _LIVE_READS, key


@pytest.mark.parametrize("key", _registry_keys("CONFIG_LOCAL_LLM_KEYS"))
def test_each_local_llm_key_has_a_live_read_in_code(key):
    assert isinstance(key, str), "R-11 registry CONFIG_LOCAL_LLM_KEYS missing"
    assert ("llm_cfg", key) in _LIVE_READS, key


@pytest.mark.parametrize("key", _registry_keys("CONFIG_TOP_LEVEL_KEYS"))
def test_each_top_level_key_has_a_live_read_in_code(key):
    assert isinstance(key, str), "R-11 registry CONFIG_TOP_LEVEL_KEYS missing"
    assert ("cfg", key) in _LIVE_READS, key


# ================================================ license reconciliation


def test_shipped_license_values_mirror_module_defaults():
    """Reconciliation pin (r8's mirror pin, restated for the R-11
    suite): the shipped yaml's license_allowlist/license_missing_policy
    are exactly the module defaults — the module constants are the
    single default source; the yaml is a mirror, not a second list."""
    cfg = _shipped_cfg()
    assert cfg["harvester"]["license_allowlist"] == list(gh.DEFAULT_LICENSE_ALLOWLIST)
    assert cfg["harvester"]["license_missing_policy"] == gh.DEFAULT_LICENSE_MISSING_POLICY


def test_config_wins_when_present_module_default_otherwise():
    assert gh._license_allowlist_from_config(["mit"]) == ["mit"]
    assert gh._license_allowlist_from_config(None) == list(gh.DEFAULT_LICENSE_ALLOWLIST)


# ============================== carried R-7 ruling: symbol-list identity


def test_auditor_still_receives_deprecated_symbols_by_identity(monkeypatch):
    """Carried R-7 audit ruling, recorded by R-11: the per-call
    set(DEPRECATED_SYMBOLS) copy is EXPLICITLY REJECTED — the frozenset
    passes by identity so a mutating external auditor fails loudly;
    the R-11 wiring changes nothing about that contract."""
    captured: Dict[str, Any] = {}

    def stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        captured["symbols"] = deprecated_symbols
        return ("FRESH", [])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_python_record", stub, raising=False)
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code", "verifier": "python_ast_exec"}}
    )
    fresh, reasons = gh.check_freshness({"full_code": "x = 1\n"}, "python")
    assert (fresh, reasons) == (True, [])
    assert captured["symbols"] is gh.DEPRECATED_SYMBOLS
