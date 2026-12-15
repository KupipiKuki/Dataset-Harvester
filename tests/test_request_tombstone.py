"""Regression tests for TOMB-1 — the REQUEST TOMBSTONE (CA CONTRACT §9a,
owner decision 2026-12-10; coder handoff 2026-12-11).

"The harvester knows only that it received a request, and forgets it once
the Corpus Architect clears the work." All request state (ask, handoff,
protocol, verdict, outcome) lives in the Corpus Architect; the harvester
keeps open request ids and NOTHING else about the request.

Acceptance coverage (handoff §2):

T1. ``request_tombstones`` exists with EXACTLY two columns (request_id
    TEXT PRIMARY KEY, opened_at TEXT NOT NULL) — structurally incapable
    of storing request state; SCHEMA_VERSION 10 -> 11; the migration is
    user_version-gated and idempotent, preserving every existing row,
    table and ledger on a populated v10 database (before/after compare).
T2. The three CLI levers ``--open-request`` / ``--clear-request`` /
    ``--list-requests`` follow the operator-lever pattern and appear in
    ``--help``.
T3. Ids are validated against the CA schema pattern
    ``^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$`` — malformed ids fail
    loudly (bounded message, non-zero exit in-process and in subprocess)
    with NO DB file created and no row written.
T4. Re-open preserves the original opened_at; clear-absent is a 0-row
    no-op with exit 0; neither lever ever touches dataset state rows,
    staging, the ledgers or the materialized views.
T5. open/clear are lock-aware (held run lock -> RUN_EXIT_LOCKED, nothing
    written); list is read-only and works under a held lock; after
    release the write levers proceed.
T6. The frozen 11-status taxonomy gains nothing request-shaped; the
    tombstone rows never appear in harvested_datasets (no coupling).
T7. HARVESTER_VERSION == "0.9.0-exec1b2", SCHEMA_VERSION == 11.
T8. ID-LOCKSTEP-1 (TOMB-1 auditor finding 1, owner direction 2026-12-12,
    cross-repo lockstep with the Corpus Architect): the validator is
    re.fullmatch, not re.match. Python's `$` inside re.match accepts one
    trailing newline, so "REQ-2026-12-12-001\n" used to open a tombstone
    row DISTINCT from the plain id, which a plain-id clear stranded. The
    newline id is now rejected with no DB/lock file; the plain id, the
    whitespace shapes and the embedded-newline shapes are pinned around
    it; and the hazard-closed test proves no stranded newline row is
    possible.

Every lever case runs through the CLI boundary (``gh.run([...])`` or a
real subprocess against a tmp config/DB), so the whole file fails against
the pre-TOMB-1 binary for the right reason: the flags do not exist there
(argparse "unrecognized arguments" SystemExit) and the table/constant
pins are absent (per the KAGGLE-3 precedent). No network access, no
writes outside tmp_path.
"""

import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB

SCRIPT = Path(__file__).resolve().parents[1] / "gemma_dataset_harvester.py"

REQ_A = "REQ-2026-12-11-001"
REQ_B = "REQ-2026-12-11-002"
REQ_C = "REQ-2026-12-12-003"

# Every one violates the CA pattern ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$
# in a different way (shape only — the pattern does not validate calendar
# values, so no calendar-shaped case is listed).
MALFORMED_IDS = [
    "",                        # empty
    "REQ-2026-12-11-1",        # 2-digit sequence
    "REQ-2026-12-11-0011",     # 4-digit sequence
    "req-2026-12-11-001",      # wrong case
    "REQ-2026-1-11-001",       # 1-digit month
    "REQ-2026-12-1-001",       # 1-digit day
    "REQ-26-12-11-001",        # 2-digit year
    "2026-12-11-001",          # missing REQ- prefix
    "REQ-2026/12/11-001",      # wrong separators
    "REQ-2026-12-11-00A",      # non-digit sequence
    "REQ-2026-12-11-001-1",    # extra group
    " REQ-2026-12-11-001",     # leading space
    "REQ-2026-12-11-001 ",     # trailing space
]


# ------------------------------------------------------------- helpers


def _yaml(root: Path, name: str, out_root: Path, db_path: Path, cats: List[str]) -> Path:
    p = root / f"cfg_{name}.yaml"
    cat_block = "".join(
        f'  {cat}:\n    search_query: "{cat} code"\n    modality: "text"\n' for cat in cats
    )
    p.write_text(
        "harvester:\n  top_k: 5\n  max_samples_per_dataset: 50\n"
        "  eval_holdout_ratio: 0.1\n"
        f'  output_dir: "{out_root.as_posix()}"\n'
        f'  state_db: "{db_path.as_posix()}"\n'
        '  local_llm:\n    model: "m"\n    base_url: "http://127.0.0.1:1/v1"\n'
        '    api_key: "k"\n  license_allowlist:\n    - "mit"\n'
        f"categories:\n{cat_block}", encoding="utf-8")
    return p


def _lock_path(db_path: Path) -> Path:
    """Same location as gh._run_lock_path: <state_db>.lock beside the DB."""
    return db_path.with_name(db_path.name + ".lock")


def _tombstone_rows(db_path: Path) -> List[tuple]:
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute(
            "SELECT request_id, opened_at FROM request_tombstones ORDER BY request_id"
        ).fetchall()
    finally:
        conn.close()


def _full_snapshot(db_path: Path) -> Dict[str, List[tuple]]:
    """Every table's full row set (ORDER BY 1) — the preservation compare."""
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        return {t: conn.execute(f'SELECT * FROM "{t}" ORDER BY 1').fetchall() for t in tables}
    finally:
        conn.close()


def _seed_state(db: HarvesterStateDB) -> None:
    """One populated row in every dataset-side ledger/table the tombstone
    must never touch."""
    db.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01",
                     "HARVESTED", records_saved=2, license="mit")
    db.record_result("org/dead", "physics", "likes", "shaD", "2026-01-02",
                     "YIELD_EXHAUSTED")
    db.claim_content("abc123", "train", "org/keep", "physics")
    db.claim_category_occurrence("abc123", "physics", "org/keep")
    db.set_meta("witness_key", "witness_value")
    db.set_license_decision("org/keep", "physics", "shaK", "allow", "ops", "ok")
    db.set_split_role_decision("org/keep", "extra", "allow", "ops", "ok")
    db.set_retired_source("org/gone", "physics", "shaG", 5, 2, "ops", "was retired")
    db.set_deferred_source(
        "org/defer", "physics", "shaF", 1, 1, "physics/deferred/a.jsonl",
        "0" * 64, 10, None, "ops", "pending verification",
        "2026-12-01T00:00:00+00:00", "pending-verification",
    )


def _cli(cfg_path: Path, *args: str) -> subprocess.CompletedProcess:
    """Real CLI subprocess against a tmp config (never the checkout DB)."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--config", str(cfg_path), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(SCRIPT.parent),
    )


# ================================== 0. pre-fix regression proof (T2 / T7)


def test_request_flags_are_documented_in_help(capsys):
    """The levers did not exist pre-fix: --help must document all three
    (this test fails against the pre-TOMB-1 binary)."""
    with pytest.raises(SystemExit) as exc:
        gh.run(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--open-request REQUEST_ID" in out
    assert "--clear-request REQUEST_ID" in out
    assert "--list-requests" in out


def test_version_constants_follow_the_bump(tmp_path):
    """T7/T1 pins: the code-state marker is the idlock1 build and the
    schema is v11; a fresh DB stamps user_version 11."""
    assert gh.HARVESTER_VERSION == "0.9.0-exec1b2"
    assert gh.SCHEMA_VERSION == 11
    db = HarvesterStateDB(str(tmp_path / "pin.db"))
    try:
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11
    finally:
        db.close()


# ================================================= 1. schema and migration


def test_fresh_db_carries_the_tombstone_table_and_reopen_is_idempotent(tmp_path):
    """T1: a database created by this code has request_tombstones at the
    current schema version from the start; re-opening runs the gated
    migration path again without any change."""
    db_path = tmp_path / "state-fresh.db"
    db = HarvesterStateDB(str(db_path))
    try:
        tables = {
            row[0] for row in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "request_tombstones" in tables
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == gh.SCHEMA_VERSION
        assert _tombstone_rows(db_path) == []
    finally:
        db.close()
    before = _full_snapshot(db_path)
    db2 = HarvesterStateDB(str(db_path))  # second open: version gate is a no-op
    assert db2.conn.execute("PRAGMA user_version").fetchone()[0] == 11
    db2.close()
    assert _full_snapshot(db_path) == before


def test_tombstone_table_is_exactly_two_columns(tmp_path):
    """T1: the exact PRAGMA table_info surface — request_id TEXT PRIMARY
    KEY + opened_at TEXT NOT NULL, and NOTHING else. A third column (an
    ask, a protocol field, a verdict, an outcome) fails this pin: the
    tombstone is structurally incapable of storing request state."""
    db = HarvesterStateDB(str(tmp_path / "state-cols.db"))
    try:
        info = db.conn.execute("PRAGMA table_info(request_tombstones)").fetchall()
    finally:
        db.close()
    # (cid, name, type, notnull, dflt_value, pk)
    assert [(row[1], row[2], row[3], row[5]) for row in info] == [
        ("request_id", "TEXT", 0, 1),   # PRIMARY KEY identity column
        ("opened_at", "TEXT", 1, 0),    # NOT NULL, not part of the key
    ]
    assert {row[1] for row in info} == {"request_id", "opened_at"}
    for banned in ("ask", "protocol", "verdict", "outcome", "note", "handoff"):
        assert not any(banned in row[1].lower() for row in info)


def test_populated_v10_db_migrates_to_v11_preserving_everything(tmp_path):
    """T1: an existing v10 database (state rows + every ledger populated,
    no tombstone table, user_version 10) gains the EMPTY tombstone table
    on open and bumps to v11 — every pre-existing table and row is
    byte-preserved; only user_version and the new table change."""
    db_path = tmp_path / "state-v10.db"
    db = HarvesterStateDB(str(db_path))
    _seed_state(db)
    db.close()
    # Downgrade to a genuine pre-TOMB-1 v10 state: drop the table, stamp 10.
    conn = sqlite3.connect(str(db_path))
    conn.execute("DROP TABLE request_tombstones")
    conn.execute("PRAGMA user_version = 10")
    conn.commit()
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 10
    conn.close()
    before = _full_snapshot(db_path)
    assert "request_tombstones" not in before

    db2 = HarvesterStateDB(str(db_path))
    try:
        assert db2.conn.execute("PRAGMA user_version").fetchone()[0] == 11
        tables_after = {
            row[0] for row in db2.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "request_tombstones" in tables_after
        assert set(tables_after) - set(before) == {"request_tombstones"}
        # the new table starts empty — migration moves no state into it
        assert db2.conn.execute("SELECT * FROM request_tombstones").fetchall() == []
    finally:
        db2.close()
    after = _full_snapshot(db_path)
    # every pre-existing table and every row byte-preserved
    for table, rows in before.items():
        assert after[table] == rows, f"{table} changed across the v10 -> v11 migration"
    assert set(after) == set(before) | {"request_tombstones"}
    # and the migrated DB serves the levers (CLI end of the same file)
    cfgp = _yaml(tmp_path, "v10", tmp_path / "out-v10", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    assert [row[0] for row in _tombstone_rows(db_path)] == [REQ_A]


# ============================================ 2. open / re-open (T4)


def test_open_records_tombstone_with_utc_iso_opened_at(tmp_path, capsys):
    """T1/T2: --open-request records exactly (id, opened_at); opened_at is
    ISO-8601 UTC, stamped now."""
    db_path = tmp_path / "state-open.db"
    cfgp = _yaml(tmp_path, "open", tmp_path / "out-open", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    rows = _tombstone_rows(db_path)
    assert len(rows) == 1 and rows[0][0] == REQ_A
    parsed = datetime.fromisoformat(rows[0][1])
    assert parsed.tzinfo is not None and parsed.utcoffset() == timedelta(0)
    assert abs(datetime.now(timezone.utc) - parsed) < timedelta(minutes=5)
    out = capsys.readouterr().out
    assert "recorded open-request tombstone" in out
    # no dataset-side state was created by the lever:
    conn = sqlite3.connect(str(db_path))
    try:
        assert conn.execute("SELECT COUNT(*) FROM harvested_datasets").fetchone()[0] == 0
    finally:
        conn.close()


def test_reopen_is_idempotent_preserving_opened_at(tmp_path, capsys):
    """T4: opening an already-open id is a no-op — the ORIGINAL opened_at
    stands, one row, and the message says so."""
    db_path = tmp_path / "state-reopen.db"
    cfgp = _yaml(tmp_path, "reopen", tmp_path / "out-reopen", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    original = _tombstone_rows(db_path)
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    assert _tombstone_rows(db_path) == original  # opened_at byte-preserved
    out = capsys.readouterr().out
    assert "already open" in out
    assert "opening is idempotent" in out


# ================================ 3. malformed ids (T3)


@pytest.mark.parametrize("bad_id", MALFORMED_IDS)
def test_malformed_ids_rejected_for_open_and_clear_before_any_work(tmp_path, bad_id):
    """T3: both write levers reject a non-CA-pattern id with a bounded
    ValueError BEFORE any config/lock/DB work — no DB file is created and
    no lock file appears."""
    db_path = tmp_path / f"state-bad-{abs(hash(bad_id))}.db"
    cfgp = _yaml(tmp_path, f"bad{abs(hash(bad_id))}", tmp_path / "out-bad", db_path, ["physics"])
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--open-request", bad_id])
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--clear-request", bad_id])
    assert not db_path.exists()
    assert not _lock_path(db_path).exists()


def test_malformed_clear_preserves_existing_tombstone(tmp_path):
    """T3+T4: a malformed clear after a real open fails loudly and writes
    nothing — the open tombstone row stands unchanged."""
    db_path = tmp_path / "state-badkeep.db"
    cfgp = _yaml(tmp_path, "badkeep", tmp_path / "out-badkeep", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    before = _tombstone_rows(db_path)
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--clear-request", "REQ-2026-12-11-1"])
    assert _tombstone_rows(db_path) == before


# ================== 3b. ID-LOCKSTEP-1 full-match boundary + hazard (T8)

# The finding-1 shapes. Python's `$` inside re.match accepts ONE trailing
# newline, so NEWLINE_ID passed the OLD `.match` validator while the plain
# id and every other padding shape below did not — the pair (plain row,
# newline row) was storable and a plain-id clear stranded the newline row.
# The fullmatch validator rejects the whole list; PLAIN_ID alone works.
PLAIN_ID = "REQ-2026-12-12-001"
NEWLINE_ID = "REQ-2026-12-12-001\n"

BOUNDARY_REJECTED_IDS = [
    NEWLINE_ID,                    # trailing newline (the finding-1 shape)
    "REQ-2026-12-12-001\n\n",      # trailing double newline
    "REQ-2026-12-12-001\r\n",      # trailing CRLF
    "REQ-2026-12-12-001 ",         # trailing space
    "REQ-2026-12-12-001\t",        # trailing tab
    " REQ-2026-12-12-001",         # leading space
    "\tREQ-2026-12-12-001",        # leading tab
    "\nREQ-2026-12-12-001",        # leading newline
    "REQ-2026-\n12-12-001",        # embedded newline
    "REQ-\n2026-12-12-001",        # embedded newline (other gap)
]


def test_trailing_newline_id_rejected_before_any_work(tmp_path):
    """T8: the exact hazard shape — "REQ-...\\n" opened a tombstone row
    under the old re.match validator. fullmatch rejects it in the pre-work
    window: ValueError from BOTH write levers, no DB file, no lock file."""
    db_path = tmp_path / "state-newline.db"
    cfgp = _yaml(tmp_path, "newline", tmp_path / "out-newline", db_path, ["physics"])
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--open-request", NEWLINE_ID])
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--clear-request", NEWLINE_ID])
    assert not db_path.exists()
    assert not _lock_path(db_path).exists()


def test_cli_subprocess_trailing_newline_id_exits_1_without_db(tmp_path):
    """T8: through the REAL CLI the newline id exits 1 with the bounded
    rejection on stderr and creates no state DB (rc probe)."""
    db_path = tmp_path / "state-cli-nl.db"
    cfgp = _yaml(tmp_path, "clinl", tmp_path / "out-clinl", db_path, ["physics"])
    proc = _cli(cfgp, "--open-request", NEWLINE_ID)
    assert proc.returncode == 1, proc.stderr
    assert "is not a valid request id" in proc.stderr
    assert not db_path.exists()


def test_boundary_whitespace_and_embedded_newline_ids_rejected_plain_accepted(
    tmp_path,
):
    """T8 boundary sweep: every padding/embedded-newline shape is rejected
    BEFORE any config/lock/DB work (no DB file, no lock file), while the
    plain id is accepted and opens exactly one row."""
    for idx, bad in enumerate(BOUNDARY_REJECTED_IDS):
        db_path = tmp_path / f"state-bnd-{idx}.db"
        cfgp = _yaml(tmp_path, f"bnd{idx}", tmp_path / "out-bnd", db_path,
                     ["physics"])
        with pytest.raises(ValueError, match="is not a valid request id"):
            gh.run(["--config", str(cfgp), "--open-request", bad])
        assert not db_path.exists()
        assert not _lock_path(db_path).exists()
    db_path = tmp_path / "state-bnd-plain.db"
    cfgp = _yaml(tmp_path, "bndplain", tmp_path / "out-bndplain", db_path,
                 ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", PLAIN_ID]) == 0
    assert [row[0] for row in _tombstone_rows(db_path)] == [PLAIN_ID]


def test_newline_id_cannot_strand_a_tombstone_row(tmp_path):
    """T8 hazard closed (TOMB-1 finding 1): open the plain id (ONE row);
    attempting to OPEN the newline id is rejected — no second, distinct
    row; attempting to CLEAR by newline id is rejected — the plain row
    stands; clearing the plain id removes the single row and the table is
    EMPTY. A stranded newline row is impossible."""
    db_path = tmp_path / "state-strand.db"
    cfgp = _yaml(tmp_path, "strand", tmp_path / "out-strand", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", PLAIN_ID]) == 0
    rows = _tombstone_rows(db_path)
    assert len(rows) == 1 and rows[0][0] == PLAIN_ID
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--open-request", NEWLINE_ID])
    assert _tombstone_rows(db_path) == rows  # no second row; opened_at intact
    with pytest.raises(ValueError, match="is not a valid request id"):
        gh.run(["--config", str(cfgp), "--clear-request", NEWLINE_ID])
    assert _tombstone_rows(db_path) == rows  # newline clear never reaches DB
    assert gh.run(["--config", str(cfgp), "--clear-request", PLAIN_ID]) == 0
    assert _tombstone_rows(db_path) == []  # nothing stranded behind it


# ====================================== 4. clear semantics + isolation


def test_clear_removes_and_clear_absent_is_noop(tmp_path, capsys):
    """T2/T4: clearing removes the row; clearing an absent id is a 0-row
    no-op with exit 0 and a clear message."""
    db_path = tmp_path / "state-clear.db"
    cfgp = _yaml(tmp_path, "clear", tmp_path / "out-clear", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == 0
    out = capsys.readouterr().out
    assert "no open tombstone found" in out
    assert "clearing is idempotent" in out
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == 0
    assert _tombstone_rows(db_path) == []
    assert "tombstone removed" in capsys.readouterr().out
    # the DB itself survives its levers intact
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == 0
    assert _tombstone_rows(db_path) == []


def test_levers_never_touch_dataset_state_staging_or_views(tmp_path):
    """T4 (isolation): with a fully populated dataset-side state (every
    ledger) plus on-disk views and staging, open+list+clear leave every
    table (except the tombstone rows themselves) and every file byte-
    identical."""
    out_root = tmp_path / "out-iso"
    db_path = tmp_path / "state-iso.db"
    cfgp = _yaml(tmp_path, "iso", out_root, db_path, ["physics"])
    db = HarvesterStateDB(str(db_path))
    _seed_state(db)
    db.close()
    cat_dir = out_root / "physics"
    cat_dir.mkdir(parents=True)
    train = cat_dir / "train.jsonl"
    train.write_bytes(b'{"source_dataset": "org/keep", "full_code": "def k(): pass"}\r\n')
    (cat_dir / "eval.jsonl").write_bytes(b"")
    staging = cat_dir / "staging"
    staging.mkdir()
    staged = staging / "org__keep@shaK.jsonl"
    staged.write_bytes(b'{"full_code": "def k(): pass"}\n')
    before_db = _full_snapshot(db_path)
    before_files = {p: p.read_bytes() for p in (train, cat_dir / "eval.jsonl", staged)}

    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    assert gh.run(["--config", str(cfgp), "--list-requests"]) == 0
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == 0

    after_db = _full_snapshot(db_path)
    assert after_db == before_db  # open AND clear net to zero dataset-side change
    for p, blob in before_files.items():
        assert p.read_bytes() == blob, f"{p} changed"
    # a still-open variant of the same check: the row presence alone
    # changes nothing outside request_tombstones
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_B]) == 0
    after_open = _full_snapshot(db_path)
    for table, rows in before_db.items():
        if table == "request_tombstones":
            assert after_open[table] == [(REQ_B, after_open[table][0][1])]
            continue
        assert after_open[table] == rows, f"{table} changed while a request is open"


# ==================================================== 5. list inventory


def test_list_populated_sorted_with_opened_at(tmp_path, capsys):
    """T2: --list-requests prints every open id SORTED, each with its
    opened_at."""
    db_path = tmp_path / "state-list.db"
    cfgp = _yaml(tmp_path, "list", tmp_path / "out-list", db_path, ["physics"])
    # open in NON-sorted order: 002, 003 (different day), 001
    for req in (REQ_B, REQ_C, REQ_A):
        assert gh.run(["--config", str(cfgp), "--open-request", req]) == 0
    assert gh.run(["--config", str(cfgp), "--list-requests"]) == 0
    out = capsys.readouterr().out
    printed = [line.split()[1] for line in out.splitlines() if line.startswith("REQUEST ")]
    assert printed == [REQ_A, REQ_B, REQ_C]
    assert "OPEN REQUESTS (3):" in out
    for line in out.splitlines():
        if line.startswith("REQUEST "):
            assert "opened_at=" in line


def test_list_empty_message(tmp_path, capsys):
    """T2: with no open tombstones the list prints the clear empty
    message and exits 0."""
    db_path = tmp_path / "state-empty.db"
    cfgp = _yaml(tmp_path, "empty", tmp_path / "out-empty", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--list-requests"]) == 0
    out = capsys.readouterr().out
    assert "No open request tombstones" in out
    assert not any(line.startswith("REQUEST ") for line in out.splitlines())


# ==================================================== 6. lock matrix T5


def test_open_under_held_lock_exits_locked_writes_nothing(tmp_path, capsys):
    """T5: --open-request under a held run lock exits RUN_EXIT_LOCKED (2)
    with the clear locked refusal — exactly like --recover — and writes no
    tombstone and no lock change."""
    db_path = tmp_path / "state-lockopen.db"
    cfgp = _yaml(tmp_path, "lockopen", tmp_path / "out-lockopen", db_path, ["physics"])
    HarvesterStateDB(str(db_path)).close()
    before = _tombstone_rows(db_path)
    holder = {"pid": 9, "mode": "harvest"}
    lock = _lock_path(db_path)
    lock.write_text(json.dumps(holder), encoding="utf-8")
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == gh.RUN_EXIT_LOCKED == 2
    assert _tombstone_rows(db_path) == before
    assert json.loads(lock.read_text(encoding="utf-8")) == holder
    assert "lock" in capsys.readouterr().out.lower()


def test_clear_under_held_lock_exits_locked_removes_nothing(tmp_path):
    """T5: --clear-request under a held run lock exits 2 and the open
    tombstone stands."""
    db_path = tmp_path / "state-lockclear.db"
    cfgp = _yaml(tmp_path, "lockclear", tmp_path / "out-lockclear", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    before = _tombstone_rows(db_path)
    lock = _lock_path(db_path)
    lock.write_text(json.dumps({"pid": 7, "mode": "harvest"}), encoding="utf-8")
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == gh.RUN_EXIT_LOCKED
    assert _tombstone_rows(db_path) == before


def test_list_works_under_held_lock(tmp_path, capsys):
    """T5: --list-requests is read-only — it reports the open tombstones
    while a harvest run holds the lock and leaves the lock file itself
    untouched."""
    db_path = tmp_path / "state-locklist.db"
    cfgp = _yaml(tmp_path, "locklist", tmp_path / "out-locklist", db_path, ["physics"])
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    lock = _lock_path(db_path)
    holder = {"pid": 5, "mode": "harvest"}
    lock.write_text(json.dumps(holder), encoding="utf-8")
    assert gh.run(["--config", str(cfgp), "--list-requests"]) == 0
    out = capsys.readouterr().out
    assert f"REQUEST {REQ_A}" in out
    assert json.loads(lock.read_text(encoding="utf-8")) == holder
    assert _tombstone_rows(db_path) == [(REQ_A, _tombstone_rows(db_path)[0][1])]


def test_write_levers_proceed_after_release(tmp_path):
    """T5: once the lock is released the write levers proceed normally."""
    db_path = tmp_path / "state-release.db"
    cfgp = _yaml(tmp_path, "release", tmp_path / "out-release", db_path, ["physics"])
    lock = _lock_path(db_path)
    HarvesterStateDB(str(db_path)).close()
    lock.write_text(json.dumps({"pid": 3, "mode": "harvest"}), encoding="utf-8")
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == gh.RUN_EXIT_LOCKED
    lock.unlink()
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    assert [row[0] for row in _tombstone_rows(db_path)] == [REQ_A]
    lock.write_text(json.dumps({"pid": 4, "mode": "harvest"}), encoding="utf-8")
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == gh.RUN_EXIT_LOCKED
    lock.unlink()
    assert gh.run(["--config", str(cfgp), "--clear-request", REQ_A]) == 0
    assert _tombstone_rows(db_path) == []


# ============================== 7. real CLI subprocess end-to-end (T3 exit)


def test_cli_subprocess_end_to_end(tmp_path):
    """T2/T9: a real CLI invocation sequence against a tmp DB —
    open -> list (visible) -> clear -> list (empty message) — every step
    exit 0, all state confined to tmp_path."""
    db_path = tmp_path / "state-cli.db"
    cfgp = _yaml(tmp_path, "cli", tmp_path / "out-cli", db_path, ["physics"])
    proc = _cli(cfgp, "--open-request", REQ_A)
    assert proc.returncode == 0, proc.stderr
    proc = _cli(cfgp, "--list-requests")
    assert proc.returncode == 0, proc.stderr
    assert REQ_A in proc.stdout and "opened_at=" in proc.stdout
    proc = _cli(cfgp, "--clear-request", REQ_A)
    assert proc.returncode == 0, proc.stderr
    proc = _cli(cfgp, "--list-requests")
    assert proc.returncode == 0, proc.stderr
    assert "No open request tombstones" in proc.stdout
    assert _tombstone_rows(db_path) == []


def test_cli_subprocess_malformed_id_exits_nonzero_without_db(tmp_path):
    """T3: through the real CLI a malformed id exits non-zero with the
    bounded rejection on stderr and creates no state DB."""
    db_path = tmp_path / "state-cbad.db"
    cfgp = _yaml(tmp_path, "cbad", tmp_path / "out-cbad", db_path, ["physics"])
    proc = _cli(cfgp, "--open-request", "REQ-2026-12-11-1")
    assert proc.returncode != 0
    assert "is not a valid request id" in proc.stderr
    assert not db_path.exists()
    proc = _cli(cfgp, "--clear-request", "REQ-2026-12-11-1")
    assert proc.returncode != 0
    assert "is not a valid request id" in proc.stderr
    assert not db_path.exists()


# ====================================== 8. no coupling to harvest state T6


def test_frozen_status_taxonomy_gains_nothing(tmp_path):
    """T6: the 11-status taxonomy is unchanged by the tombstone — no
    request-shaped status joined the closed sets."""
    assert gh.TERMINAL_STATUSES == (
        "HARVESTED", "HARVESTED_DUP_ONLY", "REJECTED_BY_GEMMA",
        "LICENSE_BLOCKED", "YIELD_EXHAUSTED", "ERROR_EXHAUSTED",
    )
    assert gh.ZERO_YIELD_STATUSES == ("HARVESTED_EMPTY", "SCHEMA_INVALID")
    assert gh.TRANSIENT_ERROR_STATUSES == ("GEMMA_ERROR", "LOAD_ERROR")
    assert len(gh._KNOWN_STATUS_CODES) == 11
    joined = " ".join(sorted(gh._KNOWN_STATUS_CODES)).lower()
    for word in ("request", "tombstone"):
        assert word not in joined


def test_tombstone_never_makes_a_dataset_eligible(tmp_path):
    """T6: needs_harvest (the eligibility gate) resolves dataset state
    only — opening a request tombstone changes no dataset's verdict, and
    the id is not a dataset row."""
    db_path = tmp_path / "state-couple.db"
    cfgp = _yaml(tmp_path, "couple", tmp_path / "out-couple", db_path, ["physics"])
    db = HarvesterStateDB(str(db_path))
    db.record_result("org/keep", "physics", "downloads", "shaK", "2026-01-01",
                     "HARVESTED", records_saved=2, license="mit")
    eligible_before = db.needs_harvest("org/keep", "physics", "shaK", "2026-01-01")
    db.close()
    assert gh.run(["--config", str(cfgp), "--open-request", REQ_A]) == 0
    db2 = HarvesterStateDB(str(db_path))
    try:
        assert db2.needs_harvest("org/keep", "physics", "shaK", "2026-01-01") == eligible_before
        assert db2.dataset_row(REQ_A, "physics") is None  # the id is not dataset state
        assert db2.dataset_row("org/keep", "physics")["status"] == "HARVESTED"
    finally:
        db2.close()
