"""Regression tests for remediation R-16 (repo/CI/ops baseline).

Task row (AUDIT_REPORT.md section 6, verbatim): "R-16 | P3 | Repo
baseline: git init, .gitignore, pyproject.toml with tested dependency
ranges, GitHub Actions CI (pytest + pyflakes, py 3.11/3.13), logging
migration, ensure_ascii=False, run lockfile, quarantine rotation |
L-1…L-5, L-8, Opt-9/10 | 1.5 dd | CI green on push; no print() in
library code; concurrent-run second instance exits with clear message".

Items in this file (each cites its carry):

- L-4 logging migration: the console surface is preserved through the
  stdout StreamHandler (the r12-era lines survive byte-comparable), a
  permanent AST guard pins ZERO print() calls in the module, and the
  carried R-12 residual is closed: bounded exception text is
  newline-sanitized on its way to the console/manifest, so a crafted
  server body can no longer fake console lines.
- L-8 run lockfile: a second instance against a held lock exits with
  code 2 and ONE clear line naming the holder and the lock path,
  doing no work; the lock is released under every exit path;
  stale locks are auto-replaced past the documented age; --unlock is
  the force lever.
- Carried R-3/R-5/R-8/R-13 recovery CLI: --recover re-qualifies
  dead-letter rows (idempotent, never deletes staging), --clear-
  schema-cache / --no-schema-cache are the R-13 re-judge levers,
  --list-deadletters inventories the rows.
- Carried R-6 audit (a)/R-9: version_bump_purged_to_zero is gated on
  pre-purge corpus staging existence (zero-to-zero transitions never
  flag) and CLEARED by a reintegration re-record with
  records_saved > 0, while rows_scanned/truncated deliberately
  persist (the documented distinction, surfaced as the manifest's
  scan_semantics note).
- Carried R-6 audit (e)/R-10: the codemod's dotted grammar skips
  qualifiers in attribute position (x.np.bool) — parity with the
  R-7 detector's ast.Name requirement.
- Carried R-6 audit (c): the crash-torn .tmp sweep (staging classes
  + the manifest's own temp).
- Carried R-11 audit (a) (G4): per-category max_chars +
  freshness_strategy scalars ride the harvest summary (and therefore
  the manifest).
- Carried R-11 audit (e): the license_missing_policy absent-config
  startup warning (DEFAULT-BOTH stays valid; the default becomes
  visible instead of silent).
- Carried R-13 audit (a): the reason-length cap in parse_schema_map.
- Carried R-14 audit (a), BINDING: the cross-file witness pair for
  the suite-wide run()-owned-seam snapshot/restore (conftest) — a
  real run(--workers 4, verifier-carrying config) followed by a
  direct caller that must observe the import-time serial baseline.
- Carried R-15 audit (a): the reintegration re-record records_saved
  recount on BOTH +1 edges — the crash-retry edge is pinned in
  test_remediation_r15.py (updated in the same change); the normal
  reintegration edge and the cross-file dedup edge are pinned here.
- L-5: record writers emit ensure_ascii=False and the readers are
  newline-exact — a raw U+2028/U+0085 inside full_code round-trips
  through staging AND compaction as one record (str.splitlines would
  have shredded it mid-record).

No network access; the `datasets` package is never imported.
"""

import ast
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"
STALE_ITERITEMS = "def legacy(df):\n    return list(df.iteritems())\n"
# L-5 payload: raw U+2028 (LINE SEPARATOR) and U+0085 (NEL) inside the
# record text — exactly the characters str.splitlines() treats as line
# breaks and json.dumps(ensure_ascii=True) used to escape away.
CODE_WITH_UNICODE = (
    "def area(r):\n"
    "    \"\"\"Circle area \u2028 and NEL \u0085 inside the docstring.\"\"\"\n"
    "    import math\n"
    "    return math.pi * r * r\n"
)

QA_MAP = {
    "accept": True,
    "reason": "clean paired QA rows",
    "header_col": "question",
    "target_col": "answer",
    "test_col": None,
    "is_raw_code_file": False,
}
RAW_MAP = dict(QA_MAP, target_col="content", is_raw_code_file=True)
# Generic (non-slicing) content map: rows shaped {"content": ...} ride
# normalize_row's GENERIC path, so short functions still stage and
# stale content still routes to quarantine (the 4-line slicing window
# would silently drop 2-3 line records instead). header_col is None —
# with the row keys being exactly {"content"}, any named header would
# fail the R-13 rehydration choke point (correctly) on the cached row.
CONTENT_MAP = dict(QA_MAP, header_col=None, target_col="content", is_raw_code_file=False)


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    card_data: Any = None


class _API:
    """hub-1.x-shaped double: accepts expand, serves one rank source."""

    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _llm(schema_map: Optional[Dict[str, Any]] = None) -> Any:
    def llm(**kwargs: Any) -> Dict[str, Any]:
        return dict(schema_map or QA_MAP)

    return llm


def _global_cfg(tmp_path: Path, tag: str, with_license_keys: bool = True) -> Dict[str, Any]:
    cfg: Dict[str, Any] = {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"state-{tag}.db"),
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }
    if with_license_keys:
        cfg["license_missing_policy"] = "allow"
        cfg["license_allowlist"] = ["mit"]
    return cfg


def _write_config(tmp_path: Path, cfg: Dict[str, Any],
                  categories: Optional[Dict[str, Any]] = None, name: str = "cfg.yaml") -> str:
    doc = {
        "harvester": cfg,
        "categories": categories
        if categories is not None
        else {"python": {"search_query": "python code", "modality": "code"}},
    }
    path = tmp_path / name
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return str(path)


def _patch_harvest(monkeypatch: pytest.MonkeyPatch, items: List[_DS],
                   streams: Dict[str, List[Dict[str, Any]]],
                   schema_map: Optional[Dict[str, Any]] = None) -> None:
    monkeypatch.setattr(gh, "HfApi", lambda: _API(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(schema_map))


def _records(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in gh._read_jsonl(path)]


def _db_row(cfg_path: str, ds_id: str, category: str = "python") -> Optional[Dict[str, Any]]:
    cfg = yaml.safe_load(Path(cfg_path).read_text(encoding="utf-8"))["harvester"]
    db = HarvesterStateDB(cfg["state_db"])
    try:
        return db.dataset_row(ds_id, category)
    finally:
        db.close()


# ================================ L-4: logging migration + sanitization


def test_no_print_calls_in_library_code():
    """The R-16 acceptance 'no print() in library code' as a PERMANENT
    regression guard: an AST scan of the module finds ZERO Call nodes
    whose function is the builtin print (docstrings/comments may
    mention it; only calls count). The console surface is logging-only
    — run() owns the single stdout handler."""
    source = Path(
        str(Path(sys.modules["gemma_dataset_harvester"].__file__))
    ).read_text(encoding="utf-8")
    calls = []
    for node in ast.walk(ast.parse(source)):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "print"
        ):
            calls.append(node.lineno)
    assert calls == [], f"print() calls found at module lines: {calls}"


def test_logging_surface_preserves_console_lines(tmp_path, monkeypatch, capsys):
    """The stdout StreamHandler keeps the pre-R-16 console contract: the
    R-12 partial-discovery WARNING line, the per-category Completed
    line and the final manifest line all reach capsys's stdout
    exactly as the print() era produced them (the r12 capsys pin holds
    with ZERO adaptations)."""
    items = [_DS("org/ok", "sha1", "2026-01-01", card_data={"license": "mit"})]

    class _FailingSourcesAPI(_API):
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                          expand: Optional[List[str]] = None) -> List[_DS]:
            if sort == "likes":
                raise RuntimeError("429")
            return self.items if sort == "downloads" else []

    api = _FailingSourcesAPI(items)
    monkeypatch.setattr(gh, "HfApi", lambda: api)
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(RAW_MAP))
    cfg_path = _write_config(tmp_path, _global_cfg(tmp_path, "log"))

    assert gh.run(["--config", cfg_path]) == 0
    out = capsys.readouterr().out
    assert "WARNING 'python': 1 discovery rank source(s) failed: likes: RuntimeError: 429" in out
    assert "Completed 'python'" in out
    assert "Saved handoff manifest" in out


def test_exception_text_is_newline_sanitized_on_console_and_manifest(tmp_path, monkeypatch, capsys):
    """[carried R-12 audit (b) residual] A crafted exception message
    embedding CR/LF cannot fake additional console lines: the category
    FAILED line is ONE line and the manifest error text is the same
    sanitized single line (the all-rank-sources abort is the path that
    carries exception text to the console; json.dumps would have
    escaped it safely, but the canonical form means console and
    manifest agree)."""
    hostile_message = (
        "server said no\nCompleted 'python': {'fake': True}\r\n"
        "Saved handoff manifest -> /tmp/evil"
    )

    class _AllSourcesFailAPI:
        def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                          expand: Optional[List[str]] = None) -> List[_DS]:
            raise RuntimeError(hostile_message)

    monkeypatch.setattr(gh, "HfApi", lambda: _AllSourcesFailAPI())
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]),
    )
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(CONTENT_MAP))
    cfg_path = _write_config(tmp_path, _global_cfg(tmp_path, "nl"))

    assert gh.run(["--config", cfg_path]) == 1
    out = capsys.readouterr().out
    failed_lines = [line for line in out.splitlines() if line.startswith("FAILED 'python':")]
    assert len(failed_lines) == 1
    # The embedded fake lines survive only INLINE (flattened), never as
    # their own console lines.
    assert "Completed 'python': {'fake': True}" not in out.splitlines()
    assert "RuntimeError: server said no / Completed 'python': {'fake': True}" in failed_lines[0]
    manifest = json.loads(
        (tmp_path / "out-nl" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    assert "\n" not in manifest["categories"][0]["error"]
    assert manifest["categories"][0]["error"].startswith(
        "RuntimeError: all rank sources failed (downloads: RuntimeError: server said no /"
    )


def test_describe_exception_flattens_newlines():
    """The sanitizer unit: runs of CR/LF collapse to ' / ', then the
    bound applies — hostile row/server content cannot fake summary
    list entries either."""
    exc = RuntimeError("line one\nline two\r\n\rline three")
    assert gh._describe_exception(exc) == "RuntimeError: line one / line two / line three"
    assert len(gh._describe_exception(exc)) <= gh._DISCOVERY_ERROR_MAX_CHARS


# ================================ L-8: run lockfile


def test_second_instance_against_held_lock_exits_clearly(tmp_path, monkeypatch, capsys):
    """The task-row acceptance: a concurrent SECOND instance finds the
    lock, prints ONE clear line naming the holder (pid, mode, start)
    and the lock path, and exits with RUN_EXIT_LOCKED (2) WITHOUT
    doing any work — no state-DB file is created, no manifest is
    written, the Hub client is never constructed (proven by the
    raising double)."""
    monkeypatch.setattr(
        gh, "HfApi",
        lambda: pytest.fail("HfApi must not be constructed when the lock is held"),
    )
    cfg = _global_cfg(tmp_path, "lock")
    cfg_path = _write_config(tmp_path, cfg)

    lock_path = gh._run_lock_path(cfg)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    holder = {"pid": 4242, "started_at": "2026-11-28T00:00:00+00:00", "mode": "harvest"}
    lock_path.write_text(json.dumps(holder), encoding="utf-8")

    assert gh.run(["--config", cfg_path]) == gh.RUN_EXIT_LOCKED == 2
    out = capsys.readouterr().out
    assert "another harvester run holds the lock" in out
    assert "pid 4242" in out
    assert str(lock_path) in out
    assert "--unlock" in out
    assert "exits without doing any work" in out
    # No work: the lock is still the holder's, no DB, no manifest.
    assert json.loads(lock_path.read_text(encoding="utf-8")) == holder
    assert not (tmp_path / "state-lock.db").exists()
    assert not (tmp_path / "out-lock").exists()


def test_lock_released_after_run_and_second_run_proceeds(tmp_path, monkeypatch):
    """The lock is released under the normal exit path, so successive
    runs in one deployment serialize without operator action."""
    _patch_harvest(
        monkeypatch,
        [_DS("org/a", "sha1", "2026-01-01", card_data={"license": "mit"})],
        {"org/a": [{"content": CODE_A}]},
        RAW_MAP,
    )
    cfg = _global_cfg(tmp_path, "rel")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)

    assert gh.run(["--config", cfg_path]) == 0
    assert not lock_path.exists()
    assert gh.run(["--config", cfg_path]) == 0  # re-acquired and released again
    assert not lock_path.exists()


def test_stale_lock_auto_replaced_with_warning(tmp_path, monkeypatch, capsys):
    """Age-based stale recovery (documented policy): a lock older than
    RUN_LOCK_STALE_AFTER_SECONDS is replaced under a logged warning —
    a crashed run does not wedge the deployment for manual --unlock
    forever. A fresh lock is NEVER touched by the stale path."""
    _patch_harvest(
        monkeypatch,
        [_DS("org/a", "sha1", "2026-01-01", card_data={"license": "mit"})],
        {"org/a": [{"content": CODE_A}]},
        RAW_MAP,
    )
    cfg = _global_cfg(tmp_path, "stale")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"pid": 1, "mode": "harvest"}), encoding="utf-8")
    old = time.time() - (gh.RUN_LOCK_STALE_AFTER_SECONDS + 3600)
    os.utime(lock_path, (old, old))

    assert gh.run(["--config", cfg_path]) == 0
    out = capsys.readouterr().out
    assert "replacing run lock" in out
    assert not lock_path.exists()  # released by the run that replaced it


def test_unlock_flag_force_removes_lock(tmp_path, monkeypatch, capsys):
    """--unlock is the operator's force lever: it removes the lock and
    exits 0 without any other work (the raising HfApi double proves no
    harvest machinery runs; the state DB is never opened)."""
    monkeypatch.setattr(
        gh, "HfApi",
        lambda: pytest.fail("--unlock must not construct the Hub client"),
    )
    cfg = _global_cfg(tmp_path, "unl")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"pid": 1}), encoding="utf-8")

    assert gh.run(["--config", cfg_path, "--unlock"]) == 0
    assert not lock_path.exists()
    assert "Removed run lock" in capsys.readouterr().out
    assert not (tmp_path / "state-unl.db").exists()

    # Idempotent on an unlocked deployment.
    assert gh.run(["--config", cfg_path, "--unlock"]) == 0
    assert "No run lock present" in capsys.readouterr().out


def test_revise_mode_shares_the_lock(tmp_path, monkeypatch, capsys):
    """[carried R-6 audit, binding] --revise writes the same staging
    tree + state DB, so it runs under the SAME lock: a revise against
    a held harvest lock exits 2 with the same clear refusal."""
    cfg = _global_cfg(tmp_path, "revl")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"pid": 7, "mode": "harvest"}), encoding="utf-8")

    assert gh.run(["--config", cfg_path, "--revise"]) == gh.RUN_EXIT_LOCKED
    out = capsys.readouterr().out
    assert "another harvester run holds the lock" in out
    assert "pid 7" in out


# ===================== R-3/R-5/R-8/R-13: operator recovery CLI


def _drive_to_yield_exhausted(cfg_path: str, monkeypatch, items, streams) -> None:
    """Three same-version all-quarantine harvest recordings dead-letter
    the dataset at YIELD_EXHAUSTED (the R-5 cap)."""
    _patch_harvest(monkeypatch, items, streams, RAW_MAP)
    for _ in range(3):
        assert gh.run(["--config", cfg_path]) == 0


def test_recover_requalifies_dead_letter_rows(tmp_path, monkeypatch, capsys):
    """--recover is the CLI form of the documented DELETE-row SQL: it
    re-qualifies a YIELD_EXHAUSTED dataset (needs_harvest True again)
    without touching staging, reports what it deleted, and exits 0
    before any harvest work."""
    items = [_DS("org/dead", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/dead": [{"content": STALE_ITERITEMS}]}
    cfg = _global_cfg(tmp_path, "rec")
    cfg_path = _write_config(tmp_path, cfg)
    _drive_to_yield_exhausted(cfg_path, monkeypatch, items, streams)

    row = _db_row(cfg_path, "org/dead")
    assert row["status"] == "YIELD_EXHAUSTED"
    staging_before = sorted(
        (tmp_path / "out-rec" / "python" / "staging" / "quarantine").glob("*.jsonl")
    )

    # The recovery action runs offline: the Hub double must never fire.
    monkeypatch.setattr(
        gh, "HfApi",
        lambda: pytest.fail("--recover must not construct the Hub client"),
    )
    assert gh.run(["--config", cfg_path, "--recover", "org/dead", "--category", "python"]) == 0
    out = capsys.readouterr().out
    assert "RECOVERED org/dead: deleted 1 state row(s)" in out

    # Row gone -> needs_harvest True; staging untouched (never a delete).
    db = HarvesterStateDB(cfg["state_db"])
    try:
        assert db.needs_harvest("org/dead", "python", "sha1", "2026-01-01") is True
    finally:
        db.close()
    assert sorted(
        (tmp_path / "out-rec" / "python" / "staging" / "quarantine").glob("*.jsonl")
    ) == staging_before

    # Idempotent: recovering again finds nothing and still exits 0.
    assert gh.run(["--config", cfg_path, "--recover", "org/dead"]) == 0
    assert "nothing to do" in capsys.readouterr().out


def test_recover_under_held_lock_exits_locked(tmp_path, capsys):
    """Recovery actions are lock-guarded too — they mutate the same DB
    a live run would (documented at the recovery block)."""
    cfg = _global_cfg(tmp_path, "reclock")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"pid": 9, "mode": "harvest"}), encoding="utf-8")

    assert gh.run(["--config", cfg_path, "--recover", "org/x"]) == gh.RUN_EXIT_LOCKED
    assert "another harvester run holds the lock" in capsys.readouterr().out


def test_list_deadletters_inventories_rows(tmp_path, capsys):
    """--list-deadletters: read-only inventory of the four
    skip-until-version-change statuses, each line naming the --recover
    lever. Non-dead-letter rows stay out of the listing, and an empty
    state DB answers with the honest no-rows line."""
    db = HarvesterStateDB(str(tmp_path / "state-list.db"))
    try:
        db.record_result("org/dead", "python", "downloads", "sha1", "t", "YIELD_EXHAUSTED")
        db.record_result("org/err", "python", "downloads", "sha1", "t", "ERROR_EXHAUSTED")
        db.record_result("org/blk", "python", "downloads", "sha1", "t", "LICENSE_BLOCKED")
        db.record_result("org/emp", "python", "downloads", "sha1", "t", "EMPTY_DATASET")
        db.record_result("org/fine", "python", "downloads", "sha1", "t", "HARVESTED", records_saved=1)
    finally:
        db.close()
    cfg = _global_cfg(tmp_path, "list")
    cfg["state_db"] = str(tmp_path / "state-list.db")
    cfg_path = _write_config(tmp_path, cfg)

    assert gh.run(["--config", cfg_path, "--list-deadletters"]) == 0
    out = capsys.readouterr().out
    for ds in ("org/dead", "org/err", "org/blk", "org/emp"):
        assert f"DEADLETTER {ds} [python]" in out
        assert "--recover " + ds in out
    assert "org/fine" not in out

    # Empty inventory: a fresh state DB answers honestly, exit 0.
    cfg2 = _global_cfg(tmp_path, "list2")
    cfg_path2 = _write_config(tmp_path, cfg2, name="list2.yaml")
    assert gh.run(["--config", cfg_path2, "--list-deadletters"]) == 0
    assert "No dead-letter/blocked rows in the state DB." in capsys.readouterr().out


def test_clear_schema_cache_and_no_schema_cache_levers(tmp_path, monkeypatch, capsys):
    """The R-13 re-judge levers: --clear-schema-cache deletes cached
    verdicts so the next eligible harvest consults the LLM again;
    --no-schema-cache bypasses cache READS for one run (every verdict
    a fresh LLM consultation) while still STORING fresh maps — the
    healing path for a sticky/poisoned row without wholesale deletes."""
    items = [_DS("org/c", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/c": [{"content": CODE_A}]}
    cfg = _global_cfg(tmp_path, "cache")
    cfg_path = _write_config(tmp_path, cfg)

    llm_calls = {"n": 0}

    def counting_llm(**kwargs: Any) -> Dict[str, Any]:
        llm_calls["n"] += 1
        return dict(CONTENT_MAP)

    _patch_harvest(monkeypatch, items, streams)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", counting_llm)

    assert gh.run(["--config", cfg_path]) == 0
    assert llm_calls["n"] == 1
    db = HarvesterStateDB(cfg["state_db"])
    try:
        rows = db.conn.execute("SELECT COUNT(*) FROM schema_map_cache").fetchone()[0]
        assert rows == 1

        # Version bump, unchanged columns: the cached verdict re-serves
        # (the R-13 feature — no LLM call).
        items[0] = _DS("org/c", "sha2", "2026-02-01", card_data={"license": "mit"})
        assert gh.run(["--config", cfg_path]) == 0
        assert llm_calls["n"] == 1

        # --no-schema-cache: one run with reads bypassed — a fresh
        # consultation happens AND is stored (the row is healed).
        items[0] = _DS("org/c", "sha3", "2026-03-01", card_data={"license": "mit"})
        assert gh.run(["--config", cfg_path, "--no-schema-cache"]) == 0
        assert llm_calls["n"] == 2
        manifest = json.loads(
            (tmp_path / "out-cache" / "harvest_manifest.json").read_text(encoding="utf-8")
        )
        summary = manifest["categories"][0]
        assert summary["schema_cache_hits"] == 0
        assert summary["schema_cache_misses"] == 1
        rows = db.conn.execute("SELECT COUNT(*) FROM schema_map_cache").fetchone()[0]
        assert rows == 1  # stored, not accumulated

        # --clear-schema-cache: rows deleted under the lock, rc 0, and
        # the next eligible harvest re-judges via the LLM.
        monkeypatch.setattr(
            gh, "HfApi",
            lambda: pytest.fail("--clear-schema-cache must not construct the Hub client"),
        )
        assert gh.run(["--config", cfg_path, "--clear-schema-cache"]) == 0
        assert "Cleared 1 schema-map cache row(s)" in capsys.readouterr().out
        rows = db.conn.execute("SELECT COUNT(*) FROM schema_map_cache").fetchone()[0]
        assert rows == 0

        # The --dataset-scoped form of the lever (nothing matches here ->
        # the honest no-op line).
        assert gh.run(
            ["--config", cfg_path, "--clear-schema-cache", "--dataset", "org/none"]
        ) == 0
        assert "No schema-map cache rows matched the requested scope." in capsys.readouterr().out
    finally:
        db.close()


# ================= R-6(a)/R-9: purge-flag precision + re-record clearing


def test_version_bump_zero_to_zero_never_flags_purge(tmp_path, monkeypatch):
    """Precision gate: the flag fires only when superseded CORPUS
    staging actually existed. A dataset whose v1 recording was a
    REJECTION (no staging ever) and whose v2 row loop stages zero
    records is a zero-to-zero transition — no purge event, no flag
    (the pre-R-16 formula flagged it on version-change alone)."""
    items = [_DS("org/nostage", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/nostage": [{"content": CODE_A}]}
    cfg = _global_cfg(tmp_path, "z2z")
    cfg_path = _write_config(tmp_path, cfg)

    # v1: transport failure (GEMMA_ERROR) — no staging ever, and unlike a
    # REJECTION it caches nothing, so v2 gets a genuinely fresh verdict.
    monkeypatch.setattr(gh, "HfApi", lambda: _API(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )

    def broken_endpoint(**kwargs: Any) -> Dict[str, Any]:
        raise ConnectionError("endpoint down")

    monkeypatch.setattr(gh, "ask_gemma_schema_map", broken_endpoint)
    assert gh.run(["--config", cfg_path]) == 0
    assert _db_row(cfg_path, "org/nostage")["status"] == "GEMMA_ERROR"

    # v2: accepted but every row oversize -> zero staged, version change,
    # and NO superseded corpus staging ever existed (the precision gate).
    items[0] = _DS("org/nostage", "sha2", "2026-02-01", card_data={"license": "mit"})
    _patch_harvest(monkeypatch, items, {"org/nostage": [{"content": "x" * 2000}]}, CONTENT_MAP)
    assert gh.run(["--config", cfg_path]) == 0
    row = _db_row(cfg_path, "org/nostage")
    assert row["status"] == "HARVESTED_EMPTY"
    payload = json.loads(row["schema_json"])
    assert "version_bump_purged_to_zero" not in payload


def test_reintegration_clears_purge_flag_keeps_scan_scalars(tmp_path, monkeypatch):
    """The R-6(a)/R-12(e) distinction, end to end: a version bump that
    purges to zero flags the event; a later --revise reintegration
    re-records HARVESTED with records_saved > 0 and CLEARS the flag —
    while rows_scanned/truncated (properties of the last harvest
    scan) deliberately PERSIST on the re-recorded row."""
    items = [_DS("org/flag", "sha1", "2026-01-01", card_data={"license": "mit"})]
    cfg = _global_cfg(tmp_path, "flag")
    cfg_path = _write_config(tmp_path, cfg)

    # v1: one fresh record + one quarantined (stale) row.
    _patch_harvest(
        monkeypatch, items,
        {"org/flag": [{"content": CODE_A}, {"content": STALE_ITERITEMS}]},
        CONTENT_MAP,
    )
    assert gh.run(["--config", cfg_path]) == 0
    row = _db_row(cfg_path, "org/flag")
    assert row["status"] == "HARVESTED"
    v1_scanned = json.loads(row["schema_json"])["rows_scanned"]

    # v2: only the stale row -> zero corpus records, superseded v1
    # staging purged -> the flag fires (the r9-pinned positive case).
    items[0] = _DS("org/flag", "sha2", "2026-02-01", card_data={"license": "mit"})
    _patch_harvest(monkeypatch, items, {"org/flag": [{"content": STALE_ITERITEMS}]}, CONTENT_MAP)
    assert gh.run(["--config", cfg_path]) == 0
    row = _db_row(cfg_path, "org/flag")
    assert row["status"] == "HARVESTED_EMPTY"
    assert json.loads(row["schema_json"])["version_bump_purged_to_zero"] is True

    # --revise: the v2 quarantine drains, reintegration re-records
    # HARVESTED — the zero-contribution claim is invalidated...
    monkeypatch.setattr(
        gh, "HfApi",
        lambda: pytest.fail("--revise must not construct the Hub client"),
    )
    assert gh.run(["--config", cfg_path, "--revise"]) == 0
    row = _db_row(cfg_path, "org/flag")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 1
    payload = json.loads(row["schema_json"])
    assert "version_bump_purged_to_zero" not in payload
    # ...but the v2 scan scalars persist (documented distinction).
    assert payload["rows_scanned"] == 1
    assert payload["rows_scanned"] <= v1_scanned + 1  # sanity: scan counters are real
    # And the manifest entry reflects the cleared flag.
    manifest = json.loads(
        (tmp_path / "out-flag" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    entry = manifest["datasets"][0]
    assert "version_bump_purged_to_zero" not in entry
    assert entry["records_saved"] == 1
    # The scan_semantics note documents exactly this distinction.
    assert "PERSIST" in manifest["scan_semantics"]
    assert "CLEARED" in manifest["scan_semantics"]


# ===================== R-6(e)/R-10: codemod parity guard


def test_codemod_skips_attribute_position_qualifiers():
    """[carried R-6 audit (e)] x.np.bool / self.np.int: the qualifier
    sits in ATTRIBUTE position, which the R-7 AST detector never flags
    (node.value is ast.Attribute, not ast.Name) — the codemod must
    skip them too. Detector/codemod parity on both sides of the
    guard, plus the unguarded positive control."""
    nested = "def f(obj):\n    return obj.np.bool\n"
    revised, rules = gh._rewrite_deprecated_code(nested)
    assert revised == nested and rules == []

    nested_self = "def g(x):\n    return self.np.int if x else 0\n"
    revised_self, rules_self = gh._rewrite_deprecated_code(nested_self)
    assert revised_self == nested_self and rules_self == []

    # The detector side of the parity: attribute-position qualifiers are
    # fresh, so nothing would ever queue these records anyway.
    assert gh.check_freshness({"full_code": nested}, "python") == (True, [])
    assert gh.check_freshness({"full_code": nested_self}, "python") == (True, [])

    # Positive controls: plain NAME position still rewrites.
    plain = "def h():\n    import numpy as np\n    return np.bool\n"
    revised_plain, rules_plain = gh._rewrite_deprecated_code(plain)
    assert "np.bool" not in revised_plain
    assert rules_plain == ["np.bool->bool"]
    assert gh.check_freshness({"full_code": plain}, "python")[0] is False


# ===================== R-6(c): crash-torn .tmp sweep


def test_sweep_removes_crash_tmp_files_both_classes(tmp_path, monkeypatch):
    """The start-of-category sweep removes EVERY crash-torn temp file
    in the category's staging tree — corpus .jsonl.tmp, quarantine
    .jsonl.tmp AND the .corrupt.tmp variant of the hygiene writer —
    reporting one bounded staging_warnings entry per class dir. Safe
    by construction: runs are serialized by the lockfile and the
    coordinator is the only writer thread."""
    items = [_DS("org/sw", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/sw": [{"content": CODE_A}]}
    cfg = _global_cfg(tmp_path, "sweep")
    _patch_harvest(monkeypatch, items, streams, RAW_MAP)

    out_dir = tmp_path / "out-sweep" / "python"
    staging = out_dir / "staging"
    quarantine = staging / "quarantine"
    quarantine.mkdir(parents=True)
    (staging / "stem__deadbeef01@sha-old.jsonl.tmp").write_text("{torn", encoding="utf-8")
    (quarantine / "stem__deadbeef02@sha-old.jsonl.tmp").write_text("{torn", encoding="utf-8")
    (quarantine / "stem__deadbeef03@sha-old.jsonl.corrupt.tmp").write_text("torn", encoding="utf-8")

    db = HarvesterStateDB(cfg["state_db"])
    try:
        summary = harvest_category(
            "python", {"search_query": "q", "modality": "code"}, cfg, _API(items), db,
            dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
        )
    finally:
        db.close()

    assert list(staging.glob("*.tmp")) == []
    assert list(quarantine.glob("*.tmp")) == []
    sweep_warnings = [w for w in summary["staging_warnings"] if "swept" in w]
    assert len(sweep_warnings) == 2  # one per class dir (staging, quarantine)
    assert all("crash-torn temp file(s)" in w for w in sweep_warnings)


def test_run_sweeps_crash_torn_manifest_tmp(tmp_path, monkeypatch, capsys):
    """The manifest's own .tmp (output-root level, invisible to the
    per-category staging sweep) is removed at run start under the
    lock, with one warning line."""
    items = [_DS("org/a", "sha1", "2026-01-01", card_data={"license": "mit"})]
    _patch_harvest(monkeypatch, items, {"org/a": [{"content": CODE_A}]}, RAW_MAP)
    cfg = _global_cfg(tmp_path, "mtmp")
    cfg_path = _write_config(tmp_path, cfg)
    out_root = tmp_path / "out-mtmp"
    out_root.mkdir(parents=True)
    (out_root / "harvest_manifest.json.tmp").write_text("{torn", encoding="utf-8")

    assert gh.run(["--config", cfg_path]) == 0
    assert not (out_root / "harvest_manifest.json.tmp").exists()
    assert "swept crash-torn manifest temp file" in capsys.readouterr().out


# ===================== R-11(a)/G4: summary scalars


def test_summary_carries_max_chars_and_freshness_strategy(tmp_path, monkeypatch):
    """G4 closure: the per-category harvest summary (and therefore the
    manifest, which rides it verbatim) carries the two config-derived
    knobs a consumer cannot otherwise see — the seq_len-derived
    max_chars budget and the RESOLVED freshness strategy name,
    passthrough included (an operator can finally tell from the
    manifest that sympy/factual categories skip freshness checking)."""
    items = [_DS("org/g4", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/g4": [{"content": CODE_A}]}
    cfg = _global_cfg(tmp_path, "g4")
    cfg_path = _write_config(
        tmp_path, cfg,
        categories={
            "python": {"search_query": "q", "modality": "code", "seq_len": 256,
                       "verifier": "python_ast_exec"},
            "physics": {"search_query": "q2", "modality": "science_qa", "seq_len": 300,
                        "verifier": "sympy_symbolic"},
        },
    )
    _patch_harvest(monkeypatch, items, streams, RAW_MAP)
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(RAW_MAP))

    assert gh.run(["--config", cfg_path]) == 0
    manifest = json.loads((tmp_path / "out-g4" / "harvest_manifest.json").read_text(encoding="utf-8"))
    by_cat = {s["category"]: s for s in manifest["categories"]}
    assert by_cat["python"]["max_chars"] == 1024  # seq_len 256 * 4
    assert by_cat["python"]["freshness_strategy"] == "python_ast"
    assert by_cat["physics"]["max_chars"] == 1200  # seq_len 300 * 4
    assert by_cat["physics"]["freshness_strategy"] == "passthrough"  # G4 made visible


# ===================== R-11(e): license_missing_policy visibility


def test_license_missing_policy_absent_warns_present_never(tmp_path, monkeypatch, capsys):
    """DEFAULT-BOTH stays valid (a missing key is legal), but the
    permissive default is now VISIBLE: one warning line at harvest
    start when license_missing_policy is absent; a PRESENT key (either
    value) never warns."""
    items = [_DS("org/lw", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/lw": [{"content": CODE_A}]}
    _patch_harvest(monkeypatch, items, streams, RAW_MAP)

    cfg_absent = _global_cfg(tmp_path, "lw1", with_license_keys=False)
    path_absent = _write_config(tmp_path, cfg_absent, name="absent.yaml")
    assert gh.run(["--config", path_absent]) == 0
    out = capsys.readouterr().out
    assert "license_missing_policy absent" in out
    assert "defaulting to 'allow'" in out

    cfg_present = _global_cfg(tmp_path, "lw2", with_license_keys=False)
    cfg_present["license_missing_policy"] = "allow"
    path_present = _write_config(tmp_path, cfg_present, name="present.yaml")
    assert gh.run(["--config", path_present]) == 0
    assert "license_missing_policy absent" not in capsys.readouterr().out


# ===================== R-13(a): reason cap


def test_parse_schema_map_reason_capped():
    """The R-13 residual, closed: a pathological reason string is
    capped at _REASON_MAX_CHARS with a visible truncation marker
    BEFORE it can reach a cache row or a schema_json recording; short
    canonical reasons pass through untouched."""
    long_reason = "r" * 600
    raw = json.dumps({"accept": True, "reason": long_reason, "target_col": "c"})
    parsed = gh.parse_schema_map(raw, ["c"])
    assert len(parsed["reason"]) == gh._REASON_MAX_CHARS + len("...[truncated]")
    assert parsed["reason"].endswith("...[truncated]")

    short = gh.parse_schema_map(
        json.dumps({"accept": True, "reason": "fine", "target_col": "c"}), ["c"]
    )
    assert short["reason"] == "fine"


# ===================== R-14(a): seam witness pair (BINDING)


def test_run_owned_seams_rewritten_stickily_within_the_test(tmp_path, monkeypatch):
    """Half one of the witness pair (the documented STICKY
    INHERITANCE, pinned positively): a real run(--workers 4,
    --no-schema-cache) with a verifier-carrying config rewrites ALL
    THREE run()-owned globals — the parallelism settings, the
    freshness strategy table, and the cache-bypass switch — and those
    values hold for the REST OF THIS TEST. The suite-wide conftest
    fixture restores them at teardown; the NEXT test (the witness)
    proves it."""
    items = [_DS("org/w", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/w": [{"content": CODE_A}]}
    cfg = _global_cfg(tmp_path, "w4")
    cfg_path = _write_config(
        tmp_path, cfg,
        categories={"python": {"search_query": "q", "modality": "code",
                               "verifier": "factual_qa"}},
    )
    _patch_harvest(monkeypatch, items, streams, RAW_MAP)

    assert gh.run(["--config", cfg_path, "--workers", "4", "--no-schema-cache"]) == 0
    # Sticky within the test (module :675-689 documents exactly this):
    # all THREE run()-owned globals hold this run's values until a later
    # entry rewrites them — or the conftest snapshot restores them.
    assert gh.RUN_PARALLEL_SETTINGS["workers"] == 4
    assert gh.FRESHNESS_STRATEGIES["python"] == "passthrough"
    assert gh.SCHEMA_CACHE_READS_ENABLED is False


def test_witness_direct_caller_sees_serial_baseline_after_run(tmp_path, monkeypatch):
    """Half two — the PERMANENT cross-file witness (carried R-14 audit
    (a)): after any earlier test's run(--workers 4) (the test above in
    this file, or r14's speed test in full-suite order), a DIRECT
    caller sees the import-time serial baseline — all three run()-owned
    globals restored by the conftest snapshot, no pool constructed.
    Before the R-16 conftest fixture this test inherited workers=4 and
    constructed pools (the r12/r13 dirty-table leak class, reproduced
    by the auditor)."""
    assert gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}
    assert gh.FRESHNESS_STRATEGIES == gh._FRESHNESS_STRATEGY_DEFAULTS
    assert gh.SCHEMA_CACHE_READS_ENABLED is True

    constructed: List[int] = []
    real_pool = gh.ThreadPoolExecutor

    def counting_pool(max_workers: int = 1):
        constructed.append(max_workers)
        return real_pool(max_workers=max_workers)

    monkeypatch.setattr(gh, "ThreadPoolExecutor", counting_pool)
    items = [_DS("org/direct", "sha1", "2026-01-01", card_data={"license": "mit"})]
    gh.fetch_top_datasets(_API(items), "q", 5)
    assert constructed == []  # serial inline: the direct caller built no pool


# ===================== R-15(a): records_saved recount edges


def _queue_file(out_dir: Path, ds_id: str, sha: str, code: str) -> Path:
    path = gh._quarantine_staging_path(out_dir, ds_id, sha)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "domain": "python",
        "header": "",
        "full_code": code,
        "unit_tests": [],
        "source_dataset": ds_id,
        "sha": sha,
        "harvested_at": "2026-01-01T00:00:00+00:00",
    }
    gh._atomic_write_jsonl(path, [record])
    return path


def test_reintegration_re_record_records_saved_single_record(tmp_path, monkeypatch):
    """The normal reintegration edge (the second of the two +1 edges
    the R-15 audit named): ONE stale record, one --revise pass, no
    crash — the re-recorded row's records_saved is exactly the
    present-in-corpus count (1), the ratified meaning."""
    cfg = _global_cfg(tmp_path, "one")
    cfg_path = _write_config(tmp_path, cfg)
    items = [_DS("org/one", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/one": [{"content": STALE_ITERITEMS}]}
    _patch_harvest(monkeypatch, items, streams, CONTENT_MAP)
    assert gh.run(["--config", cfg_path]) == 0
    row = _db_row(cfg_path, "org/one")
    assert row["status"] == "HARVESTED_EMPTY" and row["quarantined"] == 1

    monkeypatch.setattr(
        gh, "HfApi",
        lambda: pytest.fail("--revise must not construct the Hub client"),
    )
    assert gh.run(["--config", cfg_path, "--revise"]) == 0
    row = _db_row(cfg_path, "org/one")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 1


def test_recount_dedups_cross_file_content(tmp_path):
    """The cross-file +1 edge (carried R-6 audit (b)): the same content
    sha physically staged in TWO datasets' files materializes ONCE
    (compaction's global first-seen rule) — the re-recorded
    records_saved must equal that materialization, never the per-file
    double-see of the pre-R-16 pass-start scan."""
    out_dir = tmp_path / "out" / "python"
    staging = out_dir / "staging"
    staging.mkdir(parents=True)
    shared = CODE_A
    shared_sha = gh._content_sha256(shared)
    # Two files, same content; sorted enumeration makes org/aaa's file
    # the first-seen owner — org/bbb's copy never materializes.
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(out_dir, "org/aaa", "sha1"),
        [{"full_code": shared, "source_dataset": "org/aaa", "sha": "sha1",
          "harvested_at": "t"}],
    )
    gh._atomic_write_jsonl(
        gh._corpus_staging_path(out_dir, "org/bbb", "sha1"),
        [{"full_code": shared, "source_dataset": "org/bbb", "sha": "sha1",
          "harvested_at": "t"}],
    )
    _queue_file(out_dir, "org/bbb", "sha2", STALE_ITERITEMS)

    db = HarvesterStateDB(str(tmp_path / "state.db"))
    try:
        db.record_result("org/bbb", "python", "downloads", "sha1", "2026-01-01",
                         "HARVESTED_EMPTY", quarantined=1)
        db.claim_category_occurrence(shared_sha, "python", "org/aaa")
        summary = gh.revise_category(
            "python",
            {"output_dir": str(tmp_path / "out"), "eval_holdout_ratio": 0.25},
            db,
        )
        assert summary["revised_records"] == 1
        row = db.dataset_row("org/bbb", "python")
        assert row["status"] == "HARVESTED"
        # Pre-fix formula: corpus_counts[bbb]=1 (per-file saw the shared
        # content) + new_count=1 -> 2. Recount: compaction materializes
        # the shared content for org/aaa and ONLY the revised record for
        # org/bbb -> 1.
        assert row["records_saved"] == 1
    finally:
        db.close()


# ===================== L-5: ensure_ascii=False + newline-exact readers


def test_unicode_record_round_trips_staging_and_compaction(tmp_path):
    """L-5 route (a), end to end: a record whose full_code embeds raw
    U+2028 (LINE SEPARATOR) and U+0085 (NEL) plus non-ASCII prose is
    written ensure_ascii=False (the raw bytes land in the file, not
    \\u2028 escapes) and read back as ONE record by every reader —
    _read_jsonl's newline-exact re.split replaces the splitlines()
    model that would have shredded the line mid-record."""
    rec = {
        "domain": "python",
        "header": "Funktionfläche\u2028berechnen",
        "full_code": CODE_WITH_UNICODE,
        "unit_tests": [],
        "source_dataset": "org/uni",
        "sha": "sha1",
        "harvested_at": "t",
    }
    assert "\u2028" in rec["header"]  # the hazard is real in this payload

    out_dir = tmp_path / "out" / "python"
    staging_path = gh._corpus_staging_path(out_dir, "org/uni", "sha1")
    gh._atomic_write_jsonl(staging_path, [rec])

    raw_bytes = staging_path.read_bytes()
    # ensure_ascii=False: the separator is its own UTF-8 bytes (E2 80 A8),
    # not the six-character escape sequence.
    assert "\u2028".encode("utf-8") in raw_bytes
    assert b"\\u2028" not in raw_bytes
    # Non-vacuity: the PRE-R-16 reader model (str.splitlines) really
    # would have shredded this one-line file mid-record — the shipped
    # newline-exact reader must not.
    assert len(raw_bytes.decode("utf-8").splitlines()) > 1

    # The shipped reader: ONE record, byte-identical content.
    staged = gh._read_jsonl(staging_path)
    assert len(staged) == 1
    assert staged[0] == rec

    # Compaction materializes it intact into the split files, and the
    # content hash (of the TEXT, not file bytes) is stable across the
    # write — split ownership never reshuffles on the L-5 switch.
    db = HarvesterStateDB(str(tmp_path / "state-uni.db"))
    try:
        gh._compact_category(out_dir, "python", db, 0.25)
    finally:
        db.close()
    materialized = gh._read_jsonl(out_dir / "train.jsonl") + gh._read_jsonl(out_dir / "eval.jsonl")
    assert len(materialized) == 1
    assert materialized[0] == rec
    assert gh._content_sha256(materialized[0]["full_code"]) == gh._content_sha256(rec["full_code"])


def test_strict_reader_and_corrupt_hygiene_newline_exact(tmp_path):
    """The other two converted readers: _read_jsonl_strict and the
    .corrupt merge both split ONLY on the three newline forms — a
    U+2028-bearing torn line stays ONE preserved line, and a
    U+2028-bearing valid record stays one record."""
    path = tmp_path / "weird.jsonl"
    valid = json.dumps({"full_code": "x = 'a\u2028b'\n", "source_dataset": "org/w"},
                       ensure_ascii=False)
    path.write_text(valid + "\n" + "{{torn\n", encoding="utf-8")
    records, torn = gh._read_jsonl_strict(path)
    assert len(records) == 1 and records[0]["full_code"] == "x = 'a\u2028b'\n"
    assert torn == ["{{torn"]

    # And the .corrupt merge preserves a U+2028-bearing torn line as
    # one line (the pre-R-16 splitlines read shredded it).
    warning = gh._quarantine_torn_lines(path, ["{bad \u2028 line"])
    assert "moved 1 corrupt line(s)" in warning
    corrupt_path = path.with_name(path.name + ".corrupt")
    merged = [
        line
        for line in corrupt_path.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]
    assert merged == ["{bad \u2028 line"]


# ===================== module surface pins


def test_harvester_version_bumped():
    """The version marker names the current code state; r6's literal pin
    moves with it in the same change. LIVE-8 = the P0/P1 remediation
    (revision pinning, split-role policy, export gate, stream
    isolation, composite cache fingerprint). live10 = SRC-RETIRE-1 (the
    --retire-source exclusion lever + retired_sources ledger). live12 =
    DEFER-UNVERIFIED-1 (the --defer-source recoverable deferral lever +
    deferred_sources ledger, schema v10). live13 = HARDEN-1 (exclusion-
    ledger durability at the _compact_category materialization boundary:
    retired/deferred (dataset, category) staging records are filtered
    before dedup/split/presence/view writes; no schema change). live14 =
    HARDEN-2 (archive-first --defer-source write order: read-only strip
    planning, archive + provenance durable BEFORE any view rewrite, the
    deferred_sources row last, and orphan-provenance ledger recovery
    after a strip-before-ledger crash; no schema change)."""
    assert gh.HARVESTER_VERSION == "0.9.0-exec1b1"


def test_dataset_revision_tmp_sweep_helper_exists():
    """Structural anchor for the sweep helper's contract (both class
    dirs, *.tmp only, warnings bounded)."""
    warnings = gh._sweep_crash_tmp_files(Path("definitely/not/there"))
    assert warnings == []


def test_purge_own_tmp_branch_still_covers_crash_leftovers(tmp_path):
    """Coverage honesty for the R-2 purge's OWN .jsonl.tmp branch: the
    R-16 start-of-category sweep now removes crash leftovers BEFORE a
    row loop can reach the purge (r15's orphan-tmp test reaches the
    sweep instead since the change), so this unit drives the purge
    DIRECTLY — a torn .tmp of this dataset's superseded revision is
    still swept by the mid-run purge when one somehow survives to that
    point (belt and braces; the sweep is the primary)."""
    out_dir = tmp_path / "out" / "python"
    staging = out_dir / "staging"
    quarantine = staging / "quarantine"
    quarantine.mkdir(parents=True)
    stem = gh._staging_stem("org/py")
    (staging / f"{stem}@sha-old.jsonl").write_text("{}", encoding="utf-8")
    (staging / f"{stem}@sha-old.jsonl.tmp").write_text("{torn", encoding="utf-8")
    (quarantine / f"{stem}@sha-old.jsonl").write_text("{}", encoding="utf-8")

    gh._purge_superseded_staging(out_dir, "org/py", "sha1")

    assert list(staging.glob(f"{stem}@*.jsonl")) == []
    assert list(staging.glob(f"{stem}@*.jsonl.tmp")) == []
    assert list(quarantine.glob(f"{stem}@*.jsonl")) == []
