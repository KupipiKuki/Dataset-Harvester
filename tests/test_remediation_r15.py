"""Regression tests for remediation R-15 (test expansion & harness hardening).

Task row (AUDIT_REPORT.md section 6): "all untested paths in §4; make
HAS_FRESHNESS_AUDITOR injectable (monkeypatch, not environment-dependent);
mock API mirrors hub 1.x DatasetInfo contract incl. datetime
last_modified; regression tests from probes P1-P8" — L-6, L-7, coverage.
Rebased binding acceptance: coverage >= 85% of the harvester module and
the suite green WITH and WITHOUT dataset_freshness_auditor importable
(">= 25 tests" was long exceeded at 462).

Coverage map of this file (every item cites its carry):

- L-6 (both freshness worlds): tests/conftest.py pins the built-in world
  for unmarked tests on a DEDICATED MonkeyPatch instance (auditor RC1:
  a test-local monkeypatch.undo() must never release the pin — pinned by
  test_builtin_world_pin_survives_test_local_monkeypatch_undo); the
  marked `freshness_auditor_world` tests here
  inject the external-hook world with contract-plausible doubles —
  audit_python_record call kwargs + NON-MUTATION of DEPRECATED_SYMBOLS
  (carried R-7, BINDING), audit_java_record, revise_python_record call
  shapes incl. the identity-symbols kwarg and the record COPY
  (carried R-6), the audit-only-package guard (flag True + no revise
  symbol -> built-in codemods, silently), and one importorskip-gated
  test that runs only when the package is genuinely importable.
- Import-time worlds are proven OUT-OF-PROCESS: a stub package created
  in a temp dir (never in the repo) proves HAS_FRESHNESS_AUDITOR=True
  end to end; blocked-import subprocesses prove the PyYAML and
  huggingface_hub dependency guards; a `python gemma_dataset_harvester.py
  --revise` run proves the CLI entry (main + __main__ + argparse).
- L-7 (hub 1.33 mock contract): a HubApi double that HONORS search /
  sort / limit / expand (the frozen MockHfApi ignored them), serves
  DatasetInfo-shaped objects with sha, gated and a REAL datetime
  last_modified (the module str()-ifies it — hub-version sensitive,
  documented at R-2/appendix B), and exercises the 0.x camelCase
  trendingScore fallback the requirements floor still allows.
- Carried R-10: slicer degenerate inputs (empty / whitespace-only /
  SyntaxError / decorator-without-def / one-liner), the
  decorated-follows-undecorated adjacency pin, and the exotic '@('
  spelling with a blank line (walks the scan-up correction).
- Carried R-1: strict-path negatives (numeric/garbage is_raw_code_file,
  non-string header_col).
- Carried R-3: last_modified-only reset + streak restart.
- Carried R-4: cross_category_duplicates re-fires across sha bumps with
  the owner's split stable (the h3 complement: r4 pins no-growth on
  re-harvest, this pins the re-introduction count).
- Carried R-12: all-fail discovery performs NO heal calls and leaves
  staging bytes intact; 2-sources-fail + answering-source-zero never
  aborts; the cleanup-only closer double (IterableDataset shape) and a
  raising closer; the mid-scan non-StopIteration current surface.
- Carried R-13: record-level cached-vs-LLM byte-identity modulo
  harvested_at; hits+misses == verdict consultations incl. failed
  attempts; a cache HIT performs no DB write (created_at/updated_at
  unchanged); healthy-DB v4->v5 FULL-field preservation; truncation /
  rows_scanned parity on a cache hit.
- Carried R-6/R-16 note: the 3.12 tokenization-floor pin — codemod
  behavior inside f-string interpolations, observed on CPython 3.14,
  with the <=3.11 asymmetry documented for R-16's CI matrix.
- Section 4 residue coverage: normalize_row edge matrix, lenient
  coercion of garbage booleans, naive next_eligible_at, validator gap
  branches, torn-schema_json manifest degradation, revise-mode category
  isolation, the missing loader error, the missing config file, the
  staging-write crash window, the revise pass-2 crash-window idempotence
  guard (module :2794-2795 — corrected classification per auditor RC2:
  a crash between the staging write and the content_category claim
  re-queues the stale record and the guard prevents the duplicate; the
  iteration-1 residue table's "defensive-by-construction" filing was
  wrong for this line — 2316/2354 keep theirs), orphan .tmp sweep,
  tolerant-reader units, and the non-string category-name surface
  (carried R-11 A-1 record).

No network access; the `datasets` package is never imported.
"""

import json
import os
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

REPO_ROOT = Path(__file__).resolve().parents[1]

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"
CODE_B = "def mul(a, b):\n    \"\"\"Multiply two numbers.\"\"\"\n    return a * b\n"
STALE_ITERITEMS = "def legacy(df):\n    return list(df.iteritems())\n"

QA_MAP = {
    "accept": True,
    "reason": "code column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}
RAW_MAP = dict(QA_MAP, is_raw_code_file=True)


@pytest.fixture(autouse=True)
def _restore_freshness_strategies():
    """Module-global seam hygiene (r11 house pattern): run() may rewire
    FRESHNESS_STRATEGIES; leave it exactly as found for later suites.
    The hasattr guard is for falsification worktree runs against
    pre-R-7 modules only (the shipped module always defines the seam)
    — it keeps those runs granular instead of erroring every test at
    setup; it guards no assertion."""
    if not hasattr(gh, "FRESHNESS_STRATEGIES"):
        yield
        return
    snapshot = dict(gh.FRESHNESS_STRATEGIES)
    yield
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(snapshot)


# ------------------------------------------------------------- test doubles


@dataclass
class _Card:
    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    card_data: Any = None


class _API:
    """Minimal discovery double: hub-1.x-shaped kwarg acceptance, one
    answering rank source (downloads), expand recorded."""

    def __init__(self, items: List[_DS]):
        self.items = items
        self.expand_calls: List[Tuple[str, ...]] = []

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        self.expand_calls.append(tuple(expand or ()))
        return list(self.items) if sort == "downloads" else []


def _llm(map_overrides: Optional[Dict[str, Any]] = None):
    base = dict(QA_MAP)
    if map_overrides:
        base.update(map_overrides)

    def fake_llm(**kwargs: Any) -> Dict[str, Any]:
        return dict(base)

    return fake_llm


def _cfg(tmp_path: Path, name: str = "out") -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / name),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "python") -> Dict[str, Any]:
    raw = db.dataset_row(ds_id, category)["schema_json"]
    return json.loads(raw) if isinstance(raw, str) and raw.strip() else {}


def _records(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ================================================= L-6: both freshness worlds


def test_builtin_world_is_pinned_for_ordinary_tests():
    """conftest contract: an unmarked test observes the BUILT-IN world
    whatever the import-time flag was on this machine (in the default
    environment this is trivially False; in the with-stub battery run
    the import-time value is True and this pin is what keeps the frozen
    suites' meaning stable)."""
    assert gh.HAS_FRESHNESS_AUDITOR is False


def test_builtin_world_pin_survives_test_local_monkeypatch_undo(monkeypatch):
    """RC1 (auditor iteration 2): the conftest pin is UN-RELEASABLE by a
    test-local monkeypatch.undo(). The iteration-1 conftest pinned the
    flag through the SHARED function-scoped monkeypatch fixture, so any
    test using this suite's existing undo idiom released the pin along
    with its own patches — a one-line falsification of the fixture's
    stated contract that re-opened the L-6 class for the R-14/R-16
    suites. The pin now lives on a DEDICATED MonkeyPatch instance owned
    by the conftest fixture. This test releases everything IT patched
    and proves the pin held: the flag reads False, and the pinned world
    is behaviorally live (a docstring-mention record audits (True, [])
    through the built-in path — the P3 class). In a with-auditor
    environment the flag assert is the load-bearing half: the
    import-time value there is True, so only the dedicated pin keeps
    the built-in world after a test-local undo."""
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", "test-local release sentinel", raising=False)
    monkeypatch.undo()
    assert gh.HAS_FRESHNESS_AUDITOR is False
    mention = {"full_code": 'def g():\n    """Note: np.bool was removed."""\n    return 1\n'}
    assert gh.check_freshness(mention, "python") == (True, [])


@pytest.mark.freshness_auditor_world
def test_auditor_world_call_contract_and_verdict_propagation(monkeypatch):
    """The external-hook world, injected (never environment-dependent):
    check_freshness's python strategy calls audit_python_record with the
    documented kwargs — the record, deprecated_symbols=THE identity
    constant, run_strict_deprecation_check=False — and propagates its
    (status, reasons) verdict verbatim."""
    captured: Dict[str, Any] = {}

    def stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        captured["record"] = record
        captured["symbols"] = deprecated_symbols
        captured["strict"] = run_strict_deprecation_check
        return ("FRESH", [])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_python_record", stub, raising=False)
    assert gh.check_freshness({"full_code": "x = 1\n"}, "python") == (True, [])
    assert captured["record"] == {"full_code": "x = 1\n"}
    assert captured["symbols"] is gh.DEPRECATED_SYMBOLS
    assert captured["strict"] is False

    def stale_stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        return ("STALE", ["external auditor says stale"])

    monkeypatch.setattr(gh, "audit_python_record", stale_stub, raising=False)
    assert gh.check_freshness({"full_code": "x = 1\n"}, "python") == (False, ["external auditor says stale"])


@pytest.mark.freshness_auditor_world
def test_audit_python_record_cannot_mutate_deprecated_symbols(monkeypatch):
    """[carried R-7, BINDING] green-with-auditor environment:
    audit_python_record does NOT mutate DEPRECATED_SYMBOLS. The stub
    ATTEMPTS every in-place mutation and records what happened — the
    frozenset makes each attempt raise (the ratified loud-fail posture:
    an external contract violation must surface at the call site, never
    be papered over by a defensive per-call copy). Identity is pinned
    alongside, so the two paths' notion of 'deprecated' cannot drift.
    The real package is not installed here; the pin bounds the CALL
    CONTRACT, which is all this environment can verify."""
    observed: Dict[str, str] = {}

    def mutating_stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        attempts = {
            "add": lambda: deprecated_symbols.add("smuggled"),  # type: ignore[attr-defined]
            "update": lambda: deprecated_symbols.update({"smuggled"}),  # type: ignore[attr-defined]
            "discard": lambda: deprecated_symbols.discard("np.bool"),  # type: ignore[attr-defined]
            "in_place_or": lambda: deprecated_symbols.__ior__({"smuggled"}),  # type: ignore[attr-defined]
        }
        for name, attempt in attempts.items():
            try:
                attempt()
                observed[name] = "MUTATED"
            except (AttributeError, TypeError) as exc:
                observed[name] = type(exc).__name__
        return ("FRESH", [])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_python_record", mutating_stub, raising=False)
    symbols_before = gh.DEPRECATED_SYMBOLS

    assert gh.check_freshness({"full_code": "x = 1\n"}, "python") == (True, [])

    assert observed == {"add": "AttributeError", "update": "AttributeError",
                        "discard": "AttributeError", "in_place_or": "AttributeError"}
    assert gh.DEPRECATED_SYMBOLS is symbols_before
    assert gh.DEPRECATED_SYMBOLS == frozenset({"iteritems", "np.bool", "np.int"})


@pytest.mark.freshness_auditor_world
def test_audit_java_record_world_receives_record_and_verdict_propagates(monkeypatch):
    """The java strategy's external world: audit_java_record is called
    with the record alone, and both verdicts propagate."""
    calls: List[Dict[str, Any]] = []

    def stub(record):
        calls.append(record)
        return ("STALE", ["java reason"])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_java_record", stub, raising=False)
    fresh, reasons = gh.check_freshness({"full_code": "class A {}"}, "java")
    assert (fresh, reasons) == (False, ["java reason"])
    assert calls == [{"full_code": "class A {}"}]

    def fresh_stub(record):
        return ("FRESH", [])

    monkeypatch.setattr(gh, "audit_java_record", fresh_stub, raising=False)
    assert gh.check_freshness({"full_code": "class A {}"}, "java") == (True, [])


@pytest.mark.freshness_auditor_world
def test_revise_hook_kwarg_shape_gets_identity_symbols_and_a_record_copy(
    tmp_path, monkeypatch
):
    """[carried R-6] revise_python_record call shapes, pinned at the
    capture site: the documented kwarg form receives THE identity
    DEPRECATED_SYMBOLS constant and a dict COPY of the queue record
    (the hook can never mutate the queue behind the pass's back), and
    a successful revision is authoritative — its rules ride
    revision_log and the record reintegrates."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        cfg, _API([_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": STALE_ITERITEMS}]),
    )
    queue = list((tmp_path / "out" / "python" / "staging" / "quarantine").glob("*.jsonl"))
    queued = _records(queue[0])
    captured: Dict[str, Any] = {}
    external_code = "def legacy(df):\n    return list(df.items())  # externally revised"

    def reviser(record, deprecated_symbols=None):
        captured["symbols"] = deprecated_symbols
        captured["record_obj"] = record
        return ({**record, "full_code": external_code}, ["external_rule_y"])

    monkeypatch.setattr(gh, "revise_python_record", reviser)
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(
        gh, "audit_python_record",
        lambda record, deprecated_symbols=None, run_strict_deprecation_check=False: ("FRESH", []),
        raising=False,
    )

    summary = gh.revise_category("python", cfg, db)

    assert captured["symbols"] is gh.DEPRECATED_SYMBOLS
    assert captured["record_obj"] is not queued[0]          # a copy, not the queue record
    assert captured["record_obj"]["full_code"] == queued[0]["full_code"]
    assert summary["revised_records"] == 1
    revised = _records(tmp_path / "out" / "python" / "revised.jsonl")
    assert revised[0]["full_code"] == external_code
    assert revised[0]["revision_log"]["rules"] == ["external_rule_y"]
    db.close()


@pytest.mark.freshness_auditor_world
def test_revise_symbol_absent_flag_true_uses_builtin_silently(tmp_path, monkeypatch):
    """The separate-try-block design (R-6): a package version with the
    AUDIT hooks but no revise_python_record must keep freshness
    auditing (the stub auditor below stands in for the package's own
    checker) AND fall back to the built-in codemods in the revision
    stage WITHOUT counting an external-hook failure — a missing symbol
    is a version shape, not a hook bug."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        cfg, _API([_DS("org/stale", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": STALE_ITERITEMS}]),
    )

    def package_auditor(record, deprecated_symbols=None, run_strict_deprecation_check=False):
        # plausible package semantics: same verdicts as the built-in
        # grammar, expressed through the external call contract.
        reasons = gh._python_deprecation_reasons(str(record.get("full_code") or ""))
        return ("STALE", reasons) if reasons else ("FRESH", [])

    monkeypatch.setattr(gh, "revise_python_record", None)
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_python_record", package_auditor, raising=False)

    summary = gh.revise_category("python", cfg, db)

    assert summary["revised_records"] == 1                      # built-in codemod ran
    assert summary["staging_warnings"] == []                   # no failure counted
    revised = _records(tmp_path / "out" / "python" / "revised.jsonl")
    assert revised[0]["revision_log"]["rules"] == ["iteritems->items"]
    db.close()


@pytest.mark.freshness_auditor_world
def test_package_importable_world_routes_through_the_package():
    """Runs only when the external package is genuinely importable (the
    with-auditor battery run installs the R-15 stub): the import-time
    bindings are LIVE — check_freshness dispatches to the package's own
    audit_python_record, not an injected double."""
    pytest.importorskip("dataset_freshness_auditor")
    assert gh.HAS_FRESHNESS_AUDITOR is True
    assert gh.revise_python_record is not None
    assert gh.audit_python_record.__module__ == "dataset_freshness_auditor.scripts.audit_and_revise"
    mention = {"full_code": 'def g():\n    """Note: np.bool was removed."""\n    return 1\n'}
    assert gh.check_freshness(mention, "python") == (True, [])
    genuine = {"full_code": "import numpy as np\nx = np.bool\n"}
    fresh, reasons = gh.check_freshness(genuine, "python")
    assert fresh is False and reasons


# ============================================ L-6: out-of-process (subprocess)

_STUB_AUDIT_AND_REVISE = '''\
"""R-15 test double for the external dataset_freshness_auditor package.

Contract-plausible, deliberately NOT built-in-identical: it consumes the
documented call shapes and answers (status, reasons) / (record, rules)
from its own AST walk of the supplied deprecated_symbols. The suite must
stay green with ANY contract-plausible package importable — the
built-in world is pinned per-test by tests/conftest.py.
"""
import ast

_ALIASES = {"np": ("np", "numpy"), "numpy": ("np", "numpy")}


def _reasons(code, symbols):
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return ["SyntaxError: " + str(exc)]
    dotted = [s for s in symbols if "." in s]
    bare = {s for s in symbols if "." not in s}
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            for symbol in dotted:
                module, attr = symbol.split(".", 1)
                if node.attr == attr and node.value.id in _ALIASES.get(module, (module,)):
                    hits.append("stub auditor: deprecated " + symbol + " at line " + str(node.lineno))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr in bare):
            hits.append("stub auditor: deprecated ." + node.func.attr + "() at line " + str(node.lineno))
    return hits


def audit_python_record(record, deprecated_symbols=frozenset(), run_strict_deprecation_check=False):
    reasons = _reasons(str(record.get("full_code") or ""), deprecated_symbols)
    return ("STALE", reasons) if reasons else ("FRESH", [])


def revise_python_record(record, deprecated_symbols=frozenset()):
    code = str(record.get("full_code") or "")
    revised = code.replace("iteritems", "items")
    if revised == code:
        return dict(record), []
    return dict(record, full_code=revised), ["stub: iteritems->items"]
'''

_STUB_MULTILANG = '''\
"""R-15 test double: the multilang auditor surface of the stub package."""


def audit_java_record(record):
    return ("FRESH", [])
'''


def _write_stub_package(stub_root: Path) -> Path:
    """The stub package tree, always inside a temp dir (never the repo)."""
    pkg = stub_root / "dataset_freshness_auditor"
    scripts = pkg / "scripts"
    scripts.mkdir(parents=True)
    (pkg / "__init__.py").write_text(
        '"""R-15 stub of dataset_freshness_auditor (test double, not a real install)."""\n',
        encoding="utf-8",
    )
    (scripts / "__init__.py").write_text("", encoding="utf-8")
    (scripts / "audit_and_revise.py").write_text(_STUB_AUDIT_AND_REVISE, encoding="utf-8")
    (scripts / "multilang_auditors.py").write_text(_STUB_MULTILANG, encoding="utf-8")
    return stub_root


def _subprocess_env(extra_paths: List[str]) -> Dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(p) for p in [*extra_paths, REPO_ROOT]])
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _run_subprocess(script: str, env: Dict[str, str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True, text=True, timeout=120, env=env, cwd=str(REPO_ROOT),
    )


def test_subprocess_stub_package_import_time_true_end_to_end(tmp_path):
    """THE with-auditor import path, proven end to end: with a
    contract-plausible package on sys.path, the module's import-time
    try/except binds the hooks and sets HAS_FRESHNESS_AUDITOR=True, the
    revise entry point imports, and check_freshness dispatches through
    the package's own functions. This is the import-time half of L-6 —
    in-process suites cannot reach it without reload hazards."""
    stub_root = _write_stub_package(tmp_path / "stub-site")
    script = (
        "import gemma_dataset_harvester as gh\n"
        "assert gh.HAS_FRESHNESS_AUDITOR is True, 'flag must be True when importable'\n"
        "assert gh.revise_python_record is not None, 'revise hook must bind'\n"
        "genuine = {'full_code': 'import numpy as np\\nx = np.bool\\n'}\n"
        "fresh, reasons = gh.check_freshness(genuine, 'python')\n"
        "assert fresh is False and reasons, reasons\n"
        "mention = {'full_code': 'def g():\\n    \"\"\"np.bool removed.\"\"\"\\n    return 1\\n'}\n"
        "assert gh.check_freshness(mention, 'python') == (True, [])\n"
        "assert gh.check_freshness({'full_code': 'class A {}'}, 'java') == (True, [])\n"
        "print('SUBPROCESS-OK')\n"
    )
    result = _run_subprocess(script, _subprocess_env([str(stub_root)]))
    assert result.returncode == 0, f"stdout={result.stdout}\nstderr={result.stderr}"
    assert "SUBPROCESS-OK" in result.stdout


def _write_run_config(tmp_path: Path) -> str:
    cfg = {
        "harvester": {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        "categories": {
            "python": {"search_query": "python code", "modality": "code"},
            "java": {"search_query": "java code", "modality": "code"},
        },
    }
    path = tmp_path / "cfg.yaml"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


def test_subprocess_missing_pyyaml_guard_fires(tmp_path):
    """The import-time PyYAML guard (module lines the in-process suite
    cannot reach — PyYAML is installed here): blocking the yaml import
    makes the module's except-ImportError branch bind the None sentinel,
    and run() converts it into the documented friendly RuntimeError."""
    cfg_path = _write_run_config(tmp_path)
    script = (
        "import sys\n"
        "sys.modules['yaml'] = None\n"  # blocks `import yaml` with ImportError
        "import gemma_dataset_harvester as gh\n"
        "assert gh.yaml is None, 'blocked import must bind the None sentinel'\n"
        "try:\n"
        f"    gh.run(['--config', {cfg_path!r}])\n"
        "except RuntimeError as exc:\n"
        "    assert 'PyYAML' in str(exc), exc\n"
        "else:\n"
        "    raise AssertionError('missing-PyYAML guard did not fire')\n"
        "print('SUBPROCESS-OK')\n"
    )
    result = _run_subprocess(script, _subprocess_env([]))
    assert result.returncode == 0, f"stdout={result.stdout}\nstderr={result.stderr}"
    assert "SUBPROCESS-OK" in result.stdout


def test_subprocess_missing_hub_guard_blocks_harvest_not_revise(tmp_path):
    """The huggingface_hub guards: with the import blocked, HfApi and
    _HubBadRequestError bind None, harvest mode raises the documented
    RuntimeError, and --revise (offline by design, R-6) still runs to
    completion — the dependency asymmetry run() documents."""
    cfg_path = _write_run_config(tmp_path)
    script = (
        "import sys\n"
        "sys.modules['huggingface_hub'] = None\n"
        "import gemma_dataset_harvester as gh\n"
        "assert gh.HfApi is None, 'blocked import must bind None'\n"
        "assert gh._HubBadRequestError is None\n"
        "try:\n"
        f"    gh.run(['--config', {cfg_path!r}])\n"
        "except RuntimeError as exc:\n"
        "    assert 'huggingface_hub' in str(exc), exc\n"
        "else:\n"
        "    raise AssertionError('hub guard did not fire on harvest mode')\n"
        f"rc = gh.run(['--config', {cfg_path!r}, '--revise'])\n"
        "assert rc == 0, rc\n"
        "print('SUBPROCESS-OK')\n"
    )
    result = _run_subprocess(script, _subprocess_env([]))
    assert result.returncode == 0, f"stdout={result.stdout}\nstderr={result.stderr}"
    assert "SUBPROCESS-OK" in result.stdout


def test_subprocess_cli_main_entry_revise_mode(tmp_path):
    """The CLI entry (main + the __main__ guard + argparse routing): the
    module run AS A SCRIPT in --revise mode completes offline and writes
    the handoff manifest."""
    cfg_path = _write_run_config(tmp_path)
    result = subprocess.run(
        [sys.executable, "gemma_dataset_harvester.py", "--config", cfg_path, "--revise"],
        capture_output=True, text=True, timeout=120,
        env=_subprocess_env([]), cwd=str(REPO_ROOT),
    )
    assert result.returncode == 0, f"stdout={result.stdout}\nstderr={result.stderr}"
    manifest = json.loads((tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    assert manifest["run"]["mode"] == "revise"
    assert manifest["run"]["category_scope"] == ["python", "java"]
    assert manifest["run"]["categories_failed"] == 0


# ============================================ L-7: hub 1.x mock contract


@dataclass
class HubDatasetInfo:
    """hub 1.x DatasetInfo shape (L-7): sha and gated populated on
    default list calls, last_modified a REAL datetime object (the
    harvester str()-ifies it — the audit's live-API verification), and
    card_data carrying the license under expand=["cardData", ...]."""

    id: str
    sha: str
    last_modified: datetime
    gated: bool = False
    card_data: Any = None


class HubApi:
    """hub-1.33-shaped double that HONORS the list_datasets kwargs the
    frozen MockHfApi ignored (audit L-7: "mock list_datasets ignores
    search/limit semantics"): search selects the registered per-query
    catalog (an unregistered query answers zero results, like the
    Hub), sort picks the rank list, limit slices the answer, and expand
    is accepted and recorded."""

    def __init__(self, catalogs: Dict[str, Dict[str, List[HubDatasetInfo]]]):
        self.catalogs = catalogs
        self.calls: List[Dict[str, Any]] = []

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[HubDatasetInfo]:
        self.calls.append(
            {"search": search, "sort": sort, "limit": limit, "expand": list(expand or ())}
        )
        return list(self.catalogs.get(search, {}).get(sort, []))[:limit]


def _hub_catalog(*infos: HubDatasetInfo) -> Dict[str, List[HubDatasetInfo]]:
    return {sort: list(infos) for sort in gh.RANK_SOURCES}


def test_hub_double_honors_search_sort_limit_expand_contract():
    """L-7 core: the harvester's discovery calls carry search=<the
    category's query>, sort=<each rank source>, limit=<top_k*2>, and
    the R-8 enrichment expand set — the double enforces every one, so
    real-API drift (the 0.x->1.x sort-key change class) surfaces here
    instead of hiding behind an ignoring mock."""
    stamp = datetime(2026, 3, 14, 12, 30, tzinfo=timezone.utc)
    api = HubApi(
        {
            "python code": _hub_catalog(
                HubDatasetInfo("org/a", "sha1", stamp),
                HubDatasetInfo("org/gated", "shaX", stamp, gated=True),
                HubDatasetInfo("org/b", "sha2", stamp),
                HubDatasetInfo("org/c", "sha3", stamp, card_data=_Card("mit")),
            )
        }
    )
    ordered = gh.fetch_top_datasets(api, search_query="python code", top_k=5)
    assert [ds.id for _, ds in ordered] == ["org/a", "org/b", "org/c"]
    assert [sort for sort, _ in ordered] == ["downloads", "downloads", "downloads"]
    assert "org/gated" not in [ds.id for _, ds in ordered]

    assert [call["sort"] for call in api.calls] == list(gh.RANK_SOURCES)
    for call in api.calls:
        assert call["search"] == "python code"
        assert call["limit"] == 10  # top_k * 2, the examined-candidate budget
        # HANDOFF-1: "tags" appended to the expand contract (with cardData
        # expanded the Hub answers tags: None; the discovery filter needs
        # the metadata).
        assert call["expand"] == ["cardData", "gated", "lastModified", "sha", "tags"]
    # dedup across rank sources held (org/a served by all three, kept once).
    assert [ds.id for _, ds in ordered].count("org/a") == 1


def test_hub_double_search_and_limit_semantics():
    """An unregistered search query answers zero results from every
    source (a SUCCESS per the r12 contract — never a discovery error),
    and limit slicing is honored on the answering catalog."""
    api = HubApi({"python code": _hub_catalog(*[HubDatasetInfo(f"org/d{i}", f"s{i}", datetime(2026, 1, 1, tzinfo=timezone.utc)) for i in range(10)])})

    missing = gh.fetch_top_datasets(api, search_query="not registered", top_k=5)
    assert missing == []

    served = api.list_datasets(search="python code", sort="downloads", limit=3)
    assert len(served) == 3
    assert [ds.id for ds in served] == ["org/d0", "org/d1", "org/d2"]


class _LegacySortApi:
    """hub-0.x double: rejects the 1.x snake_case trending sort key and
    serves the 0.x camelCase one (requirements.txt spans both majors,
    so the fallback is load-bearing)."""

    def __init__(self, items: List[HubDatasetInfo]):
        self.items = items
        self.sorts: List[str] = []

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[HubDatasetInfo]:
        self.sorts.append(sort)
        if sort == "trending_score":
            raise ValueError("unknown sort key (0.x contract)")
        if sort == "trendingScore":
            return list(self.items)[:limit]
        return []


def test_trending_camel_case_fallback_serves_0x_contract():
    items = [HubDatasetInfo("org/legacy", "shaL", datetime(2026, 1, 1, tzinfo=timezone.utc))]
    api = _LegacySortApi(items)
    ordered = gh.fetch_top_datasets(api, search_query="q", top_k=5)
    assert [ds.id for _, ds in ordered] == ["org/legacy"]
    # the fallback was actually exercised: primary snake_case raised,
    # camelCase answered — and no error was recorded for the source.
    assert api.sorts == ["downloads", "likes", "trending_score", "trendingScore"]
    errors: Dict[str, str] = {}
    gh.fetch_top_datasets(_LegacySortApi(items), search_query="q", top_k=5, errors_out=errors)
    assert errors == {}


def test_trending_both_spellings_fail_records_primary_error_only():
    class _BothFailApi(_LegacySortApi):
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                         expand: Optional[List[str]] = None) -> List[HubDatasetInfo]:
            self.sorts.append(sort)
            if sort in ("trending_score", "trendingScore"):
                raise RuntimeError("429 trending unavailable")
            return []

    errors: Dict[str, str] = {}
    ordered = gh.fetch_top_datasets(_BothFailApi([]), search_query="q", top_k=5, errors_out=errors)
    assert ordered == []
    # r12 contract: both attempts share one transport, the PRIMARY
    # (snake_case) attempt's exception is the recorded diagnostic.
    assert list(errors) == ["trending_score"]
    assert "429 trending unavailable" in errors["trending_score"]


def test_fetch_top_datasets_caps_candidates_at_top_k_per_source():
    stamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    api = HubApi({"q": {"downloads": [HubDatasetInfo(f"org/x{i}", f"s{i}", stamp) for i in range(4)]}})
    ordered = gh.fetch_top_datasets(api, search_query="q", top_k=1)
    assert [ds.id for _, ds in ordered] == ["org/x0"]  # break at top_k


def test_datetime_last_modified_stringified_into_state_row(tmp_path, monkeypatch):
    """L-7 + the R-2/appendix-B sensitivity, pinned: a REAL datetime
    last_modified (the hub 1.x contract) flows into the state DB and the
    manifest as str(datetime). A hub upgrade that changes the datetime
    repr therefore looks like a version change and re-enables datasets
    — documented behavior, pinned so a silent contract drift surfaces."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    stamp = datetime(2026, 3, 14, 12, 30, 45, 123000, tzinfo=timezone.utc)
    api = HubApi({"q": _hub_catalog(HubDatasetInfo("org/dt", "sha1", stamp, card_data=_Card("mit")))})
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path), api, db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )

    row = db.dataset_row("org/dt", "python")
    assert row["last_modified"] == str(stamp)
    entry = gh._category_manifest_entries(db, "python")[0]
    assert entry["last_modified"] == str(stamp)
    db.close()


# ============================================ carried R-10: slicer coverage


@pytest.mark.parametrize(
    "src",
    [
        "",                                   # empty source
        "   \n\t  \n",                        # whitespace-only
        "def broken(:\n    pass\n",           # whole-file SyntaxError
        "@deco\nx = 1\n",                      # decorator without a def (SyntaxError)
        "@deco\nclass C:\n    pass\n",         # decorator without a top-level DEF (class)
        "def f(): return 1\n",                 # one-liner: span 1 < 4
        "def f():\n    pass\n",                # span 2 < 4
        'def f():\n    """Doc only."""\n',     # docstring-only body, span 2 < 4
    ],
)
def test_slice_python_functions_degenerate_inputs_yield_nothing(src):
    """[carried R-10] degenerate slicer inputs: empty, whitespace-only,
    unparseable, decorator-without-def, one-liners and sub-window defs
    all yield [] — never a crash, never a torn fragment."""
    assert gh.slice_python_functions(src) == []


def test_decorated_follows_undecorated_adjacency():
    """[carried R-10] adjacency pin: a decorated function sandwiched
    between undecorated ones — decorator-inclusive slice starts must
    not shift the FOLLOWING function's linenos (the bookkeeping class
    the pre-R-10 lineno arithmetic could get wrong)."""
    src = (
        "def a(x):\n"
        '    """A."""\n'
        "    y = x\n"
        "    return y\n\n"
        "@cache\n"
        "def b(x):\n"
        '    """B."""\n'
        "    y = x + 1\n"
        "    return y\n\n"
        "def c(x):\n"
        '    """C."""\n'
        "    y = x + 2\n"
        "    return y\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 3
    assert sliced[0] == (
        'def a(x):\n    """A."""',
        'def a(x):\n    """A."""\n    y = x\n    return y',
    )
    assert sliced[1] == (
        'def b(x):\n    """B."""',
        '@cache\ndef b(x):\n    """B."""\n    y = x + 1\n    return y',
    )
    assert sliced[2] == (
        'def c(x):\n    """C."""',
        'def c(x):\n    """C."""\n    y = x + 2\n    return y',
    )


def test_exotic_decorator_with_blank_line_pulls_start_to_the_at_line():
    """[carried R-10] the exotic '@(' spelling with a BLANK line inside
    the parenthesized expression: the AST anchors below the '@' line,
    and the scan-up correction walks PAST the blank line to the closest
    '@'-opening line, so the decorator's '@' is never clipped."""
    src = (
        "@(\n"
        "\n"
        "    staticmethod\n"
        ")\n"
        "def norm(v):\n"
        '    """Normalize."""\n'
        "    return v\n"
    )
    sliced = gh.slice_python_functions(src)
    assert len(sliced) == 1
    header, full_code = sliced[0]
    assert full_code.splitlines()[0] == "@("
    assert full_code.endswith("return v")
    assert header == 'def norm(v):\n    """Normalize."""'
    import ast as _ast

    _ast.parse(full_code)  # the slice is parseable, not a torn fragment


# ================================== carried R-1: strict-path negatives


@pytest.mark.parametrize("bad", [1, 0, "yes", None])
def test_parse_schema_map_rejects_numeric_is_raw_code_file(bad):
    """[carried R-1] the strict-path negative the r1 suite never pinned:
    a numeric/garbage is_raw_code_file is a loud SchemaMapError, never
    a truthy bypass into the AST-slice path (the P1a class)."""
    with pytest.raises(gh.SchemaMapError, match="is_raw_code_file.*must be boolean"):
        gh.parse_schema_map(dict(QA_MAP, is_raw_code_file=bad), ["content"])


@pytest.mark.parametrize("field", ["header_col", "target_col", "test_col"])
@pytest.mark.parametrize("bad", [42, [], {}])
def test_parse_schema_map_rejects_non_string_columns(field, bad):
    """[carried R-1] non-string column values are loud SchemaMapErrors
    naming the field — never a literal column-name lookup (the P1c
    class: a 'null' string was coerced; a non-string must not be)."""
    with pytest.raises(gh.SchemaMapError, match=f"field '{field}' must be a column name string"):
        gh.parse_schema_map(dict(QA_MAP, **{field: bad}), ["content"])


# ==================================== carried R-3: last_modified-only reset


def test_last_modified_only_change_reenables_and_restarts_the_streak(tmp_path):
    """[carried R-3] the r5 suite pins sha+last_modified changes
    together; this pins the LAST-MODIFIED-ONLY edge: needs_harvest
    re-enables on it, and the shared streak RESTARTS (same_version is
    False, so attempts begin from 0 again)."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    db.record_result("org/ds", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    db.record_result("org/ds", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    assert db.needs_harvest("org/ds", "python", "sha1", "2026-01-01") is False
    assert db.needs_harvest("org/ds", "python", "sha1", "2026-01-02") is True

    db.record_result("org/ds", "python", "downloads", "sha1", "2026-01-02", "GEMMA_ERROR")

    row = db.dataset_row("org/ds", "python")
    assert row["attempts"] == 1  # the streak restarted on the version change
    db.close()


def test_needs_harvest_treats_a_naive_next_eligible_as_utc(tmp_path):
    """A naive ISO next_eligible_at (a legacy/corrupt value without tz)
    is interpreted as UTC rather than crashing or skipping the gate."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    db.record_result("org/ds", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    future_naive = datetime(2100, 1, 1).isoformat()
    db.conn.execute(
        "UPDATE harvested_datasets SET next_eligible_at = ? WHERE dataset_id = 'org/ds'",
        (future_naive,),
    )
    db.conn.commit()
    assert db.needs_harvest("org/ds", "python", "sha1", "2026-01-01") is False
    db.conn.execute(
        "UPDATE harvested_datasets SET next_eligible_at = ? WHERE dataset_id = 'org/ds'",
        (datetime(2000, 1, 1).isoformat(),),
    )
    db.conn.commit()
    assert db.needs_harvest("org/ds", "python", "sha1", "2026-01-01") is True
    db.close()


# ============================= carried R-4: cross-category count refire


def test_cross_category_duplicates_refire_after_bumps_owner_split_stable(
    tmp_path, monkeypatch
):
    """[carried R-4] pin cross_category_duplicates==1 across sha bumps:
    the r4 h3 pin covers the no-growth side (a re-harvest of the same
    dataset adds no second count). This pin covers the re-introduction
    side: once a version bump purges the category's copy of
    foreign-owned content, a NEW dataset re-introducing it counts
    cross_category_duplicates == 1 again — once, never 2 — and the
    content_index owner keeps the SAME split across every bump."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    def _harvest(category: str, ds: _DS, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        return harvest_category(
            category, {"search_query": "q", "modality": "code"}, cfg, _API([ds]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
        )

    # physics takes global ownership of CODE_A.
    _harvest("physics", _DS("org/phys", "shaP", "2026-01-01"), [{"content": CODE_A}])
    # python writes its copy: the cross-category duplicate, counted once.
    res_py1 = _harvest("python", _DS("org/py1", "sha-v1", "2026-01-01"), [{"content": CODE_A}])
    assert res_py1["cross_category_duplicates"] == 1
    # a sha bump whose new revision carries DIFFERENT content: the row
    # loop completes, the v1 staging (CODE_A's python copy) is purged,
    # and the next category-start compaction rebuilds presence without it.
    _harvest("python", _DS("org/py1", "sha-v2", "2026-02-01"), [{"content": CODE_B}])
    # a NEW dataset re-introduces the foreign-owned content.
    res_py2 = _harvest("python", _DS("org/py2", "sha-x", "2026-03-01"), [{"content": CODE_A}])

    assert res_py2["cross_category_duplicates"] == 1  # re-fired exactly once
    assert res_py2["duplicates_skipped"] == 0
    py_records = _records(tmp_path / "out" / "python" / "train.jsonl") + _records(
        tmp_path / "out" / "python" / "eval.jsonl"
    )
    # normalize_row strips the raw target, so staged content is CODE_A/CODE_B
    # in their stripped forms.
    assert len([r for r in py_records if r["full_code"] == CODE_A.strip()]) == 1
    assert len([r for r in py_records if r["full_code"] == CODE_B.strip()]) == 1
    # split stability across every bump: same side in both categories.
    def _side(category: str) -> str:
        for split in ("train", "eval"):
            if any(
                r["full_code"] == CODE_A.strip()
                for r in _records(tmp_path / "out" / category / f"{split}.jsonl")
            ):
                return split
        raise AssertionError("CODE_A missing from the category output")

    assert _side("python") == _side("physics")
    db.close()


# ================================================ carried R-12: discovery


def test_all_fail_discovery_performs_no_heal_calls_staging_intact(
    tmp_path, monkeypatch
):
    """[carried R-12] the loud abort fires BEFORE the staging heal block:
    no migration, no reconcile, no compaction — a category that
    discovers nothing does no corpus work, and the staging set stays
    exactly as the last successful run materialized it."""
    heal_calls: List[str] = []

    def _spy(name: str):
        def fake(*args: Any, **kwargs: Any) -> None:
            heal_calls.append(name)
            raise AssertionError(f"{name} must not run on a total discovery outage")

        return fake

    monkeypatch.setattr(gh, "_migrate_legacy_tree", _spy("_migrate_legacy_tree"))
    monkeypatch.setattr(gh, "_reconcile_staging_versions", _spy("_reconcile_staging_versions"))
    monkeypatch.setattr(gh, "_compact_category", _spy("_compact_category"))

    staging = tmp_path / "out" / "python" / "staging"
    staging.mkdir(parents=True)
    staging_file = staging / "stem__deadbeef01@sha1.jsonl"
    staging_file.write_text(json.dumps({"source_dataset": "org/x", "full_code": CODE_A}) + "\n", encoding="utf-8")
    staging_bytes = staging_file.read_bytes()

    class _AllFailApi:
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                         expand: Optional[List[str]] = None) -> List[_DS]:
            raise RuntimeError("429 total outage")

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    with pytest.raises(RuntimeError, match="all rank sources failed"):
        harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            _cfg(tmp_path), _AllFailApi(), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
        )

    assert heal_calls == []
    assert staging_file.read_bytes() == staging_bytes  # untouched
    assert db.category_rows("python") == []            # no state rows either
    db.close()


def test_two_sources_fail_answering_source_zero_no_abort(tmp_path, monkeypatch):
    """[carried R-12] two rank sources fail AND the answering source
    yields ZERO candidates: not an abort (at least one source answered;
    zero-results-is-success), two bounded errors recorded, nothing
    harvested, run completes."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())

    class _PartialOutageApi:
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                         expand: Optional[List[str]] = None) -> List[_DS]:
            if sort in ("downloads", "likes"):
                raise RuntimeError("429 partial outage")
            return []  # trending answers: zero results

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path), _PartialOutageApi(), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
    )
    assert len(res["discovery_errors"]) == 2
    assert res["discovery_errors"][0].startswith("downloads: RuntimeError: 429")
    assert res["discovery_errors"][1].startswith("likes: RuntimeError: 429")
    assert res["datasets_checked"] == 0
    assert res["datasets_harvested"] == 0
    assert res["datasets_skipped"] == 0
    db.close()


class _CleanupOnlyStream:
    """The real `datasets` IterableDataset teardown shape: a cleanup()
    method and NO close() (audit F2/F7 note: the closer surface is
    heterogeneous — the best-effort release must find it)."""

    def __init__(self, rows: List[Dict[str, Any]]):
        self._rows = iter(list(rows))
        self.cleanups = 0

    def __iter__(self):
        self._rows = iter(list(self._rows_backup)) if hasattr(self, "_rows_backup") else self._rows
        return self

    def __next__(self):
        return next(self._rows)

    def cleanup(self) -> None:
        self.cleanups += 1


def test_cleanup_only_closer_double_and_raising_closer_swallowed(tmp_path, monkeypatch):
    """[carried R-12] a stream exposing ONLY cleanup() (the
    IterableDataset shape) is released via cleanup on both the preview
    and the bulk passes, and a closer that itself RAISES is swallowed —
    teardown noise never holds the harvest hostage."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    streams: List[_CleanupOnlyStream] = []

    def loader(ds_id: str, split: str = "train", streaming: bool = True) -> _CleanupOnlyStream:
        stream = _CleanupOnlyStream([{"content": CODE_A}])
        stream._rows_backup = [{"content": CODE_A}]
        streams.append(stream)
        return stream

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    res = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        _cfg(tmp_path), _API([_DS("org/c", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=loader,
    )
    assert res["datasets_harvested"] == 1
    assert len(streams) == 2            # preview + fresh bulk (r12 lifecycle)
    assert [s.cleanups for s in streams] == [1, 1]  # released via cleanup()

    # a closer that raises is swallowed, never fatal:
    class _RaisingCleanupStream(_CleanupOnlyStream):
        def cleanup(self) -> None:
            self.cleanups += 1
            raise RuntimeError("teardown transport torn")

    db2 = HarvesterStateDB(str(tmp_path / "state2.db"))
    res2 = harvest_category(
        "physics", {"search_query": "q", "modality": "text"},
        {**_cfg(tmp_path, "out2"), "output_dir": str(tmp_path / "out2")},
        _API([_DS("org/c2", "sha1", "2026-01-01", card_data=_Card("mit"))]), db2,
        dataset_loader=lambda ds_id, split="train", streaming=True: _RaisingCleanupStream([{"content": CODE_A}]),
    )
    assert res2["datasets_harvested"] == 1
    db.close()
    db2.close()


def test_mid_scan_non_stopiteration_error_isolated_to_failing_dataset(tmp_path, monkeypatch):
    """P1-5 (remediation report 2026-12-02), SUPERSEDING the R-12 (F6)
    routing documented here before ("pinned so any future routing change
    is deliberate" — this is that deliberate change): a mid-scan stream
    error in an EXPECTED read/transport class no longer propagates and
    kills the category. The failing dataset records LOAD_ERROR with
    phase='scan' and its rows_scanned count, the previously published
    staging of that dataset is untouched, and a SIBLING dataset in the
    same category still harvests and publishes."""

    class _TornMidScan:
        def __init__(self) -> None:
            self._served = 0

        def __iter__(self):
            return self

        def __next__(self):
            self._served += 1
            # the PREVIEW (3 rows) must succeed so the error lands in the
            # BULK scan, past the outer pre-row-loop except clauses.
            if self._served > 5:
                raise ValueError("transport torn mid-scan")
            return {"content": CODE_A}

    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    # P1-5: the torn dataset records LOAD_ERROR(phase=scan) and the
    # category continues to the healthy sibling.
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path), _API([
            _DS("org/torn", "sha1", "2026-01-01", card_data=_Card("mit")),
            _DS("org/healthy", "sha1", "2026-01-01", card_data=_Card("mit")),
        ]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: (
            _TornMidScan() if ds_id == "org/torn" else iter([{"content": CODE_A}])
        ),
    )
    row = db.dataset_row("org/torn", "python")
    assert row["status"] == "LOAD_ERROR"
    payload = json.loads(row["schema_json"])
    assert payload["phase"] == "scan"
    assert payload["rows_scanned"] >= 1
    assert "transport torn mid-scan" in payload["error_detail"]
    assert res["datasets_harvested"] == 1  # the sibling still published
    db.close()


# ============================================ carried R-13: cache parity


def test_cached_vs_llm_records_byte_identical_modulo_harvested_at(
    tmp_path, monkeypatch
):
    """[carried R-13] record-level byte-identity: the same dataset
    harvested twice — once through the LLM path, once through a cache
    HIT seeded from the first run's stored map — produces byte-identical
    corpus records modulo the harvested_at stamp (and identical
    quarantine/revised emptiness). The cache must be invisible in the
    record stream."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())

    rows = [{"content": CODE_A}, {"content": CODE_B}]

    def _run(out_name: str, db_name: str) -> None:
        cfg = _cfg(tmp_path, out_name)
        db = HarvesterStateDB(str(tmp_path / db_name))
        harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            cfg, _API([_DS("org/same", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
        )
        db.close()

    _run("out-llm", "db-llm.db")

    # seed the second DB's cache with the first run's stored canonical map.
    src = sqlite3.connect(str(tmp_path / "db-llm.db"))
    cached = src.execute(
        "SELECT category, dataset_id, col_fingerprint, schema_json, created_at, updated_at"
        " FROM schema_map_cache"
    ).fetchall()
    assert len(cached) == 1
    dst = sqlite3.connect(str(tmp_path / "db-hit.db"))
    dst.execute(
        "CREATE TABLE schema_map_cache (category TEXT NOT NULL, dataset_id TEXT NOT NULL,"
        " col_fingerprint TEXT NOT NULL, schema_json TEXT NOT NULL, created_at TEXT NOT NULL,"
        " updated_at TEXT NOT NULL, PRIMARY KEY (category, dataset_id, col_fingerprint))"
    )
    dst.executemany(
        "INSERT INTO schema_map_cache VALUES (?, ?, ?, ?, ?, ?)", cached
    )
    dst.commit()
    dst.close()
    src.close()

    _run("out-hit", "db-hit.db")

    def _normalized(out_name: str) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for split in ("train", "eval"):
            for rec in _records(tmp_path / out_name / "python" / f"{split}.jsonl"):
                assert rec.pop("harvested_at")
                records.append(rec)
        return sorted(records, key=lambda r: r["full_code"])

    llm_records = _normalized("out-llm")
    hit_records = _normalized("out-hit")
    assert llm_records == hit_records  # byte-identical modulo harvested_at
    assert llm_records  # sanity: two records flowed
    staging_llm = _records(next((tmp_path / "out-llm" / "python" / "staging").glob("*.jsonl")))
    staging_hit = _records(next((tmp_path / "out-hit" / "python" / "staging").glob("*.jsonl")))
    assert [r["full_code"] for r in staging_llm] == [r["full_code"] for r in staging_hit]
    assert _records(tmp_path / "out-llm" / "python" / "quarantine.jsonl") == []
    assert _records(tmp_path / "out-hit" / "python" / "quarantine.jsonl") == []


def test_hits_plus_misses_equals_verdict_consultations_including_failures(
    tmp_path, monkeypatch
):
    """[carried R-13] hits+misses == the number of verdict consultations
    this run — failed attempts included (a GEMMA_ERROR consultation was
    still a consultation) — and datasets that never reach the verdict
    block (LICENSE_BLOCKED) count in neither."""
    llm_maps = {
        "org/acc": dict(QA_MAP),
        "org/rej": dict(QA_MAP, accept=False, target_col="content"),
        "org/err": None,  # signals "raise"
    }

    def llm(**kwargs: Any) -> Dict[str, Any]:
        which = llm_maps[kwargs["dataset_id"]]
        if which is None:
            raise RuntimeError("endpoint down")
        return dict(which)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", llm)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    # P1-7: the pipeline keys the cache on the composite schema-decision
    # fingerprint — seed the HIT through the same composer (a single
    # row with a str 'content' column; same split/config/model the
    # doubles resolve below).
    fingerprint = gh._schema_cache_fingerprint(
        {"content"},
        gh._preview_feature_types([{"content": CODE_A}]),
        "train",
        None,
        "m",
    )
    db.store_schema_map("python", "org/hit", fingerprint, dict(QA_MAP))  # the pre-seeded HIT

    items = [
        _DS("org/acc", "sha1", "2026-01-01", card_data=_Card("mit")),
        _DS("org/rej", "sha2", "2026-01-01", card_data=_Card("mit")),
        _DS("org/err", "sha3", "2026-01-01", card_data=_Card("mit")),
        _DS("org/hit", "sha4", "2026-01-01", card_data=_Card("mit")),
        _DS("org/gpl", "sha5", "2026-01-01", card_data=_Card("gpl-3.0")),  # blocked pre-LLM
    ]
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path), _API(items), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    assert res["datasets_checked"] == 5
    assert res["schema_cache_hits"] == 1      # org/hit
    assert res["schema_cache_misses"] == 3    # accepted + rejected + gemma-error
    assert res["schema_cache_hits"] + res["schema_cache_misses"] == 4
    assert res["license_blocked"] == 1        # org/gpl never consulted
    assert db.dataset_row("org/err", "python")["status"] == "GEMMA_ERROR"
    db.close()


def test_cache_hit_performs_no_db_write(tmp_path, monkeypatch):
    """[carried R-13] a cache HIT writes nothing back: the stored row's
    created_at/updated_at are unchanged after a hit run (the LLM branch
    — the only writer — never ran)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    ds = _DS("org/same", "sha1", "2026-01-01", card_data=_Card("mit"))
    harvest_category(
        "python", {"search_query": "q", "modality": "code"}, cfg, _API([ds]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    before = db.conn.execute(
        "SELECT created_at, updated_at FROM schema_map_cache"
    ).fetchall()

    ds_v2 = _DS("org/same", "sha2", "2026-02-01", card_data=_Card("mit"))
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"}, cfg, _API([ds_v2]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    assert res["schema_cache_hits"] == 1
    after = db.conn.execute("SELECT created_at, updated_at FROM schema_map_cache").fetchall()
    assert after == before  # no DB write on the hit
    db.close()


_PRE_V5_SCHEMA = """
CREATE TABLE harvested_datasets (
    dataset_id TEXT NOT NULL, category TEXT NOT NULL, rank_source TEXT NOT NULL,
    sha TEXT, last_modified TEXT, license TEXT, status TEXT NOT NULL,
    records_saved INTEGER DEFAULT 0, quarantined INTEGER DEFAULT 0, schema_json TEXT,
    attempts INTEGER DEFAULT 0, next_eligible_at TEXT, updated_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, category)
)
"""


def test_migration_v4_to_v5_preserves_every_field_full_compare(tmp_path):
    """[carried R-13] healthy-DB v4->v5 field preservation as a FULL
    compare (not selected mirrors): every column of every pre-existing
    row in every pre-v5 table is byte-identical after the migration
    opens the DB; only the new cache table and the version-gated
    presence backfill change anything."""
    db_path = str(tmp_path / "v4.db")
    conn = sqlite3.connect(db_path)
    conn.execute(_PRE_V5_SCHEMA)
    conn.execute(
        "INSERT INTO harvested_datasets VALUES ('org/legacy', 'python', 'downloads',"
        " 'shaL', '2026-01-01', 'mit', 'HARVESTED', 7, 0,"
        " '{\"reason\": \"kept\", \"duplicates_skipped\": 2}', 0, NULL, '2026-01-01')"
    )
    conn.execute(
        "INSERT INTO harvested_datasets VALUES ('org/backoff', 'python', 'likes',"
        " 'shaB', '2026-02-01', NULL, 'LOAD_ERROR: gated 401', 0, 1, '{}', 2, '2026-03-01',"
        " '2026-03-02')"
    )
    conn.execute(
        "CREATE TABLE content_index (content_sha256 TEXT PRIMARY KEY, split TEXT NOT NULL,"
        " first_source_dataset TEXT NOT NULL, first_category TEXT NOT NULL,"
        " first_seen_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO content_index VALUES ('deadbeef', 'train', 'org/legacy', 'physics', '2026-01-01')"
    )
    conn.execute(
        "CREATE TABLE content_category (content_sha256 TEXT NOT NULL, category TEXT NOT NULL,"
        " first_source_dataset TEXT NOT NULL, first_seen_at TEXT NOT NULL,"
        " PRIMARY KEY (content_sha256, category))"
    )
    conn.execute(
        "INSERT INTO content_category VALUES ('cafe', 'python', 'org/other', '2026-01-02')"
    )
    conn.execute("CREATE TABLE harvest_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("INSERT INTO harvest_meta VALUES ('legacy_tree_ingested:python', '2026-01-01')")
    conn.execute("PRAGMA user_version = 4")
    conn.commit()
    conn.close()

    def _snapshot(path: str) -> Dict[str, List[Tuple[Any, ...]]]:
        conn = sqlite3.connect(path)
        tables = [
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        ]
        out = {
            table: conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
            for table in tables
        }
        conn.close()
        return out

    before = _snapshot(db_path)

    db = HarvesterStateDB(db_path)  # migrates 4 -> 5

    after = _snapshot(db_path)
    # the only new tables: schema_map_cache (v5) + canonical_owner (v6,
    # NEAR-2's canonical-content split-ownership table) + license_decisions
    # (v7, the P0-3 export-gate decision ledger — starts empty) +
    # split_role_decisions (v8) + retired_sources (v9, SRC-RETIRE-1's
    # retirement ledger — starts empty) + deferred_sources (v10,
    # DEFER-UNVERIFIED-1's deferral ledger — starts empty) +
    # request_tombstones (v11, TOMB-1's open-request tombstone — starts empty)
    assert set(after) - set(before) == {
        "schema_map_cache", "canonical_owner", "license_decisions",
        "split_role_decisions", "retired_sources", "deferred_sources",
        "request_tombstones",
    }
    for table, rows in before.items():
        if table == "content_category":
            continue  # the version-gated backfill mirror is the designed delta
        assert after[table] == rows, f"{table} rows changed across the migration"
    # the designed delta itself: exactly the missing mirror, nothing else.
    assert set(after["content_category"]) - set(before["content_category"]) == {
        ("deadbeef", "physics", "org/legacy", "2026-01-01")
    }
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
    # every mapped column preserved on a full row compare:
    legacy = db.dataset_row("org/legacy", "python")
    assert legacy == {
        "dataset_id": "org/legacy", "category": "python", "rank_source": "downloads",
        "sha": "shaL", "last_modified": "2026-01-01", "license": "mit",
        "status": "HARVESTED", "records_saved": 7, "quarantined": 0,
        "schema_json": '{"reason": "kept", "duplicates_skipped": 2}',
        "attempts": 0, "next_eligible_at": None, "updated_at": "2026-01-01",
    }
    backoff = db.dataset_row("org/backoff", "python")
    # reads are raw (M-6 normalization happens at WRITE time in
    # record_result): the legacy suffixed status is preserved verbatim —
    # needs_harvest's split(":", 1) handles it on the read side.
    assert backoff["status"] == "LOAD_ERROR: gated 401"
    assert backoff["attempts"] == 2 and backoff["quarantined"] == 1
    assert backoff["next_eligible_at"] == "2026-03-01"
    # and the preserved fields still DRIVE the state machine: the seeded
    # backoff timer is in the past, so the transient family is re-eligible
    # (R-5 semantics), while the legacy suffixed status routes correctly.
    assert db.needs_harvest("org/backoff", "python", "shaB", "2026-02-01") is True
    db.close()


def test_truncation_and_rows_scanned_parity_on_cache_hit(tmp_path, monkeypatch):
    """[carried R-13] scan semantics are cache-INDEPENDENT: a cap-bound
    (truncated) dataset re-harvested at a new sha with unchanged columns
    hits the cache and still scans the SAME row budget and flags
    truncated again — a cache hit must never fork the row model."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    cfg["max_samples_per_dataset"] = 1
    oversize = {"content": "x" * 2000}  # dropped by the 1200-char budget
    rows = [dict(oversize) for _ in range(8)]  # longer than scan_cap = 1*2+3 = 5
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    ds_v1 = _DS("org/cap", "sha1", "2026-01-01", card_data=_Card("mit"))
    res1 = harvest_category(
        "python", {"search_query": "q", "modality": "code"}, cfg, _API([ds_v1]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res1["schema_cache_misses"] == 1
    assert _payload(db, "org/cap")["rows_scanned"] == 5
    assert _payload(db, "org/cap")["truncated"] is True

    ds_v2 = _DS("org/cap", "sha2", "2026-02-01", card_data=_Card("mit"))
    res2 = harvest_category(
        "python", {"search_query": "q", "modality": "code"}, cfg, _API([ds_v2]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )
    assert res2["schema_cache_hits"] == 1  # same columns -> cached verdict
    assert res2["schema_cache_misses"] == 0
    payload2 = _payload(db, "org/cap")
    assert payload2["rows_scanned"] == 5   # identical scan budget
    assert payload2["truncated"] is True   # identical truncation verdict
    db.close()


# ================================ carried R-6: 3.12 tokenization floor


@pytest.mark.skipif(
    sys.version_info < (3, 12),
    reason="3.12+ tokenizer: f-string interpolations are token streams; "
    "on <=3.11 they are STRING content (R-16 CI matrix must cover 3.11).",
)
def test_fstring_interpolation_codemod_observed_on_312_plus_tokenizer():
    """[carried R-6] the tokenization-floor pin, observed on CPython
    3.14: inside an f-string INTERPOLATION the deprecated symbol is
    real token stream (FSTRING_MIDDLE era), so the R-6 codemod rewrites
    np.bool -> bool there; the R-7 DETECTOR flags it on every version
    (ast always parsed interpolations as expressions). On <=3.11 the
    codemod would leave the string untouched — the record would keep
    its queue slot. R-16's 3.11/3.13 CI matrix owns confirming the
    asymmetry; this pin documents the 3.12+ leg."""
    src = 'import numpy as np\nflag = f"{np.bool}"\n'
    # detector: version-invariant — the Attribute inside the JoinedStr
    # is a genuine code reference.
    reasons = gh._python_deprecation_reasons(src)
    assert reasons and "np.bool" in reasons[0]

    rewritten, rules = gh._rewrite_deprecated_code(src)
    assert rules == ["np.bool->bool"]
    assert 'flag = f"{bool}"' in rewritten
    # the rewritten form re-audits FRESH through the checker:
    assert gh.check_freshness({"full_code": rewritten}, "python") == (True, [])


# ==================================== Section 4 residue: normalize_row


@pytest.mark.parametrize(
    "row,schema,expected",
    [
        # missing target col -> no records
        ({"other": "x"}, QA_MAP, []),
        # empty/whitespace target -> no records
        ({"content": "   "}, QA_MAP, []),
        # no header col -> empty header, no tests
        ({"content": CODE_A}, QA_MAP, [("", [])]),
        # test_col as a STRING -> one test entry
        ({"content": CODE_A, "tests": "assert add(1,2) == 3"},
         dict(QA_MAP, test_col="tests"), [("", ["assert add(1,2) == 3"])]),
        # junk test_col type -> no tests, record still flows
        ({"content": CODE_A, "tests": 42}, dict(QA_MAP, test_col="tests"), [("", [])]),
        # test_col as a LIST: blanks dropped, non-strings stringified
        ({"content": CODE_A, "tests": ["assert a", "  ", None]},
         dict(QA_MAP, test_col="tests"), [("", ["assert a", "None"])]),
    ],
)
def test_normalize_row_edge_matrix(row, schema, expected):
    """Section 4: normalize_row edges — missing/empty target, missing
    header, test_col as string vs list vs junk type (each expected is
    the exact (header, unit_tests) per record)."""
    out = gh.normalize_row(row, "physics", "org/x", schema)
    assert [(rec["header"], rec["unit_tests"]) for rec in out] == expected
    assert all(rec["domain"] == "physics" for rec in out)


def test_normalize_row_non_python_category_generic_path():
    """Section 4: the generic path serves non-python categories with no
    slicing (java text rows flow as single records; the raw target is
    the module's stripped form)."""
    out = gh.normalize_row({"content": CODE_A}, "java", "org/j", dict(QA_MAP))
    assert len(out) == 1
    assert out[0]["full_code"] == CODE_A.strip()
    assert out[0]["domain"] == "java"


def test_normalize_row_lenient_coercion_never_raises_on_garbage():
    """The defensive coercion layer (R-1's lenient twin): garbage
    booleans in a RAW schema dict degrade to False, never raise — the
    strict choke point has already rejected these shapes upstream."""
    for garbage in ("yes", "no", 1, 0, [], None):
        out = gh.normalize_row(
            {"content": CODE_A}, "python", "org/g",
            dict(QA_MAP, is_raw_code_file=garbage),
        )
        assert len(out) == 1  # lenient False -> generic single-record path
        assert out[0]["full_code"] == CODE_A.strip()


# ================================ Section 4 residue: validator + manifest


@pytest.mark.parametrize(
    "break_fn, needle",
    [
        (lambda base: base.pop("eval_holdout_ratio"),
         "missing required key 'harvester.eval_holdout_ratio'"),
        (lambda base: base.__setitem__("local_llm", "not-a-mapping"),
         "'harvester.local_llm' must be a mapping with model/base_url/api_key"),
        (lambda base: base["local_llm"].pop("api_key"),
         "missing required key 'harvester.local_llm.api_key'"),
        (lambda base: base["local_llm"].__setitem__("api_key", 42),
         "'harvester.local_llm.api_key' must be a string"),
        (lambda base: base.__setitem__("license_allowlist", "   "),
         "explicitly empty"),
        (lambda base: base.__setitem__("license_allowlist", 42),
         "must be a string pattern or a list of string patterns"),
        (lambda base: base.__setitem__("license_allowlist", ["mit", 42]),
         "license_allowlist\\[1\\]' must be a non-empty string pattern"),
    ],
)
def test_validate_config_residual_branches_are_loud(tmp_path, break_fn, needle):
    """Validator gap branches (coverage-driven, one broken config each):
    every one of these failure shapes is a named-key ConfigError."""
    base = {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / "out"),
        "state_db": str(tmp_path / "state.db"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }
    break_fn(base)
    with pytest.raises(gh.ConfigError, match=needle):
        gh.validate_config({"harvester": base, "categories": {"python": {"search_query": "q", "modality": "code"}}})


def test_unknown_keys_message_truncates_huge_key_lists(tmp_path):
    """Bounded-error discipline: two long unknown keys overflow the
    repr budget and the message truncates with an explicit marker."""
    base = {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / "out"), "state_db": str(tmp_path / "state.db"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }
    base["k" * 60] = "typo one"
    base["z" * 60] = "typo two"
    with pytest.raises(gh.ConfigError) as excinfo:
        gh.validate_config({"harvester": base, "categories": {"python": {"search_query": "q", "modality": "code"}}})
    msg = str(excinfo.value)
    assert "unknown 'harvester' key(s)" in msg
    assert "...[truncated]" in msg


def test_manifest_entry_degrades_torn_and_junk_schema_json(tmp_path):
    """Torn schema_json degrades to defaults (0 / no flags) instead of
    failing the manifest write; junk-TYPED counters coerce the same
    way (bool is not a count; a string is not a count)."""
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    db.conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha,"
        " last_modified, license, status, records_saved, quarantined, schema_json,"
        " attempts, next_eligible_at, updated_at) VALUES"
        " ('org/torn', 'python', 'downloads', 'sha1', '2026-01-01', 'mit', 'HARVESTED',"
        " 3, 0, '{torn json', 0, NULL, '2026-01-01')"
    )
    db.conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha,"
        " last_modified, license, status, records_saved, quarantined, schema_json,"
        " attempts, next_eligible_at, updated_at) VALUES"
        " ('org/junk', 'python', 'downloads', 'sha2', '2026-01-01', 'mit', 'HARVESTED',"
        " 3, 0, '{\"duplicates_skipped\": true, \"rows_scanned\": \"many\","
        " \"truncated\": \"yes\"}', 0, NULL, '2026-01-01')"
    )
    db.conn.commit()
    entries = {e["dataset_id"]: e for e in gh._category_manifest_entries(db, "python")}
    torn = entries["org/torn"]
    assert torn["duplicates_skipped"] == 0 and torn["rows_scanned"] == 0
    assert "truncated" not in torn and "version_bump_purged_to_zero" not in torn
    junk = entries["org/junk"]
    assert junk["duplicates_skipped"] == 0  # bool is not a count
    assert junk["rows_scanned"] == 0       # a string is not a count
    assert "truncated" not in junk          # "yes" is not the sparse literal
    db.close()


def test_revise_mode_category_failure_is_isolated(tmp_path, monkeypatch):
    """--revise per-category isolation (the harvest-mode R-9 contract,
    on the revise loop): one failing category is recorded as a
    {"category", "error"} entry, the rest complete, rc == 1."""
    def fake_revise(category: str, global_cfg: Dict[str, Any], state_db: HarvesterStateDB) -> Dict[str, Any]:
        if category == "java":
            raise RuntimeError("revise exploded")
        return {"category": category, "revised_records": 0, "revision_failed": 0,
                "quarantine_remaining": 0}

    monkeypatch.setattr(gh, "revise_category", fake_revise)
    cfg_path = _write_run_config(tmp_path)
    rc = gh.run(["--config", cfg_path, "--revise"])
    assert rc == 1
    manifest = json.loads((tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8"))
    assert manifest["run"]["mode"] == "revise"
    assert manifest["run"]["categories_failed"] == 1
    # config order is python, java: the completed category's summary is
    # followed by the failed category's error entry.
    assert manifest["categories"][0]["category"] == "python"
    assert manifest["categories"][1] == {"category": "java", "error": "RuntimeError: revise exploded"}


def test_harvest_without_any_loader_raises_clear_error(tmp_path, monkeypatch):
    """No dataset_loader and no `datasets` package: the documented
    RuntimeError instead of a None-call crash."""
    monkeypatch.setattr(gh, "hf_load_dataset", None)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    with pytest.raises(RuntimeError, match="datasets` package is required"):
        harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            _cfg(tmp_path), _API([_DS("org/x", "sha1", "2026-01-01")]), db,
        )
    db.close()


def test_missing_config_file_surfaces_file_not_found(tmp_path):
    """R-9 ruling (in charter, friendliness is R-16's): a missing config
    FILE is the interpreter's FileNotFoundError — pinned so a future
    friendlier message is a deliberate change, not a silent drift."""
    with pytest.raises(FileNotFoundError):
        gh.run(["--config", str(tmp_path / "does-not-exist.yaml")])


def test_non_string_category_name_rejected_by_validator(tmp_path):
    """[carried R-11 A-1 record -> R-16 closure] validate_config now
    type-checks category NAMES: a YAML-1.1 `no:` key parses as False
    and previously validated fine if its entry was well-formed, so the
    failure surfaced later as the run()-level TypeError at
    "', '.join(categories)". R-16 landed the check; this pin was
    flipped from the old TypeError surface to the ConfigError contract
    in the same change (the declared adaptation), and the reachability
    half below still proves the bool key survives YAML round-trip."""
    entry = {"search_query": "q", "modality": "code"}
    cfg = {"harvester": {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / "out"), "state_db": str(tmp_path / "state.db"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
    }, "categories": {False: dict(entry), "python": dict(entry)}}
    with pytest.raises(gh.ConfigError, match="category name must be a non-empty string"):
        gh.validate_config(cfg)  # the validator rejects it now

    path = tmp_path / "cfg.yaml"
    path.write_text(gh.yaml.safe_dump(cfg), encoding="utf-8")
    parsed = gh.yaml.safe_load(path.read_text(encoding="utf-8"))
    assert False in parsed["categories"]  # reachability: the bool key survives YAML

    # And the run()-path failure is now the loud, named ConfigError —
    # not the bare TypeError the pre-R-16 surface showed.
    with pytest.raises(gh.ConfigError, match="category name"):
        gh.run(["--config", str(path), "--category", "nonexistent"])


# ================================ Section 4 residue: staging + compaction


def test_staging_record_without_full_code_skipped_by_compaction_and_revise(tmp_path):
    """A staged record with no full_code has no content identity: the
    compaction and the revise corpus scan both SKIP it (never crash,
    never count it) — externally corrupted rows are inert."""
    out = tmp_path / "out" / "python"
    staging = out / "staging"
    staging.mkdir(parents=True)
    good = {"source_dataset": "org/g", "full_code": CODE_A, "sha": "sha1", "harvested_at": "t"}
    bad = {"source_dataset": "org/g", "note": "no code here", "sha": "sha1", "harvested_at": "t"}
    gh._atomic_write_jsonl(staging / "stemg__0000000001@sha1.jsonl", [good, bad])

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    gh._compact_category(out, "python", db, 0.25)
    materialized = _records(out / "train.jsonl") + _records(out / "eval.jsonl")
    assert [r["full_code"] for r in materialized] == [CODE_A]

    summary = gh.revise_category("python", {"output_dir": str(tmp_path / "out"), "eval_holdout_ratio": 0.25}, db)
    assert summary["revised_records"] == 0
    assert summary["staging_warnings"] == []  # skipped inertly, not warned
    db.close()


def test_purge_sweeps_orphan_tmp_files_with_superseded_staging(tmp_path, monkeypatch):
    """The R-2 purge also sweeps this dataset's orphan .jsonl.tmp files
    (crash-window leftovers) alongside the superseded staging — a
    leftover from a torn write cannot masquerade as current staging."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    stem = gh._staging_stem("org/py")
    staging = tmp_path / "out" / "python" / "staging"
    staging.mkdir(parents=True)
    (staging / f"{stem}@sha-old.jsonl").write_text(
        json.dumps({"source_dataset": "org/py", "full_code": CODE_A, "sha": "sha-old"}) + "\n",
        encoding="utf-8",
    )
    (staging / f"{stem}@sha-old.jsonl.tmp").write_text("{torn", encoding="utf-8")

    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        cfg, _API([_DS("org/py", "sha-new", "2026-02-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_B}]),
    )

    assert (staging / f"{stem}@sha-new.jsonl").exists()
    assert not (staging / f"{stem}@sha-old.jsonl").exists()
    assert not (staging / f"{stem}@sha-old.jsonl.tmp").exists()  # swept too
    db.close()


def test_migrate_legacy_quarantine_dedups_against_existing_staging(tmp_path):
    """The legacy-tree migration's known-quarantine loop: a legacy
    quarantine line whose content is ALREADY in quarantine staging is
    deduped against it, not re-ingested into a second file."""
    out = tmp_path / "out" / "python"
    quarantine_staging = out / "staging" / "quarantine"
    quarantine_staging.mkdir(parents=True)
    modern = {"source_dataset": "org/q", "full_code": STALE_ITERITEMS, "sha": "sha1", "harvested_at": "t"}
    gh._atomic_write_jsonl(quarantine_staging / f"{gh._staging_stem('org/q')}@sha1.jsonl", [modern])
    legacy = {"source_dataset": "org/q", "full_code": STALE_ITERITEMS}  # no sha field
    (out / "quarantine.jsonl").write_text(json.dumps(legacy) + "\n", encoding="utf-8")

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    gh._migrate_legacy_tree(out, "python", db)

    files = sorted(quarantine_staging.glob("*.jsonl"))
    assert len(files) == 1  # no second (duplicate) staging file appeared
    assert _records(files[0]) == [modern]
    db.close()


def test_staging_write_crash_window_leaves_prior_state_intact(tmp_path, monkeypatch):
    """The R-2 crash window, pinned end to end: a staging write that
    dies at the os.replace boundary leaves the PRIOR version's staging
    untouched (atomicity: readers saw old-or-new, never torn), the DB
    row still describes the old version, the category error is
    manifest-visible, and the leaked .tmp is the documented R-16 sweep
    residue."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    harvest_category(  # run 1: a healthy v1 harvest
        "python", {"search_query": "q", "modality": "code"},
        cfg, _API([_DS("org/crash", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    staging = tmp_path / "out" / "python" / "staging"
    v1 = staging / f"{gh._staging_stem('org/crash')}@sha1.jsonl"
    v1_bytes = v1.read_bytes()

    real_replace = os.replace

    def replace_except_new_staging(src, dst):
        if "sha2" in str(dst):
            raise OSError("disk full at the worst moment")
        return real_replace(src, dst)

    monkeypatch.setattr(gh.os, "replace", replace_except_new_staging)

    with pytest.raises(OSError, match="disk full"):
        harvest_category(
            "python", {"search_query": "q", "modality": "code"},
            cfg, _API([_DS("org/crash", "sha2", "2026-02-01", card_data=_Card("mit"))]), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": CODE_B}]),
        )

    monkeypatch.undo()  # restore os.replace before the run()-level assert

    assert v1.read_bytes() == v1_bytes            # prior staging intact
    row = db.dataset_row("org/crash", "python")
    assert row["sha"] == "sha1" and row["status"] == "HARVESTED"  # DB still v1
    assert list(staging.glob("*sha2*.jsonl")) == []               # no torn v2 file
    assert len(list(staging.glob("*sha2*.jsonl.tmp"))) == 1       # R-16 sweep residue
    db.close()


def test_revise_crash_between_staging_write_and_claim_is_idempotent_on_retry(
    tmp_path, monkeypatch
):
    """RC2 (auditor iteration 2) — residue-classification correction: the
    revise pass-2 idempotence guard (module :2794-2795,
    `content_sha in existing -> continue`) is a CRASH-WINDOW guard, not
    the "defensive by construction" dead code the iteration-1 residue
    table filed it as. revise_category writes the merged staging
    (:2798), claims the content_category occurrences (:2799-2803), and
    only then drains the queue slots (:2841-2846): a crash between the
    staging write and the claim leaves the revised content in corpus
    staging with NO content_category row, so the next --revise re-queues
    the stale record and pass 2 meets the staging file its own earlier
    (crashed) write produced — the guard skips the re-append, the
    retry's claim completes, and the queue drains exactly once with
    exactly ONE staged copy of the revised content. (The `content_sha
    is None` half stays unreachable: a revise candidate always carries a
    str full_code.)

    Falsification class, declared per the R-15 split: the guard SHIPS
    at HEAD 0c3b654 (R-6-era machinery; R-15's module delta is
    prose-only), so this test is expected to PASS there — the
    legitimate coverage-glue class pinning idempotence of EXISTING
    behavior. At the pre-remediation baseline 0a9b8c6 it fails on API
    absence (observed: AttributeError on _quarantine_staging_path, the
    first missing R-2/R-6-era helper the body touches; revise_category
    itself does not exist there either), like the rest of this file's
    new-machinery pins."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm())
    cfg = _cfg(tmp_path)
    db = HarvesterStateDB(str(tmp_path / "state.db"))

    # A genuine harvest that quarantines one stale record: the queue
    # slot and the DB row (HARVESTED_EMPTY, quarantined 1) are real.
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        cfg, _API([_DS("org/crashq", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": STALE_ITERITEMS}]),
    )
    out_dir = tmp_path / "out" / "python"
    qslot = gh._quarantine_staging_path(out_dir, "org/crashq", "sha1")
    dest = gh._corpus_staging_path(out_dir, "org/crashq", "sha1")
    # The queued record's full_code is the module's stripped form; the
    # revised candidate the crash window stages is its codemod image.
    stale_code = _records(qslot)[0]["full_code"]
    assert stale_code == STALE_ITERITEMS.strip()
    revised_code, rules = gh._rewrite_deprecated_code(stale_code)
    assert rules == ["iteritems->items"]  # the codemod really revises this record
    content_sha = gh._content_sha256(revised_code)

    # The crash window: the claim step dies AFTER the merged staging write.
    def claim_boom(*args: Any, **kwargs: Any) -> bool:
        raise RuntimeError("simulated crash between staging write and claim")

    monkeypatch.setattr(db, "claim_category_occurrence", claim_boom)
    with pytest.raises(RuntimeError, match="simulated crash"):
        gh.revise_category("python", cfg, db)

    # The window's exact shape: revised content staged once, the global
    # content claim made (pass 1 wrote it), but no content_category
    # occurrence, and the queue slot was never drained — the stale
    # record WILL be re-queued by the next pass.
    assert [r["full_code"] for r in gh._read_jsonl(dest)] == [revised_code]
    assert db.lookup_content(content_sha) is not None
    assert db.lookup_category_occurrence(content_sha, "python") is None
    assert qslot.exists()

    monkeypatch.undo()  # restore the real claim; revise is offline (no LLM)

    summary = gh.revise_category("python", cfg, db)  # (a) the retry completes

    assert summary["revised_records"] == 1        # (d) the re-queued record revised again
    assert summary["quarantine_remaining"] == 0   # (c) the slot drained this pass
    assert len(gh._read_jsonl(dest)) == 1         # (b) no duplicate — the guard fired
    assert [r["full_code"] for r in gh._read_jsonl(dest)] == [revised_code]
    assert db.lookup_category_occurrence(content_sha, "python") is not None
    assert not qslot.exists()                     # the queue is empty
    # R-16 (carried R-15 audit (a)): the re-recording arithmetic is
    # FIXED — the retry's records_saved is recounted from the POST-
    # staging corpus set (compaction's global first-seen rule), so the
    # crash-window content counts ONCE even though the crashed run
    # staged it and the retry re-revised it. Pre-fix the formula was
    # corpus_counts (pass-start scan, saw the crashed copy) +
    # new_count (the re-revised candidate) == 2 while staging held one
    # record; the pin below locks the corrected present-in-corpus
    # meaning (ratified semantics) on this exact crash-retry edge.
    row_after = db.dataset_row("org/crashq", "python")
    assert row_after["status"] == "HARVESTED"
    assert row_after["records_saved"] == 1
    db.close()


# ================================ Section 4 residue: tolerant readers


def test_reader_units_tolerant_and_strict():
    """The JSONL reader units (one place, many branches): the tolerant
    reader skips torn/non-object lines; the strict reader REPORTS them;
    the first-record probe handles missing/blank-only files; helpers
    degrade on unattributable names and non-string content."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        torn = root / "torn.jsonl"
        torn.write_text(
            json.dumps({"full_code": CODE_A}) + "\n{{torn line\n" + json.dumps({"full_code": CODE_B}) + "\n",
            encoding="utf-8",
        )
        records = gh._read_jsonl(torn)
        assert [r["full_code"] for r in records] == [CODE_A, CODE_B]  # torn line skipped

        strict_records, strict_torn = gh._read_jsonl_strict(torn)
        assert [r["full_code"] for r in strict_records] == [CODE_A, CODE_B]
        assert strict_torn == ["{{torn line"]

        # non-object lines are torn to the strict reader:
        nonobj = root / "nonobj.jsonl"
        nonobj.write_text("[1, 2]\n" + json.dumps({"full_code": CODE_A}) + "\n", encoding="utf-8")
        strict_records, strict_torn = gh._read_jsonl_strict(nonobj)
        assert strict_records == [{"full_code": CODE_A}]
        assert strict_torn == ["[1, 2]"]

        # missing path: both readers are empty, strict reports nothing.
        assert gh._read_jsonl(root / "missing.jsonl") == []
        assert gh._read_jsonl_strict(root / "missing.jsonl") == ([], [])

        # blank-only file: the first-record probe falls through to None.
        blank = root / "blank.jsonl"
        blank.write_text("\n \n", encoding="utf-8")
        assert gh._first_record(blank) is None
        assert gh._first_record(root / "missing.jsonl") is None

        # unattributable staging name -> no sha component; non-string
        # full_code -> no content identity; torn row payload -> {}.
        assert gh._staging_sha_key_from_name("weird.jsonl") is None
        assert gh._staging_sha_key_from_name("stem@abc.jsonl") == "abc"
        assert gh._record_content_sha({"full_code": None}) is None
        assert gh._record_content_sha({"full_code": 42}) is None
        assert gh._load_row_payload("{torn") == {}
        assert gh._load_row_payload('{"kept": 1}') == {"kept": 1}


def test_license_normalize_stringifies_junk_scalars():
    """_normalize_license_value on a non-string, non-list truthy card
    value degrades to its str() form (capped), never raises."""
    assert gh._normalize_license_value(42) == "42"
    assert gh._normalize_license_value(3.5) == "3.5"
    assert gh._normalize_license_value(["mit", None]) == "mit"
    assert gh._normalize_license_value(None) is None


def test_external_revision_result_junk_shapes_are_no_revision():
    """_coerce_external_revision_result contract: anything that is not
    a record dict (or a (record, rules) tuple) — or whose full_code is
    missing/identical — is 'no revision', never an error."""
    original = "def f():\n    return list(df.iteritems())\n"
    assert gh._coerce_external_revision_result(None, original) is None
    assert gh._coerce_external_revision_result("a string", original) is None
    assert gh._coerce_external_revision_result(("a string", ["r"]), original) is None
    assert gh._coerce_external_revision_result({"no_code": 1}, original) is None
    assert gh._coerce_external_revision_result({"full_code": original}, original) is None
    accepted = gh._coerce_external_revision_result(
        ({"full_code": "def f():\n    return list(df.items())\n"}, ["rule"]),
        original,
    )
    assert accepted == ("def f():\n    return list(df.items())\n", ["rule"])
    # a record dict without rules falls back to the documented rule id:
    fallback = gh._coerce_external_revision_result(
        {"full_code": "def f():\n    return list(df.items())\n"}, original
    )
    assert fallback is not None and fallback[1] == [gh._EXTERNAL_REVISION_RULE_ID]


def test_deprecated_symbol_patterns_support_non_numpy_module_aliases(monkeypatch):
    """The R-7 derivation matrix beyond numpy: a dotted deprecated symbol
    from any other module derives its plain-module alias set (the
    non-numpy branch of the pattern builder) — the single-source-of-truth
    contract holds for future symbol additions, not just the shipped
    numpy pair. The grammar is one dotted level (module.attr), matching
    the shipped np.bool / np.int shape."""
    monkeypatch.setattr(gh, "DEPRECATED_SYMBOLS", frozenset({"pandas.DataFrame"}))
    dotted, bare = gh._deprecated_symbol_patterns()
    assert dotted == {"DataFrame": frozenset({"pandas"})}
    assert bare == frozenset()

    def reasons(code: str) -> List[str]:
        return gh._python_deprecation_reasons(code)

    assert reasons("import pandas\nx = pandas.DataFrame\n") == [
        "Deprecated API pattern: pandas.DataFrame at line 2"
    ]
    # spelled alias is exact: a pd alias does not match the pandas module.
    assert reasons("import pandas as pd\nx = pd.DataFrame\n") == []
    # longer attribute names never prefix-match (the R-7 invariant).
    assert reasons("import pandas\nx = pandas.DataFrameX\n") == []


def test_row_loop_inner_break_on_multirecord_row(tmp_path, monkeypatch):
    """A single raw-code row can yield MULTIPLE records; the row loop's
    inner cap stops at max_samples_per_dataset mid-record-list (the
    outer scan budget is not the saved-target guard)."""
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(RAW_MAP))
    cfg = _cfg(tmp_path)
    cfg["max_samples_per_dataset"] = 1
    multi = "\n\n".join(
        [f"def f{i}(x):\n    \"\"\"Doc {i}.\"\"\"\n    y = x\n    return y + {i}\n" for i in range(3)]
    )
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    res = harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        cfg, _API([_DS("org/multi", "sha1", "2026-01-01", card_data=_Card("mit"))]), db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter([{"content": multi}]),
    )
    assert res["train_rows"] + res["eval_rows"] == 1  # the inner cap stopped mid-record
    assert res["datasets_harvested"] == 1
    db.close()


# ============================ coverage-driven residue closeout (glue)
#
# Pure coverage of unchanged-but-unreached branches: none of these pin
# fixed behavior, so no falsification applies (declared per the R-15
# falsification split).


@pytest.mark.parametrize(
    "raw,expected_reason",
    [
        # single-line fence: no newline after the fence marker -> the
        # fence stripper returns the text and the brace walker extracts.
        ('```json {"accept": true, "reason": "fenced one-liner", "target_col": "c"}',
         "fenced one-liner"),
        # escaped quotes inside strings exercise the walker's escape
        # state machine without breaking the brace balance.
        ('{"accept": true, "reason": "say \\"hi\\" and {ok}", "target_col": "c"}', 'say "hi" and {ok}'),
        # reason coercions: None -> "", non-string -> str().
        ('{"accept": true, "reason": null, "target_col": "c"}', ""),
        ('{"accept": true, "reason": 42, "target_col": "c"}', "42"),
    ],
)
def test_parse_schema_map_fence_escape_and_reason_coercions(raw, expected_reason):
    assert gh.parse_schema_map(raw, ["c"])["reason"] == expected_reason


def test_parse_schema_map_balanced_but_invalid_json_is_loud():
    # balanced braces, invalid JSON: the dedicated JSONDecodeError path.
    with pytest.raises(gh.SchemaMapError, match="reply is not valid JSON"):
        gh.parse_schema_map('{"accept": true,}', ["c"])


def test_reader_edge_units_non_dict_and_blank_and_corrupt_merge():
    """Reader/merge edges in one place: non-object JSONL lines are
    skipped by the tolerant reader, blank interior lines are skipped by
    the strict reader, torn lines merge into an EXISTING .corrupt file
    deduped by line text, and non-mapping row payloads degrade to {}."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        mixed = root / "mixed.jsonl"
        mixed.write_text(
            '[1, 2]\n' + json.dumps({"full_code": CODE_A}) + "\n\n" + json.dumps({"full_code": CODE_B}) + "\n",
            encoding="utf-8",
        )
        # tolerant reader: non-object line skipped silently.
        assert [r["full_code"] for r in gh._read_jsonl(mixed)] == [CODE_A, CODE_B]
        # strict reader: blank interior line skipped, non-object reported.
        strict_records, strict_torn = gh._read_jsonl_strict(mixed)
        assert [r["full_code"] for r in strict_records] == [CODE_A, CODE_B]
        assert strict_torn == ["[1, 2]"]

        # .corrupt merge with an existing file: deduped by line text.
        staging = root / "staging.jsonl"
        staging.write_text("good line\n{{torn A\n", encoding="utf-8")
        first_warning = gh._quarantine_torn_lines(staging, ["{{torn A"])
        corrupt = root / "staging.jsonl.corrupt"
        assert corrupt.exists() and first_warning
        staging.write_text("good line\n{{torn A\n{{torn B\n", encoding="utf-8")
        gh._quarantine_torn_lines(staging, ["{{torn A", "{{torn B"])
        merged = [line for line in corrupt.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert merged == ["{{torn A", "{{torn B"]  # A merged once (dedup), B appended

        # non-mapping row payloads degrade to {} (never fail a re-record).
        assert gh._load_row_payload(None) == {}
        assert gh._load_row_payload("   ") == {}
        assert gh._load_row_payload("[1, 2]") == {}


def test_compaction_skips_quarantine_records_without_content():
    """The quarantine-class twin of the corpus skip: a quarantine
    staging record with no full_code is skipped by the materialization
    (no content identity, never a crash)."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        quar = out / "staging" / "quarantine"
        quar.mkdir(parents=True)
        good = {"source_dataset": "org/q", "full_code": STALE_ITERITEMS, "sha": "s", "harvested_at": "t"}
        bad = {"source_dataset": "org/q", "note": "no code", "sha": "s", "harvested_at": "t"}
        gh._atomic_write_jsonl(quar / "stemq__0000000001@s.jsonl", [good, bad])
        db = HarvesterStateDB(str(out / "state.db"))
        gh._compact_category(out, "python", db, 0.25)
        assert [r["full_code"] for r in _records(out / "quarantine.jsonl")] == [STALE_ITERITEMS]
        db.close()


@pytest.mark.freshness_auditor_world
def test_external_revise_guard_direct_call(monkeypatch):
    """The belt-and-braces guard inside _external_revise_full_code (the
    caller pre-checks the same condition; the guard makes the helper
    safe standalone): flag False or an unbound revisor degrades to the
    documented (None, [], failed=False) no-op."""
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
    assert gh._external_revise_full_code({"full_code": STALE_ITERITEMS}) == (None, [], False)
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "revise_python_record", None)
    assert gh._external_revise_full_code({"full_code": STALE_ITERITEMS}) == (None, [], False)


def test_run_harvest_mode_hub_guard_in_process(tmp_path, monkeypatch):
    """The harvest-mode huggingface_hub guard, in process: a missing
    hub client raises the documented RuntimeError BEFORE any category
    work (the --revise mode deliberately does not require it — pinned
    by the subprocess battery test)."""
    cfg_path = _write_run_config(tmp_path)
    monkeypatch.setattr(gh, "HfApi", None)
    with pytest.raises(RuntimeError, match="huggingface_hub` package is required"):
        gh.run(["--config", cfg_path])
