"""Regression tests for remediation R-3 (zero-yield harvest statuses + capped re-eligibility).

Covers AUDIT_REPORT finding C-3 (probe P6): a hallucinated target_col or an
all-rows-dropped harvest must never record status HARVESTED with
records_saved == 0 (which needs_harvest would then skip forever). New
semantics: HARVESTED_EMPTY / SCHEMA_INVALID stay re-eligible, capped at
MAX_ZERO_YIELD_ATTEMPTS consecutive zero-yield attempts on an unchanged
(sha, last_modified) pair, after which the terminal YIELD_EXHAUSTED status is
recorded until the upstream version changes.

R-5 note (2026-11-27): R-5 superseded the old section (g) fence — GEMMA_ERROR
/ LOAD_ERROR now retry with exponential backoff (next_eligible_at) and
dead-letter to ERROR_EXHAUSTED after MAX_ERROR_ATTEMPTS consecutive failures
on an unchanged version, and EMPTY_DATASET is stable until the upstream
version changes. The section (g) tests and the status matrix were adapted
accordingly — flagged deviations per the R-5 handoff (the old expectations
pinned the pre-R-5 retry-forever behavior that R-5 was chartered to replace).

No network access: ask_gemma_schema_map is monkeypatched; the `datasets`
package is never imported.
"""

import json
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category


ZERO_YIELD_MAP = {  # injected schema map: hallucinated target_col "code"
    "accept": True,
    "reason": "code column",
    "header_col": None,
    "target_col": "code",  # rows actually have "content"
    "test_col": None,
    "is_raw_code_file": True,
}

VALID_MAP = {
    "accept": True,
    "reason": "text column",
    "header_col": None,
    "target_col": "content",
    "test_col": None,
    "is_raw_code_file": False,
}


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
    rows: List[Dict[str, Any]],
    ds: _DS = None,
    category: str = "physics",
    cat_cfg: Dict[str, Any] = None,
) -> Dict[str, Any]:
    if ds is None:
        ds = _DS("org/ds", "shaA", "2026-01-01")
    if cat_cfg is None:
        cat_cfg = {"search_query": "physics", "modality": "text"}
    return harvest_category(
        category,
        cat_cfg,
        cfg,
        _API([ds]),
        db,
        dataset_loader=lambda ds_id, split="train", streaming=True: iter(list(rows)),
    )


def _state(db: HarvesterStateDB) -> tuple:
    return db.conn.execute(
        "SELECT status, records_saved, attempts FROM harvested_datasets"
    ).fetchone()


# ------------------------------------------------- (a) P6 scenario: hallucinated column


def test_hallucinated_target_col_not_harvested_and_reeligible(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, ZERO_YIELD_MAP)
    db = _db(tmp_path, "p6")
    code = 'def f():\n    """D."""\n    return 1\n'
    res = _run_harvest(_cfg(tmp_path, "p6"), db, [{"content": code}])

    status, saved, attempts = _state(db)
    assert status != "HARVESTED"
    assert status == "SCHEMA_INVALID"  # caught by the harvest-site re-validation
    assert len(status) <= 64
    assert saved == 0
    assert attempts == 1
    # dataset remains re-eligible on the SAME sha (probe P6's core defect)
    assert db.needs_harvest("org/ds", "physics", "shaA", "2026-01-01") is True
    assert res["datasets_harvested"] == 0

    out_dir = tmp_path / "out-p6" / "physics"
    assert not (out_dir / "train.jsonl").read_text(encoding="utf-8").strip()
    assert not (out_dir / "eval.jsonl").read_text(encoding="utf-8").strip()
    db.close()


def test_missing_target_col_on_accepted_map_records_schema_invalid(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, dict(ZERO_YIELD_MAP, target_col=None))
    db = _db(tmp_path, "notarget")
    res = _run_harvest(_cfg(tmp_path, "notarget"), db, [{"content": "text"}])

    status, saved, attempts = _state(db)
    assert status == "SCHEMA_INVALID"
    assert saved == 0
    assert attempts == 1
    assert db.needs_harvest("org/ds", "physics", "shaA", "2026-01-01") is True
    assert res["datasets_harvested"] == 0
    db.close()


# ------------------------------------- (b) zero yield via all rows dropped by filters


def test_all_rows_dropped_records_harvested_empty_and_reeligible(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "empty")
    # valid columns, but every row exceeds max_chars (1200) -> normalize_row drops all
    oversize_rows = [{"content": "x" * 2000}]
    res = _run_harvest(_cfg(tmp_path, "empty"), db, oversize_rows)

    status, saved, attempts = _state(db)
    assert status == "HARVESTED_EMPTY"  # NOT HARVESTED despite accepted, non-empty preview
    assert status != "HARVESTED"
    assert saved == 0
    assert attempts == 1
    assert db.needs_harvest("org/ds", "physics", "shaA", "2026-01-01") is True
    assert res["datasets_harvested"] == 0
    db.close()


# --------------------------------------------------------- (c) cap -> YIELD_EXHAUSTED


def test_third_consecutive_zero_yield_records_yield_exhausted(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "cap")
    cfg = _cfg(tmp_path, "cap")
    oversize_rows = [{"content": "x" * 2000}]
    ds = _DS("org/ds", "shaA", "2026-01-01")

    _run_harvest(cfg, db, oversize_rows, ds)
    assert _state(db) == ("HARVESTED_EMPTY", 0, 1)

    _run_harvest(cfg, db, oversize_rows, ds)  # HARVESTED_EMPTY is re-eligible
    assert _state(db) == ("HARVESTED_EMPTY", 0, 2)

    _run_harvest(cfg, db, oversize_rows, ds)  # 3rd consecutive zero-yield attempt
    assert _state(db) == ("YIELD_EXHAUSTED", 0, 3)
    assert db.needs_harvest("org/ds", "physics", "shaA", "2026-01-01") is False

    # 4th run: terminal status -> skipped, no further attempts
    res = _run_harvest(cfg, db, oversize_rows, ds)
    assert res["datasets_skipped"] == 1
    assert res["datasets_harvested"] == 0
    assert _state(db) == ("YIELD_EXHAUSTED", 0, 3)
    db.close()


def test_schema_invalid_and_harvested_empty_share_the_same_cap(tmp_path, monkeypatch):
    # mixed zero-yield statuses still count as consecutive attempts
    db = _db(tmp_path, "mixed")
    cfg = _cfg(tmp_path, "mixed")
    ds = _DS("org/ds", "shaA", "2026-01-01")

    _patch_schema_map(monkeypatch, ZERO_YIELD_MAP)
    _run_harvest(cfg, db, [{"content": "def f():\n    pass\n"}], ds)
    assert _state(db) == ("SCHEMA_INVALID", 0, 1)

    _patch_schema_map(monkeypatch, VALID_MAP)
    _run_harvest(cfg, db, [{"content": "x" * 2000}], ds)
    assert _state(db) == ("HARVESTED_EMPTY", 0, 2)

    _run_harvest(cfg, db, [{"content": "x" * 2000}], ds)
    assert _state(db) == ("YIELD_EXHAUSTED", 0, 3)
    assert db.needs_harvest("org/ds", "physics", "shaA", "2026-01-01") is False
    db.close()


# -------------------------------- (d) sha change after exhaustion resets and reharvests


def test_sha_change_after_exhaustion_resets_attempts_and_reharvests(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "reset")
    cfg = _cfg(tmp_path, "reset")
    oversize_rows = [{"content": "x" * 2000}]
    ds_v1 = _DS("org/ds", "shaA", "2026-01-01")

    for _ in range(3):
        _run_harvest(cfg, db, oversize_rows, ds_v1)
    assert _state(db) == ("YIELD_EXHAUSTED", 0, 3)

    # upstream version change -> re-eligible again, attempts reset
    ds_v2 = _DS("org/ds", "shaB", "2026-02-01")
    assert db.needs_harvest("org/ds", "physics", "shaB", "2026-02-01") is True

    res = _run_harvest(cfg, db, [{"content": "short text"}], ds_v2)
    status, saved, attempts = _state(db)
    assert status == "HARVESTED"
    assert saved == 1
    assert attempts == 0  # streak reset by the version change
    assert res["datasets_harvested"] == 1
    assert db.needs_harvest("org/ds", "physics", "shaB", "2026-02-01") is False
    db.close()


# ----------------------------------------- (e) normal successful harvest: attempts invisible


def test_successful_harvest_records_harvested_and_resets_streak(tmp_path, monkeypatch):
    _patch_schema_map(monkeypatch, VALID_MAP)
    db = _db(tmp_path, "success")
    cfg = _cfg(tmp_path, "success")
    ds = _DS("org/ds", "shaA", "2026-01-01")

    # first attempt is zero-yield (attempts=1), then upstream content fixed in place
    _run_harvest(cfg, db, [{"content": "x" * 2000}], ds)
    assert _state(db) == ("HARVESTED_EMPTY", 0, 1)

    res = _run_harvest(cfg, db, [{"content": "short text"}], ds)
    status, saved, attempts = _state(db)
    assert status == "HARVESTED"
    assert saved == 1
    assert attempts == 0  # a non-zero-yield outcome resets the streak
    assert res["datasets_harvested"] == 1
    assert db.needs_harvest("org/ds", "physics", "shaA", "2026-01-01") is False

    # R-4 note: the split key is now sha256(full_code) only, which can move a
    # record's split side versus the old header+code hash — read whichever
    # split file holds the record. Assertion intent is unchanged: the record
    # is written and carries no attempts bookkeeping.
    out = "".join(
        (tmp_path / "out-success" / "physics" / f"{side}.jsonl").read_text(encoding="utf-8")
        for side in ("train", "eval")
    )
    assert "short text" in out  # attempts bookkeeping is invisible to record output
    record = [json.loads(line) for line in out.splitlines() if line][0]
    assert "attempts" not in record
    db.close()


# ------------------------------------------------------- (f) migration of old DBs


_OLD_SCHEMA = """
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


def test_migration_adds_attempts_column_to_preexisting_db(tmp_path):
    db_path = str(tmp_path / "legacy.db")
    conn = sqlite3.connect(db_path)
    conn.execute(_OLD_SCHEMA)  # pre-R-3 schema: no attempts column
    conn.execute(
        "INSERT INTO harvested_datasets (dataset_id, category, rank_source, sha, last_modified,"
        " status, records_saved, quarantined, schema_json, updated_at)"
        " VALUES ('org/old', 'python', 'downloads', 'shaOld', '2026-01-01', 'HARVESTED', 5, 0, '{}', '2026-01-01')"
    )
    conn.commit()
    conn.close()

    db = HarvesterStateDB(db_path)  # opens cleanly and migrates
    columns = {row[1] for row in db.conn.execute("PRAGMA table_info(harvested_datasets)")}
    assert "attempts" in columns

    # existing rows readable, attempts defaults to 0, semantics preserved
    assert _state(db) == ("HARVESTED", 5, 0)
    assert db.needs_harvest("org/old", "python", "shaOld", "2026-01-01") is False
    assert db.needs_harvest("org/old", "python", "shaNew", "2026-02-01") is True

    # upsert path works after migration (fresh insert, then conflict update)
    db.record_result("org/new", "python", "downloads", "sha1", "2026-01-01", "HARVESTED_EMPTY")
    assert db.conn.execute(
        "SELECT status, attempts FROM harvested_datasets WHERE dataset_id='org/new'"
    ).fetchone() == ("HARVESTED_EMPTY", 1)
    assert _state(db) == ("HARVESTED", 5, 0)  # legacy row untouched by the migration
    db.record_result("org/new", "python", "downloads", "sha1", "2026-01-01", "HARVESTED_EMPTY")
    rows = db.conn.execute(
        "SELECT dataset_id, status, attempts FROM harvested_datasets ORDER BY dataset_id"
    ).fetchall()
    assert rows == [("org/new", "HARVESTED_EMPTY", 2), ("org/old", "HARVESTED", 0)]
    db.close()


# --------------- (g) GEMMA_ERROR / LOAD_ERROR / EMPTY_DATASET bounded retries (R-5)


@pytest.mark.parametrize(
    "status",
    ["GEMMA_ERROR: HTTP 500", "LOAD_ERROR: gated 401", "EMPTY_DATASET"],
)
def test_error_statuses_backoff_with_unchanged_sha(tmp_path, status):
    # R-5 adaptation (flagged deviation, chartered by the R-5 handoff): the
    # old retry-forever expectation is superseded. Transient errors skip
    # until next_eligible_at passes; EMPTY_DATASET is version-stable. Both
    # are re-enabled immediately by an upstream version change.
    db = _db(tmp_path, f"retry{status.split(':')[0]}")
    db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", status)
    row = db.conn.execute("SELECT status, attempts FROM harvested_datasets").fetchone()
    assert row == (status.split(":")[0], 1)  # M-6 short code + shared streak counts errors
    assert len(row[0]) <= 64
    # bounded retries: not re-attempted on the same version while backing
    # off / dead-lettered / version-stable (probe P5's core defect)
    assert db.needs_harvest("org/x", "python", "sha1", "2026-01-01") is False
    # upstream version change re-enables (and resets the streak)
    assert db.needs_harvest("org/x", "python", "sha2", "2026-02-01") is True
    db.close()


def test_error_statuses_escalate_to_error_exhausted_after_max_attempts(tmp_path):
    # R-5 adaptation (flagged deviation, chartered by the R-5 handoff): the
    # old never-escalate fence is superseded — bounded retries dead-letter
    # to the terminal ERROR_EXHAUSTED status after MAX_ERROR_ATTEMPTS
    # consecutive transient failures on an unchanged version.
    db = _db(tmp_path, "fence")
    for _ in range(gh.MAX_ERROR_ATTEMPTS - 1):
        db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR: HTTP 500")
        assert db.needs_harvest("org/x", "python", "sha1", "2026-01-01") is False  # backing off
    db.record_result("org/x", "python", "downloads", "sha1", "2026-01-01", "GEMMA_ERROR: HTTP 500")
    assert _state(db) == ("ERROR_EXHAUSTED", 0, gh.MAX_ERROR_ATTEMPTS)
    assert db.needs_harvest("org/x", "python", "sha1", "2026-01-01") is False
    # recovery: an upstream version change re-enables the dataset
    assert db.needs_harvest("org/x", "python", "sha2", "2026-02-01") is True
    db.close()


# ------------------------------------------------- needs_harvest status matrix (R-3 scope)


def test_needs_harvest_matrix_for_r3_statuses(tmp_path):
    # R-5 adaptation (flagged deviation): the three probe-P5 error statuses
    # moved from "retry forever" to backoff (GEMMA_ERROR/LOAD_ERROR) /
    # version-stable skip (EMPTY_DATASET); the zero-yield family stays
    # immediately re-eligible (count-capped only, no timer).
    db = _db(tmp_path, "matrix")
    skip_statuses = ("HARVESTED", "REJECTED_BY_GEMMA", "YIELD_EXHAUSTED")
    backoff_statuses = ("EMPTY_DATASET", "LOAD_ERROR: x", "GEMMA_ERROR: x")
    retry_statuses = ("HARVESTED_EMPTY", "SCHEMA_INVALID")

    for i, status in enumerate(skip_statuses + backoff_statuses + retry_statuses):
        ds_id = f"org/ds{i}"
        db.record_result(ds_id, "python", "downloads", "sha1", "2026-01-01", status)
        expected = status in retry_statuses
        assert db.needs_harvest(ds_id, "python", "sha1", "2026-01-01") is expected, status

    # every terminal status becomes re-eligible once the upstream version changes
    for i, status in enumerate(skip_statuses):
        ds_id = f"org/ds{i}"
        assert db.needs_harvest(ds_id, "python", "sha2", "2026-02-01") is True, status
    db.close()


if __name__ == "__main__":
    raise SystemExit("Run via pytest")
