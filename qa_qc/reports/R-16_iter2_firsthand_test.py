"""R-16 iteration 2 — QAQC adversarial firsthand reproduction (compensation 4).

Independent verifier script. Runs against the CURRENT (R-16) working tree only.
These cases ATTACK the implementation with negative edges the shipped
tests/test_remediation_r16.py does not already pin, satisfying the
INDEPENDENCE-SUBSTITUTION adversarial duty (handoff §1.1):

  - lock released on the FAILURE exit path (rc 1), not only success/stale
  - a FRESH lock with a dead pid still refuses (age-based policy, not pid-based)
  - exit-code matrix (0 / 1 / 2) across success / failure / held / recovery
  - --recover and the read-only recovery ops preserve staging BYTES (sha256)
  - zero-to-zero purge precision via a REJECTION v1 (shipped uses GEMMA_ERROR)
  - codemod parity on deeper attribute chains (o.a.b.np.bool / x.numpy.int)
  - the .tmp sweep removes torn temps WITHOUT destroying live records
    (a live corpus-staging record survives compaction into train/eval)
  - U+2029 round-trip (shipped pins U+2028 + U+0085)
  - records_saved cross-file dedup with THREE sharing datasets
  - the run()-owned seam snapshot/restore witness pair (in-script)

No network; the `datasets` package is never imported. UTF-8 / LF.
Run: python -m pytest qa_qc/reports/R-16_iter2_firsthand_test.py -q -rA
"""

import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

CODE_A = "def add(a, b):\n    \"\"\"Add two numbers.\"\"\"\n    return a + b\n"
STALE_ITERITEMS = "def legacy(df):\n    return list(df.iteritems())\n"

QA_MAP = {
    "accept": True, "reason": "clean paired QA rows", "header_col": "question",
    "target_col": "answer", "test_col": None, "is_raw_code_file": False,
}
RAW_MAP = dict(QA_MAP, target_col="content", is_raw_code_file=True)
CONTENT_MAP = dict(QA_MAP, header_col=None, target_col="content", is_raw_code_file=False)
REJECT_MAP = dict(CONTENT_MAP, accept=False, reason="irrelevant image-only dataset")


@pytest.fixture(autouse=True)
def _pin_builtin_world_and_restore_seams():
    """tests/conftest.py does not reach outside tests/; reproduce its two
    guarantees here so this standalone module is order-independent."""
    mp = pytest.MonkeyPatch()
    mp.setattr(gh, "HAS_FRESHNESS_AUDITOR", False)
    par = dict(gh.RUN_PARALLEL_SETTINGS)
    fresh = dict(gh.FRESHNESS_STRATEGIES)
    cache = gh.SCHEMA_CACHE_READS_ENABLED
    yield
    gh.RUN_PARALLEL_SETTINGS.clear()
    gh.RUN_PARALLEL_SETTINGS.update(par)
    gh.FRESHNESS_STRATEGIES.clear()
    gh.FRESHNESS_STRATEGIES.update(fresh)
    gh.SCHEMA_CACHE_READS_ENABLED = cache
    mp.undo()


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    card_data: Any = None


class _API:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _llm(schema_map: Optional[Dict[str, Any]] = None) -> Any:
    def llm(**kwargs: Any) -> Dict[str, Any]:
        return dict(schema_map or QA_MAP)
    return llm


def _global_cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5, "max_samples_per_dataset": 50, "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"state-{tag}.db"),
        "license_missing_policy": "allow", "license_allowlist": ["mit"],
        "local_llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1", "api_key": "k"},
    }


def _write_config(tmp_path: Path, cfg: Dict[str, Any],
                  categories: Optional[Dict[str, Any]] = None, name: str = "cfg.yaml") -> str:
    doc = {"harvester": cfg, "categories": categories if categories is not None
           else {"python": {"search_query": "python code", "modality": "code"}}}
    path = tmp_path / name
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return str(path)


def _patch_harvest(monkeypatch, items, streams, schema_map=None) -> None:
    monkeypatch.setattr(gh, "HfApi", lambda: _API(items))
    monkeypatch.setattr(gh, "hf_load_dataset",
                        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])))
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(schema_map))


def _db_row(cfg_path: str, ds_id: str, category: str = "python") -> Optional[Dict[str, Any]]:
    cfg = yaml.safe_load(Path(cfg_path).read_text(encoding="utf-8"))["harvester"]
    db = HarvesterStateDB(cfg["state_db"])
    try:
        return db.dataset_row(ds_id, category)
    finally:
        db.close()


def _tree_hashes(root: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _drive_to_yield_exhausted(cfg_path, monkeypatch, items, streams) -> None:
    """Three same-version all-quarantine recordings dead-letter the dataset
    at YIELD_EXHAUSTED (the R-5 cap). CONTENT_MAP (generic, non-slicing) is
    REQUIRED here: the 2-line STALE_ITERITEMS payload rides normalize_row's
    GENERIC path and routes to quarantine. RAW_MAP's 4-line slicing window
    would silently DROP a 2-3 line record (-> HARVESTED_EMPTY, quarantined=0,
    NO quarantine staging), which is exactly the fixture error the first
    battery run exposed. See the shipped CONTENT_MAP comment in
    tests/test_remediation_r16.py."""
    _patch_harvest(monkeypatch, items, streams, CONTENT_MAP)
    for _ in range(3):
        assert gh.run(["--config", cfg_path]) == 0


# ---------------------------------------------------------------- item 1: lock


def test_lock_released_on_failure_exit_path(tmp_path, monkeypatch):
    """All rank sources fail -> rc 1, and the lock is STILL released (the
    shipped suite pins release on success/stale only)."""
    class _AllFail:
        def list_datasets(self, search=None, sort=None, limit=None, expand=None):
            raise RuntimeError("429 outage")

    monkeypatch.setattr(gh, "HfApi", lambda: _AllFail())
    monkeypatch.setattr(gh, "hf_load_dataset",
                        lambda ds_id, split="train", streaming=True: iter([{"content": CODE_A}]))
    monkeypatch.setattr(gh, "ask_gemma_schema_map", _llm(CONTENT_MAP))
    cfg = _global_cfg(tmp_path, "failrel")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)

    assert gh.run(["--config", cfg_path]) == 1
    assert not lock_path.exists()


def test_fresh_lock_with_dead_pid_still_refuses(tmp_path, monkeypatch):
    """Stale recovery is AGE-based, not pid-based: a fresh lock whose holder
    pid is dead still blocks a second instance (no liveness probe shortcut)."""
    monkeypatch.setattr(gh, "HfApi",
                        lambda: pytest.fail("HfApi must not be constructed when lock held"))
    cfg = _global_cfg(tmp_path, "deadpid")
    cfg_path = _write_config(tmp_path, cfg)
    lock_path = gh._run_lock_path(cfg)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    holder = {"pid": 999999, "mode": "harvest", "started_at": "2026-11-29T00:00:00+00:00"}
    lock_path.write_text(json.dumps(holder), encoding="utf-8")

    assert gh.run(["--config", cfg_path]) == gh.RUN_EXIT_LOCKED == 2
    assert json.loads(lock_path.read_text(encoding="utf-8")) == holder
    assert not (tmp_path / "state-deadpid.db").exists()


def test_exit_code_matrix(tmp_path, monkeypatch, capsys):
    """0 success / 1 category failure / 2 held; recovery no-ops and --unlock
    (incl. idempotent) are 0."""
    items = [_DS("org/a", "sha1", "2026-01-01", card_data={"license": "mit"})]
    _patch_harvest(monkeypatch, items, {"org/a": [{"content": CODE_A}]}, RAW_MAP)

    cfg_ok = _global_cfg(tmp_path, "ok")
    p_ok = _write_config(tmp_path, cfg_ok, name="ok.yaml")
    assert gh.run(["--config", p_ok]) == 0

    cfg_h = _global_cfg(tmp_path, "held")
    p_h = _write_config(tmp_path, cfg_h, name="held.yaml")
    lp = gh._run_lock_path(cfg_h)
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text(json.dumps({"pid": 7, "mode": "harvest"}), encoding="utf-8")
    assert gh.run(["--config", p_h]) == 2

    cfg_u = _global_cfg(tmp_path, "unl")
    p_u = _write_config(tmp_path, cfg_u, name="unl.yaml")
    lp_u = gh._run_lock_path(cfg_u)
    lp_u.parent.mkdir(parents=True, exist_ok=True)
    lp_u.write_text(json.dumps({"pid": 1}), encoding="utf-8")
    assert gh.run(["--config", p_u, "--unlock"]) == 0
    assert not lp_u.exists()
    assert gh.run(["--config", p_u, "--unlock"]) == 0  # idempotent

    cfg_r = _global_cfg(tmp_path, "rec")
    p_r = _write_config(tmp_path, cfg_r, name="rec.yaml")
    assert gh.run(["--config", p_r, "--recover", "org/none"]) == 0
    assert gh.run(["--config", p_r, "--list-deadletters"]) == 0


# ---------------------------------------------------------------- item 2: recovery


def test_recover_preserves_staging_bytes_and_is_idempotent(tmp_path, monkeypatch, capsys):
    items = [_DS("org/dead", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/dead": [{"content": STALE_ITERITEMS}]}
    cfg = _global_cfg(tmp_path, "recbytes")
    cfg_path = _write_config(tmp_path, cfg)
    _drive_to_yield_exhausted(cfg_path, monkeypatch, items, streams)
    assert _db_row(cfg_path, "org/dead")["status"] == "YIELD_EXHAUSTED"

    staging_root = tmp_path / "out-recbytes" / "python" / "staging"
    before = _tree_hashes(staging_root)
    assert before, "expected quarantine staging to exist"

    monkeypatch.setattr(gh, "HfApi",
                        lambda: pytest.fail("--recover must not construct the Hub client"))
    assert gh.run(["--config", cfg_path, "--recover", "org/dead", "--category", "python"]) == 0
    assert "RECOVERED org/dead: deleted 1 state row(s)" in capsys.readouterr().out
    assert _tree_hashes(staging_root) == before  # byte-identical, not merely same names

    db = HarvesterStateDB(cfg["state_db"])
    try:
        assert db.needs_harvest("org/dead", "python", "sha1", "2026-01-01") is True
    finally:
        db.close()
    assert gh.run(["--config", cfg_path, "--recover", "org/dead"]) == 0
    assert "nothing to do" in capsys.readouterr().out


def test_readonly_recovery_ops_preserve_staging_bytes(tmp_path, monkeypatch):
    items = [_DS("org/dead", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/dead": [{"content": STALE_ITERITEMS}]}
    cfg = _global_cfg(tmp_path, "ro")
    cfg_path = _write_config(tmp_path, cfg)
    _drive_to_yield_exhausted(cfg_path, monkeypatch, items, streams)
    staging_root = tmp_path / "out-ro" / "python" / "staging"
    before = _tree_hashes(staging_root)
    assert before, "expected quarantine staging to exist (non-vacuity)"

    assert gh.run(["--config", cfg_path, "--list-deadletters"]) == 0
    assert _tree_hashes(staging_root) == before
    assert gh.run(["--config", cfg_path, "--clear-schema-cache"]) == 0
    assert _tree_hashes(staging_root) == before


# ---------------------------------------------------------------- item 4: purge precision


def test_zero_to_zero_via_rejection_v1_never_flags_purge(tmp_path, monkeypatch):
    """v1 REJECTED_BY_GEMMA (no staging ever, unlike the shipped GEMMA_ERROR
    case); v2 accepted-but-all-oversize with a forced fresh verdict
    (--no-schema-cache, so the cached rejection cannot re-serve) -> zero
    staged, version change, NO superseded corpus staging -> no purge flag."""
    items = [_DS("org/rej", "sha1", "2026-01-01", card_data={"license": "mit"})]
    cfg = _global_cfg(tmp_path, "rejz2z")
    cfg_path = _write_config(tmp_path, cfg)

    _patch_harvest(monkeypatch, items, {"org/rej": [{"content": CODE_A}]}, REJECT_MAP)
    assert gh.run(["--config", cfg_path]) == 0
    assert _db_row(cfg_path, "org/rej")["status"] == "REJECTED_BY_GEMMA"

    items[0] = _DS("org/rej", "sha2", "2026-02-01", card_data={"license": "mit"})
    _patch_harvest(monkeypatch, items, {"org/rej": [{"content": "x" * 2000}]}, CONTENT_MAP)
    assert gh.run(["--config", cfg_path, "--no-schema-cache"]) == 0
    row = _db_row(cfg_path, "org/rej")
    assert row["status"] == "HARVESTED_EMPTY"
    assert "version_bump_purged_to_zero" not in json.loads(row["schema_json"])


# ---------------------------------------------------------------- item 6: codemod parity


def test_codemod_skips_deeper_attribute_chains():
    for nested in ("def f(o):\n    return o.a.b.np.bool\n",
                   "def g(x):\n    return x.numpy.int\n"):
        revised, rules = gh._rewrite_deprecated_code(nested)
        assert revised == nested and rules == []
        assert gh.check_freshness({"full_code": nested}, "python") == (True, [])
    plain = "def h():\n    import numpy as np\n    return np.int\n"
    revised, rules = gh._rewrite_deprecated_code(plain)
    assert "np.int" not in revised and rules == ["np.int->int"]
    assert gh.check_freshness({"full_code": plain}, "python")[0] is False


# ---------------------------------------------------------------- item 3: .tmp sweep


def test_sweep_removes_torn_tmp_but_preserves_live_staging(tmp_path, monkeypatch):
    items = [_DS("org/sw", "sha1", "2026-01-01", card_data={"license": "mit"})]
    streams = {"org/sw": [{"content": CODE_A}]}
    cfg = _global_cfg(tmp_path, "sweeplive")
    _patch_harvest(monkeypatch, items, streams, RAW_MAP)

    out_dir = tmp_path / "out-sweeplive" / "python"
    staging = out_dir / "staging"
    quarantine = staging / "quarantine"
    quarantine.mkdir(parents=True)
    # A LIVE (fully-written) corpus-staging record for a dataset OUTSIDE this
    # run's harvest set. Staging is a transient intake: a successful category
    # pass COMPACTS corpus staging into train/eval. The contract is therefore
    # NOT "the .jsonl file stays in staging" but "the crash-torn .tmp sweep
    # never destroys live data". Plant it canonically and assert survival.
    live = gh._corpus_staging_path(out_dir, "org/live", "sha-live")
    live_rec = {"domain": "python", "header": "", "full_code": CODE_A,
                "unit_tests": [], "source_dataset": "org/live", "sha": "sha-live",
                "harvested_at": "t"}
    gh._atomic_write_jsonl(live, [live_rec])
    (staging / "stem__deadbeef01@sha-old.jsonl.tmp").write_text("{torn", encoding="utf-8")
    (quarantine / "stem__deadbeef02@sha-old.jsonl.tmp").write_text("{torn", encoding="utf-8")
    (quarantine / "stem__deadbeef03@sha-old.jsonl.corrupt.tmp").write_text("torn", encoding="utf-8")

    db = HarvesterStateDB(cfg["state_db"])
    try:
        harvest_category("python", {"search_query": "q", "modality": "code"}, cfg, _API(items), db,
                         dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])))
    finally:
        db.close()

    # The sweep removed every crash-torn temp in BOTH class dirs...
    assert list(staging.glob("*.tmp")) == []
    assert list(quarantine.glob("*.tmp")) == []
    # ...and the LIVE record was NOT destroyed: it survives either intact in
    # staging or (the expected lifecycle) materialized by compaction into the
    # corpus. Failing BOTH would mean the sweep ate live data — a real defect.
    corpus = gh._read_jsonl(out_dir / "train.jsonl") + gh._read_jsonl(out_dir / "eval.jsonl")
    in_corpus = [r for r in corpus if r.get("source_dataset") == "org/live"]
    survived_in_corpus = len(in_corpus) == 1 and in_corpus[0]["full_code"] == CODE_A
    survived_in_staging = live.exists() and gh._read_jsonl(live) == [live_rec]
    assert survived_in_corpus or survived_in_staging, "live record destroyed (data loss)"
    # The torn temps never materialized as records.
    assert all("{torn" not in json.dumps(r) for r in corpus)


# ---------------------------------------------------------------- item 5: U+2029


def test_u2029_record_round_trips_staging_and_compaction(tmp_path):
    code = ("def area(r):\n    \"\"\"sep \u2029 nel \u0085 ls \u2028 end.\"\"\"\n"
            "    import math\n    return math.pi * r * r\n")
    rec = {"domain": "python", "header": "h\u2029x", "full_code": code, "unit_tests": [],
           "source_dataset": "org/u29", "sha": "sha1", "harvested_at": "t"}
    out_dir = tmp_path / "out" / "python"
    staging_path = gh._corpus_staging_path(out_dir, "org/u29", "sha1")
    gh._atomic_write_jsonl(staging_path, [rec])
    raw = staging_path.read_bytes()
    assert "\u2029".encode("utf-8") in raw and b"\\u2029" not in raw
    assert len(raw.decode("utf-8").splitlines()) > 1  # splitlines would shred it
    staged = gh._read_jsonl(staging_path)
    assert len(staged) == 1 and staged[0] == rec
    db = HarvesterStateDB(str(tmp_path / "state-u29.db"))
    try:
        gh._compact_category(out_dir, "python", db, 0.25)
    finally:
        db.close()
    materialized = gh._read_jsonl(out_dir / "train.jsonl") + gh._read_jsonl(out_dir / "eval.jsonl")
    assert len(materialized) == 1 and materialized[0] == rec


# ---------------------------------------------------------------- item 8: records_saved


def _queue_file(out_dir: Path, ds_id: str, sha: str, code: str) -> Path:
    path = gh._quarantine_staging_path(out_dir, ds_id, sha)
    path.parent.mkdir(parents=True, exist_ok=True)
    gh._atomic_write_jsonl(path, [{"domain": "python", "header": "", "full_code": code,
                                   "unit_tests": [], "source_dataset": ds_id, "sha": sha,
                                   "harvested_at": "2026-01-01T00:00:00+00:00"}])
    return path


def test_records_saved_dedup_three_sharing_datasets(tmp_path):
    out_dir = tmp_path / "out" / "python"
    staging = out_dir / "staging"
    staging.mkdir(parents=True)
    shared_sha = gh._content_sha256(CODE_A)
    for ds in ("org/aaa", "org/bbb", "org/ccc"):
        gh._atomic_write_jsonl(gh._corpus_staging_path(out_dir, ds, "sha1"),
                               [{"full_code": CODE_A, "source_dataset": ds, "sha": "sha1",
                                 "harvested_at": "t"}])
    _queue_file(out_dir, "org/ccc", "sha2", STALE_ITERITEMS)
    db = HarvesterStateDB(str(tmp_path / "state.db"))
    try:
        db.record_result("org/ccc", "python", "downloads", "sha1", "2026-01-01",
                         "HARVESTED_EMPTY", quarantined=1)
        db.claim_category_occurrence(shared_sha, "python", "org/aaa")
        summary = gh.revise_category("python", {"output_dir": str(tmp_path / "out"),
                                                "eval_holdout_ratio": 0.25}, db)
        assert summary["revised_records"] == 1
        row = db.dataset_row("org/ccc", "python")
        assert row["status"] == "HARVESTED"
        assert row["records_saved"] == 1  # shared content materializes once (owner aaa)
    finally:
        db.close()


# ---------------------------------------------------------------- item 7: seam witness


def test_seam_sticky_within_run(tmp_path, monkeypatch):
    items = [_DS("org/w", "sha1", "2026-01-01", card_data={"license": "mit"})]
    cfg = _global_cfg(tmp_path, "w4")
    cfg_path = _write_config(tmp_path, cfg, categories={
        "python": {"search_query": "q", "modality": "code", "verifier": "factual_qa"}})
    _patch_harvest(monkeypatch, items, {"org/w": [{"content": CODE_A}]}, RAW_MAP)
    assert gh.run(["--config", cfg_path, "--workers", "4", "--no-schema-cache"]) == 0
    assert gh.RUN_PARALLEL_SETTINGS["workers"] == 4
    assert gh.FRESHNESS_STRATEGIES["python"] == "passthrough"
    assert gh.SCHEMA_CACHE_READS_ENABLED is False


def test_seam_witness_direct_caller_sees_serial_baseline(tmp_path, monkeypatch):
    assert gh.RUN_PARALLEL_SETTINGS == {"workers": 1, "llm_timeout": 60.0}
    assert gh.FRESHNESS_STRATEGIES == gh._FRESHNESS_STRATEGY_DEFAULTS
    assert gh.SCHEMA_CACHE_READS_ENABLED is True
    constructed: List[int] = []
    real_pool = gh.ThreadPoolExecutor

    def counting_pool(max_workers: int = 1):
        constructed.append(max_workers)
        return real_pool(max_workers=max_workers)

    monkeypatch.setattr(gh, "ThreadPoolExecutor", counting_pool)
    gh.fetch_top_datasets(_API([_DS("org/direct", "sha1", "2026-01-01")]), "q", 5)
    assert constructed == []
