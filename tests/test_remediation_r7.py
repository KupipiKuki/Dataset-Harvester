"""Regression tests for remediation R-7 (AST-based deprecation detection).

Covers AUDIT_REPORT finding H-3 (probe P3: a docstring mention of np.bool
quarantined valid code) and the R-7 brief's acceptance criteria:

- Docstring / string / comment mentions of every deprecated symbol NEVER
  quarantine (probe P3 fails to reproduce).
- Genuine code references DO quarantine: np.bool assignment, np.int call,
  df.iteritems() call — reasons carry the offending symbol + line info.
- Longer names never match by prefix: np.int64 / np.bool_ pass; list.append
  and dict.items pass ("append" removed from the symbol list).
- DEPRECATED_SYMBOLS is the single symbol list for BOTH paths: the identical
  constant object is what check_freshness passes to audit_python_record
  (verified via a monkeypatched auditor stub with HAS_FRESHNESS_AUDITOR=True).
- SyntaxError quarantine preserved (unparseable code still quarantines).
- power_systems behaves identically to python.
- The R-11 strategy seam: FRESHNESS_STRATEGIES (category -> strategy name)
  + FRESHNESS_STRATEGY_REGISTRY select the checker WITHOUT reading any
  config key; overriding the mapping re-routes a category end to end.

No network access; the `datasets` package is never imported.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh


def _rec(code: str) -> Dict[str, Any]:
    return {"header": "h", "full_code": code, "unit_tests": [], "source_dataset": "ds"}


# --------------------------------------------------------------- probe P3

@pytest.mark.parametrize(
    "code",
    [
        # Docstring mention of every deprecated symbol (probe P3 verbatim shape)
        'def g():\n    """Note: np.bool was removed in numpy 1.24."""\n    return 1\n',
        'def g():\n    """np.int and iteritems are gone too."""\n    return 1\n',
        # String literals
        'def g(msg="use df.items(), not df.iteritems()"):\n    return msg\n',
        'def g():\n    return "np.bool np.int iteritems"\n',
        # Comments
        'def g():\n    # np.bool is deprecated; so is np.int(\n    return 1\n',
        # f-string mention (a Constant inside JoinedStr, still not code)
        'def g(x):\n    return f"legacy: {x} used np.bool"\n',
    ],
)
def test_mentions_in_strings_comments_docstrings_pass(code):
    fresh, reasons = gh.check_freshness(_rec(code), "python")
    assert fresh is True
    assert reasons == []


@pytest.mark.parametrize("category", ["python", "power_systems"])
def test_probe_p3_docstring_mention_passes(category):
    rec = {"full_code": 'def g():\n    """Note: np.bool was removed in numpy 1.24."""\n    return 1\n'}
    fresh, reasons = gh.check_freshness(rec, category)
    assert fresh is True
    assert reasons == []


# ------------------------------------------------------ genuine quarantine

@pytest.mark.parametrize(
    "code,expected_symbol",
    [
        ("import numpy as np\nflag = np.bool\n", "np.bool"),           # bare assignment
        ("import numpy as np\nn = np.int(x)\n", "np.int"),             # call
        ("import numpy\nn = numpy.int(x)\n", "numpy.int"),             # long alias form
        ("import numpy\nn = numpy.bool\n", "numpy.bool"),
        ("def legacy(df):\n    return list(df.iteritems())\n", ".iteritems()"),
        ("def f(d):\n    for k, v in d.iteritems():\n        yield k, v\n", ".iteritems()"),
    ],
)
def test_genuine_deprecated_usage_quarantines(code, expected_symbol):
    fresh, reasons = gh.check_freshness(_rec(code), "python")
    assert fresh is False
    assert len(reasons) >= 1
    assert expected_symbol in reasons[0]


def test_reasons_carry_symbol_and_line_info():
    code = "import numpy as np\n\ndef f(x):\n    return np.int(x)\n"
    fresh, reasons = gh.check_freshness(_rec(code), "python")
    assert fresh is False
    assert reasons == ["Deprecated API pattern: np.int at line 4"]


def test_multiple_violations_all_reported_sorted_by_line():
    code = (
        "import numpy as np\n"          # 1
        "def f(df):\n"                  # 2
        "    a = np.bool\n"             # 3
        "    b = np.int(1)\n"           # 4
        "    return list(df.iteritems())\n"  # 5
    )
    fresh, reasons = gh.check_freshness(_rec(code), "python")
    assert fresh is False
    assert len(reasons) == 3
    assert [r.split(" at line ")[1] for r in reasons] == ["3", "4", "5"]


# ------------------------------------------------- never-prefix-matching

@pytest.mark.parametrize(
    "code",
    [
        "import numpy as np\na = np.int64(5)\n",
        "import numpy as np\nb = np.bool_(True)\n",
        "import numpy as np\nc = np.int32(7)\n",
        "import numpy as np\nd = np.float64(1.0)\n",
    ],
)
def test_longer_numpy_names_never_quarantined(code):
    fresh, reasons = gh.check_freshness(_rec(code), "python")
    assert fresh is True
    assert reasons == []


@pytest.mark.parametrize(
    "code",
    [
        "def f(xs):\n    xs.append(1)\n    return xs\n",           # list.append
        "def f(d):\n    return list(d.items())\n",                  # dict.items
        "def f(df):\n    return df.items()\n",                      # pandas-modern
        "def f():\n    s = []\n    s.append(None)\n    return s\n",
    ],
)
def test_append_and_items_never_quarantined(code):
    fresh, reasons = gh.check_freshness(_rec(code), "python")
    assert fresh is True
    assert reasons == []


# --------------------------------------------------- symbol-list identity

def test_deprecated_symbols_constant_contents():
    # "append" removed (R-7, package-verification attempt documented in the
    # module comment); np.bool/np.int reconciled (no "np.int(" variant).
    assert gh.DEPRECATED_SYMBOLS == frozenset({"iteritems", "np.bool", "np.int"})
    assert "append" not in gh.DEPRECATED_SYMBOLS


def test_auditor_path_receives_the_identical_constant(monkeypatch):
    captured: Dict[str, Any] = {}

    def stub_audit_python_record(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        captured["deprecated_symbols"] = deprecated_symbols
        captured["record"] = record
        captured["strict"] = run_strict_deprecation_check
        return ("FRESH", [])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_python_record", stub_audit_python_record, raising=False)
    fresh, reasons = gh.check_freshness(_rec("x = 1\n"), "python")
    assert fresh is True
    assert reasons == []
    # Identical object in BOTH paths: the auditor receives the very constant
    # the built-in AST detector derives its patterns from.
    assert captured["deprecated_symbols"] is gh.DEPRECATED_SYMBOLS


def test_auditor_path_propagates_status_and_reasons(monkeypatch):
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)

    def stale_stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        return ("STALE", ["external auditor says stale"])

    monkeypatch.setattr(gh, "audit_python_record", stale_stub, raising=False)
    fresh, reasons = gh.check_freshness(_rec("x = 1\n"), "python")
    assert fresh is False
    assert reasons == ["external auditor says stale"]


def test_auditor_stub_not_called_for_non_python_categories(monkeypatch):
    calls: List[str] = []

    def stub(record, deprecated_symbols=None, run_strict_deprecation_check=None):
        calls.append("python-record")
        return ("FRESH", [])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_python_record", stub, raising=False)
    assert gh.check_freshness(_rec("x = 1\n"), "physics") == (True, [])
    assert calls == []


def test_java_external_path_uses_audit_java_record(monkeypatch):
    calls: List[Tuple[Any, ...]] = []

    def stub_java(record):
        calls.append(record)
        return ("STALE", ["java reason"])

    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", True)
    monkeypatch.setattr(gh, "audit_java_record", stub_java, raising=False)
    fresh, reasons = gh.check_freshness(_rec("class A {}"), "java")
    assert fresh is False
    assert reasons == ["java reason"]
    assert len(calls) == 1


def test_java_fallback_pass_through_unchanged(monkeypatch):
    # Known gap, documented in _freshness_java_external: no built-in java
    # fallback when the external package is absent (pre-R-7 behavior kept).
    monkeypatch.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
    assert gh.check_freshness(_rec("class A {}"), "java") == (True, [])


# -------------------------------------------------------- syntax errors

def test_syntax_error_still_quarantines():
    fresh, reasons = gh.check_freshness(_rec("def broken(:\n    pass\n"), "python")
    assert fresh is False
    assert len(reasons) == 1
    assert reasons[0].startswith("SyntaxError:")


@pytest.mark.parametrize("category", ["python", "power_systems"])
def test_syntax_error_quarantine_for_both_python_categories(category):
    fresh, reasons = gh.check_freshness(_rec("def broken(:\n    pass\n"), category)
    assert fresh is False
    assert reasons[0].startswith("SyntaxError:")


# ------------------------------------------------------- power_systems

@pytest.mark.parametrize("category", ["python", "power_systems"])
def test_power_systems_behaves_identically_to_python(category):
    bad = "import numpy as np\nx = np.bool\n"
    good = "import numpy as np\nx = np.bool_(True)\n"
    assert gh.check_freshness(_rec(bad), category)[0] is False
    assert gh.check_freshness(_rec(good), category) == (True, [])


# -------------------------------------------------------- R-11 seam

def test_strategy_mapping_contents():
    assert gh.FRESHNESS_STRATEGIES == {
        "python": "python_ast",
        "power_systems": "python_ast",
        "java": "java_external",
    }
    # EXEC-1B forced pin: the python_io_exec spelling adds the io_exec
    # registry key; the DEFAULTS table above stays byte-identical (no
    # category opts into execution by default).
    assert set(gh.FRESHNESS_STRATEGY_REGISTRY) == {
        "python_ast",
        "io_exec",
        "java_external",
        "passthrough",
    }
    # Every mapped strategy name resolves to a checker.
    for name in gh.FRESHNESS_STRATEGIES.values():
        assert callable(gh.FRESHNESS_STRATEGY_REGISTRY[name])


def test_unknown_category_defaults_to_passthrough():
    assert gh.check_freshness(_rec("import numpy as np\nx = np.bool\n"), "physics") == (True, [])
    assert gh.check_freshness(_rec("garbage(("), "science_qa") == (True, [])


def test_r11_seam_category_reassignment_re_routes_without_config(monkeypatch):
    # The seam R-11 will wire: overriding the category->strategy mapping is
    # sufficient to select a different checker; no config key is read.
    monkeypatch.setitem(gh.FRESHNESS_STRATEGIES, "python", "passthrough")
    assert gh.check_freshness(_rec("import numpy as np\nx = np.bool\n"), "python") == (True, [])
    monkeypatch.setitem(gh.FRESHNESS_STRATEGIES, "python", "python_ast")
    assert gh.check_freshness(_rec("import numpy as np\nx = np.bool\n"), "python")[0] is False


def test_r11_seam_strategy_registry_extension(monkeypatch):
    # A future strategy (e.g. a sympy symbolic verifier) plugs in via the
    # registry without touching check_freshness or the row loop.
    def sympy_stub(record: Dict[str, Any]) -> Tuple[bool, List[str]]:
        return (False, ["symbolic verifier: not a real identity"])

    monkeypatch.setitem(gh.FRESHNESS_STRATEGY_REGISTRY, "sympy_symbolic", sympy_stub)
    monkeypatch.setitem(gh.FRESHNESS_STRATEGIES, "math", "sympy_symbolic")
    assert gh.check_freshness(_rec("x = 1\n"), "math") == (False, ["symbolic verifier: not a real identity"])


# --------------------------------------------- row-loop consumer contract

def test_row_loop_quarantines_iteritems_end_to_end(tmp_path, monkeypatch):
    # Paired Q&A rows (is_raw_code_file=False): the row loop calls
    # check_freshness(rec, category) unchanged, before staging writes.
    from gemma_dataset_harvester import HarvesterStateDB, harvest_category

    stale = "def legacy(df):\n    return list(df.iteritems())\n"
    clean = "def add(a, b):\n    \"\"\"Add.\"\"\"\n    return a + b\n"
    monkeypatch.setattr(
        gh, "ask_gemma_schema_map",
        lambda **kw: {"accept": True, "header_col": None, "target_col": "content",
                      "test_col": None, "is_raw_code_file": False},
    )

    class DS:
        def __init__(self, id, sha, last_modified):
            self.id, self.sha, self.last_modified = id, sha, last_modified

    class API:
        def list_datasets(self, search=None, sort=None, limit=None):
            return [DS("org/mix", "shaA", "2026-01-01")] if sort == "downloads" else []

    cfg = {"top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
           "output_dir": str(tmp_path / "out"), "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}}
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    # R-12 mandated adaptation (documented deviation, R-5/Item-D precedent):
    # the double previously returned ONE shared one-shot iterator, which
    # modeled the pre-R-12 resume-same-stream behavior M-4 removes; each
    # loader call now models a FRESH stream — the real `datasets`
    # contract (load_dataset(..., streaming=True) returns a new iterable
    # per call) and the shape every other suite's double already uses.
    # Test intent (stale row quarantined, clean row saved) is unchanged.
    def loader(ds_id, split="train", streaming=True):
        return iter([{"content": stale}, {"content": clean}])

    res = harvest_category("python", {"search_query": "p", "modality": "code"}, cfg, API(),
                           db, dataset_loader=loader)
    db.close()
    assert res["quarantined"] == 1
    assert res["train_rows"] + res["eval_rows"] == 1
    quar = (tmp_path / "out" / "python" / "quarantine.jsonl").read_text(encoding="utf-8")
    assert ".iteritems()" in quar
    assert " at line " in quar
