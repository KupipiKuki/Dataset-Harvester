"""Regression tests for remediation R-5 (retry/backoff state machine).

Covers AUDIT_REPORT findings H-1b (probe P5: error statuses retried every
run forever, no backoff, no dead-letter) and M-6 (unbounded exception text
in the status column), plus the carried R-3/R-4/R-2 auditor addenda:

- `next_eligible_at` column + SCHEMA_VERSION 2 -> 3 migration
  (PRAGMA user_version path, ALTER-based column ensure).
- Exponential backoff for transient errors (GEMMA_ERROR, LOAD_ERROR);
  EMPTY_DATASET stable until the (sha, last_modified) pair changes;
  ERROR_EXHAUSTED dead-letter after MAX_ERROR_ATTEMPTS.
- The documented interleaving decision: ONE shared consecutive-failure
  streak (attempts) across both retry families.
- Dup-aware status: HARVESTED_DUP_ONLY for healthy all-duplicate datasets
  (adopting claim_category_occurrence's bool return).
- Bounded status column (<= 64 chars, short codes, detail in schema_json).
- Dead-letter/exhausted states never purge staging (carried R-2 invariant).

No network access: ask_gemma_schema_map is monkeypatched; the `datasets`
package is never imported.
"""

import json
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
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
CODE_B = "def sub(a, b):\n    \"\"\"Subtract b from a.\"\"\"\n    return a - b\n"


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False


class _API:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None) -> List[_DS]:
        return self.items if sort == "downloads" else []


def _cfg(tmp_path: Path, tag: str) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": 50,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:9/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _patch_schema_map(monkeypatch: pytest.MonkeyPatch, schema_map: Dict[str, Any]) -> None:
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(schema_map))


def _run_harvest(
    cfg: Dict[str, Any],
    db: HarvesterStateDB,
    rows: Optional[List[Dict[str, Any]]],
    ds: _DS = None,
    category: str = "physics",
    cat_cfg: Dict[str, Any] = None,
    loader: Any = None,
) -> Dict[str, Any]:
    if ds is None:
        ds = _DS("org/ds", "shaA", "2026-01-01")
    if cat_cfg is None:
        cat_cfg = {"search_query": "physics", "modality": "text"}
    if loader is None:
        materialized = list(rows or [])
        loader = lambda ds_id, split="train", streaming=True: iter(materialized)
    return harvest_category(category, cat_cfg, cfg, _API([ds]), db, dataset_loader=loader)


def _corpus_codes(out_dir: Path) -> List[str]:
    """full_code of every materialized corpus record (train + eval)."""
    codes: List[str] = []
    for side in ("train", "eval"):
        path = out_dir / f"{side}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                codes.append(json.loads(line)["full_code"])
    return codes


def _row(db: HarvesterStateDB, ds_id: str = "org/ds", category: str = "physics") -> tuple:
    return db.conn.execute(
        "SELECT status, records_saved, attempts, next_eligible_at FROM harvested_datasets"
        " WHERE dataset_id=? AND category=?",
        (ds_id, category),
    ).fetchone()


def _expire_backoff(db: HarvesterStateDB, ds_id: str = "org/ds", category: str = "physics") -> None:
    """Forces next_eligible_at into the past (simulates elapsed backoff)."""
    db.conn.execute(
        "UPDATE harvested_datasets SET next_eligible_at = ? WHERE dataset_id=? AND category=?",
        ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(), ds_id, category),
    )
    db.conn.commit()


# --------------------------------------------- (a) probe P5: bounded, not forever


@pytest.mark.parametrize(
    "status",
    ["GEMMA_ERROR: HTTP 500", "LOAD_ERROR: gated 401", "EMPTY_DATASET"],
)
def test_probe_p5_error_status_not_reattempted_on_unchanged_sha(tmp_path, status):
    # exact probe P5 scenario: one failed recording, unchanged sha ->
    # needs_harvest must be False (backoff window / version-stable skip).
    db = _db(tmp_path, f"p5{status.split(':')[0]}")
    db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", status)
    assert db.needs_harvest("org/x", "python", "sha1", "2026-01-01") is False
    db.close()


def test_transient_error_backoff_progression_doubles_then_caps(tmp_path):
    db = _db(tmp_path, "prog")
    base = gh.ERROR_BACKOFF_BASE_SECONDS
    deltas = []
    for _ in range(4):  # MAX_ERROR_ATTEMPTS - 1: stays GEMMA_ERROR, no dead-letter
        t0 = datetime.now(timezone.utc)
        db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
        t1 = datetime.now(timezone.utc)
        (next_eligible,) = db.conn.execute(
            "SELECT next_eligible_at FROM harvested_datasets"
        ).fetchone()
        eligible_at = datetime.fromisoformat(next_eligible)
        mid = t0 + (t1 - t0) / 2
        deltas.append((eligible_at - mid).total_seconds())
    # exponential: base, 2*base, then the cap binds (4*base == cap)
    assert abs(deltas[0] - base) < 60
    assert abs(deltas[1] - 2 * base) < 60
    assert abs(deltas[2] - min(4 * base, gh.ERROR_BACKOFF_MAX_SECONDS)) < 60
    assert abs(deltas[3] - gh.ERROR_BACKOFF_MAX_SECONDS) < 60  # capped, not 8*base
    db.close()


def test_backoff_window_expiry_reenables_attempt(tmp_path):
    db = _db(tmp_path, "expire")
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is False
    _expire_backoff(db)
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is True
    db.close()


def test_corrupt_next_eligible_at_fails_open(tmp_path):
    db = _db(tmp_path, "corrupt")
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    db.conn.execute(
        "UPDATE harvested_datasets SET next_eligible_at = 'not-a-timestamp'"
    )
    db.conn.commit()
    # unparseable timer must not wedge the dataset forever: attempt once
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is True
    db.close()


def test_empty_dataset_stable_until_version_change(tmp_path):
    db = _db(tmp_path, "stable")
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "EMPTY_DATASET")
    status, _, attempts, next_eligible = _row(db)
    assert status == "EMPTY_DATASET"
    assert attempts == 1  # streak counts it (observability)...
    assert next_eligible is None  # ...but no timer: an empty stream is a
    # property of THIS revision, not a transient fault
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is False
    _expire_backoff(db)  # even a forged past timer cannot revive it
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is False
    assert db.needs_harvest("org/ds", "physics", "sha2", "2026-02-01") is True
    # repeated recordings never escalate it (there is nothing to escalate:
    # the skip is already unconditional until the version changes)
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "EMPTY_DATASET")
    assert _row(db)[:3] == ("EMPTY_DATASET", 0, 2)
    db.close()


# --------------------------------------------- (b) dead-letter: ERROR_EXHAUSTED


def test_transient_errors_dead_letter_after_max_attempts(tmp_path):
    db = _db(tmp_path, "dl")
    for i in range(gh.MAX_ERROR_ATTEMPTS - 1):
        db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
        assert _row(db)[0] == "GEMMA_ERROR"
        assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is False
    # the Nth consecutive transient failure dead-letters (no timer on a
    # terminal status)
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    status, saved, attempts, next_eligible = _row(db)
    assert status == "ERROR_EXHAUSTED"
    assert attempts == gh.MAX_ERROR_ATTEMPTS
    assert saved == 0
    assert next_eligible is None
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is False
    # recovery: version change re-enables; a success resets the streak
    assert db.needs_harvest("org/ds", "physics", "sha2", "2026-02-01") is True
    db.record_result("org/ds", "physics", "downloads", "sha2", "2026-02-01", "HARVESTED", records_saved=3)
    assert _row(db)[:3] == ("HARVESTED", 3, 0)
    db.close()


def test_failing_dataset_attempted_at_most_max_error_times(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    calls = {"loader": 0}

    def failing_loader(ds_id, split="train", streaming=True):
        calls["loader"] += 1
        raise RuntimeError("connection reset")

    db = _db(tmp_path, "capn")
    cfg = _cfg(tmp_path, "capn")
    ds = _DS("org/flaky", "sha1", "2026-01-01")
    for _ in range(10):
        res = _run_harvest(cfg, db, None, ds, loader=failing_loader)
    # the very first failure arms the backoff; all 9 later runs skip the
    # dataset entirely (attempted 1 <= MAX_ERROR_ATTEMPTS times)
    assert calls["loader"] == 1
    assert res["datasets_skipped"] == 1
    assert _row(db, "org/flaky")[0] == "LOAD_ERROR"
    db.close()


# --------------------------------------------- (c) needs_harvest x status matrix


@pytest.mark.parametrize(
    "status,expected_same_version",
    [
        ("HARVESTED", False),
        ("HARVESTED_DUP_ONLY", False),
        ("REJECTED_BY_GEMMA", False),
        ("YIELD_EXHAUSTED", False),
        ("ERROR_EXHAUSTED", False),
        ("EMPTY_DATASET", False),
        ("GEMMA_ERROR", False),  # fresh backoff window
        ("LOAD_ERROR", False),  # fresh backoff window
        ("HARVESTED_EMPTY", True),  # count-capped family: no timer
        ("SCHEMA_INVALID", True),  # count-capped family: no timer
    ],
)
def test_needs_harvest_matrix_all_statuses(tmp_path, status, expected_same_version):
    db = _db(tmp_path, "matrix")
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", status)
    stored = _row(db)[0]
    assert len(stored) <= 64, stored  # M-6 bound holds for every status
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is expected_same_version
    # an upstream version change re-enables every status
    assert db.needs_harvest("org/ds", "physics", "sha2", "2026-02-01") is True
    db.close()


@pytest.mark.parametrize("status", ["HARVESTED_EMPTY", "SCHEMA_INVALID"])
def test_zero_yield_family_immediately_reeligible_no_timer(tmp_path, status):
    # the count-capped family has NO time component: consecutive attempts
    # are allowed back-to-back (their failures are deterministic given
    # (version, LLM output) — a delay would add nothing)
    db = _db(tmp_path, f"zy{status}")
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", status)
    assert _row(db) == (status, 0, 1, None)
    assert db.needs_harvest("org/ds", "physics", "sha1", "2026-01-01") is True
    db.close()


def test_interleaved_error_and_zero_yield_share_one_streak(tmp_path):
    # documented R-5 decision: ONE consecutive-failure streak, not
    # per-status counters — alternating statuses cannot retry forever
    db = _db(tmp_path, "inter")
    db.record_result("org/x", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    assert _row(db, "org/x")[:3] == ("GEMMA_ERROR", 0, 1)
    db.record_result("org/x", "physics", "downloads", "sha1", "2026-01-01", "HARVESTED_EMPTY")
    assert _row(db, "org/x")[:3] == ("HARVESTED_EMPTY", 0, 2)
    db.record_result("org/x", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    assert _row(db, "org/x")[:3] == ("GEMMA_ERROR", 0, 3)
    # the streak-topping zero-yield recording escalates at ITS cap (3),
    # even though the streak was mostly transient errors
    db.record_result("org/x", "physics", "downloads", "sha1", "2026-01-01", "HARVESTED_EMPTY")
    assert _row(db, "org/x")[:3] == ("YIELD_EXHAUSTED", 0, 4)
    assert db.needs_harvest("org/x", "physics", "sha1", "2026-01-01") is False
    # pure transient streak escalates at the looser error cap
    for _ in range(gh.MAX_ERROR_ATTEMPTS):
        db.record_result("org/y", "physics", "downloads", "sha1", "2026-01-01", "LOAD_ERROR")
    assert _row(db, "org/y")[0] == "ERROR_EXHAUSTED"
    db.close()


# -------------------------------------------------------- (d) M-6 bounded status


def test_status_column_bounded_and_detail_routed_to_schema_json(tmp_path):
    db = _db(tmp_path, "m6")
    huge = "E" * 600
    db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", f"LOAD_ERROR: {huge}")
    status, schema_json = db.conn.execute(
        "SELECT status, schema_json FROM harvested_datasets WHERE dataset_id='org/x'"
    ).fetchone()
    assert status == "LOAD_ERROR"  # short code, suffix stripped
    assert len(status) <= 64
    assert "E" * 64 not in status  # no raw error text leaked into status
    payload = json.loads(schema_json)
    assert payload["error_detail"] == "E" * 500  # bounded detail, M-6

    # an unknown/unbounded status string is still stored truncated
    db.record_result("org/y", "python", "downloads", "sha1", "2026-01-01", "X" * 200)
    (stored,) = db.conn.execute(
        "SELECT status FROM harvested_datasets WHERE dataset_id='org/y'"
    ).fetchone()
    assert len(stored) <= 64

    # a caller-provided schema_map is preserved; detail does not clobber it
    db.record_result(
        "org/z", "python", "downloads", "sha1", "2026-01-01",
        "LOAD_ERROR: boom", schema_map={"reason": "keep me"},
    )
    payload = json.loads(
        db.conn.execute(
            "SELECT schema_json FROM harvested_datasets WHERE dataset_id='org/z'"
        ).fetchone()[0]
    )
    assert payload["reason"] == "keep me"
    assert payload["error_detail"] == "boom"
    db.close()


def test_load_error_records_short_status_with_backoff(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)

    def failing_loader(ds_id, split="train", streaming=True):
        raise RuntimeError("HTTPError 401: gated repo " + "x" * 300)

    db = _db(tmp_path, "lerr")
    cfg = _cfg(tmp_path, "lerr")
    ds = _DS("org/gated", "sha1", "2026-01-01")
    res = _run_harvest(cfg, db, None, ds, loader=failing_loader)
    status, _, attempts, next_eligible = _row(db, "org/gated")
    assert status == "LOAD_ERROR"
    assert len(status) <= 64
    assert "401" not in status
    assert attempts == 1
    assert next_eligible is not None
    payload = json.loads(db.dataset_row("org/gated", "physics")["schema_json"])
    assert payload["error_detail"].startswith("HTTPError 401")
    assert len(payload["error_detail"]) <= 500
    assert res["datasets_harvested"] == 0

    # second run: inside the backoff window -> skipped, no loader call
    res2 = _run_harvest(cfg, db, [{"content": CODE_A}], ds, loader=failing_loader)
    assert res2["datasets_skipped"] == 1
    db.close()


def test_gemma_error_records_short_status_with_backoff(tmp_path, monkeypatch):
    def broken_llm(**kwargs):
        raise ConnectionError("endpoint unreachable " + "y" * 300)

    monkeypatch.setattr(gh, "ask_gemma_schema_map", broken_llm)
    db = _db(tmp_path, "gerr")
    cfg = _cfg(tmp_path, "gerr")
    ds = _DS("org/llm", "sha1", "2026-01-01")
    res = _run_harvest(cfg, db, [{"content": CODE_A}], ds)
    status, _, attempts, next_eligible = _row(db, "org/llm")
    assert status == "GEMMA_ERROR"
    assert len(status) <= 64
    assert attempts == 1
    assert next_eligible is not None
    payload = json.loads(db.dataset_row("org/llm", "physics")["schema_json"])
    assert payload["error_detail"].startswith("endpoint unreachable")
    assert res["datasets_harvested"] == 0

    res2 = _run_harvest(cfg, db, [{"content": CODE_A}], ds)
    assert res2["datasets_skipped"] == 1
    db.close()


# ------------------------------------------------- (e) dup-aware status (carried R-4)


def test_all_duplicate_dataset_records_harvested_dup_only(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "duponly")
    cfg = _cfg(tmp_path, "duponly")
    rows = {"org/a": [{"content": CODE_A}], "org/b": [{"content": CODE_A}]}
    items = [_DS("org/a", "shaA", "2026-01-01"), _DS("org/b", "shaB", "2026-01-01")]
    loader = lambda ds_id, split="train", streaming=True: iter(list(rows[ds_id]))

    res = harvest_category(
        "physics",
        {"search_query": "physics", "modality": "text"},
        cfg,
        _API(items),
        db,
        dataset_loader=loader,
    )
    assert res["duplicates_skipped"] == 1

    state = db.conn.execute(
        "SELECT dataset_id, status, records_saved, attempts, next_eligible_at"
        " FROM harvested_datasets ORDER BY dataset_id"
    ).fetchall()
    # the healthy all-duplicate dataset is terminal, NOT wearing the
    # zero-yield cap (carried R-4)
    assert state == [
        ("org/a", "HARVESTED", 1, 0, None),
        ("org/b", "HARVESTED_DUP_ONLY", 0, 0, None),
    ]
    assert db.needs_harvest("org/b", "physics", "shaB", "2026-01-01") is False
    # exactly one copy in the corpus, owned by the first dataset
    out = tmp_path / "out-duponly" / "physics"
    records = [
        json.loads(line)
        for line in "".join(
            (out / f"{side}.jsonl").read_text(encoding="utf-8") for side in ("train", "eval")
        ).splitlines()
        if line.strip()
    ]
    assert [r["full_code"] for r in records] == [CODE_A.strip()]
    assert records[0]["source_dataset"] == "org/a"
    db.close()


def test_harvested_dup_only_version_change_reenables(tmp_path):
    db = _db(tmp_path, "dupre")
    db.record_result("org/b", "physics", "downloads", "shaB", "2026-01-01", "HARVESTED_DUP_ONLY")
    assert db.needs_harvest("org/b", "physics", "shaB", "2026-01-01") is False
    assert db.needs_harvest("org/b", "physics", "shaC", "2026-03-01") is True
    db.close()


def test_mixed_quarantine_and_duplicate_rows_stay_harvested_empty(tmp_path, monkeypatch):
    # dup skips + quarantine output (no corpus rows): NOT HARVESTED_DUP_ONLY —
    # the quarantine class is the R-6 revision work queue, this stays in the
    # zero-yield family
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "mixq")
    cfg = _cfg(tmp_path, "mixq")
    stale = "def legacy(df):\n    return list(df.iteritems())\n"
    cat_cfg = {"search_query": "python", "modality": "code"}

    # a first dataset contributes CODE_A to the corpus (the presence ledger
    # is a derived cache rebuilt at compaction, so the claim must be backed
    # by real staging — a manually seeded row would be wiped as a phantom)
    _run_harvest(cfg, db, [{"content": CODE_A}], _DS("org/first", "shaF", "2026-01-01"),
                 category="python", cat_cfg=cat_cfg)
    # second dataset: row 1 is an exact duplicate of org/first's content,
    # row 2 is stale and quarantines
    res = _run_harvest(cfg, db, [{"content": CODE_A}, {"content": stale}],
                       _DS("org/mix", "sha1", "2026-01-01"), category="python", cat_cfg=cat_cfg)
    assert res["duplicates_skipped"] == 1
    assert res["quarantined"] == 1
    status, saved, attempts, _ = _row(db, "org/mix", "python")
    assert status == "HARVESTED_EMPTY"
    assert saved == 0
    assert attempts == 1
    assert db.needs_harvest("org/mix", "python", "sha1", "2026-01-01") is True
    quar = (tmp_path / "out-mixq" / "python" / "quarantine.jsonl").read_text(encoding="utf-8")
    assert "iteritems" in quar  # the stale row reached the revision work queue
    db.close()


# --------------------------------------------------- (f) schema migration 2 -> 3


_PRE_R5_SCHEMA = """
CREATE TABLE harvested_datasets (
    dataset_id TEXT NOT NULL,
    category TEXT NOT NULL,
    rank_source TEXT NOT NULL,
    sha TEXT,
    last_modified TEXT,
    status TEXT NOT NULL,
    records_saved INTEGER DEFAULT 0,
    quarantined INTEGER DEFAULT 0,
    schema_json TEXT,
    attempts INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, category)
)
"""

_PRE_R3_SCHEMA = """
CREATE TABLE harvested_datasets (
    dataset_id TEXT NOT NULL,
    category TEXT NOT NULL,
    rank_source TEXT NOT NULL,
    sha TEXT,
    last_modified TEXT,
    status TEXT NOT NULL,
    records_saved INTEGER DEFAULT 0,
    quarantined INTEGER DEFAULT 0,
    schema_json TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, category)
)
"""


def test_migration_v2_to_v3_adds_next_eligible_at(tmp_path):
    db_path = str(tmp_path / "v2.db")
    conn = sqlite3.connect(db_path)
    conn.execute(_PRE_R5_SCHEMA)  # schema 2: attempts, no next_eligible_at
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " status, records_saved, quarantined, schema_json, attempts, updated_at)"
        " VALUES ('org/x', 'python', 'downloads', 'sha1', '2026-01-01',"
        " 'LOAD_ERROR: gated 401', 0, 0, '{}', 0, '2026-01-01')"
    )
    conn.execute("PRAGMA user_version = 2")
    conn.commit()
    conn.close()

    assert gh.SCHEMA_VERSION >= 3  # R-8 raised the floor to 4; this test pins the v2 -> v3 step
    db = HarvesterStateDB(db_path)
    columns = {row[1] for row in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    assert "next_eligible_at" in columns
    assert "attempts" in columns
    assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION

    # legacy row readable; a suffixed error status with NULL timer means
    # exactly one more attempt, then backoff engages
    assert db.needs_harvest("org/x", "python", "sha1", "2026-01-01") is True
    db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    status, _, attempts, next_eligible = _row(db, "org/x", "python")
    assert status == "GEMMA_ERROR"  # legacy suffix normalized to short code
    assert attempts == 1
    assert next_eligible is not None
    assert db.needs_harvest("org/x", "python", "sha1", "2026-01-01") is False
    db.close()


def test_migration_pre_r3_db_adds_attempts_and_next_eligible_at(tmp_path):
    db_path = str(tmp_path / "v0.db")
    conn = sqlite3.connect(db_path)
    conn.execute(_PRE_R3_SCHEMA)  # pre-R-3: neither column
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " status, records_saved, quarantined, schema_json, updated_at)"
        " VALUES ('org/old', 'python', 'downloads', 'shaOld', '2026-01-01', 'HARVESTED', 5, 0, '{}', '2026-01-01')"
    )
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)
    columns = {row[1] for row in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    assert {"attempts", "next_eligible_at"} <= columns
    row = db.dataset_row("org/old", "python")
    assert row["status"] == "HARVESTED"
    assert row["attempts"] == 0
    assert row["next_eligible_at"] is None
    assert db.needs_harvest("org/old", "python", "shaOld", "2026-01-01") is False
    # upsert path works after migration
    db.record_result("org/old", "python", "downloads", "shaOld", "2026-01-01", "LOAD_ERROR")
    status, _, attempts, next_eligible = _row(db, "org/old", "python")
    assert status == "LOAD_ERROR"
    assert attempts == 1
    assert next_eligible is not None
    db.close()


def test_dataset_row_exposes_next_eligible_at(tmp_path):
    db = _db(tmp_path, "drow")
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    row = db.dataset_row("org/ds", "physics")
    assert row["next_eligible_at"] is not None
    datetime.fromisoformat(row["next_eligible_at"])  # parseable ISO timestamp
    db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "HARVESTED", records_saved=1)
    assert db.dataset_row("org/ds", "physics")["next_eligible_at"] is None
    db.close()


# -------------------------- (g) dead-letters never purge staging (carried R-2)


def _staging_file(out_dir: Path, ds_id: str, sha: str, code: str) -> Path:
    record = {
        "domain": "physics",
        "header": "h",
        "full_code": code,
        "unit_tests": [],
        "source_dataset": ds_id,
        "sha": sha,
        "harvested_at": "2026-01-01T00:00:00+00:00",
    }
    path = out_dir / "staging" / f"{gh._staging_stem(ds_id)}@{sha}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    return path


def test_error_exhausted_dead_letter_never_purges_staging(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "dlpurge")
    cfg = _cfg(tmp_path, "dlpurge")
    out = tmp_path / "out-dlpurge" / "physics"
    ds = _DS("org/ds", "sha1", "2026-01-01")

    # v1 harvested: staging + corpus record exist
    _run_harvest(cfg, db, [{"content": CODE_A}], ds)
    assert (out / "staging" / f"{gh._staging_stem('org/ds')}@sha1.jsonl").exists()

    # repeated transient LLM failures at the same version dead-letter the
    # dataset (recorded directly: harvest skips it inside the backoff)
    for _ in range(gh.MAX_ERROR_ATTEMPTS):
        db.record_result("org/ds", "physics", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR")
    assert _row(db)[0] == "ERROR_EXHAUSTED"

    # decoy: a superseded-LOOKING staging file for the same dataset at a
    # foreign sha — reconcile must NOT drop it (that rule requires row
    # status HARVESTED; the row-loop purge never runs for a skipped dataset)
    _staging_file(out, "org/ds", "sha9", CODE_B)

    res = _run_harvest(cfg, db, [{"content": CODE_A}], ds)  # dead-lettered -> skipped
    assert res["datasets_skipped"] == 1
    names = {p.name for p in (out / "staging").glob("*.jsonl")}
    assert f"{gh._staging_stem('org/ds')}@sha1.jsonl" in names  # last good version
    assert f"{gh._staging_stem('org/ds')}@sha9.jsonl" in names  # decoy untouched
    # the corpus retains the last good version's records (compaction reads staging)
    assert any(code.strip() == CODE_A.strip() for code in _corpus_codes(out))
    db.close()


def test_yield_exhausted_dead_letter_never_purges_staging(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "yepurge")
    cfg = _cfg(tmp_path, "yepurge")
    out = tmp_path / "out-yepurge" / "physics"
    ds = _DS("org/ds", "sha1", "2026-01-01")
    oversize = [{"content": "x" * 2000}]

    # three consecutive zero-yield attempts -> YIELD_EXHAUSTED
    for _ in range(3):
        _run_harvest(cfg, db, oversize, ds)
    assert _row(db)[0] == "YIELD_EXHAUSTED"

    # decoy staging at a foreign sha: exhausted rows never trigger a purge
    _staging_file(out, "org/ds", "sha9", CODE_B)

    res = _run_harvest(cfg, db, oversize, ds)  # exhausted -> skipped
    assert res["datasets_skipped"] == 1
    names = {p.name for p in (out / "staging").glob("*.jsonl")}
    assert f"{gh._staging_stem('org/ds')}@sha9.jsonl" in names
    # and the corpus still materializes whatever staging exists
    assert any(code.strip() == CODE_B.strip() for code in _corpus_codes(out))
    db.close()


if __name__ == "__main__":
    raise SystemExit("Run via pytest")
