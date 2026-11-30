"""QAQC evidence probe for LIVE-4 (iter 1) — independent of the coder's tests.

Read-only w.r.t. the repo: it imports the module, drives it with doubles and
prints what it observes. It never writes to the repo tree.

Checks:
  A. Warning shape on the zero-candidate path: EXACTLY one LOG.warning, the
     message is a single line (no raw CR/LF), bounded (<= 800 chars), and it
     names the category + the exact search_query + the "check search_query"
     hint.
  B. Pathological config (query with an embedded newline, 2000 chars) still
     yields ONE single-line bounded message.
  C. Partial outage: the warning still fires and the partial discovery error
     rides the SAME line.
  D. Sparse flag: discovery_empty present on the zero path, ABSENT on the
     normal (non-empty) path and ABSENT on the all-sources-failed path.
  E. No leak: discovery_empty never reaches a per-dataset manifest entry.
  F. "Nothing else semantically changed": the non-empty-path summary dict is
     compared key-by-key against the BASE module (5412a79) loaded side by
     side from git; the only difference must be the absence of the new key.
  G. Exit code: a zero-result run() still exits 0 (no status/exit change).
"""
import importlib.util
import io
import json
import logging
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import gemma_dataset_harvester as gh  # noqa: E402
from gemma_dataset_harvester import HarvesterStateDB, harvest_category  # noqa: E402

BASE_COMMIT = "5412a79"
FAILURES: List[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'OK' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _ZeroAPI:
    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return []


class _OutageAPI:
    def __init__(self, fail_sorts):
        self.fail_sorts = fail_sorts

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        if sort in self.fail_sorts:
            raise RuntimeError("429 Too Many Requests (simulated outage)")
        return []


class _ItemsAPI:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return list(self.items)


VALID_MAP = {
    "accept": True, "reason": "raw python source", "header_col": None,
    "target_col": "content", "test_col": None, "is_raw_code_file": True,
}
CODE = "def add(a, b):\n    \"\"\"Add.\"\"\"\n    return a + b\n"


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.records: List[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def _cfg(tmp: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1",
                      "api_key": "local"},
    }


def _load_base_module(tmp: Path):
    """Load the BASE (5412a79) module side by side, from git, untouched."""
    blob = subprocess.run(["git", "show", f"{BASE_COMMIT}:gemma_dataset_harvester.py"],
                          cwd=ROOT, capture_output=True, check=True).stdout
    path = tmp / "base_gemma_dataset_harvester.py"
    path.write_bytes(blob)
    spec = importlib.util.spec_from_file_location("base_gh_live4", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["base_gh_live4"] = mod
    spec.loader.exec_module(mod)
    return mod


def _run_zero(tmp: Path, tag: str, query: str = "power systems grid",
              category: str = "power_systems"):
    """Zero-candidate harvest; returns (summary, captured warnings, stdout)."""
    db = HarvesterStateDB(str(tmp / f"state-{tag}.db"))
    cap = _Capture()
    gh.LOG.addHandler(cap)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            # The console handler is installed/rebound INSIDE the redirect so
            # it writes to the capture buffer (run() does this at entry).
            gh._configure_console_logging()
            res = harvest_category(
                category, {"search_query": query, "modality": "code"},
                _cfg(tmp, tag), _ZeroAPI(), db,
                dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
            )
    finally:
        gh.LOG.removeHandler(cap)
        db.close()
    return res, cap.records, buf.getvalue()


print("== A. warning shape on the zero-candidate path ==")
with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    res, recs, out = _run_zero(tmp, "a")
    warnings = [r for r in recs if r.levelno >= logging.WARNING]
    check("exactly ONE warning record", len(warnings) == 1, f"n={len(warnings)}")
    if warnings:
        msg = warnings[0].getMessage()
        print(f"    message ({len(msg)} chars): {msg!r}")
        check("no raw newline in the message", "\n" not in msg and "\r" not in msg)
        check("bounded (<= 800 chars)", len(msg) <= 800, f"len={len(msg)}")
        check("names the category", "power_systems" in msg)
        check("names the exact query", "power systems grid" in msg)
        check("carries the check-search_query hint", "check search_query" in msg)
        check("logged at WARNING level", warnings[0].levelno == logging.WARNING)
    check("exactly one ZERO-candidates console line",
          len([l for l in out.splitlines() if "ZERO candidates" in l]) == 1)
    check("discovery_empty is True", res.get("discovery_empty") is True)
    check("discovery_errors stays empty", res.get("discovery_errors") == [])
    check("datasets_checked == 0", res.get("datasets_checked") == 0)

print("== B. pathological config (embedded newline, 2000-char query) ==")
with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    nasty = "q\n" + ("x" * 2000)
    res, recs, out = _run_zero(tmp, "b", query=nasty, category="nasty")
    warnings = [r for r in recs if r.levelno >= logging.WARNING]
    check("exactly ONE warning record", len(warnings) == 1, f"n={len(warnings)}")
    if warnings:
        msg = warnings[0].getMessage()
        check("no raw newline survives sanitisation", "\n" not in msg and "\r" not in msg)
        check("bounded (<= 800 chars)", len(msg) <= 800, f"len={len(msg)}")
    check("one console line only",
          len([l for l in out.splitlines() if "ZERO candidates" in l]) == 1)
    check("discovery_empty is True", res.get("discovery_empty") is True)

print("== C. partial outage: error rides the same line ==")
with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    db = HarvesterStateDB(str(tmp / "state-c.db"))
    cap = _Capture()
    gh.LOG.addHandler(cap)
    try:
        with redirect_stdout(io.StringIO()):
            gh._configure_console_logging()
            res = harvest_category(
                "python", {"search_query": "q", "modality": "code"},
                _cfg(tmp, "c"), _OutageAPI(frozenset({"likes"})), db,
                dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
            )
    finally:
        gh.LOG.removeHandler(cap)
        db.close()
    warnings = [r for r in cap.records if r.levelno >= logging.WARNING]
    check("exactly ONE warning record", len(warnings) == 1, f"n={len(warnings)}")
    if warnings:
        msg = warnings[0].getMessage()
        print(f"    message: {msg!r}")
        check("partial error rides the line", "likes: RuntimeError: 429" in msg)
    check("discovery_empty still set", res.get("discovery_empty") is True)
    check("discovery_errors still lists the source",
          len(res.get("discovery_errors", [])) == 1
          and res["discovery_errors"][0].startswith("likes: RuntimeError: 429"))

print("== D. sparse flag: absent on the normal and the all-fail path ==")
with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    base = _load_base_module(tmp)
    gh.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)  # type: ignore[assignment]
    # the BASE module gets the SAME canned LLM double, otherwise the base run
    # would call the real (network) ask_gemma_schema_map and the comparison
    # would compare two different worlds.
    base.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)  # type: ignore[assignment]

    def _nonempty(mod, tag):
        db = mod.HarvesterStateDB(str(tmp / f"state-{tag}.db"))
        try:
            return mod.harvest_category(
                "python", {"search_query": "q", "modality": "code"},
                _cfg(tmp, tag), _ItemsAPI([_DS("org/a", "sha1", "2026-01-01")]), db,
                dataset_loader=lambda ds_id, split="train", streaming=True:
                iter([{"content": CODE}]),
            )
        finally:
            db.close()

    with redirect_stdout(io.StringIO()):
        res_new = _nonempty(gh, "d-new")
        res_base = _nonempty(base, "d-base")
    check("new module: 'discovery_empty' absent from the normal summary",
          "discovery_empty" not in res_new)
    check("base module has no such key either",
          "discovery_empty" not in res_base)
    # F: nothing else changed on the normal path
    check("summary key sets identical to the BASE module",
          set(res_new) == set(res_base),
          f"new-only={sorted(set(res_new) - set(res_base))} "
          f"base-only={sorted(set(res_base) - set(res_new))}")
    diff = {k: (res_base.get(k), res_new.get(k)) for k in res_base
            if res_base.get(k) != res_new.get(k)}
    check("summary VALUES identical to the BASE module", not diff, str(diff))

    # all-fail path: raises, never sets the flag, never warns
    db = HarvesterStateDB(str(tmp / "state-d2.db"))
    cap = _Capture()
    gh.LOG.addHandler(cap)
    raised = False
    try:
        with redirect_stdout(io.StringIO()):
            gh.harvest_category(
                "python", {"search_query": "q", "modality": "code"},
                _cfg(tmp, "d2"),
                _OutageAPI(frozenset({"downloads", "likes", "trending_score",
                                      "trendingScore"})), db,
                dataset_loader=lambda ds_id, split="train", streaming=True: iter([]),
            )
    except RuntimeError as exc:
        raised = "all rank sources failed" in str(exc)
    finally:
        gh.LOG.removeHandler(cap)
        db.close()
    check("all-sources-failed still raises RuntimeError('all rank sources failed')", raised)
    check("all-sources-failed emits NO warning",
          not [r for r in cap.records if r.levelno >= logging.WARNING])

print("== E. the flag never reaches a per-dataset manifest entry ==")
with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    doc = {
        "harvester": {
            "top_k": 20, "max_samples_per_dataset": 2, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / "out"), "state_db": str(tmp / "state.db"),
            "license_missing_policy": "allow", "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1",
                          "api_key": "local"},
        },
        "categories": {"python": {"search_query": "python code", "modality": "code"}},
    }
    cfg_path = tmp / "cfg.json"
    cfg_path.write_text(json.dumps(doc), encoding="utf-8")

    orig_hfapi = gh.HfApi
    orig_loader = gh.hf_load_dataset
    orig_llm = gh.ask_gemma_schema_map
    try:
        gh.ask_gemma_schema_map = lambda **kw: dict(VALID_MAP)  # type: ignore[assignment]
        gh.hf_load_dataset = (  # type: ignore[assignment]
            lambda ds_id, split="train", streaming=True: iter([{"content": CODE}]))
        gh.HfApi = lambda: _ItemsAPI([_DS("org/a", "sha1", "2026-01-01")])  # type: ignore[assignment]
        with redirect_stdout(io.StringIO()):
            rc = gh.run(["--config", str(cfg_path)])
        manifest = json.loads((tmp / "out" / "harvest_manifest.json").read_text("utf-8"))
        check("non-empty run exits 0", rc == 0, f"rc={rc}")
        check("no dataset entry carries discovery_empty",
              all("discovery_empty" not in e for e in manifest["datasets"]))
        check("category summary of a normal run has no discovery_empty",
              all("discovery_empty" not in c for c in manifest["categories"]))
        check("normal run keeps the pre-existing manifest key set + note",
              list(manifest) == ["run", "categories", "datasets", "retention_policy",
                                 "records_saved_semantics", "scan_semantics",
                                 "quarantine_semantics"], str(list(manifest)))
        check("quarantine_semantics == _QUARANTINE_SEMANTICS_NOTE",
              manifest["quarantine_semantics"] == gh._QUARANTINE_SEMANTICS_NOTE)

        # G: zero-result run() -> still exit 0, flag in the CATEGORY summary
        gh.HfApi = lambda: _ZeroAPI()  # type: ignore[assignment]
        out2 = tmp / "out2"
        doc["harvester"]["output_dir"] = str(out2)
        doc["harvester"]["state_db"] = str(tmp / "state2.db")
        cfg2 = tmp / "cfg2.json"
        cfg2.write_text(json.dumps(doc), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            rc2 = gh.run(["--config", str(cfg2)])
        m2 = json.loads((out2 / "harvest_manifest.json").read_text("utf-8"))
        check("zero-result run() still exits 0 (no exit-code change)", rc2 == 0, f"rc={rc2}")
        check("zero-result run(): category summary carries discovery_empty=True",
              m2["categories"][0].get("discovery_empty") is True, str(m2["categories"][0])[:200])
        check("zero-result run(): no dataset entries leak the flag",
              all("discovery_empty" not in e for e in m2["datasets"]))
    finally:
        gh.HfApi = orig_hfapi
        gh.hf_load_dataset = orig_loader
        gh.ask_gemma_schema_map = orig_llm

print()
if FAILURES:
    print(f"SHAPE PROBE: FAIL ({len(FAILURES)} check(s)): {FAILURES}")
    sys.exit(1)
print("SHAPE PROBE: PASS (all checks)")
