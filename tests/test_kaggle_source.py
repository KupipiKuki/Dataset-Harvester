"""KAGGLE-1 regression tests — dataset-source provider boundary.

Covers the handoff acceptance criteria that introduce the seam:

A3  ``qualified_dataset_key``: HF ids pass through UNCHANGED (the
    data-integrity invariant of handoff §3.3 — every existing state row,
    ledger entry, staging stem and provenance sidecar keys the raw HF id);
    any other provider gets the deterministic ``<provider>:<id>`` form; the
    mapping is deterministic and injective for reasonable ids.

A4  No Kaggle dependency: the module imports and the whole provider
    machinery (construction + a full default-source harvest) works with
    every ``kaggle*`` import hard-blocked by a sys.meta_path finder, plus
    a subprocess proof that the module imports with kaggle imports raising.
    (KAGGLE-2 supersedes A4's absolute reading: the module now carries the
    OPTIONAL, guarded, lazy kagglehub import — ``test_module_has_no_
    kaggle_import_text`` below pins the superseding contract: every
    kaggle* import is function-level inside the guarded helper, never at
    module scope.)

A2/A1 wiring: a HF fixture run through ``harvest_category`` with the
default (built-from-arguments) source routes discovery, the preview open,
the bulk open and the license read through the source by delegation to the
existing module helpers (spied via the module globals), and produces the
same raw-id-keyed outputs as before the boundary existed. An explicit
``source=`` behaves equivalently, and a custom (non-HF) source replaces all
three responsibilities wholesale.

No network: every Hub seam is an injected double or a monkeypatched module
global; ``ask_gemma_schema_map`` is stubbed.
"""

import json
import os
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import (
    HarvesterStateDB,
    HuggingFaceSource,
    qualified_dataset_key,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------
# Shared fixture machinery (mirrors the test_remediation_r2 harness shape).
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


@dataclass
class _DS:
    """Minimal ds_info-like discovery object (id/sha/last_modified/gated)."""

    id: str
    sha: Optional[str]
    last_modified: str
    gated: bool = False


class _API:
    """Hub api double: answers only the "downloads" rank source."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None):
        return self.items if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {
            "model": "gemma3:12b",
            "base_url": "http://127.0.0.1:9/v1",
            "api_key": "local",
        },
    }


def _rows(*codes: str) -> List[Dict[str, Any]]:
    return [{"prompt": f"implement {i}", "solution": code} for i, code in enumerate(codes)]


def _harvest(
    tmp_path: Path,
    tag: str,
    items: List[_DS],
    streams: Dict[str, List[Dict[str, Any]]],
    category: str = "python",
    **harvest_kwargs: Any,
) -> tuple:
    """One offline harvest_category run over a {ds_id: rows} catalog."""
    db = HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))
    cfg = _cfg(tmp_path, tag)

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    monkeypatch = harvest_kwargs.pop("monkeypatch")
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    summary = gh.harvest_category(
        category,
        {"search_query": "q", "modality": "code"},
        cfg,
        _API(items),
        db,
        dataset_loader=loader,
        **harvest_kwargs,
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


class _KaggleBlockFinder:
    """sys.meta_path finder that makes every kaggle* import raise ImportError."""

    def find_spec(self, fullname, path=None, target=None):
        top = fullname.split(".")[0]
        if top in ("kaggle", "kagglehub") or top.startswith("kaggle"):
            raise ImportError(f"kaggle import blocked for KAGGLE-1 test: {fullname}")
        return None


@pytest.fixture()
def blocked_kaggle(monkeypatch):
    """Hard-block every kaggle* import for the duration of a test."""
    monkeypatch.setattr(sys, "meta_path", [_KaggleBlockFinder(), *sys.meta_path])
    monkeypatch.delitem(sys.modules, "kaggle", raising=False)
    monkeypatch.delitem(sys.modules, "kagglehub", raising=False)


# --------------------------------------------------------------------------
# A3 — qualified_dataset_key
# --------------------------------------------------------------------------


def test_qualified_key_hf_passthrough_unchanged():
    """The integrity invariant: HF ids are returned byte-identically."""
    assert qualified_dataset_key("huggingface", "microsoft/wiki_text") == (
        "microsoft/wiki_text"
    )
    assert qualified_dataset_key("huggingface", "squad") == "squad"


def test_qualified_key_hf_passthrough_is_unconditional():
    # The invariant is raw passthrough, never sanitizing/rewriting: even a
    # literal containing ':' would ride through unchanged for HF (the Hub
    # cannot mint such ids, and the helper must not "help" rewrite them).
    assert qualified_dataset_key("huggingface", "weird:literal") == "weird:literal"


def test_qualified_key_namespaced_for_non_hf_provider():
    key = qualified_dataset_key("kaggle", "owner/dataset")
    assert key == "kaggle:owner/dataset"
    assert key != "owner/dataset"
    assert key.startswith("kaggle:")
    # A second non-HF provider namespaces under its own id.
    assert qualified_dataset_key("openml", "1") == "openml:1"


def test_qualified_key_deterministic():
    pairs = [
        ("huggingface", "org/ds"),
        ("huggingface", "squad"),
        ("kaggle", "owner/ds"),
        ("openml", "43551"),
    ]
    for provider, ds_id in pairs:
        assert qualified_dataset_key(provider, ds_id) == qualified_dataset_key(
            provider, ds_id
        )


def test_qualified_key_injective_for_reasonable_ids():
    pairs = [
        ("huggingface", "org/a"),
        ("huggingface", "org/b"),
        ("huggingface", "kaggle-b"),  # resembles a namespace; ':' cannot occur in HF ids
        ("kaggle", "org/a"),
        ("kaggle", "b"),
        ("openml", "1"),
        ("zenodo", "rec-1"),
    ]
    keys = [qualified_dataset_key(p, d) for p, d in pairs]
    assert len(set(keys)) == len(keys)
    # And no non-HF key can ever equal a raw HF id: it always carries the
    # "<provider>:" prefix.
    for provider in ("kaggle", "openml", "zenodo"):
        key = qualified_dataset_key(provider, "org/a")
        assert key != "org/a"
        assert key.startswith(provider + ":")


def test_qualified_key_known_theoretical_collision_is_out_of_scope():
    # Documented, not fixed: the handoff's proposed scheme is HF passthrough
    # plus "<provider>:<id>" for others. A hypothetical HF id containing ':'
    # (impossible under Hub naming rules) would collide with a foreign id,
    # and a future provider whose ids contain ':' would need an escaping
    # revision of this helper. Recorded as a risk for the auditor, not
    # pre-built here (handoff §3.4: implement to spec, record concerns).
    assert qualified_dataset_key("huggingface", "kaggle:b") == "kaggle:b"
    assert qualified_dataset_key("kaggle", "b") == "kaggle:b"


# --------------------------------------------------------------------------
# A1/A4 — HuggingFaceSource: delegation, call-time resolution, provider id
# --------------------------------------------------------------------------


def test_huggingface_source_provider_id_and_defaults():
    src = HuggingFaceSource()
    assert src.provider == "huggingface"
    assert src.provider == gh.HF_PROVIDER
    # Defaults are None; the module globals are consulted at call time.
    assert src.api is None and src.loader is None


def test_source_delegates_discovery_to_module_global_at_call_time(monkeypatch):
    """Resolution is at CALL time: patch gh.fetch_top_datasets AFTER the
    source exists and the delegation still picks it up."""

    calls = []

    def fake_fetch(api, search_query, top_k, errors_out=None, workers=None):
        calls.append(("fetch", api, search_query, top_k, errors_out, workers))
        return [("downloads", _DS("org/x", "sha1", "2026-01-01"))]

    api = object()
    src = HuggingFaceSource(api=api)
    monkeypatch.setattr(gh, "fetch_top_datasets", fake_fetch)

    errors: Dict[str, str] = {}
    out = src.discover("query", 7, errors_out=errors, workers=3)

    assert calls == [("fetch", api, "query", 7, errors, 3)]
    assert [info.id for _, info in out] == ["org/x"]


def test_source_open_stream_delegates_and_falls_back_to_module_default(monkeypatch):
    """loader=None falls back to the hf_load module global — resolved at
    call time (patched after construction), and the _open_dataset_stream
    delegation receives the exact call shape the loop uses today."""

    calls = []

    def fake_open(loader, ds_id, split="train", config=None, revision=None,
                  pin_report=None):
        calls.append((loader, ds_id, split, config, revision, pin_report))
        if pin_report is not None:
            pin_report["pinned"] = revision is not None
        return iter(()), split, config

    sentinel_loader = object()
    monkeypatch.setattr(gh, "hf_load_dataset", sentinel_loader)
    monkeypatch.setattr(gh, "_open_dataset_stream", fake_open)

    src = HuggingFaceSource()  # built BEFORE hf_load_dataset was patched
    report: Dict[str, Any] = {}
    stream, split, config = src.open_stream(
        "org/ds", split="tr", config="cfg", revision="rev", pin_report=report
    )

    assert calls == [(sentinel_loader, "org/ds", "tr", "cfg", "rev", report)]
    assert (split, config) == ("tr", "cfg")
    assert report["pinned"] is True


def test_source_extract_license_delegates(monkeypatch):
    seen = []
    monkeypatch.setattr(gh, "_extract_dataset_license", lambda info: seen.append(info) or "mit")
    assert HuggingFaceSource().extract_license("DS_INFO") == "mit"
    assert seen == ["DS_INFO"]


def test_harvest_plan_item_carries_provider_default_and_kwarg():
    item = gh._HarvestPlanItem("org/ds", "downloads", "sha", "2026-01-01")
    assert item.provider == "huggingface"
    item2 = gh._HarvestPlanItem("o/d", "likes", None, "", provider="kaggle")
    assert item2.provider == "kaggle"


def test_plan_items_record_source_provider_during_harvest(tmp_path, monkeypatch):
    """The plan-build site sets provider from source.provider — observed via
    a recording subclass installed on the module global."""
    real_cls = gh._HarvestPlanItem
    seen: List[str] = []

    class Spy(real_cls):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            seen.append(kwargs.get("provider"))
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(gh, "_HarvestPlanItem", Spy)
    ds = "org/spy-ds"
    _harvest(
        tmp_path,
        "planprovider",
        [_DS(ds, "sha1", "2026-01-01")],
        {ds: _rows(CODE_A)},
        monkeypatch=monkeypatch,
    )
    assert seen and all(p == "huggingface" for p in seen), seen


def test_plan_items_record_custom_source_provider_during_harvest(
    tmp_path, monkeypatch
):
    """Negative pin for the plan-build site (gh:6432): with a CUSTOM
    (non-HF) source whose provider is "kaggle", every plan item captured
    during the harvest must carry that provider — hard-coding
    ``provider='huggingface'`` there must fail this test (auditor M6).
    """
    seen: List[str] = []
    real_cls = gh._HarvestPlanItem

    class Spy(real_cls):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            seen.append(kwargs.get("provider"))
            super().__init__(*args, **kwargs)

    class _CustomSource:
        provider = "kaggle"

        def discover(self, search_query, top_k, errors_out=None, workers=None):
            return [("downloads", _DS(ds, "ksha1", "2026-02-02"))]

        def open_stream(self, ds_id, split="train", config=None,
                        revision=None, pin_report=None):
            if pin_report is not None:
                pin_report["pinned"] = revision is not None
            return iter(_rows(CODE_A)), split, config

        def extract_license(self, ds_info):
            return "mit"

    monkeypatch.setattr(gh, "_HarvestPlanItem", Spy)

    ds = "kaggle-local/points"
    # api sentinel: discovery must come from the custom source; an empty
    # catalog means a wrongly-routed HF discovery path would find nothing.
    summary, db, out_dir = _harvest(
        tmp_path,
        "customprovider",
        [],
        {},
        monkeypatch=monkeypatch,
        source=_CustomSource(),
    )

    assert summary["datasets_harvested"] == 1
    assert seen, "no plan item was captured during the harvest"
    assert all(p == "kaggle" for p in seen), seen
    assert "huggingface" not in seen, seen


# --------------------------------------------------------------------------
# A2: HF fixture run unchanged — raw ids end-to-end, seam delegation only
# --------------------------------------------------------------------------


def test_hf_fixture_run_raw_ids_and_delegation(tmp_path, monkeypatch):
    """A default-source (source=None) HF run: discovery, preview open, bulk
    open and license read all flow through the source (delegating to the
    module helpers — spied), and every identity artifact stays keyed by the
    RAW HF id: state row, staging stem, provenance sidecar, record field."""
    ds_id = "fixture-org/fixture_ds"
    ds_sha = "sha1"
    fetch_calls: List[Any] = []
    open_calls: List[Any] = []
    license_calls: List[Any] = []

    real_fetch, real_open, real_license = (
        gh.fetch_top_datasets,
        gh._open_dataset_stream,
        gh._extract_dataset_license,
    )

    def spy_fetch(*args: Any, **kwargs: Any) -> List[Any]:
        fetch_calls.append(1)
        return real_fetch(*args, **kwargs)

    def spy_open(*args: Any, **kwargs: Any):
        open_calls.append(1)
        return real_open(*args, **kwargs)

    def spy_license(*args: Any) -> Optional[str]:
        license_calls.append(1)
        return real_license(*args)

    monkeypatch.setattr(gh, "fetch_top_datasets", spy_fetch)
    monkeypatch.setattr(gh, "_open_dataset_stream", spy_open)
    monkeypatch.setattr(gh, "_extract_dataset_license", spy_license)

    summary, db, out_dir = _harvest(
        tmp_path,
        "hfrun",
        [_DS(ds_id, ds_sha, "2026-01-01")],
        {ds_id: _rows(CODE_A, CODE_B)},
        monkeypatch=monkeypatch,
    )

    # All three responsibilities were exercised through the seam
    # (preview + bulk = 2 open calls).
    assert len(fetch_calls) == 1
    assert len(open_calls) == 2
    assert len(license_calls) == 1
    assert summary["datasets_harvested"] == 1
    assert summary["datasets_checked"] == 1

    # ---- the raw-id integrity invariant, through every artifact ----
    assert qualified_dataset_key("huggingface", ds_id) == ds_id
    assert qualified_dataset_key("huggingface", ds_id) == qualified_dataset_key(
        gh.HF_PROVIDER, ds_id
    )
    row = db.dataset_row(ds_id, "python")
    assert row is not None and row["status"] == "HARVESTED"
    assert db.dataset_row(f"huggingface:{ds_id}", "python") is None

    staging_file = gh._corpus_staging_path(out_dir, ds_id, ds_sha)
    assert staging_file.exists()
    sidecar = gh._provenance_path(out_dir, ds_id, ds_sha)
    assert sidecar.exists()
    staged = [json.loads(l) for l in staging_file.read_text(encoding="utf-8").splitlines() if l]
    assert staged and all(rec["source_dataset"] == ds_id for rec in staged)

    # No namespaced stem leaked into any output artifact name.
    assert not any("huggingface:" in p.name for p in out_dir.rglob("*"))


def test_explicit_huggingface_source_matches_default_run(tmp_path, monkeypatch):
    """Passing an explicit HuggingFaceSource built from the same api/loader
    behaves like the default (source=None) path."""
    ds = "org/explicit-ds"
    items = [_DS(ds, "s1", "2026-01-01")]
    streams = {ds: _rows(CODE_A)}

    def loader(ds_id: str, split: str = "train", streaming: bool = True):
        return iter(list(streams[ds_id]))

    api = _API(items)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(QA_MAP))
    cfg = _cfg(tmp_path, "explicit")
    db = HarvesterStateDB(str(tmp_path / "state-explicit.db"))
    summary = gh.harvest_category(
        "python",
        {"search_query": "q", "modality": "code"},
        cfg,
        api,
        db,
        dataset_loader=loader,
        source=HuggingFaceSource(api=api, loader=loader),
    )
    assert summary["datasets_harvested"] == 1
    assert db.dataset_row(ds, "python")["status"] == "HARVESTED"


def test_custom_source_replaces_all_three_responsibilities(tmp_path, monkeypatch):
    """A non-HF DatasetSource drives the whole loop: discovery, stream opens
    and license come from the injected object (never from the HF seams),
    while the corpus identity keys stay the raw ds id (no DB change in this
    task)."""
    seen = {"discover": 0, "open": [], "license": 0}
    ds = "kaggle-local/points"

    @dataclass
    class _Info:
        id: str
        sha: Optional[str]
        last_modified: str
        gated: bool = False

    class _CustomSource:
        provider = "kaggle"

        def discover(self, search_query, top_k, errors_out=None, workers=None):
            seen["discover"] += 1
            return [("downloads", _Info(ds, "ksha", "2026-02-02"))]

        def open_stream(self, ds_id, split="train", config=None, revision=None,
                        pin_report=None):
            seen["open"].append(ds_id)
            if pin_report is not None:
                pin_report["pinned"] = revision is not None
            return iter(_rows(CODE_A)), split, config

        def extract_license(self, ds_info):
            seen["license"] += 1
            return "mit"

    # api sentinel: if the pipeline wrongly touched the HF discovery path,
    # fetch_top_datasets would explode on this object and the category
    # would abort — the assertions below would never pass.
    summary, db, out_dir = _harvest(
        tmp_path,
        "custom",
        [],
        {},
        monkeypatch=monkeypatch,
        source=_CustomSource(),
    )

    assert seen["discover"] == 1
    assert sorted(seen["open"]) == [ds, ds]  # preview + bulk
    assert seen["license"] == 1
    assert summary["datasets_harvested"] == 1
    assert db.dataset_row(ds, "python")["status"] == "HARVESTED"
    assert gh._corpus_staging_path(out_dir, ds, "ksha").exists()


# --------------------------------------------------------------------------
# A4 — no kaggle dependency, import-time and in-process
# ---------------------------------------------------------------------------


def test_module_has_no_kaggle_import_text():
    """KAGGLE-2 contract (supersedes the KAGGLE-1 substring ban): the
    module now CARRIES an optional, GUARDED, lazy kagglehub import
    (handoff §1: `try: import kagglehub except ImportError`), so a raw
    substring ban is impossible by construction. The superseding check is
    AST-based and strictly stronger on the real risk — an import the
    module cannot survive when kagglehub/kaggle are absent:

    - NO kaggle* import statement at module top level (walked from the
      AST, so a comment/docstring mention is irrelevant and a smuggled
      top-level import fails loudly);
    - EVERY kaggle* import anywhere in the module must sit INSIDE a
      function def (the lazy guard), never at module/branch scope;
    - the guarded helper `_kagglehub_module` must EXIST and must contain
      the kagglehub import itself — the absent-dependency path may not
      silently decay into "always None" (the guarded import is the only
      thing that ever resolves the real client);
    - no module-level name starts with "kaggle" (the HF/Kaggle provider
      machinery stays uppercase-prefixed; KAGGLE-1 invariant retained).
    """
    import ast

    source = (REPO_ROOT / "gemma_dataset_harvester.py").read_text(encoding="utf-8")
    tree = ast.parse(source, filename="gemma_dataset_harvester.py")

    parents: dict = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    def _enclosing_function(node):
        while node is not None:
            node = parents.get(node)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return node
        return None

    offenders = []
    guarded_helper_imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        for name in names:
            top = name.split(".")[0]
            if not top.startswith("kaggle"):
                continue
            owner = _enclosing_function(node)
            if owner is None:
                offenders.append(f"line {node.lineno}: kaggle import outside any function: {name}")
            elif owner.name == "_kagglehub_module":
                guarded_helper_imports.append((owner.name, name, node.lineno))
            else:
                offenders.append(
                    f"line {node.lineno}: kaggle import inside unexpected function"
                    f" {owner.name!r}: {name}"
                )

    assert not offenders, f"unguarded kaggle import(s): {offenders}"
    # The guarded lazy import must exist exactly once, in the helper.
    assert [n for _, n, _ in guarded_helper_imports] == ["kagglehub"], (
        guarded_helper_imports
    )
    assert not any(name.startswith("kaggle") for name in vars(gh))


def test_harvest_and_provider_machinery_run_with_kaggle_blocked(
    tmp_path, monkeypatch, blocked_kaggle
):
    """A full default-source HF harvest plus the provider machinery, with
    every kaggle* import hard-blocked (A4)."""
    import importlib

    with pytest.raises(ImportError):
        importlib.import_module("kagglehub")
    with pytest.raises(ImportError):
        importlib.import_module("kaggle")

    ds = "org/no-kaggle-ds"
    summary, db, out_dir = _harvest(
        tmp_path,
        "nokaggle",
        [_DS(ds, "s1", "2026-01-01")],
        {ds: _rows(CODE_A)},
        monkeypatch=monkeypatch,
    )
    assert summary["datasets_harvested"] == 1
    assert db.dataset_row(ds, "python")["status"] == "HARVESTED"
    assert HuggingFaceSource(api=object(), loader=object()).provider == "huggingface"
    assert qualified_dataset_key("kaggle", "o/d") == "kaggle:o/d"


def test_module_imports_in_subprocess_without_kaggle(tmp_path):
    """Subprocess proof (A4): with kaggle imports blocked at sys.meta_path,
    gemma_dataset_harvester imports cleanly and the provider machinery works."""
    script = tmp_path / "no_kaggle_import_check.py"
    script.write_text(
        textwrap.dedent(
            f"""
            import sys

            class _Block:
                def find_spec(self, fullname, path=None, target=None):
                    top = fullname.split(".")[0]
                    if top.startswith("kaggle"):
                        raise ImportError("kaggle blocked (KAGGLE-1 test)")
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

            assert gh.HuggingFaceSource().provider == "huggingface"
            assert gh.qualified_dataset_key("kaggle", "o/d") == "kaggle:o/d"
            assert gh.qualified_dataset_key("huggingface", "o/d") == "o/d"
            print("NO-KAGGLE-IMPORT-OK")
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
    assert "NO-KAGGLE-IMPORT-OK" in proc.stdout
